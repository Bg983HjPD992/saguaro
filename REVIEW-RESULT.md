# REVIEW-RESULT — onemode-review-e

FIX-FIRST

Range reviewed: the six fix commits `985152f4f8..54fc78e8b6` on branch `saguaro/q1-onemode-review-e`
(`ede766723e`, `ccdfaa702a`, `db6a2cb89f`, `efc7dc668b`, `23ffd99801`, `54fc78e8b6`), against
PLAN-onemode-review-e.md and REPORT-onemode-review-e.md. (The brief's literal range `54fc78e8b6..HEAD`
is only the report commit `f9721ee504`; the code under review is the six fixes that report describes.)
Review only, as the plan directs: nothing compiled, no test run, no GPU touched.

Summary: the report is careful and mostly right, but its item 3 reviewed `efc7dc668b`'s `_leave_slot`
and confirmed it ("does not wait forever", "cancel handled", "fairness handled") while missing two
defects in it. The plan's item 3 names a follow-up, `aac6ea08d3`, that exists precisely to correct
those two defects — and `aac6ea08d3` is **not in this branch**. Merging the branch as-is would ship a
wait-for-room mechanism that can stall ~5 s per poll and can let a second waiting request cut the
first off after one token. That is what holds the merge.

---

## The finding that changes the verdict

### SHOULD FIX — holds the merge: `_leave_slot` ships with the two defects `aac6ea08d3` fixes

The plan's item 3 is "efc7dc668b + aac6ea08d3 (only one refused request at a time in the main
context)". `aac6ea08d3` ("serve: requests no slot has memory for answer one after the other, at
once") is on `saguaro/q1-onemode-rc4` / `q1/solo-mode-flag-4` and is **not an ancestor of HEAD**
(`git merge-base --is-ancestor aac6ea08d3 HEAD` → absent). It corrects two defects in
`efc7dc668b`'s `_leave_slot`, which the branch does contain:

1. **The wait polls a blocking `exit_code()`.** `serve/qfn_engine.py:2613` — each pass of the wait
   loop calls `self.exit_code()`, and `serve/qfn_engine.py:1397` does
   `self.proc.wait(timeout=5 ...)` while the engine runs. So a request waiting for room sits up to
   5 s per pass: a slot that frees, or a client cancel, is not noticed for ~5 s, and the 10 s
   heartbeat cadence is stretched. `aac6ea08d3` replaces it with `self.alive()`
   (`serve/qfn_engine.py:1381-1383`, a non-blocking `poll()`). The report's "cancel ... handled" is
   true only per-pass; each pass is up to 5 s late.

2. **Two waiters can both take the main context.** `serve/qfn_engine.py:2616-2617` —
   `if not any(self.slot_busy): return True` has no guard. Two requests refused by slots, each having
   freed its own slot, can both observe "nothing busy" and both return True, then both head for the
   solo leg. `aac6ea08d3` adds a `solo_leg` guard (only the first sets it and returns True; the rest
   keep waiting) and its message names the symptom: the second "took the first one's move to the main
   context for its end: it tried a slot again and stopped the first after one token." A user's
   generation is cut to one token by a concurrent request.

User would see: under memory pressure with two conversations refused at once, one is silently
truncated to a single token; and any waiter reacts to freed slots / cancels up to ~5 s late. Checked
by reading `_leave_slot` (`serve/qfn_engine.py:2593-2626`), `exit_code`
(`serve/qfn_engine.py:1385-1399`), `alive` (`serve/qfn_engine.py:1381-1383`), and `git show
aac6ea08d3`.

Recommendation: bring `aac6ea08d3` into the branch (it is the fix the plan already names) or apply
its two changes; do not merge `efc7dc668b`'s `_leave_slot` as-is.

---

## The report's other findings — re-checked, stand

- **Item 1 (`ede766723e`, aux_cpus).** The three MINORs stand. `off_host_target_locked`
  (`engines/qfn/include/strata/platform/aux_cpus.hpp:295-312`) does fall back to the workers' CPUs
  when every allowed CPU is the host's or a worker's (`build(false)` wins), is not package/NUMA
  aware, and excludes no CPU for the host when `host_cpu == -1`. `release_host_inheritors`
  (`aux_cpus.hpp:329-349`) is safe against threads that end (ESRCH → skip) and reads the host's live
  mask. Confirmed.
