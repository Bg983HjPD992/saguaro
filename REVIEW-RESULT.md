VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - port-serve-perf-r5

Reviewed `git diff 6741fa171e8302fd5785dbed3c5af00b95af38b4..HEAD` (4 commits: `8a4a9b75a0` the collectors -
`serve/server.py` + `serve/responses.py`; `30cd0da8d9` the parsers - `serve/frontend.py`; `9e9f4a77ef` the parity
gate - `serve/test_streaming_parity.py`; `cde3d67def` the REPORT) read-only against PLAN-port-serve-perf-r5.md and
REPORT-port-serve-perf-r5.md. 5 files, +722/-75, all `serve/*.py` + the report; no engine, no kernel, no build file,
no generated file. **No correctness bug found.** The port is a faithful application of the #2255/#2541/#2542 patterns
onto our monolithic shapes; every changed site was read line by line and the two riskiest (the Inkling consumed-prefix
trim and the OutputParser content fast path) were proven parity-preserving below. Two trivial nits, nothing blocking.

## What was verified (off-card, CPU-only, one module at a time)

The report's whole test table re-run here, counts reproducing exactly - the pre-port suites passing against the new
code is the byte-identical evidence the plan's step 3 intended:

| Suite | Report | This review |
|---|---|---|
| `serve.test_streaming_parity` (new gate) | 23 OK | 23 OK (see NIT-2) |
| `serve.test_server` | 248 OK | 248 OK |
| `serve.test_responses` + `_tools` + `_schema` + `_jobs` + `_store` | 84 OK (skipped=4) | 25+15+15+21+8 = 84 OK (skipped=4) |
| `serve.test_ds41_conformance` | 36 OK | 36 OK |
| `serve.test_tools` | 38 OK | 38 OK |
| `serve.test_deepseek_tool_block` | 6 OK | 6 OK |
| `serve.test_minimax_frontend` | 13 OK (skipped=1) | 13 OK (skipped=1) |
| `serve.test_inkling2_frontend` | 46 OK (skipped=1) | 46 OK (skipped=1) |
| `serve.test_inkling2_nothink` | 17 OK | 17 OK |
| `serve.test_ik2_streaming` | 3 OK | 3 OK |
| `serve.test_ernie55` | 8 OK | 8 OK |
| `serve.test_qwen4_frontend` | 14 OK | 14 OK |
| `serve.test_qwen4_tool_tags` | 19 OK | 19 OK |
| `serve.test_qwen4_tool_markup` | 8 OK | 8 OK |
| `serve.test_qwen4_segments` | 6 OK (skipped=5) | 6 OK (skipped=5) |
| `serve.test_hy4_frontend` | 34 OK (skipped=3) | 34 OK (skipped=3) |
| `serve.test_ds4_reclose` | 9 OK | 9 OK |
| `serve.test_turn3_reasoning_prefix` | 1 OK | 1 OK |
| `serve.test_parity_output` | 5 OK | 5 OK |

Plus an inline probe (stdin only, no file written) of the hoisted module-level state the serve threads share:
`_JSON_ENCODER`/`_JSON_ENCODER_ASCII` byte-identical to `json.dumps(..., ensure_ascii=False)`/`json.dumps(...)`
(incl. `inf` and an astral char), and both encoders plus `_JSON_DECODER.raw_decode` consistent under 32-thread
concurrency (400 rounds each). `JSONEncoder.encode`/`JSONDecoder.raw_decode` keep their per-call state local, so the
shared instances are safe; `_HOLD_CACHE`'s check-then-set (`_hold_re`, `serve/frontend.py:1155-1161`) is a benign
idempotent race (worst case a redundant compile, no lock needed).

## The brief's checklist

