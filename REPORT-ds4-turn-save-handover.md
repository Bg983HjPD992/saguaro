# REPORT-ds4-turn-save-handover.md

Port QFN's turn-save handover to DS4 (base int-1310d). Plan: PLAN-ds4-turn-save-handover.md.

## 0. Verdict

**The port is a no-op on this base: DS4 already has both behaviours the plan asks to port, and the two questions
task 1 asks answer "no" to both failure modes.** No engine code changed.

- **DS4 does not write every turn immediately.** It has no per-turn save path at all. Its persistence is
  slot-based: the state is captured into a RAM slot when a conversation leaves the model (`slot_put`), and the
  folder write happens only when the LRU slot leaves RAM (the cap loop's evict) - on a background writer, after
  the write-behind delay (`SAGUARO_TURN_SAVE_DELAY_S`, 120 s by default, QFN's own switch name, read through
  `turn_save_delay_s()`). The engine's end flushes the writer within the exit budget.
- **A resumed conversation does not wait on an in-flight save.** A slot whose write is in flight keeps its RAM
  copy (`SlotState::writing`); `slot_take` loads the state from that RAM copy and claims the write key only at
  the end - a queued write is dropped, a running one is stopped at its next block (a bounded cancel-ack wait,
  past the state's load). The resume never reads the save's file.

The plan's step 2 said "behind the same setting names QFN uses where possible": the delay already sits behind
QFN's name (`SAGUARO_TURN_SAVE_DELAY_S`, shared through `maya::program::turn_save_delay_s()`), and the handover
is switchless logic in both engines (QFN's `TurnHold`/`land_turn`; DS4's slot hand-back), so there was nothing
to re-name. The run added the plan's step-3 CPU test with a fake save dir
(`tests/ds4_turn_save_handover_test.cpp`, four scenarios pinning the delay and the handover) plus its CMakeLists
registration, and ran the save-path CPU suite. An independent prior brief on a different branch (231a454bdd,
`saguaro/q1-ds4-turn-save`, "Brief 5 drops to present, no code changed") reached the same conclusion; this run
re-verified it against this tree (int-1310d) with the citations below.

## 1. Task 1 - the code read: DS4's conversation saves vs QFN's

### 1.1 The QFN reference (what the plan asked to port)

**The delayed turn save (1.3.6, "120 s turn-save delay default").** QFN captures every finished turn and queues
a turn-save job with a due in the future - `engines/qfn/src/core/session_dir.cpp:612` (`write_turn`):

```cpp
job.due = std::chrono::steady_clock::now() + o_.turn_save_delay;   // (delay 0 - today: due at once)
```

The 120 s default - `engines/qfn/src/program/generate.cpp:19957-19959`:

```cpp
// a turn's save waits 120 s and is dropped when the conversation goes on first: ~1/5 of the writes on
// mangonel's real traffic (save-tuning replay, 12-11); SAGUARO_TURN_SAVE_DELAY_S=0 writes every turn
so.turn_save_delay = std::chrono::seconds(120);
```

(the env parse, `session_dir.cpp:155-158`: `SAGUARO_TURN_SAVE_DELAY_S`, `atoll`, `<= 0` or garbage -> 0). The
writer waits the delay out - a not-yet-due save does not hold the writer (`session_dir.cpp:490-495`):

```cpp
// save-tuning (SAGUARO_TURN_SAVE_DELAY_S): a write-behind save waits out its delay - a not-yet-due
// one does not hold the writer (a background write whose own delay ran goes first) and the writer
// waits for the delay instead of spinning.  (delay 0 - today: due at once, written as before.)
if (flushing_ || turn_jobs_.front().due <= now) {
    turn_write(lk);
    continue;
}
```

A conversation that goes on in place drops the write-behind save - the RAM copy serves (`cancel_turn`,
`session_dir.cpp:618-641`; `TurnHold::begin`, `generate.cpp:13201-13204`):

```cpp
void begin(int64_t at) {   // a request goes on in place from `at`
    if (dir && track) dir->cancel_turn(track.get(), "went-on", true);   // (save-tuning: the write-behind save is stolen)
    dirty = std::min(dirty, at); adopt_clear();
}
```

CHANGELOG 1.3.6 (`CHANGELOG.md:326-329`): "**Qwen4 and Flash-Next write far less to the disk:** a finished turn
is saved 120 s later, and not at all when the chat goes on first (its next save covers both)...
`SAGUARO_TURN_SAVE_DELAY_S=0` saves every turn at once again."

**The turn-save handover (1.3.7-rc9, "turn-save handover fix"; commits 587cffb2b8 + b6c4b9bbd9, merged into this
history via cf4d947d3f "int-138b base: merge v1.3.7-rc9").** The rc8 bug, in 587cffb2b8's own message: "1.3.7-rc8
lost every conversation rotated out of a batch slot within the 120 s write-behind delay: persist_slot trusted the
queued turn save ('turn save in flight: no write'), then TurnHold::reset() cancelled it as 'went away' - nothing
parked, nothing on disk, its next turn read from 0 (1,485 drops in 3 h on mangonel...)". The fix distinguishes
why the place lets go (`TurnHold`, `generate.cpp:13166-13219`):

```cpp
void reset() {   // another conversation, or the place starts over: what is queued lands now
    if (dir && track) dir->land_turn(track);
    forget();
}
void reset_parked() {   // the conversation was parked and its image handed to the writer
    if (dir && track) dir->cancel_turn(track.get(), "parked");
    forget();
}
void reset_for(const std::vector<int32_t>& next) {   // a whole capture of `next` follows at once
    const bool same = !ids.empty() && ids.size() <= next.size() && std::equal(ids.begin(), ids.end(), next.begin());
    if (same && dir && track) { dir->cancel_turn(track.get(), "superseded"); forget(); }
    else reset();
}
```

`land_turn` (`session_dir.cpp:903-927`) moves the track's queued saves to the front, due now - the other places'
saves keep their delay:

```cpp
// the track's saves go to the front, in their order, due now; the other places' saves keep their delay
// (the writer takes the front only: a save left behind a not-yet-due one would wait out that one's delay)
...
std::snprintf(b, sizeof b, "turn save (%s) lands now: its place is taken (%zu queued, %.0f s before its delay)", ...);
```

and the evict path lands the in-flight save instead of writing (`generate.cpp:19624-19631`):

```cpp
// (its queued turn save lands now: the handover's TurnHold::reset would drop a write-behind
//  save, and the conversation would then be neither parked nor on disk - the 0-reused turns)
if (sdir->land_turn(hold.track)) {
    std::fprintf(stderr, "saguaro batch: slot %d's conversation turn save in flight: it lands now, "
                     "no write (%s)\n", b, why);
```

CHANGELOG 1.3.7 (`CHANGELOG.md:239-243`): "**Fixed: with more conversations than slots, a conversation that left
its slot could be neither parked nor saved, so its next turn read the whole conversation again.** A turn save
waiting behind the 120 s write delay was treated as already written when another conversation took the slot, then
cancelled; now the taken slot's queued save is written at once (only that slot's; the others keep their delay),
and a cancel on a conversation that goes on in place keeps its purpose. Since 1.3.6."

### 1.2 DS4's conversation saves on this base

**The switch.** The plan names `STRATA_DS4_SLOT_KEEP`; the tree's switch is `SAGUARO_DS4_SLOT_KEEP` (the house
prefix is `SAGUARO_`; there is no `STRATA_`-prefixed env in this tree) - `src/ds4/ds4_main.cpp:1057-1058`:

