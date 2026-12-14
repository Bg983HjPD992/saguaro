# REVIEW-RESULT - check-toolcall-in-think (Strata #8073 - a Qwen4 turn's tool calls written inside its thinking are lost as reasoning)

**Verdict: MERGE.**

Scope note: this review covers `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` (3 commits: `e2287ee5f9`
the fix - `serve/frontend.py` +37/-4, `serve/server.py` +7/-2; `9be522d8e1` the tests - `serve/test_qwen4_tool_tags.py`
+104/-0; `8b375b7ae9` the REPORT +179/-0; code +148/-6 over 3 files, exactly as REPORT:8 states), read-only against
PLAN-check-toolcall-in-think.md and REPORT-check-toolcall-in-think.md. **No correctness bug.** The CHECK's "calls
lost" branch is the right one and I reproduced it independently: at base, the parser loses every call of the
#8073 shapes (`calls=[]` for S1/S2/S3 at all widths), and the turn-end salvage compensates only for a single
trailing call (REPORT:40-42's claim verified in the code - the salvage keeps just the last `tool_call`,
serve/server.py:8390-8393). The port is minimal and exact - a marker-keyed hold-back with a direct-call-chain gate
in the parser (serve/frontend.py:2050-2087) plus a narrow salvage guard (serve/server.py:8381-8389) - scoped so
nothing outside Qwen4's shape changes: non-`call_marks` token parsers take an early return that is the old code
verbatim (2060-2064), and the guard is a no-op wherever `Service.call_marks` is empty, which is every non-Qwen4
engine (server.py:4275-4276). The 7 new tests really pin the change - my red run against the base source fails
exactly the four tests REPORT:109-115 names and passes the other three - and all nine modules of the report's table
re-ran green here, one at a time, CPU-only, with matching counts including both pre-existing skip sets. No findings
at nit level or above; four INFO observations (section 8), none blocking. The report's GPU list (none) stands.

## 1. The parser fix, verified hunk by hunk (serve/frontend.py)

