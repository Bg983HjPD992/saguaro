VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - tools-suite-fast (second pass, over the fix pass)

Reviewed `git diff f1664b3052..HEAD` on `saguaro/q1-tools-suite-fast` against PLAN-tools-suite-fast.md,
REPORT-tools-suite-fast.md and FIX-REPORT.md. This is the second pass: the prior review (59fb1333c3) was
FIX-FIRST on one blocking ground (F1: test_page_check flips ok->failed under the new parallel default, root
cause unidentified) plus nits F2-F7 and record-only F8; the fix pass then landed nine commits (ca2a0e82bb,
f125c31bca, 24cf43ca84, 8bfd3e9125, 4e004af837, f5877792d3, 3f2acd7cac, 90a1923e70, f2e2aa1638). Every
load-bearing claim is re-verified first-hand here, not on the fix pass's word. Reviewer runs, all CPU-only,
all inside this worktree: the mandated HIP syntax check (run to completion myself) and one full parallel-suite
re-run for independent confirmation of the F1 fix. No GPU anything: no CUDA/HIP test binary, no engine, no
nvidia-smi.

## Verdict ground

The one blocking finding is FIXED and verified first-hand. F1 - `test_page_check.RealPage.
test_every_page_load_passes` (tools/test_page_check.py) - now passes inside the pool: my full parallel re-run
(`tools/run_tests.py`, default -j 8) reports `[test_page_check] 111.2s, 13 tests, rc 0`
(scratch/review2_suite.err:201), all 13 of its verdict lines ok (scratch/review2_results.txt), and zero
occurrences of the failure mode anywhere in the run - grep for "Socket path too long" / "exited -6" /
SIGABRT over scratch/review2_suite.err returns 0. The fix pass root-caused it (chromium's headless singleton
socket `<TMPDIR>/org.chromium.Chromium.XXXXXX/SingletonSocket` is a UNIX socket the kernel caps at 107 chars -
sun_path - and the runner's worker temp dirs under scratch/ made that path 120 on this checkout, so every page
load SIGABRTed, deterministically) and fixed it at the source (worker temp dirs moved to a per-run mkdtemp
under the system temp, tools/run_tests.py:271 with the child's TMPDIR at :286; ALONE_MODULES empty again, :91).
The account is technically sound and the first-hand run confirms it: the flip is gone and the module shares the
machine, as the plan intends.

Equivalence re-proven first-hand on the current tree: my parallel verdict list (4454 lines) against the
recorded serial baseline (4453 lines, scratch/serial_results.txt) differs in exactly 2 lines - the new F7 test
(`test_hip_syntax_check.DefaultJobsTests...`, ok, added by the fix pass) and `test_setup_dash.IdleScreen`
(errored serial -> ok, the baseline's own documented wall-clock flake passing). My run's only non-ok verdicts
are the tree's pre-existing red (`test_rename_upstream` x2, `test_repo_tidy` - identical to the serial
baseline's 3 failed); no test went ok->failed and no assertion was weakened. The EXPECTED/GOT self-check did
not trip (4437 = the discovery count). Plan conformance is complete (table below); no required item is
unaccounted for. What remains is one minor committed-docs wording nit (N1) and one non-committed report
leftover (N2) - hence MERGE-WITH-NITS, not a clean MERGE.

## Prior findings - disposition (all re-verified first-hand)

| # | prior finding | disposition | first-hand evidence |
|---|---------------|-------------|---------------------|
| F1 | test_page_check ok->failed in pool, root cause unidentified (BLOCKING) | fixed at source | my run: `[test_page_check]` rc 0, 13/13 ok, 0 SIGABRT; TMPDIR moved to system temp (run_tests.py:271,286), ALONE_MODULES empty (:91) |
| F2 | REPORT "4451/4453" wrong + mis-enumerated | fixed in place (git-excluded file) | REPORT:131 now "4450 of 4453 ... The three differing lines", glimmer demoted, IdleScreen added |
| F3 | docs/RELEASE-CHECKS.md "4451/4453" wording | fixed, but see N1 | RELEASE-CHECKS.md:181 now "4450 of 4453", the 3 lines named |
| F4 | scratch/ mkdtemp without mkdir (fresh-clone crash) | fixed | run_tests.py:264 `mkdir(parents=True, exist_ok=True)` before the mkdtemp at :265 |
| F5 | MODULE_TIMEOUT comment "reported, not cut" wrong | fixed | run_tests.py:63-65 comment now says subprocess.run kills at the cap and the except branch reports it crashed |
| F6 | `__import__("threading")` at the lock site | fixed | run_tests.py:50 `import threading` at top; :276 `threading.Lock()` |
| F7 | the -j default untested | fixed | `default_jobs()` extracted (hip_syntax_check.py:544-547), DefaultJobsTests pins it (test_hip_syntax_check.py:258-268); my run: that test ok |
| F8 | 59f252ca7e's message credits the plan with a "CUDA compiler form" it never names | recorded | FIX-REPORT.md F8 section; no code impact |

## Findings by severity (this pass)

### Blocking

- none. The prior blocking ground (F1) is fixed and verified first-hand; no test went answered->refused/
  fails; no assertion weakened; no required plan item unaccounted for.

### Nits (non-blocking)

- **N1** - docs/RELEASE-CHECKS.md:181-185 (committed): "4450 of 4453 lines came out identical ...; the 3 that
  differ are machine-load-sensitive: test_page_check's chromium load (...), card_tests.test_page_load's
  skip-reason string (...), and test_setup_dash's IdleScreen wall-clock flake (...)". Labeling all three
  "machine-load-sensitive" contradicts :177-180 of the same paragraph, which retracts the "intermittent
  machine-load windows" reading for test_page_check and names its root cause as the deterministic worker
  temp-dir path length (sun_path), not load. Only the other two (the page_load DOM-size skip reason, the
  IdleScreen wall clock) are load-sensitive. Suggested rewording: "the 3 that differ: test_page_check's
  chromium load (a deterministic temp-dir path-length bug, fixed at the source, ok in the pool since), and the
  two load-sensitive: card_tests.test_page_load's skip-reason string (a live DOM measurement, same skipped
  verdict) and test_setup_dash's IdleScreen wall-clock flake (errored serial, ok parallel)." The substance
  (4450/4453, the three lines, the fix) is correct; only the umbrella label is off. This is the residue of the
  F3 fix, which corrected the count but applied the load label to all three.

### Observations (no action owed)

- **N2** - REPORT-tools-suite-fast.md:208 (section 9, describing commit f74e2f7848) still says "the honest
  4451/4453 equivalence wording" while :131 (section 5) was corrected to 4450. The REPORT is on the shared
  exclude (not committed, a local task paper) and :208 describes a historical commit's wording, so this is
  bookkeeping only; noted for completeness, not a finding against the branch.
- tools/run_tests.py:322 `crashed.append(name)` runs in a worker thread without the lock, while verdicts
  (:310-311) and totals (:315-317) are taken under it. `list.append` is atomic under the GIL, so this is
  correct as written; noted only for consistency with the locked updates around it. Not a defect.
- The ALONE_MODULES mechanism (run_tests.py:256-258, :297-306, the capture=False path) is retained but the
  list is empty, so that path is currently unexercised. It is the plan's own "modules that cannot share the
  machine" mechanism, kept deliberately for a module that genuinely cannot share one (the comment at :73-90
  says so); no action owed.

