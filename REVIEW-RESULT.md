# REVIEW-RESULT — onemode-review-e (second round)

MERGE-WITH-NITS

Range reviewed: `54fc78e8b6..HEAD` (HEAD = `34d4435d76`, branch `saguaro/q1-onemode-review-e`):
`f02039a09b` ("serve: requests no slot has memory for answer one after the other, at once" — the
cherry-pick of `aac6ea08d3`), `34d4435d76` (the duplicate-import nit), and the two documents in the
range (`REPORT-onemode-review-e.md`, the previous `REVIEW-RESULT.md`). Reviewed against
PLAN-onemode-review-e.md, REPORT-onemode-review-e.md, and the previous REVIEW-RESULT (`986e18da40`,
FIX-FIRST); the coder's fix report for this round is the untracked FIX-REPORT.md (house style: the
file is past the shared exclude), whose claims I verified below. Review only, as the plan directs:
nothing edited, nothing compiled, no test run (the plan says "No GPU runs, no tests" and names no
test module), no GPU touched.

Summary: the previous round's FIX-FIRST blocker is resolved. `f02039a09b` is a faithful cherry-pick
of `aac6ea08d3` — the fix the plan's item 3 names — and both defects it corrects are gone;
`34d4435d76` drops the nit. What remains is the standing SHOULD FIX / MINOR items from the earlier
range (pre-existing, ranked by the previous round as not holding the merge) and one residual risk:
the new tests have never been run, because the plan forbids running them.

---

## The previous FIX-FIRST finding — fixed, verified

1. **The blocking `exit_code()` poll — fixed.** The wait loop now polls `self.alive()`
   (`serve/qfn_engine.py:2626`), a non-blocking `proc.poll()` (`serve/qfn_engine.py:1382-1384`).
   `exit_code()` — the one that sits up to 5 s on `proc.wait(timeout=5)`
   (`serve/qfn_engine.py:1398`) — is now reached only on the dead path (`serve/qfn_engine.py:2627`),
   where the process has already exited. A freed slot or a client cancel is noticed within one
   0.5 s wait pass (`serve/qfn_engine.py:2635`) instead of up to ~5 s; the 10 s heartbeat cadence
   (`serve/qfn_engine.py:2636-2638`) is no longer stretched.

