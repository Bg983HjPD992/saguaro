VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT: saguaro/q1-mac-mu-fixes + saguaro/q1-mac-mu5-samplers

Independent review of the Mac's MU-1/MU-2/metrics fixes before integration (read-only; no code changed).
Reviewed: 17 commits over d9b0d8a21 (int-14l) - 15 on saguaro/q1-mac-mu-fixes (tip e4653bd96) and 2 on
saguaro/q1-mac-mu5-samplers (tip 99626f4f6). The branch touches no .cu/.cuh and no serve/ file.

Rules checked: none touched (read-only review; no code changed and no SPEC rule in scope -
plans/arch-next/SPEC-saguaro.md is not in this worktree).

No correctness or locking defect found. Every check below passes; the nits are cosmetic/observability
(items N1-N7) plus the one procedural merge-time action (item N5). Nothing requires a code change before
the merge, but the merged tree should get the manager's full qfn CUDA/HIP build and the Mac's Metal
tests + live scenarios after the merge (the list is in REPORT-mac-mu-fixes-review.md).

## 1. Shared code the CUDA/HIP builds also compile - PASS

Files the branch changes that a Linux build also sees: runtime/mem (ledger.hpp, pressure.hpp,
mac_pressure.hpp, unified_drain.hpp, mem_worker.hpp, platform/mac/*, platform_use.cpp),
runtime/platform/src/lock.cpp, the qfn engine's host sources (generate.cpp, conversation_memory.cpp,
expert_source.cpp, host_telemetry.cpp, load_plan.hpp) and the CMake include paths.

- **No behaviour change on Linux, verified per file.** Every changed Linux arm is untouched; the macOS
  arms move onto runtime/mem/platform/mac/mac_memory.hpp, whose functions answer false/0/-1 off macOS
  (header-only, `__APPLE__`-guarded, cross-platform sources include it unguarded by design). The
  PressureMonitor's Mac beat runs only when a Mac sampler is injected (`samplers_.mac`, pressure.hpp:493)
  - nothing on Linux injects one. UnifiedGiveDrain is instantiated only under SAGUARO_GPU_METAL
  (generate.cpp); on Linux the header compiles and its CPU test runs. `parse_wired_limit_mib` is removed
  from load_plan.hpp with no remaining users (grep); its readers now call
  `saguaro::mem::mac_wired_limit_bytes()` (same >0 and <=1 PiB rule, same bytes result).
- **MU-5 dedup is real:** the only remaining macOS readers in the trees are mac_memory.hpp's own (the
  window.cpp hits are comments); strata/platform/mac_memory.hpp is gone with no dangling includes.
- **The Ledger records lock fix is correct.** note_alloc/note_free now make the tracked-map change and
  the Ledger move under one `tracked_mu` hold (mtl_ledger.hpp); settle() probes outside the lock and
  applies each move under the lock only to a record still the one probed (ptr+span identity re-check).
  Lock order is always tracked_mu -> Ledger's mu_ (the Ledger never calls back), so no deadlock; a
  free racing a settle is pinned by mtl_ledger_test's `test_settle_race` (survivor books its growth,
  the freed one leaves exactly what it had, no drift). A record freed between settle's snapshot and its
  probe is safe: mincore does not fault (returns ENOMEM, the probe falls back) and the identity re-check
  discards the stale move. `note_free`'s new `r.bytes > 0` guard only skips a 0-byte Ledger call.
- **set_overhead (ledger.hpp)** takes the Ledger's lock, replaces-or-adds the named row; table()
  snapshots it under the same lock (ledger.hpp:355-366). Pinned by mtl_ledger_test's test_set_overhead.
- **Compile evidence here:** HIP syntax check clean (src/ 101 of 101, engines/qfn 82 of 82, gfx1201;
  re-run at this revision with the identical result); the merged tree's generate.cpp and lock.cpp
  compiled through the real CUDA 13.1 qfn configuration
  (object builds, rc 0, one pre-existing -Waddress warning at generate.cpp:18710 that this branch does
  not touch). The CPU build of the merged tree builds all shared libraries and tests (below).

## 2. The coalesced-give rule - PASS

`UnifiedGiveDrain::run_batch` (unified_drain.hpp) implements exactly the rule: asks before the last
CLEAR are stale (REVIEW N3); the gives after it become ONE give - the largest ask per distinct need,
summed across needs. A need is identified by `PressureRequest::seen` (the pool figure the monitor saw):
asks with the same non-zero `seen` repeat one need (nothing ran between them - the drain runs at quiet
points only), so they take the max; asks with a different or unknown (`seen == 0`) figure are distinct
needs and are summed. `insist` is OR-ed across the batch (gate 1 does not veto a batch holding an
insisting ask). Only the Mac monitor posts Where::unified asks (pressure.hpp:682,693), so `seen` is
always the monitor's pool figure in practice; the seen==0 sum-only path is the conservative reading and
is test-only in practice. Edge cases checked: a batch ending in gives after a CLEAR runs the gives and
counts the CLEAR stale (a give disarms a regrow anyway); a batch of only a CLEAR arms the regrow;
non-unified asks change nothing. The 100K-read disaster (21 asks x 1.5 GB = 31.5 GB sum, arena to
3.07 GB) is fixed: live `mem.unified_coalesce{asks=58,needs=1,want=1500000000}` (REPORT-mac-mu-fixes.md
section 6) and the unit test's 7-queue -> one give.

## 3. Per-region self-check and host_untagged - PASS

`region_self_check` (window.cpp, reporter thread only) walks the tag-0 regions
(`mac_untagged_regions`), compares each region's phys_footprint-charged bytes against the resident
records lying in it (`check_regions`, 64 MiB bound, cut records re-probed over the overlap, mismatches
named by their biggest record or "unrecorded"), and books the charged bytes of the regions no record
lies in as the Ledger's `host_untagged` overhead row via `set_overhead` - so the row appears in the
INFO mem= report per region, not as a residual. The tag classes are disjoint (untagged 0 / malloc-tagged
/ GPU tags incl. footprint-mode's 0xFFFFFFFF pseudo-regions / other), so host_untagged, host_heap and
host_other do not double-count. The statics inside region_self_check are touched only by the single
reporter thread. Pinned by mtl_ledger_test's test_region_check (exact-booked region, over-bound mismatch
named, cut-record re-probe, unrecorded sum, within-bound silence). Live: the passing run's only
mismatches were transient (a give between settle and the walk), none at the quiet points.

## 4. Tests cover each fix - PASS (run here, CPU only)

| fix | test | result here |
|---|---|---|
| MU-2 coalesce, armed regrow, kv yield, insist gate | unified_drain_test | 120 checks OK |
| MU-2 insist/clear monitor state machine (lag 6 s, hold CLEAR with room 0, pace) | mac_pressure_test | 57 checks passed |
| MU-1 resident booking, settle, rewrap, the settle-vs-free race, set_overhead, region check | mtl_ledger_test | 58 checks OK |
| MU-1 reconcile math + the merged platform_use | mem_reconcile_test | 81 checks OK |
| PERF-9 kv growth's pure half (mark, target, step decision, stall rule, delta spans) | kv_grow_test | 21 checks OK |
| /metrics step facts format | mem_worker_test | 88 checks passed |
| shared monitor on Linux (no behaviour change) | pressure_test | 109 checks passed |
| shared Ledger on Linux (set_overhead additive) | mem_ledger_test | 150 checks OK |
| Broker (unchanged, regression) | broker_test | 55 checks OK |
| load_plan glue after parse_wired_limit_mib removal | load_plan_test (hand-built) | 31 checks OK |

The same targets were rebuilt and re-run on the merged tree (int-14n x this branch): all pass (pressure_test
117 there - int-14n adds 8 PSI-window checks). Coverage gaps that cannot be closed on Linux: the macOS
samplers' real sysctl/mach calls (MU-5) and the Metal engine halves (kv job landing, the reporter thread,
the PROT_NONE arena tails, refill) - the Mac ran those live (ref/REPORT-mufix-live.md at c0cdd93fd; the
final build's live results in REPORT-mac-mu-fixes.md section 6: mu1-reconcile PASS -20/-22/-22/-22 MiB,
arena-regrow PASS, speed 46.2/47.0 vs base 46.6/47.0) and Metal host_sampler_test/slot_logit_bias_test
2/2. Note: ref/REPORT-mufix-live.md is the ROUND-2 build's run (its mu1-reconcile FAIL and speed FAIL are
superseded by section 6 of REPORT-mac-mu-fixes.md).

## 5. Merge risk against saguaro/q1-int-14n - PASS (no conflicting files)

`git merge-tree --write-tree saguaro/q1-int-14n 99626f4f6` (git 2.47.3): clean, rc 0, zero conflicts -
**no conflicting files**. Both branches fork from d9b0d8a21 (int-14l); int-14n carries 31 commits.

Files changed on BOTH sides (auto-merged, verified by building the merged tree):
- `runtime/mem/include/saguaro/mem/pressure.hpp` - int-14n adds the PSI window (PsiWindow,
  psi_some_total_us, beat_host); this branch adds the PressureRequest fields (room/insist/seen, at the
  struct's end with defaults) and the Mac beat's give/clear posts. Disjoint regions; int-14n's shorter
  aggregate inits still compile against the extended struct; merged pressure_test passes (117).
- `engines/qfn/src/program/generate.cpp` - int-14n touches the PSI sampler (~L17396) and the
  admit-priority reads (~L20534-22120); this branch touches the includes, probe_metal_facts (~L2633,
  Metal-only) and the drain wiring/ticks (~L17284, L23715+). Disjoint; the merged file compiled through
  the CUDA 13.1 qfn configuration (generate.cpp.o, rc 0).

The merged tree was materialised (scratch/merged-src) and configured: all eight shared test targets
build and pass (above), saguaro_platform_lock builds, and the merged generate.cpp + lock.cpp compile in
the qfn CUDA build. The branch adds no .cu, so int-14n's HIP surface is unchanged by this merge.

## Plan conformance

Every numbered item the PLAN (PLAN-mac-mu-fixes-review.md) requires, and its state. No PLAN-UPDATE or RCA
is named by the plan, so none binds.

| # | PLAN requirement | state |
|---|---|---|
| 1 | Shared code the CUDA/HIP builds also compile (runtime/mem, serve/, the Ledger, pressure): correctness, locks (the Ledger records lock fix), no behaviour change on Linux | done - section 1; the branch touches no serve/ file at all; the lock fix verified in mtl_ledger.hpp (one tracked_mu hold, settle probes outside / applies under with identity re-check); HIP syntax check re-run at this revision: clean (src/ 101 of 101, engines/qfn 82 of 82, gfx1201); commit 1356898e4 |
| 2 | The coalesced-give rule (largest of repeated asks, sum of distinct needs) | done - section 2; run_batch verified against the rule (unified_drain.hpp:194-221); commit 1356898e4 |
| 3 | The per-region self-check and host_untagged row | done - section 3; region_self_check at window.cpp:4203, host_untagged booked via set_overhead at window.cpp:4218; commit 1356898e4 |
| 4 | Tests cover each fix | done - section 4; every fix has a pinning test and all named tests were built and run here CPU-only, all passing; commit 1356898e4 |
| 5 | Merge risk against saguaro/q1-int-14n (git merge-tree): name the conflicting files | done - section 5; merge-tree clean, zero conflicting files, the two both-sides files verified by building the merged tree; commit 1356898e4 |
| - | The task's own deliverable: REVIEW-RESULT.md written and committed | done - commit 1356898e4; this revision adds the two conformance pieces the REVIEW-BRIEF requires (this table and the Rules checked line) |

## Nits (none blocking)

- N1. engines/qfn/metal/tests/mtl_ledger_test.cpp:294 - `g_free_mid` defined but unused (-Wunused-variable
  in the merged build; pre-existing on the branch, not a merge artifact). Drop it or use it.
- N2. unified_drain.hpp - `stale_clears_` is incremented but never exposed or read (no accessor); either
  expose it with the counters or drop it.
- N3. run_batch drops a CLEAR's log line and `clears_` count when gives follow it in the same batch
  (intentional - "the gives are the news" - but the event becomes invisible in the log; consider a
  one-line note where the stale_clears_ counter sits).
- N4. window.cpp mem_report_once's comment ("a record's free takes the route's mutex before its munmap,
  so settle never probes freed memory") overstates: settle CAN probe a range being munmap'd between its
  snapshot and its probe. It is safe (mincore never faults; the identity re-check discards the move;
  test_settle_race pins it) - reword the comment so the next reader does not rely on the false premise.
- N5. MERGE-TIME ACTION: int-14n's tools/test_repo_tidy.py fails on tracked REPORT-*/REVIEW-*/PLAN-*.md
  and scratch/. This branch adds REPORT-mac-mu-fixes.md and REPORT-mac-mu5-samplers.md at the root -
  drop them at the merge, per int-14m's convention (81d23df45: "agent task files are dropped at the
  merge; git history keeps them"). The merge itself stays clean without this; the test is what flags it.
- N6. The reporter thread (window_mem_report) is detached and runs for the process's life. Safe by
  design (the Ledger and MemReport are leaked on purpose; protocol_write tolerates a closed fd), but
  there is no stop - fine for the server's lifetime, worth a line in the code if the engine ever gains
  a shutdown path.
- N7. mtl_rt.mm alloc_lazy records in two lock acquisitions (note_free then note_alloc_resident); a
  concurrent table() reader can see the handle briefly unrecorded. Benign for a diagnostics Ledger; a
  single locked replace would be tidier.

## Open questions for the manager

1. Run the full qfn CUDA build (saguaro-qfn) and the Mac's Metal build + host_sampler_test /
   slot_logit_bias_test on the MERGED tree (this review compiled generate.cpp only as an object; the
   branch's own full builds were the Mac's).
2. Re-run the Mac's live acceptance (p3-scenarios-mufix.sh mu1-reconcile / arena-regrow) on the merged
   tree if the merge touches serve-side code - the scenario scripts live outside this repo.
3. The decode-speed question ref/REPORT-mufix-live.md section 5 raised (29-31 tok/s at the round-2
   build under memory pressure) is answered by section 6's final-build numbers (46.2-47.3 vs base
   46.6-47.0); no action needed unless a future run regresses.