- **Correctness bugs**: none. `openai_collect` (`serve/server.py:9036-9074`) buffers name/argument pieces into
  `names`/`args` lists and joins once at `:9071-9073` - equivalent to the old per-piece `+=` (skipping an empty piece
  is a no-op on a join); the `tc.get("index", len(by_index))` default and the `id`/`namespace` passthrough are
  unchanged. `anthropic_collect` (`:9169-9204`) buffers text/thinking/json per block and joins at `:9198-9204`; the
  `content_block_stop` gate `pieces[-1]["json"]` (`:9190`) is exactly the old `"_json" in blocks[-1]` (both mean "at
  least one input_json_delta, even an empty one"), and the unstopped-block `_json` (`:9203-9204`) matches.
  `response_events` (`serve/responses.py:330-494`) buffers into `text_parts`/`arg_parts` and flushes at every read
  point - `close()` (`:395`), the completed-call check (`:457`), the wait snapshot (`:417`), `persist()` and the
  terminal events (`:482-484`, `:494`) - via `_flush`/`snapshot` (`:345-358`); the opening `response.created` /
  `response.in_progress` (`:411-412`) pass `response` directly but precede any delta (buffers empty) and `event()`
  deep-copies anyway. Every index's pieces are flushed by its item's `close()` or by `snapshot()`, so the terminal
  `response` is complete exactly as before.
- **Feature-OFF unchanged**: there is no switch - the series is parity-pinned pure fixes applied directly
  (REPORT:157-160), so "feature-OFF is the pre-port binary by construction" and there is no OFF path to exercise.
  The operative requirement is that the port change no observable character, which the 19 pre-port suites (above,
  all green against the new code) plus the landed gate pin. The coder's old-vs-new harness (`scratch/parity_frontend.py`,
  204 comparisons) is untracked scratch and was **not** re-run here (the plan names the serve test modules, not scratch
  scripts); the landed suites are the stronger, committed evidence and they carry the claim.
- **Locks / threads / stdout**: the diff adds no lock, no thread and no output line. The only shared mutable state is
  the hoisted encoders/decoder/`_HOLD_CACHE` (probe above: safe); the parts buffers (`text_parts`/`arg_parts`,
  `parameter_parts`, `vparts`, `block`, `pieces`) are per-invocation locals or per-stream instance attributes with the
  same lifetime the old `+=` strings had, so no new concurrency surface.
- **Generated file**: `serve/qfn_engine.py` and `serve/env_switches.py` are untouched (empty diff), and no new
  `SAGUARO_*` read is introduced, so the source+generator rule is moot and no regeneration is owed.
- **Tests really exercise the change**: yes. `serve/test_streaming_parity.py` reuses the existing suites' own fixtures
  (`:25-30`) and sweeps each dialect's markup at 1/2/3/5/7/11/64-character pieces against a hardcoded expectation
  (streamed == whole == want), plus the collectors' piece-merge / two-calls / heartbeats / `strata_mcp` /
  `saguaro_late_close` / logprobs / unstopped-`_json` shapes and the Responses generator's buffered-piece joins
  (deltas, wait snapshot, `persist()`, terminal, disagreeing-arguments-fail). It is landed, not scratch.
