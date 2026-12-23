# REPORT - nc-speed-ep: NemoChonk decode on all 4 cards at once - TP2 per pair x 2 stages + expert parallel per pair

PLAN-nc-speed-ep.md.  Branch `saguaro/q1-nc-speed-ep`, base `712723e10` (saguaro/q1-int-14u = v1.4.0-beta.16;
LOCAL).  Step 0 merged the two passed branches first, as the plan asks:

- **6feda6dd3** - merge `saguaro/q1-nc-place-split-cut` (`09266dabf` + `9375321fe`): the need cut prices the
  pair split the way `stage_need` books it, `place()` reads the pairing from the hand-offs.
- **cb8594623** - merge `saguaro/q1-nc-speed-mmvq` (`50cd5b905..ddc76062e`): the GEMV rows-a-warp tables
  (`mm_il_table.hpp`) behind `NEMOCHONK_MMVQ_IL`.

Then the parts:

- **fc41752a4** - part 1: the family's TP group Comm (`models/nemochonk/model/nc_tp_comm.hpp`) + the split
  plan's arithmetic (`nc_tp_plan`) + the member-order sum (`ops::tp_sum_f32`, both backends) + the fake-rank
  test (`tests/nc_tp_comm_test.cpp`).
- **3174b681c** - part 2: the `tp` / `tp-stages` layouts (`models/nemochonk/model/nc_place.hpp`: `NcLayout`,
  `NcStage`'s group, `place_tp`, `tp_split_tensor`, the member booking in `stage_need`, `row_plan` /
  `place_config`'s two new rows) + the placement test (`tests/place_test.cpp`'s `tp_rows`).
