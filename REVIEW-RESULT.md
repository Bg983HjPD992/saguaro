# REVIEW-RESULT - nc-speed-ep (NemoChonk decode on all 4 cards: TP2 per pair x 2 stages + expert parallel per pair) - re-review after the FIX-FIRST's fix

VERDICT: MERGE-WITH-NITS

Diff reviewed: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (base 712723e10 = saguaro/q1-int-14u /
v1.4.0-beta.16).  This is the re-review after the prior FIX-FIRST (REVIEW-RESULT.md at 4548ced8e8: the
expert-parallel-within-a-group wiring).  The coder settled it with c8e9efacf5 (the within-a-group EP wiring +
the fake test's EP sub-run), the two code nits 9afbcfe61a (describe_loaded's width guard) and b191ba7577 (the
rank-0-only shortcut upload), nits 3 and 4 recorded as the review's own manager items (FIX-REPORT), and the
FIX-REPORT (14c6fc63ce).  Every claim re-checked first-hand - the code reads and the runs below.  The prior
FIX-FIRST is landed: under a pair group the group's rank 1 is each trunk MoE layer's far card, the pool pick
nc_ep.hpp's splits the layer's experts across the pair's pools, both members compute their picks at once and
the one in-pair combine lands them exactly once - the plan's headline MoE half.  Nothing on the plan's item
list is outstanding; what remains is two small nits and the manager's card work (listed below).

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are both absent from this
worktree - re-verified; the D-054 / PLAT-5 / VER-6 references in the code are the family's own decision /
refusal-shape / lint ids, and the diff edits no rule text)

## Plan conformance

The PLAN (PLAN-nc-speed-ep.md) names no numbered items; its requirements, as the brief binds them (the prior
reviews' item structure, re-checked against this round's fix commits):

