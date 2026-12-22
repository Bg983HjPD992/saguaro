# REPORT - gl-speed-mmvq: Glimmer's decode GEMVs on the native MMVQ / IL family

PLAN-gl-speed-mmvq.md step 3.  Branch `saguaro/q1-gl-speed-mmvq`, base `c3c2b0799`.

- **d9cf89ab7** - step 1: the route (`include/maya/kernels/glm_mmvq.hpp`, the IL kernels + public API in
  `src/kernels/cuda/native_mmvq.cu`, the routed `gemv_q` in `src/kernels/cuda/glimmer_linear.cu`) and the
  `SAGUARO_GLM_MMVQ` switch (`serve/env_switches.py`, `config/env_reads_allow.txt`).
- **8d10417de** - step 2: the two parity tests (`models/glimmer/tests/glm_mmvq_route_test.cpp`,
  `glm_mmvq_device_test.cpp`) and their registration (`models/glimmer/CMakeLists.txt`).

CPU + build only, as the plan asks: no card time was spent; the card A/B below is the manager's.

## 1. What the route does

Today's decode GEMV is one thread per (row, output), the whole weight row's dot accumulated in that thread's
order (`gemv_q_kernel` in `src/kernels/cuda/glimmer_linear.cu`) - latency-bound.  The tree's measured
bandwidth-bound family is `native_mmvq` (the pinned llama.cpp 3cf03257 kernels) plus its interleaved (IL)
variant - the family QFN's decode runs.  The route sends the decode window through it, in QFN's own call
shape: `engines/qfn/src/core/layer.cpp:211-213` (one column) and `engines/qfn/src/core/verify.cpp:1812-1825`
(the multi-row window - quantize once, then `native_mmvq`, or `native_q8_1_interleave` + `native_mmvq_il`
where the per-arch table says the interleaved kernel takes the shape).

The decision is a **pure header**, `include/maya/kernels/glm_mmvq.hpp` (`route()` / `rows_for()` /
`mmvq_type_covered()`), that the CUDA / HIP backend and the CPU test share - so the pinned decision is the
function the backend calls.  Per call it answers one of three:

| route | what runs |
|---|---|
| `kOldKernel` | the per-row kernel (the fallback - see §3) |
| `kMmvq` | `native_mmvq` on the caller's q8_1 blocks (the family's plain multi-column kernels) |
| `kMmvqIl` | `native_q8_1_interleave` + `native_mmvq_il` (an interleaved copy of the same blocks), where the table says the interleaved kernel takes the shape |