## Plan conformance

| # | PLAN item | status | evidence |
|---|-----------|--------|----------|
| 1 | MEASURE first: per-module wall+CPU time, list the 20 slowest | done | f74e2f7848; REPORT section 1; scratch/module_times.txt (224 lines; the report's top-20 table matches on re-sort, prior review verified) |
| 2 | Parallel processes, -j default min(8, cpus/4), each worker its own temp dir and ports | done | f74e2f7848 + fix pass; run_tests.py:104-107 (default_jobs), :246-353 (run_parallel); per-worker TMPDIR/SAGUARO_HOLD_DIR under a per-run system-temp dir (:271,279-287); my run: 4437 tests at default -j 8 |
| 3 | Modules that cannot share the machine run alone, listed by name with the reason | done | ALONE_MODULES empty (run_tests.py:91) with the full account at :73-90; the one module ever listed (test_page_check) is verified to share the machine now (my run: rc 0 in the pool) - the list is empty because no module cannot share, which the fix pass established and my run confirms |
| 4 | Replace real sleeps/timeouts in the slowest tests, test meaning kept | done | 9d875f4b50; long_ctx_check.py:243,269 (poll param, last sleep capped at the remaining timeout); harness poll=0.01 (test_long_ctx_check.py:225); my run: all 31 qwen4.test_long_ctx_check verdicts ok incl. the 3 WaitSavedEngines; other callers (long_ctx_check.py:628, prepare_long_session.py:190) keep the default poll=2.0; restore_check.wait_saved is a distinct function, untouched |
| 5 | Every test still runs: same count, same pass/skip/fail set, proven by comparing the two lists | done | my parallel list (4454 lines) vs serial (4453): 2 differing lines, both accounted (the new F7 test ok; IdleScreen errored->ok, the baseline flake passing); no ok->failed, no weakened assertion; EXPECTED/GOT self-check silent (4437 = discovery); the 3 failed are the tree's pre-existing red, identical to serial |
| 6 | tools/hip_syntax_check.py: -j default min(8, cpus/4) unless given | done | 59f252ca7e + 4e004af837; hip_syntax_check.py:557 (-j default=None) and :563-564 (resolved after parse_args, so an explicit -j wins), :544-547 (default_jobs), help text states the rule; DefaultJobsTests pins it (my run: ok) |
| 7 | Same files checked (the HIP check actually run) | done | REVIEWER RAN IT MYSELF: `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -> rc 0, "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" = 646/646, 0 FAIL, stderr empty (scratch/review2_hip_check.out/.err) - identical to the coder's and prior reviewer's recorded runs. Compile-syntax only: no GPU run, no link, no engine |
| 8 | Commit per part | done | the fix pass's 9 commits, one per change, named paths, no attribution trailers (0 Co-Authored-By/Claude-Session/Assisted-by in f1664b3052..HEAD, re-grepped) |
| 9 | REPORT with before/after times | done | REPORT section 7: serial 1668.0s vs parallel 315.9-343.3s (4.9-5.3x); my re-run 268.4s (6.2x) on a quieter box - the same shape, the plan's "finish in a few [minutes]" met (~4.5 min) |
| 10 | CUDA build | not required | the plan names no CUDA build and the diff carries no CUDA/CMake code change (only the HIP syntax tool's -j default); none run, none owed |

Rules checked: none touched (no spec.lock line names run_tests/hip_syntax_check/test_hip_syntax_check/
long_ctx_check/RELEASE-CHECKS - re-grepped; no @rule tag on any changed file; plans/arch-next/SPEC-saguaro.md
and ref/SPEC-saguaro.md absent from this worktree, re-verified: ref/ holds only forced-paul.out and
gguf-headers-nemochonk.md).

## Verified clean (checked first-hand, no finding)

- Generated file: serve/qfn_engine.py untouched - `git diff f1664b3052..HEAD -- serve/qfn_engine.py` empty;
  0 serve/ paths in the whole diff (`git diff --name-only | grep -c serve/` = 0).
- Feature OFF unchanged: `-j 1`/`--serial` keeps the old one-process run (run_suite, run_tests.py:203-220);
  the summary goes out verdict_line() (:195-200, used at :218 and :351) to the import-time stdout - the same
  object the old bare print() wrote to in the normal case - and VerdictResult only records verdicts;
  --results-out is opt-in.
- Locks/threads: one non-reentrant threading.Lock (:276), used only in flat `with lock:` blocks (:310, :315)
  - no nested acquire of a non-reentrant lock.
- stdout interleaving: the run's verdict line goes out verdict_line() from the parent after the pool joins
  (:351); each child emits its verdict/summary lines through its own import-time stdout (:234-238), so the
  test_check_non_linux TwoRunsAtOnce redirect_stdout leak cannot swallow the run's reporting in either mode.
- Equivalence artifacts: my parallel list vs the recorded serial baseline diffed by me (2 lines, both
  accounted); the counts agree with the coder's and prior review's (4436/86/4 serial vs 4437/86/3 parallel +
  the new test); the 86-vs-85 skip accounting (a subtest unittest counts twice, the verdict list keys by id)
  holds in both.
- Crash/hang handling: rc not in (0,1) or rc==1 with 0 verdicts -> crashed list -> nonzero exit + named
  (:321-322, :350-353); a module losing its SUMMARY under-counts and trips EXPECTED/GOT (:348-349) - the
  self-check is live and silent on my run (4437 = discovery).
- No paths outside the repo in committed code and no secrets: the added code lines carry no /data, /tmp or
  /opt path (the HIP toolchain paths appear only as the mandated check's CLI arguments) and no token/secret/
  key pattern (SAGUARO_HOLD_TOKEN is the hold-dir mechanism, not a secret) - both re-grepped over the diff.
- Commit hygiene: per-part named-path commits; no attribution trailers; branch local - pushing is the
  manager's job per the brief, not a finding.

## GPU tests left to the manager

None from this plan. The tools suite is CPU-only by construction (suite docstring; every port an ephemeral
bind(...,0); model/GPU tests self-skip; test_hip_compat skips without SAGUARO_HIP_SYNTAX_ROCM) - REPORT
section 8 and the prior review both recorded none, and my run executed the whole suite with no GPU/engine/
nvidia-smi use. The HIP syntax check - run by the coder, the prior reviewer and this reviewer - is
-fsyntax-only: no GPU run, no link, no engine. The plan names no CUDA build and none was run.

## Reviewer runs (this review)

- HIP syntax check (mandated, never deferred): rc 0, 646/646 "HIP compiles clean for gfx1201", 0 FAIL,
  stderr empty - scratch/review2_hip_check.out/.err, identical to the coder's scratch/hip_check.out and the
  prior reviewer's run.
- Full parallel-suite re-run (independent confirmation of the F1 fix and of the runner at HEAD):
  `/opt/llm/saguaro/.venv/bin/python tools/run_tests.py --results-out scratch/review2_results.txt`
  (default -j 8 on this 40-cpu box) -> rc 1, `tools: 4437 tests in 268.4s - 4348 ok, 86 skipped, 3 failed`
  (scratch/review2_suite.out; scratch/review2_suite.err). The rc 1 is the tree's pre-existing red
  (test_rename_upstream x2, test_repo_tidy), not this branch. `[test_page_check] 111.2s, 13 tests, rc 0`;
  EXPECTED/GOT self-check silent. Verdict list 4454 lines; my diff against the serial baseline
  (scratch/review2_results.txt vs scratch/serial_results.txt) carries 2 differing lines: the new F7 test
  (ok) and IdleScreen (errored->ok, the baseline's documented flake passing). The serial side of the
  equivalence proof was verified as recorded rather than re-run (28 min): serial_run.err carries "Ran 4436
  tests in 1668.048s / FAILED (failures=3, errors=1, skipped=86)" and serial_results.txt's 4 non-ok lines
  are exactly the tree's documented ones.

tools/review_lint.py on this file: OK. REVIEW-RESULT.md the only file written and committed (named path); no
code/plan/config/test/fixture/docs edited; no BLOCKED.md (the prior FIX-FIRST ground is fixed and verified,
nothing blocked); no GPU/engine/nvidia-smi - the HIP check is -fsyntax-only compile-syntax and the plan names
no CUDA build; the toolchain paths appear only as the mandated check's arguments; worktree-contained;
scratch/ for the logs (review2_hip_check.{out,err}, review2_suite.{out,err}, review2_results.txt); relative
paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no
Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the manager's).