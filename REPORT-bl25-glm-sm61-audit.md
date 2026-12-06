# REPORT-bl25: GLM-5.3-Flash on Pascal (sm_61) - audit + ranked port plan

Task: PLAN-bl25-glm-sm61-audit.md (investigation brief, no kernel work). Base: 770f26a73 (saguaro/dev).
Date: 2026-12-06. Owner rule (Ken 12-02): P40 is FIRST CLASS.

**Verdict in one paragraph.** GLM on a P40 runs today only through fallbacks, and nothing is *broken*
there: the build gate is MIN_CC 60 (saguaro.py:130), `__dp4a` is native on sm_61 (the vmad fallback's
guard is `__CUDA_ARCH__ < 610`, include/maya/kernels/dp4a.hpp:19 - the plan's check item, answered:
sm_61 is NOT sent down the sm_60 fallback), every tensor-core / WMMA kernel is per-device gated and
traps-free on a Pascal pass, and the field proof exists one die over: 3x Tesla P100 (cc 6.0) run
Maya-S24 at 17.9 tok/s (docs/BENCHMARKS.md:131). What P40 misses is narrower and fixable: the three
decode optimizations written for cc 6.0 are gated to `major == 6 && minor == 0` and skip 6.1
(glm_fast.cu's `GLMF_SM60` :53, `p100_mv_mode` :2071, `gu_stage` :2058), the prompt projections run
cuBLAS's slow FP16-SIMT kernels where QFN already ships a bitwise FP32 route measured at ~2x on this
exact card (engines/qfn/src/prefill/gemm.cu:855-870), QFN's expert kernel layout measured 1.3-1.5x
on a P40 with the very IQ types Maya uses has no GLM twin (engines/qfn/src/kernels/cuda/iq_kernels.cu:5802-5806),
and GLM's setup writes no Pascal env at all (the QFN-only `PASCAL_ENV`, tools/qfn_fit.py:129;
docs/TUNING.md:132 "SAGUARO_SM61_DEFAULTS' table is empty"). VRAM: **1x P40 + 32 GB RAM cannot hold
GLM** - 56 GB of VRAM+RAM against 96.5 GB (Maya-S-v2) / 156.3 GB (Maya-L) of weights - so it would
SSD-stream at single-digit tok/s; say so plainly (section 2). Ranked port briefs and the card batch
for Paul's P40 are in section 3.

## 0. What this task is, what changed, what ran

