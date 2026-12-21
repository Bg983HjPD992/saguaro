MERGE-WITH-NITS

# REVIEW-RESULT.md - gl-tc-decode-parity-test: a device parity test for the TC decode path

Read-only review of `git diff 2ffaaaf4f..HEAD` (3 files, +462: tests/glm_tc_decode_parity_test.cu, its CMake
registration, the report) against PLAN-gl-tc-decode-parity-test.md and REPORT-gl-tc-decode-parity-test.md. Every
plan-named check was re-run first-hand by this reviewer (the plan's exact HIP syntax check command on the full tree
and on the new test explicitly, a fresh CUDA configure + the target's build + the ctest registration, the
standalone nvcc sm_75 compile, the pre-fix revert's compile check and its restore, the report's CPU simulation) -
all green, CPU-only or compile-only; no GPU binary, engine or nvidia-smi run. Verdict MERGE-WITH-NITS: no
correctness bug, no required item unmet, the nits below are informational / pre-existing / manager-flagged.

## Checks re-run first-hand (this reviewer, this worktree)

- **HIP syntax check, the plan's sanctioned command**, full tree
  (tools/hip_syntax_check.py --rocm rocm-7.1-syntax --ggml llama.cpp-3cf03257 --arch gfx1201 -j 16): rc 0 -
  "src/ 109 of 109, engines/qfn 82 of 82 HIP compiles clean for gfx1201", the report's figures exactly. The
  tool's file list covers src/ + models/ + engines/qfn, not tests/ (the pre-existing gap every tests/*.cu
  shares), so the new test was checked explicitly as well, as the report did: 1 of 1 clean.
