# REPORT - port-serve-perf-r5 (Basalt R5 serve hot-path series, 1.3.10, from up-sweep-1213b)

Base: saguaro/q1-rel-139 (= v1.3.9), branch `saguaro/q1-port-serve-perf-r5`. Plan: PLAN-port-serve-perf-r5.md.
Commits: `8a4a9b75a0` (the collectors), `30cd0da8d9` (the parsers), `9e9f4a77ef` (the parity gate), this
report's commit. CPU-only, no card time - per the plan's Exact line ("no GPU owed"), nothing is owed either;
the engine is untouched (`serve/qfn_engine.py` unmodified, no `src/`/`engines/` change, no new env switch, so
`serve/env_switches.py` needs no regeneration).

## 1. Audit - the claims apply (DOES-APPLY), with two scoped NA halves

Verified against OUR file:line before porting, per the plan's rule (our line numbers sit ~190 lines below the
plan's - commits since - every claimed *shape* confirmed present):

- **#2542 (the collectors) - DOES-APPLY, ported**: `serve/server.py` `openai_collect` merged streamed tool-call
  pieces with per-piece `name +=`/`arguments +=` string concat; `anthropic_collect` with per-piece
  `b["text"] +=`/`b["thinking"] +=`/`_json = ... + partial_json`. Both are the pre-fix shapes, quadratic in the
  pieces of a long agent argument - exactly Ken's workload. Our extras their diff must preserve (`strata_mcp`,
  `saguaro_late_close`, `prompt_progress` heartbeats, `timings`, the unfinished-block `_json`) carried through.
- **#2255 (the Responses collector) - DOES-APPLY, ported**: `serve/responses.py` `response_events` did
  `item["content"][0]["text"] += ev.text` per text delta and `item["arguments"] += ev.text` per tool_args piece.
  Their chunk-buffer + join-at-flush pattern maps onto our generator design (join at `close()`, the completed
  call's check, the wait snapshot, `persist()`, the terminal events). Two halves of their diff are NA on ours:
  - the cached `_call_idx` replacing `calls.index(item)` - **NA**: our `calls` is a dict keyed by call id, there
    is no linear search to remove (zero `calls.index` hits in `serve/responses.py`);
  - `event()`'s `copy.deepcopy` of every payload - **kept deliberately**: it is the snapshot mechanism (the
    profile puts ~74% of that path in it, but removing it changes what clients holding an earlier event see);
    the plan's pattern for it is the parts buffer, which is what landed.
- **#2541 (the dialect parsers) - DOES-APPLY, ported**: `serve/frontend.py` - `DsmlRewriter`/`MinimaxRewriter`/
  `InklingRewriter`/`ErnieRewriter` accumulated values with per-piece `+=` (`parameter_text`/`vtext`/`block`),
  `OutputParser._feed` had no `"<"`-free fast path, hold tuples were rebuilt per call, and every value emit was
  a fresh `json.dumps(...)`. All four rewriters' accumulators, the parser's content-state scan, the holds and
  the encoders are the port targets; all landed.
- **#2540 (the grammar half) - DOES-NOT-APPLY**: zero `grammar_spec`/`_grammar` hits in `serve/` - our
  structured output is post-generation validation by design (`serve/response_schema.py`), so there is no
  `_as_function` deep-copying tool dicts per request to fix. The plan's adjacent note (the deepseek-path request
  conversion deep-copies messages/tools per request, `serve/frontend.py:646/:670`) is a micro-opt candidate of
  the same family, **not their fix** - left alone, per the plan.
- **Bounded-check closed**: the stop-string hold-back `held += text` at `serve/server.py:8340` is trimmed to
  the marker-suffix bound - not quadratic, not in scope (the plan says so; confirmed).

## 2. What changed

### `serve/server.py` + `serve/responses.py` (commit `8a4a9b75a0`)