**The window** is 1..4 rows (`kRouteMaxRows`): one chat's token, two chats' tokens, the small verify heads the
decode walk issues.  A wider window (5..16 verify rows, the reads) keeps the per-row kernel until its own
measurement lands - the IL family's 5..8-column cells are QFN's (`mmvq_il_table.hpp`'s `kIlRows58*`), not this
lane's.

**The switch** is `SAGUARO_GLM_MMVQ=0` - the one switch the plan asks for, forcing the per-row kernel for
every shape (the card A/B's old-kernel arm).  Unset or any other value routes.  It is read in the backend
(`mmvq_switch()` in `glimmer_linear.cu`), registered in `serve/env_switches.py` by
`tools/gen_env_switch_table.py`, and allowlisted in `config/env_reads_allow.txt`.

## 2. The per-arch row tables (the plan's sm_75 / sm_61 / gfx1201)

`rows_for(cc, type, ncols, n_out)` reads the rows-a-warp tables transcribed from QFN's
`engines/qfn/include/strata/kernels/mmvq_il_table.hpp` (the measurement record is `docs/MMVQ_IL_TABLE.md`; a
cell is non-zero only where it takes >= 3% off native_mmvq, else 0):

- **sm_75 (Tesla T4)** - `kIlRows_75`, measured on the RTX 2080 Ti (the sm_75 series' measured table;
  `docs/MMVQ_IL_TABLE.md:30`).  **No one-column table**: the engine's dedicated single-column kernels sum in
  another order and the gain measured 0.5% (`docs/MMVQ_IL_TABLE.md:30`).  The T4's own one-column cells
  (QFN's `kIlRows_75_qwen4` / `kIl1Rows_75`) are Qwen4-35B-A3B head shapes under a geo gate this family is
  not, so they do not apply here - a T4 retune is the card A/B's (§6).
- **sm_61 (Tesla P40)** - `kIlRows_61` (measured on the P40, three runs) plus `kIl1Rows_61` (the one-column
  cells).  **Q8_0 carries no row here** - see §4.
- **gfx1201 (RX 9070 XT)** - **no IL row.**  The IL kernels are CUDA-only in this tree (QFN's own rule:
  `engines/qfn/src/kernels/cuda/native_mmvq.cu:1564` "the HIP paths keep native_mmvq's kernels", its HIP stubs
  at `:3574-3591`, ported to `src/kernels/cuda/native_mmvq.cu:1911-1922`).  `device_cc()` returns 0 under
  `__HIPCC__`, so `rows_for` reads 0 and the route answers `kMmvq`: the 9070 XT's decode runs native_mmvq's
  multi-column kernels - the same family and the same call QFN's HIP build runs.  A measured gfx1201 IL table
  is card work (§6).
- **Every other compute capability** (sm_60 / 70 / 80 / 86 / 89 / 90 / 120 / 1201, incl. NVIDIA Blackwell's
  cc 1201) reads 0 - native_mmvq's kernels until a measured table is carried; QFN's `kIlRows_60 / _70 / _86 /
  _120` and the shared table are the source when that happens.  This lane carries no 12.0 table
  (`native_mmvq.cu:1833`, "minus its 120 -> 1201 refinement").

The IL row covers exactly five types - **IQ4_XS (23), Q4_K (12), Q5_K (13), Q6_K (14), Q3_K (11)** - the only
types the tables carry.  The route's `kMmvqIl` answer needs `rows >= 2` and a non-zero cell (the IL path is
multi-column; one row takes `kMmvq`).

## 3. What falls back (the plan's "list which fall back")

The per-row kernel (`kOldKernel`) is kept for:

1. **The two element types `native_mmvq` reads not - F32 (0), F16 (1).**  That pair is the route's whole
   fallback list for a quantised pack: `glm_model.cpp`'s bind holds a pack F32-or-quantised throughout, so
   the f32 path is the F32 pack's, and `native_mmvq` reads no element type.
2. **Rows outside the decode window** - 0, negative, or 5+ (the reads' wider window keeps the per-row kernel
   until its own measurement lands).
3. **A shape that does not fit native MMVQ's int `n_in` / `n_out`** - kept per-row rather than truncated
   (`glimmer_linear.cu`'s int-fittability guard).
4. **`n_in` not a multiple of the type's block** (256 for the K-quants and IQ4_XS, 64 for Q2_0, 32 otherwise;
   `glimmer_linear.hpp`'s `block`) - kept per-row rather than throwing in native MMVQ's own shape check.
   Glimmer's real dims satisfy all of them (6656 = 26 x 256).
5. **`SAGUARO_GLM_MMVQ=0`** (the switch).
6. **An unaccepted type** (anything outside `glimmer_linear.hpp`'s `supported()`).

The covered-but-not-IL types (**Q4_0 2, Q5_0 6, Q8_0 8, IQ4_NL 20, Q2_0 42**) do **not** fall back - they
route to `kMmvq` (native_mmvq's plain kernels); they simply take no interleaved speedup.

## 4. The bit relationship (step 2's requirement)

- **`native_mmvq_il` is BITWISE `native_mmvq`'s output** - for the five IL types.  Each format's IL apply is
  the multi-column traits' own `*_q8_dot_impl` expression on the same values in the same order, and a warp's
  per-lane blocks and add order are the ncols=1 kernel's; the interleaved copy holds the same activation
  scale and codes (`native_q8_1_il_bytes` is the exact layout - `nb * cp * 68` bytes, the scale `d` plus the
  codes).  So a table cell is speed only - "a wrong cell costs time, never tokens"
  (`docs/MMVQ_IL_TABLE.md:6`).  `glm_mmvq_device_test` re-pins this against this lane's OWN multi-column
  kernels on a card (bitwise `memcmp`, a NaN's sign bit counted separately, the fp16 fields clamped off
  Inf / NaN so the bit check is the strict check it looks like).
- **Q8_0 takes no IL row on any card** (`rows_for` returns 0 for type 8).  This is deliberate and safe: QFN
  ships its sm_61 Q8_0 IL row default-off because the interleaved Q8_0 kernel (`IlQ8_0`,
  `SAGUARO_SM61_Q8IL=1`) is bitwise the *exact* Q8_0 kernels' walk but **not token-identical** to the default
  one - a near-tie argmax can differ (card batch 12-13's one differing two-chat answer,
  `engines/qfn/src/kernels/q8sm60_order_test.cpp`, `REPORT-q8il-not-exact.md`).  So Glimmer's Q8_0 decode
  stays on native_mmvq's kernels exactly as QFN ships them; opting the kernel back in is the engine's switch,
  not this table's.
- **`native_mmvq` - the device reference the route lands on - against the CPU core's own arithmetic is NOT
  bitwise.**  Glimmer's CPU `gemv_q` accumulates the q8_1 dot in double; `native_mmvq` uses the family's
  dp4a / fp16-scale kernels for bandwidth.  This is the **q8_1 format's bar, not something the route
  introduces**: the family trades bit-exactness with the CPU for bandwidth, so the routed decode GEMV is held
  to the q8_1 format's tolerance, not the CPU's bits.  The documented bars: the **q8_1 activation path 0.1
  rel** (`models/glimmer/tests/linear_fixture_test.cpp:171` - "q8_1 keeps about seven bits per value ...
  expected to sit well above 1e-5"), the **f32 path 1e-5** (the goldens), the **real slice 4.5e-2 per seam**
  (`tools/glimmer/goldens.py`'s `REAL_BARS`, the manager's 12-20 ruling).  `glimmer_linear_fixture_test` is
  what pins the q8_1 bar - against the **CPU backend** (its q8_1-activation path at the 0.1 rel golden; it
  feeds `gemv_q` host pointers, so it is the CPU-backend test, not a device one - the CPU build's
  `glimmer_linear` links `maya_kernels_cpu`).  The device `native_mmvq` reads the same q8_1 activations, so
  the routed decode GEMV sits within that format's tolerance of the CPU reference; the routed device path's
  end-to-end quality on a card is what the card A/B measures - the KL vs the old kernel (§6).
  `glm_mmvq_device_test` is the kernel-level invariant the route rests on (IL bitwise native_mmvq), and
  `glm_mmvq_route_test` pins the decision that picks these kernels.

## 5. Verification (this box - CPU + build only)

All green:

- **CUDA sm_75 build** (Release, `-DMAYA_NATIVE_EXPERTS=OFF`, nvcc 13.1): `maya_kernels` links; both parity
  tests compile and link (`native_mmvq.cu.o`, `glimmer_linear.cu.o` clean; the IL device block + public API +
  HIP stubs all build).
- **HIP syntax check** (gfx1201, ROCm 7.1 clang `-fsyntax-only`, host + device passes): **clean** -
  `src/ 110 of 110, engines/qfn 82 of 82`.  The `native_mmvq.cu` HIP stubs and `glimmer_linear.cu`'s route
  compile under ROCm.
- **CPU build** (Release): 475/475 targets.
- **CPU `ctest -L glimmer`**: **32/32 passed**, including `glm_mmvq_route_test` (526 checks, 0 failed).
  `glm_mmvq_device_test` is correctly absent - it is the GPU-only `glimmer-device` label, not registered in a
  CPU build.
- **`check_non_linux`**: EXIT=0 - "642 entry point(s) ... all defined in every backend (CUDA, HIP, Metal)".
  The skipped TUs (stream.cpp, window.cpp, pool.cpp, generate.cpp, mtp.cpp, native_expert.cpp) are the
  Mac-SDK / llama.cpp-dependent ones this box lacks; none is a file this lane touched, and the qfn-metal CI
  compiles them with the real SDK.
- **`check_env_ban`**: 3128 reads, all in the allowlist (2277 pairs) - the new `SAGUARO_GLM_MMVQ` read is
  registered.
- **`gen_env_switch_table.py --check`, `gen_kernel_registry.py --check`, `gen_region_map.py --check`,
  `gen_settings_doc.py --check`, `gen_tuning_table.py --check`**: all EXIT=0.
- **`check_win_macros`**: the tool is not in this tree (added by `74747b48c`, not an ancestor of HEAD), so it
  was retrieved from history (`git show 74747b48c:tools/check_win_macros.py`) and run.  **This lane's changed
  files are clean.**  The 173 offenders it reports are all pre-existing in files this lane did not touch
  (`src/ik2/*`, `src/kernels/cuda/iq_kernels.cu`, `src/kernels/sampler_parity.cpp`, `src/metal/*`,
  `src/kernels/cpu/pool.cpp`) - the tool is not in HEAD, so HEAD was never checked against it; none is from
  this work.

## 6. The card A/B - what to measure (step 3's requirement)

The route trades the per-row kernel's latency-bound shape for the family's bandwidth-bound one.  The A/B
measures whether it pays and that quality is held.  **Arms:** `SAGUARO_GLM_MMVQ=0` (old per-row kernel) vs
unset (routed); same pack, same prompts, same seeds.

1. **Decode tok/s, 1 chat and 2 chats** (rows 1 and 2 - the decode window).  One chat (1 row) exercises
   native_mmvq's plain kernels; two chats (2 rows) exercise the IL kernel where the table enables it.  On:
   - **4 x Tesla T4 (sm_75)** - `kIlRows_75` (the 2080 Ti's cells).
   - **1 x RX 9070 XT (gfx1201)** - no IL; native_mmvq's multi-column kernels.  The A/B measures whether a
     measured gfx1201 IL table is owed (the route currently gives the 9070 XT the plain family kernels).
   - A **Tesla P40 (sm_61)** is worth a run too where one is free - it is the other table this lane carries
     (`kIlRows_61` / `kIl1Rows_61`, incl. the one-column cells).
2. **KL vs the old kernel** - the routed decode's output distribution against the per-row kernel's, per
   prompt (KL divergence on the logits).  This is the quality gate: IL is bitwise native_mmvq, and native_mmvq
   sits within the q8_1 format's bar of the CPU, so the KL should sit at the q8_1 format's noise floor, not
   above it.  A KL beyond the q8_1 format's 0.1 rel bar would mean the route landed something it should not
   have.
3. **`glm_mmvq_device_test` on a T4 and a P40** (label `glimmer-device`, built not run here) - confirms
   IL == native_mmvq bitwise on the real cards, for every cell each card's table enables.  It returns 77
   (skip) where there is no card; on a card with no IL table it reports zero IL cells and passes (the decline
   path is all that ran).

## 7. Notes / follow-up (not this lane)

- **T4 retune:** `kIlRows_75` is the RTX 2080 Ti's measured table.  If the A/B shows the 2080 Ti's cells are
  not optimal for the T4, a T4-measured `kIlRows_75` is the follow-up (`docs/MMVQ_IL_TABLE.md`'s rule: a cell
  is a card-measured fact).
- **The 5..16-row window** (the verify reads) keeps the per-row kernel until its own measurement lands; QFN's
  `kIlRows58*` are the source then.
- **A measured gfx1201 IL table** would let the 9070 XT's decode take the interleaved path; the A/B measures
  whether it is owed.
- **The head** (`models/glimmer/kernels/head.cu`) keeps its own kernel - its epilogue and the vocab shard are
  family-local.  **`gemv`** (the f32-activation entry) is not routed: native_mmvq reads no element type, which
  is the route's whole fallback list.
- **`qkv_gate`** is unchanged - it composes the four routed `gemv_q` calls, so a fused-vs-unfused stay bitwise
  and each projection's route answer is its own.