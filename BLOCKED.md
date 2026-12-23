# BLOCKED - qfn-mu6b-metal-step

FIX-FIRST ground the coder cannot fix: the plan's remaining MU-6 items - MetalStep = the window's forward over
runtime-owned SeqView/KvView, the store saving the parts, and deleting the seam's ~64 #if sites + the window's own
slots/checkpoints - all require the P4 split (a models/qfn Model + sched/conv units) that this tree has not done,
which is a scope/sequencing decision only the manager can make.

## Why

The plan (PLAN-qfn-mu6b-metal-step.md) names four "Do:" items; the branch delivers one ("declare the state
parts", a264fe667 + 79ed7b1fe, reviewed clean in REVIEW-RESULT.md). The other three are not done, and the coder's
evidence for why they cannot be done here checks out against the tree (reviewer-verified):

- The P4 split has not happened: docs/dev/P4-SPLIT-MAP.md:3 says "Analysis only - no engine code moves in this
  job"; QFN's host path is still the monolithic engines/qfn/src/program/generate.cpp (~31K lines).
- The seam's `#if SAGUARO_GPU_METAL` arms (68 sites across verify/prefill/mtp/session/conversation_*.cpp) ARE the
  Metal handoff; deleting them needs a `models/qfn` Model implementing `saguaro::model::Model` - `models/` holds
  only fake/glimmer/nemochonk, and QFN never implements or calls sm::Model.
- The store cannot save the parts yet: `conv::Store` (runtime/conv) is not wired into QFN's conversation path (a
  grep over engines/qfn/ returns nothing); QFN saves through its own conversation_state.cpp ->
  ConversationCheckpoint -> window checkpoint_save/restore. Deleting the window's slots/checkpoints needs the
  store wired first - MU-6's store unit, behind the same P4 split.
- MetalStep over runtime-owned SeqView/KvView moves ~2.7K lines of engines/qfn/metal/src/engine/window.cpp into a
  sm::Model implementation; the Metal build is macOS-only and cannot be compiled, let alone run, on this Linux box
  (check_non_linux SKIPs window.cpp for lack of the Mac SDK). Landing it unverifiable would risk the Mac gate host.
- The MU-6 row itself (ref/DESIGN-metal-unify.md:405) lists deps "P4 split units (sched/conv)", size L x2.

## What was tried

The one item that is pure, Linux-checkable and safe to land ahead of its consumer - the state-parts declaration
(DESIGN-metal-unify section 2 rule 2) - was done, tested, and verified: the declaration matches the design's eight
parts/names/order/figures (metal_state_test pins both engine shapes, standalone + ctest pass), the HIP syntax
check is rc 0 (264/264 engines/qfn, gfx1201), check_non_linux rc 0, and a full CUDA 13.1 sm_75 configure +
all-targets ninja build is rc 0 (920 targets). The Mac card round (G1/G4/G3) is written out exactly in the REPORT.
The remaining items were not attempted: each is a behaviour-affecting Metal/store change that cannot be compiled
or checked here, or a deletion that would leave the Metal build with no handoff.

## What would unblock it

A manager decision between:

1. Do the P4 split of QFN's host path first (models/qfn Model + the sched/conv units - the job P4-SPLIT-MAP maps
   but never executes), then resume MU-6's MetalStep + store unit + deletions on top; or
2. Rescope MU-6 (e.g. keep the declaration + seam as MU-6's Linux-checkable half and move the rest under the P4
   split's own plan).

Either way the Mac card round (G1 greedy-identical on the fixed set, G4 save->restart->restore through the store's
parts, G3 throughput + give-way/regrow) and the pooled-figure reconciliation (step.hpp's 32 B/cell vs the window's
~128 B/cell - the MSL qsa kernels' stride decides; must be settled before the store saves `pooled`) are owed there.

GPU work owed to the manager regardless (none run in this review or the build): the 149 GPU-linked ctest entries
and the engine's first card run, and the Metal build + MetalStep test on the Mac once the code lands.