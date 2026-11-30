# REPORT - S8: DeepSeek parks and restores conversations off the serve thread, into preallocated buffers (parity audit item 11)

ref/AUDIT-engine-parity.md:200-202 and :283 score DS4 "partial": `slot_put`/`slot_take` run on the
request path with no background mover. Step 1's audit of that path (file:line, what it copies, where
it allocates, how long it holds the serve thread) is the first section below and stayed as it was
written; the change, the tests and the build follow.

Scope: `src/ds4/` and its tests only. No protocol line and no saved-conversation file changed.

## Step 1 - today's park / restore path (as committed in 2327479b5)

**Where it runs** (`src/ds4/ds4_main.cpp`, one thread serves every conversation):

| what | where | called from |
|---|---|---|
| park a conversation (`slot_put`) | :1091-1144 | :1579 (a prompt that does not continue the state: park, then take another back), :2392 (its elastic room going back to the pool), :2804 (its request ended, the pool ran short), :3417 (the parallel engine ended), :3424 (the engine ended) |
| spill a RAM slot to the folder (`slot_write_file`) | :1054-1089 | :1128 (past `SAGUARO_DS4_SLOT_CAP` / `_RAM_GB`), :3434 (the engine's end) |
| restore a conversation (`slot_take`) | :1152-1227 | :1601 (the same switch, right after the park) |
| a shared start kept / taken | :1261-1311 | :1618, the read's keep points |

**What a park copies** (`Impl::slot_save` `src/ds4/ds4_model.cu:11578`, sized by `slot_bytes` :11569):
the header (magic, `slot_identity()`, the position, the tokens at 4 B a token, the pictures' marks -
no pixels, no rows); **every layer's window ring** (`g.win * win_rb()` bytes, one device read
:11633) and the **compressors' partial groups** (`2 * ratio * hd * 4` bytes, :11642-11643); **each
KV source's compressed KV and index keys up to the position** (`pos / ratio` rows of
`ckv_rb() + ik_rb()`, :11663-11664 - the term that grows with the conversation, and the bulk of a
long chat's slot); the **restore points**, which are already host memory (:11670-11687); the end
magic. A tensor-parallel group saves the lead's copy (`slot_load` writes it back to every member).

**Where it allocated**: `out.assign(slot_bytes(pics.size()), 0)` (:11601) - the whole byte count,
freshly allocated *and zero-filled* on every park (the zero-fill is dead: every byte is written
after it), on top of `slot_put`'s empty `shared_ptr<vector>` (:1101). A spill adds the folder's
`.tmp` stream (:1067), and `slot_take` on a file slot reads the whole `.bin` into a fresh
`std::vector<uint8_t>` (:1180-1191) - the restore path allocated too, the plan's "a restore under
memory pressure can fail mid-way".

**How long it held the serve thread** (from the code; there is no GPU on this box to time it):
(1) `cudaStreamSynchronize(d.st)` a device, so every decode round still queued on every card drains
(:11623-11626); (2) the device->host reads above, all of them **blocking** `cudaMemcpy`s - the
serve thread stops for the PCIe transfer of the rings, the partial groups and every source's rows;
(3) the checkpoint memcpys; (4) for a slot past either RAM cap, the spill: the buffer through a
`.tmp` file and renamed, and the folder trimmed, before `slot_put` returns (:1066-1086).
Meanwhile nothing else moves: the loop is one thread, and the park sits inside `prompt_begin`
(:1579) *before* the next conversation's read, or between two decode rounds of the parallel
scheduler (:2804). A restore is the mirror image (`Impl::slot_load` :11697: per-device syncs
:11777-11780, blocking host->device copies :11799, :11819-11820, :11849-11853).

**What was already right and was not redone**: the RAM budget with an LRU spill (:889-901,
:1119-1129), the parked bytes published for the Monitor (`slot_publish` → `set_parked_bytes`,
:1002), the folder cap (`slot_trim` :1033), the in-place continue with no copy at all (item 12), and
`--parallel` giving every conversation its *own* rings, partial groups and KV rows (`alloc_seqs`
:10377, `seq_point` :11211) - which is what makes one conversation's park overlappable with
another's decode at all.

## What changed

