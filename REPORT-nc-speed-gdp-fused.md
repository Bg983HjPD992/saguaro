# REPORT - nc-speed-gdp-fused: NemoChonk decode's GDP chain fused - one prep + one step launch, state in registers, snapshots inside

PLAN-nc-speed-gdp-fused.md.  Branch `saguaro/q1-nc-speed-gdp-fused`, base `712723e10`
(saguaro/q1-int-14u = v1.4.0-beta.16).  The plan's first step - merge `saguaro/q1-nc-speed-mmvq`
(passed review, MERGE-WITH-NITS) - is `70186d142`.

- **70186d142** - the merge of saguaro/q1-nc-speed-mmvq.
- **825bb430c** - piece 1: the fused chain's kernel entries (`kernels/gdp.hpp`'s fused section,
  `gdp_body.inc`'s `gdp_step_col_s`, `gdp.cu`'s three kernels, `gdp_cpu.cpp`'s CPU twins) and the
  unit test (`tests/gdp_fused_test.cpp`, `nemochonk_gdp_fused_test`).
- **e83ad25a8** - piece 2: the Model's `gdp_layer` takes the fused chain behind the one switch
  (`model/nc_model.hpp`'s `NcOptions::gdp_fused`, `model/nc_model.cpp`'s `gdp_fused_env()` and the
  wiring).
- this report - piece 3.

CPU + build only, as the plan asks: no card time was spent; the card runs below are the manager's.

## 1. What the port does

**Upstream** (ref/UPSTREAM-nemochonk.md R2): the whole gated-delta recurrence is one kernel per layer
per step (`3cf03257:ggml/src/ggml-cuda/gated_delta_net.cu:4-167`) - a block per (head, sequence), the
state sharded into registers (`s_shard`, :52-61), decay + delta-rule update + output dot fused into one
pass, and for speculative decoding the kernel writes its own state snapshots from inside
(`keep_rs_t`, :145-157).  Upstream's PDL sync (:56) does NOT port (sm_90+ only, R2's own note).

