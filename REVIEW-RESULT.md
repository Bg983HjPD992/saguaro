# REVIEW-RESULT-p11-server-split-e

VERDICT: FIX-FIRST

Review of `git diff 0befbe9e0d7daaf3f13a1dc551460d29534b091e..HEAD` (4 commits: 4a159bad82 the pin,
0a8007b162 the move, 24a1f7122c the attribution, 5c0c551c0b the report) against PLAN-p11-server-split-e.md
and REPORT-p11-server-split-e.md. Reviewer ran CPU-only checks and the plan's named tests (list below);
nothing outside this worktree was read or written; scratch/ holds the reviewer's scripts and logs.

The move is clean in almost every respect - all fourteen bodies verbatim (re-verified by AST diff), the
pin byte-identical against a fresh pre-move recording, the suite green at HEAD - but the move dropped one
name with it: `sliced` calls `fair_read_yield_seconds()` without importing it, so the fair-read pause
resume path crashes with a NameError on any server running with `SAGUARO_FAIR_READ_S` set. That breaks
the plan's core requirement ("Output must be identical") on a reachable, documented path, and no test in
the tree covers it. FIX-FIRST on F1.

## Findings

### F1 - HIGH (blocks merge): NameError in the moved `sliced` - `fair_read_yield_seconds` unimported

- serve/generate.py:509 calls `fair_read_yield_seconds()`. The name is defined at serve/server.py:911
  (it stayed in server.py - it is not a Service method and not on ARCH-16's generate row), and it is
  neither imported at serve/generate.py's top (lines 17-25: json, os, time, Iterator, loop_guard,
  CALL_END) nor in `sliced`'s lazy `from serve.server import (...)` (serve/generate.py:211-212, which
  carries LOOP_STOP, PRIORITY_HIGH, PRIORITY_NAMES, fair_read_seconds, fair_slice_seconds,
  own_prompt_figures, think_boundary - but not fair_read_yield_seconds). In the base tree the call sat
  inside server.py's `_sliced`, where the name resolved at module level; the move did not carry it over.
- Reachable path: `SAGUARO_FAIR_READ_S` set > 0 (default 0; the feature is documented,
  docs/DIVERGENCE.md:699, "upstream PR #144's"), a multi engine with `can_pause`, a prompt read in
  progress (`pp[0] < pp[1]`) running past `read_s` with a request waiting behind it - then
  serve/generate.py:283-291 sets `paused_for` and pauses, and on the resume serve/generate.py:508-513
  hits the unbound name. The request thread dies mid-answer with `NameError: name
  'fair_read_yield_seconds' is not defined` - the feature is broken for every request that hits it.
- Demonstrated, not theoretical: scratch/repro_nameerror.py drives `generate.sliced` along that path on
  HEAD -> "REPRODUCED: NameError ... name 'fair_read_yield_seconds' is not defined" (the pause line and
  the fair-slice line print first, then the crash on resume); scratch/repro_nameerror_premove.py drives
  the identical scenario against 0befbe9e0d's serve/ (scratch/premove/) -> completes, no NameError. The
  move introduced it.
- No test can see it: no test sets SAGUARO_FAIR_READ_S - serve/test_priority.py:107-112 scrubs it from
  the environment - so the plan's own check (the serve suite) stays green over the break. The report's
  claim (REPORT lines 63-64) that "every name the moved code read from server.py still lives there (the
  lazy reads resolve; the suite is green)" is false for this name: it lives in server.py, but no lazy
  read was added for it.
- Fix: add `fair_read_yield_seconds` to the lazy import at serve/generate.py:211-212 (one word), and add
  a test that drives the fair-read pause-resume path (a fake engine with `multi`, `can_pause`, a `_tls.pp`
  progress and a non-empty `waiting_behind`, SAGUARO_FAIR_READ_S armed) so the plan's check covers the
  path the move broke. An import-completeness check over the moved bodies (the reviewer's AST scan,
  scratch/verify_verbatim4.py + the name-resolution scan it grew) would have caught it mechanically.

### F2 - LOW: the report's Step 0 table misstates split-d

REPORT line 22 says `saguaro/q1-p11-server-split-d` has "no serve/server.py diff". It has one: 9 hunks
(the serve-import line plus close_for_restart, _engine_ready, unload, _is_running, delete_leftover,
start_queue_watch, set_conv_priority, _progress, _turn - part D's driver/queues moves;
`git diff saguaro/q1-int-p5b...saguaro/q1-p11-server-split-d -- serve/server.py` is 5+/116-). None of
the hunks touch a generate-row method (reviewer verified by mapping every changed line to its method on
the merge-base blob), so the plan's "stays put" conclusion for split-d is unaffected - but the table
row is wrong as written.

### F3 - LOW: the report's frontend-name count is off by one

REPORT line 62: "all 30 serve.frontend import names still have a reader in server.py". The import block
(serve/server.py:194-200) carries 29 names, and all 29 do have a reader (reviewer verified: none has
zero occurrences outside the import). The substance - no dead import, nothing owed a cleanup - holds;
the count is 29, not 30.

