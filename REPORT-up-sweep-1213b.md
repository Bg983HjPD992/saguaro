# REPORT-up-sweep-1213b.md

The upstream sweep since the 1213 sweep: read + rank only, no code. Four repos
(Niko1221/Strata, mw00/project-maya, simplexai-labs/PolyStrata, jesdga95/basalt), window
**everything updated since 2026-12-13 13:00 PST = 2026-12-13T21:00:00Z**, fetched
2026-12-14T03:08-03:15Z (a ~6.25 h window), via `gh api` (ksanislo, authenticated, public
reads). Release tags compared by code, not titles (§4). Hosts' hardware per the plan: T4
sm_75 x4 (mangonel), P40 sm_61 (paul), RX 9070 XT gfx1201 (mortar), M2 Max Metal. Goal order:
throughput for 1-2 chats + agent workloads (long contexts, resumes), then TTFT under load.
Base: this worktree's HEAD `cde67168cb` (1.3.7-rc1 + slot-picture-saves); the remote
`saguaro/q1-rel-137` line has since advanced to rc7 (`fcea245180`, the shortlist's base note) -
the known `generate.cpp`/`mtp.cpp` line shifts (+55/+141 at rc4) are the only drift the surveys
found, so every finding holds on the rc line too; citations name files as THIS head carries them.

**Headline: one genuinely new, directly-applicable speed item - Strata #2492 GRID_PAD, +20-21%
chat/agent decode measured on an RX 9070 XT with Qwen4-35B-A3B UD-Q4_K_XL (our exact card, model
and quant), byte-identical, opt-in - and one new wrong-output-class audit line, Strata #8073 (a
Qwen4 agent turn losing its tool calls into the thinking; our OutputParser is the same lineage).
The basalt R5 serve-perf series (4 merged PRs) maps onto verified hot-path shapes in our
serve/. Everything else is NA, idea-only (Maya licence), design-reference, or already in the
four prior reports. The standing 1.3.8 queue (shortlist-138) is unchanged - nothing in this
window displaces it.**

## 0. Inputs, method, deviations

- **Plan**: PLAN-up-sweep-1213b.md - "read + rank only, no code", skip anything already in the
  four prior reports, crash/wrong-output fixes first (each with our file:line and whether it
  applies), then the top 5 speed items with a short brief each. No GPU, no sub-agents.
- **Skip list reconstructed from git history (deviation, disclosed)**: the plan's skip paths
  (`/data/llm/saguaro-q1-up-*-1213/REPORT*.md`, `/data/llm/saguaro-q1-shortlist-138/REPORT-shortlist-138.md`)
  are outside this worktree, which the run rules forbid reading. All four reports are in this
  repo's history and were recovered to `scratch/prev-*.md` (the house way - the 1213 surveys
  themselves did this for their inputs): `26d04839cd` REPORT-up-strata-1213.md (176 lines),
  `5ae4534d9d` REPORT-up-maya-poly-1213.md (554), `7d97c54a98` REPORT-up-basalt-1213.md (100),
  `0d2cbe255f` REPORT-shortlist-138.md (629). Every PR number updated in the window across the
  four repos (131 PRs) was number-matched against the 391 distinct PR numbers those reports
  carry; the unmatched (Strata 33, basalt 59, Maya 2, Poly 1) are triaged in §3. Series-level
  coverage in the prior reports (the basalt flag-table/file-split/kv-pool campaigns, the STQ
  series, community rows) is treated as coverage - an updated PR inside a classified series is a
  status note, not a re-classification.
