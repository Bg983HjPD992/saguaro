# REVIEW-RESULT - nc-speed-ep (NemoChonk decode on all 4 cards: TP2 per pair x 2 stages + expert parallel per pair) - re-review after the FIX-FIRST

VERDICT: FIX-FIRST

Diff reviewed: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (base 712723e10 = saguaro/q1-int-14u /
v1.4.0-beta.16).  This is the re-review of the prior FIX-FIRST (the previous REVIEW-RESULT.md at 8b66fd278):
the coder settled it with the TP runtime walk (929f7da4c), the books-vs-bind pin (0fd840a32), the four nits
(82b291d4b, 9bafd8904, f20b93837) and the FIX-REPORT (4d5a48b64).  The walk and all five fixes were re-checked
first-hand (code + the runs below); they are sound and every prior finding is settled.  The FIX-FIRST this
round rests on one narrow gap the walk's landing made visible: under the plan's headline tp-stages layout the
MoE blocks run on the group's rank 0 alone - the expert-parallel-within-a-group half of the plan's headline
("TP2 within each P2P pair x 2 stages + expert parallel per pair") is declined in code as a later row
(FIX-REPORT §3), so "all 4 cards at once" and the plan's "all 4 should work every step" are not yet met for
the MoE layers.  Details and the exact scope below; everything else on the plan is done and verified.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree; the change
touches no spec rule this reviewer can name - the D-054 / PLAT-5 / VER-6 references in the code are the
family's own decision / refusal-shape / lint ids, and the diff edits no rule text)

## Plan conformance