```cpp
const char* slot_keep_env = std::getenv("SAGUARO_DS4_SLOT_KEEP");
const bool slot_keep = slot_keep_env == nullptr || std::atoi(slot_keep_env) != 0;   // (on unless told 0)
```

**The save path is slot-based; there is no per-turn save.** Three pieces:

(a) The capture into a RAM slot happens when a conversation leaves the model - `slot_put`
(`ds4_main.cpp:1383`), called from `prompt_begin` (`:1952`) when the prompt does not continue the conversation in
the model, and at the engine's end. The capture (the state copied out of the cards) is on the serve thread - the
inherent part, named by the stall watch (`:1389-1390`). An unchanged state is refused ("it is already set aside",
`:1398-1401` - DS4's counterpart to QFN's evict-skip-saved). Earlier states of the same conversation are
superseded by dropping them (`:1405-1408`, `slot_drop` claims a writing slot's key first - DS4's counterpart to
QFN's `reset_for` "superseded").

(b) The folder write happens when the LRU slot leaves RAM - the cap loop inside `slot_put`
(`ds4_main.cpp:1419-1426`):

```cpp
while (true) {   // past either cap: the least recently used conversation in RAM to the folder, or gone
    int ram = 0, disk = 0;
    slot_table.count(ram, disk);
    const bool over_bytes = slot_ram_budget > 0 && ram > 1 && slot_table.ram_bytes() > slot_ram_budget;
    if (ram <= slot_max && !over_bytes) break;
    const size_t lru = slot_table.lru_ram();   // (writing slots are skipped: their write is in flight)
    if (lru == SIZE_MAX) break;
    slot_submit(lru);
}
```

`slot_submit` (`:1335`) hands the job to the BgWriter (`SAGUARO_DS4_SLOT_BG`, on) and marks the slot `writing`;
the slot keeps its RAM copy until the write's result is drained (`ds4_slots.hpp:10-13`):

```
//   * writing - a folder write is in flight on the BgWriter: `wkey` is its key, `wpath` the file it writes, and the
//               RAM copy is STILL held (the RAM count and the folder's byte budget count it until the write's
//               result is drained ...).  The cap loop never picks one: a slot whose write is in flight is not resubmitted.
```

The folder's room plan never evicts a writing slot (`ds4_main.cpp:1214`: `if (s.data) continue;   // (a RAM or
writing slot: no file yet ...)`), so an in-flight save is never dropped out from under its conversation.

(c) The delay - the BgWriter is made with QFN's switch (`ds4_main.cpp:1725-1737`):

```cpp
// (bl11: one background writer per engine - the folder writes of the slots that leave RAM go to it instead of
//  the serve thread (slot_submit).  The delay (SAGUARO_TURN_SAVE_DELAY_S, maya::program::turn_save_delay_s(),
//  120 s by default): a slot's write waits out the delay, so a conversation taken back inside it is claimed -
//  the queued write is dropped and the RAM copy serves (slot_take) - and =0 writes every slot at once again.
...
if (slot_max > 0 && slot_bg) {
    maya::program::BgWriter::Options bo;
    bo.delay_s = maya::program::turn_save_delay_s();
    ...
}
```

and `turn_save_delay_s` (`include/maya/program/bg_writer.hpp:80-87`) is QFN's parse with the same default:

```cpp
inline double turn_save_delay_s() {
    const char* v = std::getenv("SAGUARO_TURN_SAVE_DELAY_S");
    if (v == nullptr) return 120.0;
    const long long s = std::atoll(v);
    if (s <= 0) return 0.0;
    constexpr long long kMaxDelayS = 7 * 24 * 3600;   // (a week: past it the due's nanosecond cast overflows)
    return s > kMaxDelayS ? (double) kMaxDelayS : (double) s;
}
```

At the engine's end every RAM slot is submitted and the writer is flushed within the exit budget
(`ds4_main.cpp:4020-4041`: `flush_until(deadline, "exit")`, past which `drop_queued()` - "what is on disk stays
what the last write left").

**The handover - the slot hand-back.** `slot_take` (`ds4_main.cpp:1475`) takes a kept conversation back into the
model. A writing slot is taken back from its RAM copy (`:1499`):

```cpp
if (ram) back = m.slot_load(data->data(), data->size(), (int64_t) whole_len, e, &marks);
```

and the in-flight write is resolved only at the end, past every use of the slot index (`:1529-1534`):

```cpp
if (writing && slot_bgw != nullptr) {   // (bl11: resolve the write in flight now, past every `best` use)
    if (slot_bgw->claim(wkey))
        slot_commit(best, wpath);
    else
        slot_table.to_ram(best);
}
```

`claim` (`bg_writer.hpp:198-221`): "a queued write of it is dropped; a running one is cancelled - it stops at its
next block ... - and waited for until it has stopped"; it returns whether the file is already complete. So: a
queued write is dropped (the RAM copy serves); a running write is stopped at its next 8 MiB block (the engine's
`slot_write_job` polls the cancel flag per block, `ds4_main.cpp:1268-1272`) and removes its `.tmp`; a write that
already landed is kept and the slot commits to its file. `prompt_begin` drains finished writes before it touches
any state (`:1894`: `slot_drain();   // (bl11: the background writes that ended commit before this request's
state is touched)`).

**The restore points / the resume read.** A slot keeps `cks` - the positions short of its end it can be taken
back at (`ds4_slots.hpp:53-55`); `slot_best` (`ds4_main.cpp:1454`) picks the deepest checkpoint the prompt still
agrees with, so a re-rendered history resumes mid-conversation instead of from 0. A conversation whose state is
on disk (a `disk` slot) is read on the restore pool's thread - `maya::restore::Restores`
(`include/maya/program/restore.hpp`), "the request that wants a conversation waits for its own read and nothing
else does" (`restore.hpp:9-10`); `restore_wait` (`ds4_main.cpp:1548`) posts the read ahead and the request is set
aside (`Deferred`) until it lands (`:3961-3968`). That read is of a complete file - it is not a wait on a pending
save.

### 1.3 The two questions, answered

**Does DS4 write every turn immediately? NO.** DS4 has no per-turn save path. The folder write happens on evict
(the LRU slot leaves RAM past `SAGUARO_DS4_SLOT_CAP` / the RAM-byte budget) and at the engine's end - on the
BgWriter thread, after the 120 s delay. A conversation that stays within the cap is never written per turn; a
conversation set aside and then evicted has its write wait out the delay. This is even lazier than QFN's delayed
turn save (which is per-turn); the 120 s window serves the same purpose - a chat that comes back inside the
window is served from RAM and its queued write is dropped. CHANGELOG 1.3.7 (`CHANGELOG.md:210-216`) documents it
as shipped for the Maya engines, DeepSeek (DS4) named: "**The Maya engines (GLM, DeepSeek, Hy4, Inkling 2, Ling,
MiniMax-M3) wait 120 s before writing a chat's save** (`SAGUARO_TURN_SAVE_DELAY_S`; `0` writes every save at
once): a chat that goes on or comes back within the window never pays for a write its next turn would have stolen
- where the engine can serve the chat from RAM the queued write is dropped, where the file is the only copy a
chat that comes back has its write urged instead...".

**Does a resumed conversation wait on an in-flight save? NO.** A writing slot's state is loaded from its RAM copy
(`slot_take`, `:1499`) - never from the file - and the write key is claimed only after the state is back in the
model (`:1529-1534`). A queued write is dropped at once; a running write is stopped at its next block (a bounded
cancel-ack wait, `bg_writer.hpp:209-212`) and its `.tmp` removed; a landed write is kept. The disk-slot resume
reads a complete file on the restore pool, waiting for its own read only - not for any save. The one wait that
exists (the cancel-ack of a running write) is past the state's load and bounded by one block's write time; QFN's
own handover has the same shape (`session_dir.hpp:173-177`, quoted in `bg_writer.hpp:17-19`).

## 2. Task 2 - the port verdict: already present, no code changed

Every QFN handover case has a DS4 counterpart, or is moot because DS4's save model differs:

| QFN (1.3.6 / 1.3.7-rc9) | DS4 on this base |
|---|---|
| per-turn capture queued with `due = now + delay` (`session_dir.cpp:612`), default 120 s (`generate.cpp:19959`) | no per-turn save; the slot's folder write is queued on evict (`slot_submit`, `ds4_main.cpp:1335`) with `delay_s = turn_save_delay_s()` (`:1734`), default 120 s (`bg_writer.hpp:82`) - the same switch name |
| a not-yet-due save does not hold the writer (`session_dir.cpp:490-495`) | the BgWriter waits the due out (`bg_writer.hpp:370-373`); the slot keeps its RAM copy meanwhile |
| `begin`: goes on in place -> the write-behind delta is dropped, "went-on" (`session_dir.cpp:618`, `generate.cpp:13201`) | moot: a conversation that goes on in place never left the model, so no save was queued for it; its slot is untouched |
| `reset`: leaves unparked -> the queued save LANDS now (`land_turn`, `session_dir.cpp:903`; `generate.cpp:13206`) | no land needed: the slot keeps its RAM copy until the write lands (`ds4_slots.hpp:10-13`); the room plan never evicts a writing slot (`ds4_main.cpp:1214`); the cap loop never resubmits it (`ds4_slots.hpp:100-107`) - the save always lands, and a take-back inside the delay is served from RAM with the queued write dropped (`slot_take`, `:1499`, `:1529-1534`) |
| `reset_parked`: parked -> the queued save is dropped, "parked" | moot: DS4 has no park (parking is QFN's mechanism); the slot's set-aside IS the RAM copy |
| `reset_for` same conversation -> dropped, "superseded" | `slot_put` supersedes earlier states of the same conversation by dropping them, and `slot_drop` claims a writing slot's key first (`ds4_main.cpp:1405-1408`, `:1180-1186`) |
| evict-skip-saved: skip the evict write when the file already holds these ids (`already_saved`, `session_dir.cpp:888`) | `slot_save` refuses an unchanged state ("it is already set aside", `ds4_main.cpp:1398-1401`) |
| `land_turn` logs a landing once (`b6c4b9bbd9`) | the BgWriter's claim reports nothing for a dropped/cancelled write (`bg_writer.hpp:45-48`, `:405-409`) - the caller knows from claim's return |

**Setting names.** The delay is already behind QFN's name: `SAGUARO_TURN_SAVE_DELAY_S`, read by
`turn_save_delay_s()` and shared by DS4 (and GLM, Hy4, IK2, Ling, MM3) - `docs/SETTINGS.md:2417`: "The Maya
engines (GLM, DS4, Hy4, IK2, Ling, MM3) read the same key through one parse (`turn_save_delay_s()`,
`maya/program/bg_writer.hpp`) and default to 120; their saves are whole files, so a queued save is dropped when
the conversation goes on and the engine can serve it from RAM (DS4's slot hand-back, IK2's unpark, Ling's points
the conversation goes past), and a chat that comes back has its queued write urged instead (GLM, Hy4, MM3 - the
file is the only copy there...)". The handover is switchless in both engines, so there is no name to share. The
DS4 slot-save switches keep their own names (`SAGUARO_DS4_SLOT_KEEP` / `_CAP` / `_BG` / `_RAM_GB` / `_MIN`,
`docs/SETTINGS.md:2028-2036`) because they are a different mechanism (whole-slot capture vs QFN's per-turn delta
save behind `--session-dir`); QFN's master `SAGUARO_TURN_SAVE` is documented as QFN-only ("with a
`--session-dir`", `docs/SETTINGS.md:2412`) and was not wired into DS4 (open question 5).

**Why DS4 needs no `land_turn`.** QFN's rc8 bug existed because a turn save was the only copy of an evicted
conversation's state once its RAM was gone - so the queued save had to land. DS4's writing slot never lets the
RAM copy go until the write lands (or is claimed back), so there is no window in which an evicted conversation
has neither RAM nor disk: the save either lands (the RAM copy goes with the commit) or the conversation stays in
RAM (the take-back claims the write). The handover the plan describes - "a resume during a pending save takes the
in-memory state, never waits on or re-reads the file" - is DS4's `slot_take`, and it is stricter than QFN's:
QFN must write the queued save on an unparked leave; DS4 drops it entirely when the conversation comes back.

**Prior art.** 231a454bdd (`saguaro/q1-ds4-turn-save`, a different base, not an ancestor of this HEAD) reached
the same verdict independently: "DS4's saves are already non-blocking, so the plan's decision rule fires and
nothing is built... a conversation taken back inside the delay claims its queued write with the RAM copy serving
... QFN's land_turn has no counterpart to port because DS4's take-back never waits on a file." This run re-verified
every citation against int-1310d.

## 3. Task 3 - the CPU tests (fake save dir), run one at a time

All CPU-only, no GPU, no engine, no nvidia-smi. Built standalone the house way
(`g++ -std=c++20 -Wall -Wextra -Werror -pthread -I include`), run with `TMPDIR=scratch/tmp` so the fake save dirs
land under `scratch/` (restore_test's temp dir is CWD-based, so it was run with the working directory at
`scratch/`).

- **`tests/ds4_turn_save_handover_test.cpp` (NEW, this run; 279 lines)** - the plan's step-3 test, four scenarios
  against a real `BgWriter` and a real (temp-dir) folder:
  1. the write-behind delay: the folder sees nothing while the job is queued; the write runs on the writer thread
     (never the caller's); the file lands complete at its due and the slot commits (RAM copy gone).
  2. the handover during the delay: the take's claim before the due drops the queued write; the save dir NEVER
     sees the file (not even its `.tmp`, checked after sleeping well past the due); the RAM copy serves (slot RAM
     again, bytes intact, `lru_ram` may pick it); nothing is reported.
  3. the handover during a running write: the claim lands mid-write; the write stops at its next block and removes
     its `.tmp`; the dir stays empty; the RAM copy serves.
  4. the boundary: a claim after the write LANDED keeps the file (claim true - only a PENDING save is dropped;
     QFN indexes a landed file the same way, `session_dir.cpp:457-460`) and the slot commits to it.
  - build rc 0 (zero warnings under -Wall -Wextra -Werror); run: `ds4_turn_save_handover_test: OK`, rc 0.
  - registered in `CMakeLists.txt` (+10 lines, inside the `MAYA_BUILD_TESTS` block, the `ds4_slots_test` pattern:
    include dir, `maya_warnings`, `Threads::Threads`, `add_test`). The full cmake configure needs the GGML dir this
    worktree lacks (int-1310d used `scratch/llama.cpp` for `MAYA_GGML_DIR`), so the standalone build is the
    verification here; the manager's engine build compiles it via ctest (open question 6).
- **`tests/bg_writer_test.cpp`** (existing): build rc 0; `bg_writer_test: OK`, rc 0. 13 scenarios - the delay
  drops a claimed job, claim cancels a running job, the held-bytes cap, flush_until/drop_queued, drain_done,
  wait(), the destructor's flush, done() on the writer thread, a failed write, resubmit-replaces, urge, wait()'s
  urge not lost, and scenario 13 pinning `turn_save_delay_s()`: unset -> 120.0, 0/negative/garbage -> 0.0, a
  positive value -> that many seconds, past a week clamped.
- **`tests/ds4_slots_test.cpp`** (existing): build rc 0; `ds4_slots_test: OK`, rc 0. The slot table's state rules
  against a real BgWriter and a real folder: ram -> writing -> disk, the cap loop's pick skipping a writing slot,
  take while writing (claim stops the write, the RAM copy stays), take after the write finished (claim true, the
  slot commits), drop while writing (claim first), a failed write's slot drops, a disk slot at startup, and the
  room plan's index re-find (`index_of`).
- **`tests/restore_test.cpp`** (existing): build rc 0; `restore_test: ok (4 engines)`, rc 0. The restore pool:
  the read runs on the worker thread, the request waits for its own read and nothing else, reap order, notify and
  flush, the read-ahead cap and its reposts - per engine (GLM, DS4, IK2, MM3).

These four are the plan's step-3 "CPU tests with a fake save dir": the new test pins the two behaviours the port
question turns on; the three existing ones are the save-path CPU suite the behaviour rests on (the delay/claim
mechanism, the slot state rules, the resume read). No other test modules were run.

## 4. Task 4 - card checks for the manager (none run here)

No GPU, no engine, no nvidia-smi was run or built. Nothing changed in the engine, so no card check is owed as a
regression gate; these confirm the shipped behaviour on real cards (the plan's step 4):

1. **The delay on real hardware.** Run DS4 with more concurrent conversations than `SAGUARO_DS4_SLOT_CAP` (4).
   Confirm the evicted slot's folder write lands after the delay - the "wrote a conversation to ..." NOTE line
   timestamped ~120 s after the "saved a N-token conversation" line - and that a conversation taken back inside
   the window is served from RAM ("took back a N-token conversation from RAM") with no new `.bin` in the slot dir.
2. **The handover under rotation.** With `--parallel`, interleave conversations so slots rotate inside the 120 s
   window. Confirm no conversation re-reads from token 0 (DS4's analogue of the rc8 loss QFN's `land_turn`
   fixed): the "took back" lines should show high reuse, and no full-prompt reads for conversations set aside
   moments before.
3. **The bounded claim wait on a real disk.** A take during a running multi-GB write: the "a conversation taken
   back from a slot" stall-watch phase should be bounded by about one block's write (the write stops at its next
   8 MiB block), not the whole write.
4. **The exit flush.** QUIT with RAM slots held: confirm "wrote N conversation(s) to ..." within
   `SAGUARO_ENGINE_QUIT_S` minus 5 s (at most 600 s), and the `drop_queued` line only past it.
5. **The TTFT figure (optional re-measure).** The delay's first-token value was card-measured when it landed
   (`bg_writer.hpp:69-71`, 4x T4: returning turns' first token 1.23 s median vs 1.48 s); re-measure on the
   current base if the manager wants a fresh figure.
6. **The new test under the engine build.** The manager's cmake configure + `ctest -R ds4_turn_save_handover_test`
   (the standalone g++ build is verified here; the full configure needs the GGML dir).

## 5. Files

- **Step 1 (read/compare):** no files changed - the analysis is this report's §1.
- **Step 2 (port):** no files changed - the no-op verdict is §2 (the code read is the deliverable).
- **Step 3 (tests):** `tests/ds4_turn_save_handover_test.cpp` (new, 279 lines) and `CMakeLists.txt` (+10, the
  registration) - commit c063fb15fa.
- **Step 4 (card checks):** listed in §4, none run.
- **This report:** committed next (force-added past the shared `info/exclude` that names `REPORT-*.md`, the house
  way; the PLAN file stays untracked).

No engine source, no `serve/qfn_engine.py`, no docs and no CHANGELOG entry changed - there was nothing to change.

## 6. Open questions

1. **The plan's `STRATA_DS4_SLOT_KEEP`.** The tree's switch is `SAGUARO_DS4_SLOT_KEEP`; there is no
   `STRATA_`-prefixed env in this tree. I read the plan's name as the `SAGUARO_` one (the plan's other names -
   the slot save path, restore points - all match). If a `STRATA_` switch was genuinely intended, it does not
   exist here.
2. **DS4 has no idle write.** A slot sitting in RAM (under the cap) is never written until it leaves RAM or the
   engine ends. QFN's per-turn save gives crash-safety of at most one turn; DS4's slot model accepts that a crash
   loses the in-model conversation and any unwritten RAM slot. This is DS4's documented design
   (`docs/SETTINGS.md:2028-2036`), not a gap the plan asked to close - but if the manager wants per-turn
   crash-safety for DS4, that is a new mechanism, not a port of QFN's.
3. **The no-room drop loses the conversation.** `slot_submit` -> `slot_drop` when the folder cannot make room even
   after its LRU (`ds4_main.cpp:1336-1339`): the conversation is read from 0 when it comes back. QFN's `land_turn`
   would write it anyway under disk pressure. DS4's folder cap (`SAGUARO_DS4_SLOT_GB`) decides, and it is
   documented ("a write that does not fit even then is refused (the conversation is read again when it comes
   back)", `ds4_main.cpp:1046-1047`). Not a handover gap (the handover is about resume-during-pending-save), but a
   behaviour difference the manager may want to know.
4. **A failed write drops the slot.** `slot_drain`: "a failed one drops the slot, as the synchronous write's false
   did" (`ds4_main.cpp:1374-1378`) - the conversation is lost on a write failure (disk full, the free-space
   guard). QFN keeps the track gapped and re-bases the next capture whole; DS4's whole-file model has no delta to
   re-base. Pre-bl11 behaviour, unchanged by this run.
5. **`SAGUARO_TURN_SAVE` (QFN's master on/off) is not wired into DS4.** The two are different mechanisms (QFN's
   per-turn delta save behind `--session-dir` vs DS4's whole-slot capture behind `SLOT_KEEP`); the docs describe
   them separately (`docs/SETTINGS.md:2412` vs `:2028`). The plan said "behind the same setting names QFN uses
   where possible" - the delay name is already shared; the master switch is mechanism-specific, so I left it.
6. **The new test's cmake registration is unverified under a full configure** (the GGML dir is absent in this
   worktree). The standalone g++ build is clean; the registration copies the `ds4_slots_test` pattern exactly. The
   manager's engine build is the check (§4 item 6).
7. **The claim's cancel-ack wait under a stalled disk** is bounded by one block's write time, but a stalled disk
   can make that block slow; QFN's `write_cancel_` has the same shape ("stops at its next block"). Not a
   regression; noted for completeness.

## 7. Compliance

No GPU, no engine, no nvidia-smi load (nothing CUDA/HIP was built or run; the four tests are pure host code).
Relative paths only; no `cd`; no `git stash`; no `git add -A` (named paths); no sub-agents; no questions asked.
`scratch/` (the test binaries, the TMPDIR fake save dirs, restore_test's temp dir) stays out of git. The report is
force-added past the shared `info/exclude` that names `REPORT-*.md`, the house way; the PLAN file and `ref/` stay
untracked. No Co-Authored-By / Claude-Session / Assisted-by lines.