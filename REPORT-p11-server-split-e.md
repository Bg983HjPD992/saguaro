# REPORT-p11-server-split-e - 1.4 P11 item 1, part E: serve/generate.py out of serve/server.py

Base: int-p5b (0befbe9e0d). Plan: PLAN-p11-server-split-e.md; ref/ARCH-16-server-split.md section 16's
serve/generate.py row. Runs beside parts A-D (each on its own branch off the same base); this branch touched
only the generate module, serve/server.py's delegators for it, and the env-read attribution the move owes.

## Step 0 - which of the moved methods the active branches change

The plan's first step: `git diff saguaro/q1-int-p5b...saguaro/q1-<b> -- serve/server.py` for each named
branch. The three-dot diff's old side is each branch's OWN merge-base (p5-conv-identity: a8b29c9a0f,
int-p3d: 8136ddd990, int-p6c: 3a4977c09b; split-c, split-d and int-p11a branch from 0befbe9e0d = int-p5b's
tip), so every hunk was mapped against its merge-base blob by method NAME - the 15 generate-group methods'
bodies extracted from each merge-base and from the branch tip and compared (scratch/which_methods_changed.py,
output scratch/which_methods_changed.out; scratch/step0.md records the table):

| Branch | server.py diff vs int-p5b | generate-group edits |
|---|---|---|
| saguaro/q1-p5-conv-identity | 4 hunks (RateSampler, RequestStat, one Service hunk, _qfn_engine_class) | none |
| saguaro/q1-int-p3d | ~50 hunks | **_answer** (the SCHED-11/ERR-10 max_wait_s deadline on `cancel`, and `yield from self._ensure_engine(cancel, stat)` in place of `self.ensure_engine()`); its other near-region hunks are prometheus, prepare's vision-encode and _queue_wait's WaitExpired check - outside the generate row |
| saguaro/q1-int-p6c | 12 hunks (conv_ui, Service init, json_from_text, jobs, make_handler) | none |
| saguaro/q1-p11-server-split-c | 6 hunks (its families move: chat_prompt/tokenize/detokenize/count_tokens, _closed_as_rendered, _opens_thinking/_collapse delegators) | none (its hunks end at the families row's methods; _say_malformed's @staticmethod line is context) |
| saguaro/q1-p11-server-split-d | 10 hunks, 14+/190- (the serve-import line plus close_for_restart, _engine_ready, unload, _is_running, delete_leftover, start_queue_watch, set_conv_priority, _progress, _turn - part D's driver/queues moves) | none (no hunk reaches a generate-row method) |
| saguaro/q1-int-p11a | large (admin/metrics/conv_ui/auth moves) | none |

So **`_answer` stays put** (the plan's "one an active branch edits stays put"): int-p3d's SCHED-11 deadline
and its engine-ensure wait live inside it. Everything else ARCH-16 lists for the generate row moved -
fourteen methods: `_say_malformed`, `_say_repaired`, `_resumed_sampling`, the loop-guard group
(`_loop_guard_on`, `_guard_piece`, `_block_suffixes`, `_keep_suffix`, `_kept_going`, `_tool_blocked`,
`_tool_repeat`, `_loop_noted`), `_sliced`, `run`, `lowered_think_budget`.

## What changed - the move (one move-only commit)

- **serve/generate.py** (0a8007b162, 575 lines) - the fourteen as functions of the Service, part C's shape:
  bodies verbatim (`self.` -> `svc.`, `def <name>(self,` -> `def <fn>(svc,`; the staticmethods -
  `say_malformed`, `resumed_sampling`, `lowered_think_budget` - keep their shape without svc), mechanically
  diffed against the base (scratch/make_generate.py extracts, scratch/check_verbatim.py checks: **ALL
  VERBATIM**, re-run against the pre-move copy after the edit). The one addition per house pattern: the
  lazy reads of the serve/server.py names the moved code needs - server.py imports generate.py, so the
  reads cannot sit at the top (part C's count_tokens / part B's auth.note_priority_cap pattern):
  `guard_piece` reads Detokenizer; `sliced` reads LOOP_STOP, PRIORITY_HIGH, PRIORITY_NAMES,
  own_prompt_figures, fair_read_seconds, fair_slice_seconds, think_boundary; `run` reads
  reclose_as_reasoning, without_reasoning, IK2_HIDDEN_THINK; `lowered_think_budget` reads
  THINK_GRACE, THINK_TINY_LIMIT. Top-level imports are cycle-free: serve/loop_guard.py and
  serve/frontend.py (CALL_END) import no serve.server name (verified: `import serve.generate` clean
  standalone). The moved bodies call each other **through the Service** (`svc._guard_piece`,
  `svc._resumed_sampling`, `svc._loop_noted`, `svc._closed_as_rendered`, `svc._read_position`,
  `svc._opens_thinking` from block/keep_suffix), so the tests' patches keep holding and parts C/D's future
  delegators slot in unchanged.
- **serve/server.py** (+15/-500, same commit) - the fourteen Service methods are thin delegators (part B's
  shape: signature and decorators kept, `return generate.<fn>(self, ...)   # (serve/generate/: ...)`, no
  docstring on the delegator); `generate` joins the serve-import line (line 86). `_answer`, `_note`,
  `_progress`, `_turn`, `_queue_wait`, `_read_position`, `_closed_as_rendered`, `_opens_thinking`,
  `_collapse` and the module-level helpers stay (ARCH 16 gives them to other rows or none).
- **Attribution (24a1f7122c, separate)** - `lowered_think_budget` took the server's one env read with it
  (`SAGUARO_GLM_THINK_RESERVE`): config/env_reads_allow.txt keys reads by (file, name), so it was
  regenerated with its house tool (tools/check_env_ban.py --write; the reviewed diff: +serve/generate.py
  SAGUARO_GLM_THINK_RESERVE, nothing else - serve/server.py's own copy in `_answer`, which stays, keeps its
  pair; 2266 pairs from 3119 read sites, check rc 0 after; the int-p11a admin-move fix's shape).
  tools/test_check_env_ban carries no count pin; cfg7's KEY_FILES globs serve/*.py, so generate.py is
  scanned - it reads no config key, no pin owed.
- **Cleanup: none owed** (part B's shape) - the AST/word-count pass found no dead import: all 29
  serve.frontend import names (:194-200) still have a reader in server.py (CALL_END among them -
  :4379 and :8107),
  and every name the moved code read from server.py lives there - except one the move's lazy reads
  missed, as the review found (F1): `fair_read_yield_seconds`, which the resumed fair-read pause calls
  (serve/generate.py:509). It lives in server.py, but no lazy read was added for it, so the claim
  "the lazy reads resolve" was false for that name - a NameError on the fair-read pause-resume path,
  which no test covered. Fixed after the review: the lazy import carries it now, and
  serve/test_generate.py's FairReadPauseResume drives the path (it fails with the exact NameError on
  the pre-fix tree); an AST name-resolution scan over the moved bodies finds no other gap. Six names
  now have their ONLY reader in serve/generate.py - THINK_GRACE,
  without_reasoning, reclose_as_reasoning, fair_slice_seconds, fair_read_seconds, own_prompt_figures:
  each appears exactly once in server.py, at its own definition - dead code there pending a later
  part's move (LOOP_STOP and think_boundary are different names, and they do keep in-file readers:
  `_answer`'s LOOP_STOP handler at :7862, the :1164 helper). Keeping them is defensible for a
  move-only change - ARCH 16's generate row lists Service methods only - so they stay; see O3.

## The pin - output byte-identical (4a159bad82, committed first)

**serve/test_generate.py + serve/fixtures/generate_golden.json** (44.6 KB): the plan's test - one request's
turn through a fake engine (the tree's own qwen3 template, the byte tokenizer, a stub engine that continues
an answer from wherever the prompt says it got to; offline, no GPU, no engine):

- **thinking on, a tool call, a loop-guard close - one turn** (the plan's trio): thinking on; the model
  loops in the thinking (the guard penalises twice, then CLOSE_THINKINGs it at token 409); the answer is a
  `read_file` tool call. Pinned: the whole stream (364 entries - 344 reasoning events, tool_start, 17
  tool_args, the complete tool_call with its name and arguments, the done), the four engine calls (each
  call's prompt length, limit and sampling - the three resumed calls carry the guard's repetition_penalty
  1.15 / penalty_last_n 128 and `_resumed_sampling`'s `_turn_hist: 2`), and the loop guard's counts
  (detected 3, penalised 2, thinking_closed 1).
- **a plain tool-call turn**: thinking off, "Reading the file." then the call - the content events, the
  tool events, one engine call, no guard activity.

Recorded from the tree BEFORE the move (scratch/gen_generate_golden.py, pre-move), committed with the
test; the golden is the pin - a diff after the move means the move changed behaviour. The sanity test keeps
the golden from being a comparison against nothing (it asserts the trio's facts, including the resumed
calls' sampling). One design note from recording it: a pure tool-call answer emits no "content" events by
nature - the guard's close token is yielded (traced: position 344 of the stream, in both this scenario and
test_loop_guard's third-loop test) and the parser leaves the reasoning, but the answer's text is the call
markup, so the events are tool_start/tool_args/tool_call; the plain turn pins the content events.

## Tests run and their results (CPU-only, one module at a time, TMPDIR=scratch, CUDA_VISIBLE_DEVICES empty)

- **Baseline (base tree, before any change):** serve suite
  (`python -m unittest discover -s serve -p "test_*.py" -t .`) - **Ran 2286, errors=2, skipped=24**
  (scratch/serve-suite-baseline.log; the two are the documented `p.wait(15)` TimeoutExpired flakes,
  serve/test_load_crash.py's RealCrash and serve/test_starting.py's RealStart - the same pair and counts
  as int-p5b's review and part C's baseline). Once-rerun, one at a time: **18 OK** + **24 OK**.
- **The pin (serve.test_generate):** OK on the pre-move tree (recorded from it, then run: 3 OK, twice -
  stable across processes), and **OK on the post-move tree** - the emitted stream byte-identical.
- **After the move (0a8007b162):** full serve suite - **Ran 2289, errors=2, skipped=24**
  (scratch/serve-suite-move.log; +3 = the pin's three tests), the same two flakes, once-rerun
  **18 OK** + **24 OK**. Green. (The attribution commit 24a1f7122c touches only the allowlist text - the
  suite never reads it; its own gate is tools/check_env_ban.py rc 0, verified after the --write.)
- **serve.test_loop_guard.Server.test_a_third_loop_in_the_thinking_closes_it** (run alone while
  designing the pin, to confirm the close mechanics): OK.
- **Lint:** tools/lint/err_lint.py clean on serve/generate.py, serve/server.py, serve/test_generate.py;
  tools/lint/layering.py rc 0 - 7 edge classes, 106 sites, no new class from serve/generate.py (the
  `kernels -> families` edge is the pre-existing C++ include edge, as at part C).
- **tools/check_env_ban.py:** rc 1 before the --write (the one new pair, said by name at
  serve/generate.py:564), rc 0 after (3119 reads, all in the allowlist, 2266 pairs).
- **Imports:** `import serve.generate` clean standalone; `import serve.server` clean with it (no cycle).

serve/qfn_engine.py: 0-line diff (not in any commit's file list; the file self-declares source at
serve/qfn_engine.py:4 and engines/qfn/serve/ + tools/saguaro/extract_qfn_engine.py are absent from this
tree - the extract rule never engaged, as at int-p5b and part C).

## GPU owed to the manager

**None from this diff**: the change is CPU-only Python (the turn's stream shaping, the loop guard's server
side, the fair-slice loop); no engine source, no C++, no generated file, no new test that needs a card.
The pre-existing int-p5b GPU debts ride unchanged.

## Commits (named-path adds, never git add -A; no attribution lines)

1. 4a159bad82 - the pin: serve/test_generate.py + serve/fixtures/generate_golden.json
2. 0a8007b162 - serve/generate.py (the move) + serve/server.py's fourteen delegators + the import line
3. 24a1f7122c - config/env_reads_allow.txt: the moved read's attribution follows serve/generate.py

(Step 0 changed no tracked file - its analysis lives in scratch/, which .gitignore carries; no cleanup
commit was owed, above.)

## Open questions

- **O1 the report's tracking**: the plan says "REPORT-p11-server-split-e.md untracked", the run
  instruction says commit it, and the shared info/exclude names the file (line 1795) - committed with
  `git add -f`, the house way (parts A-D and int-p11a disclosed the same deviation).
- **O2 the suite cadence**: the plan wants the serve suite green after each commit; the runs above gate
  the base and the post-move state (which covers commits 2 and 3 - the attribution commit changes no
  Python the suite reads; check_env_ban is its gate and it is rc 0). The per-commit rerun of the suite
  for commit 3 alone was not repeated (part C's O2's reasoning, one commit tighter).
- **O3 the six helpers whose only reader is now serve/generate.py** (THINK_GRACE, without_reasoning,
  reclose_as_reasoning, fair_slice_seconds, fair_read_seconds, own_prompt_figures): they stay
  serve/server.py's - ARCH 16's generate row lists Service methods, and each may have its own eventual
  home (the stream wrappers with http.py's StreamJob, the fair-slice timers with the env switches,
  own_prompt_figures with the driver figures). A later part can move them; until then the lazy reads
  resolve and the suite is green.
- **O4 the merge with parts A-D and int-p3d**: this branch adds `generate` to server.py's serve-import
  line (line 86) - parts A, B and C edit the same line (metrics/vision, admin/auth, families), so the
  merges will conflict there textually (trivial: keep both sides' names, as int-p11a resolved split-a +
  split-b). And `_answer` stays for int-p3d's sake: when the p3 lineage lands, `_answer` is the next
  generate move - its three edit sites (the deadline block, the `_ensure_engine` yield, the docstring's
  last line) move with it.
- **O5 the pin's fixture size**: generate_golden.json is 44.6 KB (the stream's text, event by event); if
  it ever chokes the repo's tooling the stream could be stored as its sha256 - kept as plain JSON so a
  diff reads as a diff (part C's O4's reasoning, at a quarter of its fixture's size).

## Rules checked

No GPU, no engine, no nvidia-smi, no CUDA/HIP binary (the change and every test run are CPU-only Python;
CUDA_VISIBLE_DEVICES empty, TMPDIR=scratch). Worktree containment: relative paths only, nothing read or
written outside it; scratch/ for the extractors, the golden recorder, the pre-move copy and the logs. No
sub-agents, no questions asked. Only the plan's named tests (the serve suite; the two flake modules
once-rerun as the suite's check; the pin the plan adds), one module at a time. serve/qfn_engine.py
untouched. Named-path commits, no git add -A, no stash, no cd .., no pkill/pgrep -f. No Co-Authored-By /
Claude-Session / Assisted-by lines. No SPEC/plan/generated file touched.