VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - nc-n1-2-review (NemoChonk N1.2/N1.3/N1.4 + the G1 card fixes), at 6378bd613

Read-only review of `git diff ee9447029..6378bd613` (9 commits on the N1.1 base: 3106a912a, a21ee23f4, 630b90b0a,
116a017f5, ee2567d47, 46f763fa9, 386aeb08c, 152a2a13c, 6378bd613) against PLAN-nc-n1-2-review.md. 28 files,
+3232/-141, all under models/nemochonk/** plus one line of runtime/exec/include/saguaro/exec/choose.hpp.
serve/, engines/, tests/fixtures/ and the goldens tooling are untouched (the manifest and the tiny goldens are
byte-identical to the base; the test-bar change is test code only). All nine commits are Ken Sanislo's, no
attribution trailers. Every check the plan names that is runnable here was re-run first-hand (CPU-only: a
Release build in scratch/review/, ctest -L nemochonk; the HIP syntax check; an nvcc 13.1 sm_75 compile of the
family's GPU targets - built, never run). Nothing that touches a GPU was run; the card tests are listed at the
end for the manager.

## The test-bar change (the plan's hard look) - the near-tie explanation stands; the bar is not hiding a device bug

models/nemochonk/tests/model_test.cpp:98 pools the quantised arm's rows on a card build
(`pooled = store == i8 || (kOnCard && lay != "f32")`): instead of every row at the layout's bar, >= 75 % of
the rows must sit at the bar and top-1 >= 95 % - the treatment the serving int8 store's arm has always had
(e8a23ef4e: 0.82 / 0.89 of the rows at the NC bar, top-1 0.975, with the int8-K/V f32-keys arm as the control
that isolates the keys' pick flips). The commit's explanation: the card's op order moves activations ~1e-6, the
next BF16 / Q8 activation rounding flips (~2^-9 an element), and the tiny model's near-tie index picks (margins
to 0.0046) move whole rows. The tree supports it, and a real device bug is not what the evidence shows:

- **The near-ties are pinned in the golden's manifest**: tests/fixtures/nemochonk/manifest.json's
  `min_index_margin` 0.004583 - the comment's "0.0046" is the manifest's own figure (tools/nemochonk/goldens.py
  computes it at `make`). A flipped pick moves its row past any per-row bar, so the per-row bar on a card whose
  activations move at all is a bar the model cannot meet by construction.
- **The card's shared pipeline is exonerated by the arms that keep their per-row bars on a card build.** The
  f32 layout's f32-store arm keeps every row at 1e-5 and meets it on the T4 (the commit's 8.6e-7; this review's
  CPU run: worst row 9.66e-7) - GDP, the chunked scan, the router, the head and the MTP path all on the card.
  The f32 layout's int8-K/V arm (f32 keys) keeps every row at 1.5e-2 with top-1 1.0 - the int8 K/V store and
  mqa_i8 on the card. A real bug in either of those paths would fail its arm; the pooled arms are the ones
  whose cause is a pick flip, not a computation.
- **The mechanism is the one already proven on the CPU side.** On the CPU build nothing changed for the mx arm
  (this review's run: mx/f32-store 295/295 rows <= 1e-2, mx/int8-kv 295/295 <= 1.5e-2 - the card-only pooling
  is new), and the i8 store's pooled rows are the int8 keys' flips, which the i8-K/V control arm isolates. The
  card's mx numbers (0.79-0.96 of the rows at the bar, top-1 0.975, G1 12-20) sit in the same band as the CPU
  i8 arm's 0.82 / 0.89 - the signature of a few rows' picks moving wholesale, not of a distributed kernel
  error (which would drag frac and top-1 down together).
- **The pick kernel's real device bug was found and fixed inside this same card effort** (152a2a13c: the radix
  state in registers, only thread 0 advancing it; on the T4 39 of 40 rows of tiny-mx's blk.2 picked wrong).
  After the fix the card's picks equal the CPU core's - so the residual mx-arm error is not the pick kernel.
- **A GPU-expert-kernel bug could not hide behind a 75 % bar at any scale that matters.** Every row carries
  topk picks and expert_kernel is uniform over experts (the type dispatch is on blockIdx.x, the item split's
  slots disjoint - N0.11's verified shape), so a bug in the expert computation that is not pick-local touches
  nearly every row and drops frac far below 0.75. Only a small, pick-local fault could pass - and nothing in
  the tree suggests one: the lane's rows for the same types are bit-for-bit the core's
  (nemochonk_moe_cpu_lane_test, 3400 checks), and the split run's order is moe_forward's order (the acc sums in
  pick order, nc_ops_cpu.cpp's moe_back against moe.hpp's moe_forward), which the fake test's bit-identity and
  the card's f32 lane arm (all experts on the CPU lane, per-row 1e-5 met) both confirm.

**Say which:** the near-tie explanation stands - the looser bar is justified, it is not hiding a real device
bug. Two honest gaps, recorded as nits below rather than blockers: the plan's exact experiment - force the mx
arm's experts onto the CPU lane on a card and confirm the same pooled error - exists in the tree only as the
manual knobs (NC_SEAMS_VRAM_EXPERTS in tests/model_seams.cpp:33, --vram-experts 0 in model/run_main.cpp:86);
G1's measurement is cited in 6378bd613's message but not recorded in the tree. And the measured 0.79 sits 0.04
above the 0.75 bar - the arm is close to saturated, so a regression of a few points of rows would still pass.
The card re-run of nemochonk_model_test (and the seams tool with the lane switch) is the manager's to confirm.

## The plan's other checks

- **Every residency / tier / placement path claimed bit-identical has a test that would fail if it were not.**
  tests/model_place_fake_test.cpp (554 checks, 0 failed here) runs one conversation script (read, decode,
  2-wide verify with a rejected draft, two conversations in one step, the MTP draft chain) under every placement
  and every tier mix and compares the logits to the single-card all-VRAM reference with exact vector equality
  (`same()`, model_place_fake_test.cpp:189): single, card 2, the 4-card mangonel plan (P2P / host bounce / P2P),
  2 cards over the bounce, exec's plan handed to bind; the residency's all-VRAM, 8 VRAM + RAM tier, refill,
  warm profile, give-way of both tiers through the Evictables (everything then on the file tier + the lane),
  the file tier with the overlap off, 4 cards x 4 VRAM experts; the host tier's windows 12 / 16 / 24 against the
  all-VRAM part, park w12 -> restore w24 and all-VRAM -> w12, and 4 cards + host tier + residency + park at
  once. The fake's device memory is host memory underneath, so the layer walk, the stage hand-offs, the
  per-card uploads and the parts' cards are the real code and the arithmetic the CPU backend's - which is
  exactly what these paths move. nemochonk_place_test (67 checks) pins the pure placement (the prices add up to
  the file's bytes, mangonel's 4 stages and links, mortar, Paul's peer-tier note, the cut's bounds, the
  refusals); nemochonk_model_state_fake_test (64) the bind rules. On a card build the split run's own bits are
  covered by the f32 arm's per-row 1e-5 (its experts all run on the lane) - the mx arm's residency on a card is
  the run tool's and G1's manual check, not an automated test (nit below).
- **Give-way ranks 5 / 7 match.** nc_experts.cpp:45,56 give rank 5 to the RAM tier and rank 7 to the VRAM
  cache, coldest first - the compiled table's expert_ram_tier (5) and expert_vram_cache (7)
  (include/saguaro/config/tuning_table_generated.hpp:96 ff., SPEC MEM-7 / D-002, pinned entry by entry by
  runtime/mem/tests/giveway_order_test.cpp:47,52 and the same ranks QFN's evict_experts.cpp uses). The family
  test pins them too (model_place_fake_test.cpp:349). Nit: the two numbers are retyped in nc_experts.cpp rather
  than read from the table (D-002's "read, never retyped"; QFN has give_rank_of() for exactly this) - correct
  today, and the family test would catch a table change, but the discipline exists to be followed.
- **Index keys refused in the host tier (Ken Q7).** bind_view refuses any split or host rows on a part that is
  not the int8 kv (nc_state.cpp:92-95, "only the int8 kv rows stream from the host"; the f32-K/V layout too),
  the host region must be host memory and at least the split's bytes (nc_state.cpp:97-98), and a write below
  the split is refused by name (nc_model.cpp:672-674). Tested: a key part with split 1 is refused
  (model_place_fake_test.cpp:440-456), the state fake test's host-tier rules (model_state_fake_test.cpp:158-168).
  Nit: the write-below-split refusal itself has no test.
- **No allocation inside a step.** The scratch is planner-sized (nc_scratch.hpp sizes every slot from the
  geometry and the step's bounds; one carve a stage) and raw() refuses a slot past its plan by name, never
  grown (nc_model.cpp:118-122); a step past the plan is refused, tested (model_place_fake_test.cpp:459-472);
  the logits read in tiles of the planned rows (nc_model.cpp's prefill_logits / mtp_entries); the hand-offs'
  pinned slots are allocated at bind (nc_comm.hpp:58-63); the device path of a step allocates nothing. The
  host side keeps small per-step temporaries (MoeJob's vectors, the lane's staging, embed's row buffer) - the
  same class the baseline moe_forward already allocates per call (moe.hpp's a / slot / srt / si / ly), so the
  split run adds no new kind. Nits: the planned M_SLOTS / M_LANE slots are used by nothing (the lane's slots
  travel in MoeJob's host vectors); nc_scratch.hpp's header claims "the same table answers the declaration's
  ScratchFn" but nc_spec.hpp's scratch lambda is still the old per_slot_bytes formula (harmless - stage_scratch
  falls back to the owned buffer when a view is too small - but the claim overstates); the per-stage zero_mix /
  ones are allocated on every stage's card while only stage 0's are read (nc_model.cpp:305-306 vs :974).
- **The DSA radix fix (152a2a13c) is correct.** The state (s_prefix / s_mask / s_remaining) lives in shared
  memory, thread 0 initialises it under a sync and advances it between the passes' syncs, every thread reads
  it after the sync (dsa.cu:141-170); the early returns are block-uniform, so no sync is left dangling. The
  device test drives the kernel one thread at a time by design (tests/device/cuda_runtime.h) and cannot see
  per-thread register state - the commit says so, and the card is the only place this class is testable.
  Nit: the fix adds a -Wmaybe-uninitialized warning in the host-stub build of dsa.cu (gcc cannot prove the
  thread-0 init branch ran where __shared__ is a no-op; the nvcc device pass is clean) - a false positive
  worth silencing.
- **The GDP chunk tier default (6378bd613).** NcOptions::gdp_tier defaults to Fma (0); -1 takes the card's best
  (gdp_chunk_path). On sm_75 the Wmma / Sm75 tiers miss the token-step recurrence from the second 16-token
  chunk on (G1: blk.0 mixer_out rel 0.33 / 2.4e-3 against Fma's 1.4e-5) and stay off until their own card
  parity - an open item, correctly deferred and documented at nc_model.hpp's gdp_tier.
- **The run tool honours the host tier's contract.** The read runs in pieces within half the window
  (run_main.cpp:189-190); a chunk wider than the window would fail loudly on the write below the split rather
  than corrupt (the spill arithmetic itself is sound: the whole-window spill path runs only when
  need >= split + 3c/2, so the host writes stay inside the reserve).
- **3106a912a's comm_name inline** is the right fix for a header definition two TUs include (the build links
  clean here on both the CPU and the CUDA seats).
- The model spawns one std::thread per MoE block per step (nc_model.cpp's moe_start) and the placement's
  lane worker groups per NUMA node (nc_place.hpp's lane_plan, tested) are not yet consumed by it - the threads
  are unpinned. Ready for the worker pool the placement describes; not a correctness matter today.

## Checks run here (CPU only; the cards were left alone)

- Release build, gcc 14.2 / ninja, scratch/review/build: all nemochonk targets clean.
- `ctest -L nemochonk`: **25/25 passed** (scratch/review/ctest.log), including nemochonk_fixtures (the tiny
  GGUFs regenerate to the manifest's sha256 and the goldens rebuild within the bars). Check counts against the
  commits' claims: nemochonk_model_test 977 / 0 (CPU; the card arm's pooled rows replace per-row checks, hence
  the 937 the commit reports on the T4), nemochonk_model_place_fake_test 554 / 0, nemochonk_place_test 67 / 0,
  nemochonk_model_state_fake_test 64 / 0, nemochonk_moe_cpu_lane_test 3400 / 0, nemochonk_dsa_device_test 31 / 0.
- HIP syntax check (tools/hip_syntax_check.py, ROCm 7.1-syntax, gfx1201, the pinned llama.cpp): clean -
  src/ + models/ 102 of 102, engines/qfn 82 of 82 (scratch/review/hip_syntax.log); all eleven of the family's
  .cu files are in that set, including the three this branch changes (dsa.cu, moe_gpu.cu, nc_ops_gpu.cu).
- CUDA compile seat (nvcc 13.1, -DCMAKE_CUDA_ARCHITECTURES=75, scratch/review/build-cuda): the family's GPU
  targets build clean for sm_75 - built only, nothing run.

## GPU tests owed to the manager (not run here, by design)

1. nemochonk_model_test on the T4 (sm_75): the branch's claim is 937 checks / 0 failed (was 821 / 260 failed
   before the G1 fixes) - re-run to confirm the pooled arm and the two kernel fixes on the card.
2. nemochonk_model_seams on the T4 - the bisection, and with it the plan's experiment: NC_SEAMS_VRAM_EXPERTS=0
   (the mx arm's experts forced onto the CPU lane) against the default, to record in the tree what G1 measured
   by hand - the same pooled error would close the test-bar question for good. NC_SEAMS_GDP_TIER for the
   Wmma / Sm75 tiers' card parity, the open item 6378bd613 defers.
3. nemochonk_model_run on a card with the residency and host-tier flags (--vram-experts / --ram-experts /
   --refill / --kv-window / --max-context / --park, 386aeb08c's claim: 8 VRAM experts + refill + a 12-cell
   window in a 1M reserve + park gives the all-VRAM run's greedy tokens) - the card-side residency / host-tier
   paths have no automated test in the tree.
4. The manager's CUDA compile check over the engine targets (this review compiled the family's GPU targets for
   sm_75 only; the HIP syntax check covered the whole tree).

## Nits (none blocking)

1. nc_experts.cpp:45,56 retyped give-way ranks; read them from config::kGiveWayOrder (QFN's give_rank_of) so a
   table change cannot diverge silently.
2. dsa.cu's new -Wmaybe-uninitialized in the host-stub build (false positive; silence it).
3. The plan's lane experiment (mx experts forced onto the lane on a card, same pooled error) is a manual knob
   only; record the run in the tree (a seams output beside the commit, or a card test) - the bar's 0.79-vs-0.75
   margin makes the record worth having.
4. The GPU expert kernel (moe_gpu.cu's expert_kernel) has no automated core-parity test anywhere (the CPU lane
   does); the card's pooled mx arm is its only coverage.
5. M_SLOTS / M_LANE planned but unused; nc_spec.hpp's ScratchFn not rewired to the planner's table (the
   nc_scratch.hpp comment claims it is); per-stage zero_mix / ones allocated on every card, read on stage 0.
6. The write-below-split refusal (nc_model.cpp:672-674) has no test.
7. moe_start's std::thread per block per step ignores the placement's lane worker groups (unpinned threads);
   the worker pool the placement describes is for a follow-up.