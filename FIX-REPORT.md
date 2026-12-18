# FIX-REPORT-p11-server-split-e - the review's findings, fixed

Responses to REVIEW-RESULT.md (VERDICT: FIX-FIRST) on top of 616c829e76. One commit per fix, named-path
adds, no attribution lines. Everything below is CPU-only Python: no GPU, no engine, no nvidia-smi, no
CUDA/HIP binary; worktree only (relative paths, the venv interpreter the one allowed exception),
scratch/ for the logs and the scan script; no sub-agents; no questions asked.

## Findings -> what changed

### F1 - HIGH: NameError in the moved `sliced` - `fair_read_yield_seconds` unimported

Fixed, in the two parts the finding's "Fix:" names, plus the report's false claim:

1. **The one word** (commit 91bf326584): `fair_read_yield_seconds` joined `sliced`'s lazy
   `from serve.server import (...)` in serve/generate.py (now :211-213; the call it serves is at
   :510 - the review's :509 was the pre-fix line, the import edit added one). The name was never moved
   (it stays serve/server.py:911's - not a Service method, not on ARCH-16's generate row), so the lazy
   read is the fix's shape, exactly as at the move.
2. **The test that could not see it** (same commit): serve/test_generate.py's `FairReadPauseResume`
   drives `generate.sliced` along the fair-read pause-resume path - a fake engine with `multi`,
   `can_pause`, a `_tls.pp` read in progress (40 of 100) and a non-empty `waiting_behind`,
   `SAGUARO_FAIR_READ_S` armed (0.01; the slice and yield timers set and restored around the test). It
   asserts the stream completes (two read heartbeats, then the resumed answer - no NameError), the
   "fair read: ... paused for 1 waiting request(s)" and "fair slice: ..." lines, the engine paused, two
   calls with the resumed one carrying the prompt unchanged and `_resumed_sampling`'s `_turn_hist`.
   Verified both ways: it fails with the exact NameError on the pre-fix tree (HEAD 616c829e76's
   generate.py restored under it) and passes on the fixed one. The plan's check (the serve suite) now
   covers the path the move broke.
3. **The report's false claim** (commit 666f8a4322): "every name the moved code read from server.py
   still lives there (the lazy reads resolve; the suite is green)" now says what happened - the claim
   was false for `fair_read_yield_seconds` - and what fixed it.
4. **The import-completeness check** (the finding's aside): NOT made a permanent test - the finding's
   "Fix:" names the two artifacts above and both are delivered; a standing scan is a scope decision
   for the manager (it would have to track every later split part's moved bodies). The scan itself is
   saved and verified both ways: scratch/check_import_completeness.py flags "sliced line 509:
   fair_read_yield_seconds" on the pre-fix tree (rc 1) and "NO MISSING NAMES" on the fixed tree
   (rc 0). It confirms the finding's other half: `fair_read_yield_seconds` was the ONLY name the move
   dropped - every other name the fourteen bodies read from server.py is bound, lazily imported, or
   generate.py's own.

### F2 - LOW: the report's Step 0 table misstates split-d

Fixed (commit 0709422994): the row now reads "10 hunks, 14+/190- (the serve-import line plus
close_for_restart, _engine_ready, unload, _is_running, delete_leftover, start_queue_watch,
set_conv_priority, _progress, _turn - part D's driver/queues moves) | none (no hunk reaches a
generate-row method)". The figures were re-measured for the fix, not copied:
`git diff saguaro/q1-int-p5b...saguaro/q1-p11-server-split-d -- serve/server.py` is 10 hunks, +14/-190
(merge-base 0befbe9e0d) - the review's own "9 hunks ... 5+/116-" is off (its enumeration names the
same ten items; the hunk count and stat do not match the command it cites). The substance is exactly
as the review says: no hunk touches a generate-row method (the Step 0 scan compared the generate-group
bodies, which is why it found nothing - the "no diff" cell overreached what the scan established), so
the plan's stays/moves conclusion for split-d is unaffected.

### F3 - LOW: the report's frontend-name count is off by one

Fixed (commit 2cf64af29c): "all 30" -> "all 29", with the block's location (:194-200) added. Re-counted
by AST for the fix: the block carries 29 names, and each of the 29 was re-verified to keep a reader
outside the import - the substance (no dead import, nothing owed a cleanup) holds, the count was wrong.

### F4 - LOW: six helpers framed as "not dead"

Fixed (commit 4dcdd9c515): the bullet now says what is true - each of the six (THINK_GRACE,
without_reasoning, reclose_as_reasoning, fair_slice_seconds, fair_read_seconds, own_prompt_figures)
appears exactly once in server.py, at its own definition (re-counted for the fix): dead code there
pending a later part's move - and LOOP_STOP and think_boundary are different names that do keep
in-file readers (`_answer`'s handler at :7862, the :1164 helper). Keeping them stays disclosed as O3
(ARCH 16's generate row lists Service methods only; a later part should move them). No code changed -
moving the six is a later part's work, not this review's.

## Tests run (CPU-only, TMPDIR=scratch, CUDA_VISIBLE_DEVICES empty, one module at a time)

- **serve.test_generate** (the pin the plan adds, with the new test in it): **4 OK** on the fixed tree
  (the pin's 3 unchanged + FairReadPauseResume); the new test alone **fails with the exact NameError**
  on the pre-fix tree (verified by restoring 616c829e76's generate.py under it, then putting the fix
  back - the tree is clean, `git status` empty).
- **The serve suite** (the plan's check, `python -m unittest discover -s serve -p "test_*.py" -t .`):
  **Ran 2290, OK (skipped=24), rc 0** (scratch/serve-suite-fix.log; +1 vs the reviewer's 2289 = the
  new test). The two documented timeout flakes (test_load_crash's RealCrash, test_starting's RealStart)
  passed on this run without a rerun.
- **The four report-fix commits touch only REPORT-p11-server-split-e.md** - no Python the suite reads,
  no rerun owed (the report's O2 precedent, and the F1 commit's suite run gates the only code change).
- **Lints and gates:** tools/lint/err_lint.py clean; tools/lint/layering.py rc 0 - 7 edge classes,
  106 sites, unchanged (the added lazy name is the same generate -> server pattern, no new class);
  tools/check_env_ban.py rc 0 - 3119 reads / 2266 pairs, unchanged (the fix adds no env read:
  SAGUARO_FAIR_READ_YIELD_S's read stays serve/server.py:911's). serve/qfn_engine.py untouched (the
  extract rule inapplicable, as at the review).

## GPU tests owed to the manager

**None from this diff**: the change is CPU-only Python (one name in a lazy import + an offline test);
no engine source, no C++, no generated file, no card. The pre-existing int-p5b GPU debts ride
unchanged.

## Commits (named-path adds; the one -f disclosed; never git add -A; no attribution lines)

1. 91bf326584 - F1: serve/generate.py's lazy import + serve/test_generate.py's FairReadPauseResume
2. 666f8a4322 - F1 (the report's half): the false "lazy reads resolve" claim corrected
3. 0709422994 - F2: the Step 0 table's split-d row
4. 2cf64af29c - F3: the frontend-import count, 29
5. 4dcdd9c515 - F4: the six helpers' framing
6. (this file) - FIX-REPORT.md, committed with `git add -f`: the shared info/exclude names it (line
   43), the house way for the report files (the branch's own REPORT, O1)

## Rules checked

No GPU, no engine, no nvidia-smi, no CUDA/HIP binary. Worktree containment: relative paths only,
nothing read or written outside it; scratch/ for the scan script and the suite log. Only the plan's
named tests (the serve suite; the pin the plan adds), one module at a time. serve/qfn_engine.py
untouched. Named-path commits, no git add -A, no stash, no cd/cd .., no pkill/pgrep -f. No
Co-Authored-By / Claude-Session / Assisted-by lines. No SPEC/plan/generated file touched. No existing
test changed or weakened (the new test is additive; the pin's assertions and fixture untouched).