**`src/ds4/ds4_park.hpp` (new)** - two pieces, no GPU runtime in the header (the pinning comes in as
two function pointers, the same shape `IoQueue`'s device jobs use in `ds4_pool.hpp`, so a fake copy
drives the whole thing in the unit test):

- `ParkPool` - the park buffers. One pool, its cap decided once. A size is rounded to a
  power-of-two class, so a conversation that grows a little between parks keeps the buffer it
  already has: the hot path allocates once a size class, not once a park. `hold()` / `copy_done()`
  count what may still touch a buffer; a buffer with `holds > 0` is never handed to the next park
  and never freed or unpinned. The cap bounds what the pool *keeps on hand* and, because locked RAM
  cannot be swapped out, what it *locks* in total (handed-out buffers included): past it a park's
  buffer is plain memory, pooled and held identically, only its copy is not asynchronous. `trim()`
  gives the idle ones back at the engine's end.
- `ParkMover` - one worker thread, jobs taken in push order, and the pusher applies every finished
  job itself. A finished job waits in the queue to be applied without holding up the jobs behind it
  (that stall is what the unit test caught - see Tests). `flush()` waits everything pushed ran;
  `ParkMover(false)` spawns no thread at all, which is what `SAGUARO_DS4_PARK_GB=0` gives you.

**`src/ds4/ds4_model.cu` / `.hpp`** - the capture, and the gates:

- `slot_save`'s body became `slot_write(p, total, pics, DevReads)`, where `DevReads` is either
  `SyncReads` (a device's stream drained, then `cudaMemcpy`: what it always did) or `QueuedReads`
  (the same bytes on each card's own `park_st`, behind an event recorded on the engine's stream, and
  an event per card after them). Both write the same bytes in the same order, so a conversation
  captured asynchronously reads back through the unchanged `slot_load` like one saved synchronously.
- `slot_size(pics)` gives the byte count first, so the buffer arrives ready;
  `slot_capture(dst, cap, pics, tok)` writes the pieces that live in host memory (identity,
  position, tokens, marks, restore points - the conversation that takes the model overwrites those,
  so they cannot wait) and returns with the rings, the partial groups and the rows still on their
  way, naming that set `tok`.
- A pending capture names the conversation it parked (`sq_bound`), because those are the device
  bytes its reads go on reading. `park_wait_bound()` - one relaxed load when nothing is pending -
  gates the four entry points that write a state over: `slot_load`, `reset`, `restore`, `rewind`.
  `park_wait(tok)` (any thread; refcounted, so the mover and the serve thread can wait the same
  capture and the last one out frees it) is when the *bytes* are the conversation's.
  `park_wait_all()` for the engine's end (`parks_n` is the count the gates read).
- `slot_identity()` is built once into `slot_id()`: it is the layout and the pack's file sizes, and
  since a park writes a slot it was an allocation plus a dozen `stat`s per park on the serve thread.
- `Impl`'s destructor drains each card's park stream *before* freeing what the copies read, then
  destroys the streams and events.

**`src/ds4/ds4_main.cpp`** - the serve loop hands the park over and goes on:

- `Slot`'s RAM bytes are the pooled buffer they were captured into (`buf`), with `data` kept for a
  park that could not be pooled (`slot_at` / `slot_n` read whichever it is), plus `parking` /
  `park_tok` (its copies in flight), `spilling`, and `uid` (a job outlives its slot).
- `slot_put` acquires the buffer and queues `slot_capture`'s token with the mover - it stops for the
  host-side pieces only - and the spill's `.bin` + `.meta` goes with it (`park_spill`, its path
  picked on this thread so the worker only ever writes a name it was given). Where a park cannot be
  pooled (no pool, no room, a card that could not make its stream) it falls back to the old
  synchronous `slot_save`, so a park is never lost.
- A conversation taken back while its copy lands is the one thing that waits (`slot_take`'s
  `park_wait`, timed in a stderr line). The model's own gate covers everything else.
- The caps are asked of the *live* view (`slot_count_live` / `slot_ram_live`: a spill already queued
  counts as gone), which is what stops one LRU pass spilling the whole set; a spill's bytes still
  count as RAM for the Monitor until they land.
- `park_apply()` - at the top of `slot_put` and `slot_take` - applies what finished, by uid: the
  notes, `slot_trim`, `slot_publish`, the buffer back to the pool, and a stray file deleted when its
  conversation was dropped mid-write. The engine's end flushes first
  (`park_mover.flush(); park_apply(); m.park_wait_all()`), then writes the RAM slots it has left the
  way it always did, then `park_pool.trim()`.