- **The new branch (2050-2087)** sits inside `if self.token_only_end:` in `_feed`'s reasoning state, reached only
  where `self.call_marks` - Qwen4 alone (server.py:4275-4276 builds the marks dict only for `template.qwen4` with
  both call ids; the parser's `call_marks` flag at 7873 follows it). Trace of the four arms:
  - **marker absent (2065-2071)**: `self._hold(self.buf, (THINK_END,))` (2010-2017) holds the longest suffix that
    is a proper prefix of `</think>` (<=7 chars) and emits the rest as reasoning - the marker split across feeds is
    completed by the next piece before the decision (verified at width 1 by the tests).
  - **marker present, call mark directly after (2072-2082)**: the text before the marker goes out as reasoning;
    `tail = after.lstrip()`; `tail.startswith(self.call_start)` - the mark is one character (`CALL_MARK = "\ue0f0"`,
    frontend.py:852), so this is exactly "the first non-whitespace piece after the marker is the mark", the plan's
    "only whitespace between" - close the reasoning (`state, lead = "content", True`, `fence/line/ticks` reset -
    the same reset `_close_reasoning_raw` does at 2026-2027), drop the marker, `continue` into the content branch,
    which reads the call at the mark (2158-2197). Whitespace between marker and mark is dropped, not emitted
    (2192-2194: `buf[:i].strip()` empty -> no content event) - streamed and whole agree. The `in_code` quoted-call
    exemption is already mark-blind (2180: `and not self.call_marks`), so a mark is never treated as a quoted tag.
  - **marker present, nothing but whitespace after, not final (2083-2084)**: hold; the next piece or `finish()`
    decides. `finish()` flushes the hold as reasoning (`_finish_raw` 2281-2289) - the `final=True` re-feed at
    2269-2270 is `quoted_think_end`-only and Qwen4 never sets it (7864: `glm_effort`), so the hold leaves by 2281;
    the marker is not lost at end of stream.
  - **marker present, any other text (2085-2087)**: release `THINK_END` as reasoning and continue in reasoning -
    the quote/draft case; a later marker in the same buffer is re-found on the next loop iteration (the marker is
    consumed each pass, so no spin; every iteration either consumes the 8-char marker or returns).
- **The gate reads all calls after the marker** (S2's both edits), because the call is read in the parser's normal
  stream path - not re-parsed once at turn end - which is exactly what the salvage could not do (8390-8393 keeps
  only the last). REPORT:69-71's claim verified.
- **`_think_tail` is not tracked on this path** (raw `Event("reasoning", ...)` instead of `self._reasoning`):
  `_think_tail` feeds only the `quoted_think_end` arm (2099-2108), which a `token_only_end` parser never reaches -
  the old branch emitted raw events here too, so nothing is lost.
- **Marks left in reasoning still go out as tag text** - `_shown` (2292-2299) unmarks every reasoning/content event
  for `call_marks` parsers, unchanged; the salvage's text parser and the client see `<tool_call>`/`</tool_call>`.
- **A side benefit, observed in my runs**: on the positive shape the parser now ends the reasoning at the written
  marker, so the engine's EOS lands in content state and the think-restart machinery (server.py:8187-8239) does not
  fire - at base the same turn printed "an end-of-turn marker inside it is a quote - going on with the thinking
  (1. of 2)" (scratch/red_run.log) and after the fix it is gone (scratch/green_tool_tags.log). INFO-4.

## 2. The salvage guard, verified (serve/server.py:8381-8389)

- **The guard**: `not called and thought.rstrip().endswith(CALL_END) and not (self.call_marks and THINK_END in
  thought)`. `Service.call_marks` is a dict, non-empty only for Qwen4 (4275-4276), so for every other engine the
  added conjunct is falsy and the condition reduces to the old one verbatim - the DeepSeek salvage path is
  unchanged (REPORT:86-88's claim verified).
- **The guard's premise holds on Qwen4**: a call the parser read in-stream sets `called` (8350), so the salvage is
  never reached for it; `THINK_END in thought` exactly when the parser released a written marker as reasoning -
  the call-chain path consumes the marker (2077-2082), so a marker that keyed a read call is not in `thought`.
  A trailing call the parser did not read is therefore one after prose between the marker and the call - the PR's
  negative - and the guard keeps it text (the note path at 8397-8402 prints the pre-existing line and sends
  `THINK_STOP_NOTE`; my green run shows exactly that line for the negative test).
- **The DeepSeek-style salvage still works on Qwen4** when no marker was written: `thought` holds no `THINK_END`,
  the guard passes, and the fresh `new_parser(False, marks=False)` (8391) reads the text tags - unchanged.
- **The restart-off boundary is disclosed, not hidden**: with think-restart armed (production Qwen4 + thinking,
  7049-7054) an EOS landing in a still-reasoning parser resumes the turn (8187-8239, `close_reasoning` at 8211 on
  the last restart), so the salvage is not the only reader there; the guard covers the restart-off/exhausted case,
  which `test_serving_the_negative_stays_text_when_the_think_restart_is_off` pins (test file 218-221, 233-238).
  REPORT:164-174 states both. INFO-3 records the one shape where pre-fix salvage would have read a call and the
  guard now keeps it text.

## 3. Behaviour with the feature OFF is unchanged (byte-identical paths)

- **`token_only_end=False` parsers**: the new code is entirely inside `if self.token_only_end:` - untouched.
- **`token_only_end=True, call_marks=False` (DeepSeek, GLM, MiniMax, Hy4)**: `if not self.call_marks:` (2060)
  runs the old four statements verbatim (emit `buf` as reasoning, clear, return) - same events, same order.
- **Non-Qwen4 salvage**: empty `call_marks` dict -> guard no-op (section 2).
- **Qwen4 with thinking off**: the parser opens in content state; the reasoning branch is unreachable.
- **Qwen4 without an end-of-thinking token** (`think_end_id` None -> `token_only_end` False at 7845-7863): old path.
- The shared-token engines re-ran green as the report says (section 6): ds41-conformant 36, MiniMax 13 (skipped=1),
  Hy4 34 (skipped=3) - the skip sets are identical at base (my base-tree runs), so none of the skips is new.

## 4. Locks, threads, stdout

The diff adds no lock, no thread and no new output line; nothing is acquired anywhere in the changed paths (pure
parser/server-logic on the serve thread). The one stdout change is reachability: the pre-existing
"a tool call written in the thinking was not read out of it" line (8399) now fires on the Qwen4 negative shape,
where the salvage used to read the call silently - a single pre-existing `print(..., flush=True)`, the same
mechanism as every `[saguaro]` line; no new interleaving class.

## 5. The generated-file rule

`serve/qfn_engine.py` is not in the diff (`git diff --numstat`: only `serve/frontend.py`, `serve/server.py`,
`serve/test_qwen4_tool_tags.py`, `REPORT-check-toolcall-in-think.md`) - the rule is moot; no hand-edit, no
generator run owed.

## 6. Tests - re-run here, one module at a time, CPU only (the report's nine)

All nine of the report's modules (REPORT:119-131) re-ran green in the worktree, counts reproducing exactly:

| module | result here | report |
|---|---|---|
| `serve.test_qwen4_tool_tags` | 19 OK (0.6 s) | 19 OK (12 base + 7 new) |
| `serve.test_qwen4_frontend` | 14 OK (2.0 s) | 14 OK |
| `serve.test_qwen4_tool_markup` | 8 OK (0.1 s) | 8 OK |
| `serve.test_loop_guard` | 79 OK (17.2 s) | 79 OK |
| `serve.test_tools` | 29 OK (2.1 s) | 29 OK |
| `serve.test_server` | 247 OK (52.2 s) | 247 OK |
| `serve.test_ds41_conformance` | 36 OK (1.6 s) | 36 OK |
| `serve.test_minimax_frontend` | 13 OK skipped=1 (2.6 s) | 13 OK skipped=1 |
| `serve.test_hy4_frontend` | 34 OK skipped=3 (4.8 s) | 34 OK skipped=3 |

- **The skips are pre-existing**: MiniMax's one is "transformers' chat template renderer is not installed"
  (test_minimax_frontend.py:204) and Hy4's three are the `checked_config_effort` (#807) and two logprobs skips -
  the identical set skipped when I ran both modules against the base tree (scratch/red). (My base extraction
  additionally skipped Hy4's `test_engine_reads_the_keys` - environmental: it needs `src/hy4/hy4_main.cpp`
  (test_hy4_frontend.py:295-297), absent from the scratch extraction, present in the worktree where the test runs
  and passes.)
- **The tests really exercise the change - red run reproduced**: I extracted the base tree (`serve/`, `tools/`,
  `saguaro_version.py`, `data/api-prices.json` at `cde67168`) into `scratch/red/`, dropped in the HEAD test file,
  and ran it: 19 tests, exactly the four REPORT:109-115 names fail - `test_a_call_written_right_after_the_marker_is_read`,
  `test_two_calls_after_the_marker_are_both_read`, `test_stream_tools_off_reads_the_call_too` (the parser fix) and
  `test_serving_the_negative_stays_text_when_the_think_restart_is_off` (the salvage guard) - and the other three
  pass either way (S3/S4 were text pre-fix; the end-to-end positive is caught by the salvage crutch). The pins are
  pins. (scratch/red_run.log)
- **The test shape is the production shape**: `ProseEngine` writes the end marker as ordinary text bytes and the
  call tags as vocabulary tokens the server maps to marks (test file 83-94, 209-224; server.py:8173-8174), on the
  production config (`call_marks=True, token_only_end=True` at the parser level; `svc.engine_kind = "qfn"` at the
  server level the way the factory sets it, 12769). Widths 1, 5 and whole and `stream_tools` on and off are all
  covered by `ThinkMarkerCall` (174-207), as the plan names. The harness (`serve/test_qwen4_frontend.py`) is
  byte-identical to base - the new class only adds.
- **The audit corpus caveat stands as disclosed** (REPORT:159-163): the PR's thirteen captured stops and two
  negatives are not in this worktree, so the shapes are reconstructed from the plan's description
  (`scratch/audit_8073.py` - present, in-repo paths only, no secrets; S1-S4 match the plan's live example, the two
  negatives and the quoted-marker regression). The fix is verified against the reconstruction; the manager can drop
  the real corpus through the same module unchanged.

## 7. Paths, secrets, commit hygiene

- No paths outside the repo and no secret-shaped strings in the diff (scanned the full `cde67168..HEAD` diff for
  `/etc|/home|/root|/var/|/data/|/opt/|/tmp/|password|secret|api[_-]?key|PRIVATE KEY` - zero hits; the test's
  `/src/a.py`, `/src/b.py` are fake fixture paths). The report's prose cites no host path either.
- Per-part commits touch exactly their named files (`git show --stat`: `e2287ee5f9` -> frontend.py + server.py,
  `9be522d8e1` -> test_qwen4_tool_tags.py, `8b375b7ae9` -> the REPORT only); no Co-Authored-By / Claude-Session /
  Assisted-by / Signed-off trailers in any of the three (`git log --format='%(trailers)'` empty); author Ken
  Sanislo throughout, the house way.
- The coder's scratch artifacts (`scratch/audit_8073.py`, `check_edit_parse.py`, `trace_negative.py`,
  `frontend_fixed.bak`, `server_fixed.bak`) are untracked (scratch/ is gitignored, .gitignore:22) and clean: the
  two `.bak` files are byte-identical to the HEAD sources (`diff -q`), the scripts use in-repo paths only.

## 8. Observations (INFO - no action owed, nothing blocking)

- **INFO-1**: REPORT:14 cites `serve/server.py:12764` for the `engine_kind` assignment - that is the base tree's
  line number; post-fix it is 12769 (the guard hunk's +5 shifts everything below :8389). Every other server.py
  citation in the report (8372, 8381-8389, 8390-8393, 4276, 7049-7054, 8187-8239) is correct post-fix. The report
  mixes base and post-fix line numbering in one parenthetical; harmless.
- **INFO-2**: the new branch can hold back a bounded piece of reasoning the old code emitted immediately - a
  partial `</think>` prefix (<=7 chars, 2065-2071) or a whole marker plus trailing whitespace (2083-2084).
  `finish()` flushes it on every normal end (2281-2289), but the error-exit paths that raise before
  `parser.finish()` (EngineDied 8416-8427, the non-finite ValueError 8428-8447) drop it: <=8 chars of reasoning on
  paths where the client gets an error anyway, and the same hold class as the pre-existing partial-tag holds
  (2088-2094, 2158-2174). Not blocking.
- **INFO-3**: one shape where pre-fix salvage read a call and the guard now keeps it text: a marker written as a
  quote mid-reasoning, then a genuine call, the turn ending in a still-reasoning parser with think-restart off or
  exhausted. This is the PR's negative design ("a call after prose between the closer and the call stays text",
  the plan's words) and the report discloses it (REPORT:164-174); with think-restart armed - the production Qwen4 +
  thinking config - the restart mechanism (8187-8239) is the reader, not the salvage. Recorded, not a defect.
- **INFO-4**: the positive shape's think-restart print is gone (base: "an end-of-turn marker inside it is a quote -
  going on with the thinking (1. of 2)"; fix: absent - scratch/red_run.log vs scratch/green_tool_tags.log): the
  parser now ends the reasoning at the written marker, so the EOS lands in content state. An improvement consistent
  with the fix's design, observed in my red/green runs.

## 9. The manager's card list

The report's list (REPORT:176-179: none - a parser/server-logic change verified entirely on CPU, no engine, CUDA/HIP
or on-card behaviour) stands as written; this review adds nothing to it. `serve/qfn_engine.py` is untouched, so no
engine build is owed by this change.

---

This review's runs, off-card CPU only, one at a time: the red run (base tree + HEAD tests) 19 tests / 4 failures -
exactly the report's four pins; the worktree's nine modules green with the report's counts (19, 14, 8, 79, 29, 247,
36, 13 skipped=1, 34 skipped=3); the two skip modules re-run at base to confirm the skip sets are pre-existing. No
GPU touched (no CUDA/HIP binary, no engine, no `nvidia-smi`); no sub-agents; no questions asked; relative paths
only, no `cd`, no `git stash`, no `git add -A`. REVIEW-RESULT.md is the only file written and committed; nothing
else edited or committed; scratch files under `scratch/` (scratch/red/ - the base-tree extraction, red_run.log,
red_minimax.log, red_hy4.log, red_hy4_v.log, green_tool_tags.log, green_qwen4_frontend.log, green_tool_markup.log,
green_loop_guard.log, green_tools.log, green_server.log, green_ds41.log, green_minimax.log, green_hy4.log,
green_hy4_v.log).