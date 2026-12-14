# REPORT-p40-dense-f32-reserve

Plan: PLAN-p40-dense-f32-reserve.md (issue #14 follow-up, 1.3.10; base saguaro/q1-int-1310b).
Branch: saguaro/q1-p40-dense-f32-reserve. Commits: 69c869cb20 (the fix), 48887edf82 (the off-card test), this report.
No GPU was used: no CUDA/HIP test binaries, no engine, no nvidia-smi; the GPU checks are owed to the manager, listed below.

## The bug (issue #14's reporter, 2x P40, Qwen4 UD-Q6_K, 1.3.9)

After each start the first long prompt logged

    saguaro prefill: a BF16 conversion buffer grew past its reserve (8 -> 64 MiB): an allocation beside running
    verify windows can stop the engine (stall-132)

The reporter's diagnosis (credited in the fix's commit message, as the plan asks): `Prefill::init` passes
`Gemm::reserve_bf16` the largest Bf16InF32 weight (`w_max`), but the SAGUARO_DENSE_F32 route - default on sm_61
since 1.3.9 (nv_defaults.cpp's sm_61 table) - reuses the same `tc_w_` / `tc_x_` conversion buffers for its FP32
copies, and its largest matrix (Qwen4's 8192x2048 qkv/query: 64 MiB as FP32) was not counted. Their patch
hard-coded 8192*2048 / 12288*2560 under SAGUARO_PRE75_BUILD when `dense_f32_on()`; this fix does it properly:
the reserve is sized from the loaded model's own matrices, with the route's eligibility test.

## The fix

- **engines/qfn/include/strata/prefill/dense_f32.hpp (new, 53 lines)** - the route's eligibility test and the two
  buffer sizes in one dependency-free header (compiled_geo.hpp only), so the route, the reserve and the off-card
  test all read the same functions:
  - `kXSliceElems` (:14) - moved verbatim from gemm.cu (the activation slice, 32 MiB of FP16 values / 64 MiB as FP32).
  - `dense_f32_min_t(N, K)` (:21) - moved verbatim (comments included): the route's own eligibility test, the
    smallest T taken per shape, 0 for every other shape. The route (gemm.cu) and the autotune sweep's PRE75 branch
    call the same function as before; nothing else changed about the route.
  - `dense_f32_w_elems(N, K)` (:40) - the FP32 weight copy: 2 elements per value (2*N*K).
  - `dense_f32_x_elems(K)` (:49) - the activation slice at its largest over every chunk size T: 2*K*ceil(S/K).
    The route slices X ceil-based (n_sl = ceil(T*K/S), x_rows = ceil(T/n_sl), gemm.cu:1552-1555); a slice holds at
    most ceil(S/K) rows, so this bound covers every T - and it is genuinely above the BF16 path's floor-sliced
    reserve at the 2560 / 6144 columns (which do not divide S evenly: +2,048 / +4,096 elements).
- **engines/qfn/src/prefill/prefill.cpp:1866-1888** - `Prefill::init`'s stall-132 block: the one pass over the
  stage's block weights (same `blk.%d.` name + [stage_lb_, stage_le_) filter as the existing BF16 scan) now also
  asks `dense_f32_min_t(w.ne1, w.ne0)` of every weight and takes the largest weight copy
  (`f32_w = max(dense_f32_w_elems(ne1, ne0))`) and the largest slice bound over the eligible column counts
  (`f32_x = max(dense_f32_x_elems(ne0))`); both go to `reserve_bf16` (:1886). No kind/data filter on the F32 scan:
  the shape test is the route's own, and a Bf16InF32 weight of an eligible shape costs nothing extra (Pascal's
  BF16 path reserves the same 2*elements for it).
- **engines/qfn/src/prefill/gemm.cu:1317-1341** - `Gemm::reserve_bf16` takes `f32_w_elems` / `f32_x_elems` and
  grows `tc_w_` / `tc_x_` to them inside `#if defined(SAGUARO_PRE75_BUILD)` (:1326) and only when
  `dense_f32_on()` (:1329) - the route's own on-test (the switch, or the test override, and the card's compute
  capability 6.x). The grows stay in the quiet-point reserve with plain `grow()` (retires, never frees there):
  the stall-132 rule stands - no allocation beside running verify windows. The HIP branch casts the new parameters
  to void; non-PRE75 builds and HIP ignore them entirely (the declaration's defaults keep the other callers -
  gemm_grow_beside_spin_test.cu's three-argument calls - source-compatible).
- **engines/qfn/include/strata/prefill/gemm.hpp:82-85** - the declaration and its comment.

serve/qfn_engine.py: untouched (C++-only change; the extract step does not apply). No switch added: the fix sits
behind the route's existing SAGUARO_DENSE_F32 gate.

## VRAM cost per card (only where the route is on: pre-sm_75 CUDA build + SAGUARO_DENSE_F32 on a cc 6.x card)

- **Qwen4 on a P40 (the reporter's setup)**: `tc_w_` 8 MiB -> 64 MiB, **+56 MiB per card** (the reporter's own
  numbers: the reserve was 8 MiB, the route wanted 64). `tc_x_` unchanged at 64 MiB: Qwen4's eligible column
  counts (2048, 4096) divide kXSliceElems evenly, so the route's slice bound equals the slice's own FP32 size,
  which the BF16 reserve already reaches at any chunk of 2048+ tokens (k_max >= hc*n_embd = 8192). On the 2x P40
  split: +56 MiB per card, +112 MiB for the pair.
- **Flash-Next**: `tc_w_` -> 120 MiB (12288x2560's FP32 copy; +112 MiB over the same 8 MiB BF16 reserve), and
  `tc_x_` 64 MiB -> 64.008 MiB (+8 KiB: the 6144-column bound, 33,558,528 elements).
- **Sizing note**: the slice bound is chunk-independent (it covers every T, as the reserve's "chunks of up to T
  rows" comment asks); on a stage whose init chunk is far below 2048 tokens with the route on, `tc_x_` therefore
  reserves the full ~64 MiB ceiling instead of the BF16 path's smaller T*k_max share. Bounded (the slice's own
  FP32 size + 8 KiB), and it only arises where the route is on - the P40's default table serves long reads.
- **P100 (sm_60)**: the route exists in the build but is off by default (no SAGUARO_DENSE_F32 in the sm_60 table):
  no change unless the switch is set. **Route off anywhere else** (every non-PRE75 build, HIP, cc >= 70, or the
  switch 0): zero change - the new sizes are ignored.

## Tests run (the plan names the off-card reserve test; nothing else was run)

1. Standalone build + run, no CMake: `g++ -std=c++20 -Wall -Wextra -Werror -I engines/qfn/include
   engines/qfn/tests/prefill/dense_f32_reserve_test.cpp` - rc 0; run: `dense_f32_reserve_test: ok`, rc 0.
2. CPU-only CMake config + ctest: `cmake -S engines/qfn -B scratch/build-cpu -DSAGUARO_BUILD_TESTS=ON
   -DCMAKE_BUILD_TYPE=Release` (no GPU backend; rc 0), `cmake --build scratch/build-cpu --target
   dense_f32_reserve_test` (rc 0), `ctest -R "^dense_f32_reserve_test$"` - **1/1 passed** (0.00 s).

What the test pins (tests/prefill/dense_f32_reserve_test.cpp, registered at engines/qfn/CMakeLists.txt:510-515):
the eligibility test's per-geo tables (Qwen4: 8192x2048 -> 256, 4096x2048 -> 512, 2048x4096 -> 4096; Flash-Next:
10240/12288x2560 -> 256, 6144x2560 -> 512, 2560x6144 / 2560x4096 -> 4096) and the cross-geo refusals; the
reserve Prefill::init computes for each model's shape set - Qwen4: 64 MiB weight copy (the matrix that grew past
the old 8 MiB reserve) and 64 MiB slice; Flash-Next: 120 MiB weight copy and the 6144-column slice bound; and the
slice bound checked against the route's own slicing arithmetic over T 1..140000 (step 13), 65000..66100 and the
powers of two +-3 for K in {2048, 2560, 4096, 6144}: the bound holds at every size and is met exactly where a
full ceil-based slice forms.