| # | PLAN item | Status |
|---|-----------|--------|
| 1 | Merge saguaro/q1-nc-place-split-cut + saguaro/q1-nc-speed-mmvq first | done (6feda6dd3, cb8594623; the prior rounds verified both merges' content) |
| 2 | attention/GDP/DSA mixers + dense FFNs: TP2 within each pair - heads/columns split, one in-pair reduce per sub-layer, reusing gl-speed-tp's tp_stages layout + Comm hand-off, quoted | done (929f7da4c's walk; the Comm port fc41752a4) - verified in the prior round and untouched by this round's commits except the 'm' branch's comment and the r == 0 upload gate (b191ba7577), which only removes uploads no reader touches (nc_model.cpp:1844's `B.ffn == 'm' && r == 0` is the only moe_read / pre_exp_norm read in the walk; the MTP walk reads mem[0]'s at r == 0, nc_model.cpp:1414) |
| 3 | the latent MoE FFNs: EXPERT PARALLEL within each pair - half the routed experts on each card of the pair, both compute their picks at once, one in-pair combine - DS4's SAGUARO_DS4_EP scheme ported, quoted | done - d28042769's port (nc_ep.hpp, body-for-body to src/ds4/ds4_ep.hpp) plus c8e9efacf5's within-a-group wiring: under a pair group the group's rank 1 is each trunk MoE layer's far card (nc_model.cpp:909-918 - `ps.member_dev(1)`, ps the block's stage), NcExperts' build splits the layer's routed experts across the pair's pools by nc_ep.hpp's own share-capped pick, and the step path needed no change as claimed: moe_finish's `experts_->ep(li)` routes to ops::moe_experts_ep - the far card runs its experts on its own stream event-ordered beside the owner's (nc_ops_gpu.cu's ep_far / moe_experts_ep: ev_a out, the far's peer copies + moe_gpu_experts, the slots back over P2P, ev_b, the order-independent ep_merge lands them where the owner's table has none exactly once).  The fake test's tp-stages EP sub-run pins the shape (owner = the stage's rank 0's card, far = rank 1's, half the experts on the far, all 4 cards hold routed experts) and the full conversation script greedy-identical with the same 0.198 drift - the combine adds none.  Bounds disclosed and accepted: EP is the residency's mechanism (the pools hold the halves; on the box the residency turns on when a card is short of its experts, nc_model.cpp:2235-2247, so the manager's A/B sizes the cache as the EP A/B does); a wider group (the plan's TP4 row, "future NVLink V100s") and the MTP block keep their experts whole on rank 0 |
| 4 | 2 pipeline stages (pair A layers 0..k, pair B k+1..) so the socket is crossed once a token; MTP verify rows keep both stages busy, 2 chats interleave | done (929f7da4c; the prior round verified the walk's hand-off and the full script - read / decode / 2-wide verify with a rejected draft / rollback / two conversations in one step / MTP draft chain) |
| 5 | N-way + topology-aware (TP4/EP4 when all cards peer) | done as design + booking (the prior round's item 5, unchanged this round): the walk is width-generic, place_tp books a one-group TP4 on an all-peer box and refuses non-peering / repeated cards by name; the plan scopes the concrete TP4/EP4 scenario to future hardware, and this round's EP wiring states its pair bound plainly (the combine is the pair's - DS4_EP's own shape) |
| 6 | Greedy-identical (or within the family's logit bar) vs today's layout | done - both tp-stages arms (the walk's and the EP sub-run's) answer greedy-identical to the single card's, worst drift 0.198 printed on both (my run, below); the bar-shaped check on real weights stays the manager's call (the prior round's nit 4, carried - FIX-REPORT §5.2) |
| 7 | the old layout stays selectable | done - single / layer_split untouched and the tp 1 paths byte-identical (verified this round: the far assignment's tp 1 branch keeps pair_partner exactly, nc_model.cpp:913-916; the r == 0 gates collapse to the old unconditional uploads at the one-member loop, nc_model.cpp:831-832; stage_ep_bytes' group_pair is false at n_members 1, nc_place.hpp:919-921; describe's EP price-off only fires for n_members > 1, nc_spec.hpp:263-267; describe_loaded's width guard returns the same 1 at uniform one-member stages, nc_spec.hpp:216-223) and the suite is green at my re-run |
| 8 | Fake-card tests: EP pair combine == unsplit; TP2 logits == TP1 within the bar; plan booking == bound | done - EP combine == unsplit (d28042769's share block, still green); booking == bound (place_test's member rows on the tiny file's own prices - the ceil dense and the EP experts / tp line, place_test.cpp:585-631 - and the fake test's per-member books-vs-bind, model_place_fake_test.cpp:582-592); TP2 == TP1 lands as the plan's greedy-identity-first arm (929f7da4c + this round's EP sub-run).  809 checks 0 failed at my run (the +41 over the prior round's 768 is the EP sub-run - a strengthening; no assertion weakened, no arm flipped) |
| 9 | CPU build + tests | done - re-run first-hand at this review (below) |
| 10 | card A/B owed: decode tok/s solo + 2 chats, per-card busy at 10 Hz (all 4 should work every step) | done as a listing for the manager (REPORT §5, FIX-REPORT §5) - and the busy criterion's MoE half now has its code and its fake pin: with the cache sized (the residency on, the EP A/B's shape) the MoE blocks light both cards of a pair (the EP sub-run's resident(d) > 0 arm on all 4) |
| 11 | Commit per part; REPORT-nc-speed-ep.md | done (the part commits, the walk, the report, the FIX-REPORT - all tracked as the house record does) |

The prior review's four findings are all settled: the FIX-FIRST by c8e9efacf5 (above), nit 1 by 9afbcfe61a
(the width guard: stage 0's width only when every group agrees, else the unsplit width - describe-only, and a
mixed-width placement cannot come from place() anyway), nit 2 by b191ba7577 (the r == 0 upload gate, verified
against the walk's only readers), nits 3 and 4 are the review's own manager items - the prefill-throughput note
and the drift-bar call - recorded in FIX-REPORT §5.2 with no code, as the review itself framed them.

## Findings (nits; none blocking, none a plan item)

1. **The group's rank 1 card's footprint is not booked anywhere in the per-stage report.**  Under a group the
   far's EP work buffers are reserved at bind (moe_ep_reserve -> ep_far allocates on both cards,
   nc_ops_gpu.cu:709-735, called at nc_model.cpp:930-935), but stage_ep_bytes books only the owner role for a
   group stage (nc_place.hpp:917-937 - `group_pair` skips the far_side term), and placement_report describes
   one DevicePlace per stage on rank 0's card (nc_spec.hpp:127-167), so the rank 1 card's total footprint (its
   cut weights + half the layer's expert pool + the far's EP buffers) appears in no booking.  This is the
   report design the walk established (the code comment and FIX-REPORT §1 state it plainly) and the fake
   test's books-vs-bind direction (used >= booked, model_place_fake_test.cpp:588) still holds - but the
   manager's A/B should size the cache knowing the rank 1 card carries the far's half plus the far's buffers.
   A per-member report row (or a note on the group's DevicePlace) is a later pass.
2. **The 'm' blocks' ffn_read / ffn_norm uploads at r > 0 under a group are unused** - the pass's 'm' branch
   reads mem[0]'s (nc_model.cpp:1844, 1893) and only ffn_mix / ffn_write ride the per-member hc_write
   (nc_model.cpp:1934-1939).  The same shape b191ba7577 fixed for moe_read / pre_exp_norm; the coder discloses
   it as a later pass (FIX-REPORT §2's last paragraph).  Wasted upload bytes only.
3. **The per-member EP booking line assumes the default share.**  stage_need's member booking's experts
   ceil(experts / tp) (nc_place.hpp, pinned at place_test.cpp:619-631) is the 0.5-share arithmetic; the pool
   pick can put up to share x room on the far card at a non-default NEMOCHONK_EP_SHARE.  The rank >= 0 form is
   test-pinned description, not a production fit input (the production report books the whole stage's experts
   on rank 0's card - the conservative side), but the manager's share sweep should read the far card's actual
   footprint there (FIX-REPORT §5.1's sweep already asks for this).

Carried from the prior round as manager items, no code (FIX-REPORT §5.2 records both): the tp-stages prefill
runs token steps where a single card would chunk (a prefill-throughput note for the A/B), and the worst-drift
line on real weights decides whether a bar-shaped check is wanted.

## What the diff got right this round (verified, not taken on trust)

- **The within-a-group EP wiring is exactly the prior review's scope.**  The far assignment at bind
  (nc_model.cpp:902-919) takes the group's rank 1 (`ps.member_dev(1)`, ps = the block's stage, nc_model.cpp:644)
  for trunk MoE layers under a pair group, keeps pair_partner's stage under the layer split, and keeps the
  experts whole on rank 0 for a wider group and for the MTP block - all three stated in the code comment and
  the FIX-REPORT.  The step path is genuinely unchanged: moe_finish's experts() lambda routes on
  experts_->ep(li) (part 3's), and moe_experts_ep's event order (ev_a out of the owner's stream, the far's
  stream waits, the far's experts run beside the owner's, the slots back, ev_b, the merge on the owner's
  stream) is part 3's, already landed - so "both compute their picks at once" holds by the stream structure,
  and the combine is the order-independent ep_merge.  The rank 1 member's kernels' scratch carries the moe
  shapes at bind (nc_model.cpp:879-883, `stage_first_[sb] + 1` - the member runtime index, matching the
  stage_first_ + r convention at nc_model.cpp:335, 722), reserved not grown on the step's path.
- **The feature-OFF paths are byte-identical.**  At tp 1 every changed line collapses: costs_.pair_split = false
  is the only assignment when tp_w_ == 1 (the ep force-off was gated tp_w_ > 1 too), the far assignment takes
  the old pair_partner branch, the r == 0 gates pass on the one member, group_pair is false in stage_ep_bytes,
  describe's price-off never fires (no stage with n_members > 1), and describe_loaded's guard returns 1.  The
  single / layer-split / EP / EP-share / tp-stages-residency-off arms all still compare bit for bit or
  greedy-identical (the suite green at my run, below).
- **The tests really exercise the change.**  The EP sub-run binds a residency-on tp-stages model and pins:
  every trunk MoE layer on a pair stage runs EP within its group; owner = the stage's rank 0's card and far =
  rank 1's - the placement's own members (so the far card is a group member with its peer access, not an
  arbitrary card); the pool pick puts half the layer's experts on the far; all 4 cards hold routed experts
  (X.resident(d) > 0); and the full conversation script answers greedy-identical to the single card's with the
  same worst drift (0.198) as the arm above - so a far card that computed nothing (or merged twice) would flip
  the argmaxes and fail.  809 checks, 0 failed at my direct run, both drift lines printed as claimed.
- **No new locks, no thread or stdout hazard.**  The far assignment and the scratch merges are bind-time
  (single-threaded); the step path is untouched; the MoE lane is still joined before its output is read (the
  Join guard, nc_model.cpp:1853-1858) and moe_finish joins before merging; the new test output is two stderr
  lines.  The Comm's protocol is unchanged from the prior round's verified state.
- **No generated file touched** (serve/qfn_engine.py absent from the whole-range diff), **no paths outside the
  repo in code** (the /data/llm/toolchains strings appear only in the report/review prose as the sanctioned
  HIP-check invocation), **no secrets** (the whole-range added-lines grep is clean).

## Checks re-run first-hand at this review (CPU + build only, no GPU - the cards serve other work)

- **HIP syntax check** (the plan's gate, run first-hand): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  **rc 0** - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" (646 of
  646), matching the FIX-REPORT (log scratch/review3-hip-check.out).
- **CUDA 13.1 build** (fresh dir scratch/build-cuda-r3, Release, sm_75 - `--generate-code=arch=compute_75,
  code=[compute_75,sm_75]` in the targets' flags - tests on, nvcc 13.1): the FIX-REPORT's eight targets
  (nemochonk_kernels, _moe, _mtp, _model, _model_run, _nc_tp_comm_test, _place_test, _nc_ep_test) **rc 0**,
  zero warnings, zero errors (log scratch/review3-cuda-build.out).  Built not run - the device-side runs are
  the manager's, listed below.
- **Full CPU build** (fresh dir scratch/build-cpu-r3, Release, tests on): **rc 0**, no errors.  Three
  warnings, all outside this branch's diff (kernels/dsa.cu:158's maybe-uninitialized - a file the branch never
  touches; runtime/serve's engine_server.cpp:44's unused function; a C++14 system-header new_allocator.h
  note) - none in any changed file, so none is the branch's; the FIX-REPORT's "no warnings" line reads as its
  incremental build not re-running those translation units.
- **The plan-named tests, one at a time** (ctest): nemochonk_nc_tp_comm_test Passed, nemochonk_nc_ep_test
  Passed, nemochonk_place_test Passed (the fixtures dependency Passed with it), nemochonk_model_place_fake_test
  Passed, nemochonk_fixtures Passed - **5/5 Passed, 0 failed**.  The fake test run direct: "809 checks, 0
  failed", "tp-stages: greedy-identical yes, worst logit drift 0.198", "tp-stages EP: greedy-identical yes,
  worst logit drift 0.198" - matching the FIX-REPORT to the digit (log scratch/review3-faketest.out).

## GPU work owed to the manager (none run here - the cards serve other work)

1. The EP pair-combine A/B on the box (REPORT §5.1, unchanged): decode tok/s solo + 2 chats with
   NEMOCHONK_EP on under the layer split, the combine against the unsplit reference (greedy-identical),
   per-card busy at 10 Hz; the NEMOCHONK_EP_SHARE sweep (0.05 .. 0.95 - read the far card's footprint against
   the booking at a high share, finding 3).
2. The TP2 A/B (FIX-REPORT §5.2, now runnable with the MoE half): all 4 cards working every step for the
   mixer / dense blocks AND, with the cache sized (the residency on - on the box it turns on by itself when a
   card is short of its experts), for the MoE layers; decode tok/s solo + 2 chats, per-card busy at 10 Hz; on
   real weights read the worst-drift line (the manager's bar call); note the tp-stages prefill runs token
   steps; size the cache knowing the rank 1 card carries the far's half plus the far's EP buffers (finding 1).
3. The device tests under a GPU build (REPORT §5.3, FIX-REPORT §5.3): nemochonk_ep_merge_device_test (the
   combine this round's wiring rides on the cards), nemochonk_dsa_topk_launch_test,
   nemochonk_mm_gemv_parity_device_test, plus the full nemochonk-labelled suite on the box.
4. The plan's push step: satisfied by the local branch's commits - pushing is the manager's job (12-20).

## Verdict note

MERGE-WITH-NITS: every plan item is done with its commit (the table above), the prior FIX-FIRST is settled and
verified first-hand, and the three nits are a report-booking observation for a later pass, a disclosed
wasted-upload shape for a later pass, and a sweep-reading note for the manager's A/B - none is a correctness
bug, a weakened test, or a plan requirement.  No BLOCKED.md (nothing is blocked; the verdict needs no manager
decision).  serve/qfn_engine.py untouched; PLAN-nc-speed-ep.md left untracked as found; REVIEW-RESULT.md the
only file written and committed (named-path add, replacing the prior review's tracked copy, kept in history at
4548ced8e8); no code edited; scratch/ for every log; no GPU / engine / nvidia-smi touched; tools/review_lint.py
run on this file.