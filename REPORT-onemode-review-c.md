# REPORT-onemode-review-c — the pump, reads and restores in the slot, the expert-cache loan

Review only. Range `13977dc7af..7e7b4f5207` (branch `saguaro/q1-onemode-rc2`, HEAD `7e7b4f5207`). No engine or
server code was changed; only this file is written and committed. No GPU run, no engine build, no full test suite
(per the plan); the CPU-only modules the range touches were built standalone and run one at a time. Findings are
traced from the code; the on-card confirmations are listed for the manager at the end.

## What the range changes

- `2909089ce2` — one GPU decodes through the same window pump as a layer split; the paired verifier/drafter slot
  entry points are removed; the adaptive tier comes from the pump; `SAGUARO_FAST_LANE` is on by default with one
  group. **Introduces the control-line fast lane (`lane_ctl`: `T`/`DONE`/`BADM` on the control lines).**
- `a84985b2bc` — a prompt is read, and a saved conversation restored, straight into the slot that answers it (no
  copy through the main context).
- `bead73982f` — a slot's long read stays one pass; elastic slots work on AMD.
- `c8be3c4ce4` — a read into a slot runs off the host's core again; the drafter's cells are filled in one batch.
- `8bc3b603d2` — a prompt pass runs only in room its expert cache lent it (`LoanRoom`); the fault of this class the
  plan names as already fixed.
- `7e7b4f5207` — an edited chat goes on in the slot that holds it.

## Tests run (CPU only, one at a time)

| module | result |
| --- | --- |
| `serve/test_qfn_slot_alloc.py` (`-m unittest -v`) | 15 tests, all OK |
| `loan_room_test` (standalone g++ `-std=c++17 -Iinclude`) | ok |
| `batch_read_test` (standalone) | ok |
| `window_plan_test` (standalone + the four `src/spec` TUs) | all passed |
| `draft_policy_test`, `suffix_drafter_test`, `controller_test` (standalone + spec TUs) | PASS / OK / OK |

The engine build, the `ctest` modules that need the CUDA toolkit, and every GPU run are left to the manager (listed
at the end). `serve/qfn_engine.py` is hand-maintained in this tree and is cited as-is.

## Findings

### F1 — SHOULD FIX — a fast-lane read the YaRN check ends hangs the request and leaks its slot

**Where.** The ending is `slot_yarn`'s refusal, `engines/qfn/src/program/generate.cpp:17493-17501`: it prints
`BDONE <b> <produced> length <ms> …` (`:17496`), sets `sl.active = false` (`:17499`) and returns 1. It does **not**
print `DONE`/`BADM` on the control lines, and nothing sweeps a lane slot that went inactive mid-read. The window
layout calls it for the lane slot at `:18274` and then skips the dead slot at `:18279` (`if (!sl.active …) continue`),
so the slot joins no window and `fl_verdict` — the only emitter of a control-line lane's `DONE`+`BADM`, via `ctl_done`
(`:17740-17743`, `:17809-17811`) — never runs for it. There is no handler for `sl.lane && !sl.active` anywhere
(grep finds none; `end_read` at `:17744-17757` is reached only from `fl_verdict`'s nonfinite/cancel paths).

**The exact state that goes wrong.** A YaRN-rope model with `SAGUARO_YARN_ELASTIC` on (the default for YaRN rope
models), a single group (so a `BGEN` takes the control-line lane at `:22979`, `fl_take(line, true)` → `lane_ctl`), a
short follow-up whose read crosses `yarn_thr` (a plain slot, `cross`, `need > yarn_thr`) or extends a YaRN slot, and
a card pressured enough that `yarn_fit` still fails after the give (`:17470-17472`, "no VRAM for its YaRN RoPE rows")
or `yarn_move` fails (`:17486-17490`, "its move to YaRN failed"). `slot_grow_or_end` is not the reachable ender here:
`fl_take` pre-fits the slot for the whole read (`slot_fit(b, n + 1 + kVerifyMaxT)`, `:20870-20873`), which covers the
lane's largest window need `sl.p + 2 + kVerifyMaxT ≤ n + 1 + kVerifyMaxT` (`:18272-18273`), so `slot_grow_or_end`
(`:18275`) finds it already backed and returns 0. `slot_yarn` checks the separate YaRN-rows allocation that `slot_fit`
does not cover, so it is the path that can end the lane slot.

**What the user sees.** The request never completes. The engine's `BDONE` is a slot line (`SLOT_LINES`,
`serve/qfn_engine.py:703`) and is routed to `slot_q[<b>]` (`:1270-1273`); the request is inside `_control`
(`:2360`, `phase = "admit"` at `:2343`), which reads `self.lines` (`:1805`) and returns only on `DONE`/`BADM`/`BQ`/ERR.
Nobody reads `slot_q[<b>]` while the request is in `_control` (the slot is claimed by it), so the `BDONE` sits unread
and `_control` waits forever, yielding a heartbeat every 10 s. The engine is idle (the slot is inactive, no read or
decode is in flight), so no watchdog or `ERR` breaks the wait. The slot stays in `slot_claims`, so the orphan reaper
frees nothing (`_reap_orphan_slots` requires `b not in self.slot_claims`, `:2058`). On a client disconnect the
generator is closed at a heartbeat yield and the `finally` (`:2496`) sees `phase == "admit"` → `_drain_control("BADM",
300 s)` (`:2513-2514`, `:1882-1904`), which blocks the full 300 s because no `BADM` ever comes, then releases the slot
(`:2578-2582`). So one occurrence leaks a slot until a disconnect, and a disconnect stalls its handling thread ~300 s.

