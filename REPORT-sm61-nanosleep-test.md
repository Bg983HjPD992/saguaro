# REPORT — sm_61 `__nanosleep` fix, full sm_61 build, CPU ctest

Plan: `PLAN-sm61-nanosleep-test.md`. Base: `saguaro/q1-int-14n` @ `5d6c5fccc`.
Branch: `saguaro/q1-sm61-nanosleep-test`. Fix commit: `b4a0d89b4`.
No GPU was touched: the build is compile-only, the ctest ran CPU-only with the GPU
hidden, and no `nvidia-smi` was run. The 139 GPU-gated tests are left to the manager
(listed at the end).

## 1. What changed and why

The plan's file `engines/qfn/tests/gemm_grow_beside_spin_test.cu` does not exist; the
file the `gemm_grow_beside_spin_test` target (`engines/qfn/CMakeLists.txt:1806`)
compiles is `engines/qfn/src/prefill/gemm_grow_beside_spin_test.cu`. Its `spin_until`
waited with a raw `__nanosleep(1000)`, which is an sm_70+ intrinsic: under the sm_61
pass the full make stopped with

    error: identifier "__nanosleep" is undefined

The fix routes that wait through a `nap()` helper using the engine's own pre-Volta
pattern (`engines/qfn/src/prefill/gdn_rec_parity.cu:690-696`):

```cpp
__device__ __forceinline__ void nap(unsigned ns) {
#if defined(__CUDA_ARCH__) && __CUDA_ARCH__ >= 700
    __nanosleep(ns);
#else
    (void) ns;
#endif
}
```

and `spin_until` now calls `nap(1000)` instead of `__nanosleep(1000)`. On sm_70+ the
call is `__nanosleep(1000)` exactly as before — no behaviour change there (the plan
scopes sm_75 out as "no change there"). On sm_6x the sleep is elided and the loop
spins; the wait is a single-thread doorbell poll, the same reasoning
`strata_spin_pause()` in `engines/qfn/include/strata/kernels/dp4a.hpp` carries for
its fixed 100 ns pause. Commit `b4a0d89b4`.

## 2. The full sm_61 build (the plan's "Paul" step, run on mangonel)

The plan routed the build to Paul because "CUDA 13.1 on mangonel has no sm_61" — true
of mangonel's *system* toolkit (`/usr/local/cuda/bin/nvcc --list-gpu-arch` bottoms out
at `compute_75`). Paul is not reachable from this worktree, but mangonel carries a
toolkit made for exactly this: `/data/llm/toolchains/cuda-12.9-pip` (nvcc 12.9.86;
its `README.txt`: "for sm_61 builds on mangonel (CUDA 13 dropped Pascal)";
`--list-gpu-arch` includes `compute_61`; `opencode.json` allows
`/data/llm/toolchains/*`). The build is CPU-only and leaves every card alone — the
plan's own terms for the Paul build — so the verification ran here.

Configure (engines/qfn standalone — the "P40 hand build" shape, `build_hip.sh`'s
engine-plus-every-test-target pattern; options mirror the top-level Pascal path at
`CMakeLists.txt:3414-3518`):

```
cmake -S engines/qfn -B scratch/build-p40 -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CUDA_COMPILER=/data/llm/toolchains/cuda-12.9-pip/root/bin/nvcc \
  -DCMAKE_CUDA_ARCHITECTURES=61 -DSAGUARO_ENABLE_CUDA=ON \
  -DSAGUARO_BUILD_TESTS=ON -DSAGUARO_BUILD_CONVERSATION_TESTS=ON \
  -DSAGUARO_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257 \
  -DSAGUARO_MMQ_TAB=ON "-DSAGUARO_MMQ_TAB_TYPES=" \
  "-DSAGUARO_MMQ_TAB_KQ_TYPES=q4_k;q5_k;q5_1;q6_k;q8_0" -DSAGUARO_ISA_FLOOR=avx
nice -n 5 ninja -C scratch/build-p40 -j 6
```

Result: the full make completes with **zero errors**; a re-entry reports
`ninja: no work to do` (rc 0), and every registered binary is present —
`saguaro-qfn`, `libsaguaro_kq.so`, `libsaguaro_kq_tab.so`, and all 325 test
executables, `gemm_grow_beside_spin_test` (the target that stopped the make) among
them. `build.ninja` confirms the Pascal tier: `-DSAGUARO_PRE75_BUILD=1` and
`--generate-code=arch=compute_61,code=[compute_61,sm_61]`. Log
`scratch/p40_build.log`; tree `scratch/build-p40` (`scratch/` is gitignored).

## 3. Tests run and their results

1. **The stop, reproduced and cleared (single file, nvcc 12.9).** The pre-fix file
   under `-arch=sm_61` gives `error: identifier "__nanosleep" is undefined` at the
   `spin_until` line (`scratch/prefix_old.cu`); the fixed file compiles rc 0
   (`scratch/nvcc_sm61.log`). The same file under mangonel's nvcc 13.1
   `-arch=sm_75` compiles rc 0 (`scratch/nvcc_sm75.log`) — the sm_70+ path is
   untouched, as the plan scopes.
