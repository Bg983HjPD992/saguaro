# REPORT - check-toolcall-in-think (Strata #8073, CHECK)

Branch `saguaro/q1-check-toolcall-in-think`, base `cde67168cb`. Two commits on top:

- `e2287ee5f9` - the fix (`serve/frontend.py`, `serve/server.py`)
- `9be522d8e1` - the tests (`serve/test_qwen4_tool_tags.py`)

Combined: 3 files, +148/-6. CPU-only throughout; no engine, no GPU, no sub-agents.

## Verdict: APPLIES - the calls were lost; ported the fix

The failure lives in `OutputParser`'s reasoning state, and our tree reproduces it. Under the
production Qwen4 config (`engine_kind="qfn"` -> `token_only_end=True` + `call_marks=True`,
`serve/server.py:12764` sets `engine_kind`; the marks at `serve/server.py:4276`), a turn whose
reasoning ends by **writing** the end marker as ordinary text and putting the tool call on the same
line lost the call: `token_only_end`'s reasoning branch emitted the whole buffer as reasoning and
returned, so the call was never read. The client got a reasoning-only reply, `stop_reason: "stop"`,
no tool part - the agent's edit silently lost (Strata #8073 / issue #8057, a wrong-output-class
agent failure).

### Audit (how this was decided)

The PR's captured corpus (13 reasoning-only stops + 2 negatives) and issue #8057's reproduction are
**not in this worktree** - only base `7db50583b` resolves here, not the PR's squashed `83b3b2056` -
so the shapes were **reconstructed from the plan's description** (`scratch/audit_8073.py`, run
against our parser and the full `Service.run` path with the end marker written as plain text bytes):

| shape | description |
|---|---|
| S1 | reasoning, written marker, **one** call directly after (the live example, single call) |
| S2 | reasoning, written marker, **two** complete `<function=edit>` blocks (the live example) |
| S3 | **negative**: written marker, **prose**, then a call (stays text per the PR) |
| S4 | regression: a **quoted** `</think>` in reasoning, no call (stays reasoning) |

Baseline (pre-fix) results:

- **Parser level**: S1, S2, S3 all gave `calls=[]` - every call lost into reasoning, at feed widths
  1, 5 and whole. (S4 was already correct.)
- **Server level** (the turn-end salvage at `serve/server.py:8372` partially compensates): S1
  recovered (single trailing call); S2 recovered **only the last** call - the salvage keeps just the
  last `tool_call` it finds (`serve/server.py:8390-8393`), so the live example's first edit was
  silently lost; S3 (the **negative**) was **wrongly recovered** into a call it should not have been.

So: calls lost -> port the marker-keyed skip + gate, keeping the negatives as text. This is the
CHECK's "calls lost" branch.

## The fix

Two parts, both scoped so nothing outside Qwen4's shape changes.

### 1. Parser - marker-keyed skip + direct-call-chain gate (`serve/frontend.py:2050-2087`)

The `token_only_end` reasoning branch of `OutputParser._feed` now keys a hold-back on the **written**
end marker, only where calls are read by marks (`self.call_marks` - the mark is the model's own
token, never text it can quote; a non-`call_marks` parser takes an early return that reproduces the
old behaviour byte-for-byte):

- search the buffer for `THINK_END`; if absent, hold back a partial-marker candidate via
  `self._hold(self.buf, (THINK_END,))` and emit the rest as reasoning;
- if present, emit the reasoning before it; then `tail = after.lstrip()`:
  - `tail.startswith(self.call_start)` - a call mark **directly** after the marker (only whitespace
    between): close the reasoning (`state, lead = "content", True`, reset `fence/line/ticks`) and
    drop the marker, so the call is read **during the stream**;
  - `not tail and not final` - nothing but whitespace after the marker so far: hold it back;
  - otherwise - any other text: release `THINK_END` as reasoning and continue. The marker was a
    quote or a draft, and a call after prose between it and the call stays the model's text.

