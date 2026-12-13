# REPORT-gfx12-ckpt-capture

The 1.3.7 BLOCKER (mortar, RX 9070 XT / gfx1201, v1.3.7-rc3, 2026-12-13 00:17:36 PST, one crash in ~5 h of agent
traffic): found, named, and made minimal-safe for 1.3.7. The crash's two log lines are one race: an admission's
checkpoint restore waits a decode slot's commit event at the moment the serve thread captures that slot's verify
window on the event's own stream; HIP forbids the wait ("operation not permitted on an event last recorded in a
capturing stream"), the failed wait poisons the open capture, and the next launch inside it ends the engine - both
in-flight requests lost. The four batch-stack switches the 1.3.7 gfx12 defaults turned on are the window-opener
(they take the host work out of every admission); they are out of the defaults again here, opt-in and the same bytes.
The structural fix - the commit event recorded on a stream no capture ever claims - is designed in §5 for 1.3.8: it
moves the batch commit's completion signaling on every host and cannot be verified without a card, so it is not the
1.3.7 change (the plan's step-3 bar).

Base and inputs, disclosed: this worktree's HEAD is cde67168cb (1.3.7-rc1 tree + the slot-picture-saves work); the
plan names saguaro/q1-rel-137 (v1.3.7-rc5) as base, and rc5's commits (8bae015fe3, b890095596, 57a817ceee,
f085d95508, the dp4a chain) are NOT ancestors here. Nothing in the racing path differs between them (rc4 = three
Metal-only fixes, rc5 = the Pascal dp4a table fix + changelog wording), so the analysis and the change hold on both;
the merge is the manager's. The crash log (plans/q1/gfx12-ckpt-capture/crash-mortar-0017.log) is not in the worktree
and not in its history (no plans/ directory); the analysis runs off the plan's excerpt plus the code. No GPU was
touched; nothing outside the worktree was read or written; no sub-agents; relative paths only.

## 1. The cause, at file:line

The crash's two lines, and where each comes from:

    saguaro serve: checkpoint restore: conversation snapshot synchronize: operation not permitted on an event last recorded in a capturing stream
    ERR verify layer 6: native MMVQ launch: operation failed due to a previous error during capture -> engine exit 1

- The first is printed at engines/qfn/src/core/conversation_state.cpp:46 (`"conversation snapshot synchronize: " +
  cudaGetErrorString(status)`) after `strata::core::device_sync()` (conversation_state.cpp:44) returned a
  capture error. The string is the runtime's cudaErrorCapturedEvent.
- The second is thrown at engines/qfn/src/kernels/cuda/native_mmvq.cu:1850 (`"native MMVQ launch: " +
  cudaGetErrorString(error)`) and wrapped at engines/qfn/src/core/verify.cpp:2336 (`"verify layer " + l + ": " +
  e.what()`) inside record_window - so a window graph capture was OPEN (mid-record, layer 6) when the engine died,
  and the capture had already been invalidated by a previous error.

The failed wait, step by step:

1. The restore: `checkpoint_restore` (engines/qfn/src/program/generate.cpp:2538, prints the line at :2553) ->
   `conversation_checkpoint_restore` (engines/qfn/src/core/conversation_state.cpp:252) -> `sync()` at
   conversation_state.cpp:264 -> `device_sync()` at conversation_state.cpp:44.