- Investigation only, per the plan: **no code changed, no builds, no tests run** (the plan: "Tests:
  none to run (report only)"), **no GPU touched**, nothing outside the worktree read or written.
- Files added, all untracked-or-ignored and not part of any code commit: this report, plus
  `scratch/bl25_bytes.py` (the byte/FLOP model behind section 1's numbers - python3, CPU-only) and
  `scratch/REPORT-a2-parity-127.md` (the a2 report re-extracted from this repo's git history at
  ea56ad97d, the house way for off-limits source worktrees; its GLM sm_61 cell is the plan's source).
- The plan's line numbers are "at 787351163"; `git diff 787351163 HEAD -- src/kernels/cuda/` is
  empty, so the kernel citations below are current-tree line numbers. Two plan citations drifted:
  TUNING.md's empty-table line is :132 (not :158), saguaro.py's MIN_CC/VALIDATED_CC are :130-131.
- Compile check impossible here, disclosed: this sandbox has CUDA 13.1 only, and CUDA 13 dropped
  Pascal (saguaro.py:1945, 2004-2005; `nvcc --list-gpu-arch` stops at compute_75). The plan allows
  compiling "sm_61 only" to check a claim - it cannot be done with this toolkit, so every claim below
  is sourced from the tree, the git history, or measured numbers quoted in comments.
- Plan-vs-task contradiction, disclosed: the plan says "never commit REPORT/PLAN files"; the task
  instructions say to write and commit `REPORT-bl25-glm-sm61-audit.md`. The task instructions win,
  and the repo's house way for task reports is committing them force-added past the shared exclude
  (the bl21/bl13 REVIEW-RESULT and REPORT commits do exactly that). The PLAN file itself stays
  uncommitted (it is exclude-named, like REPORT-*).

### The model and the two quants (facts the tables below use)

Geometry (docs/GLM5-FLASH.md:26-34, ref/glm.py:66-121): 45 layers - 34 KDA (linear attention) + 11
DSA/MLA; layers 0-2 dense FFN (12288), 3-44 MoE (288 routed experts top-8 + 1 shared, intermediate
2048, expert = 3 x 4096x2048 = 25.17M params); n_embd 4096; KDA d_inner 8192 (64 heads x 128);
MLA q_lora 1536 / kv_lora 512 / qk_nope 256 / v_head 256, NoPE; indexer 32 heads x 128, top_k 2048,
kpool 4; mHC hc_mult 4; vocab 154880; one NextN (MTP) block.

Quants (tools/maya_quant/recipes/maya-l.json, maya-s-v2.json; block sizes from
third_party/ggml/ggml-common.h's static_asserts):

| | routed experts gate/up | down | down, layers 3-6 + 41-44 | attention / shared / dense / emb / head | KDA small + indexer | router / hc | NextN experts |
|---|---|---|---|---|---|---|---|
| Maya-L (156.3 GB) | IQ3_S (3.4375 bpw) | IQ4_XS (4.25) | Q5_K (5.5) | Q6_K (6.5625) | Q8_0 | F32 | Q4_K/Q5_K |
| Maya-S-v2 (96.5 GB) | IQ2_XXS (2.0625) | IQ2_S (2.5625) | IQ3_XXS (3.0625) | Q6_K | Q8_0 | F32 | Q2_K/Q3_K |

The absorbed MLA matrices (attn_k_b / attn_v_b) are Q6_K in the GGUF but live on the device as BF16
(b16() at glm_fast_path.cu:1219-1220; Maya-S24's recipe note: "attn_k_b / attn_v_b stay Q6_K (the
pack reads them as BF16)"). Maya-S24 = Maya-S-v2 with the attention projections and shared experts in
Q4_K ("6.86 -> ~5.4 GB that stays on the GPU", recipes/maya-s24.json) - the 24 GB-card quant, and
the natural P40 candidate nobody has run there either.

Storage check (scratch/bl25_bytes.py, from the recipes and block sizes): Maya-S-v2 computes to
**96.5 GB - exactly the measured size** (bench/results/MAYA-S-V2.md); Maya-L computes to 155.7 vs
the measured 156.3 (bench/results/MAYA-L.md). Routed experts alone: 86.0 GB (S-v2) / 144.1 GB (L).

## 1. Every GLM kernel on the decode and prompt paths, and what runs on sm_61

Method: bytes from launch shapes x the block sizes above (scratch/bl25_bytes.py; the script prints
the full per-group table), time = bytes / 347 GB/s ("ideal") or FLOPs / the card's rate, per the
plan's P40 numbers (347 GB/s, ~11.8 TFLOPS FP32, dp4a ~47 TOPS). "Share" is of the decode step /
of a 4096-token chunk's GPU time. Decode = the fast path (~11 fused launches a layer,
glm_fast_path.cu:4, the per-layer body at :7808-7960); prompt = glm_prefill.cu's chunked path.

### 1a. Decode token path (bytes per token; S-v2 / Maya-L differ only in the expert rows)

| # | kernel (file:line) | weights | what runs on sm_61 | GB/tok | share | ideal ms | port |
|---|---|---|---|---|---|---|---|
| 1 | routed experts `moe_gate_up`/`moe_down` (glm_fast.cu, dw\<T\>/Dec) | IQ2_XXS/IQ2_S/IQ3_XXS; IQ3_S/IQ4_XS/Q5_K | generic sign decode + **hardware dp4a** (dp4a.hpp:19); the cc-6.0 shared-memory sign table (`sm60_sign_on` :1030) stays off - on GP102 `__vcmpne4`/`__vsub4` are native per that gate's own rationale, so it is not needed | 2.39 / 4.00 | 23.8 / 34.4% | 6.9 / 11.5 | **P1** |
| 2 | KDA q/k/v + wo GEMV (`mv()` typed Q6_K kernels, glm_fast.cu:5680-5700) | Q6_K | `mv_kernel_t` generic - **load-bound** (P100 measured 135-150 GB/s of 732, :1957-1961); `mv_q6_p100_kernel`'s coalesced-block rewrite is gated to cc 6.0 (`p100_mv_mode` :2071-2090) and `gu_stage` (:2058-2068) too | 3.83 (incl. Q8_0 smalls) | 38.1 / 32.9% | 11.0 | **P2** |
| 3 | MLA projections q_a/q_b/o + absorbed k_b/v_b (`mla()` :6662, `headwise_gemv_kernel`) | Q6_K + BF16 | generic; the Q6_K part shares #2's load-bound fate; k_b/v_b BF16 row_dot is fine (no TC needed at 1 token) | 1.35 | 13.4 / 11.5% | 3.9 | P2 |
| 4 | shared expert (fused into `moe_route`, glm_fast_path.cu:7607; Q6_K GEMV) | Q6_K | generic (P100 list measures this shape: gate/up 106 -> 79 us with the p100 kernel) | 0.87 | 8.6 / 7.4% | 2.5 | P2 |
| 5 | head GEMV 154880x4096 (`mv()`) | Q6_K | generic - the single biggest dense read; P100: 3466 -> 2362 us with the p100 kernel | 0.52 | 5.2 / 4.5% | 1.5 | **P2** |
| 6 | dense FFN x3 (`mv()` + `swiglu_q8`, glm_ffn.cu) | Q6_K | generic | 0.37 | 3.7 / 3.2% | 1.1 | P2 |
| 7 | KDA recurrence/conv (`kda_prep`/`kda_rec`, glm_kda.cu; one block per head) | F32 state | arch-neutral (no TC, no dp4a) - latency-bound | 0.31 (r+w) | 3.0 / 2.6% | 0.9 | - |
| 8 | router (`moe_route` + router_sigmoid.cu) | F32 | arch-neutral | 0.20 | 2.0 / 1.7% | 0.6 | - |
| 9 | mHC mixes (`hc`, glm_hc.cu family, fused) | F32 | arch-neutral | 0.14 | 1.4 / 1.2% | 0.4 | - |
| 10 | DSA score/select/attend caches (`dsa_score_rows`/`dsa_select_rows`, `mla_attn_kernel` :3251) | F32 / fp16 lat | F32 warp kernels; decode has no TC variant at all | 0.07 | 0.7 / 0.6% | 0.2 | - |
| 11 | indexer projections (Q8_0 `mv()` jobs) | Q8_0 | Q8_0 typed kernel; QFN's packed `q8_sm60.cuh` exists for Q8_0 but GLM's Q8_0 is tiny | ~0.09 (in #2/#3) | <1% | - | low |
| 12 | embed gather, norms, sampler, swiglu | - | arch-neutral | ~0 | <0.5% | - | - |

Decode totals (scratch/bl25_bytes.py): **Maya-S-v2 10.04 GB/token -> 28.9 ms ideal -> ~34.6 tok/s
floor; Maya-L 11.65 GB -> 33.6 ms -> ~29.8 tok/s floor** - and that floor assumes every byte arrives
at 347 GB/s, which is the fantasy for a 1x P40 (section 2) and already optimistic for the Q6_K part:
Q6_K is 6.40 GB of the 7.28 GB of dense weights (88%), and on P100 the generic kernel ran it at
135-150 GB/s. At a P40-generic rate near that, dense alone is ~45-55 ms/token (~18-22 tok/s) before
a single expert is read. MTP drafting (glm_mtp.cu) adds one block + head per draft token when on -
the default; its GEMVs take the dp4a kernels below sm_80 (saguaro.py:2586).

### 1b. Prompt path, one 4096-token chunk

| stage (file:line) | what runs on sm_61 | work per chunk | share (est.) | port |
|---|---|---|---|---|
| projections: `dequant_f16` + `cublasGemmEx` FP16/COMPUTE_32F/TENSOR_OP (`hgemm_q`, glm_prefill.cu:2236-2280); BF16 rows via `bf16_to_f32` + `cublasSgemm` (:2215) | cuBLAS has no FP16 tensor-core path for Pascal: the FP16-operand GEMM falls to SIMT `maxwell_sgemm_fp16` kernels - **4.3-7.6 TFLOPS on a P40, and cuBLAS picks the slow one for most chunk sizes** (QFN measured this exact card, engines/qfn/src/prefill/gemm.cu:855-870) | dense GEMM **76.9 TFLOP** -> 10.1-17.9 s | ~55-65% of chunk GPU time | **P3** |
| routed experts: MMQ (src/prefill/moe_mmq.cu off the build-fetched llama.cpp checkout; instances for iq2_xxs/iq2_xs/iq2_s/iq3_xxs/iq3_s/iq4_xs/q2_k/q3_k/q4_k/q5_k/q6_k/q5_0/q8_0/iq1_s/q2_0/q4_nl, CMakeLists.txt:2194) | sm_61 support **unverified here** - the checkout is fetched at build time, not vendored (third_party/ggml is headers only); DS4's precedent on 6.1 is F32/DP4A kernels (saguaro.py:597-603) | 69.3 TFLOP (dp4a ideal 47 TOPS -> 1.5 s; realistic 3-5 s) + **staging of every non-resident expert from RAM/SSD** (a 4096-chunk routes all 288 experts per layer: ~86 GB touched, S-v2) | compute ~10-20%; staging dominates when not resident | verify (card batch) |
| DSA indexer batched: `dsa_score_tiled_kernel` (glm_batch.cu:596; the FP16 TC kernel is refused on major < 7, :2545-2546), `dsa_select_kernel` (:672, via `dsa::select_top_pools` - O(n_vis), not the O(n^2) parity kernel) | FP32 tiled / arch-neutral | score ~T x pools x 32 x 128 x 2; select linear | small (V100 reference: dsa_index 495 ms of a 36.6 s 27K prompt, :2530-2533) | - |
| prompt attention: `mla_attn_kernel` F32 (glm_batch.cu:700; block = (token, 16 heads), fp16 lat rows in 34 KB smem; tc/tc2/v70/mma all gated `major >= 7`/`>= 8`, :2677) | **F32 cores - the only path Pascal has** (the tc kernels' bodies trap, :824/:952/:1089) | 6.0 TFLOP -> ~0.6 s at ~10 TFLOPS | ~3-5% | measure first (P6) |
| KDA conv/recurrence chunked (`kda_conv` :258, `kda_rec` :302, `kda_rec_split` :393) | F32, arch-neutral | walks the chunk | small | - |
| dequant-to-FP16 scratch traffic | bandwidth | 6.5 GB read + 15.6 GB write | 0.06 s, <1% | - |

Chunk total, unmeasured: dense GEMM 10.1-17.9 s + experts 3-5 s (if resident) + attention ~0.6 s
-> **~14-24 s per 4096 chunk -> ~170-290 tok/s** with everything resident; with QFN's P3 route the
dense part drops to 7.9-9.2 s (cublasSgemm 8.4-9.8 TFLOPS on the same card, gemm.cu:866-870) ->
~11-15 s -> ~270-370 tok/s. Every non-resident expert adds RAM/SSD staging on top (section 2). For
scale: the 1x P40 row in docs/SPEEDS.md:12 is Qwen3.8-Flash-Next at 411 tok/s read - a far smaller
model; GLM's P40 read has never been measured.

### 1c. The plan's fallback list, corrected

- `glmd_arch.cuh:18-32` (MAYA_GRID_CONSTANT off, GLMD_WMMA 0 on a Pascal pass): real, applies to the
  maya target's Pascal pass; the WMMA bodies trap and the host `_ok()` checks refuse them. Verified.
- `glm_batch.cu` mla_attn / dsa_score F32-on-major<7: real, verified at :824/:952/:1089 (tc bodies),
  :2545-2546 (dsa_score tc gate), :2677 (mla tc gate), :2759 (the F32 fallback launch).
- `glmd_batch.cu:279-346, 684-702` (B9.5 WMMA vs !GLMD_WMMA) and `glmd_dec.cu`: **not GLM's** - both
  files are compiled only into `saguaro-ling` (CMakeLists.txt:1473; the only src/ users are
  src/ling/*). GLM-5.3-Flash's prompt attention is glm_batch.cu's `mla_attn_kernel` and its decode
  attention is glm_fast.cu's `mla()`. The plan's list over-attributes; Ling-on-P40 is a separate
  owed check (REPORT-a2 section 5 / L5 merge note).
- Decode expert rows (glm_fast.cu): real, tabled above (#1, #4).
- `include/maya/kernels/dp4a.hpp`: **checked, as the plan asks** - the vmad fallback's guard is
  `__CUDA_ARCH__ < 610` (dp4a.hpp:19), so sm_61 (610) keeps the hardware instruction; the fallback
  is P100-only, and tools/sm60_dp4a_check.cu pins both forms bit-for-bit. sm_61 is NOT sent down the
  sm_60 fallback. The same `< 610` / `== 6.0` gates, however, also skip the three cc-6.0 *decode*
  optimizations on P40 - two of which (the Q6_K load kernel, GU staging) are load-pattern fixes that
  do not depend on the chip lacking dp4a (P2), and one of which (the IQ sign table) P40 genuinely
  does not need because GP102's SIMD intrinsics are native (open question 1).

## 2. VRAM fit: can a P40 box actually hold GLM, and what would it cost

**Planner mechanics** (src/core/glm_model.cu `glm_search_bounds` :1745-1830 + `load_pack`): the
expert pool is split evenly across cards (every layer gets the same slot count on every GPU); each
card's room = free VRAM - its share of the dense weights and the 32K state - the head/draft on the
last card - scratch - reserve, where the reserve is 1024 MiB on an all-Pascal headless box
(saguaro.py `gpu_reserve_mib` :1281-1296). The CPU lane computes whatever VRAM does not hold. The
engine runs happily with a partial pool - the question is the tok/s price. Coverage across repeated
requests follows the Strata curve 1-(1-f)^3 (docs/GLM5-FLASH.md); a first pass over a fresh session
is ~random routing.

**Storage** (scratch/bl25_bytes.py; measured rows from bench/results/):

| quant | routed experts | NextN | rest (dense + 32K state) | total | measured |
|---|---|---|---|---|---|
| Maya-L | 144.1 GB | 3.8 GB | 7.8 GB | 155.7 GB | 156.3 GB (MAYA-L.md) |
| Maya-S-v2 | 86.0 GB | 2.6 GB | 7.8 GB | 96.5 GB | **96.5 GB (MAYA-S-V2.md)** |
| Maya-S24 | 86.0 GB (same experts) | 2.6 GB | ~5.4 GB (Q4_K attn/shared) | ~94 GB | unmeasured |

State at 32K context (latency cache + KDA S + ik + pools) is ~0.75 GB and rides with the dense part.

**1x P40 (24 GiB = 25.8 GB) + 32 GB RAM - plainly: no.**
VRAM+RAM totals 58 GB against 96.5 GB of weights (S-v2) / 156.3 GB (L). Walking the planner:
25.8 - 1.0 reserve - ~1.5 scratch -> ~23.3 GB usable; minus dense 7.3 GB (S24: ~5.9) and state
0.75 GB -> expert pool ~15 GB = **17% of S-v2's experts, 10% of Maya-L's**; the ~28 GB RAM tier
brings S-v2 to ~50% (S24 ~52%), Maya-L to ~30%. The remainder lives on the SSD. Per token a decode
step reads 2.39 GB of experts (S-v2) / 4.00 GB (L); at a first-pass miss rate of 1-f that is
~1.2 GB (S-v2) / ~2.8 GB (L) from the SSD every token -> at a realistic 1.5-3 GB/s NVMe,
**~1-2.5 tok/s for Maya-S-v2 and ~0.5-1.5 tok/s for Maya-L**. A warm cache over repeated queries
helps (Strata: S-v2's 50% coverage -> 87.5% effective after three draws -> ~0.3 GB/token from SSD
-> ~5-10 tok/s best case), but that is a benchmark scenario, not a chat. For scale, the same card
runs Qwen3.8-Flash-Next at 411 tok/s read (docs/SPEEDS.md:12). The engine will *run* - the planner
supports partial pools and the CPU lane - but the honest verdict for a P40 desktop is: **SSD
streaming at single-digit tok/s, not viable as a chat engine; a streaming demo at best.** Maya-S was
designed for exactly this squeeze ("runs from 32 GB of RAM, the rest streamed from the SSD",
docs/QUANT-PLAN.md:7) - that note predates the P40-first-class rule and was never priced against a
347 GB/s card with 88% of its dense bytes on the slow generic kernel.

**2x P40 (48 GiB = 51.5 GB) + 32 GB RAM - borderline, offline only.**
Dense splits to ~3.7 GB/card -> pool ~2x18 = 36 GB = 42% of S-v2's experts; +28 GB RAM -> ~75%;
SSD 25% -> ~0.6 GB/token -> first pass ~2.5-5 tok/s, warm ~8-15. Usable for batch/offline, not chat.

**2x P40 + 128 GB RAM - everything resident, decode becomes dense-bound.**
51.5 + 128 = 179.5 GB > 156.3 (Maya-L fits too). Per token: ~1.0-1.5 GB from the VRAM pool
(~3-4 ms) + the rest from the RAM tier (the E5-2697v2 box's 8-channel DDR3 reads ~50-60 GB/s ->
~25-60 ms, overlappable with the CPU lane) + the dense floor of ~45-55 ms at the generic Q6_K rate
(section 1a) -> estimates **~14-20 tok/s (S-v2), ~8-12 (Maya-L)**, before any of the section-3
ports. These are the planner's own model (host_read_bps :1708), unmeasured - the card batch settles
them. The measured Pascal rows are consistent: 3x P100 + 64 GB RAM = 112 GB >= Maya-S24's ~94 GB
(everything resident) ran at 17.9 tok/s (docs/BENCHMARKS.md:131); 4x T4 + 256 GB ran Maya-L at
17.3 (docs/SPEEDS.md:8). The fleet's P40 box (2x Xeon E5-2697 v2, saguaro.py:1292's 2026-11-23
batch) runs QFN daily and has never run GLM - `SAGUARO_GLM_SPLIT_LOG=1` plus one decode run is the
first measurement anyone has.