## GPU checks owed (the manager's; none run here - no nvcc, no card)

1. **The full pre-sm_75 CUDA build heads the list**: this environment has no nvcc, so the two changed engine
   files - engines/qfn/src/prefill/gemm.cu and engines/qfn/src/prefill/prefill.cpp - are NOT compile-checked
   here (the new header and the test are, via g++ and the CPU CMake build above). Build with
   CMAKE_CUDA_ARCHITECTURES including 60/61/70 (SAGUARO_PRE75_BUILD on) and run the suite's CUDA targets.
2. `gemm_grow_beside_spin_test` on a CUDA box (it calls reserve_bf16; rc 77 = no conversion buffer on that card).
3. `gemm_f32_parity` on the P40 (the route's bitwise gate; untouched by this fix, part of the route's standing
   check - its Qwen4 set is the measurement dense_f32_min_t's comments ask for).
4. **The plan's card check**: P40 - start, a 60K read beside a decoding chat, no "grew past its reserve" line in
   the log, decode/read within noise. (Expected: the line is gone on Qwen4 - the 64 MiB weight copy and the slice
   are in the reserve; the route's own one-time "the dense projections' FP16 GEMMs run as cublasSgemm..." line
   stays, as designed.)
5. Optional P100 smoke: build + start with SAGUARO_DENSE_F32 unset (route off -> the reserve is unchanged there).

## Open questions

1. **CHANGELOG**: the 1.3.10 section has no bullet for this fix (the plan does not ask for one, and the fix has
   no measured card numbers yet - the card check above is owed). Add the bullet at release time, with the P40
   check's outcome?
2. **The autotune "fp32" winner**: SAGUARO_GEMM_AUTOTUNE=1 (opt-in, off by default) can put the route on for a
   shape from a loaded table (at_f32, gemm.cu:1553) without SAGUARO_DENSE_F32; the reserve is sized only when
   dense_f32_on(). On a P40 the sm_61 default table sets SAGUARO_DENSE_F32=1, so the route is on anyway; a box
   running autotune with SAGUARO_SM61_DEFAULTS=0 could still see the warning line on the route's first
   conversion. Left out of scope per the plan ("only when the route is on"); say the word if the manager wants
   the reserve keyed on the table too.
3. **A stale comment, left as-is**: gemm.cu:1061-1062 says the route's weight copy is "126 MiB for the largest" -
   12288x2560 as FP32 is 120 MiB (125,829,120 B; the comment's figure looks like MB read as MiB). Out of scope;
   fixing it would touch the route's comment block for no behaviour.
4. **The MTP block**: the scan keeps the existing reserve's `blk.%d.` + stage-range filter, so Qwen4's GGUF
   blk.40 (the MTP/NextN block, outside the trunk) is not counted - the same scope the BF16 reserve has always
   had (no regression). If the MTP projections ever run through the route in prefill on a P40, its first long
   prompt would log the line; the card check (item 4 above) would show it.

## Run rules kept

No GPU, no engine, no card time; no sub-agents; no questions asked; relative paths only; no cd / git stash /
pkill -f / pgrep -f / git add -A; scratch files under scratch/ (the CPU build dir and logs); only the plan's
named test module run; commits on named paths; the reporter's diagnosis credited in the fix's commit message;
no Co-Authored-By / Claude-Session / Assisted-by lines.