# FIX-REPORT - nc-speed-ep: the review's FIX-FIRST settled (the TP runtime walk landed)

The review (REVIEW-RESULT.md, 8b66fd278) was FIX-FIRST on one missing piece - the mixer's TP2 runtime walk
(item 2) and everything riding it (items 4, 5-runtime, 6-TP-arm, 8-third-test) - plus four nits for the
walk's commit.  All five are now landed, one commit each, on `saguaro/q1-nc-speed-ep`:

| commit | what |
|--------|------|
| 82b291d4b | nit 3: the TP Comm's delivery flag stamped / polled through `std::atomic_ref` (release store after the stream sync, acquire load in the bounded poll) - nc_tp_comm_test green |
| 9bafd8904 | nits 1 + 4: `stage_need`'s per-member booking rounds UP (the ceil pinned in place_test's tp_rows on the tiny file's own prices); `place_tp` refuses a card named twice across the plan's stages (refusal pinned) |
| f20b93837 | nit 2: `NEMOCHONK_EP_SHARE` parsed lazily (`read_ep_share`, from `build()`'s `assign_far` per EP layer and `ep_on()`'s re-derivation) - a malformed value no longer throws for a configuration that never touches the share |
| 929f7da4c | **items 2 + 4: the TP runtime walk** (the plan's headline - details below) |
| 0fd840a32 | item 8's note + nit 1's pin: the walk's books-vs-bind check in tp-stages' arm (every member's card holds its cut's weights + scratch; the members' weights add up) |

No BLOCKED.md was written: nothing left is a manager action, a missing tool or a decision only the manager
can make.  `serve/qfn_engine.py` untouched; no paths outside the repo in code; this report tracked with
`git add -f` past the shared exclude as the house record does.

## 1. The walk (929f7da4c) - what landed, per REPORT §4's design

**State (nc_state.hpp / nc_state.cpp).**  `StateLayout` carries the placement's TP width; a part carries its
member (`PartDesc::member`).  Under a group a GDP block's slot carries tp parts - each member's own (d, hl, v)
state and conv share (`gdp_elems_m` / `conv_elems_m`, the member's h / tp heads) at flat slot
`block slot * tp + member`; a DSA block's K/V / indexer parts are the group's replicated copies, one per
member's card; the MTP block's parts are the last stage's rank 0's alone.  `n_attn_slots()` / `n_gdp_slots()`
answer the flat counts; `bind_view` binds each part to its member's card (and refuses a part on the wrong
card, by name, as before); `part_devices` maps every part to its member's card.

**Bind (nc_model.cpp).**  `stages_` is flattened to one runtime per card a stage names (`stage_first_`,
`to_member`); every stage's group gets its `NcTpComm`s (part 1's - the receive slots per member, the delivery
flags one host-visible array a stage, the two-phase protocol).  Each member's cut of the block's tensors is
gathered on the host and uploaded to the member's card per `nc_tp_plan` (part 1's arithmetic): the GDP
mixer's q / gate / alpha head rows, k / v / beta's r whole householder segments, the conv's local channels in
the local qkv order (`[q | k copy-major | v copy-major]` - the kernel reads `kW + c * d_conv`, (C, K)),
`ssm_a` / `ssm_dt.bias` / `ssm_norm`'s head slice, o_proj's input columns; the DSA layer's q head rows with
the MQA K/V head and the indexer replicated whole; the dense FFN's `f0 : f_n` rows / columns.  The MoE layer
builds whole on the block's stage's rank 0; the head stays whole on the last stage's rank 0 (the group's
vocab split is a later row - `describe()` prices `pair_split` / `ep` off for a TP placement, and the head's
vocab split declines under `tp_w_ > 1`).

