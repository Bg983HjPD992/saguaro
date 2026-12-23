VERDICT: MERGE

# REVIEW-RESULT.md - qfn-mu8-one-cmake (re-review after the FIX-FIRST round): MU-8, one CMake for QFN incl. Metal (SAGUARO_BACKEND=metal; P4 item 5, 1.4.1)

Read-only re-review of `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (13 commits: the five MU-8 steps
c1e1b6ceb / 4423de159 / 9809f057b / 4e119c315 / 9c8e29e58 + the report 187261d08 + the prior FIX-FIRST review
61043fe28 + the five review fixes 7256a5b79 / 4db46b968 / f698ccf3e / 422724fc5 / 40bd99c6d + the FIX-REPORT
4853a80ba; 16 code files, +620/-398) in this worktree against PLAN-qfn-mu8-one-cmake.md, REPORT-qfn-mu8-one-cmake.md,
FIX-REPORT.md and the binding parent ref/PLAN-migration.md P4 item 5 (:260-262). Every plan-named check was re-run
first-hand by this review, CPU-only or compile-only: no GPU test binary, no engine run, no nvidia-smi/NVML load; the
two toolchain paths only as arguments to the plan-named tools; every log and capture under scratch/ (review2-*).

The prior review's one blocking finding (F1) and its four nits (N1-N4) are all fixed and verified below; nothing else
in the diff blocks. No BLOCKED.md: every coder-scope item is done, and the only work left is the manager's Mac/card
rounds, which the PLAN itself assigns to the manager ("the Mac card round ... is the manager's - write it down") and
which the coder wrote down (REPORT "Left to the manager" 1-4, FIX-REPORT). Verdict MERGE.

The good, first-hand verified this round: the one source list's membership is real - my own CUDA and HIP
compile-command diffs (base 712723e10 extracted via git archive to scratch/review2-base, both sides configured with
the builds' own lines) are byte-identical, 917/917 and 646/646; the 13 rewired CUDA targets build rc 0 (249 steps,
strata_core's device.cu / pinned.cu through nvcc sm_75); the HIP syntax check is rc 0 with the full sweep clean; the
CPU feature-OFF path configures + builds rc 0; the Metal branch configures on the Linux stand-in with the N4 Release
default restored (-O2 on the 20 Metal CXX/OBJCXX seats, an explicit Debug still winning) and the hook refusing metal
off macOS and any non-metal value by name; all three named test modules pass (19/19, 24/24, 42/42 - see below).
serve/qfn_engine.py and its generator are untouched; no locks/threads/stdout change; no secrets, no outside-repo
paths in code; the change surface is CMake + Python tooling + comments + tests only (no runtime/ engines/qfn/src/
include/ logic).

## The prior review's findings, re-verified fixed

### F1 (was blocking - correctness): Mac --compare's git-ref flow could not build a pre-MU-8 baseline - FIXED (7256a5b79)

The fix is in `other_root` (tools/maya_bench.py:1508-1521): inside the `engines/qfn` family branch, when THIS
build's cache carries `SAGUARO_BACKEND:<type>=metal`, the baseline checkout has no `engines/qfn/cmake/backend_metal.cmake`
(the one CMake's hook, new in MU-8) but DOES have `engines/qfn/metal/CMakeLists.txt` (the pre-MU-8 shape), the
baseline is configured from `engines/qfn/metal` instead of its engines/qfn; `cmake_target_for_program` then reads the
target from that project's own CMakeLists (strata), and the copied options (METAL_CPP_DIR, SAGUARO_GGML_DIR,
CMAKE_BUILD_TYPE) are the old project's own. Verified first-hand:

- The guard regex `^SAGUARO_BACKEND:\w+=metal$` (tools/maya_bench.py:1510) matches the real cache form
  `SAGUARO_BACKEND:STRING=metal` (scratch/review2-metal-nodbt/CMakeCache.txt:710) and does NOT match the empty
  `SAGUARO_BACKEND:STRING=` a Linux CUDA / CPU configure leaves (scratch/review2-cuda-after/CMakeCache.txt:973,
  scratch/review2-qfn-cpu/CMakeCache.txt:697) - so a Linux compare's pre-MU-8 baseline still configures engines/qfn
  under the copied SAGUARO_ENABLE_* switches, as ever. The scoping decision beyond the review's sketch (requiring a
  Metal cache so a Linux compare is not misroute-able) is sound and pinned by the guard test below.
- The docstring (tools/maya_bench.py:1474-1483) now says what the code does - the baseline's source folder is read
  from THIS build's cache, never the baseline's own, and the pre-MU-8 shape falls back to engines/qfn/metal; the
  prior review's false "(the cache's home is that folder either way)" is gone.
- tools/test_maya_bench_compare.py grows three strong cases (:292-333): the pre-MU-8 fallback (expect
  `-S wt/engines/qfn/metal`, `--target strata`, the copied options ride), a post-MU-8 baseline configured from
  engines/qfn (no fallback), and the Linux guard (no SAGUARO_BACKEND=metal in the cache -> engines/qfn kept). The two
  pre-MU-8-layout Mac tests keep passing. `tools/test_maya_bench_compare.py`: Ran 42 tests, OK (my run).
- The Saguaro-folder baseline (the early return at tools/maya_bench.py:1484-1486) is untouched.

### N1-N4 (nits) - all FIXED

- N1 (tools/gate/run.py:222-224, commit 4db46b968): the mac HOSTS "ci" string now names engines/qfn with
  -DSAGUARO_BACKEND=metal (.github/workflows/macos.yml:165), not the deleted engines/qfn/metal project. Data-table
  text only; no test pins the string.
- N2 (docs/RELEASE-CHECKS.md:17, commit f698ccf3e): check_non_linux's phase-1 set is now described as the
  `platform/` + `core/` sources of the Metal host sets in engines/qfn/cmake/qfn_host_sources.cmake, matching
  tools/check_non_linux.py:119-127 (the one source list since MU-8). Wording only.
- N3 (tools/build.py:20, commit 422724fc5): the --backend metal usage line now reads engines/qfn with
  -DSAGUARO_BACKEND=metal, matching the module docstring (:9-10). Usage text only; test_build_py re-run after: 19/19.
- N4 (engines/qfn/cmake/backend_metal.cmake:28-33, commit 40bd99c6d): the old metal/ project's Release default
  (`if(NOT CMAKE_BUILD_TYPE) set(CMAKE_BUILD_TYPE Release)`, 712723e10:engines/qfn/metal/CMakeLists.txt:36-38) is
  back, in the same position. Verified first-hand on the Linux stand-in, both ways: no -DCMAKE_BUILD_TYPE
  (scratch/review2-metal-nodbt, rc 0) -> 20 Metal CXX/OBJCXX compile entries at -O2 (the backend's Release flags),
  ggml's C entries at the toolchain default; -DCMAKE_BUILD_TYPE=Debug (scratch/review2-metal-debug, rc 0) -> the
  cache keeps Debug and no entry carries an -O flag (the default does not override an explicit type). The documented
  paths (saguaro.py:3662, macos.yml:165, gyro_parity.sh:7) all pass Release explicitly and are unchanged.

Observations (not findings): the test_bench.py:1466 comment's "configures the metal project" is terse but accurate
in context (the sentence above it names engines/qfn's CMake with SAGUARO_BACKEND=metal, MU-8). The Metal build's
STRATA_VERSION is now the tree's version where metal/'s project hardcoded "0.1.48-metal" - the load line's version
string changes on Metal; the coder documents it (REPORT manager note 1) and the plan says flags change on this step
(ref/PLAN-migration.md P4 item 5: "G1 + G3 (flags change, as P1 item 3)"). check_non_linux's phase-2 host set now
includes binding_selftest.cpp (the old `${S}/`-token parse missed it - a raw path in the old add_library); it compiles
in the non-Linux world like the rest of the set, and the coder flags it for the manager (REPORT open question 3).

## Plan conformance

Every numbered item PLAN-qfn-mu8-one-cmake.md requires (its own enumeration of ref/PLAN-migration.md P4 item 5 plus
the plan's check/report clauses), each verified first-hand by this review:

| # | item (PLAN) | state | evidence |
|---|-------------|-------|----------|
| 1 | engines/qfn/cmake/backend_metal.cmake | done (4423de159) | the file carries metal/'s old two parts (kernel tree mtl_rt / mtl_artifact / tests/*.cpp; engine strata_gpu_metal / strata_metal_host / strata_metal_kernels / strata -> saguaro-qfn / the ctest entries) over the one list; hook at engines/qfn/CMakeLists.txt:112-121 (after the stamp block, before the GPU sections); my stand-in configure rc 0, every target lands (scratch/review2-metal-nodbt) |
| 2 | one source list | done (c1e1b6ceb) | engines/qfn/cmake/qfn_host_sources.cmake (new, 140 lines); the CUDA / HIP targets assemble from it (engines/qfn/CMakeLists.txt:844, 964, 1147, 1350, 1396, 1417, 1430, 1443, 1472, 2322, 2327, 2333, 2359, 2375, 2381); membership unchanged - my byte-identical CUDA 917/917 + HIP 646/646 compile-command diffs prove it; Metal side assembles the same sets (backend_metal.cmake:148-165) |
| 3 | saguaro.py's Metal set-up on it | done (9809f057b) | saguaro.py:3661-3662 configures -S engines/qfn -DSAGUARO_BACKEND=metal into build-metal/qfn (folder, target strata -> saguaro-qfn, stamp, metal-cpp download, bench/baseline logic unchanged); tools/test_build_py.py's MetalLines pins the new line (:283-284) - 19/19 OK on my run |
| 4 | delete QM/CMakeLists.txt + its stamp plumbing | done (4423de159) | engines/qfn/metal/CMakeLists.txt deleted (254 lines); the stamp now comes from the one tree's block above the hook (engines/qfn/CMakeLists.txt:100-106) - compiled into the Metal build, empty = "unknown" as before |
| 5 | CUDA/HIP flags byte-identical, diff in the report | done | report section "The CUDA + HIP compile-command diff"; re-verified independently by this review: CUDA 917/917 and HIP 646/646 entries byte-identical after normalizing the build dir + source root (scratch/review2-cuda-diff-result.txt, scratch/review2-hip-diff-result.txt; base tree extracted via git archive, both sides configured with the builds' own lines) |
| 6 | Linux CPU/CUDA/HIP configure + build checks | done | re-run by this review: CPU - top configure rc 0 (scratch/review2-cpu) + engines/qfn standalone rc 0 (scratch/review2-qfn-cpu) + strata-gguf / strata-plan build rc 0; CUDA - top configure rc 0 before and after + the 13 rewired targets build rc 0 (249 steps incl. strata_core's device.cu / pinned.cu through nvcc sm_75; scratch/review2-cuda-build.log); HIP - the syntax check's configure + the full sweep, rc 0 (below) |
| 7 | the macOS configure as far as it runs here | done | re-run by this review: -DSAGUARO_BACKEND=metal on Linux refuses cleanly ("builds on macOS only", backend_metal.cmake:21-23); -DSAGUARO_BACKEND=cuda refused by name (CMakeLists.txt:115-118); the full stand-in configure rc 0 with the N4 Release default (-O2 on the Metal seats) and an explicit Debug winning (scratch/review2-metal-nodbt.log, scratch/review2-metal-debug.log) |
| 8 | the Mac card round written down for the manager | done | report "Left to the manager" 1-4 + FIX-REPORT "Left to the manager" 1-3: the stock --update build + GS stamp + G1/G3 (with the STRATA_VERSION string note and the F1 git-ref note), the macOS ctest + parity herd, the CUDA/HIP card gates and full card-host builds - nothing GPU was run here (list repeated below) |
| 9 | Commit; REPORT | done | 5 step commits + the report 187261d08 + the prior review 61043fe28 + 5 fix commits + the FIX-REPORT 4853a80ba on saguaro/q1-qfn-mu8-one-cmake; REPORT + FIX-REPORT match the tree (file list, commits, test numbers all re-verified) |

Parent-plan items the PLAN scopes out of this step (not rows above - noted so the manager sees them; the coder
surfaced both as open questions, as the plan's "write it down" pattern asks). These are manager / macOS-side work,
not coder-scope code items, and none is runnable on this Linux box:

- "macOS ctest of L0/L1" (ref/PLAN-migration.md P4 item 5 :261; ref/DESIGN-metal-unify.md): needs macOS binaries and
  the top project's suite under a metal backend. The PLAN's own macOS line is "the macOS configure as far as it runs
  here" (the coder's stand-in configure, row 7) and "the Mac card round ... is the manager's - write it down"; the
  Metal branch's own three ctest entries (runtime_hello, host_sampler_test, slot_logit_bias_test -
  backend_metal.cmake:104-119) carry over and are listed for the manager. REPORT open question 2 carries the
  suite-on-macOS item to the manager with the D-048 / CI-merge note.
- The top-level SAGUARO_BACKEND + MAYA_ENABLE_METAL removal (ref/DESIGN-metal-unify.md section 5): the PLAN scopes
  the switch to engines/qfn's one CMake ("saguaro.py's Metal set-up on it" - saguaro.py configures engines/qfn
  directly), and the top-level removal takes maya-metal (GLM) with it - GLM's move to add_saguaro_engine is P7.
  REPORT open question 1 carries it; the Mac's build-folder layout and the bench/baseline folder logic stay untouched.
- The macos.yml job merge into one metal job: not in the PLAN; the qfn-metal job follows the one CMake (verified,
  .github/workflows/macos.yml:165) and builds + runs its no-GPU tests as before.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this tree - no plans/ dir; the diff adds
no runtime/engine/spec surface - CMake, Python tooling, comments and tests only).

## The plan-named checks, re-run first-hand here (all CPU-only / compile-only; no GPU touched)

- CUDA compile-command diff (my own: base 712723e10 extracted to scratch/review2-base via git archive, both sides
  configured with the build's own top-project QFN line - Release, MAYA_ENABLE_CUDA=ON, sm_75, nvcc 13.1 at
  /usr/local/cuda-13.1, CUDAToolkit_ROOT, the pin's llama.cpp, -DSAGUARO_QFN=ON, -DCMAKE_EXPORT_COMPILE_COMMANDS=ON):
  917 before / 917 after -> BYTE-IDENTICAL (scratch/review2-cuda-diff-result.txt; the only cache delta is the new
  inert SAGUARO_BACKEND entry).
- CUDA subset build: the 13 rewired targets (strata_core incl. the .cu seats through nvcc sm_75, strata_mem,
  strata_serve, strata_conv, strata_exec, strata_spec, strata_turbo, strata_sched, strata_platform, strata_obs,
  strata_model, strata-plan, strata-gguf) rc 0, 249 steps (scratch/review2-cuda-build.log). The full engine build
  stays card-host territory (the report says the same).
- HIP syntax check (the harness command, gfx1201, -j 16): rc 0 - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56,
  models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles
  clean for gfx1201" (scratch/review2-hip-check2.log + .rc; the first run's log was complete but the host cut the
  wrapper right after the tool finished, so it was re-run to capture the rc - same clean line).
- HIP compile-command diff (my own: the base tree through the syntax tool's own configure line,
  scratch/review2_hip_capture.py): 646 before / 646 after -> BYTE-IDENTICAL (scratch/review2-hip-diff-result.txt).
- CPU feature-OFF path: top configure rc 0 (scratch/review2-cpu) + engines/qfn standalone rc 0
  (scratch/review2-qfn-cpu) + strata-gguf / strata-plan build rc 0 (scratch/review2-qfn-cpu-build.log).
- tools/test_build_py.py: Ran 19 tests, OK. tools/test_check_non_linux.py: Ran 24 tests, OK (the new
  qfn_host_sources parse, incl. the missing-set refusal, exercised by the updated fixtures).
  tools/test_maya_bench_compare.py: Ran 42 tests, OK (the three new F1 cases).
- The Metal hook on Linux: metal refused ("SAGUARO_BACKEND=metal builds on macOS only"), a bogus value refused by
  name with the SAGUARO_ENABLE_* pointer; the N4 Release default restored (scratch/review2-metal-nodbt: -O2 on the
  20 Metal seats; scratch/review2-metal-debug: Debug kept, no -O flag).
- serve/qfn_engine.py + tools/saguaro/extract_qfn_engine.py: untouched (empty git diff over both; no file under
  serve/ changed). No locks/threads/stdout change (the diff is CMake, Python tooling, comments and tests; no
  runtime/ engines/qfn/src/ include/ logic). No secrets, no outside-repo paths in code (the two toolchain paths only
  as arguments to the plan-named tools).

## GPU / Mac tests left to the manager (nothing GPU was run here)

1. The Mac card round (the plan's): the stock `./saguaro.sh --update` through the new configure (build-metal/qfn,
   target strata -> saguaro-qfn), the GS stamp, then G1 (greedy-identical on the Mac's fixed set: short, 32K, 120K,
   picture) and G3. The F1 git-ref baseline fix (7256a5b79) is verified above, so a git-ref G3 arm against a
   pre-MU-8 tag (1.4.0-beta.16 and older) builds the baseline through its engines/qfn/metal project again. The
   STRATA_VERSION note stands (the load line's version string changes on Metal; the plan says flags change here).
2. macOS ctest of the Metal branch (runtime_hello needs a Metal device; host_sampler_test, slot_logit_bias_test are
   CPU) and the parity herd (metal/tests/*) on a real Mac; the qfn-metal CI job exercises the configure on GitHub's
   runners. The whole-L0/L1-suite-on-macOS item is REPORT open question 2 (the D-048 / CI-merge integration).
3. The CUDA / HIP card gates (G0/G1/G3 on the T4 box / the R9700) and the full CUDA/HIP engine builds on the card
   hosts - this review ran configure + a 13-target subset + the syntax sweep only; the compiled code cannot have
   changed (byte-identical compile commands), so the gates are confirmation, not discovery.