# REPORT-nc-n1-2-review - the review run (PLAN-nc-n1-2-review.md), 2026-12-21

Role: coder, unattended. Task: the read-only review of saguaro/q1-nc-n1-2-placement (6378bd613) over
saguaro/q1-nc-n1-1-model (ee9447029) named by PLAN-nc-n1-2-review.md. Run on branch
saguaro/q1-nc-n1-2-review at 6378bd613, inside the worktree, CPU only.

## What changed

Nothing in the tree but the two report files - the review is read-only by plan:

- REVIEW-RESULT.md - the review itself (verdict MERGE-WITH-NITS; it replaces the previous review's
  REVIEW-RESULT.md, the int-nc0 one, which stays in the history).
- REPORT-nc-n1-2-review.md - this report.

No source file was edited; scratch/review/ (the build dirs, the logs) is under the ignored scratch/.

## Files reviewed

All 28 of `git diff ee9447029..6378bd613` (+3232/-141): models/nemochonk/{CMakeLists.txt,
kernels/dsa.cu, model/{nc_comm.hpp, nc_dev.{hpp,cpp}, nc_experts.{hpp,cpp}, nc_model.{hpp,cpp},
nc_ops.hpp, nc_ops_cpu.cpp, nc_ops_gpu.cu, nc_place.hpp, nc_scratch.hpp, nc_state.{hpp,cpp}, run_main.cpp},
moe/{moe_cpu_lane.{hpp,cpp}, moe_gpu.{cu,cuh}}, tests/{model_test.cpp, model_place_fake_test.cpp,
model_seams.cpp, model_state_fake_test.cpp, moe_cpu_lane_test.cpp, place_test.cpp}} and
runtime/exec/include/saguaro/exec/choose.hpp (comm_name inline). serve/, engines/, tests/fixtures/ and
tools/nemochonk/goldens.py are untouched; the nine commits are Ken Sanislo's with no attribution trailers.

## Tests run and their results (all CPU; no GPU test binary, engine or nvidia-smi was run)

1. CPU build, scratch/review/build (Release, gcc 14.2, ninja, -DMAYA_BUILD_TESTS=ON, no CUDA/HIP): every
   nemochonk target builds clean; the only warning is dsa.cu's -Wmaybe-uninitialized in the device test's
   host-stub compile (a false positive - recorded as a nit in REVIEW-RESULT.md).
2. `ctest -L nemochonk` (scratch/review/ctest.log): 25/25 passed, 0 failed. Highlights re-checked against the
   commits' claims: nemochonk_model_test 977 checks / 0 failed (CPU arms: f32/f32-store worst row 9.66e-7,
   295/295 rows at 1e-5; mx/f32-store and mx/int8-kv every row at their bars; the i8 arms pooled at 0.89 /
   0.82); nemochonk_model_place_fake_test 554 / 0; nemochonk_place_test 67 / 0;
   nemochonk_model_state_fake_test 64 / 0; nemochonk_moe_cpu_lane_test 3400 / 0; nemochonk_dsa_device_test
   31 / 0; nemochonk_fixtures regenerates the tiny GGUFs to the manifest's sha256 and the goldens within bars.
3. HIP syntax check (tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
   /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16; scratch/review/hip_syntax.log): clean -
   src/ + models/ 102 of 102, engines/qfn 82 of 82, rc 0. All eleven of the family's .cu files are covered,
   including the branch's three (dsa.cu, moe_gpu.cu, nc_ops_gpu.cu).
4. CUDA compile seat (scratch/review/build-cuda, nvcc 13.1, -DCMAKE_CUDA_ARCHITECTURES=75,
   -DMAYA_ENABLE_CUDA=ON): the family's GPU targets (nemochonk_kernels / -moe / -model / -mtp and the test
   binaries) compile clean for sm_75 - built only, nothing run. The same dsa.cu host-stub warning appears in
   the device test's stub compile; the nvcc device pass of dsa.cu is clean.

## The plan's questions, answered (detail in REVIEW-RESULT.md)

