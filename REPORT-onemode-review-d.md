# onemode-review-d — review report

Range reviewed: `7e7b4f5207..985152f4f8` (branch `saguaro/q1-onemode-rc3`), four commits:

| commit | subject |
|---|---|
| `c6c7de4cd3` | every way a slot ends closes the line its request waits on |
| `b2a2c3360c` | no thread but the serving one waits for a whole card while a window is in flight |
| `7d56ab943b` | idle conversations give their VRAM pages back before any expert does |
| `985152f4f8` | debug checks of a slot's state and of the experts in VRAM |

Review only — no engine or server code was changed. No GPU was run; no full test suite was run.

## What changed

- **`c6c7de4cd3`** — a single exit `slot_end` (generate.cpp:17482) now ends every slot, closing the control lines a
  lane read waits on (`DONE`+`BADM` for `lane_ctl`, `BRA` otherwise). `fast_lane::read_end`
  (fast_lane.hpp:55) maps a finish reason to what the request is told: `ram` → goes on in the main context with
  `why=ram`; `vram`/`length` → goes on in the main context with `why=solo`, reported as `length` (so a YaRN/vram
  refusal is not told as a failed request). A STOP marks `sl.stop` on every active `lane_ctl` slot
  (generate.cpp:17512), ending its lane read at its next window.
- **`b2a2c3360c`** — `window_guard.hpp` adds `window_begin`/`window_end`, `WindowMark`, `QuietDevice` and
  `guard_device_wait`/`SAGUARO_GUARD_WAIT`. Only the serving thread launches windows; every other thread waits for
  its own work (`narrow_sync`) or, where it must have the whole device, inside a `QuietDevice` taken before any lock
  the serving thread wants. A guard names/aborts a whole-device wait made off the serving thread with a window in
  flight.
- **`7d56ab943b`** — an idle slot "rests": `session_slot_rest` (session.cpp:416) gives its K/V VRAM pages back
  (least-recently-used first via `next_to_rest`, slot_idle.hpp), its host copy stays whole so nothing is copied, and
  the next turn maps the pages and streams the cells in (`conversation_kv_wake`, conversation_snapshot.cpp:548).
  `rest_candidate`/`rest_one`/`slot_wake` (generate.cpp:16589-16626) drive it from the admission fit and the idle path.
- **`985152f4f8`** — debug checks of a slot's state and of the experts in VRAM (conversation_snapshot, generate).

## Files reviewed

engines/qfn: `src/program/generate.cpp`, `src/core/session.cpp`, `src/core/conversation_snapshot.cpp`,
`src/core/layer.cpp`, `src/prefill/prefill.cpp`, `include/strata/core/window_guard.hpp`,
`include/strata/core/guarded_waits.hpp`, `include/strata/core/capture_lock.hpp`,
`include/strata/core/mtp.hpp`, `include/strata/program/fast_lane.hpp`, `include/strata/program/slot_idle.hpp`,
`src/program/fast_lane_test.cpp`, `src/program/slot_idle_test.cpp`, `tests/core/window_guard_test.cpp`,
`tests/core/guarded_waits_test.py`, `CMakeLists.txt`; serve/test_batch_admit_fallback.py;
tools/test_repeatable_switches.py.

## Tests run (CPU only) and results

| test | result |
|---|---|
| `engines/qfn/tests/core/guarded_waits_test.py` | all passed |
| `serve.test_batch_admit_fallback` (unittest) | Ran 11 tests, OK |
| `tools/test_repeatable_switches.py` | Ran 5 tests, OK |
| `fast_lane_test` (built CPU, `scratch/build/qfn-cpu`) | all passed |
| `slot_idle_test` (built CPU, `scratch/build/qfn-cpu`) | all passed |

`window_guard_test` is gated behind `SAGUARO_ENABLE_CUDA OR SAGUARO_ENABLE_HIP` (CMakeLists.txt:912) and no
`nvcc`/`hipcc` is present on this host, so it could not be built or run here — left to the manager (below).

## Findings

### 1. MINOR — retired host buffers are kept forever; the count is not strictly bounded (focus area 4)

`engines/qfn/src/prefill/prefill.cpp:907` — `retire_host` pushes each replaced host buffer onto a function-static
`kept` vector (line 912) and never frees or evicts anything. Call sites: 2469, 5047, 5070, 5268, 5281.

The activation buffer grows with **no headroom**: `m.cpu_x_n = want` exactly (prefill.cpp:5055, `want = T*N`), so
every time a longer prompt appears the previous pinned buffer is retired and a new one allocated. `cpu_rows`
(5068-5074) and `cpu_ones` (5281) follow the same pattern.

The comment at prefill.cpp:905-906 claims the kept set "stays bounded" because each buffer "grows to its largest
within a few reads." That holds for a *stationary* prompt-length distribution — the number of retires equals the
number of record maxima, which grows only ~log(n) with the read count. But nothing enforces a bound: there is no
eviction, and a server whose longest prompt keeps growing (longer documents over days) pins one more full host
allocation per new record, forever.

- **State that goes wrong:** pinned host RAM (`cudaHostAlloc`) accumulates monotonically over the process lifetime.
- **What the user would see:** slow growth of pinned host memory; no crash, no correctness effect. On a box where
  pinned RAM is scarce this could eventually pressure the host give-way.