2. `device_sync()` (engines/qfn/include/strata/core/capture_lock.hpp:50-60) has two paths. The plain path (:58-59)
   takes the capture mutex exclusive and calls cudaDeviceSynchronize - it cannot yield an event error. The override
   path (:51) runs when a ConvSyncScope stands on the thread: `ConvStreams::run` (generate.cpp:2490-2499) does
   `narrow_sync` (cudaStreamSynchronize on the scoped streams plus the thread's private copy stream,
   conversation_copy.hpp:334-346) and then `cudaEventSynchronize(ev)` on every scoped EVENT (generate.cpp:2495-2497)
   - and takes NO capture lock, by design (generate.cpp:2485-2486: "not for the whole device, and without the
   capture lock"; conversation_copy.hpp:329-330: "A device sync is NOT taken and the capture lock is NOT held").
   A cudaStreamSynchronize of a capturing stream would say "operation not permitted when stream is capturing", not
   the logged string: the failing call is the cudaEventSynchronize of a scoped event.

3. The scoped events: `ConvStreams::events` is filled at exactly one site - `slot_writers()` (generate.cpp:20148-
   20157), which asks every stage verifier for its deferred commit events (generate.cpp:20154 ->
   `Verifier::commit_events`, engines/qfn/include/strata/core/verify.hpp:284-286) = `dcommit_ev_`.

4. Where those events are recorded: `Verifier::commit_deferred` (engines/qfn/src/core/verify.cpp:5053) -
   `cudaEventRecord(ev, cs_)` at verify.cpp:5120, on the verifier's compute stream `cs_`, right after the commit
   graph launched on `cs_` (:5112). The event waits the commit's completion - that is its whole purpose.

5. The captures open on that stream: every graph capture of the verifier runs on `cs_` - the window graph
   (`Verifier::capture` verify.cpp:3034, begin_capture :3049 ... end_capture :3056; `capture_batch` :4371, begin
   :4378 ... end :4390) and the commit graphs (`capture_commit` :3173, begin :3185; `capture_commit_batch` :4417,
   begin :4433 ... end :4572), all on the serve thread while slots decode. Captures are not rare under load: a new
   row layout captures on first use (capture_batch's exec_bm_ miss; --batch-mtp slot rotation makes many layouts,
   bounded by the LRU at verify.hpp:250-252), and an expert-cache give-back drops every host graph
   (`drop_host_graphs` verify.cpp:3478 on `host_epoch_stale()`) so the next window/commit recaptures
   (verify.cpp:5101-5106, :4266-4269). Mortar's traffic (agent conversations, a 16 GB card, elastic experts) keeps
   both going.

6. The failing restores run BESIDE the serve thread, under ConvSyncScope with slot_writers()'s events:
   - the admission setup thread (generate.cpp:22149-22161: `jp->setup = std::thread([&, jp, b, writers =
     slot_writers()]() ... const ConvSyncScope own(true, &writers); ... checkpoint_restore(...)` - "restoring the
     slot's turn checkpoint failed"), and
   - the admission read thread's first act (generate.cpp:21367-21377: same scope, same restore).
   They restore the slot's turn checkpoint into the slot's sessions while the serve loop decodes the OTHER slot and
   captures its windows on `cs_`.

The race: the admission thread's `cudaEventSynchronize` (generate.cpp:2497) waits an event last recorded on `cs_`
(verify.cpp:5120) while the serve thread holds `cs_` in capture mode (begin_capture ... end_capture). HIP forbids
the wait - the logged cudaErrorCapturedEvent - and the failed wait poisons the open capture: the next kernel launch
inside it (the layer-6 MMVQ) reports the capture invalidated, record_window throws (verify.cpp:2336), the serve
loop ends the engine (exit 1), both in-flight requests are lost. The narrow scope's whole point is to avoid the
capture lock, so nothing serializes the event wait against a capture - that is the hole.

Which event, where recorded, which capture: the stage verifier's deferred commit event (`dcommit_ev_[hbase]`),
recorded on the verifier's stream `cs_` at verify.cpp:5120, with the verify window's (or the commit graph's) capture
open on that same `cs_` - the plan's "the verify window's capture on another stream" (another stream than the
restore thread's own copy streams the scope also waits).

The sibling, and the machinery's age: the lock-free event wait is two days old at the crash. Commit b2a2c3360c
(2026-12-11, "qfn: no thread but the serving one waits for a whole card while a window is in flight") moved the read
and set-up threads' waits off the capture lock - "the read and set-up threads wait for what can still write their
slot: the prompt path's streams and the events after the slot's queued commits (ConvSyncScope), without the capture
lock" - to fix a 60 s HANG at exactly these sites: "twice in about 120 checkpoint mounts beside a decoding chat, RX
9070 XT" (its commit message). The 12-13 crash is that hang's sibling: same threads, same checkpoint mounts beside a
decoding slot, same capture contention - where the hang waited forever on the capture lock, this one's event wait
gets rejected by HIP and the capture dies with it. The narrowed waits themselves came 2026-11-27 (6c856de6c7,
P125k step 2).

## 2. Which switch's path does it

None of the four 1.3.7 gfx12 default switches (SAGUARO_CKPT_POOL, SAGUARO_SLOT_CKPT_MOVE, SAGUARO_SLOT_COPY_DIRECT,
SAGUARO_SLOT_COPY_BATCHSYNC - arch_defaults.cpp:42-45 as they were, added 699ad582e5 on 2026-12-11) sits ON the
racing path: the scope/event wait (slot_writers -> commit_events -> ConvStreams::run, on every admission) and the
window captures exist and run with the switches off - nothing in generate.cpp:20148-20157 / 2490-2499 or
verify.cpp:5053-5124 is gated by them. What the four do is take the host work out of every admission:

- SAGUARO_SLOT_COPY_DIRECT: the admission's state copy goes GPU-to-GPU instead of the checkpoint image's round trip
  through host memory ("~40-90 ms per admission on a 4-card split", docs/SETTINGS.md:2372; the single-card 9070 XT
  pays the running-state save/restore round trip and the K/V staging too);
- SAGUARO_SLOT_COPY_BATCHSYNC: the ~116 per-copy syncs become one wait per device, and a streamed K/V state's
  residency refresh waits through an ordering event instead of a sync (generate.cpp:423-433);
- SAGUARO_CKPT_POOL: the ~118 MB zero-fill per dropped checkpoint goes (generate.cpp:374-377);
- SAGUARO_SLOT_CKPT_MOVE: the ~112 MB checkpoint copy per admission goes (generate.cpp:410-415).

So admissions finish sooner and arrive more often, and the next admission's setup/read thread reaches its
capture-adjacent event wait sooner after the serve loop moves on to the next window's capture: the overlap window
opens wide on a box that was already mounting checkpoints beside decoding slots (b2a2c3360c's own RX 9070 XT figures:
2 hangs in ~120 mounts pre-fix). The CUDA hosts keep the slow admission path (no such defaults), so their overlap
stayed rare enough to never show; on the RX 9070 XT with the 1.3.7 defaults on, ~5 h of agent traffic hit it.

The switches are therefore implicated as the window-opener, not as the path-owner. The plan's step-3 fallback
(dropping them from the gfx12 defaults) is taken in §4; the honest limit of that change is stated there.

## 3. The CUDA check (plan step 4)

Yes - the same restore-vs-capture race can happen on CUDA, with the switches set by hand, and even without them:
the racing pair (admission-thread event wait vs serve-thread capture on `cs_`) is switch-independent in structure
(§2). Whether CUDA's runtime rejects the wait the way HIP does is the open half of the question (open question 2):
the CUDA hosts never showed the crash, which is consistent both with the odds argument (§2) and with CUDA permitting
the wait HIP forbids - the two cannot be told apart from this tree, and neither changes what the fix must do. The
decision logic this change touches is the gfx12 defaults table itself - CPU-tested (§6): the table is six rows now,
the four rows pinned OUT.

## 4. The change (plan step 3) - what and why not step 2

Changed (commits a96104b697, abcd5d0baf, cc3923c1bc on saguaro/q1-gfx12-ckpt-capture):

- engines/qfn/src/core/arch_defaults.cpp - the gfx1200 / gfx1201 table drops SAGUARO_CKPT_POOL,
  SAGUARO_SLOT_CKPT_MOVE, SAGUARO_SLOT_COPY_DIRECT and SAGUARO_SLOT_COPY_BATCHSYNC (six rows remain: the five prompt
  switches + SAGUARO_Q8_PACKED). The switches stay in the tree, opt-in, read exactly as before - a user's setting
  wins (apply_arch_defaults keeps it), SAGUARO_GFX12_DEFAULTS=0 still turns the remaining six off. The comment block
  carries the cause with file:line.
- engines/qfn/src/core/arch_defaults_test.cpp - the gfx12 table is pinned at six rows, SAGUARO_Q8_PACKED still
  pinned on, and the four rows pinned OUT (the drop is the fix, so the test pins its absence too); the apply check's
  unset list keeps all ten names (a leaked setting of a dropped row must not change what the apply sets) and its
  size is 6.
- CHANGELOG.md - the 1.3.7 section gains the fix bullet after the RX 9070 XT entry it amends.
- docs/SETTINGS.md - the AMD arch defaults paragraph: the four rows are opt-in only on RDNA4 since 1.3.7, with the
  reason and the crash pointer. The SAGUARO_SLOT_COPY_DIRECT table row (default off) needs no change.
- NOTICE.md - the gfx12 credit keeps the Strata PR 9169/9165 attribution (the code stays) and records the pullback.
- scratch/gfx12-ckpt-capture/NOTES-cause.md - the step-1 analysis record (force-added past the gitignored scratch/,
  the house way).

Why not the proper fix now (plan step 2): the proper fix is small in lines - the design is §5 - but it is not
certain: it moves the batch commit's completion signaling (every deferred commit, every host: CUDA and HIP) on a
component that only runs on a card, and this box has no card and no hipcc/nvcc. The plan's bar for step 2 ("fix
properly if small") reads against a fix that cannot be verified before it ships in a BLOCKER release; the repo's own
culture holds hot-path changes to card verification ("the 9070 XT A/B is owed", "default ON only if exact"). The
fallback is the minimal safe change: it returns the gfx12 admission path to the shape that ran before 1.3.7, keeps
every switch available, moves no bytes, and changes no token.

The honest limit: the race is structural (§2), so dropping the switches LOWERS the odds, it does not close the hole -
the lock-free event wait (b2a2c3360c) runs on every admission whatever the defaults. If 1.3.7 must be crash-proof on
gfx12 before 1.3.8, §5's fix is the one to card-test first.

## 5. The structural fix, designed for 1.3.8 (plan step 2's "record the event outside any capture")

Record the commit event on a stream no capture ever claims - a per-verifier "watch" stream:

- Verifier gains a lazily created non-blocking side stream `watch_` (under OnDevice(device_), as the verifier's own
  streams are created) and one intermediate event. Nothing ever captures `watch_`.
- In `commit_deferred` (verify.cpp:5053), after the commit graph launches on `cs_` (:5112) and before the dcommit
  event is recorded: record the intermediate event on `cs_` (safe outside any capture - commit_deferred runs on the
  serve thread, and every capture of `cs_` is a begin/end pair on that same thread, closed before commit_deferred
  can run: stage_batch's captures at verify.cpp:4757 and the window capture are sequential with it); have `watch_`
  wait it (cudaStreamWaitEvent - stream-ordered, no host wait); record the dcommit event on `watch_`.
- Every cudaEventSynchronize of a dcommit event (ConvStreams::run generate.cpp:2497, the serve thread's own
  verify.cpp:4919) then waits an event whose recording stream is never in capture mode - the wait is legal under
  both readings of HIP's rule (the event's last record never happens in a capture, and its stream never captures),
  which is what makes the fix robust against the open question 2.
- Same bytes, same completion order, same tokens: the watch event completes exactly when the commit does (stream
  ordering), and nothing else reads the event.

Size: ~25 lines in verify.cpp + the two members in verify.hpp. Not taken for 1.3.7: §4. The plan's other step-2
candidates are worse: a host-side completion flag means a graph node writing host memory (a capture-body change,
bigger); a retry-until-capture-ends in ConvStreams::run cannot help if the failed wait really poisons the capture
(the log's order - the restore error, then the capture-invalidated MMVQ - says it does), and a capture-state query
per event is unverified on HIP.

## 6. Tests run and their results (all off-card, CPU-only, one module at a time)

- arch_defaults_test (the plan's named test): built `g++ -std=c++20 -Wall -Wextra -I engines/qfn/include` over
  arch_defaults_test.cpp + arch_defaults.cpp - zero warnings - and run: "arch_defaults_test: OK", rc 0. The startup
  line now reads "saguaro: gfx12 (RDNA4): 6 exact speed switches on by default ...: _GDN_HEAD _GDN_PP _GDN_CONVL2
  _GDN_NOY _CVEC_FUSE _Q8_PACKED" - the four batch rows are gone from it. (The CMake target exists -
  engines/qfn/CMakeLists.txt:1854-1856; the direct build is how 699ad582e5 ran it too.)
- tools/check_non_linux.py: rc 0 - "30 of 31 source(s) checked, 1 skipped" (the skip is src/core/mtp.cpp's
  pre-existing ggml.h / no-llama.cpp-checkout one, unchanged).
- The plan's hipcc/nvcc -fsyntax-only clause: neither toolchain is on this host (checked - `which hipcc nvcc` empty,
  as the recent reviews found), and no device code changed: arch_defaults.cpp is pure host C++ (it compiled clean
  with -Wall -Wextra in the test build above), the rest is docs and a test. The repo's HIP syntax check
  (tools/hip_syntax_check.py) has no changed HIP source to check. The engine build itself (CUDA sm_75 + HIP gfx1201)
  is the manager's - listed in §8.
- Not run, per the plan's "run ONLY the test modules the plan names": nothing else. (tools/test_repeatable_switches.py
  was inspected, not run: it classifies switch NAMES, not defaults - the four switches stay classified, the change
  cannot affect it.)

## 7. The speed given back (the plan's ask)

The 1.3.7 RX 9070 XT CHANGELOG entry measured the WHOLE table together: "a lone chat 12 % faster, 30K reads 13 %
faster, two chats at once 2-5 % slower" (DFlash2 window cap + Q8_PACKED + the four batch rows). The four rows' own
share was never measured apart - 699ad582e5 left the "9070 XT stack A/B (solo + 2 chats, greedy tokens equal)" to
the manager's card run - so the exact figures given back are unknown; what is given back, precisely: the admission latency returns
to the pre-1.3.7 cost on RDNA4 - the checkpoint image's round trip through host memory per admission (the ~40-90 ms
figure is the 4-card split's; the single-card 9070 XT share is unmeasured), the ~116 per-copy syncs, the ~118 MB
zero-fill per dropped checkpoint, the ~112 MB checkpoint copy per admission. The entry's decode-side rows stay on:
SAGUARO_Q8_PACKED (the load-time repack - no stream/event interaction, it cannot join this race) and the DFlash2
window cap (bit-exact, a separate mechanism - gfx12_platform_defaults / the dflash2 load block). The 9070 XT A/B
that would price the four rows apart is the manager's (§8) - it was owed before this change and is owed after it.

## 8. The mortar repro and the manager's card list (no GPU was run here)

The repro (the plan's shape, made concrete): RX 9070 XT (gfx1201), ROCm 7.1, Qwen4-35B-A3B UD-Q4_K_XL, saguaro-qfn,
--batch 2 (two slots), --batch-mtp, --session-dir, the elastic/streamed K/V on (the crashing read staged 16.39 GiB
host->VRAM), 1.3.7 defaults (SAGUARO_GFX12_DEFAULTS unset). Traffic: two agent-like conversations - conversation A
decodes a long answer in slot 0 while conversation B (a >200K-token prompt, KV streaming) finishes its read into
slot 1; then a new request is admitted that reuses a slot checkpoint, so the admission's setup thread restores the
slot's turn checkpoint beside the decoding slot. Keep the expert cache under pressure (frequent give-backs drop the
host graphs - drop_host_graphs, verify.cpp:3478 - so the next window recaptures) to keep captures frequent; mortar
took ~5 h of agent traffic for one hit, so a clean short run proves nothing either way - run it long, or run the
state check (SAGUARO_KV_VERIFY) as b2a2c3360c's 132-mount validation did. Expected crash signature: "saguaro serve:
checkpoint restore: conversation snapshot synchronize: operation not permitted on an event last recorded in a
capturing stream" then "ERR verify layer N: native MMVQ launch: operation failed due to a previous error during
capture", engine exit 1.

The card list, in order:

1. Engine build on the card box: CUDA sm_75 and HIP gfx1201 (the change is host C++ only - a formality, but the
   build is where arch_defaults.cpp's new comment block and the test get compiled).
2. The 9070 XT start line: "saguaro: gfx12 (RDNA4): 6 exact speed switches on by default" naming _Q8_PACKED and not
   the four batch rows (the fix is live).
3. The mortar repro arms, long runs: (a) 1.3.7 defaults as shipped here (four rows off) - the crash should not fire
   (the odds argument, §2/§4: a clean run is weak evidence, a hit refutes the odds story); (b) the four rows set by
   hand (SAGUARO_CKPT_POOL=1 SAGUARO_SLOT_CKPT_MOVE=1 SAGUARO_SLOT_COPY_DIRECT=1 SAGUARO_SLOT_COPY_BATCHSYNC=1) -
   the 1.3.7-rc3 shape, where mortar crashed; (c) optionally a CUDA host with the four set by hand - the plan's
   step-4 question (§3) on real traffic.
4. The owed 9070 XT A/B (699ad582e5's, now also pricing this pullback): solo + 2 chats, greedy tokens equal, the
   four rows on/off - the §7 figures.
5. If 1.3.8 takes §5's watch-stream fix: the batch-commit path's exactness gate (greedy tokens equal on/off is
   trivially expected - no byte moves - but the deferred commit's completion ordering is new: the state check of
   §8's repro over a long run, and b2a2c3360c's 132-mount validation shape).

## 9. Open questions

1. The crash log itself: plans/q1/gfx12-ckpt-capture/crash-mortar-0017.log is not in the worktree or its history;
   the analysis runs off the plan's excerpt. The manager should confirm the log's lines match §1's reconstruction
   (in particular that the "checkpoint restore" line is the admission setup/read thread's - the two sites print
   identically - and that no third error precedes the pair).
2. HIP's exact rule: whether the wait is rejected because the event's stream is capturing at the WAIT (this
   report's reading, and the one that fits the log's order) or because the event's last RECORD happened inside a
   capture, and whether a rejected wait really poisons the open capture (the log's MMVQ line says it does). §5's
   fix is written to be correct under every reading; the question decides whether any retry-style fix could ever
   work (it decides none can, if the poisoning is real).
3. The four rows' speed share on the 9070 XT (§7) - unmeasured, the A/B is owed.
4. Whether the race ever fired on a CUDA host (the structural yes of §3 vs CUDA's runtime permitting the wait) -
   arm 3(c) of §8 would answer it on real traffic.
5. The base: this branch is off cde67168cb (1.3.7-rc1 tree); the plan names v1.3.7-rc5. Nothing in the racing path
   differs (§0), but the merge onto q1-rel-137 is the manager's, and the CHANGELOG bullet should land wherever
   1.3.7-final's notes are written.

## 10. Record

Commits on saguaro/q1-gfx12-ckpt-capture (each names its files; no attribution trailers):

- a96104b697 - step 1: scratch/gfx12-ckpt-capture/NOTES-cause.md (the cause at file:line, force-added past the
  gitignored scratch/, the house way cf. 202c5bca80).
- abcd5d0baf - step 3: arch_defaults.cpp + arch_defaults_test.cpp + CHANGELOG.md (the four rows out of the gfx12
  defaults; the test pins six rows and the four's absence; the changelog bullet).
- cc3923c1bc - step 3 (docs): docs/SETTINGS.md + NOTICE.md.
- (this report) - force-added past the shared info/exclude that names REPORT-*.md, the house way.

serve/qfn_engine.py untouched (no engine read changed - the generated-file rule is moot; engines/qfn/serve/server.py
untouched too). No locks, threads or stdout lines added (a defaults-table row removal; the startup line's count
changes, which is the fix's observable). No secrets; no paths outside the worktree; no GPU; no sub-agents; no
questions asked.