- **Gap inclusion (disclosed)**: the plan's window opens 2026-12-13T21:00Z, but two repos moved
  in the gap between the 1213 surveys' fetch and the window opening, unseen by every report:
  basalt main gained 35 commits (committer dates 12-13T06:07Z..20:51Z, after the survey's tip
  `986919fe`) and Maya main gained 30 commits + the v1.2.15/v1.2.16 tags (pushed 12-13T14:18Z,
  after the maya-poly survey's tip `ab431aee28`). The sweep is titled "since the 1213 sweep" and
  the house discipline is no-gap (basalt-1213: "NO GAP"; basalt-1212 flagged its gap for Ken), so
  both gap sets are triaged here alongside the window (marked "gap" below). If the manager meant
  the window strictly, §3.2 (Maya) and the gap rows of §3.4 are the only sections affected -
  open question 5.
- **Method**: `gh api` pulls (state=all, sort=updated) per repo, filtered to updated_at >= window
  start; commits (default branch) since/until the window and the gap; releases + tags; PR bodies
  and the load-bearing comments read for the engine-relevant items; per-commit diffs fetched for
  the basalt serve-perf cluster and the correctness-class gap commits. Issues were not swept
  separately (the surveys' precedent: PRs + commits + releases; the one issue that matters, #8057,
  is named by its PR #8073). No per-PR diff was fetched for the skip-listed or NA-classified PRs
  (the 12-11 section-0.4 rule); title + body + prior coverage.
- **No new code anywhere in Strata this window**: the repo's `pushed_at` is 2026-12-12T19:06:05Z,
  before the window opened - all 45 Strata PR updates are discussion activity (comments/reviews/
  labels), 0 merges, main unmoved at `68d642db54` (= v0.2.30). #9738 was created after the first
  pulls query and is included (46 distinct PRs touched).
- **Licence**: no ports performed (survey only). When ported: Strata/PolyStrata/basalt MIT credit
  in NOTICE (NOTICE.md already carries all three); Project Maya code = idea only (the plan's rule;
  the #941/#1590 credited-port precedent for crash-class fork-shared fixes stands as the
  shortlist left it - open question there, not this window's).
- Working data under `scratch/up-sweep-1213b/` (gitignored): the four per-repo PR lists, the new-PR
  lists, the basalt commit lists (window + gap), `prev_pr_numbers.txt` (the 391-number skip index),
  and `diffs/*.json` (the fetched commit diffs). The four recovered reports are `scratch/prev-*.md`.

## 1. Crash / wrong-output / hang class first (each with our file:line and whether it applies)

**No new FOR-1.3.7-FINAL item with verified applicability to our tree this window.** Two CHECK
items (audit-decidable, CPU-only) and four NA-with-reason items follow; the standing six FINAL
items of the 1213 sweep (#9485, #9493, #9486, #2392, #2439, ac58f5ce41 - shortlist-138 §1) are
unchanged: Strata merged nothing (its three are still open PRs), basalt's two are merged upstream
with the ports owed to us, Maya's race is in main with the licence call owed.

### 1.1 Strata #8073 - a Qwen4 agent turn's tool calls written inside the thinking are lost as reasoning (CHECK - wrong-output / agent-reliability class)

- **Theirs**: Qwen4 sometimes writes its end-of-thinking marker as text and puts the tool call(s)
  on the same line, inside the thinking; `OutputParser` then keeps the calls as reasoning - the
  client gets a reasoning-only reply, `stop_reason: "stop"`, no tool call, and the agent turn ends
  without the edit. Live example in the PR (opencode desktop, a build agent, a 483,568-token Qwen4
  prompt): 1,532 chars of reasoning containing the literal end marker, then two complete
  `<function=edit>` blocks; the session stored no tool part for either edit. The same failure is
  open as issue #8057; "no open PR fixes it" before this one. The fix keys a CALL_END skip on the
  written marker plus a direct call chain (the `_rtail`/`closer_due` gate from the review rounds),
  which recovers six of thirteen captured reasoning-only stops and keeps the two corpus negatives
  (a call after prose between the closer and the call stays text). Verified at widths 1, 5 and
  whole, `stream_tools` on and off; based on main `7db50583b` post-0.2.29, squashed to `83b3b2056`.
- **Our state (opened)**: the failure lives in the parser's reasoning state, and our tree is the
  same lineage - `OutputParser` at `serve/frontend.py:1668`, `_feed`'s reasoning branch with the
  quoted-end-marker handling at `:2066` (`quoted_think_end`, set at `:1690` from #1407 - "a
  template whose thinking ends as text keeps a quoted tag"), the answer-end handling at `:2236`,
  and Qwen4's call marks at `serve/server.py:4276` (`call_marks`, the CALL_MARK substitution the
  PR's base interacts with). Whether OUR parser loses the calls (their engine's parser is a
  sibling, not this file) is undetermined from reading - the audit decides.
- **Action (CHECK, CPU-only, ~1 agent-hour)**: run their shape corpus (the PR's thirteen captured
  reasoning-only stops + the two negatives, and issue #8057's minimal reproduction) against our
  `OutputParser` through the existing serve frontend tests (the `serve/test_*.py` tool-call
  suites). Calls lost -> port their marker-keyed skip + gate, keeping the two negatives as text;
  calls recovered -> closes ALREADY-HAVE. Class: a silently-lost edit is a wrong-output-class
  agent failure - it sits at the top of §1 for that reason, and with Ken's agent loops (the
  opencode shape in their live example) it is directly on the goal.
- **Family note**: this is the third distinct agent-reliability failure shape in the queue and it
  does not overlap the other two - #8073 loses the call into the reasoning state (parser), basalt
  #2299 (shortlist §3) re-writes a reply ending in no-call markup (serve hold-back), #6315
  (shortlist §1 item 8) repairs argument names against the schema (serve frontend). All three can
  fire on the same turn; none supersedes another.
- **Shipped in**: neither tag (open PR; Strata merged nothing this window). Our tree: unverified
  pending the audit.

### 1.2 Basalt b69cc9c940 / #2123 (gap, merged) - a checkpoint restore must settle the last window's commit first (CHECK - adjacent to the watch-stream item)

- **Theirs** (diff opened): their `qwen4exp` engine's `slot_running_state(save=false)`,
  `slot_restore_cells` and `slot_restore_cells_read` now run `pipe_land + commit_settle` before
  touching state; previously only the SAVE path settled. With a drafter, `decode_kept` leaves a
  batch window's commit open, and on a layer split the later stages commit at the settle - left to
  the next read, the old window's last rows went into the state the checkpoint had just put back on
  those cards (their words; slots.cpp +8/-2).
- **Our state (opened)**: no twin symbols - `commit_settle`/`pipe_land` have zero hits in
  `engines/qfn/src` and `src` (grep). Our checkpoint path was audited synchronous in
  REPORT-up-basalt-1213 §1 row 4 (`checkpoint_at` saves inline or through joining StageThreads,
  `generate.cpp:2632`'s run blocks; the park/turn-save paths run later on the serve thread). Our
  restore entries (`checkpoint_restore` at `engines/qfn/src/program/generate.cpp:2538`, the slot
  copy-in and session-resume paths) run on the serve thread under the FIFO place. The open
  question is narrower than theirs: whether a RESTORE can run while a previous window's deferred
  commit is still in flight on our verify path (`commit_deferred`, `verify.cpp:5053/:5120` - the
  shortlist §1 item 1 racing sites) and the commit could land rows into the restored state. That
  ordering question folds into the watch-stream item's audit: the structural fix there (record on
  a watch stream no capture claims) is the same class of close, and if it lands, the restore-order
  check rides its card gate.
- **Action**: no standalone port (their engine's layer-split + drafter shape has no verified twin
  here); carry the restore-ordering question into the watch-stream audit line (shortlist §1
  item 1). The loan/settle lifecycle lineage (up-basalt-1209 top-10 #9: #1767/#1775/e5550a146/PR
  2123) is now merged upstream - the settle-before-restore piece with it.
- **Shipped in**: their main (gap merge). Our tree: no change owed absent the audit finding.

### 1.3 The screen's other catches - NA, each with the reason (verified this session)

- **Maya `ce446bb0a4`** (v1.2.15 wave): "fix sm_70 FITQ_FAST=0 head repack NaN and auto-select
  multi-GPU on overflow" - wrong-output class (NaN head repack) in their `qwen4moe` FITQ path.
  **NA**: FITQ has zero hits in our tree (`engines/qfn/src`, `src`, `serve` - grep); we serve
  GGUF UD-Q4_K_XL on qfn, and FITQ is the Maya-licence idea-only format the surveys recorded
  (up-maya-1207/1209). Class note only: a repack NaN on sm_70 would be a T4-class concern if we
  ever ran FITQ - we do not.
- **Maya `a9cfacbd27`** (v1.2.15 wave): "glm/hip: serialize peer mailbox pne==0 handoff and Halo
  peer stream transitions" - a serialization (race-class) fix in their GLM HIP peer-mailbox path.
  **NA**: the wave's HIP KDA/peer-mailbox code never landed in our tree (REPORT-up-maya-poly-1213
  §1.3/3.2 row A: no `glm_hip_kda`, no `win_peer`, no `block_sum_128` - zero hits, verified
  there). Same note pattern as their `20819dd7c0` row: if the peer mailbox is ever reimplemented
  here, take the fixed shape (the pne==0 handoff serialized, the Halo peer stream transitions
  ordered).
- **Maya `2dbf9c8ddf` + `179df6d9d5`** (v1.2.16 wave): "probe the peer copy after the enable - a
  fabric that reads zeros stages its copies" + "fix peer probe indexing, stream sync, HIP cast" -
  wrong-output class in their qwen4moe peer staging (a peer fabric that reads zeros gets staged as
  if valid). **Design reference for the pending peer-copy port** (the basalt-1213 §3 row 52
  family): verify-after-enable, and probe indexing/stream-sync care, join that port's design list.
  Maya code = idea only; no action now (our `PeerExperts::open` is still complement-only,
  `peer_experts.hpp:42-46`).
- **Basalt #2612 (open)**: "read a refused request's body so the answer is not lost to a reset" -
  refusal paths (401/403/404/415/503) answered and closed without draining the request body; on
  Windows a close with unread receive bytes resets and the client loses the answer (their repro:
  12-17 of 400 owed 401s aborted per run). **NA**: Windows-only class, no Windows host in the
  fleet (the standing fact every survey carries). Note for any future Windows host: drain-before-
  close on refusal paths, capped. It sits beside the #2168 fetch-policy security line (basalt-1213
  OQ6, shortlist §3) as the other serve-hardening item awaiting Ken's exposure decision.

### 1.4 Status: closures and the standing list

- Strata closures this window, all closed-unmerged and NA regardless: **#8648** (gfx803/RX 570-590
  Polaris support - no RDNA1 card in the fleet), **#9715** (ELF symbol-comparison test
  determinism - their CI), **#8949** (GUI Drafting state - their product).
- The 1213 sweep's six FINAL items stand as the shortlist left them (§5). Nothing in this window
  closes or re-ranks any of them.

