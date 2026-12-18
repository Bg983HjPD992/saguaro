# PLAN-nemochonk - Mistral 5 Nano (NemoChonk-Nano-95B-A7B-Preview) in Saguaro 1.4

Plan only: no engine code, no card time. Base: int-p3d 16db01c3af. Written 2026-12-18 (MST), brief PLAN-nemochonk-plan.md.
Open decisions are in QUESTIONS-nemochonk.md (Q1..Q16, each with a recommendation).

## 0. Summary

- **What it is.** 95.2B total / 6.7B active MoE. 40 blocks: 32 GDP mixers (gated delta product: 3 Householder updates a
  token), 8 DSA sparse-attention mixers (NoPE, MQA with 1 K/V head of 256, lightning indexer 4x128 picks the top 2048),
  28 latent "shortcut" MoE FFNs (512 MXFP4 experts in a 768 latent, top-10, plus a BF16 shared expert), 4 dense FFNs,
  a 3-stream wide residual, a 262K Tekken vocabulary, Pixtral vision, a 1-layer MTP head (depth 3) and 1M context.
- **The numbers that decide the port** (all computed in section 3 from params.json and the release's safetensors
  header):
  - **K/V is cheap.** 1M tokens of int8 K/V + indexer keys = 6.23 GB (5.80 GiB) a conversation. Only 1.25 GB of that,
    the indexer keys, must be on the card. The GDP state is a flat 31.7 MB.
  - **Dense weights dominate decode, not experts.** With the released BF16 projections a token reads 9.3 GB:
    8.4 GB dense + head, 0.94 GB experts. With Q8_0 dense it reads 5.4 GB (-42 %). That is why Maya's Q8-dense
    quants (Maya-M/S) beat lossless Maya-L on every V100 / RDNA3 row.
  - **The routed MoE does not depend on the mixer.** Its input is read from the residual streams before the mixer
    runs (llama.cpp nemochonk.cpp:232, 244). CPU-lane and RAM experts can therefore run behind the GDP/attention
    mixer.
- **What we reuse.** Most of what the model needs already exists in our tree:
  - MXFP4 experts on device (dp4a + WMMA, CUDA + HIP) and on an AVX1..AVX-512 CPU lane: DS4;
  - the DSA lightning indexer and its top-k, including int8 tensor cores on sm_75: DS4;
  - the gated delta-net and its chunked FP16 hi/lo prefill on sm_75: QFN;
  - hyper-connection residual streams: QFN gr, DS4 HC;
  - BF16 on cards without BF16 tensor cores: QFN gemm.cu.
- **What is new.**
  - The GDP 3-update recurrence and its MTP rollback (an update count, not a token count);
  - MQA-256 over 2048 picked rows;
  - the latent MoE wiring and the squared-ReLU tanh clamp;
  - batched multi-conversation decode: Maya's engine answers one request at a time (Maya serve/models.py:80, 804);
  - the Tekken tokenizer, the v15 template and the tool parser in the server;
  - the family plug-in on the 1.4 runtime.
- **Where it lands.** Phase N0 is kernels + model math as tested libraries (CPU parity tests, no runtime dependency).
  It can start now beside P3/P4. Phase N1 is the `models/nemochonk` family on the runtime's Model interface after P5
  (wire 3 + shared step). It ships as its own 1.4.x release beside the P7 engine ports. The job list is in section 7.
- **Hours.** 75-150 agent-hours, ~95 likely, from the calibrated units of PLAN-migration (actuals, not guesses).
  Card time on top: about 12-20 h over the hosts.
- **Hosts.**
  - mangonel: all of Maya-L fits on the 4 T4s.
  - mortar: Maya-L or Maya-M with ~85-90 % of the experts on the 9800X3D's AVX-512 lane.
  - Paul: Maya-S at 256K, with a warning beyond.
  - the Mac: only with SSD streaming and Metal kernels that do not exist yet, so after metal-unify (1.5).

## 1. Sources read (pinned; nothing cloned outside scratch/)

| Source | Version read | Licence |
|---|---|---|
| mw00/project-maya | main 6b67cef (12-18 18:18Z) and tags v1.2.23..v1.2.29 (v1.2.29 = 36a887e3cc, 12-18 17:22Z); src/nemochonk (38 files, 55.8K lines; nc_gpu_backend.cu alone 27,864); open PRs #1840 #1841 #1842 #1853 #1854 (#1843 #1848 #1849 closed; #1848 and #1849 are in v1.2.29's notes); issues #1838 #1844 #1852 | **engine: Project Maya Attribution License 1.0** (src/nemochonk/LICENSE, since the engine's first release v1.2.23); serve/: MIT |
| ggml-org/llama.cpp | merged #35028 (model, 12-17) + #35052 (MTP, 12-18), at merge 3ea58b12; open #35025 (GDP recurrent replay), #35124 (GDN vector loads); issue #35129 (ROCm FA corrupts after ubatch 64, R9700 gfx1201) | MIT |
| jesdga95/basalt | v0.9.0 (12-18 17:29Z) release notes; PRs #3084 #3090 #3122 (closed: superseded by 0.9.0), #3086 #3173 #3201 (open); issue #3196 (expert-slot leak) | MIT |
| Niko1221/Strata | PR #10138 (open, head RubenTorney 2800c85f4; claims sm_61 + sm_75 + HIP), #10173 (HIP, closed, folded into #10138) | MIT |
| simplexai-labs/PolyStrata | PR #872 (open; text only; tuned on an RX 9070 XT 16 GB = mortar's card) | MIT |
| HF | mistralai/NemoChonk-Nano-95B-A7B-Preview (4 safetensors shards, 63.33 GB; header read via range request), peasantsmith/...-Maya-GGUF (Maya-L/M/S + vision; GGUF header read), ggml-org/...-GGUF (MXFP4 59.90 GB, IQ2_M 37.04 GB, mmproj) | weights: Mistral 5 Ecosystem Open-Weight |

Verified facts that are not in params.json:
- **The release's "FP8 projections" are BF16 tensors.** 8 attention layers, the shared experts, the dense FFNs, the
  indexer q, and mtp_linear carry F32 power-of-two block-32 `qscale_weight` side tensors (163 MB).
