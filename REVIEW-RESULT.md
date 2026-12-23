# REVIEW-RESULT - nc-speed-ep (NemoChonk decode on all 4 cards: TP2 per pair x 2 stages + expert parallel per pair)

VERDICT: FIX-FIRST

Diff reviewed: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (base 712723e10 = saguaro/q1-int-14u /
v1.4.0-beta.16).  The two step-0 merges (6feda6dd3 place-split-cut, cb8594623 nc-speed-mmvq) carry their own
passed reviews (the mmvq review is the previous REVIEW-RESULT.md at ddc76062e); this review's weight is on the
five branch commits: fc41752a4 (part 1, TP Comm + tp_sum), 3174b681c (part 2, tp / tp-stages layouts),
d28042769 (part 3, DS4_EP port + wiring), 7f2ba5cd7 (part 4, the bind seam), b0c84f821 (the report).

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree; the change touches
no spec rule this reviewer can name - the D-054 / PLAT-5 / VER-6 references in the code are the family's own
decision / refusal-shape / lint ids, and the diff edits no rule text)

## Plan conformance

The PLAN (PLAN-nc-speed-ep.md) names no numbered items; its requirements, as the brief binds them:

| # | PLAN item | Status |
|---|-----------|--------|
| 1 | Merge saguaro/q1-nc-place-split-cut + saguaro/q1-nc-speed-mmvq first | done (6feda6dd3, cb8594623) |
| 2 | attention/GDP/DSA mixers + dense FFNs: TP2 within each pair - heads/columns split, one in-pair reduce per sub-layer, reusing gl-speed-tp's tp_stages layout + Comm hand-off, quoted | missing - the Comm (nc_tp_comm.hpp, fc41752a4), the split arithmetic (nc_tp_plan) and the placement / booking (nc_place.hpp, 3174b681c) are landed, but the runtime walk that drives them (per-member state split, per-sublayer reduce, the stage hand-off to both members) is NOT landed; the coder deferred it (REPORT §1, §4 "left as the next step"), and 7f2ba5cd7 refuses tp / tp-stages at bind by name.  A required item deferred by the coder is FIX-FIRST whatever the reason given (REVIEW-BRIEF's plan-conformance rule); the plan's headline - one chat's decode on all 4 cards at once - is not achieved by this diff |
| 3 | the latent MoE FFNs: EXPERT PARALLEL within each pair, DS4's SAGUARO_DS4_EP scheme read and ported, quoted | done (d28042769) - nc_ep.hpp ported from src/ds4/ds4_ep.hpp with line citations (spot-checked at HEAD: ds4_ep.hpp:19-25's bound and :59-77's pick match body for body); the far assignment is the share-capped hottest-first pool pick; the fake test pins the combine's logits == the single card's |
| 4 | 2 pipeline stages (pair A layers 0..k, pair B k+1..) so the socket is crossed once a token; MTP verify rows keep both stages busy | missing - tp-stages books correctly (3174b681c) but rides the same bind refusal as item 2 (7f2ba5cd7); the runtime walk is item 2's missing work |
| 5 | N-way + topology-aware (TP4/EP4 when all cards peer) | missing (runtime) - place_tp books a one-group TP4 on an all-peer box (3174b681c, place_test's tp_rows); nothing runs it |
| 6 | Greedy-identical (or within the family's logit bar) vs today's layout | partial - the EP arm is greedy-identical and pinned (d28042769's fake test); the TP2 logits == TP1 arm cannot exist until item 2's walk lands: missing |
| 7 | the old layout stays selectable | done - single / layer_split untouched; the full nemochonk suite was green at the coder's run and the plan-named tests are green at this review's re-run |
| 8 | Fake-card tests: EP pair combine == unsplit; TP2 logits == TP1 within the bar; plan booking == bound | partial - EP combine == unsplit: done (d28042769, model_place_fake_test); booking == bound: done at the placement / booking level (3174b681c's place_test tp_rows member booking; the report is honest that the full books-vs-bind check rides the walk); TP2 logits == TP1: missing (the plan's third named test, owed to item 2) |
| 9 | CPU build + tests | done - re-run first-hand at this review (below) |
| 10 | card A/B owed: decode tok/s solo + 2 chats, per-card busy at 10 Hz | done as a listing - REPORT §5 names them for the manager (the plan itself owes the card A/B); no GPU work was run here, as this review's own rule requires |
| 11 | Commit per part; REPORT-nc-speed-ep.md | done (five commits, the report tracked with git add -f as the house record does) |

Items 2, 4, 5 (runtime), 6 (TP2 arm) and 8 (TP2 logits test) are missing or deferred by the coder: per the
brief, that is FIX-FIRST, never MERGE / MERGE-WITH-NITS.  The deferral is honest (REPORT §1 states the plan's
headline is not yet achieved; §4 designs the walk; the part-4 seam turns "selectable but silently wrong" into
"bookable, refused by name" - a correct guard), and the landed parts are sound, but the brief's conformance
rule does not bend for a well-documented deferral.  This is coder-fixable work (the walk is coding, not a
manager action, a missing tool or a file), so no BLOCKED.md: the FIX-FIRST verdict is the signal.

## What the diff got right (verified, not taken on trust)

- **The EP port is faithful.**  nc_ep.hpp's ep_share_ok / ep_select_pool / ep_swappable match
  src/ds4/ds4_ep.hpp:19-25 / :59-77 / :79-84 body for body (checked at HEAD); the pairing is read from the
  placement (pair_partner) instead of DS4's env parse - the documented, better source.  The combine stays
  order-independent, so the logits are the single card's whatever the pool holds (nc_experts.cpp's
  assign_far / ep_on re-derive through the same pick, nc_experts.cpp:229-238, :585-587).
- **Feature-OFF paths unchanged.**  single / layer_split placements carry no members
  (NcStage::n_members() answers 1, nc_place.hpp:106-107), so the bind seam (nc_model.cpp:254-260) never
  fires for them; the far-assignment change runs only for layers with far_dev >= 0 (an EP pairing configured),
  nc_experts.cpp:231-236 - with EP off far_ stays empty and the old paths are byte-identical.  The cut_by_need
  rewrite (the place-split-cut merge) keeps the one-card DP's reachable states identical (the f >= u bound is
  now implicit in best[u][e]'s reachability), so the unsplit cut is unchanged - place_test's need_cut /
  need_cut_split pin both.
- **The Comm is a faithful port and refuses safely.**  nc_tp_comm.hpp's two-phase push/complete, seq % slots
  parity, per-pair Peer -> HostBounce fallback and the bounded D-054 stall refusal mirror gl-speed-tp's
  GlmTpComm (the branch is local; glm_tp_comm.hpp checked); a failed push leaves no flag stamped and the next
  seq takes the other slot, so a refused step cannot poison the group; the destructor unpins only what was
  pinned (nc_tp_comm.hpp:197-200).  tp_sum_f32's member-order body is one order on both backends
  (nc_ops_cpu.cpp:124-132, nc_ops_gpu.cu:371-386) - the ik2 invariant the replicated parts need.
- **The bind seam is placed correctly.**  nc_model.cpp:254-260 refuses any stage with n_members() > 1 before
  any allocation and outside the dev::on_device() guard (so the CPU fake test reaches it), naming the reason;
  the refusal is what makes the deferred walk safe rather than silently wrong.
- **Tests really exercise the change.**  nc_tp_comm_test drives the Comm over a fake device layer whose copies
  move the bytes (bitwise member-order sums on both TP2 members and all TP4 members, the stall refused not
  hung, the refusals); place_test's tp_rows pins the pair placement, the refusals and the member booking's
  arithmetic on the tiny file's own prices; model_place_fake_test pins the EP-share pool size (far == n/4 at
  share 0.25) AND logits == ref, plus the tp-stages bind refusal by name.  No test changed from answered to
  refused; no assertion weakened - the removed odd-rank split was never pinned by a test, and the new pool pick
  is pinned harder (the share block).
- **No generated file touched** (serve/qfn_engine.py absent from the diff); no paths outside the repo in code
  (the /data/llm/toolchains paths appear only in the HIP check command, the sanctioned tool invocation); no
  secrets; no locks or threads introduced (the Comm is one-outstanding-per-member, the tests single-threaded);
  the new tests' stdout rides ctest's capture, no interleaving risk.

## Findings (beyond the plan-conformance FIX-FIRST)

Nits (none blocking on their own; all are for the walk's commit to settle):

1. **stage_need's member booking rounds down per member.**  models/nemochonk/model/nc_place.hpp:836-837:
   `b.tp_split / (uint64_t) st.tp` and `b.experts / (uint64_t) st.tp` - when the split bytes are not divisible
   by tp each member books less than it will hold, so the booking understates the member's need.  The comment
   claims exactness for the published shapes (true today); the walk's books-vs-bind check should pin the
   divisible case or the booking should round up.
2. **NEMOCHONK_EP_SHARE is parsed even when EP is never used.**  models/nemochonk/model/nc_experts.cpp:220-224:
   build() reads and validates the env unconditionally, so a malformed value throws for a single / no-EP
   configuration that would never touch the share.  Harmless, but the read belongs beside the far_dev check.
3. **wait_peer polls a plain host-visible word.**  models/nemochonk/model/nc_tp_comm.hpp:332-337: the flag is
   neither volatile nor atomic and the poll has no fence; the header documents the device-side ordering as the
   engine's / P9's wiring, which is fair for a protocol header, but the walk's on-card run is where the flag's
   visibility must be pinned (a compiler could hoist the load out of the poll loop in principle).
4. **place_tp does not refuse a repeated device id across groups.**  models/nemochonk/model/nc_place.hpp:529+:
   row_plan's callers pass distinct cards, but an exec::Plan arriving over in.exec could name one card in two
   stages; the group's all-reduce would then have a member copy to itself.  A distinctness check would make the
   refusal complete before the walk lands.

## Checks re-run first-hand at this review (CPU + build only, no GPU)

- **HIP syntax check** (the plan's gate): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  **rc 0** - "646 of 646 HIP compiles clean for gfx1201" (app 2, engines/qfn 264, ggml 56, models/ 35,
  runtime/ 14, scratch 6, src/ 192, tests/ 75, tools/ 2), matching the report; part 1's tp_sum_kernel included.
- **CPU build** (scratch/build-cpu, Release, incremental at HEAD): **rc 0**, no errors, no warnings.
- **The plan-named tests, one at a time** (ctest; the fixtures dependency ran where ctest required it):
  nemochonk_nc_tp_comm_test Passed, nemochonk_nc_ep_test Passed, nemochonk_place_test Passed,
  nemochonk_model_place_fake_test Passed, nemochonk_fixtures Passed - **5/5 Passed, 0 failed**, matching the
  report.  (The report's full nemochonk suite 30/30 was not re-run here: the brief limits this review to the
  plan-named modules, one at a time; the plan names the fake-card tests, which are the five above.)

## GPU work owed to the manager (none run here - the cards serve other work)

1. The EP pair-combine A/B on the box (REPORT §5.1, runnable today): decode tok/s solo + 2 chats with
   NEMOCHONK_EP on, EP's combine against the unsplit reference (logits must match - greedy-identical), per-card
   busy at 10 Hz; the NEMOCHONK_EP_SHARE lever sweep (0.05 .. 0.95).
2. The TP2 A/B (REPORT §5.2, after the walk lands): all 4 cards working every step.
3. The device tests under a GPU build (REPORT §5.3): nemochonk_ep_merge_device_test,
   nemochonk_dsa_topk_launch_test, the mmqv branch's nemochonk_mm_gemv_parity_device_test (built not run on
   CPU), plus the full nemochonk-labelled suite on the box.
4. The plan's push step: satisfied by the local branch's commits - pushing is the manager's job.

## Why FIX-FIRST and not BLOCKED

The missing work (item 2's runtime walk and its named test) is coding the coder can do - not a manager action,
not a missing tool or file, not a decision only the manager can make - so no BLOCKED.md is written; the
FIX-FIRST verdict above is the signal.  What would unblock a merge: land the walk (REPORT §4's design -
make_layout's per-member GDP parts, bind_view's member subset, Row's per-member view, the pass's per-sublayer
reduce through nc_tp_comm.hpp, the stage hand-off to both members, the MTP / window / host-tier interactions)
with the plan's third fake-card test (tp-stages binds, runs, answers within the logit bar of the single-card
reference), or the manager re-scoping the plan's headline item explicitly.