- **Item 2 (`ccdfaa702a` + `db6a2cb89f`, fresh_room).** The SHOULD FIX stands. `keep` adds the
  picture encoder's `vlen_extra_b` only for card 0 (`engines/qfn/src/program/generate.cpp:16596-16597`),
  so a picture read on a non-zero card keeps nothing extra; the prompt-read buffers rely on the
  reserve/1 GiB headroom. Free memory is measured per card (`OnDevice on(dev)` then `cudaMemGetInfo`,
  `generate.cpp:16589-16594`). The budget is not monotonic — the settle path now rests only while
  `gv[k].lo < gv[k].top` (`generate.cpp:22933`). AMD free-memory correctness is unsettled by reading;
  left to the manager.
- **Item 3 (`efc7dc668b`).** See the finding above. The report's own SHOULD FIX — a prompt that can
  never fit has no distinct error and no bound on the wait-and-retry — also stands; `aac6ea08d3` adds
  neither a bound nor a fit check.
- **Item 4 (`23ffd99801`, QuietDevice).** The confirmations stand. `window_begin`
  (`engines/qfn/include/strata/core/window_guard.hpp:58-72`) yields to a waiting hold only while
  `!turn`, and a hold is refused after the limit, so windows are not starved; `quiet_depth` is
  thread_local so two threads cannot deadlock on each other's hold. The MINOR (most callers fold
  `cudaErrorNotReady` into a generic sync failure; only `generate.cpp:7847` distinguishes it) stands.
  The two-holders note is pre-existing, not introduced here.
- **Item 5 (`54fc78e8b6`, host_room).** The confirmations stand. `host_room(n, most) =
  max(n, min(bit_ceil(n), most))` (`engines/qfn/src/prefill/prefill.cpp:916`) never returns below
  `n`; the caps match the largest chunk (`prefill.cpp:2486-2488`, `:5057`, `:5076-5078`);
  `cpu_x_n`/`cpu_rows_n` are capacities and the copy still uses `want` (`prefill.cpp:5066`), so
  rounding up is safe.

---

## The brief's cross-checks

- **Feature OFF.** None of the five fixes sits behind a new feature flag; they are always active
  (`ede766723e` is gated on `--aux-cpus` being off, which is the path it changes). There is no
  feature-off path to preserve byte-identically. Worth a manager note: the fresh_room / host_room /
  QuietDevice changes alter the default path.
- **Locks.** `_leave_slot` uses the `slot_cv` condition only, no nested acquire; `qsa_host_grow`'s
  `unlocked` lambda (`engines/qfn/src/core/layer.cpp:1199-1206`) drops `g_host_mu`, resets and
  re-acquires the QuietDevice, then re-locks — no nested non-reentrant acquire. No finding.
- **Threads / stdout.** The new prints are single-line (`fprintf(stderr, ...)` in fresh_room,
  `generate.cpp:16600`; `print(..., flush=True)` in `_leave_slot`, `qfn_engine.py:2605`), so no line
  interleaving. No finding.
- **Generated file.** `serve/qfn_engine.py` is hand-maintained — its header says "This file is the
  source: edit it directly", and there is no `tools/saguaro/extract_qfn_engine.py` or
  `engines/qfn/serve/server.py` in the tree. Editing it directly is correct; the "changed only via
  source + generator" check does not apply. No finding.
- **Tests.** The changes have real tests — `slot_idle_test.cpp` (fresh_chunks),
  `window_guard_test.cpp` (the back-to-back-window and refusal cases),
  `test_batch_admit_fallback.py` (the wait-for-room and cancel cases). None were run (the plan says
  "no tests"); they are listed for the manager. Nit: `serve/test_batch_admit_fallback.py:25-26`
  imports `time` twice.
- **Paths / secrets.** The diff adds no absolute paths and no secrets (grepped the added lines). No
  finding.

---

## GPU / card checks left to the manager (none run here)

1. **AMD free-memory correctness (item 2).** On an AMD card, confirm `cudaMemGetInfo` inside
   `fresh_room` (`generate.cpp:16590`) reports the right free figure, and that `vmm_granularity` /
   `qsa_slot_budget_add` behave as on CUDA.
2. **Picture encoder on a non-zero card (item 2).** If a picture read can run on a card other than 0,
   confirm whether `vlen_extra_b` should be kept free on that card too (`generate.cpp:16597`).
3. **Oversized-prompt behaviour (item 3).** With the engine kept busy by other traffic, send a prompt
   too large for any slot and confirm it surfaces a clear error rather than spinning.
4. **The two `_leave_slot` defects above**, on a real engine under concurrent memory pressure (two
   refused conversations at once; a cancel during the wait).
5. **CPU-side modules on a real box** (`window_guard_test`, `aux_cpus_test`, `slot_idle_test`, the
   serve suite) — a card run confirms the back-to-back-window and few-core behaviour end to end.