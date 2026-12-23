VERDICT: FIX-FIRST

# REVIEW-RESULT - tools-suite-fast

Reviewed `git diff f1664b3052..HEAD` on `saguaro/q1-tools-suite-fast` (3 commits: f74e2f7848 runner+docs,
9d875f4b50 wait_saved poll, 59f252ca7e hip_syntax_check -j) against PLAN-tools-suite-fast.md and
REPORT-tools-suite-fast.md. Reviewer runs, all CPU-only, all inside this worktree: the HIP syntax check
(mandated, run to completion myself - see below) and one full parallel-suite re-run for independent
confirmation. No GPU anything: no CUDA/HIP test binary, no engine, no nvidia-smi.

## Verdict ground (one blocking finding)

**F1 - a test flipped ok -> failed under the new parallel default, root cause unidentified: the plan's
"same pass/skip/fail set" is not met.** `test_page_check.RealPage.test_every_page_load_passes`
(tools/test_page_check.py:286-295) is ok in the serial baseline (scratch/serial_results.txt:2502) and
failed in all three valid parallel runs (scratch/parallel_results.txt:2502, parallel_results3.txt,
parallel_results4.txt; failure text scratch/par_run3.err:4-19: "chromium exited -6" on all 4 pages).
The report discloses it honestly - "This one is NOT explained" / "Root cause not identified"
(REPORT-tools-suite-fast.md:124,129; :191-194) - and re-diffing the two verdict lists confirms exactly
3 differing lines of 4453 (below). But the plan requires "same count, same pass/skip/fail set as the
serial run", and the plan's own mechanism for a module that cannot share the machine ("run alone, listed
by name with the reason") was not applied: REPORT section 3 concludes the list is "none, by construction"
while this test is the counter-example - it passes alone (108.5 s, REPORT:127-129) and fails only in the
pool child context, 4/4, at any scheduling position. A test that went from answered to fails is
FIX-FIRST and goes to the manager, whatever the reason given.