- What "no allocation per park" covers is the state's bytes - the buffer of hundreds of MB to a few
  GB that `slot_save` used to allocate and zero-fill every park (`slot_put`'s `make_shared<vector>`
  plus `out.assign`). The slot's own small vectors still allocate: its tokens, `check_positions()`,
  the picture marks, and a spill job's copy of those for the `.meta`. They are MB-scale at most and
  they existed before; pooling them is a different change.
- `park_on` comes from `SAGUARO_DS4_PARK_GB` (default: `SAGUARO_DS4_SLOT_RAM_GB` when it is set, else
  2 GB; 0 turns the park back into what it was, with no thread spawned), and the engine's last stderr
  line counts the conversations it set aside with their card reads queued - the card test's evidence
  that the off-thread path ran.

**Protocol and file format**: nothing in `READY`/`GEN`/`PP`/`T`/`DONE`/`STAT`/`ERR`/`VRAM`/`NOTE`
changed shape, and no line the server parses was touched. Of the session notes, `saved a N-token
conversation (X GB in RAM in T s); %d in RAM, %d in <dir>` keeps its exact wording with T now the
time this thread spent, and the RAM-budget line, the folder-trim line and the
`took back a ... conversation` line are unchanged; one new line tells a spill's finish
(`a parked conversation went to the folder (X, written in T s)`), and `serve/server.py:2350, 2455,
2698` take `NOTE` lines as text. The `.bin` (DS4SLOT2) and `.meta` (DS4META3) bytes are unchanged -
`slot_write_bytes` is the same writer, and a slot captured asynchronously loads through the
unchanged `slot_load`.

## The host-memory rule, and how it is guaranteed

P125z2's lesson, as the other engines' P125z work records it: bytes a queued GPU copy may still read
or write are never freed or unregistered until that copy completes. Three separate mechanisms
guarantee it here, one per kind of memory:

1. **the host buffer** (pinned RAM): `slot_put` calls `park_pool.hold(buf)` before the mover can
   report anything, and the buffer is only ever handed to another park, `std::free`'d or
   `cudaFreeHost`'d from a path that requires `holds == 0` (`acquire` reads the idle list, which
   `settle()` only fills once the count reached nought; `release()` with a non-zero count defers into
   state 2, and `copy_done()` is what settles it). The worker reports the copies done *after*
   `Model::park_wait(tok)` returned (the device said so) and, for a spill, after its own write of
   the buffer finished - the write is queued against the buffer by a second `hold()` in
   `park_spill`, so a slot dropped mid-write cannot have its bytes unpinned under the writer.
   `ParkPool::pinned()` counts what is locked, and the destructor only unpins buffers the counts
   have released. The unit test pins all of this with a fake copy.
