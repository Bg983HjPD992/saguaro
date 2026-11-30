# REVIEW-RESULT - S8: DeepSeek parks/restores off the serve thread into preallocated buffers
Review of `git diff 998bbb4d56e00182dd1f8bfaacfc211e74b1df7c..HEAD` (10 commits, 7 files: `src/ds4/ds4_park.hpp` (new),
`src/ds4/ds4_model.{hpp,cu}`, `src/ds4/ds4_main.cpp`, `tests/ds4_park_test.cpp` (new), `CMakeLists.txt`, the REPORT)
against `PLAN-s8-ds4-park-offthread.md` / `REPORT-s8-ds4-park-offthread.md`.

## Verdict: MERGE-WITH-NITS

No correctness bug found that blocks the merge. The host-memory rule is implemented and provable from the code, the
OFF path is unchanged, the park cannot lose a conversation, and no protocol line or slot byte changed. The nits are
one expectation the report/plan states more strongly than the code delivers (N1), one unclamped env parse (N2), two
small dead-code/robustness items, and the coverage gaps the report itself names.

## What I verified (with the evidence I ran)

- **Diff scope**: only the 7 files above; nothing outside `src/ds4/` + its tests + CMake + the report. `serve/`,
  `engines/`, `tools/` untouched - `serve/qfn_engine.py` is not in the diff, so the source+generator rule is
  satisfied vacuously. No path outside the repo, no secrets, in the diff or in the code (`slot_dir` stays the
  existing `SAGUARO_DS4_SLOT_DIR`).
- **Tests, run one at a time** in `scratch/build-s8-ds4-park` (rebuilt first at HEAD): all 25 modules the report
  lists exit 0 - `ds4_park_test` ("all passed", its 10 checks), plus `ds4_marks_test`, `ds4_watchdog_test`,
  `ds4_logprobs_test`, `ds4_prompt_mem_test`, `ds4_multi_attn_plan_test`, `ds4_path_policy_test`, `ds4_tp_kind_test`,
  `ds4_prefill_stats_test`, `ds4_pcie_test`, `ds4_ram_slice_test`, `ds4_draft_placement_test`, `ds4_ablate_test`,
  `ds4_cpu_flow_test`, `ds4_cpu_prepare_rows_test`, `ds4_cpu_prepare_stub_test`, `ds4_engram_reader_test`,
  `ds4_iq1_rows_test`, `ds4_iq512_rows_test`, `ds4_iq_avx1_rows_test`, `ds4_iq_host_test`, `ds4_markov_q8_test`,
  `ds4_mx_rows_test`, `ds4_packinfo_test`, `ds4_store_test` (outputs under `scratch/t_*.out`).