2. **Two waiters taking the main context at once — fixed.** The `solo_leg` guard
   (`serve/qfn_engine.py:1158`) is set only under `slot_cv` and only while it is `None`
   (`serve/qfn_engine.py:2629-2632`), so only the first waiter returns True. `_end_solo_leg`
   (`serve/qfn_engine.py:2598-2603`) clears it with an identity check (`solo_leg is cancel`) and
   notifies. I traced every exit of `generate_batched`: the guard is released early at
   `serve/qfn_engine.py:2199` (the to_solo re-check finds a slot taken meanwhile) and at
   `:2244` (the solo leg's DONE is read), and the `finally` at `:2509` calls `_end_solo_leg(cancel)`
   at `:2542` on **every** other exit — the returns (`:2176`, `:2193`, `:2313`, `:2317`, `:2329`,
   `:2459`, `:2465`, `:2508`, and the cancel exit `:2639`) and the raises (QueueWaitExpired `:2210`,
   `:2339`; EngineDied `:2483`; GpuBusy `:2388`; raise_bad_finish `:2249`, `:2435`, `:2504`, `:2506`;
   EngineNonFinite `:2418`; the `:2383` re-raise). No path leaves the guard stuck: a request that
   never held it never clears another's (identity check), and every holder's exits funnel through
   the finally. The truncation symptom (the second waiter cutting the first to one token) cannot
   occur: while a solo leg runs, the other waiters take neither return (`:2629` gates both) and
   keep waiting.

3. **The nit — fixed.** `34d4435d76` removes exactly the duplicate `import time`
   (`serve/test_batch_admit_fallback.py:26`), nothing else.

Cherry-pick fidelity, checked: `git diff aac6ea08d3:serve/qfn_engine.py f02039a09b:serve/qfn_engine.py`
and the same for `serve/test_batch_admit_fallback.py` are both empty — the fix is byte-identical to
the commit the plan names, not a re-implementation.

Observation, not a finding: while a solo leg runs, room-waiters cannot take the `return False`
retry-a-slot path either (`serve/qfn_engine.py:2633-2634` is gated on `solo_leg is None`) — they
wait for the guard to clear. That is the plan's item 3 ("only one refused request at a time in the
main context") made exact; the wait is bounded by the holder's generation, and new requests still
take slots directly (the slot path never consults `solo_leg`).

---

## The brief's cross-checks on this diff

- **Correctness.** No new correctness bug found. `no_room` is incremented once (`:2622`) and
  decremented in the `finally` (`:2640-2641`) on every exit including cancel; the slot is freed and
  its claim discarded before the wait (`:2610-2614`); a re-refusal after a promoted solo leg
  re-enters `_leave_slot` cleanly (the guard was cleared at `:2244`).
- **Feature OFF / byte-identical paths.** Nothing here sits behind a flag; the changes activate
  only on the memory-refusal path (BADM 0 ram/solo). With no refusal, `to_solo` stays False
  (`:2183`), the re-check (`:2195-2199`) and `:2244` never run, and the finally's `_end_solo_leg`
  (`:2542`) is a no-op for a request that never held the guard — one extra short `slot_cv` acquire
  per request exit, no observable change. The normal admission/decode paths are untouched.
- **Locks.** No nested acquire of a non-reentrant lock. `slot_cv` is a `threading.Condition`
  (`:1155`, RLock by default); none of the three `_end_solo_leg` call sites holds `slot_cv` (the
  `with` block at `:2196-2197` ends before `:2199`; `:2244` and `:2542` hold nothing), `notify_all`
  runs under the lock (`:2603`), and the wait loop's `Condition.wait` releases it while parked
  (`:2635`). Two holders cannot block each other: the guard is per-engine state guarded by one lock,
  and `_end_solo_leg` only ever clears its own holder's claim.
- **Threads / stdout.** The diff adds no print to `serve/qfn_engine.py` (the refusal print at
  `:2618-2621` is pre-existing from `efc7dc668b`); the new test's prints are inside the fake-engine
  subprocess, and the driver's stdout is redirected in the tests. No line-interleaving risk.
- **Generated file.** The check does not apply to this tree: `engines/qfn/serve/server.py` and
  `tools/saguaro/extract_qfn_engine.py` do not exist (globbed), and `serve/qfn_engine.py`'s header
  says "This file is the source: edit it directly" (`serve/qfn_engine.py:2`). Editing it directly is
  the tree's own convention; the commit does exactly that, as `aac6ea08d3` did.
- **Tests that really exercise the change.** By reading — they were not run (the plan says no tests
  and names no module; listed for the manager). The stub test (`serve/test_batch_admit_fallback.py:198-207`)
  now stubs `alive`/`solo_leg` and drives the new wait loop for real: a cancel during the wait ends
  it with the slot freed, the claim discarded and `no_room` back to 0. `SeveralWithoutRoom`
  (`:264-305`) drives `generate_batched` end to end against a fake engine: one refused request goes
  on at once (`:294-298`), four answer one after the other, all complete, and the final state is
  clean (`:300-305`) — the exact shape of the fixed defect. I checked the fake's lines against the
  driver's parsers: `BADM <slot> 0 solo` matches `:1860-1863` (cont False, why "solo" → the
  `:2445-2451` fallback); the DONE lines match `_parse_done` (`:1493-1506`, lenient at 14/16 fields);
  the fake's `int(f[1])` on the GEN field is safe because `sampling_keys({})` is `""`
  (`:1704-1705`); `raise_bad_finish("length")` is a no-op (`:377-384`); `_shorter_waiting` is false
  for equal-length prompts (`:2146-2149`), so `give_way` never books a slot in these tests; and
  `others()` (`:2220-2222`) stays false while the waiters hold `no_room`, so no STOP cuts a solo leg
  short. MINOR: the GEN-line bound `<= 12` (`:304`) is a heuristic — a retry-churn flake would fail
  the test rather than mark a product bug. The real residual risk is that these tests are unrun.
