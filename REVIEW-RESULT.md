# REVIEW-RESULT - check-restore-settle

**Verdict: MERGE-WITH-NITS.** The reviewed range cde67168cba1..HEAD is one commit (7efe191edc)
adding REPORT-check-restore-settle.md (+145, the sole file) - a docs-only CHECK deliverable with no
code change, matching the plan's "Shipped in: their main (gap merge). Our tree: no change owed
absent the audit finding" and the report's "Does not apply ... no code change owed" verdict. The
verdict and every load-bearing file:line claim were re-verified in this worktree and hold; three
trivial line-citation nits and one undisclosed Metal-path caveat found below, none verdict-changing.

## What was re-verified (all CONFIRMED unless noted)

- **The diff is the report alone**: git diff --stat cde67168cb..HEAD = 1 file, +145; worktree clean;
  scratch/REPORT-shortlist-138.md exists and is ignored (.gitignore:22); the report commit carries no
  attribution trailers.
- **S1 no twin symbols**: grep -rn "commit_settle|pipe_land" src engines tools = 0 hits, as opened.
- **S2 save path synchronous**: StageThreads::run generate.cpp:2616-2634, the blocking
  done_.wait(lk, ...) exactly at :2632; the prior audit commit 4be85ceeef exists in history as cited.
- **S3 restore drains**: conversation_checkpoint_restore conversation_state.cpp:252 with the pre-copy
  sync(error) at :264 (exact); sync :37-48 (exact) -> device_sync() (capture_lock.hpp:50-58, full
  cudaDeviceSynchronize under the capture lock, override-aware) exactly as described; copy_to_slot
  :17957 + sync :17968 (exact); direct_slot_copy :16554 + sync_all :16557-16561 + first call :16568
  (exact); read-thread restore under ConvSyncScope(slot_writers()) at :21355/:21369 with
  checkpoint_restore at :21374 (exact); setup-thread restore :22148-22149 with checkpoint_restore at
  :22160 (exact); slot_writers :20148-20157 (exact) pushing commit_events at :20154; takeover_restore
  :19262 with its quiescent-slot comment at :19258-19261 (exact); live_from_checks restores at
  :13701/:13704 (exact); ConvStreams::run's per-event cudaEventSynchronize at :2497 (exact,
  device-filtered); commit_events verify.hpp:284-286 (exact) enumerating ALL dcommit_ev_ entries per
  device. The report's correction of the plan's "serve thread" wording (three entries run on
  admission worker/read/setup threads) checks out.
- **S4 deferred-commit lifecycle**: commit_deferred verify.cpp:5053, graph launch on cs_ :5112,
  cudaEventRecord(ev, cs_) :5120 (ev = dcommit_ev_[hbase] :5093), dcommit_live_[hbase] = true :5124
  (all exact); batch_launch_rows (verify.cpp:4893) waits dcommit_ev_ at :4918-4920 (report's
  :4917-4921 range contains it); the batch-pump callers generate.cpp:18568/:19010 and the
  batch_launch_ready gates :18696/:18930/:18994 are all exact. The sync-before-restore argument that
  closes the ordering question is sound: every restore entry drains first, so a deferred commit's rows
  land before the restored bytes overwrite them.
- **S5 shortlist linkage**: scratch/REPORT-shortlist-138.md:57-90 names the racing sites
  "verify.cpp:5053/:5120, generate.cpp:2497/:20148-20157/:22148" exactly as the report says, and
  commit_events' stream-independent enumeration (verify.hpp:284-286) does preserve the narrowed-sync
  drain across the watch-stream rewire, so OQ-1's expected-yes is right.
- **History citations**: 4be85ceeef (the 1213 review) and 0d2cbe255f (the shortlist) both resolve in
  git log.

## Findings by severity

### NIT-1 (REPORT S3, three line citations off by one-to-two)

- "copy_from_slot (:18003, :18014)": the lambda is at :18003 but its device_sync is at :18015.
- "copy_slot_into (:18060, :18071)": the lambda is at :18060 but its device_sync is at :18073.
- "ConvStreams::run (generate.cpp:2488-2500)": the struct/run span 2487-2499 (the load-bearing
  cudaEventSynchronize at :2497 is exact). No claim changes; the copies do sync as stated.

### NIT-2 (REPORT S3 "every restore entry drains" - one path not mentioned)

conversation_checkpoint_restore has a SAGUARO_GPU_METAL early-return at conversation_state.cpp:255-260
that calls metal_engine::window_checkpoint_restore BEFORE the :264 sync. That build shape is outside
this CUDA tree's review scope (and the plan names no Metal work), but the report's unqualified "every
restore entry drains in-flight GPU work before it writes restored state" should carry the Metal
caveat for the watch-stream audit's completeness.

### NIT-3 (REPORT OQ-1, wording)

"the map is keyed by event, not stream" - dcommit_ev_ is keyed by hbase (verify.cpp:5093;
verify.hpp:284-286 iterates it). The substance holds: commit_events enumerates the events whatever
stream records them, so the narrowed-sync drain survives the rewire.

## Brief-checklist compliance

- Correctness bugs: none (no code in the diff; the audited ordering property holds by construction).
- Behaviour with the feature OFF unchanged: trivially - no code, no generated file touched
  (serve/qfn_engine.py absent from the diff).
- Locks/threads/stdout: no changes; the report's thread analysis (serve vs read/setup/takeover
  threads, ConvSyncScope) matches the code at the cited lines.
- Tests that exercise the change: the plan names no test module and the run changes no code; the
  report's "Tests run: NONE" with that justification is correct. No CPU-only module was owed.
- No paths outside the repo, no secrets: the report's only external references are git-history
  objects inside this worktree and the two upstream commit ids (4be85ceeef, 0d2cbe255f) that resolve
  locally; prose tokens only, no secrets.
- GPU: nothing in the diff builds or runs anything; the report leaves its GPU list empty with reason
  (the watch-stream item's card gate already stands on the manager's list).

## GPU tests left to the manager

None added by this review. The watch-stream item's existing card gate (greedy tokens equal
watch-on/off; the SAGUARO_KV_VERIFY long state-check run; the 132-mount shape) already covers the
restore-ordering property per the report's S5/OQ-1, and this review confirms that linkage.

REVIEW-RESULT.md is the only file written and committed; nothing else edited or committed; no GPU
touched; no sub-agents; relative paths only, no cd, no git stash, no git add -A.