The PLAN (PLAN-nc-speed-ep.md) names no numbered items; its requirements, as the brief binds them (the prior
review's item structure, re-checked against the fix commits):

| # | PLAN item | Status |
|---|-----------|--------|
| 1 | Merge saguaro/q1-nc-place-split-cut + saguaro/q1-nc-speed-mmvq first | done (6feda6dd3, cb8594623) |
| 2 | attention/GDP/DSA mixers + dense FFNs: TP2 within each pair - heads/columns split, one in-pair reduce per sub-layer, reusing gl-speed-tp's tp_stages layout + Comm hand-off, quoted | done (929f7da4c) - the walk: per-member state / conv shares (nc_state.cpp's make_layout tp parts, gdp_elems_m / conv_elems_m), each member's cut gathered and uploaded per nc_tp_plan (nc_model.cpp's cut_rows / cut_cols / vec_gather / vec_slice), the per-sub-layer two-phase in-pair reduce through part 1's Comm (pass's tp_reduce, nc_model.cpp:1763-1777), the stage hand-off pushing rank 0's streams to every member of the next stage (nc_model.cpp:1800-1807); the Comm was the quoted port of gl-speed-tp's GlmTpComm (nc_tp_comm.hpp, fc41752a4) |
| 3 | the latent MoE FFNs: EXPERT PARALLEL within each pair - half the routed experts on each card of the pair, both compute their picks at once, one in-pair combine - DS4's SAGUARO_DS4_EP scheme ported, quoted | done as the mechanism (d28042769: nc_ep.hpp body-for-body to src/ds4/ds4_ep.hpp, the share-capped hottest-first pool pick wired into NcExperts, EP pair combine == unsplit pinned greedy-identical, NEMOCHONK_EP_SHARE) - BUT declined under the plan's headline tp-stages layout: the walk's MoE blocks run on the group's rank 0 alone (nc_model.cpp:1858-1873, the d2d_peer broadcast at :1871-1872), EP is forced off for a TP placement at bind (nc_model.cpp:279) and priced off in describe (nc_spec.hpp:247-252), and the coder defers the within-a-group split to a later row (FIX-REPORT §3's first line).  Under the plan's combined design - one layout where each pair runs TP2 mixers AND expert-parallel MoE - the MoE half is missing/deferred by the coder, which the brief makes FIX-FIRST whatever the reason.  The plan's MoE bullet ("half the routed experts on each card of the pair, both compute their picks at once") and its busy criterion ("all 4 should work every step") are not met for the MoE layers under tp-stages; the mechanism itself is landed and green under the layer split's pair |
| 4 | 2 pipeline stages (pair A layers 0..k, pair B k+1..) so the socket is crossed once a token; MTP verify rows keep both stages busy, 2 chats interleave | done (929f7da4c): tp-stages books the pair stages, the walk runs the trunk across both with one hand-off per pass, and the fake test's tp-stages arm runs the full script - read with every position's logits, token-by-token decode, a 2-wide verify with a rejected draft, the rollback, two conversations in one step, the MTP draft chain (model_place_fake_test.cpp:566-597) |
| 5 | N-way + topology-aware (TP4/EP4 when all cards peer) | done as design + booking, noted: the walk is width-generic (one runtime per member, the Comm sized N, the cuts from nc_tp_plan at the group's width), place_tp books a one-group TP4 on an all-peer box and refuses non-peering / repeated cards by name (nc_place.hpp:543-551, 3174b681c + 9bafd8904, place_test's tp_rows); the plan marks the concrete TP4/EP4 scenario "future NVLink V100s", and what is pinned on fake cards is TP2 - a TP4 fake-card run is a later pin (FIX-REPORT §3).  Not FIX-FIRST: the plan's parenthetical scopes the scenario to future hardware and the code path is the same width-generic one |
| 6 | Greedy-identical (or within the family's logit bar) vs today's layout | done - the plan's first arm: the tp-stages arm is pinned greedy-identical (every logit row's argmax and every drafted token equal the single card's reference, model_place_fake_test.cpp's greedy_same), the EP / layer-split / single arms stay bit for bit (same() unchanged).  The worst logit drift (0.198 absolute on the tiny fixture's decode chain) is reported, not bar-checked - the plan offers greedy-identity first and the tiny fixture's discrete MoE / DSA picks amplify the reduce's rounding-level reordering (FIX-REPORT §2); flagged for the manager below, not a defect against the plan's wording |
| 7 | the old layout stays selectable | done - single / layer_split untouched; the tp=1 paths are byte-identical (verified: member_dev(0) == dev, gdp_elems_m == gdp_elems, conv_elems_m == conv_elems at tp 1, to_stage == to_member(stage_first), tp_reduce never fires, the same() arms unchanged) and the suite is green at this review's re-run |
| 8 | Fake-card tests: EP pair combine == unsplit; TP2 logits == TP1 within the bar; plan booking == bound | done - EP combine == unsplit (d28042769's share block); the TP2 arm landed as the plan's greedy-identity first arm (929f7da4c + 0fd840a32, item 6 above); booking == bound at both levels: place_test's tp_rows pins the ceil member booking on the tiny file's own prices (9bafd8904) and the fake test's tp-stages arm checks every member's card holds its cut's weights + scratch and the members' weights add up to the model's (model_place_fake_test.cpp:584-590, 0fd840a32).  No test changed from answered to refused; the tp-stages arm went from a bind-refusal check to a full bind-run-compare - a strengthening |
| 9 | CPU build + tests | done - re-run first-hand at this review (below) |
| 10 | card A/B owed: decode tok/s solo + 2 chats, per-card busy at 10 Hz (all 4 should work every step) | done as a listing for the manager (REPORT §5, FIX-REPORT §5) - and note the busy criterion is what item 3's within-a-group row exists to meet: today a tp-stages run lights both cards of a pair for the mixer / dense blocks and one card for the MoE blocks |
| 11 | Commit per part; REPORT-nc-speed-ep.md | done (the part commits, the walk's, the report, the FIX-REPORT - all tracked as the house record does) |

The prior review's four nits are all settled and verified: the Comm's flag is stamped / polled through
std::atomic_ref, release / acquire (nc_tp_comm.hpp:257, :341, 82b291d4b); stage_need's member booking rounds
UP and place_tp refuses a card named twice across stages, both pinned (nc_place.hpp:543-551, the ceil in
stage_need, place_test's refusal block, 9bafd8904); NEMOCHONK_EP_SHARE is parsed lazily at the first EP use
(nc_experts.cpp:199-206, :247, f20b93837) - a malformed value no longer throws for a no-EP build, the refusal
shape unchanged.

## Why FIX-FIRST, and exactly what is left

One item: the expert-parallel-within-a-TP-group wiring.  Under the plan's headline tp-stages layout the MoE
blocks' routed experts all live on the stage's rank 0 and its output is peer-copied to the members
(nc_model.cpp:1858-1873); the second card of each pair is idle for every MoE block.  The plan's title names
"+ expert parallel per pair" as half of the 4-cards-at-once design, its MoE bullet requires "half the routed
experts on each card of the pair, both compute their picks at once", and its acceptance line is "all 4 should
work every step".  The coder declined the within-a-group split explicitly (FIX-REPORT §3: "the MoE block's
experts run on the group's rank 0 ... a later row"), honestly and with the booking pricing it off - but the
brief's conformance rule does not bend for a well-documented deferral, and this one is visible only because
the walk landed (the prior review predated it).

The work is bounded and coder-fixable - every piece it needs is landed: the group's Comm (nc_tp_comm.hpp's
two-phase reduce), the DS4_EP pool pick (nc_ep.hpp's ep_select_pool / ep_swappable, already share-capped),
the EP combine (ops::ep_merge, order-independent), and the member cards' peer access (bind's peer_access
loop).  What is missing is the wiring: split each group's routed experts across its members by the same pick,
run each member's picks on its own card beside the mixer, one in-pair combine, and a fake-card pin that the
tp-stages MoE blocks light both cards (the greedy-identity arm extends as-is).  Until then the plan's
"all 4 cards at once for one chat" holds for the mixer / dense layers only.  No BLOCKED.md: this is coding,
not a manager action, a missing tool or file, or a decision only the manager can make - if the manager would
rather accept the delivered combination (TP2 mixers + rank-0 MoE under tp-stages, EP under the layer split)
and re-scope the plan's headline, that re-scope is the manager's to make, but the default is the brief's rule.

## What the diff got right (verified, not taken on trust)

- **The walk is arithmetic-sound where it runs.**  The GDP member's shares are per-head exact (the recurrence
  is per head; only o_proj's output is a partial sum - the reduce lands it); the DSA block's MQA K/V and the
  indexer are replicated per member and each member writes its own store copy from the identical replicated
  residual (the reduces' member-order sum lands the same bits on every member, which is what the replicated
  norms and the hand-off read); the dense FFN is column-parallel up + row-parallel down with one reduce
  (nc_model.cpp:1874-1897); the conv's local channels gather in the kernel's local qkv order
  ([q | k copy-major | v copy-major], nc_model.cpp's csegs) and the per-head vectors' head slices
  (vec_slice) match the kernels' reads.  The chunked GDP prefill declines under a group
  (nc_model.cpp:1151, tpw == 1 gated) - token steps run, exact either way, a perf note for the manager below.
- **The feature-OFF paths are byte-identical.**  At tp 1 every new index collapses to the old one
  (member_dev(0) == dev, nc_place.hpp:291; gdp_elems_m / conv_elems_m == gdp_elems / conv_elems,
  nc_state.cpp:67-72; to_stage == to_member(stage_first), nc_model.cpp:193; the hand-off vector-of-vector
  holds one entry; tp_reduce is tpw > 1 gated), and the single / card-2 / layer-split / EP / EP-share arms
  still compare bit for bit (same()).  The far-assignment change (d28042769) runs only for far_dev >= 0
  layers, and under a TP placement EP is forced off at bind (nc_model.cpp:279) so the MoE build is the
  layer split's own.
- **Threads, locks, stdout.**  No new locks: NcTpComm is lock-free and one host thread drives the group's
  two phases in order (push all, then complete all - nc_model.cpp:1763-1777); the Comm's bounded poll is a
  backstop (stall_polls 1<<20) ending in D-054's logged refusal, never a hang; the delivery flag is now
  release-stamped / acquire-polled (nc_tp_comm.hpp:257, :341).  The MoE lane thread is host-side only
  (moe_start's worker pool reads host rows; moe_front / moe_finish run on the main thread's current device,
  rank 0 under a group) and is joined before its output is read; the Join guard still joins at block scope.
  No stdout interleaving: the walk's failures throw with named messages, the taps ride the existing tap_ path.
- **The books-vs-bind pin is real.**  The tp-stages arm checks per member runtime: the card holds the
  member's cut weights + its scratch (used >= stage_weight_bytes + stage_scratch_bytes,
  model_place_fake_test.cpp:584-590) and the members' weights add up to the model's (:591); stage_weight_bytes
  is now per member runtime (nc_model.cpp:208-212) and the uploads count to the member that holds them
  (cut_rows / cut_cols / mat_rows' rt).  place_test's tp_rows pins the ceil booking on the tiny file's own
  prices (9bafd8904).
- **The tests really exercise the change.**  The tp-stages arm binds, checks books-vs-bind, runs the full
  conversation script (read / decode / 2-wide verify with a rejected draft / rollback / two conversations in
  one step / MTP draft chain), checks the hand-offs carried the streams, and compares greedy-identity against
  the single-card reference with the worst drift printed (768 checks, 0 failed at this review's run).  The
  Comm test drives fake ranks whose copies move the bytes (member-order bitwise sums on TP2 and all TP4
  members, the stall refused not hung).  No weakened assertion: the tp-stages arm replaced a refusal check
  with a stronger run-compare; the same() arms are untouched.
- **No generated file touched** (serve/qfn_engine.py absent from the diff); no paths outside the repo in code
  (the /data/llm/toolchains paths appear only in the sanctioned HIP-check invocation); no secrets.

## Findings (beyond the plan-conformance FIX-FIRST)

Nits / observations (none blocking on their own; for the within-a-group commit to settle):

1. **describe_loaded takes the layout's TP width from stage 0 alone** - nc_spec.hpp:225-226
   (`placed->stages[0].n_members()`): a mixed-width placement (which bind refuses by name,
   nc_model.cpp:271-274) would be described at stage 0's width.  Describe-only; a one-line uniformity guard
   would make the spec honest about what bind will refuse.
2. **Under a group, every member uploads the MoE block's replicated moe_read / pre_exp_norm but only rank 0
   uses them** - nc_model.cpp:1852-1853 computes sh / fin on rank 0 alone; the member loop's
   `M.moe_read = vec(...)` / `M.pre_exp_norm = vec(...)` uploads a copy per member (the binding loop,
   nc_model.cpp's `if (!b.mtp) M.moe_read = vec(p + "hc_moe_read.weight")`).  Wasted upload bytes per MoE
   block per member > 0; skip the upload for r > 0 under a group.
3. **The chunked GDP prefill declines under a group** (nc_model.cpp:1151) - correct and exact (the per-head
   recurrence), but a prefill-throughput note for the manager's A/B: a tp-stages prefill runs token steps
   where a single card would chunk.  The scratch's gdp_rh is still booked at the whole head count
   (conservative upper bound - fine).
4. **The TP arm's drift is reported, not bar-checked** (model_place_fake_test.cpp:593-596): the plan's first
   arm (greedy-identity) is what is pinned; the 0.198 worst drift is the tiny fixture's discrete picks
   amplifying the reduce's rounding.  On real weights the manager's A/B decides whether a bar-shaped check is
   wanted (FIX-REPORT §2 flags exactly this) - not a defect against the plan's wording, but the manager
   should read the drift line when the TP2 A/B runs.

## Checks re-run first-hand at this review (CPU + build only, no GPU)

- **HIP syntax check** (the plan's gate): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  **rc 0** - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" (646 of
  646), matching the FIX-REPORT.
- **CUDA 13.1 build** (sm_75, Release, tests on): nemochonk_kernels, nemochonk_moe, nemochonk_mtp,
  nemochonk_model, nemochonk_model_run, nemochonk_nc_tp_comm_test, nemochonk_place_test,
  nemochonk_nc_ep_test - **rc 0**, no errors, no warnings.  Built not run (the cards serve other work; the
  device-side runs are the manager's, listed below).
- **CPU build** (scratch/build-cpu, Release, incremental at HEAD): **rc 0**, no errors, no warnings.
- **The plan-named tests, one at a time** (ctest): nemochonk_nc_tp_comm_test Passed,
  nemochonk_nc_ep_test Passed, nemochonk_place_test Passed (fixtures dependency Passed),
  nemochonk_model_place_fake_test Passed (run direct: "768 checks, 0 failed",
  "tp-stages: greedy-identical yes, worst logit drift 0.198" - matching the FIX-REPORT),
  nemochonk_fixtures Passed - **5/5 Passed, 0 failed**.

## GPU work owed to the manager (none run here - the cards serve other work)

1. The EP pair-combine A/B on the box (REPORT §5.1, unchanged by this pass): decode tok/s solo + 2 chats
   with NEMOCHONK_EP on under the layer split, the combine against the unsplit reference (greedy-identical),
   per-card busy at 10 Hz; the NEMOCHONK_EP_SHARE sweep (0.05 .. 0.95).
2. The TP2 A/B (FIX-REPORT §5.2, now runnable): all 4 cards working every step for the mixer / dense blocks;
   read the worst-drift line on real weights (finding 4); note the MoE blocks light one card of each pair
   until the within-a-group row lands (the FIX-FIRST above).
3. The device tests under a GPU build (REPORT §5.3, FIX-REPORT §5.3): nemochonk_ep_merge_device_test,
   nemochonk_dsa_topk_launch_test, nemochonk_mm_gemv_parity_device_test, plus the full nemochonk-labelled
   suite on the box.
4. The plan's push step: satisfied by the local branch's commits - pushing is the manager's job.

## Why FIX-FIRST and not BLOCKED

The one missing piece (the expert-parallel-within-a-TP-group wiring) is coding the coder can do with the
pieces already landed - not a manager action, not a missing tool or file, not a decision only the manager can
make - so no BLOCKED.md is written; the FIX-FIRST verdict above is the signal.  What would unblock a merge:
land the within-a-group EP split (the group's members hold their halves of each MoE layer's routed experts by
nc_ep.hpp's own pick, both compute their picks at once, one in-pair combine, the fake-card tp-stages arm
extended to pin both cards of a pair working the MoE blocks), or the manager explicitly re-scoping the
plan's headline to the delivered combination (TP2 mixers + rank-0 MoE under tp-stages, EP under the layer
split) - which is the manager's call to make, but the brief's conformance rule is what it is.