Coder-fixable, two concrete paths (so no BLOCKED.md):
1. Finish the decisive experiment: scratch/repro_pool.py (mimics the pool parent - capture_output pipes,
   ThreadPoolExecutor, per-worker env - and is the one harness that kept the failure's context) hung past
   900 s and was killed inconclusive (REPORT:199-201). Re-run it to completion, or bisect the pool-child
   context directly: capture_output vs inherited fds, pool thread vs bare subprocess.Popen, the per-worker
   TMPDIR under the repo's scratch/ vs the system temp (the workers' TMPDIR differs from serial's - serial
   leaves TMPDIR unset; repro_chrome3.sh reproduced the env AND the 8-module storm WITHOUT the pool parent
   and passed, so the disruptor is inside the pool parent's child context, not the load).
2. Or put test_page_check on the plan's own run-alone path (a serial/alone module list in run_tests.py),
   verify it passes there inside the framework, and list it by name with the reason - which is exactly
   what the plan's clause 1 asks for.

Note for the manager: the serial baseline is itself red on this tree (3 failed + 1 errored, all
pre-existing: rename_upstream x2, repo_tidy, the IdleScreen wall-clock flake - REPORT:106-111), so both
modes exit nonzero today; the blocking issue is not the exit code but the unexplained ok->failed flip the
new default introduces.

## Plan conformance

| # | PLAN item | status | evidence |
|---|-----------|--------|----------|
| 1 | MEASURE first: per-module wall+CPU time, list the 20 slowest | done | f74e2f7848; REPORT section 1; scratch/module_times.txt (224 lines; re-sorted it - the report's top-20 table matches exactly) |
| 2 | Parallel processes, -j default min(8, cpus/4), each worker its own temp dir and ports | done | f74e2f7848; tools/run_tests.py:73-77 (default_jobs), :215-296 (run_parallel), per-worker TMPDIR/SAGUARO_HOLD_DIR under scratch/ (:233-240); all 7 `.bind((` calls in tools/ use ephemeral port 0 (re-grepped by reviewer) |
| 3 | Modules that cannot share the machine run alone, listed by name with the reason | done as written, incomplete in fact | REPORT section 3 answers "none, by construction" - but F1 shows test_page_check cannot pass in the pool child context; the plan's run-alone mechanism is the natural fix and was not applied |
| 4 | Replace real sleeps/timeouts in the slowest tests, test meaning kept | done | 9d875f4b50; tools/qwen4/long_ctx_check.py:243,269 (poll param; last sleep capped at the remaining timeout, no busy-loop); harness poll=0.01 (tools/qwen4/test_long_ctx_check.py:225); every other fixed sleep kept with a documented meaning (REPORT section 4); other wait_saved callers (long_ctx_check.py:628, prepare_long_session.py:190) unchanged, default poll=2.0 keeps the live cadence |
| 5 | Every test still runs: same count, same pass/skip/fail set, proven by comparing the two lists | comparison done; same-set NOT met | --results-out lists verified by reviewer's own diff: 4450 of 4453 lines identical, the 3 differing lines itemised under F2; the three parallel lists are mutually identical (diff 0 lines); EXPECTED/GOT self-check proven working (scratch/par_run.out "EXPECTED 4436, GOT 4292" caught the defective first run); but see F1 - the sets differ on a real test |
| 6 | tools/hip_syntax_check.py: -j default min(8, cpus/4) unless given | done | 59f252ca7e; tools/hip_syntax_check.py:551-558 (default=None resolved after parse_args, so an explicit -j wins; help text states the rule) |
| 7 | Same files checked (the HIP check actually run) | done | REVIEWER RAN IT MYSELF: `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16 --build-dir scratch/review-hip-syntax` -> rc 0, "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" = 646/646, stderr empty (scratch/review_hip_check.out/.err, 2026-12-23 01:56) - byte-identical to the coder's recorded run (scratch/hip_check.out). Compile-syntax only: no GPU run, no engine, no link |
| 8 | Commit per part | done | 3 commits, one per part, named paths, no attribution trailers (verified: 0 Co-Authored-By/Claude-Session/Assisted-by matches in f1664b3052..HEAD) |
| 9 | REPORT with before/after times | done | REPORT section 7: serial 1668.0 s vs parallel 315.9-343.3 s (4.9-5.3x); the par_run{2,3,4}.out summary lines match the report verbatim (reviewer re-grepped them); serial_run.err carries "Ran 4436 tests in 1668.048s / FAILED (failures=3, errors=1, skipped=86)" |
| 10 | CUDA build | not required | the plan names no CUDA build and the diff contains no CUDA/CMake code change (only the HIP syntax tool's -j default); none run, none owed |

Rules checked: none touched (the diff touches no file pinned to any spec.lock rule - no spec.lock line
names run_tests/hip_syntax/long_ctx/RELEASE-CHECKS, reviewer-grepped - and none of the four changed python
files carries an @rule tag; plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from this
worktree, verified: plans/ tracks no files, ref/ two, neither the spec)

## Findings by severity

### Blocking

- **F1** (above): test_page_check.RealPage.test_every_page_load_passes ok->failed under the pool default,
  4/4, root cause unidentified - plan clause "same pass/skip/fail set" unmet; fix paths listed.

### Nits (fix alongside F1; none blocking alone)

- **F2** - REPORT-tools-suite-fast.md:115 is internally inconsistent and its enumeration is wrong: "4451 of
  4453 lines identical. The three differing lines" then lists glimmer/page_load/page_check. Reviewer's own
  diff: 3 lines differ -> **4450** identical; glimmer.test_loader has NO differing line between the two
  lists (its item, REPORT:117-120, explains the 86-vs-85 unittest-vs-list skip accounting, not a
  difference); the actual third differing line is test_setup_dash.IdleScreen (errored->ok - the baseline's
  flake passing, REPORT:130 treats it separately as "the fourth"). Correct statement: 4450/4453 identical;
  differing = page_load (skip-reason string only, same skipped verdict: 40 vs 0 DOM bytes), page_check
  (ok->failed, F1), IdleScreen (errored->ok).
- **F3** - docs/RELEASE-CHECKS.md:173-175 (committed): "4451 of 4453 lines came out identical ... the two
  that differ being the suite's two machine-load-sensitive tests" - at line level 3 lines differ (4450
  identical); "two that differ" holds only at verdict level (the page_load line differs in its reason
  string only). Align the committed wording with the corrected report statement.
- **F4** - tools/run_tests.py:223: `tempfile.mkdtemp(dir=str(ROOT / "scratch"))` without creating scratch/
  first. scratch/ is git-ignored and untracked (0 tracked files under it), so on a fresh clone the
  suite's one documented command (docs/RELEASE-CHECKS.md:163) crashes FileNotFoundError in the parent
  before any test runs - the old serial path used the system temp and worked. One-line fix:
  `(ROOT / "scratch").mkdir(parents=True, exist_ok=True)` before the mkdtemp.
- **F5** - tools/run_tests.py:53-54: the MODULE_TIMEOUT comment says a module that hits the cap "is
  reported, not cut" - inaccurate: `subprocess.run(..., timeout=MODULE_TIMEOUT)` (tools/run_tests.py:245)
  kills the child on timeout; the except branch then reports it as crashed. The behaviour (3600 s hang-net
  vs ~340 s slowest module) is fine; fix the comment.
- **F6** - tools/run_tests.py:228: `lock = __import__("threading").Lock()` - import threading at the top
  with the other stdlib imports. Cosmetic.
- **F7** - the new -j default has no test: tools/test_hip_syntax_check.py (21 tests) never exercises the
  default resolution (no -j/cpu_count/default mention); both the coder's and the reviewer's check runs pass
  an explicit -j 16, so the default path itself is unexercised by anything. The change is two trivial
  lines; optionally add a default-resolution test. (The parallel runner itself is exercised end-to-end by
  the equivalence runs - the plan's proof vehicle, not unit tests, is its verification: acceptable.)
- **F8** (record only) - commit 59f252ca7e's message says "the CUDA compiler form named in the plan"; the
  plan names no CUDA form (the harness prompt does). No code impact; noted so the record is not misread.

### Verified clean (checked, no finding)

- Generated file: serve/qfn_engine.py untouched - the diff touches exactly 5 files (run_tests.py,
  hip_syntax_check.py, long_ctx_check.py, test_long_ctx_check.py, docs/RELEASE-CHECKS.md).
- Feature OFF unchanged: the --serial/-j 1 path keeps the old one-process run; the summary goes out
  verdict_line() (tools/run_tests.py:164-168) to the import-time stdout - the same object the old bare
  print() wrote to; VerdictResult only records verdicts; --results-out is opt-in. Byte-identical verdict
  line in the normal case.
- Locks/threads: one non-reentrant threading.Lock (tools/run_tests.py:228), used only in flat
  `with lock:` blocks in the worker threads (:250, :255) - no nested acquire; verdicts/totals updated
  under it; per-module stderr prints are single calls.
- stdout interleaving: the run's verdict line goes out verdict_line() from the main thread after the pool
  joins (:288), and each child emits its verdict/summary lines through its own import-time stdout
  (:200-207) - the test_check_non_linux TwoRunsAtOnce redirect_stdout leak (REPORT section 2, defect 2)
  can no longer swallow the run's reporting in either mode. A reason containing a TAB would truncate in
  the child's line protocol (parts[2], :252) - latent only: no line in either verdict list has >3 fields
  (reviewer-checked), and multi-line reasons would break the line protocol the same way in both modes.
- Equivalence artifacts re-verified by the reviewer: the three parallel lists mutually identical (diff 0
  lines); serial-vs-parallel diff = the 3 lines of F2; both modes carry the 13 SetupFlow tests under BOTH
  discovery names (26 lines: test_setup_qfn.SetupFlow.* + tools.test_setup_qfn.SetupFlow.* in each list -
  module_units' file dedup, tools/run_tests.py:84-127, keeps the file's own name as the unit while the
  imported class travels with the importing module, exactly as serial has them); the 4453-vs-4436 count
  accounting (subtest lines) is consistent in both modes.
- Crash/hang handling: rc not in (0,1) or rc==1 with 0 verdicts -> crashed list -> nonzero exit + named
  in the summary (:259-262, :283-290); a module losing its SUMMARY line under-counts and trips the
  EXPECTED/GOT note (:281-283) - fail-safe, and the self-check earned its place (par_run.out).
- No paths outside the repo in committed code: worker dirs under ROOT/scratch; the HIP toolchain paths are
  CLI arguments (unchanged behaviour); no secrets in the diff.
- Commit hygiene: per-part commits on named paths; no attribution trailers; branch local - pushing is the
  manager's job per the brief, not a finding.

## GPU tests left to the manager

None from this plan: the tools suite is CPU-only by construction (suite docstring; 7 ephemeral-port binds;
model/GPU tests self-skip - REPORT section 3, re-verified by grep). The HIP syntax check - run by both the
coder and this reviewer - is -fsyntax-only: no GPU run, no link, no engine. The plan names no CUDA build
and none was run. GPU/engine verification lives outside tools/ and is untouched here.

## Reviewer runs (this review)

- HIP syntax check (mandated, never deferred): rc 0, 646/646 "HIP compiles clean for gfx1201", stderr
  empty - scratch/review_hip_check.out/.err, 2026-12-23 01:56, identical to the coder's scratch/hip_check.out.
- Parallel-suite re-run (independent confirmation of the runner and of F1):
  `/opt/llm/saguaro/.venv/bin/python tools/run_tests.py --results-out scratch/review_parallel_results.txt`
  (default -j, = 8 on this 40-cpu box) -> rc 1, `tools: 4436 tests in 613.3s - 4343 ok, 86 skipped,
  7 failed` (scratch/review_suite.out, 2026-12-23 02:10; scratch/review_suite.err). The EXPECTED/GOT
  self-check did not trip (4436 = the discovery count); the verdict line came out through verdict_line()
  as designed. Verdict list 4453 lines; my diff against the serial baseline (scratch/review_diff_mine.txt)
  carries 6 differing lines:
  1. test_page_check.RealPage.test_every_page_load_passes ok -> failed - "chromium exited -6" on all 4
     pages again (scratch/review_suite.err:4-13): F1 confirmed on the current machine state, the 5th pool
     reproduction (coder's 4/4 + this one).
  2. test_setup_dash.IdleScreen errored -> ok - the baseline's flake passing, as in the coder's three runs
     and repo history.
  3. card_tests.test_page_load skip-reason string (40 vs 0 DOM bytes), same skipped verdict - as in the
     coder's runs.
  4-6. test_p40_sweep_disk.SweepDiskTest.test_ctrl_c_trap_removes_every_session_folder ok -> failed
     ("0 != 130 : NOT-REACHED", scratch/review_suite.err:208-214) and the two test_setup_tui.Screen
     ctrl_c Textual tests ok -> failed (asyncio/Textual timing tracebacks) - NOT in the coder's runs and
     attributable to this review's machine contention: two other sessions' HIP checks were compiling
     concurrently through my run (93 clang -fsyntax-only processes from the other worktrees measured at
     01:41, 32 still running at my suite's end 02:10), and both modules are the suite's documented
     timing-sensitive ones (test_setup_tui
     was already "a transient Textual timing flake" in the coder's own measure run, REPORT:48-49). Load
     flakes, not code regressions; recorded for transparency, together with the wall time (613.3 s vs the
     coder's 315.9-343.3 s on an idle box - the tail was test_port_batch at 613.0 s under the same
     contention). The serial side of the equivalence proof was verified as recorded rather than re-run
     (28 min): serial_run.err carries "Ran 4436 tests in 1668.048s / FAILED (failures=3, errors=1,
     skipped=86)" and serial_results.txt's 4 non-ok lines are exactly the tree's documented ones
     (rename_upstream x2, repo_tidy, IdleScreen - reviewer-grepped).