VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - review of the nc-n1-2-review run (commit b89a11588), 2026-12-21

Reviewed `git diff 6378bd613..HEAD` (the coder's commit: this file's previous version + REPORT-nc-n1-2-review.md)
against PLAN-nc-n1-2-review.md, and behind it the branch under review
`git diff ee9447029..6378bd613` (the placement / residency / host-tier work + the G1 card fixes). Every claim
the coder's review makes was spot-checked against the code at file:line, and every check runnable here was
re-run first-hand by me, CPU only. Nothing was edited but this file; no GPU test binary, engine or nvidia-smi
was run.

The coder's review is accurate and complete: every file:line it cites checks out, every test count it reports
reproduces exactly, and its verdict on the placement branch - MERGE-WITH-NITS - stands on my own re-run. I
confirm it, with the nits re-listed below (all inherited from the coder's review; I found nothing new and no
blocker).

## Checks I re-ran myself (CPU only; the cards were left alone)

- Fresh Release build, gcc / ninja, scratch/review/rbuild: 403 targets, rc 0. The only warning is the known
  dsa.cu:158 `-Wmaybe-uninitialized` in the host-stub compile of the device test (reproduced; false positive,
  nit 2).
- `ctest -L nemochonk` (scratch/review/r-ctest.log): 25/25 passed, 0 failed.
- The plan's named modules run one at a time, counts matching the commits' and the coder's claims exactly:
  nemochonk_model_test 977 / 0 (mx/f32-store 295/295 rows <= 1e-2, mx/int8-kv 295/295 <= 1.5e-2, the i8 arms
  pooled 0.89 / 0.82 - the CPU behaviour is unchanged by the branch); nemochonk_model_place_fake_test 554 / 0;
  nemochonk_place_test 67 / 0; nemochonk_model_state_fake_test 64 / 0; nemochonk_moe_cpu_lane_test 3400 / 0;
  nemochonk_dsa_device_test 31 / 0.
- HIP syntax check (tools/hip_syntax_check.py, ROCm 7.1-syntax, the pinned llama.cpp, gfx1201, -j 16;
  scratch/review/r-hip-syntax.log): clean, rc 0 - src/ + models/ 102 of 102, engines/qfn 82 of 82, including
  the branch's three .cu files (dsa.cu, moe_gpu.cu, nc_ops_gpu.cu).
- CUDA compile seat, nvcc 13.1, -DCMAKE_CUDA_ARCHITECTURES=75, -DMAYA_ENABLE_CUDA=ON
  (scratch/review/rcuda, r-build-cuda.log): the family's GPU targets (nemochonk_kernels / -moe / -mtp / -model,
  model_run, model_test, model_seams, moe_cpu_lane_test, moe_ggml_test, the dsa / mqa device tests) build rc 0
  for sm_75 - built only, nothing run. Same single dsa.cu host-stub warning; the nvcc device pass is clean.

## The plan's hard question - the test-bar change - my answer: the near-tie explanation stands

models/nemochonk/tests/model_test.cpp:98 (`pooled = store == Store::i8 || (kOnCard && lay != "f32")`) pools the
quantised arm's rows on a card build instead of checking every row at the bar. It is not hiding a device bug:

- The near-ties are pinned by the fixture: tests/fixtures/nemochonk/manifest.json:144 `min_index_margin`
  0.004583. A flipped index pick moves its whole row past any per-row bar, so a per-row bar on a card whose
  activations move at all is unmeetable by construction.
- The card's shared pipeline is exonerated by the arms that KEEP per-row bars on a card build: the f32 layout
  (excluded from `pooled` at model_test.cpp:98) keeps every row at 1e-5 (f32 store) and 1.5e-2 (int8-K/V,
  top-1 1.0) and meets them on the T4 (the commit's 8.6e-7) - GDP, the chunked scan, the router, the head,
  the MTP path and the int8 K/V store + mqa_i8 all on the card.
- The mechanism is the proven CPU-side one: the i8 store's pooled rows are the int8 keys' pick flips (the
  i8-K/V arm is the control), and the card's mx signature (0.79-0.96 of rows at the bar, top-1 0.975, G1)
  sits in the same band as the CPU i8 arm's 0.82 / 0.89 - a few rows' picks moving wholesale, not a
  distributed kernel error (which would drag frac and top-1 down together).
- The pick kernel's real device bug was found and fixed inside this same effort (152a2a13c; the shared-memory
  state at kernels/dsa.cu:141-143,158 verified - thread 0 initialises under a sync, every thread reads after
  it, the early returns block-uniform), so the residual error is not the pick kernel.
- A GPU-expert-kernel bug that is not pick-local would touch nearly every row (uniform type dispatch, disjoint
  item slots) and drop frac far below 0.75; the lane's rows are bit-for-bit the core's (3400 checks re-run
  green) and the split run's order is moe_forward's, confirmed by the fake test's exact equality
  (tests/model_place_fake_test.cpp:189) and the card's f32 lane arm.

Feature-OFF behaviour is unchanged: with kOnCard false the pooled condition collapses to the pre-branch
`store == i8` exactly, and my CPU run reproduces the baseline arms' bars row-for-row. The plan's exact
experiment (force the mx experts onto the CPU lane on a card, same pooled error) exists only as manual knobs
(NC_SEAMS_VRAM_EXPERTS, tests/model_seams.cpp:33; --vram-experts 0, model/run_main.cpp:86) - a nit, below.

## Plan conformance (every numbered item of PLAN-nc-n1-2-review.md)

1. Review the 9-commit diff ee9447029..6378bd613 (28 files, +3232/-141) - DONE (coder's b89a11588; I
   spot-checked its file:line claims against the tree, all correct).