**How checked.** Traced end to end: `slot_yarn`'s refusal prints only the slot-line `BDONE` (`generate.cpp:17496`);
the layout skips the dead slot (`:18279`); `fl_verdict`/`ctl_done` are the only control-line lane enders and never run
for it (`:17740-17811`); no `sl.lane && !sl.active` sweep exists (grep); the server routes `BDONE` to `slot_q`
(`qfn_engine.py:703,1270-1273`) and `_control` reads only `lines` (`:1805,1858-1865`); the slot stays claimed
(`:2058`); the disconnect path drains `BADM` for 300 s (`:2513-2514,1882-1904`). `git log -S lane_ctl` / `-S ctl_done`
show the control-line lane was introduced in this range (`2909089ce2`) while `slot_yarn`'s `BDONE … length` line is
unchanged in the range — before it, a lane read ended on `BRA`/`BT` (slot lines) that the server read from `slot_q`, so
the `BDONE` was seen; the range moved the server's wait to the control lines without updating `slot_yarn`'s end signal.
This is therefore a regression of the range.

**Severity.** SHOULD FIX. The consequence is a hang plus a permanent slot leak (and a ~300 s stall on disconnect), but
the trigger needs YaRN-elastic + a lane read at/over `yarn_thr` + a card that cannot give the YaRN rows — not universal.
The manager may rank this BLOCKS RELEASE if `SAGUARO_YARN_ELASTIC` with the default fast lane is a shipping
configuration on cards that run under VRAM pressure, since long-context serving is exactly where the YaRN boundary is
crossed and the cache is tight, and each occurrence leaks a slot.

### F2 — MINOR — `slot_yarn` reports a YaRN out-of-memory as finish `length`

**Where.** `generate.cpp:17496` hardcodes `length` in the `BDONE` when `slot_yarn` ends a slot because
`why = "no VRAM for its YaRN RoPE rows"` (`:17472`) or `why = "its move to YaRN failed"` (`:17489`). The sibling
`slot_grow_or_end` maps the same kind of refusal to the real cause: `fin = ram ? "ram" : vram ? "vram" : "length"`
(`:17250`).

**What the user sees.** For a decoding slot — whose `BDONE` the server does read, from `slot_q`
(`serve/qfn_engine.py:2483-2495`) — a YaRN-OOM ending carries finish `length`, which is not in
`("nonfinite","vram","ram")`, so the server returns it as a normal completion and never raises
`EngineOutOfVram`/`EngineOutOfRam` (`raise_bad_finish`, `:2489-2493`). The client gets a reply truncated at the YaRN
boundary reported as "max tokens": silent, not retryable. The identical memory refusal through `slot_grow_or_end`
would instead raise a retryable out-of-memory error.

**How checked.** Read both ending paths and the server's `BDONE` finish handling; confirmed `length` is not in the
raise set and that `slot_grow_or_end` distinguishes `ram`/`vram`. `git log -S 'BDONE %d %lld length'` shows the line
is unchanged in the range, so this is pre-existing, but the range's YaRN-elastic and lane work leaves it unaddressed
and it now also sits on the lane end path.

**Severity.** MINOR (a misreported finish reason and silent truncation; no hang or corruption). Fix: mirror
`slot_grow_or_end`'s `ram`/`vram` mapping in `slot_yarn`.

### F3 — MINOR — `STOP` does not cut a control-line lane read

