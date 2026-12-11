# REPORT-onemode-review-e — review of the last five fixes of the candidate

Range reviewed: `985152f4f8..54fc78e8b6` (branch `saguaro/q1-onemode-rc4`), the five commits
`ede766723e`, `ccdfaa702a`, `db6a2cb89f`, `efc7dc668b`, `23ffd99801`, `54fc78e8b6`.

Review only, as the plan directs: no engine or server code was changed, nothing was compiled, no
GPU was run and no test was run. Every finding below is from reading the code in the worktree.
Ranks: **BLOCKS RELEASE / SHOULD FIX / MINOR**. No style remarks.

Summary: no BLOCKS RELEASE found. One SHOULD FIX (item 3, a prompt that can never fit has no
distinct error and no bound on its wait-and-retry). The rest are MINOR edge cases and
confirmations. GPU/card checks left to the manager are listed at the end.

---

## 1. ede766723e — the read queue's thread leaves the host thread's core

What the commit does: the queued-reads worker (`Prefill::enqueue`,
`engines/qfn/src/prefill/prefill.cpp:6732-6735`) now calls `strata::aux_cpus::place_off_host()`
at its start when the `--aux-cpus` feature is off, and `release_host_inheritors()` runs at every
run of reads (`engines/qfn/src/program/generate.cpp:22185-22188` and `:25670-25673`) instead of
once via a `static` lambda.

**The sweep is safe against threads that end meanwhile — confirmed.**
`release_host_inheritors` (`engines/qfn/include/strata/platform/aux_cpus.hpp:329-349`) calls
`purge_locked` first (drops dead tids from `original`/`owned`, `aux_cpus.hpp:211-214`), then for
each tid from `/proc/self/task` calls `sched_getaffinity`/`sched_setaffinity`; both fail with
ESRCH for a thread that ended in the window and the tid is skipped (`aux_cpus.hpp:345-346`). A
tid cannot be reused before the PID space wraps, so a moved-then-reused tid is not a practical
risk. No finding.

