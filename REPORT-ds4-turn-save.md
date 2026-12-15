# REPORT-ds4-turn-save - Brief 5 (turn-save handover + session-save delay for DS4): DROPS TO "PRESENT", no code changed

Plan: ./PLAN-ds4-turn-save.md (Brief 5 of ref/REPORT-ds4-qfn-ideas.md, rank #5). Outcome: the plan's first
step - the code read - answers its own question, and the plan's own decision rule fires:

> "First step: a code read of the DS4 serve-layer save path (`serve/server.py`, `serve/turn_record.py`) and
> `ds4_serve_wire.hpp` to find whether any save blocks TTFT. If DS4's saves are already non-blocking (slot keep,
> background), this drops to 'present'."

DS4's saves ARE already non-blocking. Both transferable pieces the brief names are already in the tree:

**(a) The write-behind delay - present.** DS4 reads QFN's switch through the shared parse
`maya::program::turn_save_delay_s()` (`SAGUARO_TURN_SAVE_DELAY_S`, 120 s default;
`include/maya/program/bg_writer.hpp:80-87`, QFN's own parse quoted at `engines/qfn/src/core/session_dir.cpp:143-147`)
and wires it into its background writer at `src/ds4/ds4_main.cpp:1688` (`bo.delay_s =
maya::program::turn_save_delay_s();`). A not-yet-due save does not hold the writer: `BgWriter::writer_loop`
parks on `cv_.wait_until(lk, jobs_.front().due)` and a claim/urge/flush wakes it
(`include/maya/program/bg_writer.hpp:370-373` - QFN's rule, `session_dir.cpp:480-482`). A conversation taken
back inside the delay claims its queued write and the RAM copy serves (the handover's DS4 shape:
`slot_take`/`slot_drop` claim the writer key first, `src/ds4/ds4_main.cpp:1289-1311,1429-1499`; QFN's
`land_turn`, `session_dir.cpp:891-915`, has no DS4 counterpart to port because DS4's take-back never waits on
a file - a writing slot is taken from its RAM copy). Landed by bl11 + the save-delay-maya wave
(commits `355f409e8e`, `f2557f6cf0`, `aaa9d79d9d`, `bc8520e8b1`, merged `354b0d5ccf`).

**(b) The delta turn save - not applicable.** QFN saves a conversation every turn and writes only the delta
(`write_turn`, `session_dir.cpp:573-604`; `turn_write`, `:625-706`). DS4 has NO per-turn save path at all: its
persistence is slot-based - a conversation is set aside (`slot_put`, `ds4_main.cpp:1337-1398`) only when it
leaves the model, and the folder write happens only when the LRU slot leaves RAM, whole. That write is already
off the serve thread (`SAGUARO_DS4_SLOT_BG`, on by default, bl11) with the delay above, and the disk READ is
already off the serve thread too (`maya::restore::Restores`, `ds4_main.cpp:1131` - "a request waits for its own
read, the others go on"; QFN's SessionDir read ported, `include/maya/program/restore.hpp:1-13`). The only
synchronous part left is the RAM capture (`m.slot_save`, "a conversation set aside (the state copied out of the
cards)", wrapped in a `BatchStallPhase`), which is inherent - the state must be copied before another
conversation takes the model - and QFN's SessionDir has the same shape ("state captured from its sources,
written behind a delay"). There is no whole-state disk write anywhere on a TTFT-critical path, so there is
nothing for a delta to save.

**The serve-layer read (the plan's named files).**
- `serve/turn_record.py` - the per-turn METRICS record (ring + optional JSONL), not conversation state;
  `TurnLog.add()` is small, thread-safe and "never raises" (`:74-99`). Nothing to make non-blocking.
- `serve/server.py` - the only save-side writes on a request path are (i) `_conv_sessions_save`
  (`:6135-6154`): the session-label sidecar - labels only, "never the prompt's text", written only when a label
  CHANGED (`_conv_session_put`, `:6028-6038`), best-effort (a failed write is said once and dropped); and (ii)
  the config sidecars (`_save_context`/`_save_port`/`_save_run_config`). Neither is conversation state. The
  disk-session API `POST /slots/<id>?action=save|restore` (`:10601-10679`) is QFN-engine-only - an engine
  without `session_file` (the DS4 line driver) is told 501 without a line being sent.
- `src/ds4/ds4_serve_wire.hpp` - the STOP/PAUSE control-line classification only; no save path (its
  `:11-17` comment is the keep-point description the plan cites).
- The engine side is where DS4's persistence lives and it is all accounted for above; the reclaim path under
  pressure the brief mentions also exists (`session_cap::Folder` + `slot_room`/`slot_trim`,
  `ds4_main.cpp:1156-1187`, under `SAGUARO_DS4_SLOT_GB` and the disk's floor; the RAM spill
  `SAGUARO_DS4_SLOT_RAM_GB`), and the engine's end submits every RAM slot and flushes within the exit budget
  (`ds4_main.cpp:3969-4011`, `flush_until` + `drop_queued`).

**Switch.** The plan's "Switch name (if built): `SAGUARO_DS4_TURN_SAVE_DELAY_S`" is moot - nothing is built.
DS4 already reads the shared `SAGUARO_TURN_SAVE_DELAY_S` (the same switch QFN, GLM, Hy4, IK2, Ling and MM3
read through `turn_save_delay_s()`); a DS4-specific name would only fork one switch into two.

## What changed

Nothing. No source file, no test file, no doc file was modified. The only file this run wrote is this report.

## Tests run (CPU-only, one at a time, standalone g++ builds under scratch/)

The plan's test step ("mirror `turn_save_test.cpp` / `session_save_reclaim_test.cpp` for DS4's save path") is
owed only "if built"; nothing was built. The existing CPU tests ARE those mirrors - they pin the present
DS4 save path - so they were built (`g++ -std=c++20 -Iinclude -Wall -Wextra -Werror -pthread`, rc 0 each) and
run one at a time to verify the "present" conclusion against the tree as it stands:

| test | build | result |
|---|---|---|
| `tests/bg_writer_test.cpp` -> `scratch/bg_writer_test` | rc 0 | `bg_writer_test: OK` (rc 0) - the writer's rules incl. the delay, claim, urge, flush_until, drop_queued and the week's cap (scenario 13) |
| `tests/ds4_slots_test.cpp` -> `scratch/ds4_slots_test` | rc 0 | `ds4_slots_test: OK` (rc 0) - DS4's slot table against a real BgWriter: ram -> writing -> disk, take/drop while writing, claim after the write finished, a failed write's slot drops, the cap loop's pick |
| `tests/restore_test.cpp` -> `scratch/restore_test` | rc 0 | `restore_test: ok (4 engines)` (rc 0) - the saved conversation's disk read off the serve thread, the request waiting for its own read only |

No GPU was built or run; no engine was run; `nvidia-smi` was not invoked.

## Card load for the manager

NONE owed for this brief: no code changed, so there is nothing to A/B and no new byte-compare. The plan's card
checks (resume TTFT "A resumes after B", the restore-exact check) were conditioned on the feature being built;
it is present, and its TTFT value was already card-measured when the delay landed - `bg_writer.hpp:69-71`
records "card A/B on 4x T4, returning turns' first token 1.23 s median vs 1.48 s" (the commit `bc8520e8b1`
wave). If the manager wants a standing confirmation of the present behaviour on the 4x T4 EP config (1/2/4
chats decode, 32K read, greedy byte-compare vs off), it is a confirmation run of already-merged code, not a
test of this brief's work - the brief's work is the code read, and its answer is above.

## Open questions

1. None for this brief. The one judgement call is disclosed here: the plan's test clause was read as
   conditional ("if built"), so the run executed the existing DS4 save-path CPU tests as the verification of
   the drops-to-present conclusion rather than writing new mirrors. If the manager reads the clause as
   requiring new test code even when the brief drops, that is a test-authoring task on unchanged behaviour and
   can be routed back.