2. **`tools/check_pre75.py`**: clean before and after the fix — 182 Pascal-tier CUDA
   sources, every sm_70+ intrinsic behind a guard the sm_61/sm_60 passes do not
   compile. (Observation, not a defect of this change: the checker scans the
   `strata` / `saguaro_kq` / `saguaro_kq_tab` libraries, *not* engines/qfn's
   test-executable targets — which is how an unguarded `__nanosleep` in a test target
   reached a full make. See open questions.)
3. **The full sm_61 build** above: zero errors, `ninja: no work to do` on re-entry.
4. **The CPU ctest** — the engine's GPU-free suite, `docs/design/arch14/gpuless-ci.md`
   §3's configuration: engines/qfn standalone, no CUDA/HIP,
   `-DSAGUARO_BUILD_TESTS=ON -DSAGUARO_BUILD_CONVERSATION_TESTS=ON`, ggml at the pin
   `3cf03257`, `-DSAGUARO_ISA_FLOOR=avx`. 481 targets built with zero errors
   (`scratch/p40cpu_build.log`), run with `CUDA_VISIBLE_DEVICES=`
   (`scratch/p40cpu_ctest.log`; tree `scratch/build-p40-cpu`):

   **186 tests: 180 passed, 4 skipped, 2 failed.**
   - Skipped by the suite's own feature gates: `expert_multi_test`,
     `native_hadamard_test`, `tq_cpu_parity`, `tq_cpu_parity_avx2`.
   - Failed: `pool_tasks_test` (Timeout at its 180 s) and `pool_cores_test`
     ("FAIL: default: the workers sit on the topology's cores, in its order").

   Both failures are the two NUMA-split pool tests `gpuless-ci` documents as assuming
   a single-node topology ("fail on a multi-node host"); mangonel is 2-socket /
   2-NUMA (the tests' own lines: "2 NUMA nodes found"). They are environmental and
   pre-existing — the change is one CUDA test source these binaries do not compile —
   not a regression of this branch.
5. **The brief's HIP syntax check** (ROCm 7.1 syntax toolchain, ggml at the pin,
   gfx1201): `src/ 101 of 101, engines/qfn 82 of 82 HIP compiles clean for gfx1201`
   (`scratch/hip_syntax_check.log`). The changed file is CUDA-only — the tool's
   `QFN_CUDA_ONLY` set leaves it out by design ("the parity block: SAGUARO_ENABLE_CUDA
   only") — so the check is untouched by the fix; it was run regardless. (The first
   attempt at the brief's `-j 16` died silently on this host's memory pressure — load
   ~40, ~66 GB available, swap full; the re-run at `-j 4` completed.)

## 4. GPU tests left to the manager (the P40)

The sm_61 build registers 325 ctest entries: the 186 above plus **139 registered only
in the CUDA configuration** — the GPU parity herd and the host tests trapped in the
GPU gate (`gpuless-ci` §2.4). None was run here. On Paul's P40 the full run is
`ctest --test-dir <build>`; the plan-relevant ones first:

- `gemm_grow_beside_spin_test` — the fixed test itself: the reserved and unreserved
  grows beside a spinning window on the card (exit 77 SKIP is by design on a card
  whose BF16 products take no conversion buffer).
- `p40_gdn_step_test`, `sm61_expert_grp_parity`, `sm61_expert_grp_parity_ref` — the
  Pascal-tier arms.

The full 139 (alphabetical):