## 2. The top 5 speed items of this window (short briefs; ranked for the plan's goal order)

Ranking basis: measured gain on OUR fleet x confidence / cost. Items already ranked by
shortlist-138 are not repeated (§5); these five are what the window adds.

### 2.1 Strata #2492 - GRID_PAD: RDNA 4 matvec launches stall near wave-slot multiples; padded grids win +14.6-22% decode on gfx1201, byte-identical (PORT - the window's headline)

- **What**: "Some RDNA 4 matvec launches stall near a whole multiple of the GPU's wave slots.
  `STRATA_GRID_PAD=1` adds workgroups that exit before touching output rows" - the padded grid is
  bounded by the gfx12 device geometry, HIP kernels guard the extra workgroups before indexing
  rows, opt-in (default off), CUDA and other archs keep their launch geometry. The PR head carries
  the original single-token patch plus the Q5_K and selected multi-token MMVQ extension (proposed
  and tested on an RX 9070 XT by gho-cl0de, credited co-author).
- **The numbers (theirs, and they are our hardware)**: RX 9070 XT 16 GB, Qwen4-35B-A3B
  **UD-Q4_K_XL** (our quant), 32K context, `--spec 4`, int8 KV, ROCm 7.14.1 (gho-cl0de, 12-04,
  patch applied to v0.2.27 engine files with no conflicts): decode without MTP **+21% chat
  (69.3 -> 84.5) / +20% agent (64.3 -> 77.5)**; with MTP +14%/+7% on the PR alone, **+18%/+15%**
  with the small follow-up covering the "one-token Q5_K and multi-token launches [that] stay
  slow"; prompt reading unchanged; outputs matched. R9700 (gfx1201 32 GB), UD-Q5_K_XL + DFlash2
  Q4_0 w6, int8 KV, retested on main `68d642db` Dec 13 (in this window - the PR's 22:34Z update):
  decode after a 22K prompt 203.75 -> 233.50 tok/s (**+14.60%**), short GPU-resident decode
  251.2 -> 296.5 (**+18.23%**), cold prefill -0.07%, **visible outputs byte-identical across all
  four ABBA arms**, `grid_pad_test` 1/1. router0mail independently: +9-12% decode on R9700
  (UD-Q5_K_M + DFlash2 Q8_0). The patch's files: `grid_pad.hpp`, **`native_mmvq.cu`**,
  **`native_bf16.cu`**, `grid_pad_test.cpp`, `cpu.cmake` - the same kernel-family file names our
  tree carries (`engines/qfn/src/kernels/cuda/native_mmvq.cu`, `native_bf16.cu:269-340`); one hunk
  applied at a 190-line offset on their v0.2.27.
- **Our state (opened)**: zero `grid_pad`/GRID_PAD hits in `engines/qfn/src` and `src` (grep) -
  the mechanism is absent; our HIP build of the MMVQ family is what runs on mortar; our gfx12
  exact-defaults table exists (`arch_defaults.cpp:14-23`, SAGUARO_GFX12_DEFAULTS, "Reported exact
  (identical answers) on an R9700") - a measured-exact-and-faster switch joins it under the house
  rule, or stays opt-in per the measurement.
- **Exact**: byte-identical by their construction (guards exit before row indexing; their four-arm
  byte-match) - the port carries `grid_pad_test`-style parity + a greedy-identity A/B.
- **Hosts**: mortar only (gfx1201 HIP; the stall is an RDNA 4 launch-geometry quirk - CUDA keeps
  its geometry, T4/P40/Mac unaffected). **Cost**: S-M (audit which of our HIP MMVQ/matvec launches
  stall, pad + guard them, the test). **Risk**: low (opt-in first; output-neutral by construction).
- **Brief**:
  1. Audit our HIP MMVQ launch geometry against their stall description (wave-slot multiples);
     port `grid_pad.hpp` + the pad/guard onto the launching kernels (native_mmvq family first -
     their patch's own file list), gated behind a SAGUARO_ switch, default off.
  2. CPU: the parity test source builds; `tools/check_hip_compat.py`; no GPU owed off-card.
  3. Card (manager, mortar): HIP build + A/B on the Qwen4 UD-Q4_K_XL config - chat decode, agent
     decode, with and without MTP; greedy tokens byte-identical on/off; prefill flat expected.
     Note: their numbers are ROCm 7.14.1; our box runs ROCm 7.1.0 (the shortlist's record) - the
     stall is hardware, but the A/B on OUR stack is the decision gate either way.
  4. Report the gain; default-on only if exact and faster (house rule) - then it is a candidate
     for the gfx12 defaults table beside the six exact switches.
- **Status**: open PR (no Strata merges this window); re-diff if it merges. This is the single
  highest-confidence decode-throughput item the fleet has seen for mortar since the int-136 batch
  stack, on the plan's exact goal (chat + agent decode tok/s).

### 2.2 Basalt R5 serve-perf series - #2255 + #2540 + #2541 + #2542 (all merged) - the per-token hot path of the streaming parsers and collectors, fixed upstream with parity tests (PORT candidate - verified shapes in our serve/)

- **What** (four merged PRs, diffs opened): the serve-side Python hot path, fixed as a series with
  ~784 lines of old-behaviour==new-behaviour parity tests as the guide:
  - **#2255** (gap merge, 50cdafebe4): "avoid per-token json.dumps and quadratic copies in
    streaming parsers" - the Responses-API collector buffers text deltas in a chunk list and joins
    at flush/close instead of `text += chunk` per delta; a cached `_call_idx` replaces
    `calls.index(item)`; `snapshot()` flushes first.
  - **#2541** (b726928d61): "eliminate quadratic streaming buffers and hot-path overhead in
    dialect parsers" - the raw/pvalue accumulators become part-lists behind a join property; a
    `"<" not in buf` fast path emits and clears; the hold tuples are hoisted module constants
    (`_REASONING_HOLD`/`_CONTENT_HOLD`/`_VALUE_HOLD`); the JSON encoder is hoisted
    (`encode_basestring`, `JSONEncoder(ensure_ascii=False).encode`). +387-line
    `test_dialect_streaming_parity.py`.
  - **#2542** (f5c7cd1a58): "make Anthropic and OpenAI stream collectors O(N) and hoist event
    mappings" - `openai_collect`/`anthropic_collect` merge streamed tool-call pieces into list
    buffers joined once (the pre-fix shape is the per-piece `name +=`/`arguments +=` string concat),
    empty pieces skipped, mappings hoisted. +397-line `test_collectors_parity.py`.
  - **#2540** (d481d3c6eb): grammar's `_as_function` stops deep-copying each tool dict per request
    (shallow copies that open non-strict parameters without mutating) and inactive `grammar_spec`
    short-circuits.
- **Our state (opened - every shape verified at HEAD)**: the same code lineage, monolithic layout
  (their `serve/api/` + `serve/models/` split is a refactor we do not carry; the fix PATTERNS port,
  not the diffs):
  - `serve/responses.py` (= their responses.py): `event()` deep-copies every payload at **:346**;
    `item["content"][0]["text"] += ev.text` per delta at **:408** (logprobs list += at :413,
    benign); `item["arguments"] += ev.text` per tool_args piece at **:431** - the agent-arguments
    quadratic. Their chunk-buffer + flush-at-terminal-points pattern maps onto the generator design
    (join at `close()`/the terminal events).
  - `serve/server.py` `openai_collect` (**:8985**, same function name as theirs):
    `cur["function"]["name"] += ...` / `["arguments"] += ...` at **:9014-9015**;
    `anthropic_collect` (**:9108**): `b["text"] +=` **:9121**, `b["thinking"] +=` **:9123**,
    `b["_json"] = ... + d["partial_json"]` **:9125** - all three are their #2542 pre-fix shapes.
    Our collectors carry extras their diff must preserve (`strata_mcp`, `saguaro_late_close`,
    `prompt_progress` heartbeats, `timings`) - adaptation, not cherry-pick.
  - `serve/frontend.py` (= their dialect modules): `self.buf += text/delta` at **:978**
    (DsmlRewriter - their deepseek41.py's DSML dialect is the same markup), **:1138**
    (MinimaxRewriter), **:1367** (InklingRewriter), **:1628** (ErnieRewriter), **:2044**
    (OutputParser._feed); per-value `json.dumps(s, ensure_ascii=False)[1:-1]` at **:973/:1135/
    :1226/:1228/:1531/:1576/:1986** (their hoisted-encoder fix); hold tuples rebuilt per call at
    **:2057/:2129/:1937** (`_hold` at :2010 - their hoisted `_REASONING_HOLD` et al.). DsmlRewriter
    already has the `find("<")` fast path; OutputParser._feed does not.
  - **#2540's grammar half is NA**: no `grammar_spec`/`_grammar` in our serve (zero hits - our
    structured output is post-generation validation by design, `response_schema.py:1`). The
    adjacent note: our deepseek-path request conversion deep-copies messages and tools per request
    (`serve/frontend.py:646/:670`) - a micro-opt candidate of the same family, not their fix.
  - Bounded-check done: the stop-string hold-back `held += text` at `server.py:8300` is trimmed to
    the marker-suffix bound at **:8320** - not quadratic, not in scope.
- **Honest sizing**: this is serve-side CPU overhead per request (parsers and collectors run on
  the serve threads, shared across concurrent chats), not GPU decode - the gain is throughput
  headroom under load and TTFT-under-load, which is the plan's goal order's second axis, and the
  agent-argument paths (#2542's tool-call merge, responses.py's :431) are exactly Ken's workload.
  Their engine's numbers are not transferable; a CPU-only before/after bench (stream an
  agent-shaped token sequence through the parsers/collectors) sizes the port before any change.
- **Exact**: their series is parity-pinned old==new (the two test files); ours pins the same way
  against the existing serve suites (`serve/test_tools.py`, `test_server.py`, the frontend suites)
  - CPU-only, **no GPU owed**. **Cost**: M (multi-file adaptation: 5 parser sites + 2 collectors +
  the responses collector). **Risk**: low (streaming output must stay byte-identical - the parity
  tests are the gate).
- **Brief**:
  1. CPU bench first (agent-shaped stream through OutputParser/DsmlRewriter + both collectors +
     response_events at 1/2/4 concurrent requests) - sizes the whole series on our tree.
  2. Port the patterns in their order of value: collectors (openai/anthropic/responses - the
     arguments paths), then the parsers (buf parts + fast path + hoisted tuples/encoder).
  3. Extend the serve test suites with their parity shapes (deltas out == final message, per
     dialect); no engine, no card.
  4. Report the bench delta with the port; feature-OFF is the pre-port binary by construction.

### 2.3 Strata #9729 - checkpoint the end of the system prompt after a template header turn (CHECK-gated - a 10x new-chat TTFT item IF our template shares the gap; our golden fixtures suggest it does not)

- **Theirs**: the root checkpoint (`--prompt-cache-root`, PR #65's mechanism) is taken at the
  first turn boundary of a token-0 read. Their Qwen4 template writes the header ("Reasoning effort
  is set to ...") + tools as the first system turn and the CLIENT's system prompt as the NEXT turn -
  so the first boundary is the end of the header (~12 tokens, below threshold -> no root, every
  new chat re-reads its system prompt, #7919) or the end of the tools (the system prompt after them
  re-read by every new chat). The fix keeps the first boundary and adds one at the end of the run
  of leading same-role turns (pure `root_boundary.hpp` + a 14-check GPU-free test), and looks for
  the system end in resumed-before-it reads too. Measured on a **Tesla T4**, Qwen4-35B-A3B
  UD-IQ3_XXS, `--prompt-cache-root 1024`: new chat with 45 tools + a 4.4K system prompt - reuse
  5,640 -> 10,105 tokens, prompt read **3,527 ms -> 299 ms**; the short-system-prompt and
  input-completion cases also improve; offers to replace #9088 (persano's one-line fix).
- **Our state (opened)**: the same mechanism, single-boundary scan - `prompt_cache_root` default
  2048 (`engines/qfn/src/program/generate.cpp:1042`, parsed :3668), the root scan at
  **:26833-26839** (first turn boundary after token 0, threshold-gated, `(read_from == 0 ||
  resumed_from0)` - the comment names PR #65/code-martin), the #458 tail-role exclusion at
  :26818-26823. **But our Qwen4 template folds**: `serve/chat_golden.json` entry 1 renders the
  client's system prompt INSIDE the header turn ("Reasoning effort is set to xhigh. ...\n\nYou are
  a helpful assistant." in one `<|im_start|>system` block) and entry 7 renders the tools section
  ("# Tools"...) inside the same first turn - the merged shape their own PR calls unaffected
  ("templates that merge their system messages (Flash-Next) take the same checkpoints as before").
  If the fold holds when a client system message AND tools are both present (the one rendering
  order the golden does not show), the first boundary lands after all shared content and the gap
  cannot arise.
- **Action (CHECK, CPU-only, ~0.5 agent-hour)**: render a Qwen4 prompt with system + tools through
  `ChatTemplate`/`qwen4_segments`, locate the first turn boundary, and compare it against
  `prompt_cache_root`. Boundary after the whole shared prefix -> NOT-APPLICABLE (record the golden
  evidence); a split -> port their boundary addition (their pure function + test design transfers
  to our scan at :26833-26839; the threshold question - their 1024 vs our 2048 default - is a
  config note, not a code change).
- **Exact**: checkpoint placement only - reuse decisions are token-and-hash checked (the
  slot-picture-saves record); no answer change either way.

### 2.4 Strata #9725 - q36 flash-attention prompt kernel on RDNA4 matrix cores (x1.13 -> x3.10 prompt reads on the 9070 XT with our quant) - DESIGN REFERENCE for ROADMAP-q36 path B; no current-fleet code

- **Theirs**: q36 (Qwen3.6-35B-A3B) prompt attention on HIP is two hipBLAS GEMMs per KV head with
  a score buffer between - 77% of reading 99.8K tokens on an RX 9070 XT. `STRATA_Q36_FA=1` runs
  one flash-attention kernel on WMMA (online softmax, scores in registers, K/V read once per 8
  prompt rows, V staged transposed in LDS, 8 waves per KV head x 8 prompt rows, 222 VGPRs,
  occupancy 6, 42 KB LDS, ~72 TFLOP/s on the 9070 XT), gated on the gfx12 WMMA compiled list,
  CUDA compiles a stub. **RX 9070 XT, UD-Q4_K_XL (our quant), `--kv fp8`, chunk 2048**: prompt
  reads x1.13 at 14.8K, x1.50 at 44K, x2.22 at 88K, **x3.10 at 126K tokens**; decode unchanged;
  no new allocation. Not bitwise (their evidence: 11 shapes vs FP64, max rel err 2.7e-4..3.8e-4;
  teacher-forced KL 2.2e-4..1.5e-2, NLL -0.010..+0.040; switch-unset 10/10 identical, forced
  logits byte-identical). The in-window update is the Dec 13 retest on main `68d642db` - the
  numbers stand on current main.
- **Our state (opened)**: q36 is roadmap-only - `ROADMAP-q36.md` (path B: "finish the q36 engine
  beside Flash-Next's"; planning only, no engine code), the family is refused at
  `engines/qfn/src/program/generate.cpp:4306-4310` ("a model family Strata recognises but has no
  engine path for yet (Qwen3.6-35B-A3B)"), no `src/qwen35` here. Our Qwen4 prompt attention
  already ships the same technique and the same gate shape: HIP WMMA prompt attention default-on
  for gfx12 (`qsa_prompt_attn.cu:2484-2543`; `arch_defaults.cpp:117` SAGUARO_HIP_WMMA=1; the
  non-bitwise precedent measured and shipped - KL 0.0003/0.0014 on an R9700, and
  `gfx_arch_is_gfx12` at `arch_defaults.cpp:14` is the twin of their `gfx_arch_is_gfx12_wmma`).
- **Use**: when ROADMAP-q36 path B is built, this kernel's layout, gate and KL-gate methodology
  are the ready-made reference for its prompt attention on mortar - and the x1.13->x3.10 scaling
  curve is the datapoint for long-context TTFT work on gfx1201 (the gain grows with context; short
  prompts gain little). No action now; nothing to port until a q36 engine exists.

### 2.5 Basalt qwen4exp design-reference cluster (open PRs, updated in-window; design stage, no numbers in the titles) - read before any build; nothing owed now

- **#2511** "share immutable physical KV prefix pages copy-on-write across slots" + **#2553**
  "share session prefixes across concurrent requests" - the multi-chat axis for the plan's
  1-2-chats goal: conversations sharing a system prompt / prefix hold the KV pages once, CoW on
  divergence. Our KV is per-slot/per-conversation (the conversation cache is turn-level,
  `conversation_cache.hpp`; sessions on NVMe via `session_dir.cpp`) - no cross-slot page sharing.
  This is the VRAM+prefill design reference for that axis if multi-chat prefix sharing is ever
  scoped (it composes with #9729 §2.3's question: page-level sharing beats re-reading the prefix
  even when the checkpoint exists).
- **#2544** "adaptive RAM expert residency with automatic reclamation and idle refill" - a
  concrete design answer to our deliberately-deferred eviction question ("the cache never evicts,
  because eviction policy is a measured question", `expert_cache.hpp:173`, R4.1's LFU-decay vs
  LRU vs tail-evict deferral; the up-basalt-1207 top-10 #4 eviction cluster and basalt-1213 §3
  row 15's single-miss-LRU note are the family). If eviction work is ever scoped, read this first.
- **#2448** "the verify window takes 32 rows" (wider verify - ours is kVerifyMaxT=8) and **#2509**
  "enable SpecPolicy on full-draft batch rounds and exclude cold graph captures" (spec policy on
  batch rounds - beside our batch-mtp-passes wiring, shortlist §1 item 3, and DraftPolicy).
- **#2246** `--route-coprune` (core-anchored window MoE pruning) - LOSSY (drops experts per
  window); watch only, no direction match.
- **#1608/#1611** (qwen4exp `--vram-elastic` through one arbiter of the expert cache's backed
  size; the idle engine maps the unbacked tail back, SLEEP holds until WAKE, a start waits for
  free VRAM to settle) - the sleep/elastic arbiters beside our vram-elastic + park lines and the
  sleep-strand refusal family (basalt-1213 §3 row 9's #2424 pieces). Design-reference watch.
- All are their experimental engine (qwen4exp) under the basalt MIT licence - portable with
  NOTICE credit if ever taken; all open PRs, updated in-window by discussion only (basalt's
  in-window pushes are the 12 main commits, none of these).

### 2.6 Runners-up (one line each; below the top 5)

- **Strata #9722** `--dump-expert-profile` - counts-only ranked profile dump for the adaptive
  tier; our machinery is nearly there (`rank_learned_profile` at `expert_cache.cpp:145`,
  `write_expert_profile` at :174, `--expert-profile-save` at `generate.cpp:851-855` with the
  10-minute cadence at :855) and the missing piece is their `rank_heat_profile` twin + the dump
  flag; small observability that makes two runs' profiles comparable. (Basalt #2474's periodic
  profile-save restoration is ALREADY-HAVE against our `expert_profile_save_min = 10.0`.)
- **Strata #9675** (research: #9539 upstream-90b9 validation) - status cross-reference:
  validation research for the shortlist's top speed item (zero-copy combine) exists upstream;
  watch it, it may pre-answer the port's parity questions.
- **Strata #9165** (gfx12: ROUTE_WIN, Q8_PACKED, parallel batch stack default-on) - our
  equivalent work shipped independently (the gfx12 defaults table `arch_defaults.cpp:14-23`;
  ROUTE_WIN in-tree at `verify.cpp`/`layer.cpp`/`route_window_parity.cpp`; Q8_PACKED per the
  shortlist's mortar arm); the divergence to note: their PR defaults the parallel batch stack ON
  while our rc7 pullback moved four batch rows OUT of the gfx12 defaults (the ckpt-capture race,
  shortlist §1 item 1) - the manager's batch-rows decision should see both directions.
- **Strata #9318** (HC SOA128 hardened verifier - locked ssp FMA, W64/tc_mode guards, gr_parity &
  T0 verifiers) - their HC-kernel bit-stability hardening; another datapoint for the standing
  GR reduction-order parity audit line (maya-poly §1.2, shortlist §3: our `gr_parity.cpp` coverage
  read, CPU-only ~1h, the only unclosed section-1-class item anywhere).
- **Strata #8095** (native temporal-pair video for own Qwen ViT) - feature extension; our vision
  path is image-side (`ds4_vision.py`, `mm3_vision.py`); idea note.
- **Strata #9668** (wait for the SSD writer before refusing a park it would make room for) -
  family NA per strata-1213 §4.2 (#9521/#9550: we have no conversation-SSD-spill tier; our park
  is pool-pressure-driven, `park_policy.hpp`/`park_release.hpp`); watch note only. Basalt **#2580**
  (a park the RAM tier cannot hold streams to disk instead of copying) is the same family's
  idea shape for our park line.
- **Basalt #2576** (merged; `POST /v1/cache/clear` empties the conversation cache's RAM and disk
  tiers while the engine runs) - no clear endpoint in our serve (grep clean; `/metrics` carries
  the session files/bytes figures per up-smp); ops idea for the long-running serve.
- **Basalt #2607** (open; Responses reasoning-summary events alongside reasoning_text) - our
  `responses.py` emits reasoning_text events only; API-completeness idea for clients that consume
  summaries.
- **Basalt #2609** (open; report the asked running requests beside the slots in /metrics) -
  observability idea beside our engine-facts fold.
- **Basalt #2486** (gap merge; distinguish device-selection from synchronization errors during
  load) - error-message robustness idea for our start path.
- **Basalt #2595** (gap merge; declare each model's KV formats once and report them) - beside the
  standing #9568 check (int8-KV fallback transparency, strata-1213 §7 item 7): a declared-and-
  reported KV format surface is the cleaner shape for the same question.
- **Basalt #2614** (open; `--open`'s page connects with a one-time loopback token) - security
  idea for a local web UI; rides the #2168 fetch-policy exposure question for Ken's call (our
  serve does carry a dashboard/web app surface).
- **Maya #1648** (DS4 1.5-2.5x multi-request decode bundle) - STATUS carry only: up-maya-1209
  top-10 #2, still open, no new commits in-window (last 12-12T12:55Z; the 12-13T23:04Z update is
  discussion); DS4 is not the goal model.
- **Basalt #2470 / #2519** (their serve keeping Qwen4 sessions on the latest turn when clients
  omit thinking; Inkling 2 thinking within the slot budget) - watch notes: their serve behaviour
  around thinking/slot budgets; our slot-budget machinery is merged (the rc2 p40-slot-budget-order)
  and our session handling is its own - no verified twin shape without a read, and neither is a
  crash class.

## 3. The rest, classified

### 3.1 Strata - 46 PRs touched (45 updated + #9738 created after the first query), 0 merges, 3 closures, main unmoved

- **Skip-listed (12, discussion-only updates)**: #9421, #9221 (KVarN - smp-1212 via strata-1213
  §5 carry), #8740 (UMA expert cache - 1209), #9445 (smp), #9428, #8548 (§2.4 CHECK of
  strata-1213), #9458 (.strata tiers - product NA), #9012 (1209), #8506, #9285, #9283, #9282
  (Turing fused family - 1211/1209). No re-classification; no state change (nothing merged).
- **New this window (triaged above)**: #2492 (§2.1), #8073 (§1.1), #9729 (§2.3), #9725 (§2.4),
  #9722, #9675, #9165, #9318, #8095, #9668, #9714 (runners-up + §2). #9714 (model-readiness
  health probe, `GET /health?ready=1` -> 503 while unloaded/starting) - our `/health` answers 200
  with the state in the body (`status`/`unloaded` fields, `server.py:10140-10165`) plus the
  failed_seen supervisor notification (:11241/:11255); the opt-in 503 probe is a small
  observability idea for a status-only supervisor - runner-up tier, no action now.