- **How checked:** read `retire_host` and every call site; confirmed `kept` is append-only and `cpu_x_n` is set to
  `want` with no slack.
- **Rank:** MINOR.

### 2. MINOR — `QuietDevice`'s 2 s fallback re-opens the deadlock the guard exists to prevent (focus area 3)

`engines/qfn/include/strata/core/window_guard.hpp:87-94` — `QuietDevice` waits for the gap between two windows. If
windows are continuously in flight for 2 s (a chat decoding for minutes, or the doorbell pump stopped), it gives up,
sets the quiet bit anyway (line 92) and returns, so the caller proceeds to a whole-device wait *beside* running
windows — re-introducing the capture-lock / host-pool deadlock the guard was added to prevent. It prints a warning
(90-91), so the condition is observable.

Note this does **not** answer the plan's literal question with a hang: the wait for a gap is bounded by the 2 s
timeout, so it never "never ends." This finding is about the consequence of the fallback, not an unbounded wait.

- **State that goes wrong:** after the 2 s fallback, a whole-device wait runs while windows are in flight; if the
  serving thread then needs a lock the waiting thread holds, neither moves.
- **What the user would see:** the 60 s watchdog report / engine end, preceded by the "no moment between two
  windows" warning — i.e. the original failure mode, only in the pathological no-gap case.
- **How checked:** read the `QuietDevice` constructor and destructor.
- **Rank:** MINOR (deliberate, warned fallback). Worth a decision: fail/refuse the whole-device wait instead of
  proceeding, or bound how often the fallback may fire.

## Checked, no finding

- **Focus area 1 — can a slot rest while read/saved/copied/chosen/waking?** `rest_candidate`
  (generate.cpp:16589-16598) excludes a slot that is `active`, `reading`, `partial`, has a pending `slot_waits`, or
  is the `admit_slot`, and requires `slot_cells > 1` and not already `resting`. `rest_one` (16600) syncs the device
  before `session_slot_rest`. `slot_idle_test` (the `next_to_rest` LRU) passed. The save-thread / reading-thread
  interaction is the one part I could not fully rule out on CPU — see open questions.
- **Focus area 1/2 — failed map on waking.** `slot_wake` (generate.cpp:16614-16626) returns false if any
  `conversation_kv_wake` fails; `slot_fit` then returns 1 (refuse) at 16849/16860, `u.resting` stays true, so no
  window is admitted against a half-woken slot. A partial wake is recoverable because `refresh_residency` is
  idempotent and the next fit retries from state 0.
- **Focus area 2 — page tables / captured graphs after rest+wake.** A resting slot is never a read candidate, and
  `slot_wake` must succeed before a slot is treated as fit (generate.cpp:16848-16850), so a window or replayed graph
  cannot be pointed at a resting slot's unmapped pages. Full confirmation needs a GPU run.
- **Focus area 3 — device waits off the serving thread.** `guard_device_wait` / `SAGUARO_GUARD_WAIT`
  (window_guard.hpp:126-145) fire when `off_window_server && quiet_depth==0 && windows_in_flight>0`;
  `guarded_waits_test.py` passed. `QuietDevice` is documented as taken "before any lock the serving thread can want"
  (window_guard.hpp:77), which is the lock-order rule that keeps the circle open; I did not audit every call site.
- **Focus area 5 — exactly one answer line set per ending.** `slot_end` (generate.cpp:17482-17510) is the single
  exit and clears `active/lane/lane_ctl/lane_tail` together (17501). `read_end` (fast_lane.hpp:55-59) sends
  `vram`/`length`/`ram` endings to the main context (`elsewhere`) rather than emitting a failed-request line.
  `fast_lane_test` covers `read_end`, cancel and non-finite endings and passed.

## Open questions

1. **MTP drafter's own K/V is not given back on rest.** `session_slot_rest` (session.cpp:416-426) iterates only
   `s.qsa_states`; the drafter's `st_` (mtp.hpp:82) is separate and `7d56ab943b` does not touch it. So an MTP slot's
   rest does not reclaim the drafter's K/V pages — VRAM is not fully given back for MTP slots. This looks like a
   perf gap, not a correctness one (the drafter's K/V stays valid), but it is worth confirming it is intentional.
2. **Save-thread / reading-thread vs rest.** Focus area 1 asks whether a slot can rest while being saved or copied
   from. The BSlot flags I found (`active`, `reading`, `partial`, generate.cpp:15847-15875) cover the serving-thread
   cases, but I could not identify an explicit "saving"/"copied-from" guard, and the save/reading threads are not
   something a CPU test exercises. Needs a GPU/multi-threaded test to close.
3. **`QuietDevice` fallback policy** (finding 2): proceed-with-warning vs refuse.

## GPU tests left to the manager

- `window_guard_test` (tests/core/window_guard_test.cpp) — not buildable here (no CUDA/HIP toolchain).
- The rest/wake mechanics end-to-end: `qsa_slot_rest`, `conversation_kv_wake`, `refresh_residency`, and a window or
  replayed graph against a rested-then-woken slot (focus areas 1-2).
- Any engine run and CUDA/HIP test binaries.