- `openai_collect`: the streamed tool-call pieces merge into `names`/`args` list buffers per call index, joined
  once at the end; empty pieces skipped (the #2542 shape).
- `anthropic_collect`: text/thinking/json pieces buffer per block as lists, joined back at the end - including
  the unfinished-block case (a block the stream never stopped keeps its pieces as `_json`, as before).
  `_ANTHROPIC_WANT` (the event-kind mapping) hoisted to a module constant instead of rebuilt per event.
- `response_events`: `text_parts`/`arg_parts` buffers with `_flush(index)`/`snapshot()` - the pieces join when
  the accumulated text is read (close, the completed call's check, the `response.in_progress` wait snapshot,
  `persist()`, the terminal events), not per delta (#2255's pattern on our generator).

### `serve/frontend.py` (commit `30cd0da8d9`)

- Module helpers: `_JSON_ENCODER`/`_JSON_ENCODER_ASCII` (the two `json.dumps` encoders the per-value sites
  used, hoisted - byte-for-byte what they produced, verified on a 322-case battery incl. surrogates and
  inf/nan), `_JSON_DECODER`, and `_hold_re`/`_hold_tail` - the hold-back matcher as a cached proper-prefix
  alternation per tag set (0.4us vs 20.5us on the no-match path, the per-call endswith loop's cost).
- `DsmlRewriter`: `parameter_parts` list joined at the value's end; `_CLOSER_HOLD` hoisted; `_esc` on the
  encoder; the in-param hold via `_hold_tail`.
- `MinimaxRewriter`: `vparts` list; the `"<" not in buf and "]" not in buf` fast path; hold via `_hold_tail`;
  encoder hoists.
- `InklingRewriter`: the `"<"` fast path; hold via `_hold_tail`; `_stream` on the hoisted decoder with a
  consumed-prefix trim (the body's scanned prefix is dropped, not re-scanned); encoder hoists.
- `ErnieRewriter`: the tool block accumulates as a piece list joined once at the block's end; `"<"` fast path;
  hold via `_hold_tail`; `_value` on the encoder.
- `OutputParser`: the content state's `"<"`-free fast path (after the lead policy, reproducing the
  trailing-newline hold exactly); `_hold_call`/`_hold_call_late`/`_hold_vend` bound once per scanner build
  instead of per call; `_hold` delegates to `_hold_tail`; `_THINK_END_HOLD` hoisted at the two reasoning
  sites; the scanner's emit sites on the shared encoders.

### `serve/test_streaming_parity.py` (new, commit `9e9f4a77ef`)

The plan's step-3 gate, landed off-card: 23 tests pinning the invariant the port must not break - each
dialect's markup (the existing suites' own fixtures, imported from them) streamed at 1/2/3/5/7/11/64-character
pieces assembles the same reasoning, content, calls and streamed-arguments JSON as the whole feed; both
collectors merge the same pieces into the same message as the whole chunks (two calls interleaved by index,
empty pieces, heartbeats, `strata_mcp`, `saguaro_late_close`, logprobs, the unstopped block's `_json`); the
Responses generator's buffered pieces join into the deltas, the wait snapshot, the persisted response and the
terminal one alike, a streamed call equals the whole call, and disagreeing arguments fail the response.

## 3. Tests run (off-card, CPU-only) and results

The old-vs-new gate first: a scratch harness (`scratch/parity_frontend.py`, untracked - `scratch/` is
gitignored) loaded HEAD's `serve/frontend.py` beside the ported one and compared event summaries over 17
streams x 6 piece sizes x 2 arms (plain/strict) = **204 comparisons, 0 mismatches**. Then, one module at a
time, every suite the changes touch - all green (the frontend suites after the parser commit, the collector
suites after the collector commit, `test_ds41_conformance` and `test_server` after both):

| Suite | Result |
|---|---|
| `serve.test_streaming_parity` (new) | 23 OK |
| `serve.test_server` | 248 OK |
| `serve.test_responses` + `test_responses_tools` + `test_responses_schema` + `test_response_jobs` + `test_response_store` | 84 OK (skipped=4) |
| `serve.test_ds41_conformance` | 36 OK |
| `serve.test_tools` | 38 OK |
| `serve.test_deepseek_tool_block` | 6 OK |
| `serve.test_minimax_frontend` | 13 OK (skipped=1) |
| `serve.test_inkling2_frontend` | 46 OK (skipped=1) |
| `serve.test_inkling2_nothink` | 17 OK |
| `serve.test_ik2_streaming` | 3 OK |
| `serve.test_ernie55` | 8 OK |
| `serve.test_qwen4_frontend` | 14 OK |
| `serve.test_qwen4_tool_tags` | 19 OK |
| `serve.test_qwen4_tool_markup` | 8 OK |
| `serve.test_qwen4_segments` | 6 OK (skipped=5) |
| `serve.test_hy4_frontend` | 34 OK (skipped=3) |
| `serve.test_ds4_reclose` | 9 OK |
| `serve.test_turn3_reasoning_prefix` | 1 OK |
| `serve.test_parity_output` | 5 OK |

## 4. The bench delta (the plan's step 4)

`scratch/bench_r5.py` (untracked): the agent-shaped stream the plan asked for - 1200 prose tokens (16-char
deltas) + 2000 argument pieces of 24 chars (48 KB of arguments) through the parsers/rewriters and the three
collectors, at 1/2/4 concurrent requests. Baseline `scratch/bench_before.txt`, after both commits
`scratch/bench_after_parsers.txt` (milliseconds, 1x/2x/4x):

| Path | before | after | gain |
|---|---|---|---|
| `parser_plain` | 114.2 / 216.0 / 472.2 | 112.0 / 205.6 / 386.5 | 1x flat by design (open question 1), 4x -18% |
| `parser_dsml` | 156.2 / 282.0 / 566.9 | 97.6 / 201.1 / 398.4 | -38% / -29% / -30% |
| `parser_minimax` | 186.5 / 218.3 / 422.5 | 33.5 / 78.9 / 119.9 | -82% / -64% / -72% |
| `parser_inkling` | 306.6 / 653.0 / 1270.7 | 99.3 / 196.3 / 400.0 | -68% / -70% / -69% |
| `parser_ernie` | 86.3 / 188.5 / 363.7 | 30.2 / 70.1 / 125.5 | -65% / -63% / -66% |
| `rewriter_dsml` | 27.1 / 58.6 / 120.5 | 9.8 / 23.3 / 38.4 | -64% / -60% / -68% |
| `rewriter_minimax` | 45.6 / 102.8 / 187.1 | 5.6 / 11.1 / 23.4 | -88% / -89% / -87% |
| `rewriter_inkling` | 185.8 / 448.7 / 859.1 | 16.3 / 30.4 / 65.8 | -91% / -93% / -92% |
| `rewriter_ernie` | 35.6 / 69.9 / 158.2 | 5.9 / 11.0 / 20.8 | -83% / -84% / -87% |
| `openai_collect` | 22.1 / 59.7 / 103.6 | 15.7 / 44.4 / 82.8 | -29% / -26% / -20% |
| `anthropic_collect` | 21.4 / 37.6 / 82.1 | 6.8 / 13.5 / 26.5 | -68% / -64% / -68% |
| `responses` | 58.7 / 59.1 / 129.8 | 24.7 / 47.2 / 93.0 | -58% / -20% / -28% |

The prose-only microbench (the fast path's other half): 15.7 -> 9.5 ms; prose + a small call: 16.2 -> 10.4 ms.
Their engine's numbers are not transferable (the plan says so); these are ours, on this box, CPU-only.

## 5. Card test owed

**None** - the plan scoped this part "CPU-only, **no GPU owed**", and the port honours that: the changes are
confined to `serve/*.py` (the parsers and collectors run on the serve threads), the engine and every kernel are
untouched, and the streaming output is byte-identical by construction (the 204-comparison old-vs-new harness,
the 19 suites above, and the 23-test landed gate). There is no card-visible surface to re-measure: a card run
would exercise the same Python hot path the CPU bench already sized. (Had the manager wanted the e2e shape
anyway, it would be: per dialect - ds4/minimax/inkling/ernie/qwen4 - a live-server agent turn with tool calls,
final messages compared against the pre-port binary, TTFT/throughput at 1/2/4 concurrent. Not owed.)

## 6. Open questions

1. **`OutputParser`'s call-state `self.buf += delta` is left as-is** - the one per-piece concat the port did
   not remove, deliberately: the call body is retained whole for `parse_tool_call` at the call's end, and
   `_scan` needs contiguous text for its regexes and `raw_decode`, so a parts list there either re-joins per
   feed (no gain - the same O(L) copy) or needs the scanner rewritten around offsets (a deep refactor, past
   the plan's "risk: low"). That is why `parser_plain` is flat at 1x (the bench stream is call-body-dominated)
   while its 4x still improves 18% and the prose-only fast path carries 15.7 -> 9.5 ms. A follow-up could
   revisit it with the scanner's own parity tests as the gate.
2. **No env switch** - upstream's series is parity-pinned pure fixes (old == new by their own test files), and
   the plan's rule is "default off unless it is a pure fix": these are, so they are applied directly and
   feature-OFF is the pre-port binary by construction (the plan's step 4). The bench's "before" arm is that
   binary's behaviour, measured.
3. **MiniMax streams a value's `<` as `\u003c` piece by piece and raw when whole** - pre-existing (verified
   identical in HEAD, not introduced by the port), semantically the same JSON either way. The landed gate
   compares the parsed arguments (the existing suites' own convention: `json.loads(streamed) == want`).
4. **Left as `json.dumps`, deliberately**: `ToolCall.to_openai` (`serve/frontend.py:831`) and the
   `ChatTemplate` dumps (`:59`) - per-value/per-request, not per-token; the per-token sites are all on the
   hoisted encoders. Inkling's `body` is handled by the consumed-prefix trim, not a parts list (a per-feed
   reader).
5. **The scratch artifacts are untracked** (`scratch/` is gitignored): `bench_r5.py`, `bench_before.txt`,
   `bench_after_parsers.txt`, `parity_frontend.py`, `_frontend_head.py`, the probe scripts. The landed gate is
   `serve/test_streaming_parity.py` + the existing suites; the bench is reproducible from `bench_r5.py` if the
   manager wants it in-repo, say so and it moves.