- **NA by class**: SYCL/Intel (#9732, #9428-adjacent, #9075); TUI/product (#9737, #9736, #9718,
  #9713, #8771); GUI (#9728, #8949 closed); docs (#9707); test infra (#9738, #9025, #7955, #9715
  closed); benchmarks - data points, no fleet card (#9730 4080-Laptop+3090-eGPU splits, #9727
  Quadro peer window - T4 has no P2P, #9723 RX 5700 XT, #9711/#9410 5060 Ti, #9154 2080 Ti 22GB);
  #8648 gfx803 closed unmerged (no RDNA1); #9677 (their qwen4exp oracle trace); #9708 (their MCP
  media templates' Jinja 3.0 compat - our `/mcp` exists but not that surface).

### 3.2 Project Maya - 30 main commits in the GAP (ab431aee28..58ad9406b0, pushed 12-13T14:18Z) + tags v1.2.15 (18d61f45b7, published 11:09Z) and v1.2.16 (58ad9406b0, published 14:18Z); 0 in-window commits, 0 merges; 4 PRs updated

The tag code IS the commit range (§4) - triaged as code, not titles. Licence rule governs the
bulk: the qwen4moe engine and the GLM/hy4 RDNA waves are **idea-only** (the plan's Maya rule;
the surveys' §2.1/2.3 verdicts stand - baseline-first, wave-scale).

- **qwen4moe speed/fix wave (idea-only; their engine)**: `76b814ddda` (kernels2, adaptive TC
  tiles, full-GPU prefill chunks), `90ece41734` (GDN Q8_0 dec_mm, **Volta hc_rank256**,
  parallel-8 MoE down), `d065922c45` (balanced GGUF multi-GPU layer split, 2048-tok hops,
  row-sharded output head), `b11bbd9007` (multi-token direct GEMV/multi-GEMV, fused Q8_0 shexp,
  P=1 experts/head GDN-wide decode), `0d70d39d86` (Q_SPLIT off for q8_0 QSA scoring, 4096-tok
  hops >=32K), `66e5341acb` (CUDA FITQ decode/spec/prefill). Notes for our lines: the Volta-tier
  work cross-references the survey's 2.5 Volta-rows audit (cd9c898d9b); the balanced-split and
  row-sharded-head pieces are datapoints for our src/ multi-GPU split line. The peer-probe and
  NaN fixes are §1.3/§1.5; `2f2798a7c4` (MSVC C4310 + CUDA 12.9 sm_120 ptxas crash) and `18d61f45b7`
  (test) NA.
- **GLM HIP / hy4 (idea-only; their RDNA path absent here - survey §1.3/2.1/2.3)**: `a9cfacbd27`
  (§1.4), `756b6ca178` (opt-out switches: 99KB prompt DSA + cooperative graph capture, #1688),
  `f7d9e5142f` (the pipelined part through the glmres seams, glm-dsa L1-4), `43ec05eab4`
  (line table), `16e523b194` (monitor labels).
- **ds4 / ik2 / hip enablement**: `6fff5b9e22` (MAYA_IQ_DN_PAIR down_kernel PAIR for
  non-16-divisible n_ff/32 - their ds4, idea note), `b85decd810` + `802c38b98a` (gfx1200/gfx1031
  enablement + the ik2 AMD-Mini 8 GB VRAM floor - **other AMD cards**; our gfx1201 unaffected,
  note only if a 9060 XT ever joins), `5d0b3241f4` (docs: MAYA_DS4_GRAPHS needs ~500-700 MiB free
  VRAM to instantiate - cross-reference for our DS4-grafps sync line, shortlist §3).
- **Windows (NA - no Windows host)**: `cd3fc99a7d` (#1695 vswhere read as UTF-8 - a different
  vswhere fix than the survey's c937f9fc2b row; same NA), `344c485675` (ds4 Windows build).
- **docs/tests/release bookkeeping (NA)**: `10de60260a`, `967b2ef9d3`, `4d7222e954`, `236b0547e3`
  (README speed reports - data), `4a89c20a2d`, `bd1a4acd92`, `e9a5e2df03`, `1b2054e53c`,
  `ab431aee28` (the survey's tip), `58ad9406b0` (v1.2.16 stamp), `44376a7c88`, `c4a6f56e7f`,
  `559c244a4b`.
- **PRs**: #1519/#1723 (Intel SYCL backends - NA), #1722 (Inkling 2 Small dual-Blackwell - NA
  hardware; we carry the inkling2 frontend but no Blackwell), #1648 (§2.6 STATUS carry).

### 3.3 PolyStrata - main unmoved (tip 88dcc0ab18 = v0.2.20-poly.14, the survey's tip), 0 merges, no new tags; 2 PRs updated, 2 created; one branch push

- **#690** (updated 12-14T02:36Z by the window's only Poly push, `d38f53e03` on its branch):
  NA per maya-poly-1213 (poly.14 follow-up - Metal LUT footprint, Windows uncached fallback,
  BGEN flush, warm-pin budget: "the subsystems are theirs"); the new commit is a Mac-setup test
  fixture ("keep M.ROOT in Qwen4GsqTable fixture so setup_mac seeds shipped...") - status note,
  no re-classification.
- **#716** (new; benchmark): RTX 3070 8 GB / Qwen4-35B-A3B UD-Q3_K_XL on poly.14, `--basinkv
  --basinkv-kv-quant wht_int4 --ram-experts-mib -1 --vram-pool`: short decode 95.0, prompt-4k
  1,807.5, prompt-16k 2,077.7 tok/s; needle recall 6/6 to 107.6K; sanity 11/12. A data point for
  the manager (their card, their engine, a quant we do not serve) - the BasinKV/wht_int4
  combination is the only novelty; our BasinKV line (shortlist §3, int-136 #83) is measured on
  the 9070 XT, not here.
- **#720** (new; SYCL route_test NaN/inf skip): NA (Intel).

### 3.4 Basalt - 47 main commits since the survey tip (35 gap + 12 in-window), 11 merges (1 gap + 10 in-window), 80 PRs updated, 21 created in-window, no new releases

- **In §1/§2**: #2255 + #2540/#2541/#2542 (R5 series), #2123 (restore settle), #2612 (NA),
  #2576/#2607/#2609/#2486/#2595/#2614 (runners-up), #2474 (AH cross-ref), the §2.5 cluster
  (#2511/#2553/#2544/#2448/#2509/#2246/#1608/#1611), #84264884a5 (gr_up_mix_q 8-byte runs -
  27% excessive L2 sectors, bit-identical, `prefill_hc_up_mix_q_test` vs a double reference:
  **no twin** - `gr_up_mix` zero hits here; the sector-efficiency lesson is a note for any future
  hc-up/prefill profiling).
- **qwen4exp drafter cluster (gap direct pushes; design reference)**: `7ac378c904` (the block
  drafter's context commit writes every slot's rows in one launch - the #2361 shape our df2-ring
  audit ruled ALREADY-HAVE for DFlash2, `dflash2.cpp:504-512` + `dflash2.cu:840-844`; their block
  drafter does the same - consistent), `c4e93c14b0` (batch passes run the block a full round's
  window needs - beside batch-mtp-passes), `1692f0b802` (block drafters keep drafts down to 0.7
  of the cumulative threshold - the #2037 1.4x watch family, basalt-1213 §3 row 27), `81e4db9ac3`
  (removes the qsa_kv_after_q gate - their experiment cleanup, NA).
- **CPU-kernel series (NA - host ISA; status: the 1213 watch list merges)**: `ff145e0c36` (#2249
  AVX-VNNI kq_avx2 - basalt-1213 §3 row 31 WATCH -> merged), `1a6de9db10` (#2268 AVX-VNNI
  exl3_avx2 - same), `965b2caa89` + `1971369afe` (mxfp4_avx2 vpdpbusd + the nibble-code
  coverage test), `2414bd59d0` (#2527 MXFP8 AVX2 nt=7..8 + UE8M0 LUT), `b083f6bdaf` (AVX2 IQ
  register spills + IQ4_NL 8-token), `2535`/`2536` equivalents (#2535 IQ1 AVX2/VNNI 8-token,
  #2536 Q8_K AVX2 quantizer - open PRs, same NA), `2479` (nvfp4_avx2 LUT - open, NA). The
  standing fact: the hosts are AVX-only (no AVX2/AVX-512, the 12-09 precedent, re-verified by
  every survey since) - every AVX2/VNNI item is NA for the CPU lanes, and MXFP8/NVFP4/EXL3 are
  not our formats.
- **Vision/convert (NA + one idea)**: `5b13a46c1e` (#2270 bicubic resampler AVX2 - NA ISA; the
  resampler-cost question rides #2203's line, shortlist §3), `794dcc2d39` (persistent CPU worker
  pool + fused FFN bias+GELU - the pool idea is a note for our vision encode path), `12d92e8867`
  (EXL3 convert unpack - NA format).
- **Serve/tooling/release (NA or idea)**: #2613's OpenAPI cluster (`600663442d` /docs+/redoc,
  `6aa42e5637` schemas, `b79731ecfb` acceptance rules, `8027bd5334` count_tokens//health-within-
  openapi/trailing-slash - their API-documentation surface; no twin in our serve; the "/health
  security" is inside their openapi.py schema surface, not a serve-core hole; NA/idea-low),
  `2f0ccd71e7` (#2600 kv-pool fixes - NA per the campaign verdict, basalt-1213 §3 row 18),
  `10bd8b9a68` + #2611 (--gpu-plan memory sections - their planning tool; we have saguaro.py's
  setup + the release gate; idea-low), `819386a1da` (#2202 Prometheus metrics for raw completions
  - observability idea; our /metrics stands), `7aee78328d` (doctor --json - NA), `3a09683fcb`
  (config check - NA), `0f49c2243d` + `cc0970ade7` (release signing - NA, their releases),
  `50e0969437` (Salty BM25 - NA), `cd902c868f` (README - NA), `fb8f8a3e88` (#2473 test
  unbuffered output - NA), `d221bbf449` + the community-run rows (`16917ab485`, `4770686a10`,
  `cbcc22d0ee`, `cc8c2c3d79`, `00e9a2a897`, `5bf43f9306`, `bfa1d67ac7`, `10a5f1ba6c`, `26f09fdefa`,
  `cf9bae44cb`, `e26fa1a5c0`, `538a069869`, #2602, #2598 - NA/data; no run row is a fleet card,
  the NVFP4-on-consumer rows are the manager's quality datapoints at most).
- **Old open PRs updated in-window (discussion only; NA/idea/watch by title - the engine-relevant
  ones are in §2.5/§2.6)**: #1675/#2371/#2400/#2410/#2412/#2441 (their web console, bench,
  pool max-running, STQ PAIR1 cp.async - sm_80+ anyway), #2336 (llama-chat support - NA), #2338
  (Nemotron-H models - NA), #2475 (terminal colors - NA), #2468/#2495 (deepseek41 INT8 TC MMVQ /
  q6k_vhead - watch for the DS4 line, not the goal model), #2498 (Gemini /v1beta - NA/watch,
  the #2276 family), #2513 (STQ peer prefill split-mode - the peer design-reference family,
  basalt-1213 §3 row 9), #2519/#2470 (§2.6 watch), #2534 (the looped-adapter core from #1845 -
  watch; cross-reference the #9584/#8548 loop-adapter exposure question, shortlist §1 item 10's
  gate), #2551/#2585 (Windows - NA), #2562 (disk-write-queue docs - NA), #2620 (ernie55 peer
  six cards - NA hardware: no six-card box; we serve ernie55 single-card), #2621 (Salty test -
  NA), #2597/#2610 (docs, closed unmerged - NA).
- **The 10 in-window merges**: #2542/#2541/#2540/#2527/#2600/#2604/#2613/#2202/#2348/#2546 - all
  triaged above (§2.2 series, §3 NA groups).

## 4. Release tags (the plan's line: compare tag code, not only PR titles)

- **Strata**: no new tags. v0.2.30 = `68d642db54` = main tip (unchanged), published
  2026-12-12T19:29:07Z - before the window and fully covered by strata-1213 §6 (the
  v0.2.29..v0.2.30 diff: 181 commits, 539 files, triaged there). `rel-02261e` still stale.
- **Basalt**: no new releases (latest v0.7.3 = `fc721dec25`, published 2026-12-11T01:54:08Z -
  verified an ancestor of the 1213 survey's tip `986919fe`, 390 commits behind it, so the survey
  covered its code; the survey's community rows carry the 0.7.3 updates).
- **PolyStrata**: no new tags. v0.2.20-poly.14 = `88dcc0ab18` = main tip = the survey's tip.
- **Project Maya**: **two new tags in the gap** - v1.2.15 = `18d61f45b7` (published 12-13T11:09Z)
  and v1.2.16 = `58ad9406b0` (published 12-13T14:18Z). The tag code compared: the
  `ab431aee28..58ad9406b0` range = the 30 commits triaged in §3.2 (the v1.2.14 release the
  survey covered is `7feea0abca`, inside the survey's range). Nothing in either tag's code is a
  port for us: the substance is the qwen4moe wave (idea-only licence + their engine), the GLM/hy4
  RDNA notes (their path absent here), Windows, and the gfx1031/gfx1200 enablement (other AMD
  cards). The two items with any carry are recorded: `ce446bb0a4`'s NaN class (§1.3, NA - no
  FITQ) and `a9cfacbd27`'s serialization (§1.3, NA - take the fixed shape on any reimplementation).

## 5. The standing queue is unchanged

Nothing in this window displaces shortlist-138's top 10 or its §3 list: Strata merged nothing
(its FINAL three - #9485 sampler NaN, #9493 PleReader hang, #9486 ConversationCache transaction -
are still open PRs against main); basalt's #2392/#2439 ports and the Maya race (ac58f5ce41) keep
their standing (merged upstream, owed to us); the watch-stream structural fix (shortlist §1 item
1) is untouched by this window - and §1.2's restore-ordering question folds into its audit. The
#9539 validation-research PR (#9675) is the only cross-reference into the standing queue worth
watching (§2.6).

## 6. Tests run and their results

**None run, none owed** - the plan is read + rank only, names no test module, and no code changed
(§7). Everything above was verified CPU-only inside the worktree: `gh api` reads (pulls lists per
repo filtered to the window, commits since/until for the window and the gap, releases + tags, the
PR bodies and the #2492/#2255/#2541/#2542/#2123/#2612 diffs and comments), git reads of this repo
(the four prior reports recovered from history), and greps/reads of our tree at HEAD `cde67168cb`
behind every file:line claim (§1's zero-hit greps: grid_pad, FITQ, commit_settle/pipe_land,
grammar_spec/_grammar, gr_up_mix, cache-clear; §2's opened sites). No GPU of any kind: no
CUDA/HIP test binary, no engine, no nvidia-smi; nothing outside the worktree read, listed or
written; no sub-agents; no questions asked; relative paths only; no `cd`, no `git stash`, no
`pkill -f`/`pgrep -f`, no `git add -A`; scratch files under `scratch/`.

**The manager's GPU list from this window** (one new item; the standing batches are unchanged):

1. **mortar (RX 9070 XT)**: the #2492 GRID_PAD A/B after any port (§2.1 brief step 3) - HIP
   build, chat + agent decode with and without MTP on the Qwen4 UD-Q4_K_XL config, greedy
   byte-identity on/off, prefill expected flat; the ROCm 7.1.0-vs-7.14.1 question is answered by
   this run, not by reading.
2. Nothing else in this window owes a card: §1.1 (#8073 audit), §2.2 (R5 series - CPU bench +
   serve suites), §2.3 (#9729 render check), §2.4 (roadmap-stage) are all CPU-only. The standing
   shortlist-138 §2 card batch (mangonel/mortar/paul arms) is unchanged and not repeated here.

## 7. What changed, files, commit

- **One file written**: this report (`REPORT-up-sweep-1213b.md`), force-added past the shared
  `info/exclude` that names it at line 1231 (queried through `git check-ignore`, the house way -
  cf. the 1213 reports and shortlist-138). No code changed, no build file, no generated file
  (`serve/qfn_engine.py` untouched - the rule is moot), no NOTICE/CHANGELOG line owed (nothing
  user-visible ships; the house precedent: the surveys' ALREADY-HAVE/NA verdicts carry no
  CHANGELOG).
- **Scratch (untracked, gitignored at .gitignore:22)**: `scratch/prev-REPORT-up-strata-1213.md`,
  `scratch/prev-REPORT-up-maya-poly-1213.md`, `scratch/prev-REPORT-up-basalt-1213.md`,
  `scratch/prev-REPORT-shortlist-138.md` (the recovered skip list), and `scratch/up-sweep-1213b/`
  (the four per-repo PR lists, the new-PR lists, `basalt_commits_window.tsv`,
  `prev_pr_numbers.txt`, `diffs/*.json`). PLAN-up-sweep-1213b.md stays uncommitted (excluded).
- **Commit**: this report alone, named path, no attribution trailers (no Co-Authored-By /
  Claude-Session / Assisted-by lines).

## 8. Open questions (the manager's)

1. **#2492 priority**: it is the highest-confidence decode item for mortar the fleet has seen
   (+20-21% chat/agent on our exact card+quant, byte-identical). Does it jump the 1.3.8 queue
   (a port branch + the mortar A/B), or ride after the shortlist's top items? The ROCm
   7.1.0-vs-7.14.1 difference does not argue either way - the A/B settles it on our stack.
2. **#8073 audit outcome** (§1.1): does our OutputParser lose the inline calls? The corpus run
   decides port vs ALREADY-HAVE; with Ken's agent loops running the opencode shape, this may be
   the most valuable hour in the window if it fires.
3. **#9729 render-order check** (§2.3): the golden fixtures say our template folds (probably
   NA); the system+tools rendering order is the one unverified case. Which does the manager want
   recorded if the check closes NA - the golden evidence, or a render test pinning it?
4. **R5 serve series** (§2.2): bench-first or port-direct? The patterns are proven upstream with
   parity tests, but the adaptation is multi-file and our layout differs; the CPU bench sizes it
   in an hour either way.
5. **The gap reading** (§0): Maya's 30 commits + v1.2.15/16 and basalt's 35 gap commits were
   pushed before the plan's window opened and are included per the sweep's "since the 1213
   sweep" intent and the no-gap discipline. If the window was meant strictly, §3.2 and the gap
   rows of §3.4 are the only sections affected - say so and they get dropped, not re-done.
6. **#2544 adaptive RAM residency vs our deferred eviction question** (§2.5): R4.1 has been
   parked as "a measured question" since 1207. Does the manager want the design read now (it is
   the concrete answer the deferral waited for), or held until eviction work is scoped?
7. **The standing base** (shortlist OQ5, unchanged): citations are at this worktree's
   `cde67168cb`; the remote q1-rel-137 line is at rc7. Nothing in this window's findings depends
   on the delta (the known line shifts only), but the 1.3.8 merge target question stands.

- Process: relative paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`, no `git add -A`;
  scratch files under `scratch/`; no attribution trailers; PLAN left uncommitted; no paths outside
  the worktree read, listed or written (the plan's /data skip paths recovered from git history
  instead, §0); no GPU touched - the card list is §6's; no sub-agents; no questions asked mid-run.