- **Paths / secrets.** Grepped every added line of the diff: no absolute path outside the repo, no
  secret. The test's files live in its own `tempfile.TemporaryDirectory`, as the existing tests do.

---

## Standing findings from the earlier range (pre-existing; not introduced by this diff)

Carried over at the ranks the report and previous round gave them; the C++ tree is untouched by this
range, so their file:line pins still hold.

- **SHOULD FIX — item 3's never-fitting prompt (`efc7dc668b`, still open).** The wait loop has no
  fit check and no bound on wait-and-retry (`serve/qfn_engine.py:2625-2639`); `f02039a09b` adds
  neither (confirmed by reading; FIX-REPORT leaves it deliberately as new design). Under sustained
  load an oversized prompt can cycle wait→refuse→wait and finally surface whatever the solo leg
  produces. Not verdict-holding, consistent with the previous round; manager check 3 below covers
  the behaviour.
- **SHOULD FIX (borderline MINOR) — item 2 (`ccdfaa702a` + `db6a2cb89f`).** `fresh_room`'s `keep`
  adds the picture encoder's `vlen_extra_b` only for card 0
  (`engines/qfn/src/program/generate.cpp:16596-16597`); the slot budget is not monotonic (the
  settle path now rests only while `gv[k].lo < gv[k].top`, `generate.cpp:22933`); AMD free-memory
  correctness is unsettled by reading. Stands; GPU/card checks below.
- **MINOR — item 1 (`ede766723e`).** `place_off_host`'s fallback chain can land the read worker on a
  pool worker's CPU on a core-poor box, it is not NUMA/package aware, and it excludes no CPU for the
  host when `host_core == -1`
  (`engines/qfn/include/strata/platform/aux_cpus.hpp:295-312`). Stands.
- **MINOR — item 4 (`23ffd99801`).** Most callers fold `cudaErrorNotReady` into a generic sync
  failure (only `engines/qfn/src/program/generate.cpp:7847` distinguishes it). Stands.
- **Item 5 (`54fc78e8b6`).** The report's and the previous round's confirmations stand; nothing
  further.

---

## GPU / card checks left to the manager (none run here)

1. **AMD free-memory correctness (item 2).** On an AMD card, confirm `cudaMemGetInfo` inside
   `fresh_room` (`generate.cpp:16590`) reports the right free figure, and that `vmm_granularity` /
   `qsa_slot_budget_add` behave as on CUDA.
2. **Picture encoder on a non-zero card (item 2).** If a picture read can run on a card other than
   0, confirm whether `vlen_extra_b` should be kept free on that card too (`generate.cpp:16597`).
3. **Oversized-prompt behaviour (item 3).** With the engine kept busy by other traffic, send a prompt
   too large for any slot and confirm it surfaces a clear error rather than spinning.
4. **The fixed wait-for-room under real concurrency.** Two refused conversations at once, and a
   cancel during the wait — the two defects `f02039a09b` fixes, on a real engine under memory
   pressure.
5. **CPU-side test modules — none run here (the plan names none).** Above all
   `serve/test_batch_admit_fallback.py` (the stub, the wait/cancel case, and the new
   `SeveralWithoutRoom` pair — the unrun new tests are this diff's main residual risk; they are
   CPU-only, fake-engine), plus `window_guard_test`, `aux_cpus_test`, `slot_idle_test` on a real box
   for the end-to-end window and few-core behaviour.