- **`maya-ds4` compiles at HEAD**: the incremental build recompiled `ds4_main.cpp` (the coder's last binary
  predated that file's final edit in `c47542fed`) and linked `saguaro-ds4` with 0 new warnings
  (`scratch/review_build_ds4.log`); `saguaro-ds4 --version` prints `1.2.5-dev (build 67c7f236dc8e)`. That closes
  the report's build claim at the final commit.
- **Locks, threads**: `ParkPool::mu_`, `ParkMover::mu_` and the model's `park_mu` are each taken and released
  inside single calls; nothing takes a second lock while holding one (ds4_park.hpp:69-151, 231-274;
  ds4_model.cu:11888-11934; ds4_main.cpp:1210-1290 - `park_run` calls `park_wait` and `copy_done` sequentially,
  `park_apply` alternates mover and pool locks without holding either across the next call). No non-reentrant
  lock is acquired while held. The mover's worker runs jobs outside its lock (ds4_park.hpp:306) and touches only
  the job, its buffer and CUDA/file calls - never the slot list.
- **stdout/stderr**: the new worker code writes nothing to stdout; its stderr writes are single-line `fprintf`
  calls (ds4_main.cpp:1166-1168, 1182) - whole lines, like the other threads' existing stderr traffic. No new
  stdout line anywhere in the diff; the server treats engine `NOTE` as plain text (serve/server.py:2350, 2455,
  2698), and the `.bin`/`.meta` writers are the unchanged ones (`slot_write_bytes` is `slot_write_file`'s old body,
  ds4_main.cpp:1156-1186).
- **OFF path (`SAGUARO_DS4_PARK_GB=0`)**: `park_on` false (ds4_main.cpp:960) builds the pool with no pin fns and
  `ParkMover(false)`, which spawns no thread (ds4_park.hpp:227) and whose `flush`/`front_done` answer without one
  (:254-274); nothing is ever pushed to it, so `park_apply` is inert and no line is printed. `slot_put` falls to
  `slot_save` exactly as before (ds4_main.cpp:1317-1321), LRU spills take `slot_write_file` with the same file
  naming via `slot_new_path` (:1149-1153). Byte-identical files and protocol lines; the stderr *wording* is
  unchanged; what does differ with the feature off, and is inherent: the park NOTE's seconds measure less work
  (the report says so), `slot_identity()` is a cached string (same bytes, ds4_model.cu:12196), and SyncReads syncs
  each device before its first read instead of all devices up front (see N4).
- **The host-memory rule** (P125z2), checked per mechanism, matches the report: a buffer's free list is filled only
  by `settle()`, reached only with `holds == 0` (ds4_park.hpp:100-113, 188-206); `hold()` always happens before the
  job that could report done is pushed (ds4_main.cpp:1356 before 1358; 1233 before 1235); `copy_done` runs only
  after `park_wait(tok)` (the device said so) and after the spill's write (ds4_main.cpp:1210-1220);
  `cudaFreeHost` is reached only from `settle`/`trim`/the pool destructor (:177-206), and the destructor runs
  after the mover is joined (pool declared before mover, ds4_main.cpp:964-966, so joined first) and after
  `flush(); park_apply(); park_wait_all()` (ds4_main.cpp:3690-3692); `~Impl` drains every `park_st` before freeing
  what the copies read (ds4_model.cu:2812-2822). The device side is tagged by seq: a capture names its seq
  (ds4_model.cu:11860) and `slot_load`/`reset`/`restore`/`rewind` wait that seq's pending captures first
  (:11940, :11263, :11403, :11445); every park site binds the parked seq before capturing (ds4_main.cpp:1842 in a
  bound read, :2655, :3067, :3680), and elastic release goes through `seq_release`'s bind+reset+`cudaDeviceSynchronize`
  (ds4_model.cu:11192-11205), so parked rows cannot be unmapped under a read. `slot_take` waits the one copy that
  must be complete - the slot it is loading back (ds4_main.cpp:1427-1432). Park refcounting (`waiters`) is sound:
  a `Park` is destroyed only by the last waiter, under `park_mu` (ds4_model.cu:11898-11916).
- **HIP**: every runtime name the change adds is mapped in
  `include/maya/hip_compat/cuda_runtime.h` (`cudaStreamCreateWithFlags` :126, `cudaEventCreateWithFlags` :53,
  `cudaEventRecord` :59, `cudaEventSynchronize` :60, `cudaEventDestroy` :54, `cudaMemcpyAsync` :109, `cudaHostAlloc`
  :70-79, `cudaFreeHost` :63, plus `cudaStreamWaitEvent`/`cudaStreamNonBlocking`/`cudaEventDisableTiming`/
  `cudaHostAllocPortable`). `tools/hip_syntax_check.py` cannot run here (no ROCm clang), exactly as the report says;
  that compiler risk remains unverified, as recorded.

## Findings, by severity

### Low
- **N1 - the headline overlap is narrower than the plan's wording on the paths that replace the parked seq slot
  immediately.** Every current park site is followed, within the same request handling, by a write over the *same*
  seq slot: `slot_put` at ds4_main.cpp:1842 is followed by `slot_take`/`rewind`/`prefix_take`/`restore`/`reset`,
  and the elastic paths by `seq_release`'s `reset` - all gated by `park_wait_bound` (ds4_model.cu:11923-11927),
  which waits the capture the serve thread queued microseconds earlier. So the copy's duration still counts in the
  serve thread's stall there; what genuinely moved off it on those paths is the buffer's allocation+zero-fill, the
  per-park identity build (12 `stat`s) and - the audit's biggest stall - the spill's multi-GB file write. Full
  "goes on decoding the others" happens when the parked seq is not immediately overwritten (the DS4_READER
  background-read shape, and the report's `waited N ms for a park still landing` case). This is not a bug - the
  gate wait is *required* where the replacement shares the slot - but the REPORT's "the serve loop queues the park
  and goes on decoding" should be read with this bound, and the manager's card test should measure the switch-path
  park NOTE *and* the load-side time before concluding how much the DMA itself moved off-thread.
- **N2 - `SAGUARO_DS4_PARK_GB` has no upper bound**: ds4_main.cpp:944-957 accepts any finite double, and
  `(uint64_t)(gb * 1073741824.0)` (:956) is out-of-range (UB) for `gb` above ~1.7e10 - e.g. `1e30`. The sibling
  parse for `SAGUARO_DS4_SLOT_RAM_GB` guards this with `max_gb` (:899-900); copy that clamp here.
- **N3 - `Slot::job` is written but never read** (ds4_main.cpp:918, 1263, 1358): the mover's job id stored on the
  slot is dead bookkeeping - the same kind of thing `c47542fed` removed (`park_landed`). Either use it to assert
  the `park_jobs`/mover pairing (see N8) or drop the field.
- **N4 - the all-devices-up-front sync in `slot_save` became a per-device sync at each device's first read**
  (removed loop at ds4_model.cu:11723 in the diff; `SyncReads::begin` :11618-11624, `QueuedReads::begin`
  :11639-11663). Device A's rings can now be read while queued kernels on *other* devices' streams still run; the
  old code drained every device first. Safe as long as a parked conversation's bytes are written only by kernels
  queued on the owning device's `st` - true for the per-seq slices `seq_point` hands out (ds4_model.cu:11231-11249)
  - but it is the one behavioural difference on the fallback/OFF read path worth a look in the TP card test (a
  peer kernel that wrote into a parked ring from another device's stream would be the shape to fear; I found none).
- **N5 - the mover's worker has no try/catch around the job** (ds4_park.hpp:306): an exception escaping a job
  reaches the thread top level and `std::terminate`s. Unreachable in practice (`slot_write_bytes` is
  `error_code`-based and `ofstream` without exceptions), but a `catch { return false; }` would make "a park is
  never lost" total.

### Info
- **N6 - test coverage matches the plan but stops at the engine boundary**: `ds4_park_test` really exercises the
  change (reuse/least-waste class/holds/cap/locking-out-free-and-unpin/pinned bound/trim/park+spill end to
  end/mover order + flush + the front-stall regression - tests/ds4_park_test.cpp:44-299). Uncovered: `ParkMover(false)`
  (the `PARK_GB=0` shape), `park_apply`'s uid matching and stray-file removal, and everything CUDA-shaped - as the
  report itself states; no card here, so the queued `cudaMemcpyAsync`s, the park-stream event ordering and the
  gate under real overlap are compiled and reviewed, not run. The card test stays the acceptance gate.
- **N7 - a spill NOTE's seconds include the mover queue wait** (`t0` is set when queued, ds4_main.cpp:1231, printed
  at :1280) - "written in T s" can exceed the write itself. Fine, but know it when reading logs.
- **N8 - `park_apply` pairs the mover's front item with `park_jobs.front()` positionally** (ds4_main.cpp:1245-1249)
  and never checks the returned id. True today (every `park_mover.push` has exactly one paired `park_jobs.push_back`,
  :1234-1236 and :1358-1359, and jobs finish in push order); a comment or an id check would make the invariant
  checked rather than assumed.
- **N9 - the transient RAM high water (spill bytes counted as gone for the caps but still resident)** and
  **`parked=` published at queue time** are exactly as the report's open questions 1 and 9 describe; both judged
  right, both bounded to about one buffer per park.

## Summary against the brief's checklist
- correctness bugs: none blocking (N2 is a UB-on-nonsense-input nit).
- feature OFF byte-identical: yes for protocol lines and slot files; the residual wording/timing nuances are listed
  under "OFF path" above and are all value-only, not format-only changes.
- locks: no nested acquisition of a non-reentrant lock anywhere in the new code.
- threads/stdout: worker emits whole stderr lines only; stdout protocol untouched.
- generated `serve/qfn_engine.py`: not touched (neither its source nor it appear in the diff).
- tests: 25/25 named modules pass at HEAD; `maya-ds4` rebuilds clean at the final commit and runs.
- paths outside the repo / secrets: none.