This is the ported "CALL_END skip on the written marker plus a direct call chain" the plan names
(their `_rtail`/`closer_due` gate). It reads **all** calls after the marker (S2's both edits), not
just the last, because the call is read in the parser's normal stream path rather than re-parsed
once at turn end.

### 2. Salvage guard (`serve/server.py:8381-8389`)

The turn-end salvage no longer reads out a trailing call on a mark-reading engine whose reasoning
carries a written marker:

```python
if not called and thought.rstrip().endswith(CALL_END) \
        and not (self.call_marks and THINK_END in thought):
```

Rationale: on a mark-reading engine a call the parser read during the stream sets `called`, so the
salvage is not reached for it; a trailing call the parser did **not** read is one after prose between
the marker and the call - the PR's negative, a draft or a quote that stays the model's text. The
guard is narrow: it requires `call_marks` (DeepSeek and other non-mark engines are unaffected - their
salvage path is unchanged) and a written `THINK_END` in the reasoning. Without it the baseline's
S3 over-recovery (a negative recovered into a call) would remain.

## Tests (`serve/test_qwen4_tool_tags.py:137-238`)

New `ThinkMarkerCall` class (7 tests) on the production config - `OutputParser(call_marks=True,
token_only_end=True)` at the parser level, and `Service.run` end to end with `svc.engine_kind = "qfn"`
set by hand the way the production factory sets it (without it `token_only_end` stays False and the
test would not be Qwen4's config). The end marker is plain text bytes, never the vocabulary token.

The seven tests:

| test | pins |
|---|---|
| `test_a_call_written_right_after_the_marker_is_read` | S1 recovered at widths 1, 5, whole; marker consumed |
| `test_two_calls_after_the_marker_are_both_read` | S2's **both** edits recovered (the salvage kept only the last) |
| `test_a_call_after_prose_between_the_marker_and_the_call_stays_text` | S3 negative stays text (the PR's negative) |
| `test_a_quoted_marker_with_no_call_stays_reasoning` | S4 quoted marker stays reasoning (regression guard) |
| `test_stream_tools_off_reads_the_call_too` | S1 recovered with `stream_tools=False` |
| `test_serving_a_call_after_the_marker_written_as_text_is_read_out` | end-to-end sanity: the call is read out |
| `test_serving_the_negative_stays_text_when_the_think_restart_is_off` | end-to-end: the salvage guard keeps S3 text |

**Red-without-fix verified**: with both source files reverted to base, the four pins fail -
`test_a_call_written_right_after_the_marker_is_read`,
`test_two_calls_after_the_marker_are_both_read`, `test_stream_tools_off_reads_the_call_too` (the
parser fix) and `test_serving_the_negative_stays_text_when_the_think_restart_is_off` (the salvage
guard). The other three pass either way - S3/S4 were already text pre-fix (the parser lost
everything), and the end-to-end positive is also caught by the salvage crutch - so they are
regression guards, not pins.

## Test results (CPU-only, one module at a time)

Baseline at base `cde67168cb` and re-run after the fix, all green:

| module | result |
|---|---|
| `serve.test_qwen4_tool_tags` | 19 OK (12 base + 7 new) |
| `serve.test_qwen4_frontend` | 14 OK |
| `serve.test_qwen4_tool_markup` | 8 OK |
| `serve.test_loop_guard` | 79 OK |
| `serve.test_tools` | 29 OK |
| `serve.test_server` | 247 OK |
| `serve.test_ds41_conformance` | 36 OK |
| `serve.test_minimax_frontend` | 13 OK (skipped=1, pre-existing) |
| `serve.test_hy4_frontend` | 34 OK (skipped=3, pre-existing) |

The `token_only_end` refactor is shared, so the non-`call_marks` engines (DeepSeek-conformant,
MiniMax, HunYuan) are re-run as regression: their parsers take the early-return path that reproduces
the old behaviour byte-for-byte, and all stay green.

## Before / after (the reconstructed shapes)

Parser level, Qwen4 config:

| shape | before | after |
|---|---|---|
| S1 (one call) | `calls=[]`, lost | `calls=[edit]`, width-invariant |
| S2 (two calls) | `calls=[]`, both lost | `calls=[edit, edit]`, width-invariant |
| S3 (negative) | `calls=[]` (lost for the wrong reason) | `calls=[]`, marker + call stay text |
| S4 (quoted) | `calls=[]` | `calls=[]` (unchanged) |

Server level (`Service.run`, marker as text):

| shape | before | after |
|---|---|---|
| S1 | salvage recovers the one call | parser reads it in-stream |
| S2 | salvage recovers **only the last** (first edit lost) | parser reads **both** in-stream |
| S3 (negative) | salvage **wrongly recovers** it | guard keeps it text; turn ends with the stop note |
| S4 | `calls=[]` | `calls=[]` (unchanged) |

## Notes and open questions

- **Corpus reconstruction.** The PR's 13 captured stops and 2 negatives are not in this worktree, so
  the shapes are reconstructed from the plan's description (`scratch/audit_8073.py`). The fix is
  verified against those shapes and the widths/`stream_tools` settings the plan names (1, 5, whole;
  on and off). If the manager can drop the PR's actual corpus in, it should be run through
  `serve/test_qwen4_tool_tags.py` unchanged - the shapes are the same, only the bytes differ.
- **Think-restart interaction (pre-existing, not changed here).** `prepare()` arms a think-restart
  for Qwen4 + thinking (`serve/server.py:7049-7054`), so on the negative shape the engine's EOS
  landing in a still-reasoning parser can resume the turn (`serve/server.py:8187-8239`). That is a
  separate, pre-existing turn-continuation mechanism; this fix does not touch it. The salvage guard
  covers the case where the turn-end salvage *is* the only reader (restart off or exhausted), which
  is what `test_serving_the_negative_stays_text_when_the_think_restart_is_off` pins.
- **Salvage guard scope.** The guard requires `call_marks` and a written `THINK_END` in the
  reasoning. On a mark-reading engine a call read in-stream sets `called` (salvage not reached); a
  trailing call the parser did *not* read is one written as text after the marker - the PR's
  negative - so keeping it text is the intended behaviour, not a loss. Non-mark engines (DeepSeek)
  are unaffected.

## GPU list

None. This is a parser/server-logic change verified entirely on CPU through the existing serve
frontend tests; there is no engine, CUDA/HIP, or on-card behaviour to check.