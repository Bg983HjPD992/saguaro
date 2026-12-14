# REPORT-port-metrics-running

Task: PLAN-port-metrics-running.md - the FIRST (only, per the plan's scope note) item of the
excerpt from REPORT-up-sweep-1213b.md:418-423: **Basalt #2609** (open; report the asked running
requests beside the slots in /metrics) - "observability idea beside our engine-facts fold". The
excerpt's later lines (#2486 device-vs-sync errors, #2595 KV-formats declaration) belong to other
items and are context only. Base: saguaro/q1-int-1310a, HEAD bb4060d8ad, VERSION 1.3.10-beta.1.

## Verdict: DOES-NOT-APPLY - ALREADY-HAVE, no code changed

The item asks for one thing in /metrics: the running requests a client asked to be served,
reported beside the slots. Our /metrics already reports exactly that - the running-request
figures and the slot count in the same payload, and the Monitor's Now card is where the two are
joined beside each other on screen. Evidence, all opened at this base:

### 1. GET /metrics already carries the asked running requests

- serve/server.py:6502-6504 - `metrics()`: "GET /metrics: what the Monitor tab shows - the
  engine's facts, what it is doing, the last requests, and the hardware".
- serve/server.py:6548 - `live["active"]` ("answering at once: --parallel") and
  `live["queued"]`; `self.active` is "requests with the engine now (several: READY multi=<n>)"
  (:4165).
- serve/server.py:6549 + :6515 - `live["writing"]`: "of the active ones, those past their prompt".
- serve/server.py:6563 + :6509 - `live["reading_n"]`: the reads in flight.
- serve/server.py:6564 + :5933-5977 - `live["chats"]`: "every chat queued or with the engine: the
  'Now' rows" - one row PER REQUEST (`_chats_list`: "one row per request queued or with the
  engine, built from the per-request state (not the single shared status) - ids stable for the
  request's life"), each with its own state, progress, rates and cache cost.
- serve/server.py:6581-6582 - `live["conversations"]` / `live["conversation_sessions"]`: the
  per-conversation and per-session figures.
- The "asked" reading is the tree's own: the FIFO grants "the engine in the order they asked"
  (serve/server.py:445), so the asked running requests are precisely `live.active` / `live.chats`.

### 2. The same payload carries the slots

- serve/server.py:6443 - `slots = max(multi, batch, 1)`: the engine's chat slots (QFN's `--batch
  8`, MiniMax's `--parallel 2`, per the docstring at :6418-6419: "the engine's positions
  (max_context x its chat slots ...)").
- serve/server.py:6483-6485 - served as `context.capacity.slots` inside the same /metrics reply.

### 3. The Monitor's Now card puts them beside each other

- serve/web/monitor.js:325 - the Now card's header shows the slot count:
  `${cap.slots ? fmt(cap.slots) + " slots" : ""}` (cap = `m.context.capacity`, :277).
- serve/web/monitor.js:326-327 - directly under it the running-request counters: Writing /
  Reading / Queued.
- serve/web/monitor.js:314-322, :330 - and the per-request rows themselves.

That header-over-counters-over-rows arrangement IS "the asked running requests beside the slots"
- the idea's whole observability ask, in the engine-facts fold (the Monitor) it was aimed beside.

### 4. The Prometheus variant carries the running-request gauges too

- serve/server.py:6682 - `llamacpp:requests_processing` ("Requests running") = the active count.
- serve/server.py:6683 - `llamacpp:requests_deferred` ("Requests waiting their turn") = the queue.

### 5. The narrowest per-slot reading is covered as well