- **The values are not on the FP8 grid.** In a 4-row sample of layers.5.attention.wq, only 780 of 12,288 values
  divided by their scale land on e4m3.
- **Nobody runs FP8 projections from this release.** llama.cpp drops the qscale tensors for BF16 weights
  (conversion/nemochonk.py:108-111). Maya-L keeps them byte-identical but computes in BF16 (GGUF `format_note`).
  The FP8 is a serving choice of Mistral's vLLM fork (dynamic e4m3 activations). Basalt re-rounds the projections to
  MXFP8 to match it.
- **Two GGUF naming schemes.** Maya-L keeps Mistral's original names and sublayer numbering (`layers.N.attention.wq`,
  N up to 71). ggml-org and every llama.cpp-derived quant use `blk.N.*` over 41 blocks (40 + MTP). The bytes are the
  same, so the loader needs both name maps (Q9).

## 2. Licence

**Model weights (ref/LICENSE-mistral5.md, "modified MIT").**
- **Permits:** use, copy, modify, distribute, sublicense, sell, fine-tune and make derivatives. Condition 1: keep the
  notice ("Attribution notice: 2026 - Mistral" + the permission text) with every copy.
- **Condition 2:** a licensee that *operates a Model-as-a-Service business*, or has more than $1B in revenue, needs a
  commercial licence before ANY use. "MaaS" = third parties get meaningful control of inputs or parameters through an
  API. Not covered: end-user products with the model embedded in specific features, and pure relays.
- **For us.** Ken's hosts serve Ken's agents, Hermes and Ken's peers. Paul's box serves Paul. None of that is a MaaS
  business, so no commercial licence is needed.
  - Redistributing quants or packs is allowed with the notice. In 1.4 we publish none; Maya's quants on HF keep the
    licence (Q9).
  - Setup must install LICENSE.mistral5 next to the model (like LICENSE.hy4-flash). It must show a short notice at
    download: "a MaaS business or a >$1B organisation needs Mistral's commercial licence". Our users who serve it as
    a business are bound by it, not us.
  - The GGUFs carry the full text in `general.license.text`. The release card adds "must not infringe third-party
    rights".

**Maya's NemoChonk engine (src/nemochonk/LICENSE; scratch/maya tag v1.2.29 and main).**
- The Project Maya Attribution License 1.0 = MIT + prominent attribution.
- **What it requires.** A Derived Work, "including a port or translation", must display "Mistral 5 Nano engine by
  Peasant Smith / Project Maya - https://github.com/mw00/project-maya":
  - in the first section of our README (as prominent as the text around it);
  - in the UI wherever Saguaro describes its engines (model / engine info page, `--version`, `--help`);
  - in the release notes of the release that first adds, or substantially changes, the ported parts.
  - It may not imply that we wrote those parts, and may not use the Maya / Peasant Smith names to promote.
  - It terminates automatically on breach (30-day cure).
- The tag v1.2.29 carries the same terms. The 12-18 18:18Z commit only fixed the notice text (it read "Qwen4 engine"
  by a copy slip) and LICENSES.md.
- This would be Saguaro's FIRST attribution-licensed import: our Qwen4 runs on QFN, not on Maya's maya-qwen4moe.
- **Ken must decide** (Q1): accept the attribution and port Maya's kernels where they win, or build only from MIT
  sources.
  - The MIT sources: our DS4/QFN kernels, llama.cpp, Basalt, Strata #10138, PolyStrata #872.
  - Reading Maya's code and re-typing it still counts as "a port" under condition 2. A clean-room path therefore means
    the implementer does not read src/nemochonk.
  - Recommendation: accept. It is one line in four places. Maya is already our credited upstream (NOTICE.md). And
    Maya's GDP / MQA-256 / latent-MoE kernels are the most tuned sm_70+ and RDNA3/4 set.
- Maya's serve/ (MIT) pieces port under MIT: serve/nemochonk_vision.py, the frontend's NemoChonk branches.
- tools/nemochonk/chat_template.jinja is Mistral's upstream template and keeps Mistral's terms.

**Everything else read is MIT** (gh api: basalt, PolyStrata, Strata, llama.cpp, project-maya root).

## 3. The model in numbers (computed here)

From params.json (ref/) and the safetensors header (60,861 tensors). Sizes are GB = 1e9 B unless marked GiB.

| Part | Params | Release bytes | Note |
|---|---:|---:|---|
| Routed experts, 28 layers x 512 | 90.19 B | 47.92 GB (MXFP4: 16 B codes + 1 B E8M0 per 32) | 3.342 MB an expert (up 768->4096, down 4096->768, no gate) |
| GDP mixers, 32 | 1.975 B | 3.95 GB BF16 | 123 MB a layer: wq 3072^2, wk 3x3072, wv 3x1536, beta 3x24, decay 24, gate 1536, wo 1536->3072 |
| Shared experts, 28 | 0.705 B | 1.41 GB BF16 | 3072->4096->3072 squared ReLU |
| Dense FFN, 4 | 0.302 B | 0.60 GB BF16 | 3072->12288->3072 |
| Sparse attention, 8 | 0.230 B | 0.46 GB BF16 | 57 MB a layer: q 16x256, k/v 1x256, o; indexer q 4x128, k 128, w 4 |
| Router + latent proj, 28 | 0.176 B | 0.35 GB | gate 512x3072, latent down/up 3072<->768 |
| Embedding / head | 0.805 B each | 1.61 GB each BF16 | untied; logits in FP32 |
| MTP layer | 3.30 B | 1.71 GB experts + 0.16 GB dense | DSA + MoE, eh_proj 6144->3072, shares the head |
| Vision (Pixtral, 30 layers) | 1.67 B | 3.34 GB BF16 | separate mmproj GGUF |
| Trunk total | **95.19 B** | | = the card's 95.2B; active 6.75B incl. the embedding = "6.7B" |

**Decode traffic a token** (weights read once per step, one conversation):

