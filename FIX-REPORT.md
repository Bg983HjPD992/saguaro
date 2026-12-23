# FIX-REPORT - the fix pass over REVIEW-RESULT.md (59fb1333c3), tools-suite-fast

The review's verdict was FIX-FIRST on one blocking ground (F1: test_page_check flips ok -> failed under
the new parallel default) plus six nits (F2-F7) and one record-only item (F8). Every finding is landed or
recorded below; the blocking ground is fixed at the source - root cause identified and verified - not just
papered over. Nine commits on this branch, one per change, named-path `git add`, never `-A`. All work
CPU-only in this worktree: no GPU, no engine, no nvidia-smi, no CUDA/HIP test binary (the mandated HIP
syntax check is compile-only, re-run at the final HEAD). Relative paths only; scratch/ for every log and
script; no attribution lines; nothing pushed (the manager's); no sub-agents; no BLOCKED.md owed.

## The blocking ground

### F1 - test_page_check flips ok -> failed under the parallel default - FIXED at the source

The review offered two coder-fixable ways: finish the decisive experiment, or put the module on a run-alone
list and verify it there. This pass ran the first to its end - and the experiment named a root cause that
needed neither the pool nor the machine's load.

- First attempt, the review's option (b), committed and then verified insufficient: ca2a0e82bb put
  test_page_check on ALONE_MODULES (its child before the parallel wave, output to files). The two suite
  runs after it (2026-12-23 03:35, 03:53) failed in the alone phase itself - the alone child gets the same
  long temp dir as a pool child (a0 is as long as w0), so running alone changed nothing. That negative
  result is what sent the search to the right place.
- Root cause: chromium's headless singleton socket lives at
  `<TMPDIR>/org.chromium.Chromium.XXXXXX/SingletonSocket` - a UNIX socket whose path the kernel caps at
  107 chars (sun_path, NUL included). The parallel runner put the children's TMPDIR under scratch/, where
  `<root>/scratch/saguaro-tests-par-XXXXXXXX/w0` is 75 chars on this checkout: socket path 120, chromium
  FATALs "Socket path too long" (process_singleton_posix.cc:315) and SIGABRTs (-6) on every page load.
  Deterministic, not intermittent: every pool run failed (par_run{2,3,4} 22:56-23:50, the review's 02:07
  re-run, both 03:35/03:53 alone-phase runs), and every run whose TMPDIR was short enough passed (the
  21:56 serial baseline - system temp; repro_chrome{2,3} 23:09-23:11 and the 02:38-02:43 bash probes -
  /tmp; every probe dir at or under 62 chars).
- The decisive capture: scratch/watch_chrome_window.py loops the runner's own child (`--run-one
  test_page_check`) with a pass-through PATH wrapper (scratch/chrome_wrap/chromium) that tees chromium's
  own stderr - the one stream page_check.py discards on failure - to a log. Ten iterations: 1-9 passed
  (TMPDIR scratch/watch_window/it1..it9, 62 chars, socket path exactly 107 - the cap), iteration 10 failed
  with the FATAL above (it10 is 63 chars, socket path 108, one over) - scratch/window_caught/chrome10.err
  holds all four page loads' FATALs. The cliff is the path length, which also retires the "intermittent
  machine-load windows" reading committed with ca2a0e82bb and repeated in f5877792d3: recorded here,
  history not rewritten (the F8 precedent).
- Corroboration, all under scratch/: exp_parent_discover.py - the same child passes from a 56-char TMPDIR
  whether the parent ran unittest discovery or not (kills the discover-parent theory, which the pass/fail
  timing had initially pointed at); bisect_pool_ctx.py's vN dirs (66 chars) failed 6/6; catch_window.py's
  cN dirs (62 chars) passed every probe; bisect_steps.py's four steps passed (short dirs); the watcher's
  own it1-9 vs it10 pair above is the cleanest A/B of all - same machine, same minute, one char over the
  cap.
- The fix (3f2acd7cac): the children's temp dirs come from a per-run `mkdtemp` under the system temp -
  34 chars, 28 under the cap at any checkout depth, the serial path's own precedent (the hold-dir
  setdefault at the top of run_tests.py has always used it); the run's child-output files stay under
  scratch/, so the F4 mkdir fix stays load-bearing. ALONE_MODULES is now empty: the mechanism (the plan's
  "modules that cannot share the machine run alone, listed by name with the reason") stays for a module
  that genuinely cannot share one; test_page_check shares the machine again, as the plan intends.
- Verified - two full suite runs with the module in the pool, both first-hand:
  - Run B (scratch/fix_suite3.{out,err}, scratch/fix_results3.txt): "tools: 4437 tests in 381.0s - 4347
    ok, 86 skipped, 4 failed"; `[test_page_check] 122.0s, 13 tests, rc 0`. The 4 failed are the serial
    baseline's own pre-existing 3 (repo_tidy, rename_upstream x2 - see below) plus test_setup_tui's
    Textual ctrl_c timing flake at the run's load-130 start (the review's own re-run documented the same
    class under 93 concurrent clang -fsyntax-only processes). Verdict diff against the 21:56 serial
    baseline: the new F7 test (ok) and the two documented flake lines (IdleScreen errored -> ok, the
    baseline's own flake passing; setup_tui ok -> failed) - test_page_check no longer among them.
  - Run C (scratch/fix_suite4.{out,err}, scratch/fix_results4.txt): "tools: 4437 tests in 286.8s - 4345
    ok, 86 skipped, 6 failed"; `[test_page_check] 107.3s, 13 tests, rc 0`. The 6 failed are the
    pre-existing 3 plus three documented contention flakes (test_p40_sweep_disk's ctrl_c trap and two
    test_setup_tui ctrl_c tests - exactly the set the review's re-run recorded), rotating run to run with
    the box's load (setup_tui's a_compiles test flaked in B and not in C). test_page_check: ok in both
    runs, absent from both diffs, skip count 86 = the baseline's.
  - The flip is gone: the module passes inside the pool, twice, and its verdict lines are identical to
    the serial baseline's.

## The nits and the record-only item

### F2 - the report's "4451 of 4453" and its enumeration - FIXED in place (the file is git-excluded)

REPORT-tools-suite-fast.md sits on the shared exclude, so it cannot be committed; corrected in place
instead: section 5 rewritten (4450 of 4453 lines identical; the 3 differing lines enumerated correctly -
test_page_check's chromium load, card_tests.test_page_load's skip-reason string, test_setup_dash's
IdleScreen wall-clock flake; the glimmer item demoted to "not a differing line", with the fix-pass
accounting note), section 3 given a correction paragraph, section 10's disclosure renumbered. This pass
added the root-cause correction there too: the window reading is retracted, the cause is the worker temp
dirs' path length (fixed at the source, 3f2acd7cac), and this report carries the evidence.

### F3 - the committed docs' wording - FIXED (f5877792d3, then 90a1923e70)

f5877792d3 corrected docs/RELEASE-CHECKS.md's equivalence wording to the line-level truth (4450 of 4453,
the three differing lines named) and documented the run-alone mechanism as the plan asks. 90a1923e70 -
this pass - corrected it again with the root cause: the worker temp dirs under the system temp (the
107-char sun_path account), ALONE_MODULES empty, the page_check equivalence item marked fixed at the
source, ok in the pool since.

### F4 - scratch/ mkdir before the parallel mkdtemp - FIXED (f125c31bca)

`mkdir(parents=True, exist_ok=True)` before the run's work dir, with the reason in a comment. Still
load-bearing after F1's fix: the run's child-output files stay under scratch/, and a fresh clone's one
documented command still cannot crash on the missing directory.

### F5 - the MODULE_TIMEOUT comment - FIXED (24cf43ca84)

The comment claimed a module hitting the 3600 s cap "is reported, not cut"; subprocess.run(timeout=...)
kills the child at the cap and the except branch reports it as crashed (rc -1 -> the crashed list ->
nonzero exit, named in the summary). The behaviour is fine; the comment now says what happens.

### F6 - `__import__("threading")` - FIXED (8bfd3e9125)

`import threading` at the top with the other stdlib imports; the lock site uses `threading.Lock()`.

### F7 - the -j default had no test - FIXED (4e004af837)

The two-line resolution (min(8, cpus/4), floor 1, resolved after parse_args so an explicit -j wins) moved
into `default_jobs()`, mirroring tools/run_tests.py's identically-named function, and DefaultJobsTests
pins it across cpu counts (1/2/4 -> 1, 8 -> 2, 16 -> 4, 32/40 -> 8, None -> the `or 4` fallback) by
patching os.cpu_count. tools.test_hip_syntax_check: 22 tests OK (was 21), exercised in both verification
runs above. Both the coder's and the reviewer's check runs pass an explicit -j 16, so the default path
itself had been unexercised by anything until now.

### F8 - 59f252ca7e's message wording - RECORDED (record-only, as the review asked)

Recorded here: that commit's message credits the plan with a "CUDA compiler form" the plan never names
(the plan names the HIP check command; the CUDA form comes from the run rules). No code impact; history
not rewritten.

## Checks (this pass, all first-hand)

- Full tools suite, twice, at the fixed HEAD (run B / run C above): test_page_check rc 0 in the pool both
  times; the verdict lists differ from the 21:56 serial baseline only by the new F7 test and the
  documented flake lines; skips 86 = the baseline's.
- tools.test_hip_syntax_check: 22 tests OK in both runs (`[test_hip_syntax_check] 0.8s, 22 tests, rc 0`).
- The mandated HIP syntax check at the final HEAD (90a1923e70), never deferred:
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -> rc 0, "app 2 of 2, engines/qfn 264 of
  264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of
  75, tools/ 2 of 2 HIP compiles clean for gfx1201" - 646 of 646, 0 FAIL in stdout or stderr
  (scratch/fix_hip_check.{out,err,rc}), the same count as the reviewer's own run. Compile-syntax only.
- GPU tests left to the manager: none. The plan names no GPU step (the review's item-10 note: the CUDA
  build is not required - the plan names none and the diff carries no CUDA/CMake change), and this pass's
  diff is Python and docs only.

## Pre-existing red, preserved and disclosed (not this pass's, so a red run is not misread)

- test_repo_tidy.test_no_task_files_tracked: the tracked task papers (FIX-REPORT.md, REPORT-int-14v.md,
  REVIEW-RESULT.md) - the house pattern keeps them tracked, and "drop them at the merge" is the
  manager's merge-time action. Red in the serial baseline and in every run since, this pass included.
- test_rename_upstream.RealTree x2 (test_check_passes_over_the_worktree,
  test_internal_tool_check_passes_over_the_worktree): the worktree's own 56-file rename state. Red in
  the baseline and every run.
- The load flakes (the box's contention, rotating run to run): test_setup_tui's Textual ctrl_c tests,
  test_p40_sweep_disk's ctrl_c trap, test_setup_dash's IdleScreen wall clock, card_tests.test_page_load's
  skip-reason string - the review documented the same classes in its own re-run.

## House rules

- CPU-only: no GPU, no engine, no nvidia-smi; the HIP check is -fsyntax-only compile-syntax.
- Worktree-contained; relative paths (the toolchain paths appear only as the mandated HIP check's own
  arguments; /opt/llm/saguaro/.venv/bin/python is the sanctioned exception).
- scratch/ for every log and script: fix_suite{3,4}.{out,err,rc}, fix_results{3,4}.txt,
  fix_hip_check.{out,err,rc}, exp_parent_discover.py, watch_chrome_window.py, chrome_wrap/,
  window_caught/, bisect_pool_ctx.py, bisect_steps.py, catch_window.py, snapshot_discover.py,
  serial_results.txt (the 21:56 baseline).
- Named-path commits, never `git add -A`; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no
  questions asked; no Co-Authored-By/Claude-Session/Assisted-by lines; nothing pushed (the manager's).
- serve/qfn_engine.py untouched: the fix-pass diff (59fb1333c3..HEAD) is exactly tools/run_tests.py,
  tools/hip_syntax_check.py, tools/test_hip_syntax_check.py, docs/RELEASE-CHECKS.md and this report.
- No BLOCKED.md: every finding is fixed or recorded, and the blocking ground is fixed at the source and
  verified twice in the pool.