**MINOR — on a machine with few cores the read worker lands on a pool worker's CPU.**
`place_off_host` → `off_host_target_locked` (`aux_cpus.hpp:295-312`) tries, in order: every
allowed CPU but the host's and the workers'; then every allowed CPU but the host's; then every
allowed CPU. When every allowed CPU is the host's or a worker's, the second step wins and the
read worker is placed on a worker's CPU — the very contention the commit set out to remove (the
read's first-card part running beside the chats' windows). This is the documented fallback
(`aux_cpus.hpp:292-294`), and the alternative (staying on the host's single core) is worse, but
on a small box the symptom the commit fixes can persist. User would see: on a core-poor host,
the first card's read part still slows the chats' windows. Checked by reading
`off_host_target_locked`; note `aux_cpus_test.cpp` exercises `derive`/`sweep` but never
`place_off_host`'s fallback chain.

**MINOR — `place_off_host` is not NUMA/package aware.**
`off_host_target_locked` excludes only the host's CPU and the workers' CPUs
(`aux_cpus.hpp:300-304`); it never looks at `physical_package_id`. The aux plan's `derive`
(`aux_cpus.hpp:87-116`) is topology-aware, but `place_off_host` runs only when the feature is
off, where there is no plan. On a two-socket box the read worker can be placed on the far
socket. User would see: added cross-socket latency for the read's host-side work on a
dual-socket host with `--aux-cpus off`. Checked by reading `off_host_target_locked`.

**MINOR — if the host core is unknown, `place_off_host` does not avoid the host's real CPU.**
`set_topology` is fed `ht.host_core` (`generate.cpp:7883`); if that is `-1` (topology unknown),
`s.host_cpu` is `-1` and `off_host_target_locked` excludes no CPU for the host, so
`place_off_host` can place the worker on the host's actual core. `release_host_inheritors` is
robust here — it reads the host's live mask with `sched_getaffinity(0, ...)`
(`aux_cpus.hpp:335`) — but `place_off_host` is not. The host is still pinned in that case
(`src/core/session.cpp:999-1004` falls back to `physical_cores(false)[0]`), so the mismatch is
real but only on a box whose topology sysfs cannot be read. Checked by reading
`off_host_target_locked`, `release_host_inheritors` and `session.cpp:995-1005`.

---

## 2. ccdfaa702a + db6a2cb89f — slots take VRAM nobody uses

What the commits do: `fresh_room` (`engines/qfn/src/program/generate.cpp:16586-16605`) gives a
slot short of room memory from free VRAM first, keeping `keep` bytes free, before resting idle
chats or taking the coldest experts; `db6a2cb89f` reads the picture encoder's share from the
shared state (`in_shared->vlen_extra_b`, `generate.cpp:16597`).

**The slots' budget is not monotonic — confirmed, with a caveat.**
`qsa_slot_budget_add` (`engines/qfn/src/core/layer.cpp:1699-1719`) makes chunks;
`qsa_slot_budget_release` (`layer.cpp:1740-1753`) frees them back to the driver, and
`free_to_driver` calls it (`generate.cpp:16945`). So the budget can shrink. The caveat: the
release on the quiet settle path is now gated on `gv[k].lo < gv[k].top`
(`generate.cpp:22933`, changed from an unconditional `while (rest_one(...))`), i.e. idle chats
rest only where experts are missing. On an engine that never goes quiet the budget can stay at
its high-water mark. User would see: after days on a continuously busy engine, the slot budget
holds more chunks than an idle engine would, leaving the expert cache smaller than it could be.
Checked by reading `qsa_slot_budget_*`, `free_to_driver` and the settle-path change.

**SHOULD FIX (borderline MINOR) — what stays free may not cover everything the plan names.**
`keep` is `max(vram_reserve_mib, safe_floor_mib) + 1024 MiB`, plus `vlen_extra_b` only for
card 0 (`generate.cpp:16596-16597`). The comment scopes the 1 GiB to "the windows' graphs, the
drafter" (`generate.cpp:16587-16588`). Two gaps against the plan's list:
- *Pictures*: the encoder's share `vlen_extra_b` is added only when `k == 0`. The same
  `k == 0` gate appears at `generate.cpp:17084`. If a picture read ever runs on a card other
  than 0, its share is not kept free on that card. (If the encoder is always on card 0 this is
  moot — the code does not say so.)
- *A prompt read's buffers*: not named in `keep`; they rely on the reserve/1 GiB headroom.
User would see: on a multi-card box, a picture read on a non-zero card (or a prompt read whose
buffers exceed the 1 GiB headroom) could find the card short and fall back to resting chats or
evicting experts — the behaviour this commit was meant to avoid. Checked by reading `fresh_room`
and the `vlen_extra_b` uses.

**Free memory is measured per card — confirmed.** `cudaMemGetInfo(&fb, &tb)` runs after
`OnDevice on(dev)` (`generate.cpp:16590-16592`), so it reads device `dev`, not a fixed card.

**AMD — needs a card check (listed for the manager).** The measurement is the CUDA entry point
`cudaMemGetInfo`; the tree carries a HIP/AMD compat layer (`include/maya/hip_compat/`,
`engines/qfn/include/strata/core/gfx12_platform_defaults.hpp`) and AMD-specific paths
(`src/core/glm_memory.hpp:18-36`), but I found no AMD-specific free-memory routine in this
range, so whether `cudaMemGetInfo` reports the right free figure on AMD (and whether the VMM
granularity `vmm_granularity(dev)` and `qsa_slot_budget_add` behave the same on ROCm) is not
settled by reading. Checked by reading `fresh_room` and grepping for a HIP/ROCm free-memory path.

---

## 3. efc7dc668b — a request no slot has memory for waits for room

What the commit does: `_leave_slot_or_fail` is replaced by `_leave_slot`
(`serve/qfn_engine.py`): a memory-refused request frees its slot, waits (yielding `None`
heartbeats) for a running request to end, then goes on in the main context when nothing else
runs (`to_solo`) or tries a slot again (`again`).

**It does not wait forever in `_leave_slot` — confirmed.** The wait loop returns `True` as soon
as `not any(self.slot_busy)` (nothing running → solo leg) and `False` when one of the `before`
slots ends or its live record changes (→ try a slot again). With nothing running it goes on at
once; it cannot park forever on an idle engine.

**SHOULD FIX — a prompt that can never fit has no distinct error and no bound on the retry.**
`_leave_slot` raises only on `cancel.is_set() or left <= 0`, where `left` is tokens still to
make, not whether the prompt fits. If the prompt is too big for any slot, every retry is refused
again; the request waits for running requests to end and retries until no slot is busy, then
goes solo. There is no cap on the wait-and-retry cycles and no error that says "this prompt can
never fit". On an engine that always has another request running, a too-large prompt can spin
(wait → refuse → wait) for as long as the engine stays busy, and the failure the user finally
sees is whatever the solo leg produces, not a clear refusal. User would see: an oversized
conversation hangs instead of getting a prompt-too-large error, for as long as other traffic
keeps the engine busy. Checked by reading `_leave_slot` and its callers (the `again`/`to_solo`
handling around `generate`'s admission branch).

**Cancel and disconnect while it waits — handled.** The loop tests `cancel.is_set()` each pass
and the caller returns on cancel; `finally: self.no_room -= 1` always runs, so the counter is
not leaked. The new test `test_a_cancel_while_it_waits_ends_it_and_leaves_the_other_slots_alone`
covers it. No finding.

**Fairness to later requests — handled.** `no_room` is excluded from `others()`
(`return self.waiting > self.no_room`), so a request waiting for room does not block another
request's solo leg. No finding.

---

## 4. 23ffd99801 — a whole-device wait gets its turn between two windows, or is refused

What the commit does: `QuietDevice` gains `ok()` and a 5 s limit
(`engines/qfn/include/strata/core/window_guard.hpp:89-123`); a hold with no gap is refused and
its caller frees/unmaps/copies nothing. `window_begin` (`window_guard.hpp:58-72`) lets a waiting
hold have its turn. `device_sync` returns `cudaErrorNotReady` on refusal
(`engines/qfn/include/strata/core/capture_lock.hpp:57`).

**Every caller is safe after a refusal — confirmed.** Each `QuietDevice` user checks `ok()`
before doing device work: `device_sync` → `cudaErrorNotReady` (`capture_lock.hpp:57`);
`qsa_host_grow` sets `g_host_failed` and returns false (`engines/qfn/src/core/layer.cpp:1207`,
`:1219`); `qsa_host_trim` returns 0 (`layer.cpp:1360`); `kv_window_shrink_slots` returns 0
(`layer.cpp:2495`); `yarn_trim_device` returns 0 (`layer.cpp:2997`); `bf16_proj` sets `err` and
returns false (`engines/qfn/src/prefill/prefill.cpp:3124`). The refusal happens before any
free/unmap/copy, so there is no half-done state. No finding.

**MINOR — `cudaErrorNotReady` is folded into a generic sync failure by most callers.**
`device_sync` now returns `cudaErrorNotReady`, and the ~90 call sites mostly test
`!= cudaSuccess`, so they stop correctly but report a generic "device sync failed" rather than
"the card was never free". Only `generate.cpp:7847` distinguishes it. User would see: a vague
sync-failure message where a "card never free" message would explain the refusal. Checked by
reading `device_sync` and grepping the callers.

**The hold cannot starve the windows — confirmed.** `window_begin` yields to a waiting hold only
while `!turn` (`window_guard.hpp:65`), and a hold is refused after the 5 s limit, so a window is
delayed at most one hold's wait, not indefinitely. The new window_guard_test cases
("every hold got its turn between back-to-back windows", "a hold without a gap is refused")
cover this. No finding.

**Two holders do not block each other — confirmed, with a note.** `quiet_depth` is `thread_local`
(`window_guard.hpp:52`), so nesting is per thread and two threads cannot deadlock on each
other's hold. But the guard's CAS adds `kQuietOne` per holder (`window_guard.hpp:98`), so two
threads can each stand a hold at once and both proceed; the guard excludes windows, not each
other. If two threads ever take a whole-device hold concurrently they run their device work
beside each other. This is pre-existing behaviour, not introduced here, and the callers are
single-threaded per device in practice. No finding beyond the note.

---

## 5. 54fc78e8b6 — a read's host buffers grow by powers of two

What the commit does: `host_room(n, most) = max(n, min(bit_ceil(n), most))`
(`engines/qfn/src/prefill/prefill.cpp:916`) sizes outgrown host buffers by powers of two up to a
cap; the outgrown buffer is kept (`retire_host`, `prefill.cpp:906-914`).

**The cap is right for every buffer — confirmed.** The caps match the largest chunk each buffer
serves: `host_x`/`cpu_x` at `T_max * N`, `host_rows` at `T_max * K * N`, `host_src` at
`T_max * K`, `host_bounds` at `PeerPrefill::kHostBounds`, `cpu_rows` at `MAXT * n_expert * N`
(`prefill.cpp:2485-2488`, `:5057`, `:5076-5078`). `host_room` never returns below `n`
(`prefill.cpp:916`), so a buffer is always at least the requested size; the cap only bounds the
power-of-two rounding, and when `n` exceeds the cap the buffer is sized to `n`. No finding.

**Nothing is sized by the old exact length any more in the changed paths — confirmed.** The
`grow` lambda (`prefill.cpp:2470-2483`), `cpu_x` (`prefill.cpp:5057`) and `cpu_rows`
(`prefill.cpp:5078`) all go through `host_room`. One subtlety, not a bug: `grow` tests
`cap >= n` against the exact length before rounding (`prefill.cpp:2471`), so a buffer already at
a power-of-two capacity is not re-grown for a slightly larger exact length that still fits —
correct, and it keeps the kept buffers bounded. No finding.

---

## GPU / card checks left to the manager (none run here)

Per the plan and the run constraints, nothing that touches a GPU was built or run. For the
manager:

1. **AMD free-memory correctness (item 2).** On an AMD card, confirm `cudaMemGetInfo` inside
   `fresh_room` (`generate.cpp:16590`) reports the right free figure, and that
   `vmm_granularity(dev)` / `qsa_slot_budget_add` behave as on CUDA. This is the one open
   question reading could not settle.
2. **Picture encoder on a non-zero card (item 2).** If a picture read can run on a card other
   than 0, confirm whether `vlen_extra_b` should be kept free on that card too
   (`generate.cpp:16597`, `:17084` gate on `k == 0`).
3. **window_guard_test / aux_cpus_test on a real box (items 1, 4).** The new window_guard cases
   and the aux-cpus placement are CPU-side, but a manager card run would confirm the
   back-to-back-window and few-core fallback behaviour end to end.
4. **Oversized-prompt behaviour (item 3).** With the engine kept busy by other traffic, send a
   prompt too large for any slot and confirm the request eventually surfaces a clear error
   rather than spinning in the wait-and-retry loop.

## Open questions

- Item 2: is the picture encoder ever scheduled on a card other than 0? The code does not say;
  if it is, the `k == 0` gate on `vlen_extra_b` is a gap.
- Item 3: is the unbounded wait-and-retry for a never-fitting prompt acceptable, or should a
  fit check produce a distinct "prompt too large" error before the first wait?
- Item 1: on a topology-unknown box (`host_core == -1`), is `place_off_host`'s failure to avoid
  the host's real CPU worth hardening, given `release_host_inheritors` already handles it?