- **CUDA configure + build** (fresh scratch/review-build-cuda, cmake 3.31.6, -DMAYA_ENABLE_CUDA=ON
  -DCMAKE_CUDA_ARCHITECTURES=75 -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DMAYA_BUILD_TESTS=ON):
  configure clean; `--target glm_tc_decode_parity_test` compiles and links, no warnings; ctest lists it -
  Test #95, LABELS glimmer, SKIP_RETURN_CODE 77, TIMEOUT 600, one of the 25 glimmer-labelled tests of 258, the
  report's figures exactly (the target built without building maya_kernels - the light link's claim holds).
  Compile + link only; the binary was NOT run (no card time here - the plan's own constraint).
- **Standalone nvcc sm_75 compile** of the test (-std=c++17 -Iinclude -arch=sm_75 -Xcompiler=-Wall,-Wextra):
  rc 0, no warnings, against the fixed header.
- **The plan's "revert 2ffaaaf4f locally to show it, then restore", re-verified first-hand**: with
  include/maya/kernels/glimmer_decode_body.cuh checked out from 2ffaaaf4f~1 (the pre-fix header), the test
  compiles clean against it under both toolchains (nvcc sm_75 rc 0; the explicit HIP gfx1201 check 1 of 1
  clean) - the manager's revert run will exercise exactly this test code against the buggy kernel; the fixed
  header was restored and its blob hash matches HEAD's (0-line diff, tree clean).
- **The report's CPU simulation** (scratch/bar_sim.py) re-run: worst TC-vs-warp 3.083e-4 (f32/f16) and
  1.006e-3 (int8) against the 5e-3 bar, worst warp-vs-f64 3.931e-7 against the 1e-5 bar, pre-fix 7.85e-1 -
  the report's figures (3.1e-4 / 1.0e-3 / 3.9e-7 / 0.78) reproduce. The pre-fix failure is therefore
  established arithmetically (the merged output comes out 1/l of the correct value once l > 1); the card
  revert-run is the manager's batch (item 2 below) with its expected signature.
- **No test module was run**: the only one the plan names is glm_tc_decode_parity_test itself, GPU-linked,
  with the plan's "No card time: the manager runs it on a T4" - every card run is the manager's (listed below).

## Brief checks

- **Correctness bugs: none found.** The test's shapes and indexing were checked against production, line for
  line: the two launches (tests/glm_tc_decode_parity_test.cu:225-232) match glimmer_attn.cu's
  glimmer_attn_decode_splitk exactly (TC: dim3(units, splits) x 32 at src/kernels/cuda/glimmer_attn.cu:201;
  warp: dim3(units*gqa, splits) x 32 at :208; the same ten arguments, fmt last). The partials indexing
  (tests:245-248, u*splits*stride + r*(2+hd)) matches the kernels' writes
  (include/maya/kernels/glimmer_decode_body.cuh:98,160) and the policy's stride
  (include/maya/kernels/glimmer_splitk.hpp:51), and the merge is the shared glm_splitk_merge_row
  (glimmer_splitk.hpp:63-74) - the same merge the production device kernel runs six lines over
  (glimmer_attn.cu:138-148). The two-span views (tests:203-209) satisfy the view contract
  (include/maya/kernels/glimmer_attn.hpp:48-55: the spans tile len, either may be empty), and position p
  resolves identically through the spans because both point into one contiguous allocation, so the host-side
  naive reference reads the one record the device read. The INT8 writer (tests:103-118) reproduces the
  library's quantisation exactly (glm_int8_quant_value / glm_int8_scale_from_amax, glimmer_attn.hpp:88-99:
  amax/127, the 2^-24 floor, the FP16 scale round, rtne, the +-127 clamp) and the reader (tests:119-129)
  glm_kv_load (glimmer_attn.hpp:103-113). The naive reference and the warp-vs-f64 bar (tests:130-150, 264)
  are the glimmer_attn_parity.cpp transcription the report claims - verified line against line
  (src/kernels/glimmer_attn_parity.cpp:37-97, :216: same record writers/reader, same f64 two-pass softmax,
  same 1e-5 * max(1, |want|)). q is given to both paths and the reference as the one FP16-rounded value
  (tests:170), so the TC path's FP16 staging of q is lossless and the comparison isolates the two paths'
  arithmetic - the report's simulation first-draft catch, held. The skip probe (tests:70-91) mirrors
  tc_device_ok (glimmer_attn.cu:92-119) branch for branch (CUDA major >= 7; HIP the gfx11/gfx12 gcnArchName
  lists; RDNA2-only builds false via MAYA_HAS_WMMA), so the T4 (sm_75) runs it and a no-matrix-core device
  returns 77 (ctest SKIP_RETURN_CODE). The empty-range inert partials (the mixed-lens case's short units at
  splits=3) are handled by both paths (glimmer_decode_body.cuh:99-103, 175-183) and ignored by the merge
  (glimmer_splitk.hpp:68-71, exp(-inf - m*) = 0), and the test exercises that shape (tests:314). The TC
  kernel's static shared totals ~33.5 KB (tests include 16x256 tiles of 2 B, 2 B, 4 B, 2 B and 4 B) - inside
  sm_75's 48 KB and RDNA's 64 KB workgroup limits (glimmer_decode_body.cuh:56-58's note). The chunk tiling
  was checked at the edges too: len=1 at splits=3 puts the single key in split 2 with splits 0-1 empty
  (glimmer_splitk.hpp:44-47), len=2 at splits=3 tiles [0,0) / [0,1) / [1,2) - both inert-and-exact cases the
  mixed case covers.
- **Feature OFF unchanged (byte-identical paths):** the diff is additive on every existing surface - one new
  test target inside the existing `if(MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP)` block's `if(MAYA_BUILD_TESTS)`
  guard (CMakeLists.txt:1180-1185); no existing target, source list or property changes; production code,
  serve/, engines/, runtime/ untouched. A non-GPU build, or a GPU build with tests off, sees no change.
- **Locks / threads / stdout:** the test is single-threaded and takes no locks; CHECK writes stderr, the
  per-case notes stdout, in one thread - no interleaving surface.
- **Generated files:** serve/qfn_engine.py not in the diff; nothing generated was touched, no extraction
  needed.
- **Tests really exercise the change:** both kernel bodies of the file 2ffaaaf4f fixed are launched over the
  one input (tests:224-233), each path's partials merged with the shared policy's merge (tests:241-250), and
  the two outputs compared element-wise against each other and against the f64 reference (tests:252-274);
  the pre-fix arithmetic fails the bar by ~150x (simulation re-run: 7.85e-1 vs 5e-3), so the test is not
  vacuous on the contract it pins. The battery covers every dimension the plan names (table below).
- **No paths outside the repo, no secrets:** none in the diff's code (grep for /data, /tmp, /opt, /home and
  credential words over the code diff: the only hit is the word "token" in a comment, tests:104). The report
  names the sanctioned toolchain paths in command lines - documentation, not code.
