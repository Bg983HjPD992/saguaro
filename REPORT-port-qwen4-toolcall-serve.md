# REPORT-port-qwen4-toolcall-serve

**Task:** port basalt's Qwen4 tool-call / thinking serve parser fixes (the seven commits the
upstream survey `REPORT-up-basalt-1207.md` item 8 names) onto this tree's `serve/` Python.
**Base:** `ec20e9978` (Saguaro 1.3.4 merge, `dev`). **Result: no code changed.** Every rule is
either already present, not applicable to this tree's parser, or a deliberate design difference
this tree does not share. The deliverable is this report plus the card script
`scratch/port-qwen4-toolcall-serve/run.sh`. No GPU run, no engine run, no `nvidia-smi`; nothing
outside the worktree read, listed or written; `scratch/` only for temp files.

## What was checked

The plan's source is `REPORT-up-basalt-1207.md` top-10 item 8. `/data/llm/ref/basalt` is off-limits
under the run brief, so the upstream sources were regenerated inside the worktree exactly as the
survey did: a blob-filtered clone of `jesdga95/basalt` at `scratch/basalt` (plus the open PR 1226
fetched as local ref `pr-1226`), and the seven cited diffs dumped to `scratch/upstream/<sha>.diff`.
Each rule was then checked against this tree's `serve/frontend.py` / `serve/server.py` with a
golden-check script (`scratch/check_rules.py`) that drives the real `OutputParser` through a
scripted engine and asserts the observable behaviour.

The seven rules, with the upstream commit subject and this tree's disposition:

