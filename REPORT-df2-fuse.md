# REPORT-df2-fuse - the DFlash2 drafter's GEMM+epilogue fusion (BRIEF 2)

The plan: `PLAN-df2-fuse.md` - port Avalon's BRIEF 2 (`ref/REPORT-up-avalon.md` §6, from
`ref/dflash2-kernels.cu:2403-2591`, credit Avalon MIT, after Strata-rdna3's q4dfuse - nicejunjie 25c78ed, MIT) into
this tree's DFlash2 drafter behind `SAGUARO_DF2_FUSE` (new, default off), bitwise the unfused pairs, with the
parity test; the card A/B is the manager's and is listed in §4. Branch `saguaro/q1-df2-fuse`, four commits on
`aaf9e5805a` (the 1.3.10-beta.3 candidate): step 2 `45cdf23804` (the kernels), step 3 `978b7d841b` (the wiring),
step 4 `b35945884f` (the parity test), this report. Plan step 1 (attach the ref files) was done late, at the
review's F1: the earlier claim here that `ref/dflash2-kernels.cu` and `ref/dflash2.cuh` were already tracked was
false - they had never been tracked (the shared `info/exclude` `ref/` rule covered them) - and are now committed
with `git add -f` on named paths, the house way (`4928e72ec7`). The attach list's third file
`dflash2-kernels.cuh` is NOT attached: it is not on disk and not in any history reachable from this branch, and
nothing in this tree's port includes it (`dflash2.cu`'s includes are this tree's own); fetching it would mean a
path outside this worktree, so it is noted here as unattached instead.

No GPU was touched: no CUDA/HIP test binary was run, no engine started, no `nvidia-smi` load. Everything was
compiled (nvcc 13.1, sm_75; g++ -fsyntax-only) and linked against objects in `scratch/`; the runs are owed to the
manager (§4). `serve/qfn_engine.py` untouched (it carries no DF2 names and no embedded table - checked).

## 1. What changed

### Step 2 - the three fused kernels (`45cdf23804`)

`engines/qfn/src/kernels/cuda/dflash2.cu` (+240 lines, declarations in
`engines/qfn/include/strata/kernels/dflash2.hpp`):

- `df2_fuse_row<Q4>` - `gemm8_kernel` / `gemm4_kernel`'s per-row arithmetic verbatim for one row of an 8-row tile
  group: the same tiled loads (`row0 * nb + (lane >> 1) + sub * 16` scales, the 4 KB group step, the Q4 nibble
  unpack), the same dp4a chains (Q4's `isum - 8 * xsum`), the same 16..1 `__shfl_xor_sync` reduction tree, the same
  `sg.y[c * n_out + row]` store. Per-row arithmetic is independent of the launch's WARPS/UNR variant, so a fused
  row is bitwise every unfused variant's row (the tree's own claim at `gemm4_kernel`'s head note).
- `df2_fuse_last` - Avalon's counter verbatim: `__threadfence()` (release), the block's `atomicAdd`, the completing
  block runs the epilogue and zeroes the counter for the next launch (stream-ordered - graph replays find it zero),
  `__threadfence()` (acquire) before the epilogue reads other blocks' rows. The same pattern the tree already runs
  at `src/ds4/ds4_kernels.cu`'s `hc_mix_split_kernel` (:529-559).
- `df2_fuse_norm_rope` - `norm_rope_qk_kernel` / `kv_ring_kernel`'s body (this tree's shfl tree, `rsqrtf` form and
  rotate-half expression) as a device function over the block's 128 threads, one row at a time with the barriers
  the shared `red` / `y` reuse needs.