If #2609 were read as "which request runs in which slot", the tree has it too, one surface over:
- serve/server.py:10301-10311 - GET /slots: the slot table with `is_processing` per slot.
- serve/server.py:3978-3987 + serve/turn_record.py:20/:25 - every turn record carries the batch
  slot its request was admitted to (`turn_fact`'s `slot` fact, schema 1), served at GET
  /metrics/turns (serve/server.py:10155-10158).
- serve/server.py:6753, :6766, :6779-6785 - GET /v1/status: `concurrency.serving` (the places),
  `activity.in_flight`, and the FIFO's `queue.waiting`/`places`.

### 6. The shapes above are pinned by existing tests

- serve/test_right_now.py:1-5, :61-95 - /metrics' live.chats: two chats plus a queued one, stable
  ids, per-chat state and rates.
- serve/test_context_panel.py:112-126 - `capacity.slots`: 8 for `multi=8` and for `batch=8`
  ("the batch slots are the engine's chat slots").
- serve/test_dashboard.py:2001 - the page-logic fixture carries `context.capacity.slots: 8`
  through the Monitor render.

### 7. The item's own framing

"Beside our engine-facts fold" traces to the basalt-1213 survey's row 21: "our monitor is the
engine-facts fold" (scratch/prev-basalt-1213.md:71, citing 1211 row 11) - i.e. the idea's home
is our Monitor//metrics, which is exactly where both figures already live. The sweep itself
ranked #2609 a runner-up idea (up-sweep-1213b §2.6 "below the top 5", :384/:418-419), and its
sibling observability idea Strata #9676 (/metrics pcie_frac) was left idea-only the same way
(up-sweep-1214 §3.1 item 10).

One honest nuance, disclosed: in the /metrics JSON the running-request figures (live.*) and the
slot count (context.capacity.slots) sit in two sections rather than in one key beside the other;
the Monitor's Now card is where they are joined on screen. A literal single-key merge would be a
new field - but the plan's rule is to verdict on whether the tree already has the item, and the
item's observability substance (the asked running requests reported beside the slots in /metrics)
is present in shape, sections 1-3. No code.

## Source recovery disclosure

The plan's cited source (/data/llm/saguaro-q1-up-sweep-1213b/REPORT-up-sweep-1213b.md) is outside
this worktree and was NOT read from that path. It was recovered from this repo's own git history
the way prior port runs did the same (ba85bb086c): `git show
71f05ad696:REPORT-up-sweep-1213b.md` into scratch/ (gitignored, uncommitted), and the full
section for this item read there (§2.6 runners-up, :384-435; the item at :418-419). The prior
basalt survey was recovered the same way (`git show 7d97c54a98:REPORT-up-basalt-1213.md` ->
scratch/prev-basalt-1213.md) for the "engine-facts fold" phrase's origin.

The PR body of basalt #2609 itself is NOT in this worktree or its git history (the sweeps'
fetched bodies lived under their gitignored scratch/ dirs; `git log --all` for any body file is
empty), so the verdict traces the item from the sweep's one-line description - the same basis the
sweep itself ranked it on. The observability substance described ("report the asked running
requests beside the slots in /metrics") is present in the tree regardless of the PR's exact diff
shape; if the manager ever wants a verdict against the literal diff, the body would need a fetch
(gh api), and the two-section nuance above is the only place our shape could differ from theirs.

## Files changed

None. This report is the only file written and committed. No code, no build file, no generated
file; serve/qfn_engine.py and engines/qfn/serve/server.py untouched (the generator rule moot).
NOTICE.md unchanged: nothing ported, and NOTICE.md already carries the Basalt credits
(:57, :104-105, :136-137), so the plan's credit clause is satisfied and vacuous.

## Tests run

NONE - no code changed, and the plan names no test module. The verdict rests on the greps and
file:line reads listed above, all opened at this base, and on the existing tests that pin the
shapes (section 6) - none of which needed running to evidence an unchanged tree.

## Card test owed

NONE - nothing built or changed, no switch to grade (the port-ssd-writer-park / audit-hip-rdna3
precedent). No GPU of any kind touched this run: no CUDA/HIP binary built or run, no engine, no
nvidia-smi. GPU tests left to the manager: none.

## Open questions

1. Basalt #2609 is open upstream (per the sweep's window state). If its diff ever lands a shape
   our tree genuinely lacks - the only candidate is the literal single-key merge of the running
   count beside the slots inside one /metrics section - it becomes a small additive observability
   port; until then the ALREADY-HAVE holds.
2. The verdict rests on the sweep's one-line description (the PR body is unavailable in this
   worktree - disclosed above). A manager who wants body-level certainty can fetch it; nothing
   else in this run depends on it.

## Process footer

No GPU of any kind (no CUDA/HIP binary, no engine, no nvidia-smi); no sub-agents; no questions
asked; relative paths only, no cd, no git stash, no git add -A; nothing outside the worktree read,
listed or written (the out-of-tree source path is named only to disclose it was not read);
scratch/ (the two recovered reports) stays uncommitted per the plan's work-file rule; this report
committed named-path with -f past the shared info/exclude that names it (line 1279), the house
way; PLAN-port-metrics-running.md left uncommitted per house convention (excluded at line 1278);
no attribution trailers.