| Layout | Experts | Dense + head | Total | vs Maya-L |
|---|---:|---:|---:|---:|
| Maya-L (MXFP4 + BF16) | 0.94 GB | 6.78 + 1.61 = 8.39 GB | **9.32 GB** | 1.00 |
| "L-experts + Q8_0 dense" (new mix, Q12) | 0.94 GB | 3.60 + 0.86 = 4.46 GB | **5.39 GB** | 0.58 |
| Maya-M (IQ3_S + Q8_0) | 0.76 GB | 4.46 GB | 5.22 GB | 0.56 |
| Maya-S (IQ2_M + Q8_0) | 0.60 GB | 4.46 GB | 5.05 GB | 0.54 |

- **What follows.** At 2-4 conversations the dense part is shared by the rows, so the experts' share grows.
- **The draft chain.** Each MTP draft reads the 1.61 GB head again. A draft head over the likely vocabulary
  (NEW-MODEL-CHECKLIST 5) cuts a draft from ~1.8 GB to ~0.3 GB.

**State a conversation.**

| Part | Bytes / token | 1,048,576 tokens | Tier |
|---|---:|---:|---|
| Main K/V, 8 trunk + 1 MTP layer, int8 (K 256 + V 256 + scales) | 9 x 528 = 4,752 | 4.98 GB | host allowed: decode gathers only the 2048 picked rows a layer (8.6 MB a token over PCIe) |
| Indexer keys, 9 layers x (128 int8 + scale) | 9 x 132 = 1,188 | 1.25 GB | VRAM: every decode step scores all of them |
| **Total int8** | **5,940** | **6.23 GB (5.80 GiB)** | |
| Same at F16 (Maya's default since v1.2.28) | 11,520 | 12.08 GB | not used: our int8 rule |
| GDP recurrent state, 32 x 24 x 128 x 64 FP32 | fixed | 25.2 MB | + conv history 32 x 3 x 16,896 x 4 B = 6.5 MB; total **31.7 MB** |
| MTP verify windows (depth 3) | fixed | ~4 x 31.7 MB while drafting | Basalt #3084 rebuilds the conv rows instead of keeping copies |

- **No RoPE to stretch.** NoPE attention + a recurrent mixer means 1M is native (trained 1,048,576). There is no
  YaRN switch as on QFN.
- **Prompt reads.** Weight FLOPs dominate: 2 x 6.7e9 x 1M ≈ 1.3e16 FLOP for a 1M read. The indexer adds
  n^2/2 x 4 heads x 128 MAC a layer, ≈ 4.5e15 FLOP over the 8 layers at 1M. ESTIMATE: a 100K read ~15-25 s on
  4 T4s, a 1M read a few minutes.

## 4. Layer by layer: Maya, our closest code, what is new

Maya line numbers are in scratch/maya/src/nemochonk/gpu/nc_gpu_backend.cu (main 6b67cef) unless named. "Port as-is"
means the kernel body can move into models/nemochonk with only the runtime's buffer and stream plumbing changed, IF
Q1 accepts the attribution.

| Component | Maya | Closest Saguaro code | New / to do | Port as-is? |
|---|---|---|---|---|
| GGUF load, hparams, tensor views | nc_gguf.cpp, nc_model.cpp; nc_model.h:3-5 (40 blocks, 32 GDP + 8 sparse, 4 dense, 28 MoE) | ARCH 11 `GgufSource` + sidecar index (IK2/Ling precedent); engines/qfn/src/artifact/gguf_reader.cpp | two name maps (Mistral names, llama.cpp `blk.N`); `describe()` -> ModelSpec | no (runtime-owned) |
| Embedding | embed_tokens_bf16 / q8_0 kernels | QFN embeddings | keep it in host RAM (a lookup; saves 1.5 GiB of VRAM) | trivial |
| Wide residual (3 streams): read = sigmoid-weighted sum + RMSNorm; write = diag retention + 2 sigmoid x update | wide_read_kernel 4273, wide_read_rmsnorm(2) 4284.., wide_write 4515, wide_write_add2; llama.cpp nemochonk.cpp build_trunk read/write lambdas; converter folds the sigmoids (nemochonk.py:151-159) | QFN hyper-connection gr (engines/qfn/include/strata/kernels/gr.hpp: hc = 4, data-dependent; ours is the static special case); DS4 HC (src/ds4/ds4_kernels.cuh:73) | fold the constants at load; fuse read+RMSNorm(+q8 quant of the output, QFN's QFUSE idea) | yes (small) |
| GDP mixer: q/k/v projections, causal conv 4 over d + 3(d+v) = 16,896 channels, L2-norm q (x 1/sqrt 128) and k, decay exp(A x softplus(dt + bias)) once a token, 3 sequential rank-1 delta updates (beta = sigmoid per step), out = S q | gdp_conv_kernel 4655, gdp_step_kernel 4676 (the 3-step loop), gdp_step_reg_batch_kernel 4808, gdp_conv_batch(_pf) | QFN GDN: engines/qfn/include/strata/kernels/gdn.hpp (state layout (S, H_v, S), one thread a column, no barrier), src/kernels/cuda/gdn.cu, fused_gdn.cu, gdn_conv_fuse.cu | K = 128, V = 64 (non-square); 3 updates a token, decay once; separate q/k/v conv weights (llama.cpp concatenates and reorders k/v by update, nemochonk.py:94-97, 123-126) | gdp_step: yes; batched rows: extend |
| GDP prefill (chunked WY) | gdp_wy_mat_fp32 5218, gdp_wy_state_fp32(_t32), gdp_wy_mat_tc 5899 / gdp_wy_state_tc 6220 (HIP WMMA RDNA3/3.5/4) | QFN gdn_chunk_sm75.cuh (chunks of 32, FP16 hi/lo mma.m16n8k8, power-of-two prescale) + gdn_chunk.cu; Maya bench tests/nemochonk/bench_gdp_wy.py | DeltaProduct: a chunk of T tokens = 3T rank-1 updates with decay only at token boundaries (the WY form over 3T rows with a per-row decay of 1 inside a token) | the HIP TC kernel yes; sm_75 from QFN's hi/lo kernel |
| Mamba-2 output gate (gated RMSNorm with wo_gate) + wo | gated_rmsnorm_kernel 4573, gated_rmsnorm_fast64 | QFN GDN output norm (gated) | group size 64 | yes |
| DSA lightning indexer: LayerNorm(x) -> q_b (4x128), LayerNorm k (128), weights_proj / sqrt(512), score = sum_h w_h relu(q_h . k); dense below 2048 keys (llama.cpp nemochonk.cpp:333-349) | indexer_scores(_batch) 7429, indexer_scores_wmma_128_f16 9485, indexer_scores_fast_128, indexer_topk(_batched) 7478 / 9698 | **DS4 indexer**: src/ds4/ds4_kernels.cuh:219-224 (relu(q.k) w scores, int8 tensor cores; `DS4_INDEX_TC_SM75` on 7.5), :713 (key LayerNorm), top-k :236-245 (segments to 1M) | NoPE (rope dim 0); K = 128, 4 heads (DS4's geometry differs); int8 keys per our K/V rule | DS4's, re-shaped; Maya's WMMA as the HIP reference |
| Sparse MQA: 16 query heads x 256 over 1 K/V head, top-2048 rows, scale 1/16 | attn_causal_mqa_256_f16 7970, mqa_splitk_256 9909 + mqa_merge_256 10259; #1854 adds a sparse WMMA prefill | DS4 MLA attention (different shape); QFN qsa_decode_attn.cu / qsa_prompt_attn.cu (Qwen sparse attention, picks by block) | NEW kernel: gather-by-index from int8 K/V (VRAM window or host tier), split-K + merge; one K/V head means a 16-row Q tile per K row (tensor-core friendly) | yes (decode), prefill after #1854 settles |
| Router: sigmoid scores + per-expert bias in score space for the pick, normalised sigmoid weights x 3.16, top-10 of 512 | router_topk_256 10289, router_topk | DS4 router (`DS4_ROUTER_T/RW`), QFN native_router(_pick) | bias space "score" (Nano) vs "logit" (Flash) | yes |
| Latent MoE: shortcut stream -> pre-norm -> down 3072->768 -> experts (768->4096 relu^2 clamp ->768) -> routed RMSNorm -> up 768->3072; + shared expert on the mixer output | moe_up_mxfp4(_dp4a, _dp4a_blk32_2r) 10437 / 10637 / 10798, moe_down_slot_mxfp4(_dp4a_blk32) 10888, grouped dp4a 11196, grouped wmma 8592, moe_down_reduce 12487; clamped_relu2 4632 | **DS4 MXFP4**: src/ds4/ds4_gguf.cu mx_dot :465 (dp4a, llama.cpp's MXFP4 table), WMMA F16 prefill :1005 (CUDA) and :1105 (HIP gfx11/12), RDNA4 FP8 prefill :1355; QFN moe_mmq_tab.cuh (llama.cpp MMQ incl. MXFP4, :588) | no gate matrix (up + down only), latent input; squared ReLU with the tanh clamp (scale 16) fused into up; the shortcut lets routed experts start before the mixer | DS4's kernels re-shaped; Maya's as reference |
| Experts beyond VRAM | nc_cpu_moe.cpp (AVX-512 VNNI / BW, AVX2, scalar: nc_cpu_moe.cpp:6) + nc_tiers.h, .nc_eprof warm profile | **DS4 CPU lane**: src/ds4/ds4_mx_kern.inc (one body for every x86 tier, bit-identical across tiers), ds4_gguf_cpu.cpp:138-140 (the AVX1 tier mangonel needs), :2027-2065 (take / RAM copies); QFN expert_source.cpp (direct I/O file tier) | Maya has NO AVX1 path (mangonel's E5-2660 v2 would run scalar); latent shape; overlap with the mixer | no: ours |
| Squared-ReLU dense FFN (4) | gemm/gemv bf16, q8_0 | QFN dense GEMV/GEMM | relu^2 clamp epilogue | trivial |
| Head (fp32 logits, 262K) | logits_* kernels, argmax | runtime LogitsWindow (ARCH 3.1), QFN sampler | 262K x 3072; the sampler is runtime-owned | no |
| MTP (1 layer, depth 3) | nc_draft.cpp (2,485 lines: policy + chain) | QFN mtp.cpp / verify.cpp (drafting with recurrent-state rollback), DRAFT-1 exact verify | e+h norms, eh_proj on concat(emb, h), its own DSA K/V + indexer; GDP rollback counts updates (3 a token): llama.cpp #35025's lesson; PolyStrata hit the same bug (comment on #35025) | the head math yes; the drafting policy no (runtime spec/) |
| Vision (Pixtral 30 layers, patch 14, merge 2, max 1540 px) | nc_vision.cpp, nc_mmproj.cpp, gpu/nc_vision_gpu.cu; serve/nemochonk_vision.py (MIT) | external vision process (D-012 loan; DS4/Hy4/MM3 towers) | IMG1 ABI (P8) | serve/nemochonk_vision.py: yes (MIT) |
| Protocol, conversations, sampler, threads | nc_serve.cpp, nc_convo.cpp, nc_sampler.cpp, nc_threads.cpp, nc_main.cpp | the 1.4 runtime (conv/, sched/, sample/, serve/) | nothing | no (runtime-owned, ARCH 3) |
| SYCL, steering/refusal ablation, UMA/mixed plans, peer VMM | nc_sycl_xmx.cpp, nc_steer/nc_ablate, nc_uma_plan.h, nc_mixed_plan.h, nc_peer_vmm.hpp | SYCL deleted (D-016); exec::Plan (ARCH 6) | not ported (Q14) | no |

**Multi-conversation.**
- Maya's engine has a turn-taking protocol for N conversations (nc_serve.h:56). The GPU backend does not override the
  batched step, and Maya's server pins `parallel=1` ("answers one request at a time for now", serve/models.py:80).
- The 1.4 shared step (SCHED-1) needs `decode()` over any number of rows. So every kernel above gets a rows dimension:
  GDP step over (row, head), the indexer and MQA with per-row K/V views, grouped MoE over all rows' picks.
- Basalt 0.9.0 is the MIT reference that does this (64 requests, drafts in one chain).

## 5. Our hardware: how each piece runs

None of our four GPUs has an FP4 matrix format. Only gfx1201 has FP8 matrix instructions. MXFP4's E2M1 codes doubled
are exact int8 values (0, +-1, 2, 3, 4, 6, 8, 12) and its E8M0 scale is a power of two. So every backend can run the
experts exactly in the WEIGHTS on an int8 or FP16 path. The activations are quantised to q8 per 32-block, as llama.cpp,
Maya and DS4 do (E1, gate G2).

| Piece | P40 sm_61 (no TC, dp4a, FP16 1/64 rate) | T4 sm_75 (FP16 + INT8 TC, no BF16/FP8) | 9070 XT gfx1201 (WMMA f16/bf16/iu8/fp8, wave32) | M2 Max Metal (simdgroup f16/f32) |
|---|---|---|---|---|
| MXFP4 expert decode (GEMV, memory-bound) | E2M1 -> int8 LUT + `__dp4a` vs q8 activations: DS4 mx_dot (ds4_gguf.cu:465), Maya moe_up_mxfp4_dp4a | same dp4a path (exists) | `v_dot4` via the same HIP source (DS4 mx_dot on HIP, Maya's LUT branch 10655-10700) | NEW: dequant -> half dot in SIMD (llama.cpp Metal MXFP4 as reference) |
| MXFP4 expert prefill (grouped GEMM) | dp4a tiles (llama.cpp DP4A MMQ for MXFP4; QFN dp4a_mmq.cu) | INT8 IMMA tiles, E2M1 x 2 exact (QFN MMQ table, moe_mmq_tab.cuh) - INT8 is 2x FP16 peak on T4; or FP16 WMMA (DS4 :1005, Maya grouped_wmma): pick by A/B | iu8 WMMA, or FP16 WMMA (DS4 :1105), or FP8 WMMA (E2M1 is exact in e4m3: DS4 :1355, opt-in) | NEW: dequant to half tiles + simdgroup_matrix |
| BF16 dense (Maya-L) | widen to FP32 by a shift (exact): QFN gemm.cu:1004 bf16_to_f32 + SGEMM; GEMV reads BF16 directly | prefill BF16 -> FP16 TC (exact in FP16's range, clamp outside: QFN gemm.cu:980-1000); decode BF16 GEMV | native BF16 WMMA | convert at load to FP16 (exact in range) |
| Q8_0 dense (mix, Maya-M/S) | dp4a | dp4a GEMV, IMMA GEMM (QFN) | iu8 | int8 -> half |
| FP8 inputs (an FP8 checkpoint only; not the release) | LUT e4m3 -> FP32 | LUT e4m3 -> FP16 (e4m3 is a subset of FP16; the UE8M0 scale is exact) + FP16 TC | native FP8 WMMA | LUT -> half. **Recommendation: no FP8 input in 1.4** (Q7) |
| Indexer scores (n keys x 4 heads x 128) | dp4a over int8 keys | INT8 TC (`DS4_INDEX_TC_SM75`) | iu8 WMMA (DS4's gfx11 int8 path; Maya indexer WMMA f16) | NEW |
| MQA-256 over 2048 picked rows | FP32 | FP16 TC on int8-dequantised K/V tiles | WMMA; test ubatch > 64 explicitly: llama.cpp #35129 (FA corrupts reasoning after ubatch 64 on gfx1201) | NEW |
| GDP decode step (FP32 state) | FP32 (no TC needed: 24 heads x 8K state, latency-bound) | FP32, QFN GDN thread-per-column layout | FP32 | FP32 |
| GDP prefill (chunked WY) | FP32 chunk kernel | FP16 hi/lo mma (QFN gdn_chunk_sm75.cuh) | WMMA (Maya gdp_wy_*_tc) | NEW |
| CPU lane (experts in RAM) | Paul: Ryzen 5 3600 AVX2 (DS4 tier `avx2`) | mangonel: E5-2660 v2 AVX1 (DS4 tier `avx1`, MXK_128, ds4_gguf_cpu.cpp:138-140; Maya: scalar only) | mortar: 9800X3D AVX-512 VNNI (DS4 tier) | NEON tier NEW (unified memory: no lane needed until RAM > budget) |
| Build | CUDA 12.x only (D-014). Maya's build list starts at sm_70 (cmake/nemochonk.cmake:95-101) and its WMMA kernels are unguarded (285 uses, only has_wmma = cc >= 7 at :14584), so Maya does not build for sm_61. Our sm_61 build needs every WMMA user behind an arch guard. Not verified here: this box has no CUDA 12 | CUDA 13.x | ROCm; Maya enables WMMA for gfx1100-1201 (cmake :169) | Metal after metal-unify (Ken 12-18) |

**Expert streaming from RAM.** The DS4 machinery maps onto ARCH 18 / experts::Residency:
- the VRAM cache with take / give-back;
- the RAM tier computed by the CPU lane in place (CPU-lane experts need no pinning, so ROCm's half-RAM TTM pin limit
  only bounds the staging ring on mortar);
- the direct-I/O file tier (QFN expert_source.cpp);
- a usage profile to warm the cache (Maya's .nc_eprof is the same idea as our expert-profile.bin).

NemoChonk-specific: the routed MoE input (shortcut) is ready before the mixer.
- The step therefore launches the CPU-lane experts first and the GDP/attention mixer on the card meanwhile. PolyStrata
  #872 and Basalt both do this.
- The expected effect: the RAM-experts cost hides behind ~0.5 ms of GDP mixer per layer on a T4 (123 MB BF16 at
  ~250 GB/s). On mortar it hides behind the dense part, which is the larger.

**Multi-card split (mangonel 4 x T4, 2 + 2 across sockets).**
- Start with a 4-way layer split, QFN-style: stages across sockets, chunks pipelined card to card for reads, decode
  rows pipelined. ~10 blocks a card.
- Per-card VRAM at Maya-L: ~1.6 GiB dense + ~11 GiB experts + K/V share.
- TP = 2 inside a socket pair (P9 `exec::choose`) is the second step, measured. Maya's TP all-reduce polls P2P flags
  and wedged on a board with false P2P (#1852). On mangonel, P2P works within a pair (NCCL PHB, measured +1 % = noise).
  So the plan's PeerComm / HostBounceComm choice applies.
- EP across the 4 cards (Qwen4-EP precedent) is a later option, if the expert share is the bottleneck. At 2-4
  conversations it is not: dense dominates (section 3).

## 6. Fit per host at 1M context

Capacity per D-019: host RAM = MemTotal - max(4 GiB, 10 %) - ram_cap. The usable VRAM per card subtracts ~0.9 GiB
(CUDA/HIP context, logits window, 4K read scratch). Sizes in GiB.

- Maya-L = 55.84 GiB: experts 44.63 + MTP experts 1.59 + dense 6.31 + head 1.50 + embedding 1.50 + MTP dense 0.15.
- The mix = ~51.3 GiB: dense, head and embedding as Q8_0 (3.35 + 0.80 + 0.80 GiB).
- Maya-M = 42.7 GiB; Maya-S = 35.95 GiB.

| Host | Quant (recommendation) | VRAM use | RAM use | 1M context, 1 conversation | Notes |
|---|---|---|---|---|---|
| **mangonel** 4 x T4 (62.3 GiB usable 58.7), 251 GiB RAM, AVX1 | **mix** (if G2/G3 pass, Q12), else Maya-L | mix: dense 4.3 + all 46.2 experts = 50.5; Maya-L: 54.2 (all experts on cards) | embedding (Maya-L) + host K/V + saves | mix: 8.2 GiB left = one 1M conversation fully on cards, or ~6 conversations' 1M indexer keys with their K/V rows in RAM; Maya-L: 4.5 GiB left = 3 conversations' 1M indexer keys, rows in RAM | no expert ever leaves VRAM at 1-2 conversations; at 4 x 1M on Maya-L ~150 MiB of experts give way (D-002 order) |
| **mortar** 9070 XT 16 GiB (~14.3 usable, desktop on the iGPU), 96 GiB RAM, AVX-512 | **Maya-M or mix** by A/B (Q12); Maya-L offered | dense 4.3 (Q8) / 8.0 (BF16) + 1.16 indexer keys at 1M + experts 8.8 / 5.2 GiB (2,830 / 1,660 of 14,848 slots, 19 % / 11 %) | mix ~43, Maya-L ~47, Maya-M ~34 GiB (experts + host K/V 4.6 at 1M) | yes; RAM leaves 40-55 GiB for the desktop; a game wins per D-008 (give back everything, pause) | PolyStrata #872 on the same card: 53.5 tok/s decode, 830 tok/s read at 116K, 2,273 experts in VRAM; never pin experts |
| **Paul** P40 24 GB (~20.8 usable), ~31 GiB RAM (~18 GiB ours by his rules), AVX2; GTX 1080 never | **Maya-S at <= 256K** | dense 4.3 + 0.29 indexer keys (256K) + experts 16.2 of 30.9 GiB (52 %) | ~17 GiB at 256K; ~21 GiB at 1M | 1M is over our 18 GiB share but within D-019 capacity (~27): load, warn, red bar (Ken 12-16) | Maya-M (42.7) physically fits (VRAM 20.8 + RAM ~27) with heavy page cache: warn. Maya-L (55.8 > ~47.8): SSD streaming only, warn. Not Paul's production default (his Qwen4 stays) |
| **the Mac** M2 Max 32 GiB unified (capacity 24.5) | Maya-S | unified: ~24.5 GiB of 35.95 resident | the rest (~11.5 GiB of experts) from SSD | technically yes; ESTIMATE 5-10 tok/s | needs Metal kernels: none in Maya; llama.cpp Metal runs Nano at 25-28 tok/s on an M3 Max 128 GB (#35028, #35025). Schedule with metal-unify (Q15) |

**Speed estimates.** Estimates from section 3's traffic and the cards' bandwidth, NOT measurements. To be replaced by
the N1 G3 rows.
- **mangonel** (4-way layer split, ~250 GB/s effective a T4, ~5 ms launch + hop overhead a token):
  - Maya-L ~24 tok/s plain, ~34 with MTP (Maya's MTP gain is 1.4x on V100: 64.7 -> 91.2; Basalt 204 -> 283);
  - mix ~37 plain / ~52 MTP;
  - two conversations ~1.7-1.8x the solo aggregate (dense shared by the rows).
  - Today's QFN Q4 solo on mangonel is ~34 tok/s.
- **mortar:** ~45-55 plain (PolyStrata's 53.5 anchors it), ~60-70 MTP.
- **Paul:** Maya-S ~20-30 plain.
- **The Mac:** <= 10.

## 7. Where it lands in 1.4

A family plug-in (ARCH 3) under `models/nemochonk/`. Its kernels are compile-definition variants in the one CUDA/HIP
source tree (ARCH 0). They are libraries with their own tests from the first commit, never written into a `main()`.
"QFN is the reference" applies at each step: every brief quotes the QFN (or DS4) code it ports from, and says where
neither has an answer.

**ModelSpec** (`describe()`):
- `caps`: read_beside, keep_read, layer_pause, images (via the external tower), kv_host_tier = true;
  parallel = {layer_split, cpu_lane}, tp later (P9); drafts = {mtp}; turbo = {} (Q14);
- `state`:
  - `kv` (tiers vram|host, 4,752 B/cell over the 9 attention layers);
  - `index_keys` (vram, 1,188 B/cell);
  - `gdp` (fixed 31.7 MB, vram|host for parking);
  - `mtp_windows` (fixed, while drafting);
- `experts`: 28 + 1 groups of 512 x 3.342 MB (MXFP4) or the IQ sizes;
- `det` = E1; `answer_reserve` 32,768. Maya notes 5-6K-token thoughts on hard coding tasks, so 32K stands.

### Jobs

Units from PLAN-migration's calibration: S = 1-2 h, M = 3-5.5 h, L = 8-9 h, actual agent wall hours incl. own builds
and CPU tests. The high end is x1.3 rework. Card time is separate.

**N0 - kernels and model math as libraries.** No runtime dependency, CPU-only tests + the fake. Can start now, beside
P3/P4, on free agent slots.

| # | Job | Depends | Unit | h |
|---|---|---|---|---:|
| N0.1 | Reference + fixtures: our own tiny-GGUF writer (MIT; Maya's make_tiny_gguf.py is attribution-licensed) for both name maps; golden logits / intermediates from llama.cpp 3ea58b12 on the tiny model and on real-weight slices (layers 0-6: GDP, dense, the first DSA + MoE) | - | M | 3-5.5 |
| N0.2 | Loader + `describe()` + `--describe` JSON: both GGUF name maps, MXFP4 / BF16 / Q8_0 / IQ3_S / IQ2_M, sidecar expert index; numbers equal section 3/6 (a test) | N0.1; P8 item 3 if landed, else on QFN's gguf_reader | M | 3-5.5 |
| N0.3 | GDP: conv4 + 3-update step + gated norm, rows dimension, FP32 state in QFN's (S, H_v, S) layout; MTP rollback by update count; CUDA/HIP one source | N0.1 | L | 8-9 |
| N0.4 | GDP chunked WY prefill: sm_75 FP16 hi/lo (from gdn_chunk_sm75.cuh), gfx11/12 WMMA, FP32 for sm_61; parity vs the step kernel | N0.3 | M | 3-5.5 |
| N0.5 | DSA: indexer (DS4's int8 TC / WMMA / dp4a, re-shaped to 4 x 128, NoPE, LayerNorm q/k), top-2048 to 1M (DS4 topk), dense below 2048 keys; int8 K/V + key store | N0.1 | M | 3-5.5 |
| N0.6 | MQA-256 over picked rows: decode split-K + merge, prefill tiles; from VRAM or a host-tier gather; ubatch > 64 cases in the parity set (#35129) | N0.5 | L | 8-9 |
| N0.7 | MoE: router (sigmoid, score-space bias, top-10 of 512, x 3.16), latent down/up + norm, MXFP4 up/down with relu^2-clamp epilogue (DS4 mx_dot / WMMA re-shaped), grouped over rows, shared expert; IQ3_S / IQ2_M variants (DS4 ds4_iq.cu) | N0.1 | L | 8-9 |
| N0.8 | CPU lane: DS4 ds4_mx_kern.inc tiers for the latent expert shape (no gate, relu^2), AVX1 / AVX2 / AVX-512; IQ rows for Maya-M/S; bit-identical across tiers (DS4's rule) | N0.7 | M | 3-5.5 |
| N0.9 | Dense + residual + head: BF16 / Q8_0 GEMV-GEMM per backend (QFN paths), wide-residual read/write fused with RMSNorm, squared-ReLU dense FFN, FP32 logits into the runtime window | N0.1 | M | 3-5.5 |
| N0.10 | MTP head (DSA + MoE layer, eh_proj, depth-3 chain), its K/V and indexer state; draft head over a likely-vocabulary subset (QFN precedent) | N0.3, N0.5, N0.7 | M | 3-5.5 |
| | **N0 total** | | 3 L + 7 M | **45-85** (likely ~55) |

**N1 - the family on the runtime.** After P4 (Model interface) + P5 (wire 3, shared step); one 1.4.x release.

| # | Job | Depends | Unit | h |
|---|---|---|---|---:|
| N1.1 | `models/nemochonk` Model: bind / prefill / decode (N rows, 1 + d draft), state parts, register | N0.*, P4, P5 | L | 8-9 |
| N1.2 | Placement: layer split over 4 cards and one card, CPU-lane plan per NUMA node, shortcut-MoE overlap (lane experts before the mixer) | N1.1 (P9 for TP later) | M | 3-5.5 |
| N1.3 | Experts::Residency hook-up: VRAM cache, RAM tier, file tier, warm profile, give-way order (D-002) | N1.1 | M | 3-5.5 |
| N1.4 | DSA K/V host tier: index keys VRAM, rows streamed by pick; elastic growth to 1M | N1.1, P3 claims | M | 3-5.5 |
| N1.5 | Server family: Tekken tokenizer (tekken.json / GGUF vocab, tiktoken-style), v15 template (upstream jinja), reasoning effort low/high/max, [TOOL_CALLS]/[ARGS] streaming parser with in-string markers (Basalt #3201's bug), sampling defaults 1.0 / 1.0 / min_p 0.005, `families/mistral5.py` | - (can run beside N0) | M x 2 | 6-11 |
| N1.6 | Vision: Pixtral tower as an external loan (D-012/D-031), serve/nemochonk_vision.py ported (MIT), IMG1 | N1.1, P8 item 2 | M | 3-5.5 |
| N1.7 | Setup: downloads (Maya-L/M/S + vision; ggml-org MXFP4 recognised), fit via `--plan`, per-host defaults (section 6), the mix as a local conversion (Q12), licence notices, price-table entry | N0.2, N1.1 | M | 3-5.5 |
| N1.8 | Card harness rows: G2 KL vs llama.cpp, G3 PERF-3 row, G4 1M smoke + pictures + drafting, GM; the load-based parity test script | N1.1 | S | 1-2 |
| | **N1 total** | | 1 L + 7 M + 1 S | **30-64** (likely ~40) |

**Total 75-150 agent-hours, ~95 likely** (N0 45-85 + N1 30-64). The low end = every review passes first time; the
high end = PLAN-migration's x1.3 rework on the high units. A clean-room path (Q1-b) adds ~10-15 h. Not counted:
- Metal kernels (with metal-unify, Q15: ~2 L + 1 M = 19-25 h);
- TP inside a socket pair (a P9 M);
- the N2 evaluation job (Q2: S, 1-2 h + ~3 h card time).

**Card time.**
- The N2 evaluation: ~3 h (mangonel + mortar).
- The N1 gates: mangonel 3-5 h, mortar 2-3 h, Paul 2-3 h (idle only, P40 only), plus one more round after review
  fixes: ~12-20 h in total.

### Gates and the load-based parity test

- **Per kernel (N0):** parity against the reference at the tiny and slice level. FP32 tolerances for the exact parts;
  bitwise across CPU tiers; greedy-identical drafting vs no drafting (DRAFT-1).
- **G2 (KL) on the full model:** base = llama.cpp at 3ea58b12 (MXFP4 + BF16, CUDA on the T4s; F32 logits saved once).
  Bar = 1.5 x the base-vs-base floor, our usual rule.
  - Prompt lengths 2K / 32K / 120K.
  - llama.cpp verified retrieval only to 128K (64K with MTP, #35028's table). So beyond 128K the check is needle
    retrieval at 250K and 1M (Basalt passed ~100K / 250K / 1,035K).
- **G3:** the PERF-3 row on each host: 1/2/4 conversations, 8K/32K reads, TTFT under load, decode during a 65K read,
  resume, edits.
  - First rows become the family's floors (D-011).
  - Baseline: Maya's maya-nemochonk at the pinned tag on the same cards (it runs on T4 sm_75 and on gfx1201, #1838;
    not on the P40). Nothing may be slower than it beyond noise, except where Maya's single-conversation engine has no
    comparable row.
- **The load-based parity test (NEW-MODEL-CHECKLIST section 1)** on mangonel and mortar, clock-locked:
  - 4 conversations at ~30K / 100K / 250K decoding;
  - a 64K+ read arriving under 3 decoding;
  - a displaced conversation back;
  - a reload with all saved;
  - 10 minutes of tokens a minute and per-card busy %.
  - For a new family the "old engine" is Maya's engine for the mechanics (reads, restore, beside). The model-switch
    decision ("no agent or Hermes default moves before this passes") compares against production Qwen4 on QFN in
    time-to-correct-answer (Ken 11-03 rule), thinking on, 128K cap.
- **Correctness reference.** llama.cpp for logits: merged, MIT, runs on our cards, BF16 + MXFP4 = the release bytes.
  Maya-L's engine as the second opinion.
  - Mistral's vLLM fork cannot run here: Hopper/Blackwell FP8 sparse-MQA kernels, and "not max brrrr" by its own
    card. Its numerics also differ by design (FP8 W8A8 projections).
  - Basalt's published comparison against it (KLD 0.00601, top-1 97.32 %, PPL ratio 1.0053 with MXFP8 projections) is
    context only (Q10).

## 8. Upstream churn: what to take and when

- **Maya.** Seven releases in 12 hours (v1.2.23 05:11Z -> v1.2.29 17:33Z, 12-18). Open speed PRs: #1853 (32K VRAM
  + host-mapped K/V streaming, segment-fused decode graphs), #1854 (prefill TP overlap, sparse WMMA MQA prefill).
  - Pin **v1.2.29 (36a887e3cc)** for reading and for the N2 evaluation now.
  - Re-pin once when N0.3 starts: the newest tag that has stood >= 48 h with no NemoChonk fix after it. Expect ~12-21
    or 12-22, after #1853/#1854 merge or close.
  - Sync once more before the N1 gate.
  - Take exact changes as they are and KL-check inexact ones (the Strata-upstream rule). Never track daily.
- **llama.cpp.** Reference = 3ea58b12 (#35028 + #35052). Read #35025 (GDP replay) for the rollback design, not for
  code. Watch #35129 as a gfx1201 hazard class.
- **Basalt v0.9.0.** The multi-request and quality reference (MIT): read its docs/models/mistral5.md and
  docs/precision/mistral5.md at the tag when N1.1 starts. Its open #3173 (placement-invariant expert arithmetic) is
  the same rule our DS4 lane already keeps.
- **Strata #10138 / PolyStrata #872.** Open PRs. Read them for the sm_61 and gfx1201 tuning ideas: 9070 XT numbers,
  AVX-512 two-row MXFP4. Do not depend on them.

## 9. Flash (422B-A24B): short

- **Shape.** 92 sublayers: 40 GDP, 12 DSA, 36 MoE, 4 dense. Dim 5632; experts 1536 latent x 7168, 512 a layer, top-10.
  Decay lower bound -20; router bias in logit space; no quantization block.
- **Sizes (computed).** Experts 405.9 B params = 215.6 GB MXFP4 (11.7 MB an expert); dense ~16 B params (32 GB
  BF16). Active ~24 B a token: ~4.2 GB of experts + 32 GB BF16 dense (17 GB at Q8_0).
- **Fit.** Only mangonel can hold it: ~243 GB of RAM capacity (D-019) + 58.7 GiB of VRAM against ~248 GB of weights.
  - ESTIMATE: 5-8 tok/s with Q8 dense on 4 T4s + the AVX1 lane at ~50 GB/s.
  - mortar, Paul and the Mac only with SSD streaming.
- **Recommendation: not in 1.4** (Q11). The family code covers it by geometry: the same blocks, larger, plus the
  logit-space bias and the decay floor. Revisit when Maya or ggml-org ship a ~2-bit Flash quant and Ken wants it on
  mangonel.

## 10. Risks

| # | Risk | Guard |
|---|---|---|
| NR1 | Dense BF16 traffic makes Maya-L slow on T4 (estimate 24 tok/s solo) | the Q8_0-dense mix (Q12) measured in G2/G3 first; TP within a pair later |
| NR2 | GDP rollback bugs under MTP (both llama.cpp and PolyStrata shipped one) | N0.3 test: drafts vs no drafts identical at depths 1-3 with forced-wrong drafts and partial accepts |
| NR3 | Long-context correctness past 128K unverified by our reference | needle retrieval at 250K / 1M in G4 (Basalt's method); index-key int8 KL at 120K |
| NR4 | gfx1201 attention bug class (#35129) | ubatch / chunk 32-4096 sweep in the MQA parity tests on HIP |
| NR5 | Maya's API churn during the port | one re-pin, then frozen until the gate (section 8) |
| NR6 | sm_61 build: Maya's kernels assume sm_70 | arch guards + a P40-only dp4a/FP32 kernel set from the start; CUDA 12 CI cell (D-014) |
| NR7 | mortar RAM: Maya-L ~47 GiB while a game runs | D-008 give-back, mortar default by A/B (Q12), experts never pinned |
| NR8 | Licence condition breached by omission (attribution) | if Q1 = accept: a lint that the notice is in README section 1, the engine's `--version`, the UI engine page and the release-note template |
| NR9 | Expert-slot double reservation (Basalt #3196 class) | the ledger's reconcile (MEM-3) catches it; the planner counts sessions once |

## 11. Not done here

No code, no card time, no download beyond a ~25 MB GGUF header read and ~25 KB of one weight slice. Not verified, and
left to the jobs above: the sm_61 build of any kernel (no CUDA 12 on this box); real speed on our cards; Maya-M/S
tensor types beyond their release notes.
