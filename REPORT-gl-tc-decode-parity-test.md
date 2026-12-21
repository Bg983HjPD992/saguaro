# REPORT-gl-tc-decode-parity-test.md - a device parity test for Glimmer's tensor-core decode path

The plan (PLAN-gl-tc-decode-parity-test.md): add a ctest (label glimmer, GPU-linked) that runs the TC
path and the warp path of the shared split-K decode on the same FP16 ring inputs and compares them -
the check that was missing when 2ffaaaf4f fixed the TC path's partials (they carried O / l where the
merge and the warp path take the unnormalised O; glimmer_attn_parity is CPU-only and the tiny pack's
F32 ring only runs the warp path, so nothing ran the TC path's side of the contract). Done: one test
plus its registration, the HIP syntax check clean on the full tree, the pre-fix header compile-checked
and restored. The test itself needs a card - no card time was taken here; the manager's T4 runs list
is below. Branch saguaro/q1-gl-tc-decode-parity-test off saguaro/q1-gl1-2-placement @ 2ffaaaf4f;
local-only (the manager pushes); commits plain, no attribution lines.

## What changed

- tests/glm_tc_decode_parity_test.cu (new) - the test. Both kernel bodies of
  include/maya/kernels/glimmer_decode_body.cuh launched direct (glm_decode_warp_kernel and
  glm_decode_tc_kernel with the shared StdLoader, the launch shapes glimmer_attn.cu's
  glimmer_attn_decode_splitk uses) over the one device-resident input; each path's partials merged
  with the shared policy's glm_splitk_merge_row (host-side - the policy header is MAYA_HD, and the
  device merge kernel is six lines over it) and the two outputs compared.
  - The battery: every K/V format the shared kernels read (F32, FP16, INT8-g32); view lengths
    1 / 2 / 17 / 2048 / 2049 (uniform across the units, rows 1 and 4, at the production split count
    glimmer_attn_splits_for) plus the production split shape (rows 4, per-unit lens
    1/2/17/2048/2049, splits 3 - the longest view decides, the shorter units' tails inert); the real
    32 Q : 2 KV geometry (gqa 16) at head_dim 128; two-span views (the ring unwrap's shape, span 0
    the first min(10, len) positions); inputs are FP16-precision values in every format - q included
    - so a format's quantisation is the same data for both paths and the comparison isolates the two
    paths' arithmetic, not the record's (the TC path's FP16 staging of q is then lossless).
  - The bars: the warp path against the naive f64 reference (glimmer_attn_parity's, transcribed -
    same record readers/writers, same f64 two-pass softmax) over the same records at that test's bar,
    1e-5 * max(1, |want|); the TC path against the warp path at 5e-3 * max(1, |warp|). The TC path
    stages P to FP16 by its documented contract (the P x V product runs as FP16 wmma), which leaves
    ~1e-3 of legitimate gap (INT8's dequant-then-stage adds a little); 2ffaaaf4f's bug lands at ~0.8
    against the same comparison - the TC-vs-warp bar passes the fixed code with ~5x margin and fails
    the pre-fix code by ~150x.
  - The skip: the device probe mirrors glimmer_attn.cu's tc_device_ok (the compute capability /
    gfx11-gfx12 gcnArchName lists the WMMA bodies exist for); where the device has no FP16 matrix
    cores the test prints one line and returns 77 (ctest's SKIP_RETURN_CODE 77) rather than launching
    a kernel whose body is not compiled for it (the body traps there).
- CMakeLists.txt - the registration: add_executable glm_tc_decode_parity_test
  (tests/glm_tc_decode_parity_test.cu), linked maya_artifact + ${_maya_gpu_runtime_target} (the
  GPU-linked half; the kernels are headers and the test references no library symbol, so the light
  link keeps the target off the whole kernel library's build), inside the existing
  MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP block's MAYA_BUILD_TESTS guard; add_test with TIMEOUT 600,
  SKIP_RETURN_CODE 77, LABELS glimmer. Under HIP the root's GLOB (cmake/hip_backend.cmake) already
  marks tests/*.cu LANGUAGE HIP, so the one source serves both toolchains.
- Nothing else: no production code changed, serve/qfn_engine.py untouched (no extraction needed),
  the CHANGELOG untouched (the recent glimmer commits carry none).

## Tests run and their results

1. HIP syntax check (the job's sanctioned command), full tree, gfx1201:
   `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax
   --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
   -> "src/ 109 of 109, engines/qfn 82 of 82 HIP compiles clean for gfx1201". The tool's glob covers
   src/ + models/ + engines/qfn, not tests/ (the pre-existing gap every tests/*.cu shares), so the
   new test was checked explicitly as well (the same command with the file named): 1 of 1 clean.
2. CUDA compile: /usr/local/cuda-13.1/bin/nvcc -std=c++17 -Iinclude -arch=sm_75 with
   -Xcompiler=-Wall,-Wextra: clean, no warnings. (sm_60 is not supported by CUDA 13.1 - a pre-existing
   toolkit limit; the GLM_TC_BODY=0 trap branch is pre-existing kernel code this job does not touch,
   and the test's runtime probe never launches it.)
3. CMake CUDA configure + build: -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75
   -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DMAYA_BUILD_TESTS=ON -> configure clean
   (under scratch/build-cfg, untracked); `cmake --build ... --target glm_tc_decode_parity_test`
   builds and links; ctest lists it (Test #95, label glimmer, one of the 25 glimmer-labelled tests
   in that configure).
4. The pre-fix demonstration (the plan's "revert 2ffaaaf4f locally to show it, then restore"):
   with include/maya/kernels/glimmer_decode_body.cuh checked out from 2ffaaaf4f~1 (the pre-fix
   header), the test compiles clean against it - the HIP syntax check (item 1's explicit run) and
   nvcc sm_75 both - so the manager's revert run exercises exactly this test code against the buggy
   kernel; the fixed header was then restored (0-line diff against 2ffaaaf4f, working tree clean).
   The numerical failure itself needs a card - see the T4 list below; the CPU simulation (item 5)
   establishes it.
5. CPU simulation of both paths' arithmetic over the full battery (scratch/bar_sim.py, numpy
   float16/32/64, untracked - scratch/ is gitignored): with the fixed code the worst TC-vs-warp gap
   is 3.1e-4 (F32 / FP16) and 1.0e-3 (INT8) against the 5e-3 bar, and the worst warp-vs-f64 gap is
   3.9e-7 against the 1e-5 bar; with the pre-fix partials (O / l) the TC-vs-warp gap is 0.78 - the
   bar fails the pre-fix code by ~150x. These numbers sized the 5e-3 bar (and the simulation's first
   draft caught one trap worth naming: a reference that reads an unrounded q while the kernels read
   the FP16-rounded q shows a 2e-4 "gap" that is the test's own inconsistency, not the paths' - the
   committed test gives both paths and the reference the one rounded q).
6. Not run here, per the job's no-card constraint: the test binary itself (no GPU work of any kind
   was run - no CUDA/HIP binary, no engine, nothing that touches a card).

## GPU tests for the manager (the card batch)

1. glm_tc_decode_parity_test on the T4, post-fix: expect PASS ("0 failed"). Each case prints its
   worst TC-vs-warp and warp-vs-f64 gaps; expect the TC-vs-warp worst near 1e-3 (INT8) and the
   warp-vs-f64 worst near 1e-6 - the margins the simulation predicts. A SKIP (77) on the T4 would
   mean the probe is wrong (the T4 is sm_75, which the TC path runs on).
2. The pre-fix failure check (the plan's "must fail on the pre-fix code"):
   `git revert --no-commit 2ffaaaf4f` (or
   `git checkout 2ffaaaf4f~1 -- include/maya/kernels/glimmer_decode_body.cuh`), rebuild
   glm_tc_decode_parity_test, run it -> expect FAIL. The signature: the TC-vs-warp check fails on
   every unit whose scores make l > 1 - deterministically at len >= 17 (the merged output comes out
   1/l of the correct value: the partials' O was divided by l, and the merge divides by l again; the
   simulation's worst is 0.78). The len=1 units pass even pre-fix (l = 1, O / l = O - the bug is
   invisible there), and len=2 with far-apart scores can pass (l -> 1), so the long cases are the
   point of the revert run, not the short ones. Then restore
   (`git checkout HEAD -- include/maya/kernels/glimmer_decode_body.cuh` or `git revert --abort`),
   rebuild, re-run -> PASS.
3. Optional, if an AMD card joins the batch: the same two runs on a gfx11 / gfx12 card (the TC body
   compiles for those passes through rdna_wmma.hpp), and on an RDNA2-only build the test must SKIP
   (77), not fail.

## Open questions

- The 5e-3 TC-vs-warp bar is sized from the CPU simulation of the TC path's documented FP16 P-staging
  contract, not from a card. The T4 run's printed worst gaps confirm the margin; if the manager wants
  it tighter or looser it is one constant in run_case (tests/glm_tc_decode_parity_test.cu).
- The plan's "bar from the existing attn parity tests": the warp-vs-naive comparison carries
  glimmer_attn_parity's bar verbatim (1e-5 * max(1, |want|), the same naive reference and record
  codecs transcribed). The TC-vs-warp comparison cannot carry 1e-5 - the TC path stages P to FP16 by
  contract (~5e-4 per weight, ~1e-3 worst here) - so it carries the staging-aware 5e-3, still failing
  the pre-fix bug by ~150x. If the plan meant one 1e-5 bar for both comparisons, that is unachievable
  against correct TC code; flagged for a ruling, the test as committed is the achievable reading.
- The family's INT4-g32 format is out of scope: it is family-local (models/glimmer/kernels) and runs
  the same two kernel bodies with Meta's loader through the family's decode entry. This test pins the
  shared three formats' bodies; if INT4 device parity is wanted, the family's glm_attn_decode_step is
  the place - a separate job.
- The test launches the kernel bodies direct rather than through glimmer_attn_decode_splitk: the host
  routing (tc_device_ok, the F32-always-warp rule) is not under test - it is pre-existing and the
  real-slice card batch covers it end to end; what this test pins is the partials' contract, the side
  2ffaaaf4f broke. For the same reason the F32 format runs the TC body direct even though production
  routes F32 to the warp path (deliberate: the body's contract is pinned for every format the loader
  reads, and with FP16-precision data the TC path's FP16 staging of F32 records is lossless).
- scratch/ carries the simulation (bar_sim.py), the CUDA configure tree (build-cfg/) and the
  compile-check objects - untracked by design (scratch/ is gitignored), left for reference.