- The three launches, each 128 threads:
  - `df2_gemm_conv_quant_kernel<Q4>` - the prepare convolution's dynamic projection + `conv_quant_kernel`. No
    counter: a quant block of 32 channels needs exactly the 4 dyn rows (taps 0/1 x groups 2j, 2j+1) the same block
    computes, held in `__shared__ sdyn[4][8]`; the epilogue keeps this tree's `fmaf`-with-zero accumulation form,
    tap 1 only when `b > 0`. Blocks `[H/32, ...)` compute the finish rows only (read later by `conv_rms_quant`).
  - `df2_gemm_qkv_norm_rope_kernel<Q4>` - q/k/v + `norm_rope_qk_kernel`. Unit = a q or k head (HD/4 = 32 blocks of
    4 rows); the v rows compute only (their `y` feeds attention).
  - `df2_gemm_kv_ring_kernel<Q4>` - the context's k/v + `kv_ring_kernel`. Unit = a K/V head (2*HD/4 = 64 blocks);
    this tree's ring write (no Avalon tag/epoch - the tree has none).
- `df2_fuse_supported(n_in, H, group)` (the shape gate: `n_in % 512`, `group == 16`, `H % 32`) and the three host
  wrappers, which throw on a bad shape like the rest of the file. The port keeps Avalon's credit line in the
  section comment (Avalon MIT, after Strata-rdna3's q4dfuse, nicejunjie 25c78ed, MIT).

### Step 3 - the wiring (`978b7d841b`)

`engines/qfn/src/core/dflash2.cpp` + `engines/qfn/include/strata/core/dflash2.hpp`:

- `df2_fuse_on()` - `SAGUARO_DF2_FUSE=1`, default off (the file's env pattern). `load()` prints one stderr line
  when it is on (the FASTDRAFT / HEAD_Q4 pattern).
- `record_context`: each layer's k/v GEMM + `df2_kv_ring` becomes one `df2_gemm_kv_ring` launch.
- `record_block`: each prepare convolution's dynamic projection + `df2_conv_quant` becomes one
  `df2_gemm_conv_quant` launch, and q/k/v + `df2_norm_rope_qk` becomes one `df2_gemm_qkv_norm_rope` launch.
- The overlap the port's note warns about (the fused GEMM's input planar and the epilogue's quantized output must
  not overlap - other blocks still read the input): the round reuses one planar buffer (`xqp_` / `xdp_`) at every
  stage, so `alloc()` gains a second pair (`xq2_` / `xd2_`, allocated only with the switch on - the default path's
  VRAM is byte-for-byte untouched) that the fused conv writes and the stage right after reads - the qkv GEMM (fused
  or not) for the attention's conv, the gate/up GEMM for the mlp's. Attention's merge rewrites `xqp_` as before, so
  the pair never leaks past its one consumer.
- The unit counters (`dfuse_cnt_`, `NH_ + 2 * NKV_` uint32, zeroed at alloc): `[0, NH_ + NKV_)` the block's qkv
  heads, `[NH_ + NKV_, + NKV_)` the context's KV-ring heads. The two regions never meet - the fork runs the
  context beside the block, so the two fused launches can be in flight on two streams at once. Each fused launch's
  completing block zeroes its own counters, so the captured graphs (captured without executing, replayed many
  times) and the eager `context()` path all find them zero.
- Gates: `df2_fuse_supported(N_, N_, group_)` per round (the pack gate already guarantees `n_in % 512`; group 16
  and `H % 32` are the fused conv's - a pack with another group size falls back silently to the unfused pairs).
  Every `SAGUARO_DF2_SKIP` combination that leaves a fused pair's halves apart (`tiny` / `small` / `qkvo` / `mlp`)
  runs the unfused launches, so the measurement skips keep their old semantics exactly.
- Bookkeeping: `serve/env_switches.py` regenerated by `tools/gen_env_switch_table.py` (the scan picks
  `SAGUARO_DF2_FUSE` up; `--check` rc 0); `tools/test_repeatable_switches.py`'s NEUTRAL list gains it (bitwise the
  unfused pairs - `--repeatable` does not touch it, the `SAGUARO_DF2_HEAD_Q4` precedent); `docs/SETTINGS.md` gains
  the row beside `SAGUARO_DF2_FASTDRAFT`'s; the CHANGELOG's 1.3.10 section the bullet.

### Step 4 - the parity test (`b35945884f`)

`engines/qfn/tests/core/df2_fuse_parity.cu` (new, 383 lines), registered in `engines/qfn/CMakeLists.txt` beside
`basinkv_test` under `SAGUARO_BUILD_TESTS` (`strata_kernels` + the GPU runtime, `SKIP_RETURN_CODE 77`, TIMEOUT
300), ctest name `df2_fuse_parity`. GPU, one card, synthetic (random tiled weights and planar activations - no
model, no pack), exits 77 (skip) without a card. The plan's discipline (the `hc_router_fuse_test` pattern: the
mirror is the reference itself, and the wrong readings must differ) - here the mirror is the unfused pair, run on
the same random inputs:

