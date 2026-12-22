Unit 2's FIX-FIRST remainder is partly gated on manager scope decisions - the VMM-into-mem/ ownership (report Q3),
whether --describe lands before the full bind (Q2), and the helper-GPU routing scope (Q1) - and the unit's exit
gates are card work; the coder can proceed on the unambiguous remainder (the ~35 direct sites, the named overheads,
the conversation-owned K/V) without waiting on any of them.

## Why

The review's verdict is FIX-FIRST: the plan's required items are missing (REPORT-p7-ds4-port-2.md's remainder -
~35 direct sites, the VMM shapes of ds4_elastic.hpp into mem/'s backend, the raw-alloc allowlist entry's departure,
the planner-sized bind with --describe/--plan, the named overheads at load, the conversation-owned K/V). Most of
that remainder is coder-fixable now and needs no manager input: the sites are mechanical (route each alloc and its
free, F2), the overheads are wirable around the existing OverheadMeter (`runtime/mem/.../load_overheads.hpp:81`),
and the conv K/V is implementable with its L1 tests on the fakes (CPU). Three items are gated on scope decisions
only the manager can make, and they decide how much of the remainder is the coder's to do:

- **Q3 - the VMM-into-mem/ move (plan item 3b).** The elastic pool's driver-entry / `hipMem*` shapes moving into
  `runtime/mem`'s backend is a runtime-library change (the Backend interface gains a VMM family). Who owns it - the
  DS4 port or the mem/ library's owner? DESIGN-p7-ds4.md says "mem/ owns VMM", which reads as the port doing it, but
  the coder flags the ownership as open; doing it when the mem/ owner intends to is wasted/wrong work.
- **Q2 - the --describe/--plan bind (plan item 4).** The bind needs the pack's tensor sizing (a pack reader the tree
  lacks - `models/ds4/ds4_spec.hpp:286-287`: the sizing "is not in ds4.txt ... those fields stay 0 until unit 2's
  pack reader fills them"; no `ds4.txt` in the tree, it is runtime pack data), a machine-facts source for --plan (no
  probe yet - `runtime/mem/.../platform_use.hpp`'s exact NVML/DRM figures "land with the gate wiring"), and the
  design's ModelSpec -> ModelDemand mapping intent (a qfn precedent exists - `engines/qfn/src/core/load_plan_test.cpp`
  - but DS4's vision peak D-031 / NUMA staging / lend shadow are not pinned by the design). Should --describe (the
  clean ModelSpec JSON, a thin wrapper over the tested `describe()`/`to_json()`) land now as a small CPU-only CLI
  while the full bind waits on the sizing + the card gates?
- **Q1 - the helper GPU's scope (~7 of the ~35 sites).** Are `ds4_model.cu`'s `helper_open`/DS4_HELPER allocations in
  scope for unit 2's routing, or deferred with E2 (the ERNIE_RX helper) per unit 1's Q2? Unit 1 said "the helper's
  allocations stay off-ledger" until P9; the coder reads that as the ERNIE_RX helper (`ds4_ernie_rx.cu`), not
  `helper_open`. The ambiguity decides whether the helper cluster routes here or waits. (Routing it additively is
  harmless if out of scope - the routing is observe-only - so this is the softest of the three.)

Separately, the unit's exit gates (GS / G2 / G3 / GM, decode during a 32K read) and the allowlist entry's departure
("leaves at this unit's exit") are card work; the plan's checks exclude card time ("No card time"), so they are the
manager's by design, not a coder blocker.

## What I tried

I verified at the source which parts are genuinely manager-gated rather than coder-omittable: read DESIGN-p7-ds4.md's
U1/U2 sections and ref/REPORT-p7-ds4-port-1.md's "Unit 2" scope (the plan names that section as this job's scope);
confirmed the pack sizing and the machine-facts probe are absent (seats cited above); confirmed a ModelDemand
precedent exists in the tree, so the bind's mapping is buildable but its DS4-specific intent is not pinned by the
design; confirmed the helper-site ambiguity is real (unit 1's Q2 vs this report's reading). I re-ran every plan-named
check first-hand (all green - see REVIEW-RESULT.md), so the FIX-FIRST is about the missing scope, not the landed
work's quality, and the coder-unfixable parts are precisely Q1-Q3 + the card gates.

## What would unblock it

The manager's answers to Q1-Q3 (VMM ownership, --describe timing, helper scope) unblock plan items 3b and 4; the
coder can start the unambiguous remainder (3a's non-helper sites, 5, 6) immediately without them. Scheduling the
unit's card gates (GS/G2/G3/GM, decode-during-a-32K-read) is the manager's for the exit (3c). A FIX-FIRST round
should also close the review's N1 (the one-line `lane_free` untrack at `src/ds4/ds4_model.cu:19632`).
