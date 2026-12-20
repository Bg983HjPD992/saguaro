# REVIEW-RESULT-mortar-2k-read-gap

VERDICT: FIX-FIRST

The diff `5d6c5fccc..HEAD` is one commit (f3eabf277) adding REPORT-mortar-2k-read-gap.md only - no code, config,
test or generated file changed. The report's substantive claims all check out against the tree (verified below),
but the plan's item 2 - the card timing on mortar - was deferred to the manager. Per the review brief's plan
conformance rule, a required item deferred by the coder is FIX-FIRST whatever the reason; and since the ground is
a manager action (a GPU test this run may not use), ./BLOCKED.md is written alongside this file.

## Findings

### Major

1. **PLAN item 2 is deferred, not done** (PLAN-mortar-2k-read-gap.md:8-9; REPORT §5). The plan requires, on the
   card: "time 2K reads 10x per arm, report the per-read fixed cost (ms) and which item it is." The coder
   delegated it ("Step 2 needs a GPU, which this run may not use", REPORT:9-10, §5). The deferral is honest and
   matches this run's no-GPU constraint, but the brief is binding: a required item deferred is FIX-FIRST, never
   MERGE / MERGE-WITH-NITS. The ground is a manager action, so BLOCKED.md names it; the manager's card session
   (REPORT §5 has the exact commands, protocol and figures to collect) closes it.

### Nits (non-blocking; the fix branch may take or leave them)

2. REPORT:27 cites the `GEN` refusal at `engines/qfn/src/program/generate.cpp:25173`; the refusal block is at
   generate.cpp:25168-25177 and the `if (max_new > 1)` is at 25172. Within a line or two - correct in substance.
3. REPORT:24 cites the read call at `tools/maya_bench.py:965`; `d, tk = s.gen(slices[k], 1)` is at
   tools/maya_bench.py:965 in the current tree - exact. (Listed for the record; no action.)

### Verified (the report's claims, re-checked against the tree)

- The read arms take the main-context `GEN 1` path, not the batch path: `Session.gen` branches to `gen_batch`
  only `if self.batch and n_new > 1` (tools/maya_bench.py:775-776), and `run_session` reads with
  `s.gen(slices[k], 1)` (tools/maya_bench.py:965); the engine refuses only `max_new > 1` and keeps `GEN 1`
  "for the measurement tools' prompt reads" (engines/qfn/src/program/generate.cpp:25168-25177). The report's
  §1 re-aim of the suspect list is sound and is the review's main positive finding.
- `prompt_speed = (prompt - reused) / prompt_ms * 1000` (tools/maya_bench.py:132-134); `prompt_ms` is
  `Clock::now() - r0` at generate.cpp:28119 with `r0` stamped before the read at generate.cpp:25498. Confirmed.
- The §2 table's checkable rows: `rank` parse present and trivial (generate.cpp:25263-25267); `main_vram_fit`
  replaces the solo fit (generate.cpp:17096, called for the GEN 1 read at 25474); `device_sync()` count is 63 at
  HEAD vs 75 at v1.3.12 (`git show v1.3.12:... | grep -c`); `protocol_printf` is one `write(2)`
  (engines/qfn/include/strata/platform/protocol_out.hpp:109); `engine_args` in serve/server.py is byte-identical
  v1.3.12..HEAD (diffed the extracted functions - empty diff); `conv_place`/`BPLACE` are new in
  engines/qfn/include/strata/serve/admission_parse.hpp (includes at :44-46) and off the `GEN 1` path.
- §4 arithmetic re-derived: 2048/2679 -> 2048/2587 tok/s = 764.5 -> 791.6 ms (+27.1 ms); 8192/4562 ->
  8192/4534 = 1795.7 -> 1806.8 ms (+11.1 ms). The report's "~15-25 ms fixed per read, most visible at 2K" is a
  fair reading of unequal medians.
- Scope hygiene: no code changed, so behaviour with the feature off is trivially unchanged; no locks, threads or
  stdout interleaving touched; serve/qfn_engine.py (generated) untouched; no test changed or weakened; no path
  outside the worktree written (the /tmp/gpu-status mention is a quotation of the plan's own protocol for the
  manager's future session, not an action taken); no secrets; scratch/ artifacts exist and are gitignored.

## Plan conformance

| # | Plan item (PLAN-mortar-2k-read-gap.md) | Status |
|---|---|---|
| 1 | Off-card: list what 1.4 adds per read on the HIP prompt path vs v1.3.12 (diff of qfn_engine.py / server.py / generate.cpp prompt entry) | done (f3eabf277) - REPORT §1-§2; re-verified above. The report diffed the `GEN 1` per-read setup rather than the whole prompt entry, which is the right scope given §1's finding that the read arms are `GEN 1` |
| 2 | Card (mortar protocol): time 2K reads 10x per arm, report the per-read fixed cost (ms) and which item it is | missing - deferred to the manager (REPORT §5); no GPU permitted in this run; FIX-FIRST ground, named in BLOCKED.md |
| 3 | Fix if ours and cheap; else REPORT the cause with numbers; push | done (f3eabf277) on its "else REPORT" branch - no confirmed cheap regression found off-card, cause narrowed with the §4 numbers; the final "which item" answer depends on item 2. Committed; push is a manager action from this worktree |

## Rules checked

Rules checked: none touched (report-only diff; no SPEC-saguaro.md exists in this worktree to cite rule ids against).

## GPU tests left to the manager

- The mortar card session of PLAN item 2 / REPORT §5: `python3 saguaro.py --config <mortar-cfg> --bench
  --compare v1.3.12 --bench-rounds <N>` (or the `tools/gate/run.py --gate G3` form), 2K reads 10x per arm,
  collecting `RDONE`/`PP`/`DONE` per-read `read_ms`/`prompt_ms`; optionally one server/`BGEN`-path read run to
  disambiguate main-context vs batch (REPORT §5, open question 2). Under the plan's mortar protocol (CLAIM in
  /tmp/gpu-status, unload :8080 only if loaded, own copy on :8091+, ONE load).