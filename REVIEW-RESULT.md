# REVIEW-RESULT-p11-server-split-e (re-review after the fix round)

VERDICT: MERGE-WITH-NITS

Re-review of `git diff 0befbe9e0d7daaf3f13a1dc551460d29534b091e..HEAD` (11 commits: 4a159bad82 the pin,
0a8007b162 the move, 24a1f7122c the attribution, 5c0c551c0b the report, 616c829e76 the prior review, then the
fix round 91bf326584 F1 + 0709422994/666f8a4322/2cf64af29c/4dcdd9c515 the report fixes + dbbfe6ff7a
FIX-REPORT.md; 8 files +3973/-646) against PLAN-p11-server-split-e.md, REPORT-p11-server-split-e.md and
FIX-REPORT.md. The prior review was FIX-FIRST on one blocking finding (F1, a NameError the move introduced on
the fair-read pause-resume path). I re-verified that fix both ways and re-ran every check from scratch; the
move is otherwise clean and the plan is fully met. One LOW residual remains (N1, a report-accuracy point with
no effect on this diff's code), so the verdict is MERGE-WITH-NITS, not a clean MERGE.

Reviewer ran CPU-only checks and the plan's named tests (list below); nothing outside this worktree was read
or written; scratch/ holds the reviewer's scripts (r2_*.py) and logs. No GPU, no engine, no nvidia-smi, no
CUDA/HIP binary; no sub-agents; no questions asked; relative paths only; no cd .., no git stash, no
git add -A.

## The prior review's findings, and their fixes (reviewer-verified)

- **F1 (HIGH - the prior review's FIX-FIRST trigger): FIXED and verified both ways.** The move's `sliced`
  called `fair_read_yield_seconds()` without the lazy import carrying it (a NameError mid-request on any
  server running `SAGUARO_FAIR_READ_S` > 0). The fix adds the name to `sliced`'s lazy read
  (serve/generate.py:211-213; the call it serves is at serve/generate.py:510; the name stays
  serve/server.py:911's). Verified independently:
  - My own name-resolution scan over every moved body (scratch/r2_imports.py) flags exactly one unresolved
    name on the pre-fix tree - `sliced line 509: fair_read_yield_seconds` - and **zero** on HEAD's
    serve/generate.py. It was the only name the move dropped.
  - The new test serve/test_generate.py's `FairReadPauseResume` (:224-275) drives `generate.sliced` through
    the pause and resume (a `multi`/`can_pause` engine, a `_tls.pp` read 40-of-100, a non-empty
    `waiting_behind`, `SAGUARO_FAIR_READ_S` armed). I ran it against the pre-fix tree (616c829e76's
    serve/, scratch/r2_prefix/): it **fails with the exact NameError** at generate.py:509. On HEAD it
    passes (serve.test_generate: 4 OK). The plan's check now covers the path the move broke.
  - The feature-OFF path is untouched by the fix: with `SAGUARO_FAIR_READ_S` unset (default 0) `read_s` is
    0.0, `paused_for` stays empty, and serve/generate.py:509 is never reached - so the pin (which runs
    feature-OFF) was never exposed to it, which is why F1 slipped past the suite before.
- **F2 / F3 / F4 (LOW, report-only): FIXED.** The Step 0 table's split-d row now reads "10 hunks,
  14+/190-" (I re-measured: `git diff saguaro/q1-int-p5b...saguaro/q1-p11-server-split-d -- serve/server.py`
  is 10 hunks, +14/-190, merge-base 0befbe9e0d - the figures match, and no hunk reaches a generate-row
  method). The frontend-import count is now 29 (I re-counted by AST: the `from serve.frontend import` block
  at serve/server.py:194-200 carries exactly 29 names, all with a reader outside the import). The six
  helpers' framing is corrected to "dead in server.py" (see N1 for the one residual inaccuracy).

## Findings (this re-review)

### N1 - LOW: the six generate-only-read helpers are not "only read by generate.py", and O3's "a later part can move them" is a trap for three of them

REPORT's cleanup bullet (lines 70-76) and O3 (lines 152-157) say six names - THINK_GRACE,
without_reasoning, reclose_as_reasoning, fair_slice_seconds, fair_read_seconds, own_prompt_figures - "have
their ONLY reader in serve/generate.py" and "A later part can move them". Each does appear exactly once in
serve/server.py, at its own definition (reviewer re-verified), and three of them (fair_slice_seconds,
fair_read_seconds, and THINK_GRACE - the latter's one test mention, serve/test_server.py:3596, is a comment)
are indeed read only by generate.py. But **three are also imported by tests the diff does not touch**:
`without_reasoning` by serve/test_inkling2_frontend.py:24,501-502 (`server.without_reasoning(...)`),
`reclose_as_reasoning` by serve/test_ds4_reclose.py:13,90 (`S.reclose_as_reasoning(...)`), and
`own_prompt_figures` by serve/test_loop_guard.py:1348 (`from serve.server import own_prompt_figures`). So
"only reader is generate.py" is not literally true, and O3's "a later part can move them" is incomplete:
moving any of those three out of serve/server.py breaks its test's import until the test is updated too.

This does **not** affect this diff: the helpers stay in serve/server.py, the three tests are unchanged, and
the suite is green at HEAD (2290, including test_ds4_reclose / test_inkling2_frontend / test_loop_guard), so
nothing is broken now. It is a report-accuracy point for the manager and for whichever later part acts on O3
(move the six, and update those three test imports in the same part). The prior review's F4 stated the same
"only reader is now serve/generate.py" claim and the fix kept it; this is the residual neither caught. No
code change is owed by this branch.

## What checked clean (reviewer-verified, with evidence)

- **The move is verbatim.** All fourteen bodies (`_say_malformed`, `_say_repaired`, `_resumed_sampling`, the
  eight-method loop-guard group, `_sliced`, `run`, `lowered_think_budget`) match the base 0befbe9e0d's
  Service methods as text after the documented transforms (def _name(self -> def <fn>(svc, body self. ->
  svc., @staticmethod dropped, the lazy `from serve.server import ...` lines as the only additions): 14/14
  VERBATIM (my own scratch/r2_verbatim.py, rc 0). The fourteen Service delegators keep signature and
  decorators and pass every base argument through (reviewer AST-checked each: `generate.<fn>(self, ...)` for
  the instance methods, no `self` for the three staticmethods, `_keep_suffix`'s `note` and `_sliced`'s
  `guard` included), and the moved bodies call each other through the Service, so the tests' patches and the
  later parts' delegators keep holding. `_answer` stays serve/server.py's (serve/server.py:7546) and is
  byte-identical base->HEAD (the move did not touch it).
- **No name the move needs is unresolved.** Every Name the fourteen bodies load resolves to a local binding,
  a serve/generate.py module-level name, a builtin, or the function's own lazy `from serve.server import`
  (scratch/r2_imports.py: 0 unresolved on HEAD; the same scan flags exactly F1's name on the pre-fix tree,
  confirming it was the only dropped name).
- **Step 0's conclusion holds.** Re-verified with the reviewer's own script (scratch/r2_step0.py), comparing
  each generate-group method's source between each branch's OWN merge-base and its tip (the plan's
  `int-p5b...branch` semantics): only **int-p3d** edits a generate-group method - `_answer` (its
  SCHED-11/ERR-10 `max_wait_s` deadline and its `_ensure_engine` wait) - and `_answer` stays put, as the
  plan's "one an active branch edits stays put" requires, and the report says which. p5-conv-identity
  (merge-base a8b29c9a0f), int-p6c (3a4977c09b), p11-server-split-c, p11-server-split-d and int-p11a
  (all three from 0befbe9e0d) edit none of the fifteen. split-d's server.py diff (10 hunks, 14+/190-)
  reaches no generate-row method.
- **The pin is real and byte-identical, in both directions.** The golden was recorded from the pre-move
  tree: I re-ran the pre-move pin (4a159bad82's serve/ + its test, scratch/r2_premove/) against the
  committed serve/fixtures/generate_golden.json - **3 OK**, so the fixture truly encodes pre-move output.
  The golden file is a 0-line diff from the pin commit to HEAD (the move never re-recorded it). On HEAD the
  same ThePin passes against the same golden (serve.test_generate: 4 OK), so the emitted stream is identical
  before and after the move. The scenarios drive the moved code end to end (run -> _answer -> sliced -> the
  guard group -> _resumed_sampling, through the new module and the delegators), and the sanity test
  (serve/test_generate.py:133-153) pins the trio's facts (guard counts 3/1, four engine calls, the resumed
  call's repetition_penalty and `_turn_hist`, the complete tool_call), so the golden is not a comparison
  against nothing. The pin runs feature-OFF (no SAGUARO_FAIR_* set), pinning the default path; the new
  FairReadPauseResume covers the feature-ON path F1 broke.
- **The suite is green at HEAD.** `python -m unittest discover -s serve -p "test_*.py" -t .`:
  **Ran 2290, OK (skipped=24), rc 0** (scratch/r2_serve_suite.log) - 2286 baseline + the pin's 3 +
  FairReadPauseResume. The two documented timeout flakes (serve/test_load_crash.py's RealCrash,
  serve/test_starting.py's RealStart) passed on this run without a rerun.
- **The attribution commit is exactly as described.** config/env_reads_allow.txt +1 line
  (`serve/generate.py	SAGUARO_GLM_THINK_RESERVE`, correctly sorted between serve/frontend.py and
  serve/lifeline.py); serve/server.py's own copy in `_answer` keeps its read (serve/server.py:7756) and its
  pair (allowlist :957); the moved read is serve/generate.py:565. tools/check_env_ban.py: rc 0, "3119
  reads, all in the allowlist (2266 pairs)" - the report's figures.
- **serve/qfn_engine.py: 0-line diff** (not in any commit's file list). engines/qfn/serve/ and
  tools/saguaro/extract_qfn_engine.py are absent from this tree, and the file self-declares itself the
  source (serve/qfn_engine.py:3) - the extract rule never engaged, as the report says. No generated file
  touched by hand.
- **Locks, threads, stdout.** status_lock is a plain threading.Lock (serve/server.py:4297, same base/HEAD -
  a nested acquire would deadlock). The moved code acquires it at the same eight sites as the base
  (say_repaired, kept_going, tool_blocked, tool_repeat, loop_noted, sliced's three blocks), verbatim; the
  call graph is preserved (the moved bodies call each other through the Service exactly as they called each
  other through self), so no new nesting is introduced, and the green suite confirms no deadlock. No new
  threads in serve/generate.py. Every one of the module's 16 prints keeps `flush=True`; the pin fixes the
  event order within a turn.
- **Lint.** tools/lint/err_lint.py clean on serve/generate.py, serve/server.py, serve/test_generate.py;
  tools/lint/layering.py rc 0 - "7 edge classes, 106 sites", no new class from serve/generate.py (the
  kernels->families edge is the pre-existing C++ include edge) - the report's figures.
- **Hygiene.** No Co-Authored-By / Claude-Session / Assisted-by lines in any of the eleven commits. No
  existing test file changed and no assertion weakened (the diff touches only the two report files, the
  allowlist text, the new fixture, serve/generate.py, serve/server.py and the new test serve/test_generate.py)
  - the brief's "test changed from answered to refused/fails" trigger does not apply. No absolute paths or
  secrets in the new files (the test builds its paths from `__file__`; the fixture carries no /data|/home|/opt
  string). Named-path commits, linear chain off int-p5b's tip, working tree clean.

## Plan conformance

PLAN-p11-server-split-e.md carries no numbered items and names no PLAN-UPDATE / RCA as binding; the rows
below are its requirements, in order.

| # | PLAN requirement | Status |
|---|---|---|
| 1 | Step 0: list which of the moved methods the six named active branches change (`git diff int-p5b...saguaro/q1-<b> -- serve/server.py`); one an active branch edits stays put, say which | done (5c0c551c0b records it; reviewer re-verified all six branches by merge-base->tip method-source comparison: only int-p3d edits `_answer`, which stays; the table's split-d figures re-measured and correct) |
| 2 | Move ARCH-16's generate-row methods: `run`, `_sliced`, `lowered_think_budget`, `_resumed_sampling`, the loop-guard group, `_say_malformed`/`_say_repaired` (bodies verbatim) | done (0a8007b162; 14/14 verbatim by the reviewer's own text diff, rc 0; the one name the move dropped, F1, is fixed in 91bf326584) |
| 3 | `_answer` stays put because an active branch edits it, and the report says which | done (int-p3d; stated in the report and the commit message; reviewer verified int-p3d's SCHED-11/`_ensure_engine` hunks inside `_answer`, and that `_answer` is byte-identical base->HEAD) |
| 4 | "Output must be identical: the serve suite's answer/stream/tool-call tests are the check" | done (the pin is byte-identical against a fresh pre-move recording, verified both directions; the suite is green at HEAD, 2290 OK; F1 - the one behavioural break, on the fair-read path - is fixed and covered by FairReadPauseResume, so the requirement now holds on every path the suite and the pin reach) |
| 5 | Add a test driving one turn through a fake engine (thinking on, a tool call, a loop-guard close) pinning the emitted stream before and after the move | done (4a159bad82, committed before the move; reviewer re-ran it from the pre-move tree: 3 OK against the committed golden; sanity test present; the scenarios drive the moved code through the new module) |
| 6 | Rules as part A: thin delegators on Service | done (0a8007b162: fourteen delegators, signatures and decorators kept, every argument passed through - reviewer AST-checked each) |
| 7 | One move-only commit | done (0a8007b162 is the only move commit; the pin precedes it, the attribution follows separately, and the F1 fix is its own disclosed commit) |
| 8 | Cleanup separate | done (no cleanup owed: no dead import - all 29 frontend names keep a reader, reviewer-verified; the six generate-only-read helpers stay in serve/server.py, disclosed as O3 - see N1 for the one residual inaccuracy in that disclosure) |
| 9 | Serve suite green after each commit | done (reviewer-verified at HEAD: Ran 2290, OK skipped=24, rc 0; the coder gated the base, the post-move state and the post-F1-fix state - every commit that changes Python the suite reads; the attribution-only commit 24a1f7122c and the report-fix commits change no Python and their own gates - check_env_ban rc 0 - hold; disclosed as O2) |
| 10 | REPORT-p11-server-split-e.md untracked | done per the run instruction (the report and FIX-REPORT are committed with `git add -f`, disclosed as O1 - the plan's word "untracked" yields to the run instruction "until its report is committed", the parts A-D precedent) |

No required item is absent or pushed to later by the coder: every row above is done. The one LOW finding
(N1) is a report-accuracy point, not a plan requirement, and does not block the merge. No test was changed
from answered to refused/fails and no assertion weakened (the diff adds only the new serve/test_generate.py).

## Tests the reviewer ran (CPU only, TMPDIR=scratch, CUDA_VISIBLE_DEVICES empty, one module at a time)

- serve.test_generate (the plan's pin, with FairReadPauseResume in it): **4 OK**.
- The serve suite (the plan's check, `discover -s serve -p "test_*.py" -t .`): **Ran 2290, OK
  (skipped=24), rc 0** (scratch/r2_serve_suite.log).
- The plan names no other test module. Non-test verification, all CPU-only: the verbatim text diff
  (scratch/r2_verbatim.py, 14/14 + 14 delegators, rc 0), the name-resolution scan (scratch/r2_imports.py:
  0 unresolved on HEAD, 1 - F1's - on the pre-fix tree), the pre-fix NameError reproduction (the new test
  under 616c829e76's serve/, fails at generate.py:509), the pre-move golden re-record (scratch/r2_premove/,
  3 OK against the committed golden), the Step 0 branch check (scratch/r2_step0.py), tools/check_env_ban.py
  (rc 0), tools/lint/err_lint.py (clean), tools/lint/layering.py (rc 0), the import/lint/hygiene greps
  above. No GPU, no engine, no nvidia-smi, no CUDA/HIP binary; nothing outside the worktree.

## GPU tests owed to the manager

None from this diff: the change is CPU-only Python (a move of the turn's stream shaping, the loop guard's
server side, the fair-slice loop; the fix is one name in a lazy import plus an offline test); no engine
source, no C++, no generated file, and the new test is offline (the tree's template, the byte tokenizer, a
stub engine). The pre-existing int-p5b GPU debts ride unchanged. (The reviewer ran no GPU test, per the run
instruction.)

Rules checked: none touched (the diff touches no SPEC rule; plans/arch-next/SPEC-saguaro.md and
ref/SPEC-saguaro.md are both absent from this worktree - ref/ carries only ARCH-16-server-split.md - and
nothing in the change reaches a rule the spec names).