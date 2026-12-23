# FIX-REPORT - nc-speed-ep: the re-review's FIX-FIRST settled (the expert-parallel-within-a-group wiring landed) + the cheap nits

The review (REVIEW-RESULT.md, 4548ced8e8) was FIX-FIRST on one gap - under the plan's headline tp-stages
layout the MoE blocks ran on the group's rank 0 alone (the d2d_peer broadcast; EP forced off at bind,
priced off in describe), so the plan's headline MoE half ("half the routed experts on each card of the
pair, both compute their picks at once, one in-pair combine") and its "all 4 should work every step"
criterion were not met for the MoE layers - plus four nits for the within-a-group commit.  All five are
settled: the FIX-FIRST landed (c8e9efacf5), nits 1 and 2 landed (9afbcfe61a, b191ba7577), nits 3 and 4
are the review's own manager items (recorded below, no code).

| review finding | what landed |
|----------------|-------------|
| FIX-FIRST: the expert-parallel-within-a-TP-group wiring | c8e9efacf5 - the group's rank 1 is each trunk MoE layer's far card; the pool pick splits the layer's experts across the pair's pools; both compute their picks at once with the one in-pair combine; the fake test's tp-stages arm's EP sub-run pins it (details §1) |
| nit 1: describe_loaded takes the TP width from stage 0 alone | 9afbcfe61a - the uniformity guard: the width comes from stage 0 only when every group agrees, else the unsplit width (details §2) |
| nit 2: every member uploads the MoE block's replicated moe_read / pre_exp_norm, only rank 0 uses them | b191ba7577 - rank 0 only under a group (details §2) |
| nit 3: the chunked GDP prefill declines under a group - a prefill-throughput note for the manager's A/B | no code - the review's framing is a note, not a defect (the token steps run; the per-head recurrence makes the members' shares exact either way; the gdp_rh booking stays at the whole head count - the review: "fine"); recorded for §5.2 |
| nit 4: the TP arm's drift is reported, not bar-checked - the manager's real-weights call | no code - the plan's first arm (greedy-identity) is what is pinned; the test prints the worst drift for exactly that call; recorded for §5.2 |

No BLOCKED.md was written: the FIX-FIRST was coding with the pieces already landed (the review's own
words), and nothing left is a manager action, a missing tool or file, or a decision only the manager can
make.  `serve/qfn_engine.py` untouched (no engine change needed); no paths outside the repo in code; no
secrets; `PLAN-nc-speed-ep.md` left untracked as found.

## 1. The FIX-FIRST (c8e9efacf5): the expert-parallel-within-a-group wiring

**What the review found.**  Under the plan's combined design - one layout where each pair runs TP2 mixers
AND expert-parallel MoE - the walk's MoE blocks ran on the group's rank 0 alone: bind forced
`costs_.ep = false` for a TP placement (nc_model.cpp:279), describe() priced EP off (nc_spec.hpp), and the
pass broadcast rank 0's MoE output to the members (the d2d_peer at nc_model.cpp:1871-1872).  The second
card of each pair was idle for every MoE block.

**What landed - the wiring.**  Every piece it needs was already landed (the group's Comm, nc_ep.hpp's
share-capped pool pick, ops::ep_merge's order-independent combine, the member cards' peer access); what
was missing was the wiring, and it is exactly the review's:

- **bind** (nc_model.cpp): the group's rank 1 is now each trunk MoE layer's far card
  (`NcExperts::Layer::far_dev` - the same field the layer split's H1 pairing fills).  NcExperts' build
  splits the layer's routed experts across the pair's pools by nc_ep.hpp's own pick
  (`ep_assign_layer` -> `ep_select_pool`, the share-capped hottest-first greedy, NEMOCHONK_EP_SHARE's
  default 0.5), so the group's members hold their halves and both compute their picks at once:
  `moe_finish`'s `experts_->ep(li)` already routes to `ops::moe_experts_ep` - the far card runs its
  experts on its own stream event-ordered beside the owner's (no host wait), the slots come back over P2P
  and the order-independent `ep_merge` lands them where the owner's table has none, exactly once
  (DS4_EP's scheme, 845044096's note).  **The step path needed no change** - the mechanism the plan's MoE
  bullet named ("DS4's SAGUARO_DS4_EP ... port its scheme") was landed as part 3's; the group's members
  are now an EP pair beside the layer split's stages.
- **The bounds, stated plainly.**  A group wider than 2 (the plan's TP4 row, "future NVLink V100s") keeps
  the experts whole on rank 0 - the EP combine is the pair's (DS4_EP is a pair scheme); the walk's mixer /
  dense path stays width-generic.  The MTP block keeps its experts whole on the last stage's rank 0 (it
  runs whole there).  EP is the residency's mechanism - the pools are where the members hold their halves
  - so under the factory default (residency off, the experts uploaded whole on rank 0's moe layer) the
  tp-stages MoE block keeps today's shape; the busy criterion's MoE half ("all 4 should work every step")
  is met for the MoE layers with the cache sized, the shape the manager's EP A/B already runs (§5).
- **The booking follows the wiring.**  `costs_.ep` is no longer forced off for a TP placement (only
  `pair_split` stays off - the NcSplit pair split is the layer split's, a group's members run the block
  together, not across stages); describe() prices EP on for a pair group (off for a wider group's
  whole-on-rank-0 experts); `stage_need`'s member booking already carried the line ("the routed experts
  over tp under EP (the in-pair split)", pinned by place_test's tp_rows - `m0.experts == (experts + 1) / 2`
  under EP).  `stage_ep_bytes` books the owner role's slots for a group's stage (the far's work buffers
  sit on the group's rank 1, as its cut weights do - the stage report describes rank 0's card); the
  group's rank 1's kernels' scratch carries the layer's moe shapes, reserved at bind and not grown on the
  step's path (the layer split's partner's row).
- **The feature-OFF paths stay byte-identical.**  At tp 1 the far assignment keeps `pair_partner` (the
  layer split / single / EP / EP-share arms untouched, the `same()` arms still bit for bit); a group of
  one never carries members; the residency-off tp-stages run is unchanged (the arm above the EP sub-run).

**The fake-card pin (the review's: "the fake-card tp-stages arm extended to pin both cards of a pair
working the MoE blocks"; "the greedy-identity arm extends as-is").**  The tp-stages arm's EP sub-run
(model_place_fake_test.cpp) binds a residency-on tp-stages model and pins: every trunk MoE layer runs EP
within its group; the owner is the stage's rank 0's card and the far the group's rank 1's - the
placement's own members; the pool pick puts half the layer's experts on the far card (no profile, the
heats equal, the greedy stable - the share arm's n/4 pin's shape at the default 0.5); all 4 cards hold
routed experts (`X.resident(d) > 0` - the MoE blocks light both cards of the pair); and the full
conversation script (a read with every position's logits, token-by-token decode, the 2-wide verify with
the rejected draft, the rollback, two conversations in one step, the MTP draft chain) answers
**greedy-identical** to the single card's with the **same worst drift (0.198)** as the arm above - the
combine adds no drift of its own, because the far card computes the same expert rows the owner would
have (the layer split's EP arms' bit-identity in one card's arithmetic; here the trunk's reduce reorders
as before and nothing else moves).  809 checks, 0 failed (768 before; +41 the EP sub-run).

## 2. The nits

- **Nit 1 (describe_loaded's stage-0 width) - changed (9afbcfe61a).**  The layout's TP width came from
  `placed->stages[0].n_members()` alone, so a mixed-width placement (which bind refuses by name) would
  have been described at stage 0's width.  The width is now taken from stage 0 only when every group
  agrees, else the unsplit width (the parts every single / layer-split bind builds) - describe-only, but
  the spec no longer claims a layout bind will refuse.  A mixed-width placement cannot come from
  `place()` (place_tp's groups are uniform), so the guard is the defensive one the review asked for.
- **Nit 2 (the replicated moe_read / pre_exp_norm upload per unused member) - changed (b191ba7577).**
  Under a group the MoE block's shortcut read runs on rank 0 alone (the pass's `m` branch reads
  `mem[0]`'s; the far member needs no shortcut - under EP within a group it runs the expert rows the
  owner's front picked for it), so the members past rank 0 now skip the upload.  At tp 1 the one member
  is rank 0 and the MTP block's pre_exp_norm (its own walk reads `mem[0]`'s) rides r == 0 as before -
  the feature-OFF paths byte-identical.  Observation for a later pass, not flagged by the review and
  left as is: the 'm' blocks' `ffn_read` / `ffn_norm` at r > 0 under a group are the same shape (the
  pass's `m` branch reads `mem[0]`'s; `ffn_mix` / `ffn_write` stay per member - the block's final
  hc_write runs on every member).
- **Nit 3 (the chunked GDP prefill declines under a group) - no code.**  The review's framing is a
  prefill-throughput note for the manager's A/B: a tp-stages prefill runs token steps where a single
  card would chunk; the per-head recurrence makes the members' shares exact either way, and the scratch's
  gdp_rh booking stays at the whole head count (the review: "fine").  Recorded for §5.2.
- **Nit 4 (the TP arm's drift reported, not bar-checked) - no code.**  The manager's real-weights call,
  the review's own framing ("the manager's A/B decides whether a bar-shaped check is wanted").  The plan's
  first arm (greedy-identity) is what is pinned; the test prints the worst drift (0.198 absolute on the
  tiny fixture's decode chain) for exactly that call.  Recorded for §5.2.

## 3. Checks, run first-hand (CPU + build only, no GPU - the cards serve other work)

After each of the three code commits:

- Full CPU build (scratch/build-cpu, Release, tests on): **rc 0**, no errors, no warnings.
- CUDA 13.1 build (scratch/build-cuda, sm_75, Release, tests on): nemochonk_kernels, nemochonk_moe,
  nemochonk_mtp, nemochonk_model, nemochonk_model_run, nemochonk_nc_tp_comm_test, nemochonk_place_test,
  nemochonk_nc_ep_test - **rc 0**, no errors, no warnings.  Built not run.
- HIP syntax check (the plan's gate): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  **rc 0** - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201"
  (646 of 646), after every commit.
- The plan-named tests, one at a time (ctest), at the final HEAD: nemochonk_nc_tp_comm_test Passed,
  nemochonk_nc_ep_test Passed, nemochonk_place_test Passed (fixtures dependency Passed),
  nemochonk_model_place_fake_test Passed ("809 checks, 0 failed"; "tp-stages: greedy-identical yes,
  worst logit drift 0.198"; "tp-stages EP: greedy-identical yes, worst logit drift 0.198"),
  nemochonk_fixtures Passed - **5/5 Passed, 0 failed**.

## 4. What is NOT in this pass (the record, honest)

- The tp-stages MoE block under the factory default (residency off) still runs whole on the group's rank
  0 - EP is the residency's mechanism (the pools hold the halves); the busy criterion's MoE half is met
  with the cache sized (§5.2's shape).  Splitting the experts-on-card upload across the pair's members is
  a larger change (per-member expert uploads + tables beside the moe layer's own buffers) the review did
  not ask for and this pass did not take.
- A wider group (TP4) keeps the experts whole on rank 0 (the EP combine is the pair's; the plan's TP4 row
  is future hardware, and the review scoped item 5's runtime to the width-generic mixer path).
- The head's vocab split within a group, the chunked GDP prefill under a group, a TP4 fake-card pin:
  still later rows (the prior FIX-REPORT §3's list, unchanged).
- The run tool's `--layout` still answers single / layer-split / exec (run_main.cpp) - the tp-stages A/B
  rides the serve host's `cfg.layout` (test_model_host.py's tp-stages log line); a run-tool row for the
  TP layouts is a later step the review did not flag.

## 5. GPU work owed to the manager (none run here - the cards serve other work)

1. The EP pair-combine A/B on the box (REPORT §5.1, unchanged by this pass): decode tok/s solo + 2 chats
   with NEMOCHONK_EP on under the layer split, the combine against the unsplit reference (logits must
   match - greedy-identical), per-card busy at 10 Hz; the NEMOCHONK_EP_SHARE sweep (0.05 .. 0.95).
2. The TP2 A/B (REPORT §5.2) - **now runnable with the MoE half**: all 4 cards working every step for
   the mixer / dense blocks AND, with the cache sized (the residency on, the EP A/B's shape), for the MoE
   layers - the group's rank 1 holds its half of each MoE layer's experts and computes its picks at once
   (the plan's busy criterion met for the MoE layers; the fake card pins the shape, §1); decode tok/s
   solo + 2 chats, per-card busy at 10 Hz; on real weights read the worst-drift line (nit 4 - whether a
   bar-shaped check is wanted is the manager's call; the tiny fixture's 0.198 is discrete picks
   amplifying the reduce's rounding, not the combine's - the EP sub-run's drift is the tp-stages arm's
   to the digit); note the tp-stages prefill runs token steps (nit 3).
3. The device tests under a GPU build (REPORT §5.3): nemochonk_ep_merge_device_test (the combine this
   pass's wiring rides on the cards), nemochonk_dsa_topk_launch_test,
   nemochonk_mm_gemv_parity_device_test, plus the full nemochonk-labelled suite on the box.
4. The plan's push step: the branch's commits are local; pushing is the manager's job.