# PLAN-nemochonk - Mistral 5 Nano (NemoChonk-Nano-95B-A7B-Preview) in Saguaro 1.4

Plan only: no engine code, no card time. Base: int-p3d 16db01c3af. Written 2026-12-18 (MST), brief PLAN-nemochonk-plan.md.
Revised 12-18 for D-043 (licence, Ken): the port is built from MIT sources only. Open decisions are in
QUESTIONS-nemochonk.md (Q1..Q15, each with a recommendation).

## 0. Summary

- **What it is.** 95.2B total / 6.7B active MoE. 40 blocks: 32 GDP mixers (gated delta product: 3 Householder updates a
  token), 8 DSA sparse-attention mixers (NoPE, MQA with 1 K/V head of 256, lightning indexer 4x128 picks the top 2048),
  28 latent "shortcut" MoE FFNs (512 MXFP4 experts in a 768 latent, top-10, plus a BF16 shared expert), 4 dense FFNs,
  a 3-stream wide residual, a 262K Tekken vocabulary, Pixtral vision, a 1-layer MTP head (depth 3) and 1M context.
- **Built from MIT sources only (D-043).** llama.cpp 3ea58b12 (+ #35025, #35124) for the model math and the golden
  logits; jesdga95/basalt v0.9.0 for multi-request serving, MTP and the parser; Niko1221/Strata #10138 and
  simplexai-labs/PolyStrata #872 for sm_61 / gfx1201 tuning ideas; the model's own params.json and safetensors; our
  DS4 and QFN engines. Maya's attribution-licensed engine paths are never ported, copied or read (section 2).
- **The numbers that decide the port** (all computed in section 3 from params.json and the release's safetensors
  header):
  - **K/V is cheap.** 1M tokens of int8 K/V + indexer keys = 6.23 GB (5.80 GiB) a conversation. Only 1.25 GB of that,
    the indexer keys, must be on the card. The GDP state is a flat 31.7 MB.
  - **Dense weights dominate decode, not experts.** With the released BF16 projections a token reads 9.3 GB:
    8.4 GB dense + head, 0.94 GB experts. With Q8_0 dense it reads 5.4 GB (-42 %). This matches the public speed
    tables (Maya's release notes and README): the Q8-dense community quants beat the lossless MXFP4 + BF16 GGUF on
    decode on every V100 / RDNA3 row.
  - **The routed MoE does not depend on the mixer.** Its input is read from the residual streams before the mixer
    runs (llama.cpp nemochonk.cpp:232, 244). CPU-lane and RAM experts can therefore run behind the GDP/attention
    mixer.
- **What we reuse (ours).**
  - MXFP4 experts on device (dp4a + WMMA, CUDA + HIP) and on an AVX1..AVX-512 CPU lane: DS4;
  - the DSA lightning indexer and its top-k, including int8 tensor cores on sm_75: DS4;
  - the gated delta-net, its chunked prefill (sm_75 FP16 hi/lo, sm_70+ WMMA, FP32 FMA for pre-Volta and HIP): QFN;
  - hyper-connection residual streams: QFN gr, DS4 HC;
  - BF16 on cards without BF16 tensor cores: QFN gemm.cu.
- **What is new work** (no MIT kernel to lift; designs from llama.cpp / Basalt):
  - the GDP 3-update recurrence and its MTP rollback (an update count, not a token count: llama.cpp #35025);
  - the GDP chunked prefill as DeltaProduct, incl. a HIP WMMA tier QFN does not have (QFN's chunk WMMA is CUDA-only,
    gdn_chunk.cu:247);
  - MQA-256 over 2048 picked rows (decode split-K + prefill tiles);
  - the latent MoE wiring and the squared-ReLU tanh clamp;
  - a gfx1201 tuning pass for GDP / MQA / MoE (PolyStrata #872's numbers as the target);
  - batched multi-conversation decode (Basalt is the MIT reference; Maya's server answers one request at a time,
    Maya serve/models.py:80, 804, MIT);
  - the Tekken tokenizer, the v15 template and the tool parser in the server;
  - the family plug-in on the 1.4 runtime.
- **Where it lands.** Phase N0 is kernels + model math as tested libraries (CPU parity tests, no runtime dependency).
  It can start now beside P3/P4. Phase N1 is the `models/nemochonk` family on the runtime's Model interface after P5
  (wire 3 + shared step). It ships as its own 1.4.x release beside the P7 engine ports. The job list is in section 7.
- **Hours.** 83-161 agent-hours, ~108 likely, from the calibrated units of PLAN-migration. The clean-room build adds
  +8 / +11 / +13 h (low / high / likely) over the first version of this plan: N0.4 grows M -> L and a new M
  (N0.11, gfx1201 tuning) replaces the Maya kernels we would have ported. Card time on top: about 12-20 h.
- **Hosts.**
  - mangonel: all of the MXFP4 + BF16 layout fits on the 4 T4s.
  - mortar: MXFP4 + BF16 or an IQ3_S-class quant with ~85-90 % of the experts on the 9800X3D's AVX-512 lane.
  - Paul: an IQ2_M-class quant at 256K, with a warning beyond.
  - the Mac: only with SSD streaming and Metal kernels that do not exist yet, so after metal-unify (1.5).

## 1. Sources read (pinned; nothing cloned outside scratch/)

| Source | Version read | Licence | Use |
|---|---|---|---|
| ggml-org/llama.cpp | merged #35028 (model, 12-17) + #35052 (MTP, 12-18), at merge 3ea58b12; open #35025 (GDP recurrent replay), #35124 (GDN vector loads); issue #35129 (ROCm FA corrupts after ubatch 64, R9700 gfx1201) | MIT | model math, converter, golden logits, G2 base, evaluation baseline |
| jesdga95/basalt | v0.9.0 (12-18 17:29Z) release notes; PRs #3084 #3090 #3122 (closed: superseded by 0.9.0), #3086 #3173 #3201 (open); issue #3196 (expert-slot leak) | MIT | multi-request decode, MTP chain, tool parser, long-context method |
| Niko1221/Strata | PR #10138 (open, head RubenTorney 2800c85f4; claims sm_61 + sm_75 + HIP), #10173 (HIP, closed, folded into #10138) | MIT | sm_61 / sm_75 kernel ideas |
| simplexai-labs/PolyStrata | PR #872 (open; text only; tuned on an RX 9070 XT 16 GB = mortar's card) | MIT | gfx1201 + AVX-512 lane ideas, mortar's speed target |
| our tree (int-p3d) | src/ds4, engines/qfn | ours | most kernels (section 4) |
| mw00/project-maya, MIT parts only | serve/ (models.py, nemochonk_vision.py), README, release notes v1.2.26-v1.2.29, speed issues #1838 #1844 #1852 | MIT / public facts | facts only, plus serve/nemochonk_vision.py |
| HF | mistralai/NemoChonk-Nano-95B-A7B-Preview (4 safetensors shards, 63.33 GB; header read via range request), ggml-org/...-GGUF (MXFP4 59.90 GB, IQ2_M 37.04 GB, mmproj), peasantsmith/...-Maya-GGUF (community GGUFs; GGUF header read: metadata only) | weights: Mistral 5 Ecosystem Open-Weight | weights as data |

Maya's attribution-licensed engine (src/nemochonk, tests/nemochonk, tools/nemochonk, cmake/nemochonk.cmake) is not a
source of this plan. The first version cited it; every such citation and every "port as-is" item is removed here, and
the scratch clone is deleted.

Verified facts that are not in params.json:
- **The release's "FP8 projections" are BF16 tensors.** 8 attention layers, the shared experts, the dense FFNs, the
  indexer q, and mtp_linear carry F32 power-of-two block-32 `qscale_weight` side tensors (163 MB).
- **The values are not on the FP8 grid.** In a 4-row sample of layers.5.attention.wq, only 780 of 12,288 values
  divided by their scale land on e4m3.
- **Nobody runs FP8 projections from this release.** llama.cpp drops the qscale tensors for BF16 weights
  (conversion/nemochonk.py:108-111). The community MXFP4 + BF16 GGUF keeps them as bytes (its `format_note` metadata).
  The FP8 is a serving choice of Mistral's vLLM fork (dynamic e4m3 activations). Basalt re-rounds the projections to
  MXFP8 to match it.
- **Two GGUF naming schemes.** The peasantsmith community GGUFs keep Mistral's original safetensors names and sublayer
  numbering (`layers.N.attention.wq`, N up to 71). ggml-org and every llama.cpp-derived quant use `blk.N.*` over
  41 blocks (40 + MTP). The bytes are the same. Both maps derive from public sources: the release's own tensor names
  and llama.cpp's conversion/nemochonk.py (Q8).

## 2. Licence

**Code: MIT sources only, no attribution obligation (D-043, Ken 12-18).**
- Every source the port builds from is MIT: llama.cpp, Basalt, Strata, PolyStrata, Maya's MIT root (serve/), and our
  own tree. MIT asks only that the copyright notice travel with copied code: when a kernel is lifted from llama.cpp
  or Basalt (not just read), its file keeps the upstream notice and LICENSES.md gets a line, as for our existing
  llama.cpp-derived MMQ tables. No README / UI / release-note attribution is required.
- Not used: Maya's NemoChonk engine (Project Maya Attribution License 1.0, which counts "a port or translation" as a
  derived work). Per D-043 our agents never port, copy, or read it as a reference. Every job brief in section 7 names
  its MIT source and carries that rule.
- Maya's public speed reports, release notes and README numbers are cited as facts only.
- The v15 chat template is Mistral's (in the release / the GGUF), under Mistral's terms, like the weights.

**Model weights (ref/LICENSE-mistral5.md, "modified MIT").**
- **Permits:** use, copy, modify, distribute, sublicense, sell, fine-tune and make derivatives. Condition 1: keep the
  notice ("Attribution notice: 2026 - Mistral" + the permission text) with every copy.
- **Condition 2:** a licensee that *operates a Model-as-a-Service business*, or has more than $1B in revenue, needs a
  commercial licence before ANY use. "MaaS" = third parties get meaningful control of inputs or parameters through an
  API. Not covered: end-user products with the model embedded in specific features, and pure relays.
- **For us.** Ken's hosts serve Ken's agents, Hermes and Ken's peers. Paul's box serves Paul. None of that is a MaaS
  business, so no commercial licence is needed.
  - Setup must install LICENSE.mistral5 next to the model (like LICENSE.hy4-flash). It must show a short notice at
    download: "a MaaS business or a >$1B organisation needs Mistral's commercial licence". Our users who serve it as
    a business are bound by it, not us.
  - The GGUFs carry the full text in `general.license.text`. The release card adds "must not infringe third-party
    rights".
- **Community GGUFs as data.** The peasantsmith "Maya-L / Maya-M / Maya-S" GGUFs on HF are quants of Mistral's
  weights: their `general.license` is mistral-5-ecosystem-open-weight-license and the repo's LICENSE.md is Mistral's.
  They are standard GGUF tensor types (MXFP4, BF16, IQ3_S, IQ2_M, Q8_0) with no engine code in them, so reading them
  is use of Mistral's weights under Mistral's terms. **Decision: keep them only as "community GGUFs on HF"** that
  setup can import, under neutral layout names (section 3). Our own quant (the MXFP4 + Q8_0-dense mix) is made by our
  tools from the release itself (ggml-org's MXFP4 GGUF or the safetensors), never from a community file. Redistributing
  quants is allowed with the notice; 1.4 publishes none.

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

**Layouts** (neutral names used in the rest of the plan; where each comes from):

| Layout | What | Where from |
|---|---|---|
| **MXFP4+BF16** | the release bytes: MXFP4 experts, BF16 everything else | ggml-org MXFP4 GGUF (59.90 GB); community "Maya-L" (60.0 GB) imports too |
| **mix** (ours) | MXFP4 experts byte-copied, dense + head + embedding as Q8_0 | made by setup from ggml-org's MXFP4 GGUF (requantize BF16 -> Q8_0, minutes), or from the safetensors through llama.cpp's converter |
| **IQ3_S+Q8** | IQ3_S experts, Q8_0 dense | community "Maya-M" (45.9 GB, KL 0.0197 per its notes); or our requantize from MXFP4+BF16 with an imatrix (Q8) |
| **IQ2_M** | IQ2_M-class experts, Q8_0-class dense | ggml-org IQ2_M (37.04 GB); community "Maya-S" (38.6 GB, KL 0.0444 per its notes) |

**Decode traffic a token** (weights read once per step, one conversation):

| Layout | Experts | Dense + head | Total | vs MXFP4+BF16 |
|---|---:|---:|---:|---:|
| MXFP4+BF16 | 0.94 GB | 6.78 + 1.61 = 8.39 GB | **9.32 GB** | 1.00 |
| mix (Q11) | 0.94 GB | 3.60 + 0.86 = 4.46 GB | **5.39 GB** | 0.58 |
| IQ3_S+Q8 | 0.76 GB | 4.46 GB | 5.22 GB | 0.56 |
| IQ2_M (Q8 dense) | 0.60 GB | 4.46 GB | 5.05 GB | 0.54 |

- **What follows.** At 2-4 conversations the dense part is shared by the rows, so the experts' share grows.
- **The draft chain.** Each MTP draft reads the 1.61 GB head again. A draft head over the likely vocabulary
  (NEW-MODEL-CHECKLIST 5) cuts a draft from ~1.8 GB to ~0.3 GB.

**State a conversation.**

| Part | Bytes / token | 1,048,576 tokens | Tier |
|---|---:|---:|---|
| Main K/V, 8 trunk + 1 MTP layer, int8 (K 256 + V 256 + scales) | 9 x 528 = 4,752 | 4.98 GB | host allowed: decode gathers only the 2048 picked rows a layer (8.6 MB a token over PCIe) |
| Indexer keys, 9 layers x (128 int8 + scale) | 9 x 132 = 1,188 | 1.25 GB | VRAM: every decode step scores all of them |
| **Total int8** | **5,940** | **6.23 GB (5.80 GiB)** | |
| Same at F16 | 11,520 | 12.08 GB | not used: our int8 rule |
| GDP recurrent state, 32 x 24 x 128 x 64 FP32 | fixed | 25.2 MB | + conv history 32 x 3 x 16,896 x 4 B = 6.5 MB; total **31.7 MB** |
| MTP verify windows (depth 3) | fixed | ~4 x 31.7 MB while drafting | Basalt #3084 rebuilds the conv rows instead of keeping copies |

- **No RoPE to stretch.** NoPE attention + a recurrent mixer means 1M is native (trained 1,048,576). There is no
  YaRN switch as on QFN.
- **Prompt reads.** Weight FLOPs dominate: 2 x 6.7e9 x 1M ≈ 1.3e16 FLOP for a 1M read. The indexer adds
  n^2/2 x 4 heads x 128 MAC a layer, ≈ 4.5e15 FLOP over the 8 layers at 1M. ESTIMATE: a 100K read ~15-25 s on
  4 T4s, a 1M read a few minutes.

## 4. Layer by layer: the MIT source, our closest code, what is new

"Build from" names where the design or code comes from. "Ours" = a kernel in our tree re-shaped; "llama.cpp" /
"Basalt" = the MIT reference for the math (read, and lifted with its notice where code is copied); "new" = written
here, with its job in section 7.

| Component | Build from (MIT) | Closest Saguaro code | New / to do | Job |
|---|---|---|---|---|
| GGUF load, hparams, tensor views | llama.cpp conversion/nemochonk.py (blk.N names), the release's safetensors names (original map) | ARCH 11 `GgufSource` + sidecar index (IK2/Ling precedent); engines/qfn/src/artifact/gguf_reader.cpp | two name maps; `describe()` -> ModelSpec | N0.2 |
| Embedding | llama.cpp | QFN embeddings | keep it in host RAM (a lookup; saves 1.5 GiB of VRAM) | N0.9 |
| Wide residual (3 streams): read = sigmoid-weighted sum + RMSNorm; write = diag retention + 2 sigmoid x update | llama.cpp nemochonk.cpp build_trunk read/write lambdas; the converter folds the sigmoids (nemochonk.py:151-159) | QFN hyper-connection gr (engines/qfn/include/strata/kernels/gr.hpp: hc = 4, data-dependent; ours is the static special case); DS4 HC (src/ds4/ds4_kernels.cuh:73) | fold the constants at load; fuse read+RMSNorm(+q8 quant of the output, QFN's QFUSE idea) | N0.9 |
| GDP mixer: q/k/v projections, causal conv 4 over d + 3(d+v) = 16,896 channels, L2-norm q (x 1/sqrt 128) and k, decay exp(A x softplus(dt + bias)) once a token, 3 sequential rank-1 delta updates (beta = sigmoid per step), out = S q | llama.cpp gated delta net at 3ea58b12 + #35025 (replay counts updates); llama.cpp's k/v reorder by update (nemochonk.py:94-97, 123-126) | QFN GDN: engines/qfn/include/strata/kernels/gdn.hpp (state layout (S, H_v, S), one thread a column, no barrier), src/kernels/cuda/gdn.cu, fused_gdn.cu, gdn_conv_fuse.cu | NEW step kernel: K = 128, V = 64 (non-square); 3 updates a token, decay once; rows dimension | N0.3 |
| GDP prefill (chunked WY) | the DeltaProduct WY form (llama.cpp's chunked GDN as the numeric reference) | QFN src/prefill/gdn_chunk.cu tiers: sm_75 FP16 hi/lo (gdn_chunk_sm75.cuh), sm_70+ WMMA (CUDA only, :247), FP32 FMA scan for pre-Volta and HIP (tests/prefill/gdn_chunk_arch_gate_test.cpp:43-49); tests/hip/gdn_chunked.cpp | NEW: a chunk of T tokens = 3T rank-1 updates with decay only at token boundaries; NEW HIP WMMA tier (gfx11/12) | N0.4 |
| Mamba-2 output gate (gated RMSNorm with wo_gate) + wo | llama.cpp | QFN GDN output norm (gated) | group size 64 | N0.3 |
| DSA lightning indexer: LayerNorm(x) -> q_b (4x128), LayerNorm k (128), weights_proj / sqrt(512), score = sum_h w_h relu(q_h . k); dense below 2048 keys | llama.cpp nemochonk.cpp:333-349 | **DS4 indexer**: src/ds4/ds4_kernels.cuh:219-224 (relu(q.k) w scores, int8 tensor cores; `DS4_INDEX_TC_SM75` on 7.5), :713 (key LayerNorm), top-k :236-245 (segments to 1M) | re-shape to NoPE, K = 128, 4 heads; int8 keys per our K/V rule | N0.5 |
| Sparse MQA: 16 query heads x 256 over 1 K/V head, top-2048 rows, scale 1/16 | llama.cpp's sparse-attention path (math + parity); Basalt for the batched decode shape | DS4 MLA attention (different shape); QFN qsa_decode_attn.cu / qsa_prompt_attn.cu (Qwen sparse attention, picks by block) | NEW kernel: gather-by-index from int8 K/V (VRAM window or host tier), split-K + merge; one K/V head = a 16-row Q tile per K row (tensor-core friendly); prefill tiles | N0.6 |
| Router: sigmoid scores + per-expert bias in score space for the pick, normalised sigmoid weights x 3.16, top-10 of 512 | llama.cpp | DS4 router (`DS4_ROUTER_T/RW`), QFN native_router(_pick) | bias space "score" (Nano) vs "logit" (Flash) | N0.7 |
| Latent MoE: shortcut stream -> pre-norm -> down 3072->768 -> experts (768->4096 relu^2 clamp ->768) -> routed RMSNorm -> up 768->3072; + shared expert on the mixer output | llama.cpp nemochonk.cpp (graph), llama.cpp MXFP4 table | **DS4 MXFP4**: src/ds4/ds4_gguf.cu mx_dot :465 (dp4a, llama.cpp's MXFP4 table), WMMA F16 prefill :1005 (CUDA) and :1105 (HIP gfx11/12), RDNA4 FP8 prefill :1355; QFN moe_mmq_tab.cuh (llama.cpp MMQ incl. MXFP4, :588) | no gate matrix (up + down only), latent input; squared ReLU with the tanh clamp (scale 16) fused into up; the shortcut lets routed experts start before the mixer | N0.7 |
| Experts beyond VRAM | PolyStrata #872 (AVX-512 two-row MXFP4, lane before the mixer); Basalt (overlap) | **DS4 CPU lane**: src/ds4/ds4_mx_kern.inc (one body for every x86 tier, bit-identical across tiers), ds4_gguf_cpu.cpp:138-140 (the AVX1 tier mangonel needs), :2027-2065 (take / RAM copies); QFN expert_source.cpp (direct I/O file tier) | latent shape; overlap with the mixer | N0.8 |
| Squared-ReLU dense FFN (4) | llama.cpp | QFN dense GEMV/GEMM | relu^2 clamp epilogue | N0.9 |
| Head (fp32 logits, 262K) | - | runtime LogitsWindow (ARCH 3.1), QFN sampler | 262K x 3072; the sampler is runtime-owned | N0.9 |
| MTP (1 layer, depth 3) | llama.cpp #35052 (head math), #35025 (rollback counts updates; PolyStrata hit the same bug, comment on #35025); Basalt v0.9.0 + #3084 (chain, conv-row rebuild) | QFN mtp.cpp / verify.cpp (drafting with recurrent-state rollback), DRAFT-1 exact verify | e+h norms, eh_proj on concat(emb, h), its own DSA K/V + indexer; drafting policy = runtime spec/ | N0.10 |
| Vision (Pixtral 30 layers, patch 14, merge 2, max 1540 px) | Maya serve/nemochonk_vision.py (MIT, serve/); llama.cpp mmproj (Pixtral) | external vision process (D-012 loan; DS4/Hy4/MM3 towers) | IMG1 ABI (P8) | N1.6 |
| Protocol, conversations, sampler, threads | - | the 1.4 runtime (conv/, sched/, sample/, serve/) | nothing | - |
| Tokenizer, template, tool parser | Basalt (parser incl. #3201's in-string marker bug), llama.cpp (Tekken vocab from the GGUF); Mistral's v15 template | serve/ families | `families/mistral5.py` | N1.5 |

**Multi-conversation.**
- Maya's server pins `parallel=1` ("answers one request at a time for now", serve/models.py:80, 804; MIT). So the
  public Maya numbers are single-conversation.
- The 1.4 shared step (SCHED-1) needs `decode()` over any number of rows. So every kernel above gets a rows dimension:
  GDP step over (row, head), the indexer and MQA with per-row K/V views, grouped MoE over all rows' picks.
- Basalt 0.9.0 is the MIT reference that does this (64 requests, drafts in one chain).

## 5. Our hardware: how each piece runs

None of our four GPUs has an FP4 matrix format. Only gfx1201 has FP8 matrix instructions. MXFP4's E2M1 codes doubled
are exact int8 values (0, +-1, 2, 3, 4, 6, 8, 12) and its E8M0 scale is a power of two. So every backend can run the
experts exactly in the WEIGHTS on an int8 or FP16 path. The activations are quantised to q8 per 32-block, as llama.cpp
and DS4 do (E1, gate G2).

| Piece | P40 sm_61 (no TC, dp4a, FP16 1/64 rate) | T4 sm_75 (FP16 + INT8 TC, no BF16/FP8) | 9070 XT gfx1201 (WMMA f16/bf16/iu8/fp8, wave32) | M2 Max Metal (simdgroup f16/f32) |
|---|---|---|---|---|
| MXFP4 expert decode (GEMV, memory-bound) | E2M1 -> int8 LUT + `__dp4a` vs q8 activations: DS4 mx_dot (ds4_gguf.cu:465) | same dp4a path (exists) | `v_dot4` via the same HIP source (DS4 mx_dot on HIP) | NEW: dequant -> half dot in SIMD (llama.cpp Metal MXFP4 as reference) |
| MXFP4 expert prefill (grouped GEMM) | dp4a tiles (llama.cpp DP4A MMQ for MXFP4; QFN dp4a_mmq.cu) | INT8 IMMA tiles, E2M1 x 2 exact (QFN MMQ table, moe_mmq_tab.cuh) - INT8 is 2x FP16 peak on T4; or FP16 WMMA (DS4 :1005): pick by A/B | iu8 WMMA, or FP16 WMMA (DS4 :1105), or FP8 WMMA (E2M1 is exact in e4m3: DS4 :1355, opt-in); tuned in N0.11 | NEW: dequant to half tiles + simdgroup_matrix |
| BF16 dense (MXFP4+BF16) | widen to FP32 by a shift (exact): QFN gemm.cu:1004 bf16_to_f32 + SGEMM; GEMV reads BF16 directly | prefill BF16 -> FP16 TC (exact in FP16's range, clamp outside: QFN gemm.cu:980-1000); decode BF16 GEMV | native BF16 WMMA | convert at load to FP16 (exact in range) |
| Q8_0 dense (mix, IQ layouts) | dp4a | dp4a GEMV, IMMA GEMM (QFN) | iu8 | int8 -> half |
| FP8 inputs (an FP8 checkpoint only; not the release) | LUT e4m3 -> FP32 | LUT e4m3 -> FP16 (e4m3 is a subset of FP16; the UE8M0 scale is exact) + FP16 TC | native FP8 WMMA | LUT -> half. **Recommendation: no FP8 input in 1.4** (Q6) |
| Indexer scores (n keys x 4 heads x 128) | dp4a over int8 keys | INT8 TC (`DS4_INDEX_TC_SM75`) | iu8 WMMA (DS4's gfx11 int8 path) | NEW |
| MQA-256 over 2048 picked rows | FP32 | FP16 TC on int8-dequantised K/V tiles | WMMA; test ubatch > 64 explicitly: llama.cpp #35129 (FA corrupts reasoning after ubatch 64 on gfx1201) | NEW |
| GDP decode step (FP32 state) | FP32 (no TC needed: 24 heads x 8K state, latency-bound) | FP32, QFN GDN thread-per-column layout | FP32 | FP32 |
| GDP prefill (chunked WY) | FP32 FMA scan (QFN's pre-Volta tier) | FP16 hi/lo mma (QFN gdn_chunk_sm75.cuh) | NEW WMMA tier (QFN's HIP path is the FMA scan only) | NEW |
| CPU lane (experts in RAM) | Paul: Ryzen 5 3600 AVX2 (DS4 tier `avx2`) | mangonel: E5-2660 v2 AVX1 (DS4 tier `avx1`, MXK_128, ds4_gguf_cpu.cpp:138-140) | mortar: 9800X3D AVX-512 VNNI (DS4 tier; PolyStrata #872's two-row MXFP4 idea) | NEON tier NEW (unified memory: no lane needed until RAM > budget) |
| Build | CUDA 12.x only (D-014). Every WMMA/MMA user behind an arch guard, as QFN's gdn_chunk.cu:253 does; a P40-only dp4a/FP32 set (Strata #10138 claims sm_61 and is the idea source). Not verified here: this box has no CUDA 12 | CUDA 13.x | ROCm, wave32 WMMA for gfx11/12 | Metal after metal-unify (Ken 12-18) |

**Expert streaming from RAM.** The DS4 machinery maps onto ARCH 18 / experts::Residency:
- the VRAM cache with take / give-back;
- the RAM tier computed by the CPU lane in place (CPU-lane experts need no pinning, so ROCm's half-RAM TTM pin limit
  only bounds the staging ring on mortar);
- the direct-I/O file tier (QFN expert_source.cpp);
- a usage profile to warm the cache (our expert-profile.bin).

NemoChonk-specific: the routed MoE input (shortcut) is ready before the mixer.
- The step therefore launches the CPU-lane experts first and the GDP/attention mixer on the card meanwhile. PolyStrata
  #872 and Basalt both do this.
- The expected effect: the RAM-experts cost hides behind ~0.5 ms of GDP mixer per layer on a T4 (123 MB BF16 at
  ~250 GB/s). On mortar it hides behind the dense part, which is the larger.

**Multi-card split (mangonel 4 x T4, 2 + 2 across sockets).**
- Start with a 4-way layer split, QFN-style: stages across sockets, chunks pipelined card to card for reads, decode
  rows pipelined. ~10 blocks a card.
- Per-card VRAM at MXFP4+BF16: ~1.6 GiB dense + ~11 GiB experts + K/V share.
- TP = 2 inside a socket pair (P9 `exec::choose`) is the second step, measured. Public fact: a TP all-reduce that
  polls P2P flags wedged on a board with false P2P (Maya issue #1852). On mangonel, P2P works within a pair (NCCL
  PHB, measured +1 % = noise). So the plan's PeerComm / HostBounceComm choice applies.
- EP across the 4 cards (Qwen4-EP precedent) is a later option, if the expert share is the bottleneck. At 2-4
  conversations it is not: dense dominates (section 3).

## 6. Fit per host at 1M context

Capacity per D-019: host RAM = MemTotal - max(4 GiB, 10 %) - ram_cap. The usable VRAM per card subtracts ~0.9 GiB
(CUDA/HIP context, logits window, 4K read scratch). Sizes in GiB.

- MXFP4+BF16 = 55.84 GiB: experts 44.63 + MTP experts 1.59 + dense 6.31 + head 1.50 + embedding 1.50 + MTP dense 0.15.
- mix = ~51.3 GiB: dense, head and embedding as Q8_0 (3.35 + 0.80 + 0.80 GiB).
- IQ3_S+Q8 = 42.7 GiB (community file); IQ2_M = 34.5 GiB (ggml-org) / 35.95 GiB (community).

| Host | Layout (recommendation) | VRAM use | RAM use | 1M context, 1 conversation | Notes |
|---|---|---|---|---|---|
| **mangonel** 4 x T4 (62.3 GiB usable 58.7), 251 GiB RAM, AVX1 | **mix** (if G2/G3 pass, Q11), else MXFP4+BF16 | mix: dense 4.3 + all 46.2 experts = 50.5; MXFP4+BF16: 54.2 (all experts on cards) | embedding (MXFP4+BF16) + host K/V + saves | mix: 8.2 GiB left = one 1M conversation fully on cards, or ~6 conversations' 1M indexer keys with their K/V rows in RAM; MXFP4+BF16: 4.5 GiB left = 3 conversations' 1M indexer keys, rows in RAM | no expert ever leaves VRAM at 1-2 conversations; at 4 x 1M on MXFP4+BF16 ~150 MiB of experts give way (D-002 order) |
| **mortar** 9070 XT 16 GiB (~14.3 usable, desktop on the iGPU), 96 GiB RAM, AVX-512 | **mix or IQ3_S+Q8** by A/B (Q11); MXFP4+BF16 offered | dense 4.3 (Q8) / 8.0 (BF16) + 1.16 indexer keys at 1M + experts 8.8 / 5.2 GiB (2,830 / 1,660 of 14,848 slots, 19 % / 11 %) | mix ~43, MXFP4+BF16 ~47, IQ3_S+Q8 ~34 GiB (experts + host K/V 4.6 at 1M) | yes; RAM leaves 40-55 GiB for the desktop; a game wins per D-008 (give back everything, pause) | PolyStrata #872 on the same card: 53.5 tok/s decode, 830 tok/s read at 116K, 2,273 experts in VRAM; never pin experts |
| **Paul** P40 24 GB (~20.8 usable), ~31 GiB RAM (~18 GiB ours by his rules), AVX2; GTX 1080 never | **IQ2_M at <= 256K** | dense 4.3 + 0.29 indexer keys (256K) + experts ~16 of ~30 GiB (~52 %) | ~16-17 GiB at 256K; ~20-21 GiB at 1M | 1M is over our 18 GiB share but within D-019 capacity (~27): load, warn, red bar (Ken 12-16) | IQ3_S+Q8 (42.7) physically fits (VRAM 20.8 + RAM ~27) with heavy page cache: warn. MXFP4+BF16 (55.8 > ~47.8): SSD streaming only, warn. Not Paul's production default (his Qwen4 stays) |
| **the Mac** M2 Max 32 GiB unified (capacity 24.5) | IQ2_M | unified: ~24.5 GiB of 34.5 resident | the rest (~10 GiB of experts) from SSD | technically yes; ESTIMATE 5-10 tok/s | needs Metal kernels; llama.cpp Metal runs Nano at 25-28 tok/s on an M3 Max 128 GB (#35028, #35025). Schedule with metal-unify (Q14) |

**Speed estimates.** Estimates from section 3's traffic and the cards' bandwidth, NOT measurements. To be replaced by
the N1 G3 rows.
- **mangonel** (4-way layer split, ~250 GB/s effective a T4, ~5 ms launch + hop overhead a token):
  - MXFP4+BF16 ~24 tok/s plain, ~34 with MTP (public MTP gains: 1.4x on V100 in Maya's README, 64.7 -> 91.2; Basalt
    204 -> 283);
  - mix ~37 plain / ~52 MTP;
  - two conversations ~1.7-1.8x the solo aggregate (dense shared by the rows).
  - Today's QFN Q4 solo on mangonel is ~34 tok/s.
- **mortar:** ~45-55 plain (PolyStrata's 53.5 anchors it), ~60-70 MTP.
- **Paul:** IQ2_M ~20-30 plain.
- **The Mac:** <= 10.

## 7. Where it lands in 1.4

A family plug-in (ARCH 3) under `models/nemochonk/`. Its kernels are compile-definition variants in the one CUDA/HIP
source tree (ARCH 0). They are libraries with their own tests from the first commit, never written into a `main()`.
"QFN is the reference" applies at each step: every brief quotes the QFN (or DS4) code it ports from, names its MIT
outside source (llama.cpp / Basalt / Strata / PolyStrata) and says where neither has an answer. **Every brief carries
D-043: Maya's attribution-licensed paths are not read, copied or ported.**

**ModelSpec** (`describe()`):
- `caps`: read_beside, keep_read, layer_pause, images (via the external tower), kv_host_tier = true;
  parallel = {layer_split, cpu_lane}, tp later (P9); drafts = {mtp}; turbo = {} (Q13);
- `state`:
  - `kv` (tiers vram|host, 4,752 B/cell over the 9 attention layers);
  - `index_keys` (vram, 1,188 B/cell);
  - `gdp` (fixed 31.7 MB, vram|host for parking);
  - `mtp_windows` (fixed, while drafting);
- `experts`: 28 + 1 groups of 512 x 3.342 MB (MXFP4) or the IQ sizes;
- `det` = E1; `answer_reserve` 32,768 (our default for thinking models).

### Jobs

Units from PLAN-migration's calibration: S = 1-2 h, M = 3-5.5 h, L = 8-9 h, actual agent wall hours incl. own builds
and CPU tests. The high end is x1.3 rework. Card time is separate. "New" marks work that the first plan version
covered with a Maya kernel.

**N0 - kernels and model math as libraries.** No runtime dependency, CPU-only tests + the fake. Can start now, beside
P3/P4, on free agent slots.

| # | Job | Build from | Depends | Unit | h |
|---|---|---|---|---|---:|
| N0.1 | Reference + fixtures: our own tiny-GGUF writer for both name maps; golden logits / intermediates from llama.cpp 3ea58b12 on the tiny model and on real-weight slices (layers 0-6: GDP, dense, the first DSA + MoE) | llama.cpp (MIT), our gguf tools | - | M | 3-5.5 |
| N0.2 | Loader + `describe()` + `--describe` JSON: both GGUF name maps, MXFP4 / BF16 / Q8_0 / IQ3_S / IQ2_M, sidecar expert index; numbers equal section 3/6 (a test) | QFN gguf_reader; llama.cpp nemochonk.py names; release names | N0.1; P8 item 3 if landed | M | 3-5.5 |
| N0.3 | GDP: conv4 + 3-update step + gated norm, rows dimension, FP32 state in QFN's (S, H_v, S) layout; MTP rollback by update count; CUDA/HIP one source | QFN gdn.hpp / gdn.cu; llama.cpp + #35025 | N0.1 | L | 8-9 |
| N0.4 | GDP chunked WY prefill as DeltaProduct (3T updates, decay at token boundaries): sm_75 FP16 hi/lo (from gdn_chunk_sm75.cuh), sm_70+ WMMA (CUDA), **NEW HIP WMMA tier for gfx11/12**, FP32 FMA for sm_61; parity vs the step kernel | QFN gdn_chunk.cu tiers; llama.cpp chunked GDN numerics | N0.3 | **L** (was M) | 8-9 |
| N0.5 | DSA: indexer (DS4's int8 TC / WMMA / dp4a, re-shaped to 4 x 128, NoPE, LayerNorm q/k), top-2048 to 1M (DS4 topk), dense below 2048 keys; int8 K/V + key store | DS4 ds4_kernels.cuh; llama.cpp nemochonk.cpp:333-349 | N0.1 | M | 3-5.5 |
| N0.6 | MQA-256 over picked rows (new kernel): decode split-K + merge, prefill tiles; from VRAM or a host-tier gather; ubatch > 64 cases in the parity set (#35129) | llama.cpp sparse attention (math); Basalt (batched shape) | N0.5 | L | 8-9 |
| N0.7 | MoE: router (sigmoid, score-space bias, top-10 of 512, x 3.16), latent down/up + norm, MXFP4 up/down with relu^2-clamp epilogue, grouped over rows, shared expert; IQ3_S / IQ2_M variants | DS4 mx_dot / WMMA re-shaped, DS4 ds4_iq.cu; llama.cpp | N0.1 | L | 8-9 |
| N0.8 | CPU lane: DS4 ds4_mx_kern.inc tiers for the latent expert shape (no gate, relu^2), AVX1 / AVX2 / AVX-512; IQ rows; bit-identical across tiers (DS4's rule) | DS4; PolyStrata #872 (AVX-512 two-row) | N0.7 | M | 3-5.5 |
| N0.9 | Dense + residual + head: BF16 / Q8_0 GEMV-GEMM per backend (QFN paths), wide-residual read/write fused with RMSNorm, squared-ReLU dense FFN, FP32 logits into the runtime window | QFN gemm.cu, gr.hpp; llama.cpp | N0.1 | M | 3-5.5 |
| N0.10 | MTP head (DSA + MoE layer, eh_proj, depth-3 chain), its K/V and indexer state; draft head over a likely-vocabulary subset (QFN precedent) | llama.cpp #35052; QFN mtp.cpp; Basalt #3084 | N0.3, N0.5, N0.7 | M | 3-5.5 |
| N0.11 | **NEW: gfx1201 tuning pass** for GDP chunk / MQA-256 / grouped MXFP4 MoE (tile shapes, wave32, LDS), off-card first, then one short card batch on mortar; target PolyStrata #872's rows | PolyStrata #872 numbers + ideas; DS4 HIP WMMA :1105 | N0.4, N0.6, N0.7 | **M** (new) | 3-5.5 |
| | **N0 total** | | | 4 L + 7 M | **53-97** (likely ~68) |

**N1 - the family on the runtime.** After P4 (Model interface) + P5 (wire 3, shared step); one 1.4.x release.

| # | Job | Build from | Depends | Unit | h |
|---|---|---|---|---|---:|
| N1.1 | `models/nemochonk` Model: bind / prefill / decode (N rows, 1 + d draft), state parts, register | ARCH 3; Basalt (multi-request shape) | N0.*, P4, P5 | L | 8-9 |
| N1.2 | Placement: layer split over 4 cards and one card, CPU-lane plan per NUMA node, shortcut-MoE overlap (lane experts before the mixer) | QFN layer split; PolyStrata / Basalt overlap | N1.1 (P9 for TP later) | M | 3-5.5 |
| N1.3 | Experts::Residency hook-up: VRAM cache, RAM tier, file tier, warm profile, give-way order (D-002) | DS4, QFN expert_source.cpp | N1.1 | M | 3-5.5 |
| N1.4 | DSA K/V host tier: index keys VRAM, rows streamed by pick; elastic growth to 1M | ours (section 3 arithmetic) | N1.1, P3 claims | M | 3-5.5 |
| N1.5 | Server family: Tekken tokenizer (tekken.json / GGUF vocab, tiktoken-style), v15 template (Mistral's jinja), reasoning effort low/high/max, [TOOL_CALLS]/[ARGS] streaming parser with in-string markers (Basalt #3201's bug), sampling defaults 1.0 / 1.0 / min_p 0.005, `families/mistral5.py` | Basalt, llama.cpp (MIT); the model card | - (can run beside N0) | M x 2 | 6-11 |
| N1.6 | Vision: Pixtral tower as an external loan (D-012/D-031), Maya serve/nemochonk_vision.py ported (MIT, serve/), IMG1 | Maya serve/ (MIT), llama.cpp mmproj | N1.1, P8 item 2 | M | 3-5.5 |
| N1.7 | Setup: downloads (ggml-org MXFP4 / IQ2_M + mmproj as the primary files; community GGUFs importable), fit via `--plan`, per-host defaults (section 6), the mix as a local requantize from ggml-org's MXFP4 GGUF (Q11), licence notices, price-table entry | our setup; llama.cpp quantize types | N0.2, N1.1 | M | 3-5.5 |
| N1.8 | Card harness rows: G2 KL vs llama.cpp, G3 PERF-3 row, G4 1M smoke + pictures + drafting, GM; the load-based parity test script | our harness | N1.1 | S | 1-2 |
| | **N1 total** | | | 1 L + 7 M + 1 S | **30-64** (likely ~40) |

(N1.5 counts as two M, so the M count in the N1 total includes it twice.)

**Total 83-161 agent-hours, ~108 likely** (N0 53-97 + N1 30-64). Versus the first version (75-150, ~95):
+8 low / +11 high / +13 likely, all from the clean-room build (N0.4 M -> L, N0.11 new). The low end = every review
passes first time; the high end = PLAN-migration's x1.3 rework on the high units. Not counted:
- Metal kernels (with metal-unify, Q14: ~2 L + 1 M = 19-25 h);
- TP inside a socket pair (a P9 M);
- a safetensors -> GGUF path of our own (not needed: llama.cpp's converter and ggml-org's GGUF cover it; Q8);
- the N2 evaluation job (Q1: S, 1-2 h + ~3 h card time).

**Card time.**
- The N2 evaluation: ~3 h (mangonel + mortar).
- N0.11: ~1 h on mortar.
- The N1 gates: mangonel 3-5 h, mortar 2-3 h, Paul 2-3 h (idle only, P40 only), plus one more round after review
  fixes: ~12-20 h in total.

### Gates and the load-based parity test

- **Per kernel (N0):** parity against llama.cpp at the tiny and slice level. FP32 tolerances for the exact parts;
  bitwise across CPU tiers; greedy-identical drafting vs no drafting (DRAFT-1).
- **G2 (KL) on the full model:** base = llama.cpp at 3ea58b12 (MXFP4 + BF16, CUDA on the T4s; F32 logits saved once).
  Bar = 1.5 x the base-vs-base floor, our usual rule.
  - Prompt lengths 2K / 32K / 120K.
  - llama.cpp verified retrieval only to 128K (64K with MTP, #35028's table). So beyond 128K the check is needle
    retrieval at 250K and 1M (Basalt's method; Basalt passed ~100K / 250K / 1,035K).
- **G3:** the PERF-3 row on each host: 1/2/4 conversations, 8K/32K reads, TTFT under load, decode during a 65K read,
  resume, edits.
  - First rows become the family's floors (D-011).
  - Baseline: llama.cpp at the pinned commit on the same cards (CUDA on the T4s and the P40 with CUDA 12, HIP on
    mortar minding #35129). Nothing may be slower than it beyond noise. Basalt is a second baseline where it builds
    (sm_75 not verified, no HIP). Public single-conversation numbers (PolyStrata #872 on mortar's card, Maya's issue
    reports) are targets, not gates.
- **The load-based parity test (NEW-MODEL-CHECKLIST section 1)** on mangonel and mortar, clock-locked:
  - 4 conversations at ~30K / 100K / 250K decoding;
  - a 64K+ read arriving under 3 decoding;
  - a displaced conversation back;
  - a reload with all saved;
  - 10 minutes of tokens a minute and per-card busy %.
  - For a new family the "old engine" for the mechanics (reads, restore, beside) is llama.cpp (llama-server with
    --parallel). The model-switch decision ("no agent or Hermes default moves before this passes") compares against
    production Qwen4 on QFN in time-to-correct-answer (Ken 11-03 rule), thinking on, 128K cap.
- **Correctness reference.** llama.cpp for logits: merged, MIT, runs on our cards, BF16 + MXFP4 = the release bytes.
  - Mistral's vLLM fork cannot run here: Hopper/Blackwell FP8 sparse-MQA kernels, and "not max brrrr" by its own
    card. Its numerics also differ by design (FP8 W8A8 projections).
  - Basalt's published comparison against it (KLD 0.00601, top-1 97.32 %, PPL ratio 1.0053 with MXFP8 projections) is
    context only (Q9).

## 8. Upstream churn: what to take and when

- **llama.cpp.** Reference = 3ea58b12 (#35028 + #35052). Read #35025 (GDP replay) for the rollback design. Watch
  #35124 (GDN vector loads) for ideas and #35129 as a gfx1201 hazard class. Re-pin once before the G2 gate to the
  newest commit with no NemoChonk fix in the 48 h after it; the G2 base and the golden fixtures move together.
- **Basalt v0.9.0.** The multi-request and quality reference (MIT): read its docs/models/mistral5.md and
  docs/precision/mistral5.md at the tag when N1.1 starts. Its open #3173 (placement-invariant expert arithmetic) is
  the same rule our DS4 lane already keeps. #3196 (expert-slot leak) is a class to test for (NR8).
- **Strata #10138 / PolyStrata #872.** Open PRs. Read them for the sm_61 and gfx1201 tuning ideas: 9070 XT numbers,
  AVX-512 two-row MXFP4. Do not depend on them.
- **Maya.** No pin: nothing is taken from its engine. Its public release notes and speed issues stay useful as facts
  (e.g. the community GGUF KL numbers, the single-conversation speed rows).
- Take exact changes as they are and KL-check inexact ones (the Strata-upstream rule). Never track daily.

## 9. Flash (422B-A24B): short

- **Shape.** 92 sublayers: 40 GDP, 12 DSA, 36 MoE, 4 dense. Dim 5632; experts 1536 latent x 7168, 512 a layer, top-10.
  Decay lower bound -20; router bias in logit space; no quantization block.
- **Sizes (computed).** Experts 405.9 B params = 215.6 GB MXFP4 (11.7 MB an expert); dense ~16 B params (32 GB
  BF16). Active ~24 B a token: ~4.2 GB of experts + 32 GB BF16 dense (17 GB at Q8_0).
- **Fit.** Only mangonel can hold it: ~243 GB of RAM capacity (D-019) + 58.7 GiB of VRAM against ~248 GB of weights.
  - ESTIMATE: 5-8 tok/s with Q8 dense on 4 T4s + the AVX1 lane at ~50 GB/s.
  - mortar, Paul and the Mac only with SSD streaming.
- **Recommendation: not in 1.4** (Q10). The family code covers it by geometry: the same blocks, larger, plus the
  logit-space bias and the decay floor. Revisit when ggml-org or the community ship a ~2-bit Flash quant and Ken wants
  it on mangonel.

## 10. Risks

| # | Risk | Guard |
|---|---|---|
| NR1 | Dense BF16 traffic makes MXFP4+BF16 slow on T4 (estimate 24 tok/s solo) | the Q8_0-dense mix (Q11) measured in G2/G3 first; TP within a pair later |
| NR2 | GDP rollback bugs under MTP (both llama.cpp and PolyStrata shipped one) | N0.3 test: drafts vs no drafts identical at depths 1-3 with forced-wrong drafts and partial accepts |
| NR3 | Long-context correctness past 128K unverified by our reference | needle retrieval at 250K / 1M in G4 (Basalt's method); index-key int8 KL at 120K |
| NR4 | gfx1201 attention bug class (#35129) | ubatch / chunk 32-4096 sweep in the MQA parity tests on HIP |
| NR5 | Slower on RDNA4 than a tuned single-request engine, without a tuned MIT kernel to start from | N0.11 against PolyStrata #872's rows; G3 vs llama.cpp is the gate, public numbers the target |
| NR6 | sm_61 build: our WMMA/MMA users assume sm_70+ | arch guards (QFN gdn_chunk.cu:253 pattern) + a P40-only dp4a/FP32 kernel set from the start; CUDA 12 CI cell (D-014) |
| NR7 | mortar RAM: MXFP4+BF16 ~47 GiB while a game runs | D-008 give-back, mortar default by A/B (Q11), experts never pinned |
| NR8 | Expert-slot double reservation (Basalt #3196 class) | the ledger's reconcile (MEM-3) catches it; the planner counts sessions once |
| NR9 | A brief or a review reads attribution-licensed Maya code by mistake | D-043 line in every brief; review checks that no Maya src/tests/tools/cmake path is cited; no Maya clone in any worktree |

## 11. Not done here

No code, no card time, no download beyond a ~25 MB GGUF header read and ~25 KB of one weight slice. Not verified, and
left to the jobs above: the sm_61 build of any kernel (no CUDA 12 on this box); real speed on our cards; the
community GGUFs' tensor types beyond their headers and release notes; whether Basalt builds for sm_75.
