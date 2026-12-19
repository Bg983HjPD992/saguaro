# REVIEW-RESULT: mac-sampling (range 71b8f7b5ca..HEAD = cc3960906a + 9af1ee5cd6)

MERGE-WITH-NITS

Rules checked: none touched

Read-only review against PLAN-mac-sampling.md and ref/REPORT-mac-sampling.md + ref/mac-note-1642.md (the author's
report; the brief's ./REPORT-mac-sampling.md does not exist in this worktree - the report lives under ref/). No code
edited; the only file written here is this one (build output and logs under scratch/, git-ignored).

## Plan conformance

PLAN-mac-sampling.md has no numbered items; its requirements, each done:

1. "the host sampler's semantics against the CUDA kernel (sampler.cu / sample_tokens) incl. penalties, logit_bias,
   NaN/inf, ties, top_k/top_p/min_p, the Gumbel/philox stream and seeds" - DONE (item-by-item under Correctness).
2. "greedy stays byte-identical" - DONE (below).
3. "MTP acceptance for sampled requests" - DONE (below).
4. "CUDA/HIP builds are untouched (build saguaro-qfn for CUDA sm_75 with -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/
   bin/nvcc and run the CPU host_sampler_test + ctest)" - DONE, with the one deviation the run's no-GPU rule forces:
   the build was done exactly as named (rc 0), host_sampler_test was run (pass, and with SAGUARO_SPEC_GUMBEL=1), and
   ctest ran its 149 CPU-only entries of 263 - the other 114 link libcudart/libcuda and are refused by the no-GPU
   rule; they are listed for the manager below. No Metal build here (none possible on Linux; the plan says so).
5. "say whether the review agrees that [CUDA's sample_rows penalty_last_n = 0] is a CUDA bug" - ANSWERED (its own
   section below).

No PLAN-UPDATE or RCA is named as binding; nothing the plan requires is missing or deferred, no test was changed from
"answered" to "refused/fails", no assertion weakened (sampler_parity's fixtures are untouched - the diff moves the
mirror verbatim and imports it with `using` declarations; host_sampler_test is new and strict, and fails outright if
no sampled pick ever differs from the argmax, host_sampler_test.cpp:217).

## Correctness - no findings

The mirror move, the fast RowSampler and the Metal wiring all check out:

- Mirror vs kernels, line by line: philox rounds (sampler.cu:42-64 vs host_sampler.hpp:38-53, the PhiloxRound struct
  inlined with the same k0 = i, k1 = 0), gumbel_exp (sampler.cu:72-80 vs :57-65), apply_penalties (sampler.cu:92-98
  vs :69-74 - multiply non-positive, divide positive, freq x count, present boolean), the top_k list order and its
  sentinel (sampler.cu:349-381: strict `>` ascending-v scan + lower-id tie reduction, empty round stores id 0 at
  -inf and marks it taken - vs mirror_select host_sampler.hpp:87-108, same), the tail (top_p cut in double with
  min_keep, min_p threshold on the top logit, temperature floor, Philox(seed, counter + row), Gumbel-max - sampler.cu:
  387-434 vs mirror_pick :112-156), sampled_k (sampler.cu:449-452 vs :77), the greedy floor as the one test
  (sampler.hpp:40-51, read by sampler_greedy_request at :224 of the header), and the env read (env_flag sampler.cu:
  1106-1109 vs gumbel_env host_sampler.hpp:159-165 - identical). The old sampler_parity.cpp code is removed, not
  edited: the diff deletes the local copies and imports the shared ones; no PhiloxRound reference remains.
- RowSampler: one pass, k-entry list in the kernels' total order (value descending, id ascending - `better`
  host_sampler.hpp:236), -inf and NaN never taken (:238, :261), window ids bitmap-marked, skipped in the scan and
  scored once each with their counts (:181-203, out-of-range ids ignored :186 as the kernel's atomicOr gate
  sampler.cu:326-328), short list padded id 0 at -inf (:204-209) - which is what the kernels' empty rounds store. The
  tail is mirror_pick itself. host_sampler_test pins list and pick bitwise on 3000 random rows (repeats, -1 padding,
  out-of-vocab ids, bias with -inf bans, NaN, +-inf, exact ties, top_k 0..80, top_p, min_p, min_keep, greedy/NaN/
  subnormal temperatures, Gumbel) plus seed replay and the counter + row rule; run here: pass.