### F4 - LOW: six helpers are now dead code in server.py; the report frames them as "not dead"

THINK_GRACE (serve/server.py:1033), without_reasoning (:1061), reclose_as_reasoning (:1081),
fair_slice_seconds (:892), fair_read_seconds (:901) and own_prompt_figures (:8318) each appear exactly
once in server.py - at their own definition (reviewer verified). Their only reader is now
serve/generate.py (via the lazy imports). REPORT lines 64-67 say they "are not dead" and cite
LOOP_STOP and think_boundary as having in-file readers - but those two are different names (they do keep
in-file readers: serve/server.py:7862 and :1164); the six listed are precisely the ones with none.
Keeping them is defensible for a move-only change (ARCH-16's generate row lists Service methods only,
and O3 discloses the eventual homes), but the honest statement is: dead in server.py pending a later
part's move - not "not dead". A later part should move them; until then they are unread there.

## What checked clean (reviewer-verified, with evidence)

- **The move is verbatim.** All fourteen bodies (`_say_malformed`, `_say_repaired`, `_resumed_sampling`,
  the eight-method loop-guard group, `_sliced`, `run`, `lowered_think_budget`) match the base
  0befbe9e0d's Service methods as ASTs after the documented transforms (self->svc, @staticmethod
  dropped, the lazy `from serve.server import ...` lines as the only additions): 14/14 VERBATIM
  (scratch/verify_verbatim4.py). The fourteen Service delegators keep signature and decorators
  (serve/server.py:7313-7544 region), pass every argument through (incl. `_keep_suffix`'s `note` and
  `_sliced`'s `guard`), and the moved bodies call each other through the Service, so the tests' patches
  keep holding.
- **Step 0's conclusion holds.** Changed-line mapping against each branch's own merge-base blob: only
  int-p3d edits a generate-row method - `_answer` (its merge-base's lines 8056/8077/8080: the
  SCHED-11/ERR-10 `_max_wait_s` deadline block and the `yield from self._ensure_engine(cancel, stat)`
  wait) - and `_answer` stays put, as the plan's rule requires ("one an active branch edits stays put";
  the report says which). p5-conv-identity, int-p6c, p11-server-split-c, p11-server-split-d and
  int-p11a touch none of the fifteen (split-c's hunks reach `_closed_as_rendered`, `_opens_thinking`,
  `_collapse` - the families row - with `_keep_suffix`'s last line as untouched context only).
- **The pin is real and byte-identical.** The reviewer re-recorded the golden from the pre-move tree
  (0befbe9e0d's serve/ + the new test file, scratch/premove/): the output matches the committed
  serve/fixtures/generate_golden.json byte for byte (diff rc 0) - the fixture truly was recorded before
  the move. serve/test_generate.py passes on HEAD (3 OK), and its sanity test (serve/test_generate.py:122)
  pins the trio's facts (guard counts 3/1, four engine calls, the resumed call's repetition_penalty and
  `_turn_hist`, the complete tool_call), so the golden is not a comparison against nothing. The scenarios
  drive the moved code end to end (run -> _answer -> sliced -> the guard group -> _resumed_sampling,
  through the new module and the delegators).
- **The suite is green at HEAD.** `python -m unittest discover -s serve -p "test_*.py" -t .`:
  Ran 2289, OK (skipped=24), rc 0 (scratch/serve-suite-review.log) - 2286 baseline + the pin's 3. The
  two documented timeout flakes (serve/test_load_crash.py's RealCrash, serve/test_starting.py's
  RealStart - the report's baseline errors=2) passed on this run without a rerun. Default-config
  behaviour (fair slice/read off, guard on and off) is unchanged: verbatim bodies + the pin + the suite.
- **The attribution commit is exactly as described.** config/env_reads_allow.txt +1 line
  (`serve/generate.py	SAGUARO_GLM_THINK_RESERVE`, correctly sorted between serve/frontend.py and
  serve/lifeline.py); serve/server.py's own copy in `_answer` keeps its pair (serve/server.py:7756,
  allowlist :957). tools/check_env_ban.py: rc 0, "3119 reads, all in the allowlist (2266 pairs)" -
  the report's figures.
- **serve/qfn_engine.py: 0-line diff** (not in any commit's file list). engines/qfn/serve/ and
  tools/saguaro/extract_qfn_engine.py are absent from this tree, and the file self-declares itself the
  source (serve/qfn_engine.py:4) - the extract rule never engaged, as the report says. No generated
  file touched by hand.
- **No cycle, no dead import.** `import serve.generate` and `import serve.server` clean standalone
  (the lazy reads resolve at call time; every name they carry exists in server.py - except F1's). All
  29 serve.frontend names keep a reader (F3's count). CALL_END's in-file readers at serve/server.py:4379
  and :8107, as the report says.
- **Locks, threads, stdout.** status_lock is a plain threading.Lock (serve/server.py:4297) - the moved
  code acquires it at the same sites as the base (say_repaired, kept_going, tool_blocked, tool_repeat,
  loop_noted, sliced's three blocks), verbatim, with no new nesting (e.g. `_loop_noted` is still called
  from `sliced` with no lock held); the delegators add no locks. No new threads. Every moved print keeps
  `flush=True`; the pin fixes the event order within a turn.
- **Lint.** tools/lint/err_lint.py clean on serve/generate.py, serve/server.py, serve/test_generate.py;
  tools/lint/layering.py rc 0 - "7 edge classes, 106 sites", no new class from serve/generate.py (the
  kernels->families edge is the pre-existing C++ include edge) - the report's figures.
- **Hygiene.** No Co-Authored-By / Claude-Session / Assisted-by lines in any of the four commits. No
  existing test file changed and no assertion weakened (the diff touches only the report, the allowlist
  text, the new fixture, serve/generate.py, serve/server.py and the new test) - the brief's "test
  changed from answered to refused/fails" trigger does not apply. No absolute paths or secrets in the
  new files (the test builds its paths from `__file__`; the fixture carries no /data|/home|/opt string).
  Named-path commits, linear chain off int-p5b's tip, working tree clean.

## Plan conformance

PLAN-p11-server-split-e.md carries no numbered items and names no PLAN-UPDATE / RCA as binding; the rows
below are its requirements, in order.

| # | PLAN requirement | Status |
|---|---|---|
| 1 | Step 0: list which of the moved methods the six named active branches change (`git diff int-p5b...saguaro/q1-<b> -- serve/server.py`); one an active branch edits stays put, say which | done (5c0c551c0b records it; reviewer re-verified all six branches by changed-line mapping: only int-p3d edits `_answer`, which stays - but the table misstates split-d's diff, F2) |
| 2 | Move ARCH-16's generate-row methods: `run`, `_sliced`, `lowered_think_budget`, `_resumed_sampling`, the loop-guard group, `_say_malformed`/`_say_repaired` (bodies verbatim) | done (0a8007b162; 14/14 verbatim by AST diff - but the move is not behaviour-preserving on the fair-read path, F1) |
| 3 | `_answer` stays put because an active branch edits it, and the report says which | done (int-p3d; stated in the report and the commit message; reviewer verified int-p3d's hunks inside `_answer`) |
| 4 | "Output must be identical: the serve suite's answer/stream/tool-call tests are the check" | broken (F1): the plan's own check passes (suite green, pin byte-identical), but the move changed behaviour on the fair-read pause-resume path, which no test covers - the requirement itself is not met until F1 is fixed |
| 5 | Add a test driving one turn through a fake engine (thinking on, a tool call, a loop-guard close) pinning the emitted stream before and after the move | done (4a159bad82, committed before the move; reviewer re-recorded from the pre-move tree: byte-identical; sanity test present; the scenarios drive the moved code through the new module) |
| 6 | Rules as part A: thin delegators on Service | done (0a8007b162: fourteen delegators, signatures and decorators kept) |
| 7 | One move-only commit | done (0a8007b162 is the only move commit; the pin precedes it, the attribution follows separately) |
| 8 | Cleanup separate | done (no cleanup owed: no dead import - verified; the six generate-only-read helpers stay in server.py, disclosed as O3 - dead code in server.py pending a later part, F4) |
| 9 | Serve suite green after each commit | done (reviewer-verified at HEAD: Ran 2289, OK skipped=24; the coder gated the base and the post-move state - commit 2's tree - and the allowlist-only commit 3 was not re-run, disclosed as O2; its own gate check_env_ban is rc 0, reviewer-verified) |
| 10 | REPORT-p11-server-split-e.md untracked | done per the run instruction (the report is committed with `git add -f`, disclosed as O1 - the plan's word "untracked" yields to the run instruction "until its report is committed", the parts A-D precedent) |

No required item is missing: the one broken requirement is row 4's underlying "output must be identical",
and F1 is the reason for the FIX-FIRST verdict. No test was changed from answered to refused/fails and
no assertion weakened.

## Tests the reviewer ran (CPU only, TMPDIR=scratch, CUDA_VISIBLE_DEVICES empty, one module at a time)

- serve.test_generate (the plan's pin): 3 OK.
- The serve suite (the plan's check, `discover -s serve -p "test_*.py" -t .`): Ran 2289, OK
  (skipped=24), rc 0.
- The plan names no other test module. Non-test verification: tools/check_env_ban.py (rc 0),
  tools/lint/err_lint.py (clean), tools/lint/layering.py (rc 0), the import check, the pre-move golden
  re-record, and the two NameError repro scripts (all above). No GPU, no engine, no nvidia-smi, no
  CUDA/HIP binary; nothing outside the worktree.

## GPU tests owed to the manager

None from this diff: the change is CPU-only Python (a move of the turn's stream shaping, the loop
guard's server side, the fair-slice loop); no engine source, no C++, no generated file, and the new test
is offline (the tree's template, the byte tokenizer, a stub engine). The pre-existing int-p5b GPU debts
ride unchanged. (The reviewer ran no GPU test, per the run instruction.)

Rules checked: none touched (the diff touches no SPEC rule; plans/arch-next/SPEC-saguaro.md is not in
this worktree - nothing in the change reaches a rule the spec names).