2. Hard look at the test-bar change; say whether the near-tie explanation stands or the bar hides a bug -
   DONE; answer above: the near-tie explanation stands.
3. Every residency / tier / placement path claimed bit-identical has a test that would fail if it were not -
   DONE: model_place_fake_test.cpp:189 compares logits with exact vector equality across single / 2 / 4-card
   placements, the residency tiers, refill, warm profile, give-way through the Evictables, the file tier, the
   host-tier windows 12/16/24, park w12 -> restore w24 and 4 cards + host tier + residency + park at once
   (554 / 0 re-run); place_test 67 / 0; state_fake 64 / 0.
4. Give-way ranks 5 (RAM tier) / 7 (VRAM cache) match ARCH - DONE: nc_experts.cpp:45,56 match the compiled
   table (include/saguaro/config/tuning_table_generated.hpp:101,104, SPEC MEM-7 / D-002), pinned by
   runtime/mem/tests/giveway_order_test.cpp:47,52 and by the family test (model_place_fake_test.cpp:351).
5. Index keys refused in the host tier (Ken Q7) - DONE: nc_state.cpp:95 refuses any split or host rows on a
   part that is not the int8 kv; tested at model_place_fake_test.cpp:455. The write-below-split refusal
   (nc_model.cpp:674) exists but has no test - nit 4.
6. No allocation inside a step - DONE: NcModel::raw refuses a slot past its plan by name, never grown
   (nc_model.cpp:121); tested at model_place_fake_test.cpp:470. The host-side per-step temporaries are the
   same class the baseline moe_forward already allocates. Nits 5 below.
7. CPU only: build + ctest -L nemochonk in scratch/review/ - DONE by the coder and re-run by me above
   (25/25, all counts reproduced).
8. Write REVIEW-RESULT.md only, verdict line first - DONE (this file; the coder's commit touched only this
   and its report).

Nothing required by the plan is missing or deferred. No test in the reviewed diff was changed from answered to
refused/fails and no assertion was weakened (the diff is two markdown files; the branch's test-bar change is
the plan's own question, answered above). The branch's GPU tests are owed to the manager by design and are
listed below.

Rules checked: MEM-7, D-002 (give-way order; the SPEC file itself is not in this worktree - the ids are cited
from the tree's own references, tuning_table_generated.hpp:10,87)

## Findings by severity

Blockers: none.

Nits (all inherited from the coder's review; I re-verified each):

1. nc_experts.cpp:45,56 retyped the give-way ranks instead of reading config::kGiveWayOrder (D-002's "read,
   never retyped"; QFN has give_rank_of() for exactly this). Correct today and pinned by the family test, but
   a table change could diverge silently.
2. dsa.cu:158 `-Wmaybe-uninitialized` in the host-stub build (reproduced in both my seats; gcc cannot prove
   the thread-0 init ran where __shared__ is a no-op; the nvcc device pass is clean). A false positive worth
   silencing.
3. The plan's lane experiment (mx experts forced onto the CPU lane on a card, same pooled error) is a manual
   knob only (model_seams.cpp:33, run_main.cpp:86); G1's measurement is cited in 6378bd613's message but not
   recorded in the tree. The 0.79-vs-0.75 margin is thin, which makes the record worth having.
4. The write-below-split refusal (nc_model.cpp:674) has no test.
5. M_SLOTS / M_LANE are planned (nc_scratch.hpp:24,107) but used by nothing; nc_scratch.hpp:4 claims "the
   same table answers the declaration's ScratchFn" but nc_spec.hpp:118 still carries the old per-slot formula
   (harmless - stage_scratch falls back to the owned buffer - but the claim overstates); the per-stage
   zero_mix / ones are allocated on every stage's card (nc_model.cpp:305-306) while only stage 0's are read
   (nc_model.cpp:974).
6. moe_start spawns one unpinned std::thread per MoE block per step (nc_model.cpp:949, joined at :955,1008);
   the placement's per-NUMA lane worker groups (nc_place.hpp, tested) are not yet consumed by it - the worker
   pool is a follow-up the placement is ready for. Not a correctness matter today.

Locks / threads / stdout (the brief's check): NcExperts has one non-reentrant mutex (nc_experts.hpp:107);
the five lock sites (nc_experts.cpp:230,253,263,319,362) are all top-of-method, and the only internal call
from a locked region is publish() (nc_experts.cpp:93), which takes no lock - no nested acquire. The lane
thread and the experts code print nothing (0 printf/cout in moe_cpu_lane.cpp and nc_experts.cpp), so no
stdout interleaving is possible.

## GPU tests owed to the manager (listed, not run - the cards serve other work)

1. nemochonk_model_test on the T4 (sm_75): the branch claims 937 checks / 0 failed (was 821 / 260 before the
   G1 fixes) - confirm the pooled arm and the two kernel fixes on the card.
2. nemochonk_model_seams on the T4: the bisection, and with it nit 3's experiment - NC_SEAMS_VRAM_EXPERTS=0
   (the mx experts forced onto the CPU lane) against the default, to record the same pooled error in the
   tree; NC_SEAMS_GDP_TIER for the Wmma / Sm75 tiers' card parity (the open item 6378bd613 defers; the
   default Fma is safe).
3. nemochonk_model_run on a card with the residency / host-tier flags (--vram-experts / --ram-experts /
   --refill / --kv-window / --max-context / --park, 386aeb08c's claim) - the card-side residency / host-tier
   paths have no automated test in the tree.
4. The manager's CUDA compile check over the engine targets (my seat compiled the family's GPU targets for
   sm_75 only; the HIP syntax check covered the whole tree).