2. **the device bytes the copies read** (the parked conversation's rings, partial groups and rows):
   every pending capture is tagged with the conversation it parked, and the four entry points that
   write a state over (`slot_load`, `reset`, `restore`, `rewind`) wait that conversation's pending
   captures first - `--parallel` gives each conversation its own buffers, so another conversation's
   decode is untouched and keeps running; in solo mode there is one conversation, so the tag makes
   every wait cover everything, which is what correctness needs there. Elastic room is already
   guarded the same way upstream: `seq_release` synchronises every device before it unmaps rows
   (`ds4_model.cu:11176-11179`), and a park of that conversation is waited by the `reset()` on its
   way in.
3. **unregistering**: the pool unpins with `cudaFreeHost` only through `free_mem`, which is reached
   from `settle()` (holds 0 by construction), `trim()` (idle list: holds 0), and the destructor,
   which the engine runs after `park_mover.flush()` and `park_wait_all()` - the mover thread is
   joined before the pool and the model are destroyed (declaration order in `serve()`), so no copy
   and no writer is in flight by then. `Impl`'s destructor drains each park stream before it frees
   the buffers those streams read.

## Files

- `src/ds4/ds4_park.hpp` - new: `ParkPool`, `ParkMover`.
- `src/ds4/ds4_model.hpp`, `src/ds4/ds4_model.cu` - `slot_size`, `slot_capture`, `slot_write` +
  `SyncReads` / `QueuedReads`, `Park` registry, `park_wait` / `park_wait_bound` / `park_wait_all`,
  the gates in `slot_load` / `reset` / `restore` / `rewind`, `Dev::park_st` / `park_go`, `slot_id()`.
- `src/ds4/ds4_main.cpp` - the pool and the mover in the serve loop, `Slot`'s new fields,
  `slot_put` / `slot_take` / `slot_drop` / `slot_write_file` as above, `park_spill` / `park_apply`,
  the engine's end.
- `tests/ds4_park_test.cpp` - new: 10 checks over the pool and the mover.
- `CMakeLists.txt` - `ds4_park_test` registered beside the other ds4 CPU tests
  (`maya_warnings` + `Threads::Threads`).
- `scratch/build-s8-ds4-park/`, `scratch/*{.log}` - the build dir and the logs (scratch, untracked).

## Build and tests

- Configure: `cmake -S . -B scratch/build-s8-ds4-park
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75
  -DMAYA_ENABLE_CUDA=ON -DMAYA_BUILD_TESTS=ON` (a new scratch dir, as the plan asks).
- `cmake --build scratch/build-s8-ds4-park --target maya-ds4` → `saguaro-ds4` built and linked for
  `compute_75,sm_75` (checked in `CMakeFiles/maya-ds4.dir/flags.make`), **no new warnings**: the
  47 in the log are all pre-existing (`src/core/weights.cpp:144`, `ds4_kernels.cu`'s unreferenced
  helpers). `scratch/build-s8-ds4-park/saguaro-ds4 --version` runs (`maya-ds4 1.2.5-dev`).
- `python tools/check_hip_compat.py` → "every CUDA name and header the HIP build compiles has a
  mapping, and no inline PTX". Every runtime call this change adds
  (`cudaStreamCreateWithFlags`, `cudaEventCreateWithFlags`, `cudaEventRecord`,
  `cudaEventSynchronize`, `cudaEventDestroy`, `cudaMemcpyAsync`, `cudaHostAlloc`, `cudaFreeHost`) is
  already used by this target and mapped in `include/maya/hip_compat/cuda_runtime.h`.
- **`tools/hip_syntax_check.py` could not be run here**: it needs ROCm's clang and this box has none
  (`FileNotFoundError: /opt/rocm/llvm/bin/clang++ not found`), the same gap the S5 report records.
  The HIP-facing risk is therefore the compiler's, not the mapping table's, and it is unverified.
- `ds4_park_test` (new, the plan's pool unit test): **all passed** - reuse across parks (the same
  bytes come back, no allocation for the second park), least-waste size class, the held buffer
  neither reused nor freed nor unpinned while a copy is pending (and held once for the copies, once
  for the spill's writer), the cap and the over-cap one-off, pinning inside the cap with a pin that
  fails still parking, the locked total bounded by the cap, `trim()` leaving a pending buffer alone,
  a park and its spill end to end with the copy on another thread, and `ParkMover`'s order, `ok`
  flags and `flush()`.
- The existing ds4 test modules, run one at a time in that build dir - **25/25 OK, rc 0**:
  `ds4_park_test`, `ds4_marks_test`, `ds4_watchdog_test`, `ds4_logprobs_test`,
  `ds4_prompt_mem_test`, `ds4_multi_attn_plan_test`, `ds4_path_policy_test`, `ds4_tp_kind_test`,
  `ds4_prefill_stats_test`, `ds4_pcie_test`, `ds4_ram_slice_test`, `ds4_draft_placement_test`,
  `ds4_ablate_test`, `ds4_cpu_flow_test`, `ds4_cpu_prepare_rows_test`,
  `ds4_cpu_prepare_stub_test`, `ds4_engram_reader_test`, `ds4_iq1_rows_test`,
  `ds4_iq512_rows_test`, `ds4_iq_avx1_rows_test`, `ds4_iq_host_test`, `ds4_markov_q8_test`,
  `ds4_mx_rows_test`, `ds4_packinfo_test`, `ds4_store_test`.
- `ds4_copy_cache_windows_test` is not a target in this configuration (no `make` rule), and
  `ds4_gguf_test` / `ds4_multi_attn_test` / `ds4_peer_allreduce_test` link the GPU runtime: no card
  here, so they were not run. No server was started and no GPU was touched.
- **What is NOT covered here**: everything CUDA-shaped - the queued `cudaMemcpyAsync`s landing in
  the right bytes, the park streams' event ordering against the engine's stream, the
  `park_wait_bound` gate under real overlap. There is no card on this box, so that part is compiled
  and reviewed, not run. The manager's card test is exactly the case it needs: a park beside a
  decoding chat (two conversations alternating under `--parallel`, and solo with
  `SAGUARO_DS4_PARK_GB` at its default and at 0).

## Commits

- `2327479b5` step 1: this report's audit of today's path.
- `3f1855482` step 2: `ds4_park.hpp` - `ParkPool`, `ParkMover`.
- `eb9e5a030` step 3: the model's `slot_size` / `slot_capture` / `slot_write` and the `park_wait`
  gates (`park_wait_bound` in `slot_load` / `reset` / `restore` / `rewind`, `park_wait(tok)`,
  `park_wait_all`, the destructor's drain, `slot_id()`).
- `f08701fe6` step 4: the serve loop's pool, mover, `park_spill` / `park_apply` and slot bookkeeping.
- `7a348fbca` step 5: `tests/ds4_park_test.cpp` + the CMake entry (and the mover's front-of-queue
  stall the test caught; `ParkPool` / `ParkMover` comments and the settle fix went with it).
- `b05d27a9f` step 6: the cap bounds what is *locked*, `ParkMover(bool start)`, the test's new check.
- `04f076a25`, `c47542fed`: the spill apply's null-buffer guard, the `find_if` guard, and
  `park_landed` -> the serve loop's own off-thread count.
- this report.

## Open questions

1. **A spill's bytes count as gone for the caps but are still in RAM** until its write lands, so the
   RAM high water sits above `SAGUARO_DS4_SLOT_RAM_GB` by the buffers whose writes are in flight (a
   park queues one spill, so one at a time in practice). Counting them instead made the cap pass
   spill every conversation it held, because nothing left the budget until the write was applied.
2. **The pool's default cap (2 GB with no `SAGUARO_DS4_SLOT_RAM_GB`)** is a guess at "a cap from the
   existing RAM budget" when there is no budget. It bounds what is *locked*, not what is pooled: a
   park bigger than it uses plain memory and its copy lands synchronously (still off-thread for the
   spill). If the card shows that being hit in practice, the default is the number to change.
3. **`SAGUARO_DS4_PARK_GB=0` is the byte-identical escape hatch** (no thread, `slot_save` as
   before), but it is not *proven* byte-identical here: `slot_identity()`'s cache is shared by both
   paths, and the park NOTE's seconds now measure less work. Nothing else moves.
4. **`prefix_keep` (a shared start kept apart) still copies synchronously with its own allocation**
   (:1261-1293). It is a park of a different kind and the plan's item is the conversation park;
   making it use the same pool is a small follow-up.
5. **The restore path still reads a folder slot into a fresh vector** (`slot_take`, :1180-1191). The
   pool could serve that read-back too (its buffers are exactly this size class); left alone to keep
   this change to the park, as the plan scoped it.
6. **The note the manager will see first** is `waited N ms for a park still landing` on stderr: if
   it shows up at all, the park's copy outlasted the conversation's stay away, which is the case
   that used to block every other conversation instead. The park NOTE's seconds figure is the other
   one to read: it is this thread's share now, so a long copy no longer shows up there.
7. **The pool's size is not reported anywhere.** QFN names its park pool in INFO (`park_pool=`,
   the audit's item-11 evidence); adding a field to ds4's INFO line would change an existing
   protocol line, which step 4 forbids, so the cap only appears in `SAGUARO_DS4_PARK_GB`. If the
   Monitor should show it, that is the call to make - `parked=` already moves with the parks.
8. **`SAGUARO_DS4_PARK_GB` is not in `docs/SETTINGS.md`**, where the other slot knobs are
   (:1799). The plan scoped this change to `src/ds4/` and its tests, so the docs row is left for the
   docs chain rather than written here.
9. **`parked=` and the VRAM beat** are untouched: `slot_publish` still runs on the serve thread at
   every park, drop, spill and apply, so the Monitor's Context panel sees a parked conversation as
   soon as it is queued (its bytes exist then, in the buffer being filled) rather than when the copy
   lands. Judged right; say so if it is not.
