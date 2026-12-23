# BLOCKED

The gl-speed-graphs branch's one surviving FIX-FIRST ground is a manager action: the plan's "with the host
syncs removed from the step (device-side picks; the step's host reads move off the critical path)" clause
(PLAN-gl-speed-graphs.md:4) is not done, and the coder cannot close it without a manager re-scope decision or
card access.

## Why it is blocked, not coder-fixable

- **Device-side picks conflict with the plan's own byte-identical bar.** The split count is the reduction
  order - "the order is the contract" (include/maya/kernels/glimmer_splitk.hpp:7, the policy at :36-41) - and
  the walk arm (the comparison the switch exists for) computes it on the host from host-resident descriptors
  with no device sync anywhere (glm_model.cpp's stage_step, :1251-1286, comment :1255). A device-side pick
  that depends on device state would produce split counts the host policy does not, changing the bits and
  breaking "keep greedy byte-identical to no-graph" plus the card A/B's parity arm; a device-side pick that
  reproduces the host policy exactly removes no sync, because the host pick is already free. The genuine
  device-side pick the clause names is a kernel redesign the current step has no target for.
- **The host reads off the critical path are a scope decision.** The remaining per-step host syncs are the TP
  collectives and the stage hand-off (the merged tp lane's reviewed, lockless GlmTpComm / GlmHandoff protocols)
  and the drafter's feed. Moving them off needs QFN's event / doorbell shape - a protocol redesign in another
  lane's reviewed code - and the plan's own "follow QFN's own design" clause keeps host phases between graphs
  (engines/qfn/src/core/session.cpp:598-702's pre/post split, quoted at :636: the host runs the CPU pool
  between the two graphs). Which reading of the plan wins is the manager's call.
- **Neither form can be validated without a card.** The graph route's runner is card-only (the CPU backend
  refuses the route - glm_graphs.hpp's graph_mode first line), and this run - the coder's fix round and this
  review - is forbidden GPU work (the cards serve other work). Building either redesign here would risk the
  byte-identity bar that the F1 fix (d6f460198, verified fixed in REVIEW-RESULT.md) exists to restore, with
  no card to check it on.

## What was tried

- The coder fixed everything coder-fixable: F1 - the TP-source stage boundary's hand-off push never issued
  (the correctness FIX-FIRST; d6f460198, verified fixed and pinned by glm_graphs_test's test_protocols, 153
  checks 0 failed) - and all four cheap nits (N2 3fbabc69b, N3 cd1939746, N4 4058cacf1, N1 ce5f3fd1b; N5
  addressed by F1's shape-level pin). FIX-REPORT.md surfaced the clause rather than deferring it silently
  (FIX-REPORT.md:133-170), naming the unblock paths.
- This review re-verified every fix first-hand (REVIEW-RESULT.md) and re-ran the full check set at HEAD
  be55af532, CPU + build only, no GPU: the CPU build up to date; the nine named test modules one at a time at
  the FIX-REPORT's exact counts (graphs 153/0, model 114/0, layout 150/0, kv_tier 174/0, layer 16980, comm
  537, split 112, place 48/0, mmvq_route 526/0); the CUDA sm_75 compile build rc 0 (glm_mem.cu +
  glm_model.cpp force-rebuilt under nvcc 13.1.115, arch 75 verified, zero warnings naming any diff file,
  saguaro-model links); the HIP syntax check rc 0 with the brief's exact command (models/ 35 of 35 carries
  glm_mem.cu's HIP path, gfx1201); check_env_ban 3140 reads rc 0; gen_env_switch_table --check rc 0;
  check_non_linux 642 entry points rc 0. Logs under scratch/review2-*.
- The prior review (cb173d7bd) already ruled this clause a missing required item and routed it to the manager
  ("the manager may re-scope, but as written the clause is not done"); this review confirms the routing and
  writes BLOCKED.md so the manager is told at once, per the run's instruction for FIX-FIRST grounds the coder
  cannot fix.

## What would unblock it

Either (a) a manager re-scope decision - accept REPORT-gl-speed-graphs.md's follow-up framing (the ~1,190
per-launch syncs ARE gone for captured segments; the two named fuller forms are follow-ups, REPORT Open
questions 1 and 3, REPORT-gl-speed-graphs.md:234-249), which closes the conformance gap with no code; or
(b) card access - implement and validate the device-side-pick and event/doorbell redesigns against the
byte-identical bar on a card (the A/B's parity arm, REPORT-gl-speed-graphs.md:197-224, is where any such
change lands). Both are the manager's call; the branch's code is otherwise in mergeable shape (REVIEW-
RESULT.md: every prior finding verified fixed, all checks green).