- both packs' shapes: Flash-Next's Q8 (32:8 heads, hidden 2560) and the Qwen4 pack's Q4 (16:2, 2048);
- each fused launch byte-identical to its unfused pair - the GEMM rows stored to `y` (`dyn` / `q` / `k` / `v` /
  `kc` / `vc`) compared too, so the GEMM half is pinned, not just the epilogue;
- the kv ring at the context's row counts 1 / 5 / 8 and the `pos[r] % slots` map (two positions past the slot
  count);
- the counters zero after every launch, and a captured graph launched twice reproducing the direct launch bitwise
  (the round's actual use - graph-replay safety);
- the wrong-reading control: refilled (different) GEMM inputs must move the fused outputs - a kernel that read
  nothing, or the wrong buffer, would still match the unfused pair on one input set and pass vacuously. (A 1-ulp
  perturbation would not do: int8 rounding can mask it - the control refills the whole planar.)

## 2. Files

| file | step | what |
|---|---|---|
| `ref/dflash2-kernels.cu`, `ref/dflash2.cuh` | 1 (late, at the review's F1) | the Avalon BRIEF 2 ref source, force-added past the shared `info/exclude` |
| `engines/qfn/src/kernels/cuda/dflash2.cu` | 2 | the three fused kernels + `df2_fuse_row` / `df2_fuse_last` / `df2_fuse_norm_rope` / `df2_fuse_supported` + the host wrappers |
| `engines/qfn/include/strata/kernels/dflash2.hpp` | 2 | the four new declarations |
| `engines/qfn/src/core/dflash2.cpp` | 3 | `df2_fuse_on()`, the round's fused launches, `xq2_` / `xd2_` / `dfuse_cnt_` alloc + free, the load line |
| `engines/qfn/include/strata/core/dflash2.hpp` | 3 | the three new members |
| `engines/qfn/tests/core/df2_fuse_parity.cu` | 4 | the parity test |
| `engines/qfn/CMakeLists.txt` | 4 | the `df2_fuse_parity` target + test |
| `serve/env_switches.py` | 3 | regenerated (`SAGUARO_DF2_FUSE`) |
| `tools/test_repeatable_switches.py` | 3 | NEUTRAL gains `SAGUARO_DF2_FUSE` |
| `docs/SETTINGS.md` | 3 | the switch's row |
| `CHANGELOG.md` | 3 | the 1.3.10 bullet |

`ref/dflash2-kernels.cu`, `ref/dflash2.cuh` (step 1, attached late at the review's F1, commit `4928e72ec7`) are
tracked, force-added past the shared `info/exclude` `ref/` rule with named paths - the house way; the attach
list's third file `dflash2-kernels.cuh` was not attached (not on disk, not in history, not included by the port -
see the header note). `PLAN-df2-fuse.md` stays out of the tree per the shared `info/exclude` (this report
force-added at its commit, the house way).

## 3. Tests run, and their results

The plan names one test module - the parity test - and it is a GPU test, so none was run here (the cards serve
other work). What was run:

- `nvcc 13.1 -std=c++17 -arch=sm_75` compile of `engines/qfn/src/kernels/cuda/dflash2.cu`: rc 0, zero new
  warnings (the two pre-existing ones - `gemm8_kernel`'s COMPUTE=false unreachable loop, `topk_part_kernel`'s
  unused `win` - unchanged).
- `g++ -std=c++17 -fsyntax-only` of `engines/qfn/src/core/dflash2.cpp` and of the kernel header: rc 0.
- `nvcc` compile of `engines/qfn/tests/core/df2_fuse_parity.cu`: rc 0, zero warnings; the test object linked
  against `dflash2.o` into a scratch binary: rc 0 (every symbol resolves). Built, not run.
- `python3 tools/gen_env_switch_table.py --check`: rc 0 (the regenerated table is what the scan gives).
- Not run (CPU test modules the plan does not name): `tools/test_repeatable_switches.py`,
  `tools/test_settings_doc.py`, `serve/test_legacy_env_warn.py`. The first two were edited (NEUTRAL list, the
  SETTINGS row) in ways checked by hand against their rules - the new read is a `getenv("SAGUARO_DF2_FUSE")` the
  scan's regex matches and the name is in NEUTRAL; the doc test only fails on missing rows, and the row was added.

## 4. The manager owes (GPU)

1. **`df2_fuse_parity`** - build `engines/qfn` (SAGUARO_BUILD_TESTS on) and run `ctest -R df2_fuse_parity` (or the
   binary) on a card. It must PASS before the switch moves anywhere; a failure names the kernel, the byte offset
   and the two values.
2. **The card A/B** (the plan's step 5): the DFlash2 Qwen4 run it rides - the pending acceptance / VRAM A/B
   (`CHANGELOG.md:353-354`, still owed) with `SAGUARO_DF2_FUSE=1` against the default - plus a draft-round-ms
   figure (`SAGUARO_DF2_TIMING=1`, or `SAGUARO_DF2_PROFILE=1` per stage, on and off). The plan's bar: default only
   if bitwise and faster. The Flash-Next drafter (`--draft dflash2`) takes the same switch; a T4 / P40 round is
   the launch-bound case the fusion is for.
3. **The HIP compile** - `dflash2.cu` is in `strata_kernels` for the HIP builds too; the fused kernels use only
   constructs the tree's HIP path already runs (`__threadfence`, `atomicAdd`, `__shfl_xor_sync`,
   `__launch_bounds__`, `STRATA_DP4A`), but no HIP toolchain is in this worktree, so the HIP compile is untested
   here (the hc-fuse branch's owed HIP compile is the same shape of debt).
4. **A full-tree build** - this run compiled the touched translation units and linked the test against the kernel
   object; the production cmake line (the int-1310d build's shape) was not re-run.

## 5. Open questions

1. **Default on or off** - the plan says default only if bitwise and faster; that is the card A/B's answer
   (§4.2). Avalon runs their fusion on; our drafter round is smaller (5 layers) so the launch saving is smaller
   too - the T4's 70 W cap and the launch-bound regime are where it should show.
2. **The fork's value with the fusion on** - `SAGUARO_DF2_FORK` overlaps the context update with the block's front
   (measured -0.3 ms a round on an RTX 3060, +0.0..0.7 on a Strix Halo). Fusing removes launches from both sides;
   whether the fork still pays is a card measurement, not obvious from either side's figures.
3. **A group != 16 pack falls back silently** - `df2_fuse_supported` refuses it and the round runs unfused with no
   stderr line (the load line says the fusions are "on", gated per round). Both shipped packs are group 16; a
   future pack with another group size would need either the fused conv generalized (Avalon's `df2_fused_supported`
   has the same gate) or a noted refusal.
4. **The parity test's negative control refills whole plans** rather than perturbing one value - deliberate (int8
   rounding masks 1-ulp changes), but it means the control proves input dependence, not sensitivity at a boundary.
   A boundary-value case (an activation byte at 0 / -128 / 127, a scale at 0) could be added if a real mismatch
   ever shows up.
5. **`SAGUARO_DF2_SKIP` + fuse** - the skips keep their old (unfused) semantics by design, so a profiled round
   with `SAGUARO_DF2_SKIP` set measures the unfused path even with the switch on. Intended (the skips are
   measurement tools), but worth knowing when reading profile output.