| # | upstream commit | subject | disposition here |
|---|---|---|---|
| R1 | `650e475a` | serve: a tool call Qwen4 opens inside its thinking ends the thinking (#1391) | **DESIGN DIFFERENCE — not ported** (see below) |
| R2 | `149d900e` | serve: an answer wrapped in quotes ends at its closing quote | **NOT APPLICABLE** |
| R3 | `1fcda75d` | serve: a code fence right behind the tag opens the answer, not a quotation (#1499) | **ALREADY-HAVE** |
| R4 | `e1ac42e7` | serve: a block the answer opens after the thinking's fence quotes its calls again | **NOT APPLICABLE** |
| R5 | `7240c5f1` + `c771f334` | Fix Qwen4 required tool selection prefix / move required tool_choice opening fix to base Qwen and frontend | **ALREADY-HAVE** |
| R6 | `95ff7677` | tests: cover Qwen4 calls glued to prose (#1306) | **ALREADY-HAVE** |
| R7 | (PR 1226 cluster) | the remaining quote/fence-tracking structures | **NOT APPLICABLE** |

## Per-rule evidence

**R1 — `650e475a` (#1391), a call Qwen4 opens inside its thinking.** Upstream makes a `<tool_call>`
written inside the thinking *end the thinking* and be read as a call. This tree deliberately does
the opposite, and the difference is structural, not a missing patch:

- This tree's Qwen4 path reads calls by the model's own tokens (`call_marks` / `CALL_MARK` /
  `CALL_MARK_END`, `serve/frontend.py:852`, wired at `serve/server.py:4118-4121`), not by scanning
  reasoning text for a `<tool_call>` substring. `grep -c call_in_reasoning serve/frontend.py` is 0:
  the reasoning state never scans for a call-open.
- The only read-out is the salvage at `serve/server.py:7841-7854`, which fires only when
  `finish == "stop" and not answered and not said_note and (reason_said or think_restarts)` and only
  reads a call when `thought.rstrip().endswith(CALL_END)`. A call the model writes and then reasons
  *past* is treated as a draft it thought better of (or a quoted example of this server's own
  syntax), not a call it meant to make. The golden check confirms: a script
  `'plan\n<tool_call>…</tool_call>\nmore\n</think>\n\nanswer'` yields `calls: []` and the whole call
  as reasoning text, at steps 0/3/7.
- This is the documented house behaviour, not an oversight: `CHANGELOG.md:31` — "Qwen4: tool calls
  are read by the model's own tokens. A `<tool_call>` opens and closes only at Qwen4's call tokens,
  so an answer that explains or quotes the tag stays text instead of being taken for a call (ported
  from basalt, MIT)."
- A faithful port is not possible: the upstream fix edits basalt's *text* parser's reasoning state;
  this tree's parser is token-id based. Re-creating the upstream behaviour here would mean teaching
  the reasoning state to detect `CALL_MARK` and switch to call state, which directly contradicts the
  deliberate salvage design and would break the pinned test
  `test_a_call_while_thinking_stays_reasoning_as_tags` in `serve/test_qwen4_tool_tags.py` — so it is
  not bit-identical under the plan's switch rule, and it is not "exactly what the cited commit does"
  (the cited commit's parser does not exist here). Recorded as a design difference; not ported.

**R2 — `149d900e`, an answer wrapped in quotes ends at its closing quote.** Requires
`ends_in_a_quote` / quote-tracking state in the frontend. `scratch/check_rules.py` confirms
`frontend.ends_in_a_quote` is absent and `OutputParser` has no `ends_in_a_quote`. This tree's Qwen4
answer boundary is the call-token / `</think>` structure, not a quote scan. Not applicable.

**R3 — `1fcda75d` (#1499), a code fence right behind the tag opens the answer, not a quotation.**
Already correct here. Golden check: script `` 'plan with `code`</think>```\nls\n```' `` yields
reasoning `'plan with `code`'` and content the fenced block — the fence opens the answer, it is not
swallowed as a quotation. No change needed.

**R4 — `e1ac42e7`, a block the answer opens after the thinking's fence quotes its calls again.**
Requires fence tracking that survives into the answer (`fence_inherited` / `fence_doubt` /
`block_cont`). `scratch/check_rules.py` confirms all are absent, and `OutputParser.fence` is `''`
before and after `close_reasoning()` — fences are not tracked during reasoning, so there is no
thinking-fence state for the answer to inherit. Not applicable.

**R5 — `7240c5f1` + `c771f334`, the required tool-selection prefix.** Already present. Golden check:
with `tool_choice` required and no name, the prefill is `'<tool_call>\n'`; with a named tool it is
`'<tool_call>\n<function=get_weather>\n'` (`serve/server.py:6338`). No change needed.

**R6 — `95ff7677` (#1306), a call glued to prose is still a call.** Already present. Golden check: a
call glued to prose parses as a call at steps 0/1/7 (`calls: [['write_file', …]]`). No change needed.

**R7 — the PR 1226 quote/fence structures.** The remaining structures the cluster would need
(`dquotes`, `forced_call`, `forced_opening`) are all absent from `serve/frontend.py`. Not applicable.

## What changed

Nothing. No source file was modified; `serve/qfn_engine.py` was not touched (no engine change, so
the extractor is not owed a regeneration). The only files written are this report and the card
script `scratch/port-qwen4-toolcall-serve/run.sh` (plus `scratch/` temp files: the basalt clone, the
seven diffs, `check_rules.py`).

## Tests run and results

Run one at a time with `/opt/llm/saguaro/.venv/bin/python -m unittest`, at the base HEAD:

- `serve.test_qwen4_frontend` — **14 OK**
- `serve.test_qwen4_tool_tags` — **12 OK**
- `serve.test_qwen4_segments` — **6 run, 5 skipped, 1 OK** (the 5 skips need the Qwen4-35B-A3B pack
  tokenizer at a path outside the worktree, which the run brief forbids reading; the 1 that runs is
  OK)

Plus `scratch/check_rules.py` (the golden checks above) and `bash -n` on the card script. No GPU
test is owed: the parser is CPU-only and nothing numerics- or kernel-related moved.

## Open questions

1. **R1 is the one genuine behavioural gap.** If the manager wants this tree to match upstream #1391
   (a call opened inside thinking ends the thinking and is read as a call), that is a deliberate
   design change to the Qwen4 salvage, not a port: it would invert `CHANGELOG.md:31`'s documented
   behaviour and break `test_a_call_while_thinking_stays_reasoning_as_tags`. It should be decided as
   a product question, not slipped in as a "port".
2. `serve.test_qwen4_segments`'s 5 skips need the Qwen4 pack tokenizer, which lives outside the
   worktree; they were not run here per the run brief.
3. The survey's item-8 inputs (`/data/llm/ref/basalt`, the plan's `plans/q1/upstream-1207/`) were
   never available; the upstream sources were regenerated in-worktree from `jesdga95/basalt` as the
   survey itself did. Nothing in this report depends on the unavailable inputs.

## License / credit

No upstream code was copied — nothing was ported. The survey's license position stands: basalt is
MIT ("Copyright (c) 2026 Jesús Gulfo"); this tree's Qwen4 token-based call reading is already
credited in `CHANGELOG.md:31` as "ported from basalt, MIT". No new credit line is owed because no
new upstream code landed.

## Housekeeping

Named-path commit, no attribution lines. The report is force-added past the shared `info/exclude`
that names `REPORT-*.md` (lines 27-28) — the house way per `4335a9de9` and `6dd3c282a`. The PLAN is
left uncommitted per the plan and the precedent. No GPU run, no engine run, no `nvidia-smi`; nothing
outside the worktree read, listed or written; `scratch/` only for temp files.