- The test-bar change (mx arm pooled on a card: >= 75 % of the rows at the bar, top-1 >= 95 %): the near-tie
  explanation stands - the looser bar is not hiding a real device bug. The manifest pins the tiny model's index
  margins to 0.00458; the f32 arm (per-row 1e-5) and the f32/int8-K/V arm (per-row 1.5e-2, top-1 1.0) keep
  their bars on a card and meet them, exonerating the shared device pipeline; the pooled signature (0.79-0.96,
  top-1 0.975) matches the CPU i8 arm's proven keys-flip band; the pick kernel's real bug was fixed in this
  effort (152a2a13c); and a GPU-expert-kernel bug not pick-local would drop frac far below 0.75. Gaps recorded
  as nits: the "force the mx experts onto the CPU lane on a card, same error" experiment is a manual knob
  (NC_SEAMS_VRAM_EXPERTS / --vram-experts 0), not an automated test, and the 0.79-vs-0.75 margin is thin.
- Residency / tier / placement bit-identity: every path has a test that would fail if it were not bit-identical
  (model_place_fake_test's exact-equality comparisons across placements, tiers, give-way, host-tier windows and
  park/restore; place_test; the state fake test).
- Give-way ranks 5 (RAM tier) / 7 (VRAM cache): match the compiled table (SPEC MEM-7 / D-002, pinned by
  giveway_order_test) and QFN's evict_experts; nit - retyped in nc_experts.cpp instead of read from the table.
- Index keys refused in the host tier (Ken Q7): bind_view refuses them by name; a key part with a split is
  refused, tested; nit - the write-below-split refusal has no test.
- No allocation inside a step: the scratch is planner-sized and a slot past the plan is refused by name, never
  grown (tested); the device step path allocates nothing; host-side temporaries remain, the same class the
  baseline moe_forward allocates; nits - M_SLOTS / M_LANE planned but unused, nc_spec's ScratchFn not rewired
  to the planner's table (the nc_scratch.hpp comment claims it is), per-stage zero_mix / ones allocated on
  every card but read on stage 0 only.

## GPU tests owed to the manager (listed, not run)

1. nemochonk_model_test on the T4 (sm_75) - the branch claims 937 checks / 0 failed (was 821 / 260 failed).
2. nemochonk_model_seams on the T4 - the bisection, and with it NC_SEAMS_VRAM_EXPERTS=0 (the mx experts forced
   onto the CPU lane) to record in the tree that the pooled error is the same with the experts on the lane;
   NC_SEAMS_GDP_TIER for the Wmma / Sm75 tiers' card parity (the open item 6378bd613 defers - the default is
   Fma).
3. nemochonk_model_run on a card with --vram-experts / --ram-experts / --refill / --kv-window / --max-context /
   --park (386aeb08c's greedy-token claim) - the card-side residency / host-tier paths have no automated test.
4. The manager's CUDA compile check over the engine targets (this run compiled the family's GPU targets for
   sm_75 only; the HIP syntax check covered the whole tree).

## Open questions

1. The Wmma / Sm75 GDP chunk tiers miss the token-step recurrence on sm_75 from the second 16-token chunk on
   (rel 0.33 / 2.4e-3 against Fma's 1.4e-5) - deferred by 6378bd613 until their own card parity passes; the
   default (Fma) is safe. Who fixes the tiers, and when, is the manager's call.
2. Should the lane experiment (nits 3-4 in REVIEW-RESULT.md) become an automated card test or a recorded seams
   output, given the 0.75 bar's thin margin over the measured 0.79?
3. The placement's lane worker groups (per NUMA node) are computed and tested but the model still spawns one
   unpinned thread per MoE block per step - the worker pool is a follow-up the placement is ready for.

## Notes on the run

- The CUDA build was interrupted once by a host move and resumed to completion (rc 0); the logs are under
  scratch/review/ (configure.log, build.log, ctest.log, hip_syntax.log, configure-cuda.log, build-cuda.log).
- No commit trailers were added; the two report files are the only changes, committed per the run's rules
  (git add of the named files, never -A).