- **Commit hygiene:** two commits (5b3922a6f the test + registration, 863626011 the report), zero attribution
  trailers (Co-Authored-By / Claude-Session / Assisted-by / Signed-off: 0), plain long-form messages in the
  house style, named-path adds; the branch saguaro/q1-gl-tc-decode-parity-test is local, off
  saguaro/q1-gl1-2-placement's tip 2ffaaaf4f (merge-base verified). Pushing is the manager's job per the
  brief; the branch not being on the remote is not a finding.

## Plan conformance

The plan is prose, not numbered rows; each requirement clause it names, with the commits that satisfy it:

| # | Plan requirement | Status | Where |
|---|------------------|--------|-------|
| 1 | A ctest, label glimmer, GPU-linked | done | 5b3922a6f: CMakeLists.txt:1180-1185 (add_test, LABELS glimmer, SKIP_RETURN_CODE 77, TIMEOUT 600; linked maya_artifact + the GPU runtime target); re-verified: ctest Test #95, one of 25 glimmer-labelled tests |
| 2 | Runs the TC path and the warp path on the same FP16-precision ring inputs | done | tests/glm_tc_decode_parity_test.cu:224-233 (both bodies direct, the production launch shapes, the one device-resident input), :168-196 (FP16-precision values in every format, q included) |
| 3 | Keys 1, 2, 17, 2048, 2049; units over 2+ keys; rows 1 and 4; every K/V format | done | tests:307-314 (rows {1,4} x lens {1,2,17,2048,2049} at the production split counts, plus the production mixed-lens split shape - rows 4, per-unit lens 1/2/17/2048/2049, splits 3); the three shared formats at tests:295 - INT4-g32 is family-local (a different loader over the same bodies) and its scope is disclosed as an open question (REPORT §Open questions) |
| 4 | Compares them (bar from the existing attn parity tests) | done | the warp-vs-naive-f64 comparison carries glimmer_attn_parity's bar verbatim (tests:264 vs src/kernels/glimmer_attn_parity.cpp:216, same reference and codecs); the TC-vs-warp comparison (tests:267) carries a staging-aware 5e-3 because the TC path's FP16 P staging leaves ~1e-3 of legitimate gap - a 1e-5 bar there would fail correct code; the reading is disclosed for the manager's ruling (REPORT §Open questions) and simulation-backed (3.1e-4 / 1.0e-3 correct, 7.85e-1 pre-fix) |
| 5 | Must fail on the pre-fix code (revert 2ffaaaf4f locally to show it, then restore) | done | 5b3922a6f + REPORT §Tests run item 4: the header reverted locally, the test compile-checked against the pre-fix header under both toolchains (re-verified first-hand above), restored (hash match, tree clean); the failure shown arithmetically by the CPU simulation (re-run: pre-fix 7.85e-1 vs the 5e-3 bar; len=1 units pass even pre-fix, l = 1, so the long cases are the point); the card revert-run is the manager's batch item 2 with its expected signature - the plan's own "No card time" constraint puts every card run there |
| 6 | HIP syntax check clean | done | re-run first-hand: full tree 109/109 + 82/82 clean for gfx1201; the new test explicitly 1/1 clean (the tool's glob does not cover tests/ - the pre-existing gap every tests/*.cu shares) |
| 7 | No card time: the manager runs it on a T4 | done | no GPU binary, engine or nvidia-smi run by the coder or by this reviewer; the manager's batch is listed below |
| 8 | Commits on the local branch; plain messages, no attribution lines | done | 5b3922a6f, 863626011 on the local branch off q1-gl1-2-placement @ 2ffaaaf4f; 0 attribution trailers; the manager pushes |

The plan names no PLAN-UPDATE or RCA as binding.

Rules checked: VER-6 (the review's own conformance rule - this rules-checked line and the plan-conformance
table above); no other SPEC rule is touched (plans/arch-next/SPEC-saguaro.md is absent from this worktree; the
diff is a GPU test and its CMake registration - no runtime/engine/spec surface).

## Nits / observations (do not turn the verdict)

1. Failure-output volume: CHECK emits one stderr line per failing element (tests:52-61, 264-269) - the
   pre-fix revert run would print on the order of 16K lines per long case (~20 failing cases at rows=4).
   Capping to the first failure per case plus a count would keep the manager's log readable. Informational.
2. The TC-vs-warp bar's sizing comes from the CPU simulation, not a card (REPORT §Open questions): the T4
   run's printed worst gaps confirm the margin; it is one constant in run_case if the manager rules
   differently on the plan's single-bar reading.
3. The HIP tool's glob misses tests/ (pre-existing, every tests/*.cu): the new file was checked explicitly
   by the coder and re-checked by this reviewer; a tool follow-up would fold tests/*.cu into the default run.
4. The test launches the TC body direct for F32 although production routes F32 to the warp path (tests:229
   vs src/kernels/cuda/glimmer_attn.cu:197) - deliberate and disclosed (REPORT §Open questions): the body's
   contract is pinned for every format the shared loader reads, and with FP16-precision data the TC path's
   FP16 staging of F32 records is lossless.

## GPU / card work owed to the manager (not run here - none is a review item)

The report's batch stands, re-verified against the plan:

1. glm_tc_decode_parity_test on the T4, post-fix: expect PASS ("0 failed"); each case prints its worst
   TC-vs-warp and warp-vs-f64 gaps - expect the TC-vs-warp worst near 1e-3 (INT8) and the warp-vs-f64 worst
   near 1e-6. A SKIP (77) on the T4 would mean the probe is wrong (sm_75 runs the TC path).
2. The pre-fix failure check (the plan's "must fail on the pre-fix code"): git revert --no-commit 2ffaaaf4f
   (or git checkout 2ffaaaf4f~1 -- include/maya/kernels/glimmer_decode_body.cuh), rebuild
   glm_tc_decode_parity_test, run -> expect FAIL at every unit whose scores make l > 1 (deterministic at
   len >= 17; len=1 passes even pre-fix), the signature the merged output at 1/l of the correct value. Then
   restore (git checkout HEAD -- include/maya/kernels/glimmer_decode_body.cuh or git revert --abort),
   rebuild, re-run -> PASS.
3. Optional, if an AMD card joins the batch: the same two runs on a gfx11 / gfx12 card, and on an RDNA2-only
   build the test must SKIP (77), not fail.

REVIEW-RESULT.md the only file written and committed (the stale int-gl0a review it replaces was the previous
job's working file on this branch's lineage); no code/plan/config/test/fixture/generated file edited; the
pre-fix header was restored to its HEAD blob (hash verified); builds, logs and the fresh configure under the
gitignored scratch/ (review-build-cuda/, review_sm75_*.o); no GPU/engine/nvidia-smi run, no CUDA/HIP test
binary executed; relative paths only; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents; no questions
asked; no Co-Authored-By / Claude-Session / Assisted-by lines; no git add -A; tools/review_lint.py OK (rc 0).