**QFN reference (the plan's quote).**  engines/qfn's GDN decode kernels keep the state in registers
across the step: `native_gdn.cu`'s `step` loads each lane's four state rows once (`s_shard[4]` /
`k_reg[4]` / `q_reg[4]`, `engines/qfn/src/kernels/cuda/native_gdn.cu:55-62`), runs the recurrence, and
writes the state back once (:77-81); `fused_gdn.cu`'s `gdn_step_norm_kernel` holds `s[RPG]` in
registers across the whole step + norm + gate (`engines/qfn/src/kernels/cuda/fused_gdn.cu:38-58`).
QFN's snapshot handling is the state-only commit loop: `gdn_step_commit_body` loads each thread's RPG
state rows into registers once (`engines/qfn/src/kernels/cuda/verify_kernels.cu:301-305`), replays n
tokens inside the kernel (:306-321), and writes the state back once (:322-323) - the window's slots and
the per-token inputs read from inside.  That is the shape this port takes: **the column is loaded once,
the positions run inside, the state is written once, and the snapshots (the checkpoint slots, the
verify window's slots) are copied from the registers at the same points the old path's `dev::d2d` /
`gdp_step`'s checkpoint copies wrote them.**

**Us before** (the plan's "Us."): seven launches a GDP layer (gdp.cu's conv / silu / L2 / beta /
decay-prep / step / out-norm, wired at nc_model.cpp's gdp_layer) plus the split's three `copy2d` and
the gate's silu, and on the MTP verify path a per-position `dev::d2d` of the conv state and of the full
state into the window's slots; the step kernel read and wrote the state through global memory per
column (the plain `gdp_step_col`'s passes touch it 7 reads + 4 writes per element at r = 3, source
level).

**Us now** - three launches replace the decode step's chain:

- **`gdp_prep_fused`** (`gdp.cu:138`, launcher `:353`): conv + silu + the q/k/v split + L2(q, k) +
  the beta gate + the decay prep + the window's conv-slot copies in ONE launch.  One block per row
  runs the row's w positions in order - the conv state slides inside the block, so the positions stay
  sequential exactly as the caller's per-position `gdp_conv_step` loop had them.  Each position's L2
  is one warp with `gdp_l2_kernel`'s own stride-32 double sum and shuffle tree (the tree's lane-0 sum
  broadcast with a shuffle instead of the single-warp block's shared slot: the same double, the same
  division).
- **`gdp_step_fused`** (`gdp.cu:198`, launcher `:372`): the per-position step loop + the window's
  state-slot copies in ONE launch.  One (row, head, j) column per thread as the plain step kernel's,
  but the column is loaded into registers once (`float s[kGdpFusedD]`, the loops unrolled with `i < d`
  guards so every index is constant) and the row's w positions run inside - QFN's commit loop's shape -
  with the state written back once.  The column body is `gdp_body.inc`'s `gdp_step_col_s` (`:97`),
  `gdp_step_col`'s OWN op order (decay fused into the first update's contract pass, each update
  contracts then adds, the readout on the state after the LAST update), so a column's bits do not move;
  the state's global traffic drops from 7 reads + 4 writes per element per token (r = 3) to 1 + 1.
- **`gdp_out_norm_silu`** (`gdp.cu:235`, launcher `:388`): the gate's silu + the out norm in ONE launch
  (the silu'd value the plain path stores and reads back is the same float computed inline).

Launches a GDP layer, Nano's decode step (w = 1): **12 -> 3** (9 saved x 32 GDP layers = ~288 a step);
a verify window (w = 4, rows = 1): **18 launches + 8 device-to-device copies -> 3 launches, 0 copies**.
The window's slots and the checkpoint slots are written from inside - the plan's "in-kernel snapshots"
(the old path's per-position `dev::d2d` state copies are gone from the rows == 1 verify path).

**What did NOT port, and why.**  Upstream's warp-sharded state (`native_gdn.cu`'s `s_shard[4]`, one
warp per state column) changes the contract sum's order (a warp tree, not the column's sequential sum)
- not bit-identical to this tree's per-column arithmetic, and the plan's gate is bit-identity.  The
register-resident COLUMN (one thread per column, d <= `kGdpFusedD` = 128) gets the same traffic
elimination with no arithmetic change; the plan's "wave32-safe, no warp-size assumptions" holds - the
kernels use only `__shfl_*_sync` (the hip_compat layer's width-32 mapping, wave64 included),
`__syncthreads` and plain FP32, no WMMA, no arch feature, so sm_75 / sm_61 / HIP / Metal-safe as the
plain kernels are.  `gdp_step_fused` declines d > 128 (the register column's cap; the family ships
d = 128), a window over rows > 1 (the slots are one row's), and `gdp_step`'s own declines;
`gdp_prep_fused` declines d_conv < 2 and a window over rows != 1.  Every decline returns false having
written NOTHING, and the caller falls to the plain chain.

## 2. The switch, and what runs when

**`NEMOCHONK_GDP_FUSED=0`** (the family's idiom, `pair_split_on`'s arm; `nc_model.cpp:739`, read once
per process) and **`NcOptions::gdp_fused = false`** (default `true`) both force the plain chain.  The
plan's gate - "defaulting ON only if greedy-identical to the old path" - is met on the backends
testable here: `nemochonk_gdp_fused_test` proves every fused entry BYTE-IDENTICAL to the chain it
replaces on random inputs (the CPU backend), and `nemochonk_model_test`'s two arms (switch on / off)
produce byte-identical output on the tiny goldens.  The device kernels are bit-identical by
construction (the shared `gdp_body.inc` body, the mirrored reduction structures); the on-card parity
run is the manager's first item below, and `=0` is the escape hatch - if the card parity ever fails,
flip `NcOptions::gdp_fused`'s default to false and fix.

What runs when (`nc_model.cpp`'s gdp_layer, `:816-894`):

| shape | prep | step | out norm |
|---|---|---|---|
| decode step (w == 1, any rows) | fused | fused | fused |
| verify window (rows == 1, w > 1) | fused, window's conv slots inside | fused, window's state slots inside | fused |
| window over several rows (rows > 1, w > 1) | plain (per-position conv copies stay) | plain (per-position state copies stay) | fused |
| a read (w > 1, no window) | plain (conv is seq_conv's or the loop's; the fused prep would serialise the chunk into one block) | fused whenever the step loop runs (the chunk declined it) | fused |
| chunked prefill (T > 1, no window) | untouched - it declines the fused prep's shapes by construction (w > 1, no window) | - | fused |

The plan's interaction rule holds: the fused decode kernel keeps declining the chunk path for T > 1
(the chunked prefill and its tier gating are untouched; a read's recurrence still goes through
`gdp_chunk_prefill` when it runs).

## 3. The files

- `models/nemochonk/kernels/gdp.hpp` - the fused section: `kGdpFusedD`, `gdp_prep_fused` /
  `gdp_step_fused` / `gdp_out_norm_silu`'s declarations and contracts (the slot arithmetic, the
  declines, the bit-identity rule).
- `models/nemochonk/kernels/gdp_body.inc` - `NC_UNROLL` (the device compilers' unroll pragma; g++
  knows none, -Wunknown-pragmas) and `gdp_step_col_s`: the fused column body, `gdp_step_col`'s op
  order over a caller-held column, with the checkpoint and window copies.
- `models/nemochonk/kernels/gdp.cu` - the three fused kernels and their launchers (the declines).
- `models/nemochonk/kernels/gdp_cpu.cpp` - the CPU twins (the same op orders; the L2 the CPU
  `gdp_l2_norm`'s sequential double sum, as the CPU chain's is).
- `models/nemochonk/tests/gdp_fused_test.cpp` (new, 425 lines) - the plan's unit test.
- `models/nemochonk/CMakeLists.txt` - `nemochonk_gdp_fused_test` (label nemochonk, every build) and
  its place in the NEMOCHONK_SYNC list; on a CUDA / HIP build the same binary runs the device kernels
  over host vectors (the family's HMM idiom, as `nemochonk_gdp_test` does).
- `models/nemochonk/model/nc_model.hpp` - `NcOptions::gdp_fused`.
- `models/nemochonk/model/nc_model.cpp` - `gdp_fused_env()` and the gdp_layer wiring.

## 4. Checks run (CPU + build only)

- **CPU build** (`scratch/build-cpu`, Release, `MAYA_BUILD_TESTS=ON`, `MAYA_NATIVE_EXPERTS=OFF`):
  rc 0, zero warnings from the family's files.
- **`nemochonk_gdp_fused_test` rc 0 - 65 checks, 0 failed** (`scratch/gdp_fused_test.out`): the prep
  byte-identical to the conv / silu / split / l2 / beta / decay chain in four cases (nano decode,
  small batched rows = 3 w = 2, nano verify window w = 4, small window) - conv state / q / k / v /
  beta / decay / the window's conv slots; the step byte-identical to the per-position `gdp_step` loop
  in five cases (nano decode, small batched, small + nano verify windows with the checkpoint slots and
  the window's state slots, small rows x positions) - state / o / checkpoints / window; the out norm
  byte-identical to silu + `gdp_out_norm`; every decline writing nothing; and the NR2 draft / rollback
  identity (forced-wrong drafts at depths 1-3, partial accepts, rollback by update count) rerun
  through the fused step's in-kernel slots - the final state and every token's output byte-identical
  to the no-draft run.
- **`nemochonk_gdp_test` rc 0** - 28 checks, 0 failed, worst f32-vs-f64 rel 6.27e-07 (the plain chain
  unregressed; `scratch/gdp_test.out`).
- **`nemochonk_model_test`** (the tiny goldens; fixtures generated, `goldens.py check` rc 0) rc 0
  TWICE - 989 checks, 0 failed with the switch on (the default) and with `NEMOCHONK_GDP_FUSED=0`, and
  the two runs' outputs byte-identical (`scratch/model_ab.diff` empty;
  `scratch/model_test_fused.out`, `scratch/model_test_plain.out`).  The tiny model is d = 128 /
  conv = 4, so the fused path runs (not declines) in the on arm - decode steps, a 1-draft verify step
  and the draft chain all through it.
- **CUDA build** (`scratch/build-cuda`, CUDA 13.1's nvcc, `CMAKE_CUDA_ARCHITECTURES=75`,
  `MAYA_NATIVE_EXPERTS=OFF`): `nemochonk_kernels` + `nemochonk_gdp_fused_test` + `nemochonk_gdp_test`
  + `nemochonk_model_test` rc 0, zero warnings - the device fused kernels compile for sm_75, the test
  binaries built not run (the card's rule).
- **HIP syntax check** (the plan's gate, run first-hand): `tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201
  -j 16` rc 0 - models/ 35 of 35 clean (`scratch/hip-check.log`).  The FIRST run caught a real bug:
  the fused kernels' v-buffer parameter shadowed the v-dimension's `int64_t v` (redefinition of
  parameter 'v') - renamed to `vbuf` as the plain step kernel's is; the second run is the clean one.
- **Env gates**: `tools/check_env_ban.py` rc 0 (3139 reads, all in the allowlist) and
  `tools/gen_env_switch_table.py --check` rc 0.  The new switch rides the family's own idiom (the ban's
  allowlist is SAGUARO_-scoped; `NEMOCHONK_*` family switches carry no entries), as mmvq's did.
- **sm_61 (the P40) is not compilable here**: CUDA 13 dropped sm_6x - the manager's CUDA 12.x host
  covers it, as with mmvq.

## 5. The card work owed to the manager

1. **On-card bit parity, each card** (the T4, the 9070 XT; the P40 through the CUDA 12.x host build):
   under a GPU build, `nemochonk_gdp_fused_test` (the device kernels over host vectors - the HMM
   idiom) must be 65/65, and `nemochonk_model_test` + `nemochonk_gdp_test` + the nemochonk-labelled
   suite must pass with the switch on AND with `NEMOCHONK_GDP_FUSED=0`.  `nemochonk_model_test` under
   a GPU build is also the real-device-memory end-to-end run (the unit test's host vectors are HMM).
   If parity fails: `NEMOCHONK_GDP_FUSED=0` is the escape hatch - flip `NcOptions::gdp_fused`'s
   default to false and fix.
2. **The decode A/B** (the plan's 5-8 % estimate; ref/UPSTREAM-nemochonk.md R2's arithmetic - ~330
   launches a step saved at ~2 us plus the state's traffic elimination, on the baseline's 11.6 ms
   step): per card, **decode tok/s solo + 2 chats**, fused (the default) vs
   `NEMOCHONK_GDP_FUSED=0` (the plain chain), the same greedy walk - the outputs must be identical
   (bit-identity above, golden bars here), so the A/B is pure speed.  **Per-card idle at 10 Hz**:
   record each card's idle (utilisation / power) sampled at 10 Hz before and during the run - the
   cards serve other work, and a contaminated run must be recognisable; keep the samples with the
   numbers.
3. **The register-pressure check**: `nvcc -Xptxas -v` on `gdp.cu` (or the build log with that flag) -
   the step kernel's `float s[128]` should stay in registers; a spill to local memory would eat the
   traffic win (sm_75's 64K registers/SM at 128+ registers/thread also caps occupancy - the A/B is
   the judge; a spill is the signal to revisit the column's shape, not its order).
4. **The P40 (sm_61) build** on the CUDA 12.x host, and the same parity test there.

## 6. Open questions

- **The window over several rows** (rows > 1, w > 1 - the batched verify) keeps the plain loop: the
  window slots are per-row (and under a layer split may be on other cards), so one `win` pointer
  cannot serve them.  A per-row window pointer array (or same-card grouping) could extend the fusion;
  the plan's target is the solo-chat decode, which is covered.
- **A read's prep** (w > 1, no window) keeps the plain chain: the fused prep's one-block-per-row would
  serialise the chunk's positions into one block, and the conv state's slide across positions is a
  real sequential dependency.  The chunked prefill already carries a read's recurrence; extending the
  prep fusion to reads needs a different block mapping (R1's graph would re-cut it anyway - R2 before
  R1, per ref's ranking).
- **d > 128 declines** to the plain path: the family ships d = 128 (Nano and tiny); a future geometry
  with a larger `qk_head_dim` loses the fusion silently (the decline is correct, the speed is not).
  If one ships, `kGdpFusedD` grows - and the register pressure with it.
- **The 128-float column vs upstream's 4-float shard**: upstream's warp-sharded state fits 32 lanes x
  4 registers; this tree's bit-identity bar forces one thread per column (128 registers).  If the
  A/B shows the column's register pressure costing more than the traffic win on a card, the
  alternatives are (a) the shard with a parity exception (a different - but still deterministic -
  sum order, the family's "golden bar" instead of bit-identity) or (b) R1's graphs around the plain
  kernel.  Both are the manager's call after the A/B; neither is this plan's gate.
- **The unit test's HMM arm**: on a GPU build the fused test hands host vectors to the kernels (the
  family's idiom); a `cudaMalloc`-backed device run of the same comparisons is not written (the model
  test under a GPU build covers real device memory end to end at the golden bars).  If the manager
  wants bitwise-on-device-memory parity as a separate binary, it is a small fork of
  `gdp_fused_test.cpp`.

This report is tracked with `git add -f` past the shared exclude (the exclude carries the entry), as
the house record does.  PLAN-nc-speed-gdp-fused.md left untracked as found.