- metal_sample (verify.cpp:4987) is run()'s CUDA tail (verify.cpp:4073-4100) on the same inputs: row t's logits from
  the window in place (window.cpp:153-155, unified memory), the penalty row at `hist + t * hist_len_` (set_history's
  buffer, verify.hpp:173-176; d_hist staged before the window, generate.cpp:29352-29362), logit_bias from
  logit_bias_host_ (set_logit_bias verify.cpp:827-844 keeps the host copy), Philox(seed, pos0 + t) via
  sp.counter = pos0 and pick's row t. The greedy/penalty/bias gate (:4989) is the CUDA tail's own condition
  (:4074).
- metal_sample_rows (verify.cpp:5012) is sample_rows (verify.cpp:4959-4972) plus the Metal penalty window: counter =
  the row's position as sample_rows (:4964 vs :5037, pick's row 0); a greedy slot without penalties keeps the window's
  pick (:5027); rows of a slot are consecutive (window.cpp run_rows:1960-1977 refuses otherwise, and it runs first,
  verify.cpp:5060), so `first` (verify.cpp:5019) is the slot's group start; BSlot::ids holds the earlier windows'
  tokens only - the push_back runs in the post-window verdict (generate.cpp:19625), after the launch - so
  penalty_rows(ids, tokens + first, n_win) counts the fed-back token and this window's rows up to t exactly once
  (sampler.hpp:113-124), capped at 4096 as the solo path (generate.cpp:12212's kPenaltyWindowCap vs verify.cpp:5013);
  set_slot_history runs for every row before the launch (generate.cpp:20281-20288) and the entries are cleared after
  (verify.cpp:5040), so the BSlot::ids pointers are read only while valid.
- Feature OFF (greedy, no penalties, no bias) is byte-identical: run()'s Metal branch early-returns before any new
  code (verify.cpp:4989; a greedy request gets no history buffer - hist_n = 0, generate.cpp:28387-28388), a greedy
  batch slot without penalties keeps the window's argmax (verify.cpp:5027), and every new line is under
  SAGUARO_GPU_METAL - on CUDA/HIP the preprocessor output of verify.cpp, verify.hpp and generate.cpp is unchanged
  (the one unconditional edit, verify.hpp's <utility> include, changes nothing). The CUDA-tree file that did change,
  sampler_parity.cpp, is a GPU test whose mirror moved verbatim; its fixtures are untouched.
- MTP acceptance for sampled requests: solo - the exact match `window[a + 1] == outv[a]` (generate.cpp:29407) now
  judges drafts against the host-sampled picks, which metal_sample wrote into `out` before run() returned
  (verify.cpp:3700-3705); spec_q_ is dropped there (:3703-3704), so no rejection sampling - CUDA's rule without
  SAGUARO_SPEC_PROB, and the drafter continues from outv[a] (generate.cpp:29474's comment and the next round's
  history, which takes the accepted = sampled tokens, :29443). Batch - window_plan::accepted (generate.cpp:19545)
  against b_out_, which metal_sample_rows fills before the commit (verify.cpp:5061, "before the commit: the rows'
  picks are final"). A draft is kept only if it equals the target's own sampled token at that position; none is
  accepted against a greedy pick of a sampled request. SPEC_PROB/SPEC_COUPLED drafter stubs remain unported (opt-in
  env switches) - as the report says.
- Locks / threads / stdout: no new locks anywhere in the diff; the RowSampler is thread_local (verify.cpp:4976-4980),
  used only by the thread that runs the window, sequentially (run/batch_launch_rows are one engine thread per
  verifier); no new stdout writes, so no line-interleaving surface. The lm_ reads are in bounds: solo Tn <= MAXT
  (window.cpp:1450), batch S <= MAXT (window.cpp:1958), lm_ sized 4 * MAXT * n_vocab (window.cpp:795), head_rows_
  set to exactly what the head wrote (window.cpp:1776, :2078).
- Generated file: serve/qfn_engine.py is not in the diff.
- No paths outside the repo, no secrets, no env reads beyond SAGUARO_SPEC_GUMBEL (the kernels' own switch).

## Findings by severity

### Should fix (none)

None.

### Nits

1. host_sampler_test.cpp:208 - the failure text "penalty_last_n 0 still penalises" says the opposite of what the
   assertion checks (it asserts penalty_last_n 0 DROPS the penalty: pick == 42, the unpenalised argmax). Cosmetic;
   the test itself is right.
2. verify.cpp:5033-5035 - metal_sample_rows builds all n_win penalty rows per t and keeps only the last; the `all`
   vector is reallocated per penalised row. Harmless at these sizes (<= 8 x 4096 int32), but asking penalty_rows for
   row t alone would drop both.

### Environment, not regressions (ctest CPU subset)

- platform_memory_test - mlock refuses (container ulimit -l is 8 MiB); the failure line names it.
- pool_cores_test, pool_tasks_test - the host's 2-node NUMA topology (2 + 1 threads) breaks the pool's layout
  assumptions; pool_tasks_test then times out. None of the diff's files is platform/pool code; the diff touches no
  code these tests read.

## The plan's design question: is CUDA's batch penalty_last_n = 0 a bug?

Yes - a real gap, but not one this branch should carry. sample_rows forces penalty_last_n = 0 (verify.cpp:4965), and
serve puts every request in a batch slot, so on CUDA/HIP the loop guard's escalation - and any repetition/frequency/
presence penalty - never reaches a served request's pick: the guard fires, the params change, nothing reads them. The
explicit zeroing plus the "penalties are not applied in batch windows" doc line (verify.hpp:323) read as a
long-standing deliberate simplification (batch slots never got per-slot penalty histories), so it is a gap, not a
regression. Metal closing it here (set_slot_history + penalty_rows per row) is the right shape, and the same plumbing
would port to CUDA/HIP as a separate task; doing it here would widen a Metal fix into the CUDA decode path the plan
says must stay untouched.

## Tests run here (CPU-only, per the run's no-GPU rule)

- Build, as the plan names: cmake -S engines/qfn -B scratch/build-cuda -DCMAKE_BUILD_TYPE=Release
  -DSAGUARO_ENABLE_CUDA=ON -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75
  -DSAGUARO_BUILD_TESTS=ON, then targets strata (saguaro-qfn), sampler_parity and every test target: rc 0, no warning
  touching the diff (the two "error" grep hits in scratch/build-all.log are identifiers in context lines).
- host_sampler_test (scratch/build-cuda/host_sampler_test): pass - 3000 rows, 9000 lists, 5691 sampled picks (3854
  not the raw argmax), 3309 greedy; and with SAGUARO_SPEC_GUMBEL=1: pass. (The report's 5712/3288 counts differ -
  same seed, but the Mac's libc++ and this libstdc++ draw different uniform_real/int sequences; both runs end with
  "all match the mirror".)
- ctest, CPU-only subset - 149 of 263 entries (classification: the 114 excluded are exactly the test binaries that
  link libcudart/libcuda; lists in scratch/ctest_cpu.txt, scratch/ctest_gpu.txt): 141 passed, 5 skipped by design
  (iq_parity_fixtures, expert_multi_test, native_hadamard_test, tq_cpu_parity, tq_cpu_parity_avx2), 3 failed for the
  environment reasons above. It includes the sampler/MTP-adjacent CPU tests: logit_bias_test,
  sampler_greedy_temp_test, window_plan_test, spec_prob_test, batch_rows_test, coupled_draft_test, the mtp_* and
  draft_* tests - all pass.

## Left for the manager (GPU - not run here, by the no-GPU rule)

The 114 ctest entries above. The ones that bear on this change: sampler_parity (and sampler_parity_one_block,
sampler_parity_old) - the mirror pinned to the kernels on a GPU, the one test that would catch a mirror/kernels
drift on the CUDA side; verify_parity, verify_batch_parity, spec_verify_parity, batch_rows_parity,
decode_cluster_parity. HIP: nothing in the diff is HIP-specific (no HIP code path changed), so the HIP build/tests
are the standing list, unchanged by this branch. The Metal engine itself was not built or run here (no Metal
toolchain on Linux); its correctness rests on the author's Mac runs (report's live-check table: greedy identical to
v1.3.11, seed 7 replays, penalties and the loop guard's escalation change output) plus the two-layer parity argument
this review verified (RowSampler == mirror bitwise on CPU; mirror == kernels on GPU, via sampler_parity above).

All 114: basinkv_test, batch_reads_test, batch_rows_parity, bf16_gemv_parity, conversation_copy_streams_test, cuda_device_selftest, cvec_parity, decode_cluster_parity, dequant_s2_parity, dequant_wide_parity, dma_batch_parity, elementwise_parity, expert_cache_per_layer_test, expert_cache_segmented_test, expert_cache_slot_guard_test, expert_layout_test, expert_profile_save_test, expert_profile_version_test, file_expert_source_test, fusions_parity, gdn_chunk_parity, gdn_parity, gdn_rec_parity, gemm_bf16_parity, gemm_grow_beside_spin_test, gr_multi_parity, gr_parity, gr_upmix_parity, hc_persist_default_off, hc_persist_parity, host_gate_test, host_graph_launch_test, iq_multi_parity, iq_multi_parity_kq_nosub16, iq_multi_parity_kq_nov2k, iq_multi_parity_kq_swiglu, iq_multi_parity_sm75_mma, iq_parity, kv_hybrid_parity, kv_q4_parity, kv_q8_parity, kv_steps_parity, kv_stream_parity, kv_window_parity, mmq_qwen4_parity, mmvf_rows_parity, mmvq_il_parity, mmvq_multi_parity, mtp_head2_test, native_dense_ple_key_test, native_expert_parity_bf16_embd, native_expert_parity_q4_0_q4_0, native_expert_parity_q4_0_q4_1, native_expert_parity_q4_K_q5_0, native_expert_parity_q4_K_q5_1, native_expert_parity_q4_K_q8_0, native_expert_parity_q5_0_offset, native_expert_parity_q5_0_q8_0, native_expert_parity_q5_1_min, native_expert_parity_q5_K_q8_0, native_expert_parity_q6_K_q8_0, native_expert_parity_q8_0_q8_0, native_grouped_parity, native_multi_parity, pdl_parity, pf_wmma_parity, pin_budget_test, pinned_shared_test, ple_parity, prefill_fused_iq_test, prefill_fused_iq_test_sm75_dn, prefill_fused_iq_test_sm75_kq, prefill_fused_iq_test_sm75_w8, prefill_fused_moe_test, prefill_mmq_kquant_test, prefill_mmq_scatter_test, q8_one_copy_parity, qsa_merge_daily_parity_daily, qsa_merge_daily_parity_default, qsa_parity, qsa_scores_parity, qsa_select_bench, qsa_select_bench_fp32_tiled, qsa_select_bench_sm75, qsa_slots_parity, qsa_slots_parity_lanecell, qsa_topk_active_parity, qsa_topk_parity, qsa_topk_parity_reg_always, quantize_act_parity, qwen4_quant_exact, resident_plan_parity, rope_parity, route_resident_parity, route_window_parity, router_top10_parity, s2_expert_grouped_parity, s2_gemv_parity, s2_gemv_q8_parity, s_gemv_parity, s_gemv_q8k_parity, sampler_parity, sampler_parity_old, sampler_parity_one_block, shared_expert_parity, sm61_expert_grp_parity, sm61_expert_grp_parity_ref, spec_verify_parity, split_lend_complement_test, tq_pascal_bench, turbo_skip_parity, verify_batch_parity, verify_parity, vmm_test