- **d28042769** - part 3: DS4_EP's arithmetic ported (`models/nemochonk/model/nc_ep.hpp`, cited line by line
  to `src/ds4/ds4_ep.hpp`) + the `NcExperts` wiring (the share-capped pool pick replacing the odd-rank
  split) + the tests (`tests/nc_ep_test.cpp`, `tests/model_place_fake_test.cpp`'s share block).
- **7f2ba5cd7** - part 4 (bounded): the bind-time seam that refuses a `tp` / `tp-stages` placement by name
  (`models/nemochonk/model/nc_model.cpp`'s `bind`) + the fake-card test.

CPU + build only, as the plan asks: no card time was spent; the card runs below are the manager's.

## 1. Honest status: what runs today and what does not

The plan's headline - *one chat's decode using all 4 cards at once* - is **not yet achieved**.  What landed
is the foundation and one runnable lever; the mixer's TP2 runtime walk is the remaining work (§4).

- **Runnable today - expert parallel per pair (part 3).**  The latent MoE FFNs already split their routed
  experts across each P2P pair under the existing `layer_split` + pair-split mechanism; part 3 replaces the
  assignment rule with DS4_EP's (the share-capped, hottest-first pool pick, `NEMOCHONK_EP_SHARE`).  Both
  cards of a pair compute their picks at once and the owner's slots take the far's rows where its own table
  has none.  The combine is order-independent, so the logits are the single card's (greedy-identical - the
  fake test pins `logits == ref`).  This is a real, on-box speedup lever now (the A/B is §5.1).
- **Runnable today - the old layouts.**  `single` and `layer_split` are untouched and stay selectable (the
  plan's "the old layout stays selectable"); the full nemochonk suite is green (§3), so nothing regressed.
- **NOT runnable - the mixer TP2 (the plan's "TP2 within each pair ... heads/columns split, one in-pair
  reduce per sub-layer").**  The Comm (part 1) and the placement / booking (part 2) are landed, but the
  runtime walk that would drive them - the per-member state split and the per-sublayer reduce - is not
  (§4).  Until it lands, a `tp` / `tp-stages` placement is **refused at bind by name** (part 4), because
  `to_stage()` runs the group's rank 0 alone and would answer with rank 0's partial results - wrong,
  silently.  The seam turns "selectable but silently wrong" into "bookable, refused by name."
- **NOT runnable - the 2 pipeline stages over TP pairs.**  The `tp-stages` placement books correctly
  (part 2), but it carries a TP group per stage, so it rides the same refusal until the walk lands.

Of the plan's three fake-card tests: **EP pair combine == unsplit** is landed and green (part 3); **plan
booking == bound** is landed at the placement / booking level (part 2's `place_test` arithmetic) and the
full books-vs-bind check rides the walk; **TP2 logits == TP1 within the bar** needs the walk (§4) and is
the one named test not yet delivered.

## 2. The files

- `models/nemochonk/model/nc_tp_comm.hpp` (new, part 1) - `NcTpComm`: the two-phase all-reduce
  (`push_reduce` moves the partial into every peer's receive slot and stamps the seq flag after the stream
  sync; `complete_reduce` waits for the peers' flags on a bounded poll budget - D-054's logged refusal,
  never a hang - and sums in **member order** so every member lands the same bits), the seq % slots parity,
  the per-pair Peer -> HostBounce fallback, one outstanding reduce per member; `NcTpGeom` / `NcTpPlan` /
  `nc_tp_plan` (the head cut, the GDP k/v weights' r = 3 whole segments, the FFN cut, the o/down input
  column cut); `kNcTpMax = 8`.  Ported from gl-speed-tp's `GlmTpComm`
  (`saguaro/q1-gl-speed-tp:models/glimmer/kernels/glm_tp_comm.hpp`), cited line by line.  F32 only - the
  family's activations are f32 end to end, so every other dtype is refused before a byte moves.
- `models/nemochonk/model/nc_ops.hpp` / `nc_ops_cpu.cpp` / `nc_ops_gpu.cu` (part 1) - `ops::tp_sum_f32`:
  one member-order body on both backends (the host loop / the `tp_sum_kernel` over the UVA-readable peer
  slots, the `glm_tp_sum.inc` rule).
- `models/nemochonk/model/nc_place.hpp` (part 2) - `NcLayout { single, layer_split, tp, tp_stages }`;
  `NcStage`'s TP group (`members` in rank order, `tp` the width, `within` the in-stage link; `n_members()` /
  `member_dev(r)` answer the one-card case); `NcPlacement::member_devs_of_block`; `price()` records each
  block's `tp_split` via `tp_split_tensor`; `place_tp()` (every member pair must be a peer copy; tp-stages
  cuts the trunk over the pair stages, tp is one group over every block); `row_plan` / `place_config`'s two
  new rows; `stage_need`'s member booking (rank >= 0: the block's split dense over tp plus its whole dense,
  the experts over the group under EP, the head whole on the last stage's rank 0).
- `models/nemochonk/model/nc_ep.hpp` (new, part 3) - `ep_share_ok` / `ep_share` (the share's limit,
  `NEMOCHONK_EP_SHARE`, 0.05 .. 0.95, default 0.5), `EpCand` + `ep_select_pool` (the pool's greedy pick:
  the most-routed first, ties stable, every one that fits takes its room, one too big does not stop the
  scan), `ep_swappable` (the owner-side rule).  Cited line by line to `src/ds4/ds4_ep.hpp`.  DS4's pair
  parse is not ported: the family's pairing is placement-driven (`pair_partner`), the better source.
- `models/nemochonk/model/nc_experts.hpp` / `.cpp` (part 3) - `ep_share_` + `ep_share()`; `build()`'s far
  assignment is now `ep_assign_layer` (the share-capped pool pick) replacing the odd-rank split; `ep_on()`
  re-derives with the same pick; `NEMOCHONK_EP_SHARE` refuses out-of-bound values at build.
- `models/nemochonk/model/nc_model.cpp` (part 4) - `bind` refuses any placement whose stage carries a TP
  group (`n_members() > 1`) by name, before any allocation.
- `models/nemochonk/tests/nc_tp_comm_test.cpp` (new, part 1), `tests/place_test.cpp`'s `tp_rows` (part 2),
  `tests/nc_ep_test.cpp` (new, part 3), `tests/model_place_fake_test.cpp`'s EP-share + tp-stages blocks
  (parts 3, 4), `models/nemochonk/CMakeLists.txt` (the two new test targets).

## 3. Checks run (CPU + build only)

- **HIP syntax check** (the plan's gate, run first-hand - part 1 added `tp_sum_kernel` to `nc_ops_gpu.cu`):
  `tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax
  --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` **rc 0** - every source of the HIP
  build clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models/ 35, runtime/ 14, scratch 6, src/ 192,
  tests/ 75, tools/ 2 - 646 of 646).
- **CPU build** (`scratch/build-cpu`, Release, `MAYA_BUILD_TESTS=ON`): full tree **rc 0**, no errors.
- **The plan-named tests**, one at a time (ctest, the fixture dependency handled): `nemochonk_nc_tp_comm_test`
  (348 checks), `nemochonk_nc_ep_test` (16), `nemochonk_place_test` (166), `nemochonk_model_place_fake_test`
  (735), `nemochonk_fixtures` - **5/5 Passed, 0 failed**.
- **The full nemochonk suite** (regression, since part 3 changed the shared far-assignment): `ctest -L
  nemochonk` - **30/30 Passed, 0 failed** (the moe parity / fake / ggml / cpu-lane arms, the model / mtp /
  state fake arms, the dsa / mqa device arms included).

## 4. The remaining work: the TP2 runtime walk (part 4's un-landed half)

The seam (part 4) refuses `tp` / `tp-stages` until this lands.  The design, so the next step is precise:

- **The per-member state split.**  The GDP state is `(d, h, v)` with v fastest, so a head-split member needs
  a contiguous `(d, h_loc, v)` slice.  `make_layout` must declare per-member GDP parts (one per member, each
  `h / tp` heads); `bind_view` must bind each member's subset (today it is slot / kind-keyed with one
  `ConvView` per row); `Row` must carry the per-member view.  `PartArena::alloc` already places each part on
  its own card via `part_devices`, so the allocation side is ready - the binding side is the work.
- **The per-sublayer reduce walk.**  In `pass`, per block: both members of the pair compute their heads'
  share of the mixer / dense FFN (the `nc_tp_plan` cut), then one in-pair all-reduce per sub-layer through
  part 1's `NcTpComm` (`push_reduce` / `complete_reduce`, member-order sum); the stage hand-off pushes the
  three streams to **both** members of the next stage (today `to_stage()` sets one card).  The DSA block's
  MQA k/v and the indexer, and the MoE block's router / latent / shared expert, are replicated - both members
  run them on the replicated residual (part 2's `tp_split_tensor` note).
- **The interactions.**  MTP drafting's verify rows, the window, the host tier and the give-way / take-back
  paths must all see the member split; the head stays whole on the last stage's rank 0 (the group's vocab
  split is gl-speed-tp's `glm_tp.hpp:63-71` shape, a later step).
- **The test.**  The fake-card "TP2 logits == TP1 within the bar": a `tp-stages` placement binds, runs, and
  answers within the family's logit bar of the single-card reference - the plan's third named test.

The Comm (part 1) and the booking (part 2) are the pieces this walk drives; they are landed and tested
off-card, so the walk is wiring, not new arithmetic.

## 5. The card work owed to the manager

1. **The EP pair-combine A/B (runnable today, part 3).**  On the box, with `NEMOCHONK_EP` on: the decode
   tok/s solo and with 2 chats, EP's pair combine against the unsplit reference (the logits must match -
   greedy-identical), and the per-card busy at 10 Hz.  DS4's measured shape is decode 12 -> 23 tok/s solo
   (`src/ds4`, the plan's reference); the family's T4 box is the A/B.  The share lever: `NEMOCHONK_EP_SHARE`
   (0.05 .. 0.95) trades the far card's pool size against its room.
2. **The TP2 A/B (after the walk lands, §4).**  The plan's "decode tok/s solo + 2 chats, per-card busy at
   10 Hz (all 4 should work every step)" - this is the goal the walk exists for; today only the MoE layers
   light both cards of a pair, the mixer layers light one.
3. **The device tests under a GPU build.**  The nemochonk-labelled suite plus the family's usual card set
   (`nemochonk_ep_merge_device_test`, `nemochonk_dsa_topk_launch_test`, the mmqv branch's
   `nemochonk_mm_gemv_parity_device_test`); part 1's `nc_tp_comm_test` and part 3's `nc_ep_test` are
   off-card (fake ranks / pure functions), so the Comm's sum bits and the reduce under streams are pinned on
   the box only once the walk drives them on-card.

## 6. Open questions

- **The walk's size.**  It touches `nc_state` (bind_view / Row / make_layout), `nc_model` (bind's gather,
  the pass), the layer functions (member geometry / weights / state) and the MTP / window / host-tier
  seams - roughly a thousand lines of interlocking change, verifiable only through the fake-card logits
  test.  It is the bulk of the plan's speed goal and is left as the next step, not attempted half-way here
  (a half-landed walk would answer wrong, which the part-4 seam exists to prevent).
- **The head's vocab split.**  The head stays whole on the last stage's rank 0; splitting it across the
  group (gl-speed-tp's `glm_tp.hpp:63-71`) is a later step the booking already anticipates.
- **NCCL's Comm.**  part 2's `place_tp` refuses a group whose members do not all peer (an NVLink or bounce
  group refuses by name); a non-P2P group's Comm is a later row.  On mangonel's T4s (no P2P) `place_tp`
  already refuses tp-stages ("not a P2P pair"), so the seam is a guard for P2P hardware, not a serving
  regression.
- **The far-assignment change's reach.**  Part 3 replaced the odd-rank split with the hottest-first pool
  pick; the logits are unchanged (the combine is order-independent) and no existing test pinned which
  experts were far, but the on-card A/B (§5.1) is where the speed consequence is read.

This report is tracked with `git add -f` past the shared exclude (the exclude carries the entry; whether to
untrack is the manager's call), as the house record does.  PLAN-nc-speed-ep.md left untracked as found.