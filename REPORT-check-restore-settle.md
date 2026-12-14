# REPORT-check-restore-settle

CHECK of PLAN-check-restore-settle.md: Basalt b69cc9c940 / #2123 (gap, merged) - "a checkpoint
restore must settle the last window's commit first". Base: this worktree at cde67168cb
(saguaro/q1-int-138d lineage; the plan names saguaro/q1-int-138d). CPU-only, no GPU touched.

## Verdict

**Does not apply to our tree as a standalone port - no code change owed.** The plan's own Action
("no standalone port; carry the restore-ordering question into the watch-stream audit line") is
confirmed by this run's verification, with one addition: the narrower ordering question the plan
leaves open is **already closed by construction in the current tree** - every restore entry drains
in-flight GPU work (including any in-flight deferred commit) before it writes restored state. The
question still rides the watch-stream item's audit (shortlist §1 item 1) for the recording-stream
legality half, and this run adds one note for that audit (§4, OQ-1).

## What was checked, with file:line

### 1. No twin symbols (the plan's "Our state (opened)" claim) - CONFIRMED

`grep -rn "commit_settle\|pipe_land" src engines tools` - zero hits, exactly as the plan opened.
Their fix (+8/-2 in their slots.cpp: `slot_running_state(save=false)`, `slot_restore_cells`,
`slot_restore_cells_read` run `pipe_land + commit_settle` before touching state) has no shape to
port: our engine has no pipe-land/commit-settle lifecycle and no layer-split + drafter shape whose
`decode_kept` leaves a batch window's commit open across a restore.

### 2. The checkpoint save path is synchronous (the plan's REPORT-up-basalt-1213 §1 row 4 claim) - CONFIRMED (historical)

`checkpoint_at` saves inline or through joining `StageThreads`; `StageThreads::run` blocks on
`done_.wait` until every job thread joins (engines/qfn/src/program/generate.cpp:2617-2633, the
wait at :2632). The prior audit's verification is in git history (review commit 4be85ceeef:
"checkpoint_at synchronous :13903/:13957-13964 + StageThreads::run blocks :2632"). No save-side
settle is owed here either.

### 3. The restore entries and their drains - CONFIRMED, and stronger than the plan assumed

Every restore entry drains in-flight GPU work before the restored bytes land:

- `conversation_checkpoint_restore` (engines/qfn/src/core/conversation_state.cpp:252) calls
  `sync(error)` at **:264** before any running-state copy. `sync` (:37-48) is a full
  `device_sync()` (cudaDeviceSynchronize, guarded by the capture lock via capture_lock.hpp:50)
  outside a `ConvSyncScope`, and the narrowed scope sync inside one.
- The slot copy paths additionally sync explicitly before save/restore: `copy_to_slot`
  (generate.cpp:17957, sync at :17968 and per-stage), `copy_from_slot` (:18003, :18014),
  `copy_slot_into` (:18060, :18071), `direct_slot_copy` (:16554, `sync_all` :16557-16561/:16568).
- The admission restores that run off the serve thread - the read thread (restore at :21374) and
  the setup thread (:22160) - run under a `ConvSyncScope` whose `ConvStreams` is `slot_writers()`
  (:20148-20157, used at :21355 and :22148). `ConvStreams::run` (generate.cpp:2488-2500) waits
  the scope's streams and then `cudaEventSynchronize`s **every event on the current device** -
  and `slot_writers` collects them via `stage_verifier(k).commit_events(w.events)` (:20154), which
  pushes **all** of that verifier's `dcommit_ev_` entries (verify.hpp:284-286). So under the scope
  the narrowed sync drains in-flight deferred commits too, per device (the `OnDevice` at each
  stage's restore matches the event's device filter in `ConvStreams::run`).
- `takeover_restore` (generate.cpp:19262) runs on the worker under a `ConvSyncScope` with the
  slot's writers (the slot is quiescent for it - its own comment at :19258-19261) and at the loop's
  end with no scope (full sync; the device idle there).
- The park path `live_from_checks` (restore at :13701/:13704) runs on the serve thread with no
  scope: the restore's own `sync` is the full device sync.

Correction to the plan's wording (does not change the verdict): the plan says the restore entries
"run on the serve thread under the FIFO place". Three of them run on admission worker/read/setup
threads (21355, 22148, the takeover worker at 19262) - but every one is under a `ConvSyncScope`
with the slot's writers or on a quiescent slot, and the property that closes the ordering question
is the sync-before-restore above, which holds at every entry.

### 4. The narrow open question - can a RESTORE run while a previous window's deferred commit is still in flight? - CLOSED by construction today

