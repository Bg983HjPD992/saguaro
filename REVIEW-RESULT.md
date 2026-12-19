# REVIEW-RESULT - ci-metal-configure: MERGE-WITH-NITS

VERDICT: MERGE-WITH-NITS

Read-only review of `git diff 18591cb07eb5b6fed350b97a92ca15b5991c6d66..HEAD` (3 commits: 0fdbb1fa9, e211a07e1,
4be8b4754; 6 files, +700/-12) against PLAN-ci-metal-configure.md and REPORT-ci-metal-configure.md. Every
load-bearing claim re-verified first-hand, not taken on the report's word. CPU only throughout: no GPU, no engine,
no nvidia-smi, no CUDA/HIP binaries; the only programs run were cmake configure, -fsyntax-only passes, the two
named test modules, and the tree's own lints.

## What the change is

The beta.6 class (a shared header - p8-one-sampler's `saguaro/sample/chain.hpp` at engines/qfn/
include/strata/kernels/sampler.hpp:23 - whose include directory engines/qfn/metal/CMakeLists.txt never gave
strata_metal_host) reached the Mac gate twice-adjacent; Linux cannot compile Objective-C++/Metal but can configure
the project with a stub toolchain and syntax-check every plain C++ source under the flags CMake generated for the
Mac build. New tool tools/check_metal_cxx.py (configure + -fsyntax-only, skips named never hidden, fresh
tempfile.mkdtemp under the tree's scratch/ per run), its test module, the beta.6 fix restored by cherry-pick, and
the wiring: the gate's second pre-check, docs/RELEASE-CHECKS.md, one env-allowlist line.

## Verification (first-hand)

- The fix (0fdbb1fa9) is a faithful `cherry-pick -x` of 9ec794c47: the CMakeLists hunk is byte-identical (diff of
  the two `git show` outputs differs only by the cherry-pick trailer), author and message kept. 9ec794c47 is NOT
  an ancestor of the base 18591cb07 and its parent IS 18591cb07 (`git log -1 --format=%P 9ec794c47`), confirming
  the report's disclosed deviation: the break was live in the tree as found, no revert was needed, the proof ran
  on the tree as found.
- The include path added (engines/qfn/metal/CMakeLists.txt:155, `${SAGUARO_ROOT}/../../runtime/sample/include`)
  resolves to the repo's runtime/sample/include - the same directory engines/qfn/CMakeLists.txt:69 gives the
  CUDA/HIP build (`${CMAKE_CURRENT_SOURCE_DIR}/../../runtime/sample/include` from engines/qfn); the directory
  exists and carries saguaro/sample/chain.hpp.
- All four beta.6 sources reach chain.hpp through sampler.hpp: verify.cpp and mtp.cpp include it directly;
  mtp_pass.cpp via strata/core/mtp.hpp:27; prefill.cpp via mtp.hpp (include-graph BFS re-run). The check's
  missing-header classifier (tools/check_metal_cxx.py:97) matches both gcc's and clang's wordings (re-checked
  against the regex by hand).
- The check re-run on the real tree: configure OK, 54 entries (strata_metal_host 51, mtl_rt 3), 51 checked,
  3 skipped by name (mtp.cpp and native_expert.cpp for ggml.h with no checkout, mtl_rt.mm for Objective-C++),
  rc 0 - exactly the report's post-restore numbers, and no work folder left under scratch/ afterwards.
- tools.test_check_metal_cxx: 11 OK (re-run, the report's number). The fixtures are end-to-end: they run the real
  configure + syntax pipeline against mini repos, so the beta.6 shape failing (naming the header, verify.cpp and
  the beta.6 class), the fixed shape passing, the ggml skip/compile pair, the Apple-header discipline (FAIL
  unlisted, SKIP listed), the unlisted .mm FAIL, the renamed-target FAIL, the broken-configure FAIL and the
  parallel-scratch rule (TwoRunsAtOnce, two real threads at a barrier) all exercise the tool, not a mock of it.
- tools.test_release_gate: 157 OK (re-run, the report's number); the gate's new pre-check block
  (tools/release_gate.py:2237-2248) sits after the --dry-run return (:2203-2224) and before run_host (:2249),
  mirrors the check_non_linux block (:2225-2236) exactly, and refuses with exit 2 naming the class.
- The env-allowlist line (config/env_reads_allow.txt:2253): tools/check_env_ban.py rc 0 ("3148 reads, all in the
  allowlist"), and the diff carries that one line and nothing else in the file.
- "No merge script exists in this tree" (the report's disclosed deviation on the plan's "scripted merge's checks"
  wording): confirmed - no merge script under tools/ or elsewhere (git ls-files grep), no MERGE-STATUS.md /
  .merge-rc tracked; the merge driver is the manager's external one. The check does ride every merge-time path the
  tree has: tools/run_tests.py discovers every test_*.py under tools/ (tools/run_tests.py:31-32,48), tests.yml's
  tools step runs it, and the release check's "Python suites (always)" runs the full tools suite
  (docs/RELEASE-CHECKS.md:156).
- rename_upstream --check re-run: 34 files would change - none of them this branch's (the branch's six files carry
  no finding except docs/RELEASE-CHECKS.md:16's `strata::`, which the pre-existing exception at
  tools/saguaro/rename_rules.py:308 keeps, reported informationally; the report's claim holds). The 34 are the
  base's, as REPORT-int-14g recorded.
- No test changed from answered to refused/fails and no assertion weakened: the diff adds one new test module and
  touches no existing test; test_release_gate is untouched.
- Generated files: serve/qfn_engine.py not in the diff. No locks added; the tool's threads write no stdout -
  results are collected via ex.map and printed on the main thread in order (tools/check_metal_cxx.py:304-310), and
  the gate prints the subprocess output as one block (tools/release_gate.py:2243), so no line interleaving.
- Behaviour with nothing new in play is unchanged: the change is additive (a new tool + test, one CMake include
  line that IS the fix, a pre-check appended after the existing one, a docs row, one allowlist line); the
  check_non_linux block and its ordering are untouched.
- No secrets, no paths outside the repo from the tool (work confined to the tree's scratch/ via
  tools/check_metal_cxx.py:107-111; the only external read is the allowlisted $SAGUARO_GGML_DIR). No attribution
  lines in any of the three commit bodies (grepped). No push from this worktree.
- Not re-run here (out of this review's scope, disclosed): the report's full tools-suite run (3728 tests, 4
  failures, 3 of them the base's) - the two modules the report names were re-run instead; the as-found (bug-live)
  proof run itself, which would need the base tree checked out - its shape is pinned by
  test_the_beta6_shape_fails_naming_the_header and its inputs (the base CMakeLists lacking the line, sampler.hpp:23,
  the four sources' include chains) were each verified against the tree.

## Findings

No correctness bugs found. No blocking finding.

Nits (non-blocking, no action owed by the coder):

- N1. The gate's pre-check block (tools/release_gate.py:2237-2248) has no unit coverage - it mirrors
  check_non_linux's block, which is equally uncovered (test_release_gate covers the pure parts only); disclosed
  at REPORT-ci-metal-configure.md:103-105. A real gate run reaches it after --dry-run and before any host is
  touched (verified by read above).
- N2. The plan's "scripted merge's checks" has no in-tree script to wire into (verified); the check landed on the
  tree's merge-time paths (tools suite via run_tests.py/tests.yml, RELEASE-CHECKS.md:17's "fails here before the
  merge") and the report hands the manager the one-liner for an external merge driver's own list
  (REPORT-ci-metal-configure.md:78-82,114). Correct handling of a plan wording the tree cannot carry; recorded
  here so the manager sees it at merge time.
- N3. The test fixtures write their mini repos to the system temp dir (tempfile.TemporaryDirectory, e.g.
  tools/test_check_metal_cxx.py:136), not under scratch/ - the house pattern (test_check_non_linux.py does the
  same); the runtime tool itself is confined to the tree's scratch/ and pinned by TwoRunsAtOnce.
- N4. docs/RELEASE-CHECKS.md:158's "2371 tests" figure in the tools-suite prose predates this branch (the report's
  run counted 3728); stale doc, not this diff's to fix.

## Plan conformance

The PLAN is one paragraph of requirements; each item below, with the commit that carries it.

| # | PLAN item | Status |
|---|-----------|--------|
| 1 | CONFIGURE engines/qfn/metal's CMake with a stub toolchain/flag that skips the Metal-only languages | done - e211a07e1 (tools/check_metal_cxx.py:161-192: CMAKE_SYSTEM_NAME=Darwin fakes APPLE, the box's compilers, compiler checks skipped, METAL_CPP_DIR/SAGUARO_GGML_DIR stubs); configure re-run green, 54 compile entries produced |
| 2 | Compile every plain C++ source of strata_metal_host + mtl_rt with the Mac build's own include paths, a -fsyntax-only pass like check_hip_compat / check_non_linux | done - e211a07e1 (tools/check_metal_cxx.py:226-260: every compile entry from the build's own compile database, CMake's flags plus -fsyntax-only); re-run: 51 checked, 3 named skips, rc 0 |
| 3 | Add it to tools/ as check_metal_cxx.py | done - e211a07e1 |
| 4 | Wire it into the scripted merge's checks | done in-tree, disclosed - no scripted merge exists in this tree (verified; the driver is the manager's external one); landed on the tree's merge-time paths: the tools suite (auto-discovered, tools/run_tests.py:31-32; tests.yml tools step; RELEASE-CHECKS.md:156's always-run suites), the gate pre-check (4be8b4754) and the docs row; the manager's external list, if it keeps one, still needs the one-liner (REPORT:114) |
| 5 | Wire it into the release gate's report step | done - 4be8b4754 (tools/release_gate.py:2237-2248 pre-check, refusal exit 2 naming the beta.6 class; docstring :133-141; exit-code line :148-149) |
| 6 | Make it fail on exactly the beta.6 error (revert 9ec794c47 locally to prove it, then restore) | done, the plan's wording met a different way and disclosed - 9ec794c47 never landed on this branch (its parent IS the base 18591cb07, verified), so the proof ran on the tree as found with the bug live and failed with exactly the beta.6 error on exactly the four sources (REPORT:52-58); restore = 0fdbb1fa9, cherry-pick -x, diff byte-identical to 9ec794c47's, author/message kept (verified); the shape is pinned as a test (tools/test_check_metal_cxx.py:134-145, re-run OK) |
| 7 | Keep the Apple-only files on an explicit skip list with the reason | done - e211a07e1 (tools/check_metal_cxx.py:82-87, reason per entry; the discipline enforced: an unlisted .mm or an unlisted Apple-header include is a FAIL naming it, :230-235 and :250-256, both tested) |
| 8 | CPU only | done - nothing run but cmake configure and -fsyntax-only passes; re-run confirmed (no GPU process, nothing linked, no engine) |
| 9 | REPORT-ci-metal-configure.md | done - present in the tree, untracked via the manager's .git/info/exclude (the house pattern for branch reports, verified with git check-ignore) |
| 10 | Named paths, plain messages, no attribution, no push | done - the three commits touch exactly the six intended files (named-path adds); no Co-Authored-By / Claude-Session / Assisted-by lines in any body (grepped); no push from this worktree |

No item is unmet, and none was parked by the coder: the two deviations (item 4's missing merge script, item 6's
unnecessary revert) are both forced by the tree's actual state, both verified above, and both disclosed in the
report before this review.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this worktree; the change adds a CI
check tool, a CMake include line and gate wiring - no SPEC rule's behaviour, no numerics, no kernel, no
engine/spec surface).

## GPU / Metal work owed to the manager (this review ran none)

- The qfn-metal CI job (.github/workflows/macos.yml) on the Mac: the full Metal build - the strata executable,
  strata_gpu_metal, strata_metal_kernels and mtl_rt.mm under the real SDK and metal-cpp - none of which this check
  compiles (it is configure + -fsyntax-only of the two host targets' plain C++ only).
- The Mac's link (1.3.9-rc2's class) stays with check_non_linux's phase 2 and the qfn-metal job, unchanged.
- On any box with a llama.cpp checkout: `python tools/check_metal_cxx.py --ggml-dir third_party/llama.cpp`
  compiles mtp.cpp and native_expert.cpp against the real ggml.h instead of skipping them (the path this review's
  box lacks).
- The merge driver's check list, if it is the manager's own: add `python tools/check_metal_cxx.py` (item 4 above).
- A gate dry-run on a real host to see the two pre-checks in situ (this review verified the block by read and
  py_compile-clean imports only; it does not run a gate).

## Housekeeping

REVIEW-RESULT.md the only file written and committed (named-path add -f past the shared .git/info/exclude entry
that names it, the house pattern); no code, test, doc or config edited; scratch/ for this pass's outputs
(scratch/rename_check.txt, scratch/rename_files.txt); no path outside the worktree read, listed or written; no cd,
no git stash, no pkill -f / pgrep -f; no sub-agents; no GPU, no engine, no nvidia-smi; tools/review_lint.py run
on this file after writing it.