# REPORT-up-sweep-1214.md

The upstream sweep since up-sweep-1213b: read + rank only, no code. Four repos
(Niko1221/Strata, mw00/project-maya, simplexai-labs/PolyStrata, jesdga95/basalt), window
**everything updated since the tips up-sweep-1213b recorded** (its fetch ran 2026-12-14T03:08-03:15Z,
so the window opens ~2026-12-14T03:15Z), fetched 2026-12-14T15:00-15:30Z via `gh api` (ksanislo,
authenticated, public reads). Release tags compared by code, not titles (§4). Hosts' hardware per the
plan: T4 sm_75 x4 (mangonel), P40 sm_61 (paul), RX 9070 XT gfx1201 (mortar), M2 Max Metal. Goal order:
throughput for 1-2 chats + agent workloads, then time to first token; correctness/crash/wrong-output
fixes always first. Base: this worktree's HEAD `6741fa171e` (Saguaro 1.3.9).

**Headline: one genuinely new, directly-applicable speed item - Strata #8809 measures DFlash2 as the
faster drafter for Qwen4-35B-A3B on gfx1201 by +26-30% decode after long prompts (Radeon AI PRO R9700,
the same architecture as mortar) - and our tree refuses DFlash2 under `--serve` on every architecture
(`engines/qfn/src/program/generate.cpp:7272`, `strata_control/drafting.py:146`), so the served path
cannot take that win today; the CLI opt-in (`SAGUARO_DF2_QWEN4=1`) already carries the block-input taps
(#8806's class is ALREADY-HAVE). One new wrong-output-class agent item: basalt #2628 - a tool call cut
at the token cap is returned as answer text, and our `OutputParser.finish()` documents exactly that
behavior (`serve/frontend.py:2563`). The rest is ALREADY-HAVE (three items closed with anchors this run),
DOES-NOT-APPLY with reason, or idea/design-reference. Nothing in this window displaces the standing
queue (shortlist-138's top 10, up-forks-1213's top 8).**

## 0. Inputs, method, deviations

- **Plan**: PLAN-up-sweep-1214.md - read + rank only, no code, no card time. Window: everything since
  the tips recorded in REPORT-up-sweep-1213b §0/§4; PRs (open, merged, closed), main commits, new
  release tags (tag CODE compared), and the named feature branches. Skip anything already in v1.3.9
  (CHANGELOG.md's 1.3.9 section) or already ranked in REPORT-up-sweep-1213b / REPORT-up-forks-1213
  unless it has new numbers or a new fix.
- **Tips at the window opening (from the recovered up-sweep-1213b)**: Strata main `68d642db54`
  (= v0.2.30, pushed_at 12-12T19:06Z - unmoved then), Maya main `58ad9406b0` (= v1.2.16), PolyStrata
  main `88dcc0ab18` (= v0.2.20-poly.14), basalt main `819386a1da` (the 1213b window's last merge,
  12-14T03:01:39Z - the report records the survey tip `986919fe` plus 47 commits, and names
  `819386a1da` among the in-window ones; it is the tip at the fetch).
- **Skip list recovered from git history (the house way, disclosed)**: the plan's skip files live in
  sibling worktrees, which the run rules forbid reading. All six reports are in this repo's history
  and were recovered to `scratch/up-sweep-1214/prev-*.md`: `71f05ad696` REPORT-up-sweep-1213b.md
  (658 lines), `0a22a7d0aa` REPORT-up-forks-1213.md (334), `26d04839cd` REPORT-up-strata-1213.md
  (176), `5ae4534d9d` REPORT-up-maya-poly-1213.md (554), `7d97c54a98` REPORT-up-basalt-1213.md (100),
  `0d2cbe255f` REPORT-shortlist-138.md (629). Every PR number updated in the window across the four
  repos (258 distinct) was number-matched against the 584 distinct numbers those reports carry; the
  ~167 unmatched are triaged below, and an updated PR inside a classified series is a status note, not
  a re-classification (the 1213b rule). CHANGELOG.md's 1.3.9 section is the second skip list; the
  Strata #8073 / #9485 / #9486 / #9493 / #2439 / #6315+#9599 / #4411 / #9404 / #9539 / ac58f5ce41
  ports it already carries were not re-swept.
- **Method**: `gh api` pulls - per-repo PR lists (state=all, sort=updated, filtered to
  updated_at >= 2026-12-14T03:15Z), main-commit ranges tip..current-tip for all four repos, tags +
  releases, the branch lists (Maya's eight branches checked individually), and the PR bodies + the
  load-bearing diffs read for the engine-relevant items (`scratch/up-sweep-1214/bodies/*.txt`, 62
  bodies). Issues were not swept separately (the surveys' precedent).
- **Window contents**: Strata main `68d642db54..53f58154dc` = 46 commits (the W1 series, pushed
  12-14T10:37Z; = the v0.2.31 tag - app-layer only, §4), 91 PRs updated, 0 merges outside W1. Maya
  main unmoved at `58ad9406b0`, 12 PRs updated, the only branch push in the window is `badges`
  (12-14T03:29:26Z - NA); no new tags. PolyStrata main `88dcc0ab18..c0c115348f` = 20 commits, 7
  merges (#690/#691/#692 + #721-#727, 12-14T04:25-07:36Z), 19 PRs updated, no new tags. Basalt main
  `819386a1da..b644b76368` = 68 commits (12-14T03:15:43Z..14:57:01Z - the first one lands seconds
  after the window opening, included; disclosed), 136 PRs updated, 50 merges, no new releases
  (v0.7.3 = `fc721dec25` remains the latest, its code covered by basalt-1213).
- **Licence**: no ports performed (survey only). When ported: Strata/PolyStrata/basalt MIT credit in
  NOTICE (already carries all three); Project Maya code = idea only (the plan's standing rule).
- Working data under `scratch/up-sweep-1214/` (gitignored): the six recovered reports, the five PR
  lists + the new-number diff, the three main-commit JSONs (basalt/poly/strata; Maya unmoved, none
  fetched), the v0.2.31 file list, and `bodies/` (the 62 PR bodies read).

## 1. Crash / wrong-output / hang class first (each with our file:line and whether it applies)

**No new FOR-1.3.9-FINAL item this window.** One new CHECK (wrong-output/agent class, applies to our
tree by reading), three CHECK items folded into the standing watch-stream audit, three ALREADY-HAVE
closures with anchors this run, and the rest DOES-NOT-APPLY with reason. The standing FINAL items are
unchanged: shortlist-138's queue stands (1.3.9 shipped its top fixes; its §3 list and up-forks-1213's
top 8 keep their standing).

### 1.1 Basalt #2628 (39b6b05400, merged 12-14T07:39Z) - a tool call the token cap cuts is returned as answer text (CHECK - wrong-output / agent-reliability class, APPLIES to our tree by reading)

- **Theirs**: with `stream: false` and `max_tokens` (or the context room) ending a reply inside a tool
  call, their `OutputParser.finish()` sent the cut call's partial markup (`<tool_call>\n<function=
  write_file>...`) as `message.content` with `finish_reason: "length"` and no `tool_calls` - a client
  reads it as a finished answer. Seen live with Qwen4-35B-A3B and an agent client. The #2299 hold does
  not catch it at the cap: there is no room for the retry, and the parser trims newlines before
  `<tool_call>`, so the opener is not at a line start and the hold sends the markup straight on. The
  other dialects' parsers drop a cut call; the fix makes Qwen's match: content holds only the text
  before the call (`null` when none); the streamed path and the at-a-stop hold are unchanged. Their
  test: `Retry.test_a_call_cut_at_max_tokens_is_no_answer_text` (4 cases).
- **Our state (applies by reading)**: our parser documents the same behavior - `OutputParser.finish()`'s
  docstring at `serve/frontend.py:2563-2564`: "End of generation: flush whatever is held (an
  unterminated tool call is returned as content)" - and the server calls it at every end including the
  cap: `serve/server.py:8618` (`for ev in with_lp(parser.finish(), was)`), with `finish` opening at
  `"length"` (`serve/server.py:7932`) and the engine's end winning only when it differs
  (`serve/server.py:8444-8451`). The 1.3.9 fixes (#8073 the call-inside-thinking, #6315/#9599 the
  schema repair) do not touch this path; the hold-back (#2299 class, `serve/frontend.py:2269` `_hold`,
  the written-marker hold-back at `:2313-2349`, the call_start hold at `:2421`)
  has no room to retry at the cap, exactly their analysis. Whether OUR served replies actually ship the
  partial markup (vs some server-side filter) the audit decides - the reading says the class is ours.
- **Action (CHECK, CPU-only, ~1 agent-hour)**: reproduce their shape (one `write_file` tool,
  `max_tokens` cutting inside the call, `stream: false`) through the existing serve frontend tests
  (`serve/test_*.py` tool-call suites); if the markup ships as content, port their drop-at-the-cap
  (keep the at-a-stop hold and the streamed path). Class: a cut call read as a finished answer is a
  silently-lost edit - top of §1 for the same reason as #8073 was, and directly on Ken's agent loops.
- **Shipped in**: neither (basalt merged 12-14; no tag since v0.7.3). Our tree: unverified pending
  the audit.

### 1.2 Strata #9668 (open) + #9744 (open) - the park gate must wait for the SSD writer's settling bytes; a resume must not wait for an unrelated write (CHECK - hang/latency class, folded into the standing watch-stream audit)

- **Theirs (#9668, fixes #9664)**: `make_room()` evicts parked conversations to the background SSD
  writer; the RAM gate reads available RAM straight after, and the #2253 early exit refuses a park the
  in-flight writes would make room for (a 202k-token conversation dropped ~0.4 s before 1440 MiB came
  back). The fix: when the shortfall is larger than what is parked but no larger than parked plus the
  writer's held bytes, the gate takes the writer's images back one at a time (`BackgroundWriter::
  wait_done()`) and re-checks after each, before evicting anything else; plus a review fix - the
  eviction callback now frees the C-library heap after `spill_reclaim()` when the writer is on, or the
  loop stalls on no-progress. Verified: conversation_memory_test 48->53 checks, conversation_spill_test
  154->155, ctest cpu-check green, a Metal run on the reporter's Mac (the `spilled` line now precedes
  the gate's decision).
- **Theirs (#9744, refs #6726)**: a restore waits for the writer to go idle, so resuming conversation C
  waits for C's write AND an unrelated queued write D - it can outlast the request watchdog. The fix:
  wait only when the chosen image is being written; take an already-written image from RAM and drop the
  SSD copy, or take a queued image before the writer starts on it.
- **Our state (opened)**: the structure is the same family - a session-folder background writer
  (`engines/qfn/src/program/generate.cpp:13436`, `:23371`, `:23930`; the writer thread at
  `engines/qfn/src/core/session_dir.cpp:470-500`), the RAM guard for parking/session save/restore
  (`engines/qfn/src/program/generate.cpp:3964-3982`), and the narrowed park/restore wait already in
  place (PLAN-p125k's `narrow_sync`, `engines/qfn/src/core/conversation_copy.hpp`, included at
  `generate.cpp:59`). Whether our park gate re-reads RAM after the writer's held bytes, and whether a
  restore can wait on an unrelated write, is the watch-stream structural audit's question (shortlist
  §1 item 1) - these two PRs are two more concrete shapes for it, not a new work stream.
- **Action (CHECK, inside the watch-stream audit)**: add #9668's gate shape (wait-then-recheck over the
  writer's held bytes, before refusing) and #9744's restore shape (wait only for the chosen image) to
  the audit's checklist. Class: a refused-when-it-would-fit park and a watchdog-killed resume are
  agent-workload failures (long conversations, resumes) - the plan's goal shape.

### 1.3 Strata #9240 (open) - DFlash2's drafter loaded on device 0 instead of the primary card (crash class) - ALREADY-HAVE

- **Theirs**: with `STRATA_PRIMARY_DEVICE` != 0 and no layer split, the DFlash2 drafter still loads on
  device 0, away from the verifier whose taps it reads - access violation right after the first verify
  window (HIP/Windows, RX 6700 XT as device 1; reproduced 2/2 before, served 300-token answers after;
  a CUDA run on 2x CMP 170HX confirmed identical tokens at both placements). Two lines in generate.cpp.
- **Our state (ALREADY-HAVE, verified)**: the fix class is in our tree with the citation -
  `engines/qfn/src/program/generate.cpp:7281` (`df2.load(o.draft_model, primary_device, err)`) under
  the comment at `:7275-7280` naming "Strata #9240 (upstream-bugs-1211): the drafter loads where the
  verifier's taps are - the primary device - not on device 0", and the same treatment for DMTP at
  `:7344` (`SAGUARO_PRIMARY_DEVICE - Strata #9240's literal-0 class`). Their related #8694
  (`--peer-device 0` with a non-zero primary) is the same family on a different path; our layer split
  refuses a non-zero primary above the df2 load (`:7277-7279` per the comment), so the split half is
  moot here.
- **Shipped in**: ours since upstream-bugs-1211 (pre-1.3.9). Nothing owed.

### 1.4 Basalt #2373 (6b27be6b2a, merged 12-14T08:04Z) - expert-cache shrink leaves stale residency entries; null expert blobs crash the prefill (crash class) - ALREADY-HAVE

- **Theirs** (closes #1942): after an elastic shrink, residency entries pointing past `live_slots_`
  handed out unmapped tail slots - access violation or a tensor-map failure on the next prompt read.
  The fix: `shrink()` retires the stale entries (reset to kNotResident, decrement admitted, clamp
  `admit()`), and the three fused prefill paths + the TMA encode check for null blobs and refuse.
- **Our state (ALREADY-HAVE, verified)**: our expert cache carries both halves -
  `engines/qfn/src/core/expert_cache.cpp:386` `ExpertCache::shrink()` with "The residency table follows
  the mapped prefix: a slot the shrink took holds no address any more" at `:403-409` (entries with
  `slot >= live_slots_` retired), and the live-bound guards at `:683`/`:689` ("the LIVE bound: a
  shrunk tail's slot has no address" -> nullptr). Their null-blob guards are for their three fused
  prefill paths; our expert reads resolve through the same live-bounded lookup.
- **Shipped in**: ours (the shrink-retire and the guards predate this window). Nothing owed; noted as
  the closure of their #1942 family for our tree.

### 1.5 Basalt #2305 (b3581abf72, merged 12-14T04:50Z) - a union of bare types must take raw text like the type list it spells (wrong-output class, tool arguments) - ALREADY-HAVE

- **Theirs** (fixes #2301): `{"anyOf":[{"type":"number"},{"type":"string"}]}` now takes raw text like
  `["number","string"]` when one branch is `"string"` (a branch with any other key stays a JSON
  value); fixed in both the C++ grammar and the Python parameter decoder.
- **Our state (ALREADY-HAVE, verified)**: our string-admission test already reads union branches -
  `serve/frontend.py:1268-1290` `may_be_string()` ("an anyOf / oneOf with such an alternative" at
  `:1278-1280`, allOf-at-every-part at `:1281-1283`), used by the parser's string/value decision (the
  MinimaxRewriter note at `:1300` and the nullable-string/union comment there); the schema path reads
  anyOf at `serve/response_schema.py:117-119`. The declared-type repair (`declared_type`,
  `serve/frontend.py:902-910`) deliberately stops at the top-level "type" - the safe direction their
  PR does not change (a union-declared parameter is left as written, never mis-repaired).
- **Shipped in**: ours. Nothing owed. (Their C++ `grammar/schema.cpp` twin has no counterpart here -
  our grammar surface is the Python one.)

### 1.6 Basalt #2641 (c3a8b12e75, merged 12-14T12:15Z) - a zero-byte page-lock refusal must stop the per-chunk lock loop (hang class, Windows) - DOES-NOT-APPLY

- **Theirs**: on Windows, once `VirtualLock` hit `ERROR_WORKING_SET_QUOTA`, `ConversationCache::
  lock_image()` kept calling the lock syscall on every remaining ~1 MiB chunk - a 42-450 ms park became
  1,713 ms. The fix: a 0-byte refusal stops asking; partial locks still continue.
- **Our state (DOES-NOT-APPLY)**: our park path has no per-chunk working-set lock loop to stall -
  `engines/qfn/src/core/conversation_memory.cpp` has no lock loop (its only lock mention, `:82`, is
  the accounting note that active_file holds mlocked pages), and our VirtualLock/mlock use is the
  RAM-tier pinning helper (`engines/qfn/src/platform/memory.cpp:49`/`:90`, `:188-215`), which reports
  the stop and moves on (the failure notes carry the limit, `:166-168`). No Windows hosts in the fleet
  in any case.
- **Shipped in**: basalt merged; nothing for us.

### 1.7 Basalt #2612 (9bbf4e386c + f0dcdc20c9, merged 12-14T07:39Z) - a refused request's body must be read so the answer is not lost to a reset (hang class, Windows) - DOES-NOT-APPLY

- **Theirs**: routes that answered and closed without reading the sent body (401 missing-key, 403/415,
  503 start-up, 404 wrong-listener) got their owed answer reset instead of closed on Windows (12-17 of
  400 lost pre-fix, 0 of 400 after; capped drain at CONTROL_BODY_MAX).
- **Our state (DOES-NOT-APPLY)**: the failure mode is the Windows socket-close-with-unread-bytes reset;
  our fleet is Linux (mangonel/paul/mortar) and macOS, where the close is clean. Our refusal paths
  (`serve/server.py:9974`, `:11618` - the 401 JSON refusals) are not audit-blocking here; if a Windows
  host ever joins the fleet, take their drain shape with it (one line noted).

### 1.8 Basalt #2462 thread (merged 12-14T09:12Z, five commits) - the prompt read's failure path hardened (#1273 family) - DOES-NOT-APPLY as a port; class noted

- **Theirs**: one fault per 100-1000 requests in their qwen4exp prompt reads under VRAM-edge expert
  loans (cause not established): stale residency refused in the three fused paths, the device drained
  under its own device before a stopped/failed/split read's loan returns, drains fail the read on a
  pending error, three fp4 `std::exit(1)`s end the engine through the log-flushing path.
- **Our state (DOES-NOT-APPLY as a port)**: their loan/drain/ring_peer machinery is qwen4exp's; our
  expert tier resolves through the live-bounded table (§1.4) and the O_DIRECT/pinned read paths
  (`engines/qfn/src/core/expert_source.cpp`, `engines/qfn/src/core/pinned.cu`) - no loan-return drain
  twin. The class is worth one audit line: a stopped read's buffers overwritten by a legacy-stream
  loan return is the kind of thing our elastic KV window shrink/swap paths could share
  (`engines/qfn/src/core/layer.cpp:1518`/`:2473` quiesce-first rules) - the quiet-card rule already
  covers it by design.

### 1.9 PolyStrata #691 (4f251de93d, merged 12-14T05:28Z) - PrefaultPool drain contract + a RamPolicy data race (crash/race class) - DOES-NOT-APPLY

- **Theirs**: `PrefaultPool::drain()` could be repopulated by an in-flight worker (44% test failures on
  Darwin arm64); TSan found a production race between the worker's `admit()` and the session thread's
  `maybe_shrink_host_ram()`. Fixed with an explicit drain contract (pause refills, latch cancellation)
  and a mutex; 154 deterministic checks.
- **Our state (DOES-NOT-APPLY)**: no `PrefaultPool` in our tree (zero grep hits - the prefault class
  is up-forks-1213's I9 gap, still open, and this is their pool's contract, not ours). The race shape
  (admit-vs-shrink on the RAM policy) folds into the I9 audit if/when we build prefaulting.

### 1.10 PolyStrata #726 (4ed6193800, merged 12-14T04:30Z) - burst_window copies FP32 into a 16-bit snap_ buffer (wrong-output class, severe) - DOES-NOT-APPLY

- **Theirs**: with `--snap-dtype fp16/bf16` and one snapshot slot, `burst_window()`/`burst_keep()`
  copied `rec_n * 4` bytes into a `rec_n * 2` buffer - the first >=6-token repeat overflowed snap_ 2x
  on the GPU and restored out-of-bounds garbage into GDN state on rollback: 187/200 output tokens
  corrupted to token 0, VRAM expert hit rate 88% -> 42.5% (Apple M4, Qwen4 IQ3_XXS). Fixed with a
  shared capacity guard (`burst_window_cap`) + unit tests.
- **Our state (DOES-NOT-APPLY)**: no `burst_window`/`snap_` AIMD burst machinery in our tree (zero
  grep hits). Their guard shape is the note for any burst-window port: size the backup to the dtype
  actually allocated.

### 1.11 PolyStrata #727 (389834ae2f, merged 12-14T05:01Z) - BasinKV batch-MTP: the rejected guess row pollutes the sparse working set (wrong-output class) - DOES-NOT-APPLY today; carry the fix with any BasinKV wiring

- **Theirs**: with `--batch-mtp` (m == 2: anchor + guess) and BasinKV, the lookahead/QSA selection ran
  after appending BOTH rows with the guess's query - a rejected guess polluted the working set and, at
  block boundaries, prematurely rotated a local-ring block into the cold pool, evicting a valid sparse
  block: graph-captured decode diverged from --no-graphs and solo decode at specific prompt lengths
  (token 2: 99 vs 236 at plen 303). Fixed: selection strictly on the anchor row before any guess append,
  `join_bg_in_capture` when m > 0 so capture has no race; token-for-token equality restored on Metal
  and CUDA.
- **Our state (DOES-NOT-APPLY today, verified)**: our BasinKV is the ported library only -
  `engines/qfn/src/basinkv/` (ported from PolyStrata per `basinkv.hpp:3-5`, opt-in
  `SAGUARO_BASINKV*` per `basinkv_opts.hpp:1-3`) - and NOTHING outside `src/basinkv/` references it
  (zero hits in `src/program/`, `src/core/`): the engine does not run BasinKV yet, so the bug cannot
  fire here. **Carry-forward**: when BasinKV is wired into the decode path (it will meet our batch MTP
  - `SAGUARO_MTP_DRAFT_PASSES`, 1.3.9), #727's anchor-row-selection ordering and the in-capture join
  are prerequisites, and their `basinkv_batch_qsa_test.py` block-boundary shapes (plen 303 int8, plen
  287 sphere/quest) are the parity cases to port with it.

### 1.12 PolyStrata #731 (open) - an attention-cache cut + prompt buffers that cannot both fit VRAM strands every later request (hang/refusal class) - DOES-NOT-APPLY

- **Theirs**: with `--kv-block-cache` on one 12 GB card, a conversation continued past ~378K tokens is
  refused (HTTP 400, "no VRAM for a prompt's buffers") and EVERY later request fails the same way until
  restart (#730): `promote_kv()` maps the cache whole before `take_prompt()` maps the buffers back, and
  the expert cache has nothing left to shrink. Fixed with one check at `promote_kv()`'s start: when both
  cannot fit with every expert out, the cache stays cut and the read goes through the ring (21/21
  answered to 411K tokens vs 10-then-dead).
- **Our state (DOES-NOT-APPLY)**: no `kv-block-cache`/`promote_kv` structure here; our long-context
  KV is the elastic QSA window (grow/shrink with the quiet-card rule, `layer.cpp:2473-2565`) and the
  refuse-then-strand shape does not arise from it. The design note stands for the 12 GB-class cards:
  a promotion that cannot fit cache+buffers together must degrade the cache, not refuse forever.

### 1.13 Basalt #2470 (0bc88cc5b6) + #2471 (a5722db683), merged 12-14T04:50Z - session-slot choice on a thinking-omitting replay; the respelled prefix's context cap (agent-resume class) - CHECK-idea, folded into the serve-session audit

- **Theirs (#2470, fixes #1971)**: a client replaying the previous visible answer without its reasoning
  matches fewer tokens than the slot holds; requiring full coverage sent turn after turn to one unused
  slot, stranding long copies. The engine marks the turn-checkpoint match (`PMATCH`); the server uses
  it only for the owning session and prompt epoch.
- **Theirs (#2471, fixes #2207)**: when thinking hit its budget and a follow-up asked for all remaining
  room, growing the prompt by one token failed the fit check - the server parked the whole conversation
  and re-read most of it. The cap recalculation now follows the request that asked for the room, through
  the held prompt and the ID-based wrap-up.
- **Our state (opened)**: adjacent to 1.3.9's turn-re-read fix (CHANGELOG.md:36-38 - the third turn no
  longer re-reads the whole prompt from 0 when the client drops an earlier turn's reasoning) - that fix
  is the read-position half; the slot-choice and cap halves are not addressed here. Our slot logic
  (`slot_of` readers, `engines/qfn/src/core/generate.cpp` per the up-forks-1213 audit list) and the
  serve session code are the audit surface; both shapes are cheap to test with the ckpt_reuse_bench
  load generator (1.3.9's release-gate tool).
- **Action (idea)**: add both shapes to the serve-session audit's checklist; no standalone port (their
  PMATCH marker is engine-side and our engine does not emit one).

### 1.14 Basalt #2217 (8a71034bc1, merged 12-14T12:18Z) - the ban-latin script filter must keep Latin inside code spans (serve filter) - DOES-NOT-APPLY

- No ban-latin script filter in our tree (zero relevant hits; the "latin" matches are a latin-1 decode
  at `serve/qfn_engine.py:3803` and the `--draft-vocab cyrillic` hint at `:431`). Nothing to fix.

### 1.15 Basalt #2448 (open) - the verify window takes 32 rows; a 3+ slot hang from a per-graph-variant flag (hang class, their engine) - note only

- Their `warm_graphs` captured solo graphs for T = 1..solo_max_t with one `ple_side_` bool per graph
  variant; a narrow window's graph then waited for a flag the host never raised ("verify: timed out at
  layer 1") with 3+ slots. Fixed: the flag per row count, the tail holds every row, the mixer split
  stays whole on CUDA0 past the cap. Our tree's adjacent invariant is already tested - the
  launch-to-service no-flip rule (`engines/qfn/src/core/window_graph_test.cpp:3` - "no change between
  launch and service (a prompt borrowing expert slots, a VRAM shrink, a swap) must flip the...") - and
  our verify window is the kMaxT=8 shape the up-forks audits cited. Note for the I12/I8 audits; no
  port (their constants split is qwen4exp's).

## 2. The top 5 speed items (what, their numbers and hardware, our file:line, the switch, the card test owed)

Ranking basis: measured gain on OUR fleet x confidence / cost, for the plan's goal order (throughput for
1-2 chats and agent workloads, then TTFT). §2.1 is the headline and the window's only directly-applicable
new item; §2.2-§2.5 are what the window adds beside it. The two matched-number PRs that carry gain content
(Strata #9141, basalt #2261) are status-note lines in §3.1 per §0's rule, not re-classifications.

### 2.1 Strata #8809 (open) - DFlash2 is the faster drafter for Qwen4-35B-A3B on gfx1201, +26-30% decode after long prompts - and our SERVED path refuses DFlash2 entirely (PORT-idea, L)

- **What**: their server turned DFlash2 off on every AMD card; choosing it by name on a Radeon AI PRO
  R9700 (gfx1201) runs it. **Theirs**: +26-30% decode after long prompts on gfx1201 (R9700 32 GB,
  Ryzen 9 9950X, ROCm wheels, Qwen4-35B-A3B UD-Q5_K_M GGUF, all 10,240 experts in VRAM, context
  262144, --kv int8, greedy, thinking on, 600 new tokens); a second report: RX 7900 XTX (gfx1100)
  182/157/144 tok/s against 159/129/130 with the card's production MTP flags, and +12% at 80-128K in
  an agentic UD-Q8_K_XL workload. Opt-in (auto stays MTP).
- **Our state**: the architecture question is settled for us - DFlash2 builds for HIP
  (`engines/qfn/CMakeLists.txt:633-634`, "exists in the CUDA and HIP builds"), Qwen4's pack is supported
  with the block-input taps (#8806's class ALREADY-HAVE: `generate.cpp:29419`, `:29791` - set_taps_mix,
  the next layer's attention mix), and the card-class cap machinery handles AMD (`include/strata/core/
  draft_cap.hpp:12-19`, cap 0 = --spec as given on "another AMD card"). The gate is ours alone:
  `SAGUARO_DF2_QWEN4=1` opts Qwen4's block drafter in (`generate.cpp:3815-3827`), and DFlash2 is
  **refused under --serve/--batch/layer-split on every architecture** (`generate.cpp:7272`: "it is for
  one card and the CLI run (not --serve, --batch or a layer split) in this build";
  `engines/qfn/strata_control/drafting.py:146` `ENGINE_SERVES_DFLASH2 = False` with the flip note at
  `:141-145`). Ken's workloads are served.
- **The switch**: two halves - (a) the measured half: CLI A/B on mortar with `SAGUARO_DF2_QWEN4=1
  --draft dflash2 --draft-model <RadixArk pack>` vs the served MTP on long agent prompts; (b) the
  engineering half: serve-mode DFlash2 (their #8809's control-layer enablement is trivial next to our
  engine's serve refusal - the tap/verify wiring under the server loop is the work; basalt #2261 is the
  layer-split sibling, §3).
- **Card test owed**: mortar (gfx1201) CLI A/B first - the measured half, and it can run today. Their
  shape to repeat: three prompt lengths (short / 21K / 95K), greedy, thinking on, one fresh engine per
  arm in the order DFlash2, MTP-4, MTP-3, DFlash2, MTP-4, MTP-3, and the greedy-identity gate = one
  300-token answer byte-identical (their md5 `009cafa0...`) across all six runs; their acceptance was
  436/584 drafts on the 95K arm and the drafter 544 MiB against the MTP draft layer's 2.2 GiB. The
  served arm is owed only after the engineering half lands - `--serve` refuses DFlash2 today, so the CLI
  A/B is the whole of what a card can decide now. Hardware note in the 1213b §2.1's shape: their numbers
  are R9700 32 GB on ROCm SDK wheels, mortar is RX 9070 XT 16 GB - same gfx1201, different card and
  stack, so the A/B on OUR box is the decision gate either way.

### 2.2 Strata #9774 (open) - the dense-FP32 route's Qwen4 projections measured on 2x Tesla P40: +3.8% wall prefill on a 196K-token prompt, bitwise-equal, and our thresholds are placeholders waiting for exactly this - paul's parity run (PORT-idea of the measured thresholds, S)

- **What**: `STRATA_DENSE_F32=1` runs the dense projections' FP16-operand GEMMs as `cublasSgemm` on
  FP32 copies on Pascal; `dense_f32_min_t` decides which shapes take it and listed only the Flash-Next
  shapes (K 2560), so a Qwen4 q4_lite build (n_embd 2048) matched none and the switch did nothing on
  that geometry. **Theirs**: two entries added (attn_qkv/attn_q 8192x2048, attn_gate 4096x2048), each at
  the first size the tool benchmarks where the FP32 route is faster - qkv from T 2048, gate from T 4096;
  the output projections (2048x4096) measured and left out (0.86-1.00, never faster). Parity
  `gemm_f32_parity --quick` 178 sizes bitwise OK on a Tesla P40 (sm_61), CUDA 12.4, cuBLAS 12.4.5.8.
  End to end, Qwen4-35B-A3B GSQ-RCO IQ3_XXS on 2x Tesla P40, `--prefill 8192`, 196,237-token prompt:
  the first 8192-token chunks 7.02 -> 6.66 s (mean of the first eight, at nominal clocks - their second
  card throttles to 544 MHz at 94 C, disclosed), the whole prompt 172.4 -> 165.8 s (best of two runs),
  wall prefill 1,078.4 -> 1,119.4 tok/s (+3.8%). Based on `53f58154d` (v0.2.31 = current main).
- **Our state (ALREADY-HAVE, waiting on the measurement)**: the mechanism is fully in our tree and
  waiting for exactly this - `engines/qfn/src/prefill/gemm.cu:1087` `dense_f32_min_t`, the `kQwen4`
  branch at `:1088-1095` carrying the placeholders (qkv/query 8192x2048 -> 256, gate 4096x2048 -> 512,
  out 2048x4096 -> 4096, at `:1091-1093`) under the comment at `:1089-1090` "the same thresholds, not
  yet measured on a P40 - run gemm_f32_parity before turning SAGUARO_DENSE_F32 on"; the cc 60-69 gate at
  `:2015` (and `dense_f32_on` at `:1072-1080`); the parity tool
  `engines/qfn/src/prefill/gemm_f32_parity.cu` with `--qwen4` (`:9`), the P40/cuBLAS-12.4.5.8 debt and
  the Qwen4 "not yet measured on a P40" set at `:4-7`, and the experimental-CUDA-12-engine exit note at
  `:12-13`. The switch is `SAGUARO_DENSE_F32` (their `STRATA_DENSE_F32`), gated cc 60-69 - paul's P40 is
  the only fleet card in it - and on sm_61 it is already a default
  (`engines/qfn/src/core/nv_defaults.cpp:85`). Their measured crossovers (T 2048 / 4096) sit ABOVE our
  placeholders (256 / 512): the placeholders are Flash-Next's, not Qwen4's on a P40.
- **The switch**: `SAGUARO_DENSE_F32=1`, cc 60-69 only (paul); no other fleet card takes the route. The
  owed change is not a port but the measurement: run our parity tool on paul to put real Qwen4 t_min
  values in the `kQwen4` branch (their t_min is claimed for cuBLAS 12.4.5.8 on a P40 only - "whether the
  two calls agree bitwise is a property of the cuBLAS build").
- **Card test owed**: paul (Tesla P40, sm_61) - `gemm_f32_parity --qwen4` on OUR cuBLAS build to
  measure/confirm the Qwen4 thresholds before any default or placeholder change; if the thresholds move,
  a whole-prompt A/B on the 196K shape to confirm the +3.8% holds on our stack. CPU-only until then.

### 2.3 Strata #9770 (open) - HIP Qwen4 Ultra cold prefill on RX 7900 XT: 5K-token first-token 3.96 -> 3.61 s, 36K retrieval 22.88 -> 19.44 s, hashes matched - DESIGN REFERENCE for mortar's cold-prefill line; opt-in, no default changed (watch)

- **What**: cold Ultra prompts on a discrete RX 7900 XT (gfx1100) still spend most of the wait in
  prefill even with the model and MTP loaded. The patch keeps prepared activations and staged expert
  weights around for reuse, coalesces packed writeback, fuses the MoE activation/split before the down
  projection, and lets MTP prefill reuse the grouped matrix-core path instead of the scalar fallback.
  **Theirs** (commit `37fd328` on upstream `53f5815`, opt-in, no default changed, #8376 overlaps on
  matrix-core/fusion for an integrated GPU): 5,016 uncached tokens 3.961 -> 3.610 s median to first
  token (control recheck 3.969); a 36,037-token retrieval 22.882 -> 19.439 s, visible answer 23.258 ->
  19.817 s; all seven answer+reasoning hashes matched both controls, MTP accepted counts matched; short
  decode 148.2 -> 143.2 t/s in a single sample per arm (slower, disclosed; general decode not tested).
  Ultra, MTP, high reasoning, 128K context and int8 KV stayed enabled.
- **Our state (DESIGN REFERENCE)**: our Qwen4 prompt attention already ships the matrix-core technique
  and the gate shape - HIP WMMA prompt attention default-on for gfx12 (`qsa_prompt_attn.cu`,
  `qsa_prompt_attn_qwen4.cu`, `prefill/prefill.cpp`, `core/mtp.cpp`; `arch_defaults.cpp:117`
  SAGUARO_HIP_WMMA=1). Their draft is the discrete-gfx1100 implementation and evidence beside #8376's
  integrated one; our gfx12 path is the same family already measured and shipped (the non-bitwise
  precedent: KL 0.0003/0.0014 on an R9700). No fleet card is gfx1100, so nothing ports as-is.
- **The switch**: none to flip - their paths are opt-in and unmerged ("not ready to merge until the
  relevant checks pass"). The carry is the technique, for mortar's cold-prefill line if/when a discrete
  RDNA3 card or the integrated-GPU overlap (#8376) is in scope.
- **Card test owed**: nothing today (no gfx1100 card, opt-in unmerged). If it merges or is ported, a
  mortar cold-prefill A/B (the same reuse/coalesce/fuse shapes on gfx1201) is the decision gate.

### 2.4 Strata #6176 (open) - q4u32, the 4-bit KV cache with a least-squares-fitted step, as the RDNA4 default above 8K: prompt rate level with int8 and +17-19% more resident expert slots on an RX 9060 XT (gfx1200), at a named long-context quality cost (watch - our --kv already names the #21 lineage)

- **What**: above 8K context the engine keeps KV at 8 bit; on RDNA4 that memory is worth more in the
  expert cache, and Strata's 4-bit mode (`q4_0`, #21) gives up accuracy it need not - the block step
  comes from the block maximum, a poor scale after the Hadamard rotation (values roughly Gaussian).
  **Theirs**: `q4u32` - the same uniform 4-bit grid after the same rotation, but the block step
  LEAST-SQUARES FITTED instead of taken from the maximum (4.5 bit per cell, one step per 32 values, no
  codebook, no zero point, no calibration) - as the default on gfx12 above 8K where the matrix-core
  prompt attention is on. Measured on one card (RX 9060 XT 16 GB, gfx1200, Windows, ROCm 7.2): at 32K
  the prompt rate is level with int8 (664.5 vs 669.0 tok/s); at 106K the same (737.5 vs 743.4) with the
  cache sized automatically 3608 vs 3079 expert slots (+17.2%; 54.5% of int8's bytes/cell -> +18.7%
  slots at 32K); without the matrix-core prompt path the format is 2.5x slower (265 vs 655 tok/s) - the
  path is the precondition, not an optimization. The named cost: mean KL 0.06949 vs int8's 0.06238,
  paired +0.00530, t +3.44, top-1 98.31% vs 98.49% at 131,060 positions (at 4K +0.00052, unresolvable).
  3612 terminal tests passed; scope proposed in #6175.
- **Our state (the lineage is ours; the fitted step is not)**: our KV ladder names the formats at
  `engines/qfn/src/program/generate.cpp:1180-1184` (fp16|int8 above 8K, `q4_0` = "4-bit K/V after a
  Hadamard rotation (PR #21)", the k8v4 hybrid) - the #21 lineage with the deterministic group maximum
  (`engines/qfn/src/kernels/cuda/kv_q4.cu:1-2`), not the fitted step; zero `q4u32` hits in the tree.
  Our gfx12 matrix-core prompt path is already default-on (`arch_defaults.cpp:117`), the same
  precondition their default requires.
- **The switch**: none to flip - their default is a proposed scope change (#6175), unmerged, on a card
  family (gfx1200) whose numbers are not gfx1201's. The carry is the measured trade (fitted step buys
  ~+17-19% expert slots at a named +0.005 KL) for any future 4-bit-KV decision on mortar.
- **Card test owed**: nothing today (unmerged, a scope proposal, gfx1200 numbers). If scoped, a mortar
  (gfx1201) re-measure of the fitted-step format against our q4_0 at 32K/106K is the decision gate.

### 2.5 Strata #9748 (open) - batch DFlash2 projections and GDN commits across slots: 3-way served throughput 395 -> 462 tok/s (+17%), agent-shaped, on an RTX 4090 D (sm_89) - DESIGN REFERENCE for the batch arm of §2.1; opt-in, CPU-validated only (watch)

- **What**: when multiple slots draft at once they scan the same DFlash2 head and trunk weights and
  submit separate GDN state updates; this batches the shared vocabulary head across compatible slots and
  the causal Q8 trunk across three eligible slots, and batches the GDN history/recurrent-state commits
  across independent slots and layers. **Theirs** (opt-in `STRATA_AD102_SHARED_HEAD` /
  `STRATA_AD102_TRUNK` / `STRATA_AD102_GDN_COMMIT`): RTX 4090 D (sm_89, 24 GiB, 114 SMs, 425 W), CUDA
  13.2, Qwen4-35B-A3B q4_lite, three concurrent HTTP requests x 160 output tokens, DFlash2 6 rows /
  0.35 cutoff, 65,536 int8 KV/slot: three-way throughput 395.23 -> 461.80 tok/s (group medians; pairs
  395.78->462.02, 395.23->461.80, 393.54->453.87), trunk+GDN alone +1.60% (456.29->463.58); CUPTI
  kernel-time sums - shared head 148 -> 50 launches (67.77 -> 22.85 ms), GDN commit 8,849 -> 50
  (39.77 -> 19.69 ms); parity 77,475,840 draft logits + 312 selected IDs byte-matched across 52 windows,
  107,025,920 target logits matched across 55. Rebased branch CPU-validated only (207 ctest passed, 5
  skipped); "GPU performance and parity on this rebased branch remain unmeasured."
- **Our state (DESIGN REFERENCE)**: our batch line is MTP, not DFlash2 (`SAGUARO_MTP_DRAFT_PASSES`,
  `generate.cpp:7226`, default off; the pass runner at `:12462-12487`), and served DFlash2 is refused
  (`generate.cpp:7272`). So the cross-slot batching class is the design for §2.1's batch arm (serve-mode
  DFlash2) if/when it is built - the shared-head/trunk/GDN-commit batching is the shape to carry.
- **The switch**: none to flip - opt-in, unmerged, and the rebased branch has no GPU numbers. The carry
  is the batching design + the parity methodology for the served-DFlash2 work.
- **Card test owed**: nothing standalone (sm_89 card, CPU-validated branch). It composes with §2.1's
  mortar CLI A/B only if the serve-mode DFlash2 engineering half lands.

### 2.6 Runners-up (one line each; below the top 5)

- **Strata #8806** (tap auto-select, +112.6/+113.2% struct decode on sm_120/sm_89) - the block-input
  tap mechanism is ALREADY-HAVE (§2.1's `generate.cpp:29419`/`:29791`); their auto-select is a tuning
  layer on it, no action.
- **Strata #9769** (gfx1100 hipBLASLt table) - data opt-in for a card family we do not have; watch.
- **Strata #9747** (AD102) - sm_89, no body/numbers; NA hardware.
- **Strata #9752** (Volta sm_70 + S2_K TC dispatch) - no Volta in the fleet; our Pascal/Turing paths
  are our own; idea note.
- **Strata #9776** (Draft EP2xPP2 2x2 hybrid) - no box for it; design note.
- **Basalt #2655** (PLE anchor prefetch) - flat: host verify 2.205 -> 1.443 ms/window but warm decode
  87.76 vs 87.67 tok/s, "no overall speedup"; watch note.
- **Maya #1724** (clean-room CPU DFlash2 drafter) - idea only (the plan's Maya licence rule).
- **PolyStrata #737** (`FLUSH_CACHE` + `POST /v1/cache/flush`) - ops idea, the twin of 1213b §2.6's
  #2576 (`POST /v1/cache/clear`); no clear/flush endpoint in our serve.
- **PolyStrata #725** (metal indexed GEMV) - M2 Max design note; our Metal path is its own.

## 3. The rest, one line each, ranked by gain vs cost

258 distinct PR numbers updated in the window across the four repos; 91 are number-matched into the six
recovered reports' 584 (status notes, §3.6 - not re-classifications, the 1213b rule) and 167 are
unmatched and triaged here. §1, §2, §2.6 and §3.1 took 33 of them; the NA groups (§3.2-§3.5) carry the
other 134. Ranked by measured gain on our fleet x confidence / cost.

### 3.1 The ranked remainder

Rows 1-2 are matched-number status notes carried here because they carry gain content (§0's rule; they
are also §3.6 notes). Row 7 cross-references the §3.3 NA group (those 9 PRs are counted there). The rest
are unmatched, ranked.

1. **basalt #2261** (matched - status note; up-basalt-1213 row 32 WATCH) - DFlash2 block drafter on
   2-GPU layer splits. The in-window update is the rebase onto main (`8a71034bc1`) with the identity
   suite re-verified at the new head (greedy/GPU/batch IDENTICAL; `--diag-batch-check` 224 windows 0
   differ); the ABBA numbers stand as measured at the PR's heads (`055e5ea9b` vs `d52c2f210`). 2-GPU
   split batched decode 2,628.91 -> 4,235.94 tok/s (+61.13% vs split, +26.89% vs 1-GPU) on 2x RTX PRO
   6000 Blackwell (sm_120); solo prefill +29-37% (pp16384 +36.96%, pp65536 +29.41%). 33 files. The
   design for split+DFlash2 - take it only if §2.1's engineering half lands and a split box is wanted;
   no fleet box is a 2-GPU Blackwell split.
2. **Strata #9141** (matched - status note; covered by the 1211/1209 surveys per strata-1213's skip
   list) - the consolidated CUDA Tier-1/Tier-2 stack. The in-window update is the follow-up validation
   merged at `a498c31e6` (13 groups, 34 non-merge commits, validated against `68d642db5` = current
   main); the six-axis and 1M tables are historical (`304d87ef8` vs `7db50583b`) and "were not rerun on
   a498c31e6". The standing mangonel watch is their own Turing line: builds and serves with zero
   regression (verified on 3x RTX 2080 Ti), and the arch-agnostic VRAM switches
   (`STRATA_NATIVE_DENSE_ARENA` / `STRATA_CUDA_STACK_BYTES` / `STRATA_EVICT_VRAM_PAGE_CACHE` /
   `STRATA_SLOT_KV_ELASTIC`) apply on sm_75, with a dedicated sm_75 kernel-tuning PR planned as a
   follow-up. Watch; no action (the T4 lane is already on the standing queue).
3. **Strata #9762** (`--sgf` bounded-KV) - constant 30.35 MiB KV, decode holds 82.47 tok/s at 128K vs
   70.59 full int8 (+16.8%), RULER 30/30 to 128K, on 2x V100-SXM2-32GB (sm_70); single-slot
   non-speculative only, drafter disabled beside it; arXiv 2612.17084. A bounded-KV datapoint for the
   long-context line; no V100 in the fleet, watch.
4. **Strata #9743** (prefill-yield fairness) - title-read only; no body numbers; watch.
5. **Strata #9663** (metal bounded watchdog for batched prompt chunk, refs #9574) - title-read only;
   Metal, watch.
6. **basalt #2644** (a grammar literal - the closing parameter tag - in Qwen raw parameter values, refs
   #2031) - our grammar surface is the Python one (§1.5); no verified twin without a read - watch, not
   a new CHECK.
7. **basalt #2646-#2654** (the qwen4exp prefill/kernel cluster, 9 PRs; detailed in §3.3) -
   TMA/warpgroup/ldsm4/moe_fp4/thin-BF16/AVX-512 NVFP4: sm_80+/AVX-512/NVFP4 are all off-fleet; #2654
   is the §1.8 family. NA hardware/ISA; design-reference read before any qwen4exp-adjacent build.
8. **basalt #2461** (expert-cache profile/file-source hardening) + **#2624** (share one loaded engine
   across context aliases) - serve/engine hardening; our expert tier and session handling are its own -
   watch.
9. **Strata #394** (AVX1 without AVX2) - closed unmerged; the hosts are AVX-only, so the note is
   NA-by-ISA and recorded for completeness.
10. **Strata #9676** (`/metrics` pcie_frac) - observability idea beside our engine-facts fold.
11. **Strata #6458** (`STRATA_FILL_STAGED` pinned copy) - a pinned-copy micro-opt; watch.
12. **Maya #1600** (100k BF16 prefill 2,408-2,412 tok/s + post-100k decode 30.8-31.1 tok/s on 2x3060+
    2x5060 split) - idea only (the Maya licence rule); a datapoint for the split line at most.

### 3.2 Strata - the unmatched remainder by class (42)

- **App layer / product (24)**: #7975 #8597 #8866 #8952 #9014 #9246 #9327 #9343 #9353 #9362 #9376
  #9384 #9407 #9630 #9652 #9742 #9754 #9755 #9757 #9763 #9765 #9771 #9772 #9775 - the host GUI, the
  TUI, docs, packaging; no engine surface, NA for the fleet.
- **q36 roadmap-only (5)**: #5466 #5467 #5595 #6902 #9324 - Qwen3.6 is roadmap-only (ROADMAP-q36.md,
  refused at `generate.cpp:4306-4310`); #5467's mma.m16n8k16 is the CUDA-side sibling of 1213b §2.4's
  #9725 (the q36 flash-attention kernel). No q36 engine here; nothing to port.
- **Windows / Intel (1)**: #2429 (IGCL) - no Windows/Intel host; NA.
- **Benchmarks (3)**: #9745 #9756 #9768 - data points on cards we do not serve; no fleet card.
- **Vision / product (2)**: #9739 (8 GiB streaming), #9266 (.strata picture reader) - product surface;
  our vision path is image-side and single-card.
- **Env / tooling (3)**: #9760 #6950 #9746 - build/env tooling; NA.
- **Misc engine (4)**: #5044 #8416 #9753 #9325 - engine-adjacent but no measured fleet gain; watch
  tier at most.

### 3.3 Basalt - the unmatched remainder by class (76)

- **qwen4exp prefill/kernel cluster (9)**: #2646-#2654 - see §3.1 row 7 (sm_80+/AVX-512/NVFP4,
  off-fleet); design-reference read before any adjacent build.
- **Convert tooling (7)**: #2256 #2364 #2367 #2458 #2518 #2539 #2615 - the quant/convert toolchain for
  their formats (NVFP4/EXL3/MXFP8 are not ours); NA.
- **Serve merged-small (11)**: #1121 #2428 #2626 #2548 #2577 #2587 #2558 #2563 #2642 #2643 #2311 -
  small serve fixes already merged upstream; our serve is its own lineage (the R5 series 1213b §2.2 was
  the ported family); no owed twin without a read.
- **Serve open (24)**: #878 #1111 #1859 #1944 #2186 #2208 #2381 #2390 #2436 #2449 #2455 #2483 #2484
  #2497 #2586 #2593 #2605 #2606 #2608 #2629 #2634 #2639 #2663 #2667 - open serve PRs; the engine-
  relevant ones are in §2/§3.1, the rest are API-surface/product; watch tier.
- **#2660 (DOES-NOT-APPLY, verified)**: a busy-spin on a refused connection - our `watch_client`
  (`serve/server.py:8923-8947`) sleeps and selects (`cancel.wait(every)` 0.5 s + a non-blocking
  `select` + `MSG_PEEK`), no busy-spin; nothing to fix.
- **Tests / CI / build / docs (11)**: #2457 #2459 #2432 #2472 #2623 #2625 #2627 #2490 #2493 #2525
  #2617 - their test/CI surface; NA.
- **CPU (1)**: #2460 (AVX-VNNI NVFP4) - the hosts are AVX-only and NVFP4 is not our format; NA-by-ISA.
- **Community bench (12)**: #2616 #2630 #2631 #2645 #2657 #2659 #2661 #2662 #2664 #2665 #2666 #2669 -
  community run rows on cards we do not serve; no run row is a fleet card; data at most.

### 3.4 Project Maya - the unmatched remainder (6)

- #1593 #1715 #1718 #1721 #1725 #1727 - idea-only (the plan's Maya licence rule); their engine and the
  GLM/hy4 RDNA waves are not portable code here. (#1600 is §3.1 row 12, #1724 is §2.6.) The window's
  only Maya branch push is `badges` (NA); no new tags, main unmoved at `58ad9406b0` (= v1.2.16).

### 3.5 PolyStrata - the unmatched remainder (10)

- #523 #721 #722 #723 #724 #729 #732 #733 #735 #736 - #735 (fused HC up, +2.3-7.5% prompt reads) is
  CUDA sm_80+ only, so no fleet card takes it; #729 is the sibling of §1.10's silent-Q8-plane lesson
  (size the backup to the dtype allocated). The rest are product/Metal/Windows surface; NA or watch.

### 3.6 The 91 matched numbers - status notes, not re-classifications (the 1213b rule)

A PR updated in the window whose number is among the six recovered reports' 584 is a status note unless
it carries new numbers or a new fix. Eight of the 91 carry in-window fixes worth naming; the rest are
discussion-only updates inside already-classified series:

- **Re-triaged on in-window fixes (8)**: Strata #9668 (§1.2); basalt #2373 (§1.4 ALREADY-HAVE), #2305
  (§1.5 ALREADY-HAVE), #2612 (§1.7 DOES-NOT-APPLY), #2470 (§1.13 CHECK-idea), #2217 (§1.14
  DOES-NOT-APPLY), #2448 (§1.15 note); PolyStrata #691 (§1.9 DOES-NOT-APPLY).
- **The W1 merges** are the v0.2.31 tag (§4) - app-layer only, nothing to port.
- **The HIP split cluster** #9489/#9517/#9583 (with #9016 the parent): the in-window update carries the
  12-13 isolated screens (ledger T-2463/T-2464, RX 7900 XT) - **no measurable effect, below the bars**
  for all three screened switches; watch only, no port.
- **Strata #9443** (+0-12%, 0-ULP, RTX 3060 Ti sm_86): CUDA sm_80+ only - NA hardware.
- **Strata #9505** (dense MMQ lossy): a disqualifier until measured; watch.
- **Strata #9736**: updated in-window inside a classified series; no new numbers; status note.
- **Maya's four matched** (#941 #1673 #1687 #1722): prior NA verdicts stand (#1722 is the dual-
  Blackwell NA of maya-poly-1213); no re-classification.
- **basalt in-window merges** #2441/#2377/#2607/#2369/#2611/#2165/#2264 and #2544 (still open): the
  §2.5/§2.6/§3.3 families; no owed twin without a read.
- **The §0 skip rows** (#4411 and the ports 1.3.9 already carries) are unmoved; not re-swept.

## 4. Release tags (the plan's line: compare tag code, not only PR titles)

- **Strata**: one new tag, **v0.2.31** = `68d642db54..53f58154dc`, 46 commits, the release commit
  `7275c58d60` ("Release 0.2.31 (Control 0.1.80)"), pushed 2026-12-14T10:37Z. The tag code compared:
  the 109-file diff is app-layer in substance - the `app/host` GUI (TypeScript/React), the `terminal/`
  CLI + `strata_control` + `serve` Python and tests, `docs/`, `tools/packaging/` - with
  `engine/CMakeLists.txt` the ONLY engine-tree file and no engine source file in the list. The commit
  messages are Qwen4 download sources/pace (ModelScope beside Hugging Face, a 10 MiB/s cap), setup/v3-
  update ordering, GUI/TUI fixes, a parallel ranged downloader - nothing to port. v0.2.30 = `68d642db54`
  is unchanged (the window's opening tip).
- **Project Maya**: no new tag. Main is unmoved at `58ad9406b0` (= v1.2.16); the window's only branch
  push is `badges` (NA).
- **PolyStrata**: no new tag. Main `88dcc0ab18..c0c115348f` (20 commits, 7 merges) is unreleased;
  v0.2.20-poly.14 = `88dcc0ab18` remains the tip and the last tag.
- **Basalt**: no new release. v0.7.3 = `fc721dec25` remains the latest (its code is covered by
  basalt-1213); main `819386a1da..b644b76368` (68 commits, 50 merges) is unreleased.

## 5. The standing queue is unchanged

Nothing in this window displaces shortlist-138's top 10 or its §3 list, or up-forks-1213's top 8: the
basalt #2392/#2439 ports and the Maya race (`ac58f5ce41`) keep their standing; the watch-stream
structural fix (shortlist §1 item 1) is untouched, and §1.2's park-gate/restore shapes fold into its
audit. §2.1 (DFlash2) joins the queue only if the mortar CLI A/B says so; §2.2's owed measurement
(paul's parity run) is cheap enough to run regardless. The #9539 validation-research cross-reference
(1213b §2.6) is unchanged.

## 6. Tests run and their results

**None run, none owed** - the plan is read + rank only, names no test module, and no code changed (§7).
Everything above was verified CPU-only inside the worktree: `gh api` reads (the per-repo PR lists
filtered to the window, the main-commit ranges, tags + releases, the branch lists, the 62 PR bodies and
the load-bearing diffs), git reads of this repo (the six prior reports recovered from history), and
greps/reads of our tree at HEAD `6741fa171e` behind every file:line claim. No GPU of any kind: no
CUDA/HIP test binary, no engine, no nvidia-smi; nothing outside the worktree read, listed or written; no
sub-agents; no questions asked; relative paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`,
no `git add -A`; scratch files under `scratch/`.

**The manager's GPU list from this window** (the standing shortlist-138 §2 card batch is unchanged and
not repeated here):

1. **mortar (RX 9070 XT, gfx1201)**: the §2.1 DFlash2 CLI A/B - `SAGUARO_DF2_QWEN4=1 --draft dflash2
   --draft-model <RadixArk pack>` vs the served MTP default on short/21K/95K prompts, greedy, one fresh
   engine per arm, the greedy-identity gate (one 300-token answer byte-identical across arms); the
   served arm is owed only after the serve-mode DFlash2 engineering half lands (`--serve` refuses
   DFlash2 today).
2. **paul (Tesla P40, sm_61)**: the §2.2 `gemm_f32_parity --qwen4` run on our cuBLAS build to measure
   the Qwen4 dense-FP32 thresholds; a whole-prompt A/B on the 196K shape only if the thresholds move.
3. **Conditional**: a mortar cold-prefill A/B if §2.3 (#9770) merges or is ported; a mortar fitted-step
   re-measure if §2.4 (#6176) is scoped; a mangonel (T4, sm_75) arm if a §3.1 row-2 (#9141) sm_75 slice
   is selected.

## 7. What changed, files, commit

- **One file written**: this report (`REPORT-up-sweep-1214.md`), force-added past the shared
  `info/exclude` that names it (queried through `git check-ignore`, the house way - cf. `71f05ad696`,
  which committed REPORT-up-sweep-1213b.md the same way). No code changed, no build file, no generated
  file (`serve/qfn_engine.py` untouched - the source+generator rule is moot), no NOTICE/CHANGELOG line
  owed (nothing user-visible ships; the house precedent: the surveys' ALREADY-HAVE/NA verdicts carry no
  CHANGELOG).
- **Scratch (untracked, gitignored at .gitignore:22)**: `scratch/up-sweep-1214/` - the six recovered
  reports, the five PR lists + the new-number diff, the three main-commit JSONs, the v0.2.31 file list,
  and `bodies/` (the 62 PR bodies read). PLAN-up-sweep-1214.md stays uncommitted (excluded).
- **Commit**: this report alone, named path, no attribution trailers (no Co-Authored-By / Claude-Session
  / Assisted-by lines).

## 8. Open questions (the manager's)

1. **§2.1 serve-mode DFlash2** (the engineering half): the CLI A/B can run today, but the served path -
   Ken's actual workload - refuses DFlash2 on every architecture. Does the manager want the serve-mode
   enablement scoped (the tap/verify wiring under the server loop), or is the CLI measurement enough to
   decide first?
2. **basalt #2628 audit** (§1.1, ~1 CPU-hour): does our OutputParser ship a token-cap-cut tool call as
   answer text? The reading says the class is ours; the corpus run decides port vs ALREADY-HAVE.
3. **§2.2 threshold correction**: our Qwen4 dense-FP32 placeholders (256/512) sit below their measured
   crossovers (2048/4096). Run paul's parity measurement and correct the placeholders, or leave them
   (the route is default-on for sm_61 but the placeholders are only mildly aggressive)?
4. **§3.1 row 2 (#9141) sm_75 slice**: their dedicated sm_75 kernel-tuning PR is planned. Does the
   manager want a mangonel (T4) arm scoped now, or held until their PR lands?
5. **§2.4 (#6176) quality-vs-VRAM trade**: the fitted-step 4-bit KV buys ~+17-19% expert slots at a
   named +0.005 KL. Is that trade worth a mortar re-measure, or is the quality cost a disqualifier for
   the agent workload?
6. **The standing base** (unchanged): citations are at this worktree's `6741fa171e` (Saguaro 1.3.9);
   the remote q1-rel line is ahead. Nothing in this window's findings depends on the delta (the known
   line shifts only), but the merge-target question stands.

- Process: relative paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`, no `git add -A`;
  scratch files under `scratch/`; no attribution trailers; PLAN left uncommitted; no paths outside the
  worktree read, listed or written (the plan's /data skip paths recovered from git history instead -
  the review's INFO-1); no GPU touched - the card list is §6's; no sub-agents; no questions asked
  mid-run.