The deferred-commit lifecycle: `commit_deferred` (verify.cpp:5053, called from the batch pump at
generate.cpp:18568 and :19010) launches the commit graph on `cs_` (:5112), records `dcommit_ev_`
(:5120) and sets `dcommit_live_[hbase] = true` (:5124) - the commit **is** asynchronously in
flight after it returns. The next window on the same group waits it: `batch_launch_rows` syncs
`dcommit_ev_` before staging (verify.cpp:4917-4921) and `batch_launch_ready` gates the launches
(generate.cpp:18696/:18930/:18994).

But a restore never rides that gate - and does not need to: by §3, every restore entry drains the
in-flight commit first (full device sync, or the narrowed sync whose event list is exactly the
`dcommit_ev_` set via `commit_events`). A commit that lands rows into a session's cells can
therefore never land after that session's restored state has been written: the restore's own sync
puts the commit's rows down first, and the restored bytes overwrite them - the opposite ordering
of Basalt's bug (their unfixed path touched state with the old window's commit still open, so the
commit landed *into* the restored state at the settle). Additionally, the commits write the cells
of the slots their window ran; the slot restores target quiescent (idle) slots and the park restore
targets the main session - disjoint cell sets even before the syncs.

So the ordering question the plan folds into the watch-stream audit is, on the ordering half,
already closed in the current tree; what remains for that audit is the recording-stream legality
half (the shortlist item's own subject).

### 5. The watch-stream item's racing sites include this very machinery - noted for its audit

The shortlist §1 item 1 (REPORT-shortlist-138.md:57-90, recovered from git history 0d2cbe255f into
scratch/REPORT-shortlist-138.md this run) names the racing sites verify.cpp:5053/:5120 +
generate.cpp:2497/:20148-20157/:22148. Two of those are the restore-ordering machinery verified
here: generate.cpp:2497 is the `cudaEventSynchronize(ev)` inside `ConvStreams::run` and
:20148-20157 is `slot_writers()` itself. The watch-stream fix re-records the dcommit event on a
per-verifier watch stream no capture claims; `commit_events` (verify.hpp:284-286) enumerates
`dcommit_ev_` whatever stream records it, so the narrowed sync - and with it the restore ordering
of §4 - is preserved across that fix by construction. The fix's card gate (greedy tokens equal
watch-on/off + the long SAGUARO_KV_VERIFY state-check run + the 132-mount shape) therefore does
ride over the restore ordering, as the plan says.

## What changed

Nothing. No source, test, serve, build or doc file was edited; this report is the sole artifact.
(The plan's "Shipped in: their main (gap merge). Our tree: no change owed absent the audit finding"
holds - and this run's audit found nothing owed on the ordering half.)

## Tests run and their results

NONE - the plan names no test module and the run changes no code (CHECK, verdict "not applicable");
per the run brief only plan-named modules may run, so none were. The verification above is static:
every claim opened at file:line in this worktree (the greps and reads listed inline), plus the two
historical git-history verifications (4be85ceeef for the save-path audit, 0d2cbe255f's report for
the shortlist item). No build was run (nothing to build); no GPU binary, engine or nvidia-smi was
invoked.

## GPU tests left to the manager

None from this run. The watch-stream item's card gate (shortlist §1 item 1's brief step 3: greedy
tokens equal watch-on/off, the §8 repro's SAGUARO_KV_VERIFY state-check run, the 132-mount
validation shape) already stands on the manager's list via that item and now also covers the
restore-ordering property per §5 - this run adds nothing to it.

## Open questions

- OQ-1 (for the watch-stream audit, noted here per §5): when the watch-stream fix lands, confirm
  `commit_events` (verify.hpp:284-286) still enumerates the re-recorded events so the narrowed
  sync's drain of in-flight deferred commits - and with it the restore ordering of §4 - survives
  the rewire. Expected yes by construction (the map is keyed by event, not stream); the audit owns
  the confirmation.
- OQ-2 (the watch-stream item's own open half, unchanged): whether CUDA rejects the
  wait-event-on-a-captured-stream the way HIP did - the shortlist records CUDA's exposure as the
  open half; not this run's subject.
- OQ-3 (housekeeping): the plan's premise "the settle-before-restore piece with it" (loan/settle
  lifecycle lineage merged upstream with #1767/#1775/e5550a146/PR 2123) was taken on the plan's
  word - the upstream basalt repo is outside this worktree and was not read; nothing in this run
  depends on it (the verdict rests on our tree's own sync-before-restore structure).

## Run-brief compliance

No GPU (nothing built or run that touches a card); no sub-agents; no questions asked; relative
paths only (no cd, no git stash, no git add -A, no pkill/pgrep -f); serve/qfn_engine.py untouched
(no code change at all); scratch files under scratch/ only (scratch/REPORT-shortlist-138.md, the
recovered shortlist); the PLAN left uncommitted per the house way; this report committed as its
own commit with no attribution trailers.