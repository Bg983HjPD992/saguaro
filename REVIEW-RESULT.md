VERDICT: FIX-FIRST

# REVIEW-RESULT.md - qfn-mu8-one-cmake: MU-8, one CMake for QFN incl. Metal (SAGUARO_BACKEND=metal; P4 item 5, 1.4.1)

Read-only review of `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (6 commits: the five steps
c1e1b6ceb / 4423de159 / 9809f057b / 4e119c315 / 9c8e29e58 + the report 187261d08; 15 files, +674/-390) in this
worktree against PLAN-qfn-mu8-one-cmake.md, REPORT-qfn-mu8-one-cmake.md and the binding ref they name
(ref/PLAN-migration.md P4 item 5 :260-262). Every plan-named check was re-run first-hand by this review, CPU-only
or compile-only: no GPU test binary, no engine run, no nvidia-smi/NVML load; the two toolchain paths only as
arguments to the plan-named tools; every log and capture under scratch/ (review-*). Verdict FIX-FIRST on one
correctness finding (F1): the Mac `--compare` git-ref flow cannot build a pre-MU-8 baseline any more - the very
round (G3 against the previous release tag) the plan hands the manager. The fix is small and scoped to
tools/maya_bench.py + its test; nothing else in the diff blocks. No BLOCKED.md: F1 is a coder-fixable code change,
not a manager action, a missing tool or a scope decision.

The good, first-hand verified: the one source list's membership is real - my own CUDA and HIP compile-command
diffs (base tree extracted from git history, configured with the builds' own lines) are byte-identical, 917/917
and 646/646; the Metal branch configures on the Linux stand-in with strata_metal_host's 62 objects exactly the
old SAGUARO_METAL_HOST_SOURCES set entry by entry; the hook refuses metal off macOS and any non-metal value by
name; both test modules pass. serve/qfn_engine.py and its generator are untouched (git diff over serve/ and
tools/saguaro/extract_qfn_engine.py is empty); no locks/threads/stdout change (CMake/Python tooling and comments
only); no secrets, no outside-repo paths in code.

## Findings

### F1 (blocking - correctness): Mac --compare's git-ref flow cannot build a pre-MU-8 baseline; the diff's own docstring update claims it can

MU-8 moves the Mac engine's cache home: saguaro.py:3661-3662 now configures `-S engines/qfn
-DSAGUARO_BACKEND=metal` into build-metal/qfn (verified: a fresh metal configure's CMakeCache.txt carries
CMAKE_HOME_DIRECTORY=<root>/engines/qfn, scratch/review-metal/CMakeCache.txt). tools/maya_bench.py's other_root
takes the baseline's source folder from THAT cache's home - `rel = Path(home)...relative_to(here)`
(tools/maya_bench.py:1499-1501) - and configures "the same subproject of the other checkout"
(:1521, `-S wt/<rel>`). For a pre-MU-8 baseline - whose Mac engine is built by engines/qfn/metal's own project,
now deleted there too - that lands on the baseline's engines/qfn:

- the copied `-DSAGUARO_BACKEND=metal` is an unknown option there (the hook is new in this branch) and is ignored;
- the baseline's engines/qfn has no `strata` target on macOS: the executable is inside the
  `if(SAGUARO_ENABLE_CUDA OR SAGUARO_ENABLE_HIP)` gate (712723e10:engines/qfn/CMakeLists.txt:1462, 2-space
  indent; the gate opens at :824), and a Mac configure has neither switch on;
- `cmake_target_for_program` still returns "strata" for it (the textual parse of
  wt/engines/qfn/CMakeLists.txt finds `set_target_properties(strata PROPERTIES OUTPUT_NAME saguaro-qfn)` at
  712723e10:engines/qfn/CMakeLists.txt:1466 regardless of the gate), so the build runs and dies with
  "ninja: unknown target 'strata'" (tools/maya_bench.py:1521-1526 raises).

This breaks the G3 round's baseline build exactly as the plan hands it over: tools/gate/g3.py:21-22 -
"--g3-baseline: the other build: maya_bench --compare's spec (a Saguaro folder or a git ref of this repo)" - and
the nightly line g3.py:12 names (`saguaro.py --config ... --bench --compare <baseline> --bench-rounds N`). The
previous release against the next Mac G3 round is a pre-MU-8 tag (1.4.0-beta.16 and older), and the git-ref form
is the mechanism PLAN-g3-baseline-tag-build built (the 1.3.13 lesson this diff's own comment cites). Before MU-8
the flow worked: the cache home was engines/qfn/metal, so rel pointed at the baseline's own metal project.
Post-MU-8 baselines are unaffected (the copied -DSAGUARO_BACKEND=metal is honoured by their hook) - the breakage
window is precisely this release vs an older tag.

Two aggravators: the docstring this diff updated (tools/maya_bench.py:1475-1477) now asserts "(the cache's home
is that folder either way)" - false for this case, rel comes from the CURRENT tree's cache, never the baseline's;
and tools/test_maya_bench_compare.py was not touched - its Mac test (:253-270) models only the pre-MU-8 cache
layout (home=engines/qfn/metal), so nothing covers the new home, and the test suite cannot see the regression.

Fix sketch (small, scoped): in other_root, when rel is engines/qfn and the baseline checkout has no
engines/qfn/cmake/backend_metal.cmake but does have engines/qfn/metal/CMakeLists.txt (the pre-MU-8 shape), take
engines/qfn/metal as the subproject instead - cmake_target_for_program already reads whichever CMakeLists it is
given, and the copied options (METAL_CPP_DIR, SAGUARO_GGML_DIR, CMAKE_BUILD_TYPE) are the old project's own;
SAGUARO_BACKEND=metal is a harmless unknown cache entry there. Add one test_maya_bench_compare case: current
cache home=engines/qfn (post-MU-8) + a baseline worktree carrying only metal/CMakeLists.txt -> expect
-S wt/engines/qfn/metal and --target strata; and correct the :1475-1477 docstring to say what the code does.
(A Saguaro-folder baseline - the early return at tools/maya_bench.py:1481-1482 - is unaffected, so if the
manager's Mac round uses installed releases only, the blast radius is the git-ref form; the finding stands
because the tool documents and the gate names that form.)

### N1 (nit, comment-only): tools/gate/run.py:222-224 - the mac HOSTS entry's "ci" string still says the qfn-metal job "builds and links engines/qfn/metal"; the job now configures engines/qfn with -DSAGUARO_BACKEND=metal (.github/workflows/macos.yml:165). Manager-facing data table, no behaviour.

### N2 (nit, comment-only): docs/RELEASE-CHECKS.md:17 still describes check_non_linux as parsing "engines/qfn/metal's host list"; the list is now engines/qfn/cmake/qfn_host_sources.cmake (tools/check_non_linux.py:116-127).

### N3 (nit, comment-only): tools/build.py:20 - the --backend metal usage line still reads "engines/qfn/metal (the setup's Metal path)"; the module docstring above it was updated (:9-10) but the usage line was not.

### N4 (nit, behaviour on an undocumented hand path): engines/qfn/cmake/backend_metal.cmake:25-31 does not carry the old project's Release default (712723e10:engines/qfn/metal/CMakeLists.txt:36-38, `if(NOT CMAKE_BUILD_TYPE) set(CMAKE_BUILD_TYPE Release)`). A hand `cmake -S engines/qfn -DSAGUARO_BACKEND=metal` without -DCMAKE_BUILD_TYPE now gets unoptimized Metal flags where metal/ alone defaulted to Release. Every documented path passes Release explicitly (saguaro.py:3662, .github/workflows/macos.yml:165, engines/qfn/metal/tests/gyro_parity.sh:7), so this only bites an undocumented invocation.

Observations (not findings): backend_metal.cmake:221 drops the old link list's duplicated strata_metal_kernels
entry (old: `strata_metal_kernels strata_metal_host strata_metal_kernels`) - harmless. The Metal build's
STRATA_VERSION changes from the old project's hardcoded "0.1.48-metal" to the tree's 0.1.49.2
(engines/qfn/CMakeLists.txt:93; the load line's version string changes) - the coder documents it (REPORT open
question / manager note), the plan's byte-identity requirement is CUDA/HIP (verified identical below), and the
plan itself says flags change on this step (ref/PLAN-migration.md P4 item 5: "G1 + G3 (flags change, as P1
item 3)").

## Plan conformance

Every numbered item PLAN-qfn-mu8-one-cmake.md requires (its own enumeration of ref/PLAN-migration.md P4 item 5
plus the plan's check/report clauses), each verified first-hand by this review:

| # | item (PLAN) | state | evidence |
|---|-------------|-------|----------|
| 1 | engines/qfn/cmake/backend_metal.cmake | done (4423de159) | the file carries metal/'s old two parts over the one list; hook at engines/qfn/CMakeLists.txt:112-120 (after the stamp block, before the GPU sections); my stand-in configure rc 0, every target lands (scratch/review-metal: mtl_rt, mtl_artifact, strata_gpu_metal, strata_core_metal, strata_metal_host, strata_metal_kernels, strata -> saguaro-qfn, the tests/*.cpp glob programs) |
| 2 | one source list | done (c1e1b6ceb) | engines/qfn/cmake/qfn_host_sources.cmake (new); the CUDA/HIP targets assemble from it (engines/qfn/CMakeLists.txt:844, 964, 1147, 1350, 1396, 1417, 1430, 1443, 1472, 2322, 2327, 2333, 2359, 2375, 2381); membership unchanged - my byte-identical CUDA 917/917 + HIP 646/646 compile-command diffs prove it; Metal side 62/62 == the old SAGUARO_METAL_HOST_SOURCES set + binding_selftest.cpp, entry by entry (scratch/review_metal_set.py) |
| 3 | saguaro.py's Metal set-up on it | done (9809f057b) | saguaro.py:3661-3662 configures -S engines/qfn -DSAGUARO_BACKEND=metal into build-metal/qfn (folder, target, stamp, metal-cpp download, bench/baseline logic unchanged); tools/test_build_py.py's MetalLines pins the new line - 19/19 OK on my run |
| 4 | delete QM/CMakeLists.txt + its stamp plumbing | done (4423de159) | engines/qfn/metal/CMakeLists.txt deleted; the stamp now comes from the one tree's block above the hook (engines/qfn/CMakeLists.txt:96-103) - compiled into the Metal build, empty = "unknown" as before |
| 5 | CUDA/HIP flags byte-identical, diff in the report | done | report section "The CUDA + HIP compile-command diff"; re-verified independently by this review: CUDA 917/917 and HIP 646/646 entries byte-identical after normalizing the build dir + source root (scratch/review-cuda-diff-result.txt, scratch/review-hip-diff-result.txt; base tree extracted from git history, both sides configured with the builds' own lines); the report's own saved artifacts re-diffed from scratch/cuda-before|after - identical |
| 6 | Linux CPU/CUDA/HIP configure + build checks | done | re-run by this review: CPU - top configure rc 0 (scratch/review-cpu) + engines/qfn standalone rc 0 (scratch/review-qfn-cpu) + strata-plan/strata-gguf build rc 0; CUDA - top configure rc 0 before and after + 13 rewired targets build rc 0 (249 steps incl. strata_core's device.cu/pinned.cu through nvcc sm_75; scratch/review-cuda-build.log); HIP - the syntax check's configure + the full sweep, rc 0 (below) |
| 7 | the macOS configure as far as it runs here | done | re-run by this review: -DSAGUARO_BACKEND=metal on Linux refuses cleanly ("builds on macOS only", engines/qfn/cmake/backend_metal.cmake:21-23); -DSAGUARO_BACKEND=cuda refused by name (engines/qfn/CMakeLists.txt:115-118); the full stand-in configure rc 0 with the host set, ctest entries (runtime_hello, host_sampler_test, slot_logit_bias_test) and the saguaro-qfn output name verified (scratch/review-metal-configure.log + the checks above) |
| 8 | the Mac card round written down for the manager | done | report "Left to the manager" 1-4: the stock --update build + GS stamp + G1/G3 (with the STRATA_VERSION string note), the macOS ctest + parity herd, the CUDA/HIP card gates, the full card-host builds - nothing GPU was run here (list repeated below) |
| 9 | Commit; REPORT | done | 5 step commits + the report commit 187261d08 on saguaro/q1-qfn-mu8-one-cmake; REPORT-qfn-mu8-one-cmake.md matches the tree (file list, commits, test numbers all re-verified) |

Parent-plan items the PLAN scopes out of this step (not rows above - noted so the manager sees them; the coder
surfaced both as open questions, as the plan's "write it down" pattern asks):

- "macOS ctest of L0/L1" (ref/PLAN-migration.md P4 item 5 :261; ref/DESIGN-metal-unify.md :366-368): needs macOS
  binaries and the top project's suite under a metal backend; the PLAN's own macOS line is "the macOS configure
  as far as it runs here" and every Mac-side round is the manager's. The Metal branch's own three ctest entries
  carry over (verified). REPORT open question 2 carries it to the manager with the D-048/CI-merge note.
- The top-level SAGUARO_BACKEND + MAYA_ENABLE_METAL removal (ref/DESIGN-metal-unify.md :351-352): the PLAN scopes
  the switch to engines/qfn's one CMake ("saguaro.py's Metal set-up on it" - saguaro.py configures engines/qfn
  directly), and the top-level removal takes maya-metal (GLM) with it - GLM's move to add_saguaro_engine is P7
  (DESIGN :360-361). REPORT open question 1 carries it; the Mac's build-folder layout and the bench/baseline
  folder logic stay untouched either way.
- The macos.yml job merge into one metal job (DESIGN :372-373): not in the PLAN; the qfn-metal job follows the
  one CMake (verified, .github/workflows/macos.yml:165) and builds + runs its no-GPU tests as before.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this tree - no plans/ dir; the diff
adds no runtime/engine/spec surface - CMake, Python tooling and comments only).

## The plan-named checks, re-run first-hand here (all CPU-only / compile-only; no GPU touched)

- CUDA compile-command diff (my own: base 712723e10 extracted to scratch/review-base via git archive, both sides
  configured with the build's own QFN line - Release, MAYA_ENABLE_CUDA=ON, sm_75, nvcc 13.1, the pin's llama.cpp,
  -DSAGUARO_QFN=ON): 917 before / 917 after -> BYTE-IDENTICAL (scratch/review-cuda-diff-result.txt; the only
  cache delta is the new inert SAGUARO_BACKEND entry).
- CUDA subset build: the 13 rewired targets (strata_core incl. the .cu seats through nvcc sm_75, strata_mem,
  strata_serve, strata_conv, strata_exec, strata_spec, strata_turbo, strata_sched, strata_platform, strata_obs,
  strata_model, strata-plan, strata-gguf) rc 0, 249 steps (scratch/review-cuda-build.log). The full engine build
  stays card-host territory (the report says the same).
- HIP syntax check (the harness command): rc 0 - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of
  35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for
  gfx1201" (scratch/review-hip-check.log) - the report's numbers exactly.
- HIP compile-command diff (my own: the base tree through the syntax tool's own configure line, scratch/hip_capture_base.py):
  646 before / 646 after -> BYTE-IDENTICAL (scratch/review-hip-diff-result.txt).
- tools/test_build_py.py: Ran 19 tests, OK. tools/test_check_non_linux.py: Ran 24 tests, OK (the new qfn_host_sources
  parse, incl. the missing-set refusal, exercised by the updated fixtures).
- The Metal hook on Linux: metal refused ("SAGUARO_BACKEND=metal builds on macOS only"), a bogus value refused by
  name with the SAGUARO_ENABLE_* pointer; the default (feature OFF) standalone configure rc 0 and strata-plan +
  strata-gguf build rc 0 (scratch/review-qfn-cpu*).
- The Metal branch's configure on the stand-in toolchain (the coder's scratch/metal-parse toolchain, fresh build
  dir scratch/review-metal): rc 0; strata_metal_host's 62 objects == the old host set entry by entry, step_metal.cpp
  in, step_cuda.cpp / conv_chunks.cpp / nv_defaults.cpp / dflash2.cpp out; the three ctest entries; strata ->
  saguaro-qfn; the tests/*.cpp glob programs present.
- serve/qfn_engine.py + tools/saguaro/extract_qfn_engine.py: untouched (empty git diff over both).

## GPU / Mac tests left to the manager (nothing GPU was run here)

1. The Mac card round (the plan's): the stock `./saguaro.sh --update` through the new configure (build-metal/qfn,
   target strata -> saguaro-qfn), the GS stamp, then G1 (greedy-identical on the Mac's fixed set: short, 32K,
   120K, picture) and G3. Read F1 before the G3 arm if the baseline is a git ref older than this branch.
2. macOS ctest of the Metal branch (runtime_hello needs a Metal device; host_sampler_test, slot_logit_bias_test
   are CPU) and the parity herd (metal/tests/*) on a real Mac; the qfn-metal CI job exercises the configure on
   GitHub's runners.
3. The CUDA / HIP card gates (G0/G1/G3 on the T4 box / the R9700) and the full CUDA/HIP engine builds on the card
   hosts - this review ran configure + a 13-target subset + the syntax sweep only; the compiled code cannot have
   changed (byte-identical compile commands), so the gates are confirmation, not discovery.