- **No paths outside the repo, no secrets**: full-diff scan for `/data/ /tmp/ /opt/ /home/ password secret
  api[_-]?key PRIVATE KEY print( sys.stdout threading Lock( acquire(` - zero hits in the changed code (the only
  `os.environ` is the test's `patch.dict` of the pre-existing `SAGUARO_WAIT_EVENT_S`, `test_streaming_parity.py:324`;
  the path-like matches are the report's relative `scratch/...` mentions and `token` substrings). The test's only
  path is `Path(__file__).resolve().parents[1]` (relative).
- **Per-part commits**: each commit touches exactly its named files (verified `git show --stat`: collectors ->
  server.py+responses.py, parsers -> frontend.py, gate -> test_streaming_parity.py, report -> REPORT). No attribution
  trailers.

## The two riskiest changes, proven parity-preserving

- **Inkling consumed-prefix trim** (`serve/frontend.py:1788-1793`): the trim fires only when `self.sp and
  self.st != "head"`. `sp` first becomes non-zero in the `head` branch, which simultaneously sets `streamed=True`
  (`:1715`); every other `sp` advance requires the head to have matched. So `sp > 0` implies `streamed=True`, and the
  only whole-body reader `_call` (`:1807-1818`, `json.loads(self.body)`) is reached only when `not self.streamed`
  (`:1798`). The trimmed body is therefore never parsed whole; the dropped prefix has already gone out via `out`. The
  `st == "head"` case (nothing streamed yet) keeps the body whole for `_call`, as the comment says. Pinned by
  `test_inkling2_frontend` (46), `test_inkling2_nothink` (17), `test_ik2_streaming` (3) and the gate's inkling sweep.
- **OutputParser content fast path** (`serve/frontend.py:2441-2449`): gated on `self._fast_content` (= `call_start`
  starts with `"<"`, `:1931`), `"<" not in buf`, `THINK_AGAIN not in buf`, `not late_close`, `not _held_markup`.
  Under those conditions the scan it short-circuits reduces to the same result: no held markup (`:2455` skipped), no
  THINK_AGAIN (`:2459` `m < 0`), no late_close (`:2467` skipped), `call_start` not found (`:2489` `i < 0` since it
  opens with `<` and there is no `<`), and the `i < 0` arm (`:2490-2505`) computes `j = len(buf) - _hold(buf,
  _hold_call)` with `_hold` = 0 (no suffix of a `<`-free buf is a proper prefix of a `<`-opening tag) then holds back
  trailing newlines - character-for-character the fast path's `:2443-2448`, same single `_track` call. The lead policy
  (`:2431-2436`) runs before it, unchanged. Pinned by the qwen4/glm/dsml/minimax/ernie/hy4 suites and the gate's
  per-dialect sweeps.
- `_hold_tail`/`_hold_re` (`serve/frontend.py:1155-1166`) is the per-call endswith loop's equivalent: a cached
  alternation of a tag set's proper prefixes anchored `\Z`, whose leftmost match is the longest suffix that is a proper
  prefix (any match ends at `\Z`, so the smallest start = the longest suffix). Empirically pinned by every piece-by-piece
  suite above (hold-back is exactly what streaming in small pieces exercises).

## FINDINGS

None at HIGH or MEDIUM. Nothing blocking; nothing owing a code change before merge.

- **NIT-1** `serve/server.py:9181` - `d, b, p = e["delta"], blocks[-1], pieces[-1]` in `anthropic_collect`'s
  `content_block_delta` branch: `b` is bound but never used there (all three delta types write to `p`; the final join
  at `:9198` re-derives `b` from `zip`). A leftover of the old `b["text"] +=` shape; a linter would flag it. Cosmetic.
- **NIT-2** `serve/test_streaming_parity.py:29` - `from serve.test_minimax_frontend import TOOLS as MM_TOOLS, Parser
  as MM` binds a `TestCase` subclass as a module attribute, so `python -m unittest serve.test_streaming_parity` also
  runs `test_minimax_frontend.Parser`'s 5 tests: the gate's "23 OK" (REPORT:75, :93) is 18 unique parity tests + 5
  borrowed. Harmless (they pass, and `MM.CALL` is the fixture the inkling/minimax shapes need), but the count reads
  one size larger than the gate's own tests and the module re-runs minimax's tests as a side effect. Importing the
  `CALL` fixture without binding `Parser` under a bare name would keep the gate's count honest.

INFO observations (no action owed):

- **INFO-1** The report's headline numbers are ours and CPU-only, as the plan required (REPORT:113-136); the
  `parser_plain` 1x-flat result is disclosed and explained (the call-state `self.buf += delta` is structural,
  REPORT:150-156) with its 4x still -18% and the prose-only fast path 15.7 -> 9.5 ms. The bench itself
  (`scratch/bench_r5.py`) is untracked scratch; the report offers to move it in-repo on request (REPORT:168-171).
- **INFO-2** The two scoped-NA halves of #2255 are correct on our tree: `calls` is a dict keyed by call id (no
  `calls.index` linear search to replace) and `event()`'s `copy.deepcopy` (`serve/responses.py:365`) is the snapshot
  mechanism, kept deliberately (REPORT:23-27). The #2540 grammar half is genuinely NA (zero `grammar_spec`/`_grammar`
  in `serve/`; structured output is post-generation validation, `serve/response_schema.py`).
- **INFO-3** The stop-string hold-back (`held += text`, trimmed to the marker-suffix bound) is confirmed out of scope
  and not quadratic (REPORT:38-39; the plan's bounded-check).
- **INFO-4** MiniMax's value-`<` piece-dependence (`\u003c` piece by piece, raw when whole) is pre-existing, verified
  identical at the base, and semantically the same JSON either way; the gate compares parsed arguments, the existing
  suites' convention (REPORT:161-163).

## GPU left to the manager

**None owed, none taken.** The plan scoped this part "CPU-only, no GPU owed" (PLAN:58) and the port honours it: the
changes are confined to `serve/*.py` (the parsers/collectors run on the serve threads), the engine and every kernel are
untouched, and the streaming output is byte-identical by construction. There is no card-visible surface to re-measure.
This review ran no GPU of any kind - no CUDA/HIP binary, no engine, no `nvidia-smi`; the `test_server` suite's
"reading the pictures on GPU 0" / "13662 tok/s" lines are mocked test fixtures (a stub generation), not card work. The
report's own "card test owed: none" (REPORT:138-146), with its optional e2e shape spelled out for the manager, stands
as written and complete; this review adds nothing to it.

---
REVIEW-RESULT.md is the only file written and committed (named-path force-add past the shared `info/exclude` that names
it at line 42, the house way); nothing else edited or committed; no attribution lines; no sub-agents; no questions
asked; relative paths only; no `cd`, no `cd ..`, no `git stash`, no `git add -A`; the plan's test modules run one at a
time, CPU-only; scratch untouched.