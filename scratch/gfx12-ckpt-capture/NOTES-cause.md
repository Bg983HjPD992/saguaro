# gfx12-ckpt-capture - the cause, at file:line (step 1 record)

Base: cde67168cb (saguaro/q1-gfx12-ckpt-capture, 1.3.7-rc1 tree; the plan names saguaro/q1-rel-137 v1.3.7-rc5 as
base - this worktree's HEAD differs: rc5's commits (8bae015fe3/57a817ceee) are NOT ancestors here. Nothing in the
racing path differs between them: the rc4/rc5 deltas are Metal-only fixes and the Pascal dp4a table fix).

The crash log (plans/q1/gfx12-ckpt-capture/crash-mortar-0017.log) is NOT in the worktree and not in its history;
the analysis runs off the plan's log excerpt only.

## The two lines of the crash

    saguaro serve: checkpoint restore: conversation snapshot synchronize: operation not permitted on an event last recorded in a capturing stream
    ERR verify layer 6: native MMVQ launch: operation failed due to a previous error during capture -> engine exit 1

Both strings are the runtime's capture errors via cudaGetErrorString: the first is cudaErrorCapturedEvent
("operation not permitted on an event last recorded in a capturing stream"), the second the capture-invalidated
error (CUDA's cudaErrorStreamCaptureInvalidated family, "operation ... during capture"). The first is printed by
engines/qfn/src/core/conversation_state.cpp:46 (`error = std::string("conversation snapshot synchronize: ") +
cudaGetErrorString(status)`), the second thrown at src/kernels/cuda/native_mmvq.cu:1097
(`"native MMVQ launch: " + cudaGetErrorString(error)`) and wrapped at engines/qfn/src/core/verify.cpp:2336
(`"verify layer " + std::to_string(l) + ": " + e.what()`) inside record_window - so a window graph capture was
OPEN (mid-record, layer 6) when the engine died.

## Which wait failed

1. The restore: checkpoint_restore (engines/qfn/src/program/generate.cpp:2538, prints "saguaro serve: checkpoint
   restore: " at :2553) -> conversation_checkpoint_restore (engines/qfn/src/core/conversation_state.cpp:252) ->
   sync() at conversation_state.cpp:264 -> device_sync() at conversation_state.cpp:44. The failure is device_sync()'s
   return (:44-46).

2. device_sync() has two paths (engines/qfn/include/strata/core/capture_lock.hpp:50-60):
   - the override path (:51): a ConvSyncScope stands on this thread. The override (ConvStreams::run,
     generate.cpp:2490-2499) does narrow_sync (cudaStreamSynchronize on the scoped streams + the thread's private
     copy stream, conversation_copy.hpp:334-346) and then cudaEventSynchronize(ev) on every scoped EVENT
     (generate.cpp:2495-2497). It takes NO capture lock - by design (generate.cpp:2485-2486 "not for the whole
     device, and without the capture lock"; conversation_copy.hpp:329-330 "A device sync is NOT taken and the
     capture lock is NOT held").
   - the plain path (:58-59): capture mutex exclusive + cudaDeviceSynchronize - cannot yield an event error.
   A cudaStreamSynchronize of a capturing stream would say "operation not permitted when stream is capturing", not
   our string: the failing call is the cudaEventSynchronize of a scoped event.

3. The scoped events: ConvStreams.events is filled at exactly one site - slot_writers() (generate.cpp:20148-20157),
   which asks every stage verifier for commit_events (generate.cpp:20154 -> Verifier::commit_events,
   engines/qfn/include/strata/core/verify.hpp:284-286) = the deferred batch commit events dcommit_ev_.

4. Where those events are recorded: Verifier::commit_deferred (engines/qfn/src/core/verify.cpp:5053) -
   cudaEventRecord(ev, cs_) at verify.cpp:5120, on the verifier's compute stream cs_, after the commit graph
   launched on cs_ (:5112). The event waits its commit's completion.

5. Which captures are open on that stream: every graph capture of the verifier runs on cs_ - the window graph
   (Verifier::capture verify.cpp:3034, begin_capture :3049 ... end_capture :3056; capture_batch :4371, begin
   :4378 ... end :4390) and the commit graphs (capture_commit :3173, begin :3185; capture_commit_batch :4417,
   begin :4433 ... end :4572). They run on the serve thread while slots decode. Captures are not rare under load:
   a new row layout captures (capture_batch's exec_bm_ miss; --batch-mtp slot rotation makes many layouts, the LRU
   bound verify.hpp:250-252), and an expert-cache give-back drops every host graph (drop_host_graphs verify.cpp:3478
   on host_epoch_stale) so the next window/commit recaptures (verify.cpp:5101-5106, :4266-4269).

6. The failing restores run on threads BESIDE the serve thread, under ConvSyncScope with slot_writers()'s events:
   - the admission setup thread (generate.cpp:22149-22161: `jp->setup = std::thread([&, jp, b, writers =
     slot_writers()]() ... const ConvSyncScope own(true, &writers); ... checkpoint_restore(...)` - "restoring the
     slot's turn checkpoint failed"), and
   - the admission read thread's first act (generate.cpp:21367-21377, same scope, same restore).
   These restore the slot's turn checkpoint into the slot's session while the serve loop decodes the OTHER slot and
   captures its windows on cs_.

## The race

The admission thread's cudaEventSynchronize (generate.cpp:2497) waits an event last recorded on cs_ (verify.cpp:5120)
while the serve thread holds cs_ in capture mode (begin_capture ... end_capture on cs_). HIP forbids the wait -
"operation not permitted on an event last recorded in a capturing stream" - and the failed wait poisons the open
capture: the next kernel launch inside it (the layer-6 MMVQ) reports the capture invalidated ("operation failed due
to a previous error during capture"), record_window throws (verify.cpp:2336), the serve loop ends the engine
(exit 1), both in-flight requests are lost. The narrow scope's whole point is to avoid the capture lock, so nothing
serializes the event wait against a capture - that is the hole.

## Which switch's path does it

None of the four 1.3.7 gfx12 default switches (SAGUARO_CKPT_POOL, SAGUARO_SLOT_CKPT_MOVE, SAGUARO_SLOT_COPY_DIRECT,
SAGUARO_SLOT_COPY_BATCHSYNC - arch_defaults.cpp:42-45, added 699ad582e5) sits ON the racing path: the scope/event
wait (slot_writers -> commit_events -> ConvStreams::run) and the window captures exist and run with the switches off
too (nothing in generate.cpp:20148-20157/2490-2499 or verify.cpp:5053-5124 is gated by them). What the four do is
take the host work out of every admission - the checkpoint-image round trip through host memory (SLOT_COPY_DIRECT:
"~40-90 ms per admission on a 4-card split", docs/SETTINGS.md:2372), the ~116 per-copy syncs and the legacy-stream
ordering events (SLOT_COPY_BATCHSYNC), the ~118 MB zero-fill per dropped checkpoint (CKPT_POOL, generate.cpp:374-377),
the ~112 MB checkpoint copy (SLOT_CKPT_MOVE, generate.cpp:410-415) - so admissions finish sooner and arrive more
often, and the next admission's setup/read thread reaches its capture-adjacent event wait sooner after the serve
loop moves on to the next window's capture. On the CUDA hosts (no such defaults, the slow admission path) the overlap
stayed rare enough to never show; on the RX 9070 XT with the 1.3.7 defaults on (mortar, 5 h of agent traffic, two
slots, one decoding while the other finished a 235,500-token KV-streaming read) it fired.

So: the switches are implicated as the window-opener, not as the path-owner. Dropping them from the gfx12 defaults
returns the admission path to the pre-1.3.7 shape (the minimal safe change for 1.3.7); the structural fix - so the
wait can never meet a capture at all - is owed for 1.3.8 (design in REPORT-gfx12-ckpt-capture.md): record the commit
event on a watch stream that is never captured (a per-verifier non-blocking side stream: record an intermediate
event on cs_ outside any capture - commit_deferred runs on the serve thread, which never captures inside
commit_deferred - have the watch stream wait it, record the dcommit event on the watch stream), so every cudaEventSynchronize
of a dcommit event has an event whose recording stream is never in capture mode. Same bytes, same completion order,
same tokens; but it moves the batch commit's completion signaling on every host and cannot be verified without a
card - hence not the 1.3.7 change.

## CUDA check (plan step 4)

Yes - the same race can happen on CUDA with the switches set by hand, and even without them: the racing pair
(admission-thread event wait vs serve-thread capture on cs_) is switch-independent in structure. The switches only
change the odds (faster, more frequent admissions = more capture-adjacent waits per hour). The CUDA hosts never
showed it because their admission path keeps the slow host round trips (the switches' absence), which keeps the
admission's event wait away from the serve loop's captures - a probability difference, not a structural one.
The decision logic this change touches is the gfx12 defaults table - CPU-tested by arch_defaults_test (below).

## The 1.3.7 speed given back

The 1.3.7 CHANGELOG entry (RX 9070 XT bullet) measured the WHOLE table: "a lone chat 12 % faster, 30K reads 13 %
faster, two chats at once 2-5 % slower" (DFlash2 window cap + Q8_PACKED + the four batch rows together). The four
rows' own share was never measured - 699ad582e5's commit message owes the "9070 XT stack A/B (solo + 2 chats, greedy
tokens equal)". With the four rows dropped, the lone +12% / 30K reads +13% give back an unmeasured part of
themselves: the admission latency (the host round trip, the zero-fills, the copies) returns to the pre-1.3.7 cost.
Q8_PACKED (load-time repack, no stream/event interaction - cannot join this race) and the DFlash2 cap (bit-exact,
separate mechanism, gfx12_platform_defaults) stay on.