**Where.** The server cancels a batch request by sending `STOP` (`serve/qfn_engine.py:1808,1824,1837`), which sets the
engine's `stop_req` (`generate.cpp:14801`) — the flag the solo/prompt read checks (`sp.should_stop`, `:14850`). The
fast-lane read instead checks `sl.stop` (`:17770`), which only `BSTOP` sets (`adm_bstop`, `:19382`). So `STOP` does not
interrupt a lane read: it runs to its end (up to `fast_lane_max`, or the adaptive cap), prints `T`/`DONE`/`BADM`, and
the server sends `BSTOP` only afterwards in the decode loop (`:2463-2465`, `:2477-2480`).

**What the user sees.** A cancelled lane read does the whole prompt-read work anyway (wasted GPU, up to ~2048 rows on
the adaptive lane), and a cancelled request still waits for that read before the stop lands. No wrong tokens reach the
client: the first token after a stop matches the solo path's #879 behaviour, and `BT` tokens are not yielded once
cancel is set (`:2477-2482`). The solo read would have stopped early; the lane does not — an inconsistency the range's
`lane_ctl` introduced (the control-line lane is cancelled with `STOP`, like solo, but the lane honours only `BSTOP`).

**How checked.** Read `STOP` handling (`:14801`), `sp.should_stop` (`:14850`), the lane's cancel check (`:17770`),
`adm_bstop` (`:19377-19383`) and the server's cancel sends (`:1808,1824,1837,2463-2480`).

**Severity.** MINOR (efficiency/latency on cancel, self-correcting once the read ends). Fix: have the lane read also
honour `stop_req`, or send `BSTOP` for control-line lanes.

### Observations (not ranked; pre-existing or low-confidence)

- `adm_prepare` ignores `persist_slot`'s return when saving the old conversation before a new one takes the slot
  (`generate.cpp:20086`), so a failed save does not block the overwrite. The return was already ignored before the
  range; `a84985b2bc` added the `conversations.guard/unguard` pair around it (`:20085-20087`). That pair is not
  RAII: if `persist_slot` throws, `unguard()` is skipped and the saved serial stays guarded. `persist_slot` returns
  bool and no throw path was found, so this is theoretical; noted for completeness. `fl_take` does check the return
  (`:20875-20877`, falls back to the queued way).

## Checked and found sound (the plan's six areas)

1. **GPU-memory write paths and ownership (the `8bc3b603d2` class).** `LoanRoom`
   (`engines/qfn/include/strata/prefill/loan_room.hpp`) gates every borrowed prompt pass: `Prefill::run_impl` refuses
   without a loan (`engines/qfn/src/prefill/prefill.cpp:3228`, `room.may_run(m.borrowed, m.device, err)`); `lend`
   opens it (`generate.cpp:19174`) and every refill closes it (`:18900,18912,18963,19005`). The fast-lane read
   borrows nothing and runs no `Prefill` pass (it reads through the batch windows; `fl_verdict` makes no checkpoint or
   prefill call), so it needs no loan and cannot trip the refusal — the boundary-prompt-pass-over-in-use-experts fault
   cannot recur on the lane. The queued/direct admission read is bounded by its loan (`run` refuses `z > j.read_end`,
   `:20515-20519`; a read the windows already cover lends nothing, `:20534`), and the loan is returned at every end of
   an admission run (`:22064`, `refill`/`refill_lazy`), including cancel, failure and pause/resume; the
   `SAGUARO_READ_YIELD` held-read case keeps the loan by design and refills in the run that ends it (`:22050-22058`).
   `loan_room_test` passes.
2. **Grid checkpoints assembled from the cards' parts.** Each stage saves its part at its own chunk end `done`, keyed
   `grid_parts[done]` (`generate.cpp:20364-20381`); all stages share the read's chunk boundaries, so a position's parts
   come from one read. `grid_collect` (`:20384-20395`) combines a position only when every stage's part is present and
   of that position (`whole`: `v.size() == n_st` and each `c.ids.size() == at`, `:20387-20388`); an unsaved/empty stage
   part (`ids.size() == 0 != at`) fails the check and the position is dropped — a real guard, not vacuous.
   `grid_parts`/`grid_next` are locals of one `adm_read` and `j.grid_ck` is per-job, so parts cannot mix between two
   reads; collected parts enter the slot's checks only after the read, via `slot_grid_settle` (`:20724`). The callback
   runs on the stage thread under `grid_mu`, and `sp.run` (`:20526`) blocks until the chunk's device work is done
   before `grid_collect` (`:20527`), so a part is never used before the read ends. Positions are equal by construction
   (every part's ids are `ids[0..done]` for the same `done`).
3. **An edited chat staying in its own slot.** `_held_of`/`pick_slot` route an edited chat to the slot that holds it
   (held prefix or turn checkpoint; `serve/qfn_engine.py:2674-2681`, gated by `EDIT_KEEPS`/`SLOT_PREFIX_MIN`,
   `:2662,2683`). The engine keeps the edited chat's checkpoints in the slot (`fl_take` `lane_kept`,
   `generate.cpp:20908-20913`) and skips re-saving a conversation the prompt continues or a checkpoint prefixes
   (`from_this`, `:20082-20083`, `:20875-20876`) — the discarded reply is not part of the conversation. A slot is not
   taken while it decodes or is saved: `adm_prepare` refuses an active slot (`:20040`, "the slot is decoding"), and the
   save drains first (`pipe_drain`, `:20084`) and guards the saved serial (`:20085-20087`). `test_qfn_slot_alloc`: 15
   ok.