```
basinkv_test                    batch_reads_test              batch_rows_parity
bf16_gemv_parity                cold_quant_plan_test          conversation_copy_fail_quiet_test
conversation_copy_streams_test  conversation_snapshot_test    conversation_transfer_test
conversation_validation_test    cuda_device_selftest          cvec_parity
decode_cluster_parity           dequant_s2_parity             dequant_wide_parity
device_error_test               dma_batch_parity              dp4a_tile_parity
elementwise_parity              exchange_storage_test         expert_cache_cap_test
expert_cache_per_layer_test     expert_cache_segmented_test   expert_cache_slot_guard_test
expert_layout_test              expert_profile_save_test      expert_profile_version_test
file_expert_source_test         fusions_parity                gdn_chunk_parity
gdn_parity                      gdn_rec_parity                gemm_bf16_parity
gemm_grow_beside_spin_test      ggml_tq_overlay               gr_multi_parity
gr_parity                       gr_upmix_parity               guarded_waits_test
hc_persist_default_off          hc_persist_parity             host_gate_test
host_graph_launch_test          host_ring_test                iq_multi_parity
iq_multi_parity_kq_nosub16      iq_multi_parity_kq_nov2k      iq_multi_parity_kq_swiglu
iq_multi_parity_sm75_mma        iq_parity                     iq_parity_fixtures
kv_hybrid_parity                kv_q4_parity                  kv_q8_parity
kv_steps_parity                 kv_stream_parity              kv_window_parity
memory_guard_test               mmq_qwen4_parity              mmvf_rows_parity
mmvq_il_parity                  mmvq_multi_parity             mtp_head2_test
multi_rows_test                 native_dense_ple_key_test     native_expert_parity_bf16_embd
native_expert_parity_q4_0_q4_0  native_expert_parity_q4_0_q4_1 native_expert_parity_q4_K_q5_0
native_expert_parity_q4_K_q5_1  native_expert_parity_q4_K_q8_0 native_expert_parity_q5_0_offset
native_expert_parity_q5_0_q8_0  native_expert_parity_q5_1_min native_expert_parity_q5_K_q8_0
native_expert_parity_q6_K_q8_0  native_expert_parity_q8_0_q8_0 native_grouped_parity
native_multi_parity             p40_gdn_step_test             pcie_model_test
pdl_parity                      pf_wmma_parity                pin_budget_test
pinned_shared_test              platform_memory_test          ple_parity
ple_reader_selftest             ple_reader_stress             prefill_fused_iq_test
prefill_fused_iq_test_sm75_dn   prefill_fused_iq_test_sm75_kq prefill_fused_iq_test_sm75_w8
prefill_fused_moe_test          prefill_mmq_kquant_test       prefill_mmq_scatter_test
prefill_mmq_tab_test            q8_one_copy_parity            qsa_merge_daily_parity_daily
qsa_merge_daily_parity_default  qsa_parity                    qsa_pattn_parity
qsa_scores_parity               qsa_select_bench              qsa_select_bench_fp32_tiled
qsa_select_bench_sm75           qsa_slots_parity              qsa_slots_parity_lanecell
qsa_topk_active_parity          qsa_topk_parity               qsa_topk_parity_reg_always
quantize_act_parity             qwen4_quant_exact             residency_report_test
resident_plan_parity            rope_parity                   route_resident_parity
router_top10_parity             route_window_parity           s2_expert_grouped_parity
s2_gemv_parity                  s2_gemv_q8_parity             sampler_parity
sampler_parity_old              sampler_parity_one_block      s_gemv_parity
s_gemv_q8k_parity               shared_expert_parity          sm61_expert_grp_parity
sm61_expert_grp_parity_ref      sm75_mma_test                 spec_verify_parity
split_lend_complement_test      tq_pascal_bench               turbo_skip_parity
verify_batch_parity             verify_parity                 vmm_test
window_guard_test
```

## 5. Open questions / for the manager

1. **Push.** `opencode.json` denies `git push*` to agents, so the branch is committed
   locally and **not pushed** (the plan's "push"): `saguaro/q1-sm61-nanosleep-test`,
   fix at `b4a0d89b4`, base `saguaro/q1-int-14n` @ `5d6c5fccc`. Push/merge is the
   manager's step.
2. **Build host.** The build ran on mangonel with `cuda-12.9-pip`, not Paul with
   nvcc 12.0. The plan's host routing assumed mangonel had no sm_61 compiler; the
   prepared 12.9 toolkit (allowed by `opencode.json`, made "for sm_61 builds on
   mangonel") changed that, and the build is CPU-only either way. If a Paul-native
   build is still wanted, the same configure line runs with Paul's nvcc 12.0.
3. **`tools/check_pre75.py` scan set.** It scans the `strata` / `saguaro_kq` /
   `saguaro_kq_tab` libraries, not engines/qfn's test-executable targets — that is how
   an unguarded `__nanosleep` in a test target reached a full make. Extending its
   target list to the test executables would catch the next one statically (a
   follow-up; not in this plan's scope).
4. **NUMA pool tests.** `pool_tasks_test` / `pool_cores_test` fail on any multi-NUMA
   host (documented in `gpuless-ci`). A multi-node skip or guard would keep the CPU
   suite green on this fleet (a follow-up; not in this plan's scope).
5. **Plan path.** The plan names `engines/qfn/tests/gemm_grow_beside_spin_test.cu`;
   the file is `engines/qfn/src/prefill/gemm_grow_beside_spin_test.cu` (no `tests/`
   copy exists).

## 6. Artifacts (scratch/, gitignored)

`scratch/build-p40` (sm_61 full build), `scratch/build-p40-cpu` (CPU suite),
`scratch/p40_configure.log`, `scratch/p40_build.log`, `scratch/p40cpu_configure.log`,
`scratch/p40cpu_build.log`, `scratch/p40cpu_ctest.log`, `scratch/hip_syntax_check.log`,
`scratch/nvcc_sm61.log`, `scratch/nvcc_sm75.log`, `scratch/prefix_old.cu`,
`scratch/ctest_sm61_all.txt`, `scratch/ctest_cpu.txt`, `scratch/ctest_gpu_only.txt`.