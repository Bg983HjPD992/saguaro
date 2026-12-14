# REVIEW-RESULT - port-metrics-running

**Verdict: MERGE-WITH-NITS**

## Scope

`git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` = one commit (a0298e4000), one file:
REPORT-port-metrics-running.md (+147; verified with `git diff --stat` and `git show --stat`). No code,
no build file, no generated file, no NOTICE.md, no tests. The report's verdict is DOES-NOT-APPLY /
ALREADY-HAVE for Basalt #2609 - the plan's only scope item (PLAN-port-metrics-running.md:3-8) - so
this review is of the verdict and its evidence, not of code.

## The verdict holds (every cited file:line re-checked independently at this base)

- /metrics carries the asked running requests: serve/server.py:6502-6504 (metrics() docstring),
  :6548 (`live["queued"]`, `live["active"]`, "(answering at once: --parallel)"), :6514-6515 (active,
  writing), :6509 + :6563 (reading_n), :6564 (chats), :6581-6582 (conversations /
  conversation_sessions); `self.active` serve/server.py:4165; `_chats_list` serve/server.py:5933-5977
  (docstring :5934-5937: "one row per request queued or with the engine ... ids stable for the
  request's life").
- The same payload carries the slots: serve/server.py:6443 (`slots = max(multi, batch, 1)`),
  :6483-6485 (`context.capacity.slots`), docstring :6418-6419 (QFN's `--batch 8`, MiniMax's
  `--parallel 2`).
- The Now-card join: serve/web/monitor.js:277 (cap = m.context.capacity), :325 (card header
  `${cap.slots} slots`), :326-327 (Writing/Reading/Queued counters directly under it), :314-322/:330
  (the per-request rows).
- The "asked" reading: FairLock serve/server.py:445 ("waiters get the engine in the order they
  asked").
- Prometheus gauges: serve/server.py:6682-6683 (`llamacpp:requests_processing` / `requests_deferred`).
- Per-slot surfaces: GET /slots serve/server.py:10301-10311 (`is_processing`); `turn_fact`
  serve/server.py:3978-3987 (slot fact; hook wiring :8035); serve/turn_record.py:20/:25 (slot in
  FIELDS/_INT, schema 1); GET /metrics/turns serve/server.py:10155-10158; GET /v1/status
  serve/server.py:6753 (places), :6766 (`concurrency.serving`), :6779-6785 (`activity.in_flight`,
  `queue.waiting`/`places`).
- Pinning tests exist and assert the claimed shapes (read, not run - see checklist):
  serve/test_right_now.py:1-5/:61-95 (two chats plus a queued one, stable ids, per-chat state and
  rates); serve/test_context_panel.py:112-126 (`capacity.slots` 8 for `multi=8` and for `batch=8`,
  the docstring at :124 "the batch slots are the engine's chat slots"); serve/test_dashboard.py:2001
  (the page-logic fixture carries `context.capacity.slots: 8` through the Monitor render, :2003-2005).
- Source recovery: both cited commits exist; the restored scratch copies are byte-identical to the
  blobs (diff against `git show 71f05ad696:REPORT-up-sweep-1213b.md` and `git show
  7d97c54a98:REPORT-up-basalt-1213.md` - both clean). The item sits at up-sweep-1213b:418-419, the
  §2.6 header at :384; "our monitor is the engine-facts fold" sits at prev-basalt-1213.md:71 (row
  21, citing 1211 row 11), as the report claims. The PR body's absence is corroborated: `git log
  --all` for any 2609/PR-body file is empty.
- NOTICE.md Basalt credits exist where claimed: :57, :104-105, :136-137 (grep -n verified).

The DOES-NOT-APPLY verdict follows the plan's own rule (PLAN-port-metrics-running.md:11: "if we
already have it or it cannot apply, REPORT verdict DOES-NOT-APPLY with file:line evidence, no
code"). The idea's observability substance - the asked running requests reported beside the slots in
/metrics - is in the tree: both figures in the same /metrics payload (live.* and
context.capacity.slots) and literally adjacent on the Monitor Now card, the "engine-facts fold" the
idea was aimed beside. The report's disclosed nuance (REPORT-port-metrics-running.md:85-90: in the
JSON the two sit in two sections; a literal single-key merge would be a new field) is the only
candidate gap against a literal reading of the one-liner, and the report routes it honestly to the
manager (open questions, REPORT:129-137). The item is an idea-level runner-up (up-sweep-1213b §2.6,
"below the top 5") with no PR body in the repo, so porting a new field on that basis would be
over-porting. Verdict sound; no code is the right outcome.

## Brief checklist

- Correctness bugs: none - no code changed.
- Feature-OFF byte-identical paths: trivially satisfied - the diff adds no code path.
- Locks / nested acquire / threads / stdout interleaving: N/A - no new lock, thread or print surface.
- Generated file: serve/qfn_engine.py and engines/qfn/serve/server.py untouched (the diff is the
  report only); the source+generator rule is moot.
- Tests that really exercise the change: N/A (no change). The plan names no test module
  (PLAN-port-metrics-running.md:13: "No card time, no full test suite"), so per this run's
  constraint none were run, and the report's none-run decision (REPORT:117-121) is correct. The
  three pinning modules above are unchanged by this diff (no test file in it), so their state at the
  base carries; their assertions were verified by reading.
- Paths outside the repo / secrets: none. The report names the out-of-tree source path only to
  disclose it was NOT read (REPORT:94-96); every evidence source is in-repo git history. No
  secrets or tokens in the report (public repo URLs only).
- Commit hygiene: a0298e4000 contains exactly one file; no attribution trailers in the commit
  message; scratch/ untracked and ignored (`git status --porcelain --ignored scratch/` -> `!!
  scratch/`), per the plan's work-file rule; PLAN and REVIEW-BRIEF uncommitted (tree clean).
- GPU: nothing to build or run; no GPU use implied by the diff. Card test owed: none, agreed
  (REPORT:123-127).

## Findings

### MEDIUM

None.

### NIT

1. REPORT-port-metrics-running.md:82 - the section-7 citation "(up-sweep-1214 §3.1 item 10)" is not
   listed in the source-recovery disclosure (REPORT:92-108), which names only the two restored
   reports. The citation itself is accurate and in-repo reproducible - verified at
   186dcafef3:REPORT-up-sweep-1214.md:512 ("10. **Strata #9676** (`/metrics` pcie_frac) -
   observability idea beside our engine-facts fold.", inside §3.1 at :471) - so only the disclosure
   is incomplete, not the evidence.
2. REPORT-port-metrics-running.md:61-62 - "every turn record carries the batch slot its request was
   admitted to" overstates: schema 1 says a field the engine did not report is null, never a guess
   (serve/turn_record.py:6-7), and `turn_fact` sets the slot only when a driver passes one
   (serve/server.py:3982-3983, hook wiring :8035). The field is on every record; its value is
   populated only where the engine reports it. The section is the supplementary "narrowest reading"
   cover, not the core verdict, and the cited evidence itself shows the conditionality.

### INFO

1. The process footer's shared info/exclude line numbers (REPORT:145-147: "line 1279", "line
   1278") are not verifiable from inside this worktree - .git is a gitdir file (linked worktree), so
   the shared exclude lives in the common dir outside the worktree, which this review must not read.
   No contradiction: the force-add mechanism is proven by a0298e4000 existing with the report file.
2. up-sweep-1213b §2.6 actually spans :384 to :436 (## 3 begins at :437); the report's ":384-435"
   (REPORT:98) is one line short at the tail. Immaterial.

## Review process

No GPU of any kind (nothing built, no engine, no nvidia-smi); no tests run (the plan names no test
module and no code changed); no sub-agents; no questions asked; relative paths only, no cd, no git
stash, no git add -A; nothing outside the worktree read, listed or written (the out-of-tree path is
named only to confirm it was not read); REVIEW-RESULT.md the only file written and committed
(named-path, force-added past the shared info/exclude if the ignore rule names it, the house way);
no attribution trailers.