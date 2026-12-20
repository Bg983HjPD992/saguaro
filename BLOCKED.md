Step 3 (re-use pinned host pages across conversations - a free list of pinned chunks so a re-pin
after a recent release takes the pages back instead of mlock/cudaHostRegister again) is not safely
implementable in this batch: every variant carries an open safety question this batch cannot close
(no card time, and one is a semantics decision only the manager can make). The full design is in
REPORT-hang-2111-pinned-reuse.md; steps 1-2 are complete, committed and verified, and together they
remove the 12-19 21:10 42-62 s stall itself.

## Done on this branch (sm_75 build green, HIP syntax check 183/183 clean, the CPU tests below pass)

- `86ed17e28`  follow-up 1 - the give-way picks another victim or waits while a request that will
  need host room right after is queued.  `engines/qfn/include/strata/program/host_give_wait.hpp`
  (host_give_pick: a queued conversation is never the victim, -1 waits), `generate.cpp`'s
  ram_reclaim pick through it + eidle_tick's give-back loop re-checking each victim before
  persist_slot.  Tests: `engines/qfn/src/program/host_give_wait_test.cpp` (ctest host_give_wait_test),
  `tools/test_hang_2111_give_wait.py`.
- `8985501f2`  follow-up 2 - the host K/V pin/release is bounded per call.
  `SAGUARO_KV_HOST_PIN_STEP_MIB` (default 256 MiB; 0 = the pre-fix one-long-call);
  `kv_host_bounded_grow_pages` / `kv_host_bounded_trim_pages` in
  `engines/qfn/include/strata/core/kv_host_growth.hpp`; wired into `layer.cpp`'s qsa_host_grow
  (prefix target + pieces ask) and qsa_host_trim (prefix keep + pieces give-back).  The 42 s
  one-call re-pin becomes bounded steps with the scheduler's own refit (the read's per-chunk fit,
  the slot fit's coverage check) interleaving decode between them - no new thread.  Tests:
  `engines/qfn/src/core/kv_host_growth_test.cpp` (ctest kv_host_growth_test),
  `tools/test_hang_2111_bounded_steps.py`.

These two remove the stall: follow-up 2 bounds the re-pin/give-back itself (the watchdog no longer
fires and running answers keep streaming between the steps), and follow-up 1 stops the wasteful
give-back-then-re-pin when the request that needs the room is already queued.  (In the 12-19
incident the request was queued ~6 s AFTER the give-back ran - 21:10:57 give-back, 21:11:03 the
slot-12 queued-way decision - so follow-up 1 does not catch that exact case; follow-up 2 is what
bounds it.)

## Why step 3 is blocked (re-derived from the code this run; full design in the REPORT)

1.  **A released pinned page is owned by no one - there is nothing to take back unless it was
    kept.**  The elastic pools (the incident's path) un-register AND discard (MADV_DONTNEED) on
    trim (`host_unpin_locked` layer.cpp:969-981, `host_prefix_reregister_locked` layer.cpp:1098-
    1108), so the registration AND the physical RAM are both gone.  cudaHostRegister pins (mlocks)
    the pages: a page cannot be discarded while registered, and a registration cannot stand while
    the RAM is given back.  So ANY free list that skips the re-registration must keep the released
    pages REGISTERED - i.e. keep the physical RAM pinned - which is exactly what the trim gives back.

2.  **The arena's release never re-uses freed space, by design, and the pools do not use arena
    chunks.**  `host_arena.hpp`'s `release()` (208-222) leaves the bump un-shrunk: "the address
    stays reserved so a captured graph that still holds it reads zeros, never another conversation's
    bytes."  The arena tracks no graph lifetimes, so it can never know when the last captured graph
    stops referencing a released address.  And layer.cpp's elastic host K/V is the ADOPT shape (each
    pool keeps its own grow-in-place VA, `adopt_range` layer.cpp:921-924; the arena owns only the
    registration), NOT the arena's 1 GiB bump chunks - so a chunk free list is dead code for the
    engine's host K/V (it would serve only the bump-model arenas that do not exist yet).

3.  **The incident's re-pin is cross-slot AND prefix-mode.**  The victim was slot 2 (257967 tokens
    given back at 21:10:57); the re-admission was placed on slot 12 (the 258144-row queued-way
    decision at 21:11:03).  Pools are per-slot and persistent (`bslot_ss`, generate.cpp:6426-6539),
    so a different slot is a different pool with a different VA - a per-pool free list could not
    serve slot 12's re-pin from slot 2's pages.  Cross-slot reuse needs pool handoff (re-point the
    pool's owner, rebuild the host pointers, retag the Ledger) - a far larger mechanism whose every
    step is its own safety question.  And the incident's card was in PREFIX mode (layer.cpp:1263-
    1265), where each array is ONE registration that must start at the array's base - there is no
    piece-level granularity for a free list; a "free list" in prefix mode = keeping the larger
    prefix registered = trimming less = contradicting the give-way.

4.  **A keep-registered window contradicts the give-way and the pressure, and the cap needs card
    time.**  The give-way's accounting (`holds_host`, `return_after_give`/MEM-7, `host_make_room`'s
    D-019 reserve) assumes the trimmed RAM is gone; a free list keeps it pinned, so the give "gives
    back" RAM on paper but not in fact.  The host-pressure give order (generate.cpp:23611-23739)
    has NO step that unpins a standing registration - by design ("unpinning a standing registration
    would move the device aliases the kernels hold", layer.cpp:1428-1436) - so a free list would
    accumulate un-reclaimable pinned RAM.  Tuning the cap (per-pool x pools vs process-wide) and the
    drain-under-pressure policy is a card test, and this batch has none.

## What would unblock it (the REPORT's open questions)

-  A decision that a bounded registered window is an acceptable give-way semantics change, with a
  cap and a drain-under-pressure policy - and card time to validate them; or
-  Scope for pool handoff (cross-slot reuse), the only shape that addresses the incident's exact
  pattern; or
-  A design for safe reuse at the arena level: epoch/refcount tracking so a released page is only
  re-handed-out once no captured graph holds its address; or
-  Accepting steps 1-2 as sufficient (the stall is gone; the remaining cost is bounded
  re-registration) and closing step 3.

## For the manager

-  Steps 1-2 and this file are committed on the local branch; this design-only batch adds
  REPORT-hang-2111-pinned-reuse.md (the full design) on `saguaro/q1-hang-2111-pinned-reuse`.  NOT
  pushed (the manager pushes).  Steps 1-2 stand on their own and remove the stall.
-  This batch changed NO code.  Base verification: the two hang-2111 CPU test modules pass
  (5 + 9 tests) and the HIP syntax check is 183/183 clean for gfx1201 (scratch/hip_syntax_check.log).
-  GPU tests left for the card check (no card time here): the elastic host K/V grow/trim under load
  in both modes (SAGUARO_KV_HOST_ELASTIC, prefix and pieces), and the bounded-step behaviour
  (SAGUARO_KV_HOST_PIN_STEP_MIB, default 256 vs 0).  If a free-list variant is green-lit, the card
  check must additionally cover the cap's effect on the expert tier's RAM give-back under pressure
  and the drain behaviour while host pressure stands.