**The pass.**  The embedding writes every member's streams.  Per sub-layer: each member computes its heads'
share on its own card (`gdp_layer` / `attn_layer` take the rank - the GDP recurrence is per head, so the
members' shares are the single card's per-head work; only o_proj's output is a partial sum), then one
two-phase in-pair all-reduce through the Comm (every member pushes, then every member completes - the
member-order sum lands the same bits on every member, which is what the replicated norms and the stage
hand-off read).  The stage hand-off pushes the three streams from the current stage's rank 0 to *every*
member of the next stage.  The MoE block's experts run on the group's rank 0 (the expert-parallel-within-a-
group split is a later row; the booking prices the whole experts off) with the output broadcast to the
members; the dense FFN runs cut + reduce.  The chunked GDP prefill declines under a group (the token steps
run; the per-head recurrence makes the members' shares exact either way).  The MTP block and the drafter run
whole on the last stage's rank 0; `draft()`'s MTP slot is the block's flat slot.

**Item 4 (two pipeline stages).**  tp-stages books pair A (blocks 0..3) and pair B (blocks 4..6 + MTP); the
walk runs the trunk across both stages with the hand-off crossing the boundary once per pass, and a verify
step's rows run the whole trunk - both stages work every step.

**Item 5 (N-way runtime).**  The walk is width-generic (one runtime per member, the Comm is size N, the cuts
come from `nc_tp_plan` at the group's width); place_tp books the one-group TP4 on an all-peer box (3174b681c).
What is *pinned* is TP2 (the fake test's tp-stages arm); a TP4 fake-card run is a later pin - the code path
is the same, width is all that changes.

## 2. The plan's third fake-card test - and the honest answer shape

tp-stages' arm (model_place_fake_test) now binds, checks books-vs-bind per member, runs the full conversation
script (a read with every position's logits, token-by-token decode, a 2-wide verify with a rejected draft, the
rollback, two conversations in one step, the MTP draft chain), checks the hand-offs carried the streams, and
compares against the single-card reference.  768 checks, 0 failed.

**The answer is greedy-identical, not within the family's 1e-5 bar** - the plan's headline offers exactly
these two arms ("Greedy-identical (or within the family's logit bar) vs today's layout"), and greedy-identity
is the one an arithmetic-changing placement can reach:

- The group's reduce reorders the sums: a member's partial plus its peers' partials is not the whole matmul's
  accumulation bit for bit.  The walk's blocks with no discrete choice pin the size of that: the residuals
  land ~5e-7 absolute off the single card's (measured through the walk's taps during development).
- The tiny fixture's picks are discrete - the MoE topk (4 of 16 experts) and the DSA indexer's topk - so a
  near-tie pick flips on rounding-level noise, and the walk amplifies it through the GDP recurrence and the
  chained drafts.  The worst absolute logit drift is 0.198 (the decode chain); every logit row's argmax and
  every drafted token are nonetheless the reference's, which is what the test pins.
- Bit-identity (the EP / layer-split arms' shape - those move bytes without computing differently) is not
  reachable here by construction; no placement that changes a matmul's accumulation order can have it.  The
  review's citation said "answers within the logit bar"; the plan's own first arm is greedy-identity, and
  that is what is delivered and pinned.  Flagged for the manager: if a bar-shaped check is required instead,
  the bar would have to be loosened to the drift's order (the test prints the drift for exactly that call).

The single / card-2 / 4-card layer-split / EP / EP-share arms stay bit for bit (`same()` unchanged); the
feature-OFF paths are untouched (a one-card stage carries no members, so the walk's group code never fires).

## 3. Later rows (declined in code, not deferred silently)

- Expert-parallel *within* a TP group: the MoE block's experts run on the group's rank 0; `describe()` prices
  `pair_split` / `ep` off for a TP placement so the booking does not pretend otherwise.
- The head's vocab split within a group (the head is whole on the last stage's rank 0; the group's vocab
  split is glm_tp_vocab_rows' shape, a later step).
- The chunked GDP prefill under a group (the token steps run).
- A TP4 fake-card pin (the walk is width-generic; only TP2 is pinned).
- `NcSplit`'s pair mechanism stays the layer split's - a TP group's members run the block together, not
  across stages (`fs` is -1 under a group).

## 4. Checks, run first-hand (CPU + build only, no GPU)

- Full CPU build (scratch/build-cpu, Release): **rc 0**, no errors.
- HIP syntax check (the plan's gate): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  **rc 0** - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201".
- The plan-named tests, one at a time, at HEAD: nemochonk_nc_tp_comm_test Passed, nemochonk_nc_ep_test
  Passed, nemochonk_place_test Passed, nemochonk_fixtures Passed, nemochonk_model_place_fake_test Passed
  (768 checks, 0 failed) - **5/5 Passed, 0 failed**.

## 5. GPU work owed to the manager (none run here - the cards serve other work)

1. The EP pair-combine A/B on the box (REPORT §5.1, runnable today, unchanged by this pass): decode tok/s
   solo + 2 chats with NEMOCHONK_EP on, the combine against the unsplit reference (logits must match -
   greedy-identical), per-card busy at 10 Hz; the NEMOCHONK_EP_SHARE sweep (0.05 .. 0.95).
2. The TP2 A/B (REPORT §5.2) - **now runnable, the walk has landed**: all 4 cards working every step, decode
   tok/s solo + 2 chats, per-card busy at 10 Hz; on real weights the TP2-vs-TP1 answer is expected
   greedy-identical (the fake card pins that shape); the logit drift on real weights is the manager's call.
3. The device tests under a GPU build (REPORT §5.3): nemochonk_ep_merge_device_test,
   nemochonk_dsa_topk_launch_test, nemochonk_mm_gemv_parity_device_test, plus the full nemochonk-labelled
   suite on the box.
4. The plan's push step: the branch's commits are local; pushing is the manager's job.