4. **Restore from disk into a slot.** `slot_restore` validates every stage and requires a checkpoint at the saved
   tokens or live state; every give-back path returns before touching the slot, and the failed (`-1`) path leaves the
   caller to reset `resume`/`checks` with the read `session_zero`ing the slot first, so a damaged or shorter file
   cannot leave a half-restored slot answering. A slot smaller than the conversation is refused by the context check
   (`:20041`).
5. **The `BRA 0 ram/solo` fallback (no lost request, no second answer, slot and queue place released).** Queued
   admission: `no_room` prints `BRA <b> 0 ram|solo` (`generate.cpp:20034-20038`); the server reads it from `slot_q` in
   `_admission_wait` (`qfn_engine.py:2629-2638`) and goes on solo (`:2410-2414`), nothing having been read into the
   slot. Synchronous (takeover/copy) admission: a failed fit/save prints `BADM <b> 0 ram|solo` on the control lines
   (`generate.cpp:28246`, `:28011-28037`); the server reads it in `_control` (`:1858-1861`) and continues the solo leg
   from the first token already made (`qfn_engine.py:2436-2442`, `prompt = ids + out`), so the one token is not remade
   or doubled. Both release the slot and its queue place (`:2534-2582`, `_leave_slot_or_fail` `:2584+`).
6. **Lock order and threads.** `grid_mu` is held only across `grid_collect`'s in-memory moves (no nested acquire
   inside); `checkpoint_save` runs before `grid_mu` is taken (`:20371` vs `:20377`). `in_mu` guards the admission line
   queue (`adm_lines` `:20386-20398`; `take` `:22038-22045`). The save runs under `conversations.guard/unguard` after
   `pipe_drain` (`:20084-20087`). No lock is taken while holding `grid_mu`; the read/pump/save synchronization points
   are consistent. (A full cross-thread lock-order proof was not attempted.)

## Scope limits / not fully audited

- `SAGUARO_BATCH_READS` and `SAGUARO_SLOT_ADMIT_MULTI` default off (`prefill.cpp:6762-6770`); the queued multi-read
  path (`adm_multi_run`, `align_grid`, `j.gparts`/`j.mparts`) was not fully audited.
- Image reads (`bimg`) are excluded from the lane (`generate.cpp:22979`, `!bimg`) and were not fully audited.
- No GPU run (per the plan): F1's trigger (a YaRN-rows refusal under VRAM pressure) is established by code trace, not
  on a card.

## Left to the manager (GPU / full suite; not run per the plan)

- The engine build and the `ctest` modules that need the CUDA toolkit (the range's `generate.cpp`/`verify.cpp`/
  `mtp.cpp`).
- On-card reproduction of F1: a YaRN-rope model, `SAGUARO_YARN_ELASTIC` on, a restored long chat whose next short turn
  is a control-line lane read crossing `yarn_thr`, with the expert cache pressured so `qsa_rope_yarn_fit` fails after
  the give — expect the request to hang (heartbeats only) and the slot to stay claimed; then a client disconnect to
  observe the ~300 s `_drain_control` stall.
- On-card confirmation that F2's `length` truncation is user-visible on a decoding slot, and F3's cancel latency on an
  adaptive lane.
- The full serve test suite and the GPU-dependent mortar runs.

This report is the only file written and committed (force-added past the shared `info/exclude`, which names it); the
PLAN stays uncommitted; nothing else was edited or committed; no attribution lines; no sub-agents; no GPU, no engine,
no `nvidia-smi`; nothing outside the worktree read, listed or written.