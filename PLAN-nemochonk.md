# PLAN-nemochonk - Mistral 5 Nano (NemoChonk-Nano-95B-A7B-Preview) in Saguaro 1.4

r3 (12-19): **NemoChonk Flash 422B-A24B lands WITH Nano** (Ken Q10 revised + Q3 revised, DECISIONS-ken-nemochonk.md):
section 3F and section 9 rewritten from Flash's own params.json and 26 GGUF header reads, Flash job deltas + its card
round added to section 7, Paul's Nano default moves to unsloth UD-IQ2_XXS (Q12 revised), N1 now starts after P3 not P5.
Brief: PLAN-nemochonk-flash-plan.md; open decisions: QUESTIONS-nemochonk-flash.md; method + disclosures:
REPORT-nemochonk-flash-plan.md.

Plan only: no engine code, no card time. Base: int-p3d 16db01c3af. Written 2026-12-18 (MST), brief PLAN-nemochonk-plan.md.
Revised 12-18 twice: for D-043 (MIT sources only) and for Ken's answers to all 15 questions
(DECISIONS-ken-nemochonk.md, D-052). "(Ken Qn)" below points into that file. Nano questions: none open.
Flash adds the questions in QUESTIONS-nemochonk-flash.md.

## 0. Summary

- **What it is.** 95.2B total / 6.7B active MoE. 40 blocks: 32 GDP mixers (gated delta product: 3 Householder updates a
  token), 8 DSA sparse-attention mixers (NoPE, MQA with 1 K/V head of 256, lightning indexer 4x128 picks the top 2048),
  28 latent "shortcut" MoE FFNs (512 MXFP4 experts in a 768 latent, top-10, plus a BF16 shared expert), 4 dense FFNs,
  a 3-stream wide residual, a 262K Tekken vocabulary, Pixtral vision, a 1-layer MTP head (depth 3) and 1M context.
- **Built from MIT sources only (D-043).** llama.cpp 3ea58b12 (+ #35025, #35124) for the model math and the golden
  logits; jesdga95/basalt v0.9.0 for multi-request serving, MTP and the parser; Niko1221/Strata #10138 and
  simplexai-labs/PolyStrata #872 for sm_61 / gfx1201 tuning ideas; the model's own params.json and safetensors; our
  DS4 and QFN engines. Those outside engines are read, never run: there is no evaluation run (Ken Q1).
- **The numbers that decide the port** (computed in section 3 from params.json and the release's safetensors header):
  - **K/V is cheap.** 1M tokens of int8 K/V + indexer keys = 6.23 GB (5.80 GiB) a conversation. Only 1.25 GB of that,
    the indexer keys, must be on the card. The GDP state is a flat 31.7 MB.
  - **Dense weights dominate decode, not experts.** With the released BF16 projections a token reads 9.3 GB:
    8.4 GB dense + head, 0.94 GB experts. A published quant with Q8_0 dense reads ~5.2 GB (-44 %). So the community
    Q8-dense quants are real candidates for the per-host default; G3 on our engine decides (Ken Q2).
  - **The routed MoE does not depend on the mixer.** Its input is read from the residual streams before the mixer
    runs (llama.cpp nemochonk.cpp:232, 244). CPU-lane and RAM experts can therefore run behind the GDP/attention
    mixer.
- **Quants: published files only (Ken Q2/Q11).** Setup offers ggml-org's published files and imports community GGUFs
  as published. Saguaro makes no quants: no local mix, no own IQ3_S+Q8, no converter.
  - Nano: ggml-org MXFP4+BF16, its Q2_K (44.2 GB - ggml-org no longer publishes IQ2_M, Ken Q12 revised) + mmproj;
    Paul's small-file default is unsloth UD-IQ2_XXS (26.76 GB, Ken Q12 revised).
  - Flash (section 3F): ggml-org MXFP4 233.3 GB / Q2_K 192.1 GB + MTP 9.4 GB + mmproj 1.9 GB; Xylolabs IQ1_S 91.7 ..
    IQ3_XXS 175.2 .. Q3_K_XL 196.7 .. MXFP4_MOE 233.3 GB (no MTP, no mmproj); magnitudedev IQ2_XXS 124.7 / IQ3_XXS
    175.5 / MXFP4 254.9 GB (MTP embedded) + MTP 6.5 GB + mmproj 3.4 GB. All Mistral 5 licence (section 2).
- **What we reuse (ours).**
  - MXFP4 experts on device (dp4a + WMMA, CUDA + HIP) and on an AVX1..AVX-512 CPU lane: DS4;
  - the DSA lightning indexer and its top-k, including int8 tensor cores on sm_75: DS4;
  - the gated delta-net, its chunked prefill (sm_75 FP16 hi/lo, sm_70+ WMMA, FP32 FMA for pre-Volta and HIP): QFN;
  - hyper-connection residual streams: QFN gr, DS4 HC;
  - BF16 on cards without BF16 tensor cores: QFN gemm.cu;
  - our external vision process (D-012).
- **What is new work** (designs from llama.cpp / Basalt):
  - the GDP 3-update recurrence and its MTP rollback (an update count, not a token count: llama.cpp #35025);
  - the GDP chunked prefill as DeltaProduct, incl. a HIP WMMA tier QFN does not have (QFN's chunk WMMA is CUDA-only,
    gdn_chunk.cu:247);
  - MQA-256 over 2048 picked rows (decode split-K + prefill tiles);
  - the latent MoE wiring and the squared-ReLU tanh clamp;
  - a gfx1201 tuning pass for GDP / MQA / MoE (PolyStrata #872's published rows as the target);
  - batched multi-conversation decode (Basalt is the MIT reference);
  - the Tekken tokenizer, the v15 template and the tool parser in the server;
  - the Pixtral tower in our vision process (from llama.cpp's mtmd / mmproj);
  - the family plug-in on the 1.4 runtime.
- **Where it lands (Ken Q3/Q4, Q3 revised 12-19).** N0 (kernels + model math as tested libraries, CPU parity tests, no
  runtime dependency) has started on spare slots: queued as nc-n0-1..10; N0.11 waits for its card batch. N1 (the
  `models/nemochonk` family on the runtime's Model interface) starts right after 1.4.0 ships (P3), not after P5 -
  Q3 revised: "i'd prefer to not have to implement on 1.3 then again on 1.4"; P4's split may move N1's code once more
  (mechanical). Shipped as its own 1.4.x release beside the P7 engine ports. No stopgap.
- **Flash lands with Nano (Ken Q10 revised 12-19).** "Let's plan the support to go in along side the smaller version,
  so folks can go either way at their discretion." One family plug-in, both geometries read from each file's config
  (section 3F/9); setup offers both at landing; the user picks either. Flash's card round is mangonel-only (section 7).
- **Hours.** Nano 81-157 agent-hours, ~105 likely (N0 53-97 ~68, N1 28-60 ~37). Flash deltas +27-45, ~35 likely
  (section 7F): **combined 108-202, ~140 likely.** Ken's standing observation: our hour estimates run ~10x high -
  actuals land far below these numbers, so treat every figure here as a ceiling, not a forecast. Card time ~14-22 h
  (Nano) + ~12-20 h (Flash's round, mangonel only, section 7G), all on our engine; plus ~3-6 h of mangonel CPU for
  the Nano G2 reference logits and ~10-20 h of idle mangonel CPU for Flash's parity + KL base (no card either).
- **Hosts** (defaults chosen from G3, section 6):
  - mangonel: every published Nano layout fits on the 4 T4s with all experts resident; Flash fits only as
    RAM-tier + card-cache (its experts alone are 215.6 GB MXFP4), section 6F.
  - mortar: MXFP4+BF16 or the community IQ3_S+Q8, ~75-90 % of the experts on the 9800X3D's AVX-512 lane; Flash only
    streams (Xylolabs IQ1_S is the one layout that roughly fits, section 6F).
  - Paul: unsloth UD-IQ2_XXS at 256K (Ken Q12 revised - ggml-org no longer publishes IQ2_M; IQ2_XXS is a supported
    expert format, follow-up to nc-n0-7b); Flash only streams, with the D-041 warning.
  - the Mac: inside metal-unify (Ken Q14); Flash IQ1_S streams with a warning, never the Mac default.

## 1. Sources read (pinned; nothing cloned outside scratch/)

| Source | Version read | Licence | Use |
|---|---|---|---|
| ggml-org/llama.cpp | merged #35028 (model, 12-17) + #35052 (MTP, 12-18), at merge 3ea58b12; open #35025 (GDP recurrent replay), #35124 (GDN vector loads); issue #35129 (ROCm FA corrupts after ubatch 64, R9700 gfx1201) | MIT | model math, mtmd/mmproj (vision), golden logits on CPU, G2 base |
| jesdga95/basalt | v0.9.0 (12-18 17:29Z) release notes; PRs #3084 #3090 #3122 (closed: superseded by 0.9.0), #3086 #3173 #3201 (open); issue #3196 (expert-slot leak) | MIT | multi-request decode, MTP chain, tool parser, long-context method |
| Niko1221/Strata | PR #10138 (open, head RubenTorney 2800c85f4; claims sm_61 + sm_75 + HIP), #10173 (HIP, closed, folded into #10138) | MIT | sm_61 / sm_75 kernel ideas |
| simplexai-labs/PolyStrata | PR #872 (open; text only; tuned on an RX 9070 XT 16 GB = mortar's card) | MIT | gfx1201 + AVX-512 lane ideas, mortar's target numbers |
| our tree (int-p3d) | src/ds4, engines/qfn | ours | most kernels (section 4) |
| HF | mistralai/NemoChonk-Nano-95B-A7B-Preview (4 safetensors shards, 63.33 GB; header read via range request), ggml-org/...-GGUF (MXFP4 59.90 GB, IQ2_M 37.04 GB, mmproj), peasantsmith/...-GGUF (community quants; GGUF header + release notes read) | weights: Mistral 5 Ecosystem Open-Weight | weights as data |
| HF (12-19, r3) | mistralai/NemoChonk-Flash-422B-A24B-Preview (file list + params.json + card), ggml-org/NemoChonk-Flash-422B-A24B-Preview-GGUF (MXFP4 233.3 GB x3 shards, Q2_K 192.1 x3, mtp-MXFP4 9.4, mmproj-Q8_0 1.9; card + LICENSE + convert.log read), Xylolabs/NemoChonk-Flash-422B-A24B-Preview-GGUF (IQ1_S 91.7, IQ1_M 104.6, IQ2_XXS 120.3, IQ2_XS 138.2, IQ3_XXS 175.2, Q3_K_XL 196.7, MXFP4_MOE 233.3; card + LICENSE + NOTICE + MANIFEST + BENCHMARKS.md + accuracy.csv read), magnitudedev/NemoChonk-Flash-422B-A24B-Preview-GGUF (IQ2_XXS 124.7, IQ3_XXS 175.5, MXFP4 254.9 x6 shards, MTP 6.5, mmproj-BF16 3.4; card read; no LICENSE.md in the repo) | weights: Mistral 5 Ecosystem Open-Weight | weights as data; GGUF headers read by HTTP range only (section 3F, REPORT) |

Verified facts that are not in params.json:
- **The release's "FP8 projections" are BF16 tensors.** 8 attention layers, the shared experts, the dense FFNs, the
  indexer q, and mtp_linear carry F32 power-of-two block-32 `qscale_weight` side tensors (163 MB).
- **The values are not on the FP8 grid.** In a 4-row sample of layers.5.attention.wq, only 780 of 12,288 values
  divided by their scale land on e4m3.
- **Nobody runs FP8 projections from this release.** llama.cpp drops the qscale tensors for BF16 weights
  (conversion/nemochonk.py:108-111). The community MXFP4+BF16 GGUF keeps them as bytes (its `format_note` metadata).
  The FP8 is a serving choice of Mistral's vLLM fork (dynamic e4m3 activations). Basalt re-rounds the projections to
  MXFP8 to match it.
- **Two GGUF naming schemes.** The community GGUFs keep Mistral's original safetensors names and sublayer numbering
  (`layers.N.attention.wq`, N up to 71). ggml-org and every llama.cpp-derived quant use `blk.N.*` over 41 blocks
  (40 + MTP). Both maps derive from public sources: the release's own tensor names and llama.cpp's
  conversion/nemochonk.py (Ken Q8).

## 2. Licence

**Code: MIT sources only, no attribution obligation (D-043).**
- Every source the port builds from is MIT (llama.cpp, Basalt, Strata, PolyStrata) or ours. When a kernel is lifted
  from llama.cpp or Basalt (not just read), its file keeps the upstream notice and LICENSES.md gets a line, as for our
  existing llama.cpp-derived MMQ tables. No README / UI / release-note attribution is required.
- Every job brief carries the D-043 line (no attribution-licensed code read, copied or ported).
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
- **Community GGUFs are data.** The community quants on HF are quants of Mistral's weights under Mistral's licence,
  standard GGUF tensor types with no engine code. Setup imports them as published, under neutral layout names
  (section 3). Saguaro publishes and makes no quants (Ken Q2/Q11).
- **Flash licence fields (read 12-19, section 3F).** All three Flash GGUF repos are Mistral 5 Ecosystem Open-Weight
  (the Nano licence, ref/LICENSE-mistral5.md), but only ggml-org's headers carry it: `general.license = other`,
  `general.license.name = mistral-5-ecosystem-open-weight-license`, `general.license.link = LICENSE.md` (no full text
  embedded, unlike the Nano ggml-org files). Xylolabs and magnitudedev headers carry **no** licence keys; their repos
  carry the terms as files (Xylolabs: LICENSE.md + NOTICE pinning base revision 9f04c09b04...; magnitudedev: no
  LICENSE.md at all, its card links the base repo). So setup cannot read the licence from those headers: it installs
  LICENSE.mistral5 next to every Flash file by repo provenance (the NR9 sha256/revision record covers it), same
  condition-1 notice as Nano. magnitudedev's IQ4_NL/Q6_K/BF16 layout is a re-quant of the same release weights - data
  under the same licence, no engine code.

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

**Published layouts** (neutral names used in the rest of the plan; all read as published, Ken Q8):

| Layout | What | Published as |
|---|---|---|
| **MXFP4+BF16** | the release bytes: MXFP4 experts, BF16 everything else | ggml-org MXFP4 GGUF (59.90 GB, setup's primary); a community file of the same layout (60.0 GB) imports too |
| **IQ3_S+Q8** | IQ3_S experts, Q8_0 dense | community only (45.9 GB, KL 0.0197 per its release notes) |
| **IQ2_M** | IQ2_M-class experts, Q8_0-class dense | as read 12-18: ggml-org IQ2_M (37.04 GB); a community file (38.6 GB, KL 0.0444 per its notes). **Q12 revised (12-19): ggml-org no longer publishes IQ2_M** - its small file is Q2_K (44.2 GB); Paul's default is unsloth UD-IQ2_XXS (26.76 GB) |

**Decode traffic a token** (weights read once per step, one conversation):

| Layout | Experts | Dense + head | Total | vs MXFP4+BF16 |
|---|---:|---:|---:|---:|
| MXFP4+BF16 | 0.94 GB | 6.78 + 1.61 = 8.39 GB | **9.32 GB** | 1.00 |
| IQ3_S+Q8 | 0.76 GB | 3.60 + 0.86 = 4.46 GB | **5.22 GB** | 0.56 |
| IQ2_M (Q8 dense) | 0.60 GB | 4.46 GB | **5.05 GB** | 0.54 |

- **What follows.** At 2-4 conversations the dense part is shared by the rows, so the experts' share grows.
- **The draft chain.** Each MTP draft reads the head again (1.61 GB BF16, 0.86 GB Q8). A draft head over the likely
  vocabulary (NEW-MODEL-CHECKLIST 5) cuts a draft to ~0.3 GB.

**State a conversation (Ken Q5, Q7).**

| Part | Bytes / token | 1,048,576 tokens | Tier |
|---|---:|---:|---|
| Main K/V, 8 trunk + 1 MTP layer, int8 (K 256 + V 256 + scales) | 9 x 528 = 4,752 | 4.98 GB | VRAM window, then the host tier: decode gathers only the 2048 picked rows a layer (8.6 MB a token over PCIe) |
| Indexer keys, 9 layers x (128 int8 + scale) | 9 x 132 = 1,188 | 1.25 GB | VRAM: every decode step scores all of them |
| **Total int8** | **5,940** | **6.23 GB (5.80 GiB)** | no F16, no nvfp4 |
| GDP recurrent state, 32 x 24 x 128 x 64 FP32 | fixed | 25.2 MB | + conv history 32 x 3 x 16,896 x 4 B = 6.5 MB; total **31.7 MB** |
| MTP verify windows (depth 3) | fixed | ~4 x 31.7 MB while drafting | Basalt #3084 rebuilds the conv rows instead of keeping copies |

- **No RoPE to stretch.** NoPE attention + a recurrent mixer means 1M is native (trained 1,048,576). There is no
  YaRN switch as on QFN.
- **Prompt reads.** Weight FLOPs dominate: 2 x 6.7e9 x 1M ≈ 1.3e16 FLOP for a 1M read. The indexer adds
  n^2/2 x 4 heads x 128 MAC a layer, ≈ 4.5e15 FLOP over the 8 layers at 1M. ESTIMATE: a 100K read ~15-25 s on
  4 T4s, a 1M read a few minutes.

### 3F. Flash in numbers (computed 12-19 from the base repo's params.json and 26 GGUF header range reads; sizes GB = 1e9 B)

**Geometry - by config, not by fork.** params.json and every GGUF header agree; the loader reads all of it from the
file (section 7, N0.2):

- **Dim 5632.** 52 trunk blocks in the GGUF (`nemochonk.block_count = 52`) = the 92 sublayers of params.json's
  `hybrid_layer_pattern`: **40 GDP + 12 DSA mixers, 36 MoE + 4 dense FFN sublayers**. GGUF block map (from the
  headers): DSA at blk 3, 7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48 - every DSA block also carries a MoE FFN;
  dense at blk 0, 1, 50, 51; 12 GDP blocks carry no FFN (blk 2, 6, 10, 14, 18, 22, 26, 31, 35, 39, 43, 47);
  MTP = blk.52 (DSA + MoE + `nextn.*`). Per-block hparam lists encode the same: `attention.head_count_kv`
  {0: 40 GDP, 1: 12 DSA}, `feed_forward_length` {22528: 4, 0: 48}, `expert_feed_forward_length` {7168: 36, 0: 16}.
- **GDP (40 blocks):** 40 heads (`ssm.group_count`), state 128 (`ssm.state_size`), inner 2560 = 40 x 64
  (`ssm.inner_size`), conv kernel 4 over **28,160 channels = q 5120 + k 15360 (3 x 5120) + v 7680 (3 x 2560)** -
  computed from the head geometry, never hard-coded; `time_step_rank` 40; 3 Householder updates a token (same as
  Nano); **decay lower bound `ssm.decay_min = -20.0`** - the decay exponent is clamped at -20 (Nano's files carry
  their own value or none; read it, do not assume). Mamba-2 output gate `attn_gate` [5632, 2560] on the 40 GDP
  blocks. q/k/v projections ride the `attn_*` names in every block (GDP: q [5632,5120], k [5632,15360],
  v [5632,7680]; DSA: q [5632,8192] = 32 x 256, k/v [5632,256] = 1 x 256) - the name map is shared, the shapes
  differ by block role.
- **DSA (12 blocks):** 32 query heads x 256 over 1 K/V head, scale 1/sqrt(256) = 1/16 (same as Nano); lightning
  indexer **8 heads x 128** (q_b [5632,1024], k 128, `indexer.proj` w = 8), score scale 1/sqrt(8 x 128) = 1/32
  (Nano: 4 x 128, 1/sqrt(512)) - read `attention.indexer.head_count` / `key_length` / `top_k` (2048); int8 keys
  per Ken Q5.
- **MoE (36 blocks + MTP):** 512 experts, top-10, 1 shared, latent **1536** (`moe_latent_size`), expert hidden
  **7168**, scale 3.16 with renorm (`expert_weights_norm`), gating func 2, **router bias in logit space**
  (`router_bias_space = 'logit'`; Nano: score space) - the one arithmetic difference in the router (N0.7);
  shortcut read (`hc_moe_read`) before the mixer, same as Nano. Dense FFN (4): 5632 -> 22528 -> 5632 squared ReLU.
- **Rest:** 3-stream hyper-connections (`hc_attn/ffn/moe_*`), vocab 262144 Tekken, context 1048576 (NoPE +
  recurrent, 1M native), untied head, `general.size_label = 512x17B`, card: 422.1B total / 24.1B active, sampling
  1.0 / 1.0 / min_p 0.005 (same defaults as Nano). Vision: the same Pixtral tower (30 layers, hidden 2048, patch
  14, merge 2); the mmproj projects into **5632** (`mm.1` [2048,5632], `mm.2` [5632,5632]; Nano's went to 3072).

**Published files** (16 read by header, 12-19; types from shard-1 + last-shard headers - middle shards of the
split files unread, disclosed in the REPORT; every file's expert type is uniform except the documented step-ups):

| File (repo) | GB | shards | Routed experts | Attention / dense FFN / shared | Head / embedding | MTP | Published KL (its method) |
|---|---:|---:|---|---|---|---|---|
| ggml-org MXFP4 | 233.3 | 3 | MXFP4 all 36 | Q8_0 / Q8_0 / Q8_0 | Q8_0 / Q8_0 | sidecar 9.4 | - (base layout) |
| ggml-org Q2_K | 192.1 | 3 | **up MXFP4 + down Q2_K** per block | Q8_0 / Q8_0 / Q8_0 | Q8_0 / Q8_0 | sidecar 9.4 | - |
| ggml-org mtp-MXFP4 | 9.4 | 1 | MXFP4 (blk.52) | Q8_0 | Q8_0 x2 (own copies) | is the MTP | - |
| ggml-org mmproj-Q8_0 | 1.9 | 1 | - | Pixtral Q8_0, projector -> 5632 | - | - | - |
| Xylolabs IQ1_S | 91.7 | 3 | IQ1_S (blk 3,4,5,7 step IQ2_XXS... see note) | Q5_K / Q5_K / Q5_K | Q6_K / Q6_K | none | 1.13488 / 62.11 % |
| Xylolabs IQ1_M | 104.6 | 3 | IQ1_M (first MoE blocks step IQ2_XXS) | Q6_K attn, Q8_0 out / Q6_K / Q6_K | Q8_0 / Q8_0 | none | 0.84132 / 67.83 % |
| Xylolabs IQ2_XXS | 120.3 | 3 | IQ2_XXS (first blocks step IQ2_XS) | Q6_K attn, Q8_0 out / Q6_K / Q6_K | Q8_0 / Q8_0 | none | 0.69238 / 70.43 % |
| Xylolabs IQ2_XS | 138.2 | 4 | IQ2_XS (first blocks step IQ3_XXS) | Q8_0 / Q8_0 / Q8_0 | Q8_0 / Q8_0 | none | 0.47461 / 75.97 % |
| Xylolabs IQ3_XXS | 175.2 | 4 | IQ3_XXS (first blocks step Q3_K) | Q8_0 / Q8_0 / Q8_0 | Q8_0 / Q8_0 | none | 0.12602 / 88.16 % |
| Xylolabs Q3_K_XL | 196.7 | 5 | Q3_K (4 early blocks MXFP4) | Q8_0 / Q8_0 / Q8_0 | Q8_0 / Q8_0 | none | 0.07063 / 91.50 % |
| Xylolabs MXFP4_MOE | 233.3 | 6 | MXFP4 | Q8_0 / Q8_0 / Q8_0 | Q8_0 / Q8_0 | none | 0.00255 / 98.20 % |
| magnitudedev IQ2_XXS | 124.7 | 1 | IQ2_XXS (blk.52 MXFP4) | **IQ4_NL** attn / **Q6_K** / Q6_K | Q6_K / **BF16** | embedded blk.52 | 0.0688 / 93.65 % (own forward-KL) |
| magnitudedev IQ3_XXS | 175.5 | 1 | IQ3_XXS (blk.52 MXFP4) | IQ4_NL / Q6_K / Q6_K | Q6_K / BF16 | embedded blk.52 | 0.0189 / 96.66 % (own method) |
| magnitudedev MXFP4 | 254.9 | 6 | MXFP4 (blk.52 MXFP4) | **BF16** attn / BF16 / BF16 | BF16 / BF16 | embedded blk.52 | - |
| magnitudedev MTP | 6.5 | 1 | MXFP4 (blk.52) | BF16 | BF16 (small) | is the MTP | - |
| magnitudedev mmproj-BF16 | 3.4 | 1 | - | Pixtral BF16, projector -> 5632 | - | - | - |

- Xylolabs' KL is llama-perplexity, 160 x 512 positions on 4 x H200 (their BENCHMARKS.md); magnitudedev's is its own
  forward-KL over 9,419 positions (Cholesky Block-GPTQ card). **The two KL columns are not comparable to each other**
  and only context here - our G2 bar is set on our own base (section 7, QUESTIONS QF5).
- The step-ups: each Xylolabs ladder file quantises the first 2-4 MoE blocks one tier up (imatrix calibration
  keeps the early blocks dearer); the per-block type map lives in the file, so the loader's sidecar expert index
  (N0.2) must be per-block, not per-file. magnitudedev keeps attn at IQ4_NL (GDP) / Q6_K (DSA) + BF16 norms,
  embd/router/indexer BF16, and carries a small BF16 `output.weight` (46.1 M elements, [8192, 5632]-shaped) whose
  role the N0.2 loader test must identify before its files ship (QUESTIONS QF4).
- MTP topology differs per repo: ggml-org = a sidecar file (own copies of embd + head, pairs with either main);
  magnitudedev = blk.52 embedded in all three mains **and** a separate 6.5 GB MTP file; Xylolabs = none. N0.10 /
  N1.7 handle all three.

**Kernel-format list.** Formats appearing across the 16 files: MXFP4, Q2_K, Q3_K, Q5_K, Q6_K, Q8_0, BF16, F32, F16,
IQ1_S, IQ1_M, IQ2_XXS, IQ2_XS, IQ3_XXS, IQ4_NL. nc-n0-7b already adds IQ2_XXS/XS/S + IQ1_S (Ken Q12 revised).
**Beyond that, Flash needs: IQ1_M, Q2_K (as a mixed up-MXFP4/down-Q2_K pair in one tensor family), Q3_K (with
MXFP4-bumped blocks in the same file), Q5_K, Q6_K, IQ4_NL, BF16 as weights (magnitudedev's embd/router/indexer/
DSA-attn), and per-block mixed-type expert maps.** K-quants (Q5_K/Q6_K/Q3_K/Q2_K) are needed for attn/dense/shared
too, not just experts (Xylolabs/magnitudedev) - the QFN MMQ table and DS4 ds4_iq cover most; the gaps land in
N0.7/N0.9 and are enumerated by the N0.2 loader test per file.

**Decode traffic a token** (weights read once per step, one conversation, trunk only, embedding excluded; computed
from the headers - complete = shard-1 + last-shard covered every non-expert tensor, extrapolated = middle shards
unread, block-role scaling; ESTIMATE, replaced by the G3 rows):

| Layout | Full-read | Routed active (10/512 x 36) | Total GB/token | vs Nano MXFP4+BF16 (9.32) |
|---|---:|---:|---:|---:|
| Xylolabs IQ1_S (extrap.) | ~11.2 | ~1.55 | **~12.7** | 1.4x |
| magnitudedev IQ2_XXS (complete) | 8.17 | 2.04 | **13.2** | 1.4x |
| Xylolabs IQ1_M (complete) | 13.37 | 1.75 | **15.1** | 1.6x |
| Xylolabs IQ2_XXS (complete) | 13.37 | 2.06 | **15.4** | 1.7x |
| ggml-org Q2_K (complete) | 16.14 | 3.73 | **19.9** | 2.1x |
| Xylolabs IQ3_XXS / Q3_K_XL (extrap.) | ~16.1 | ~3.0 | **~19.2** | 2.1x |
| ggml-org MXFP4 (complete) | 16.14 | 4.15 | **20.3** | 2.2x |
| Xylolabs MXFP4_MOE (extrap.) | ~16.1 | ~4.2 | **~20.3** | 2.2x |
| magnitudedev MXFP4 (extrap., BF16 dense) | ~30.6 | ~4.2 | **~34.8** | 3.7x |

- magnitudedev IQ2_XXS reads 8.17 GB full (IQ4_NL attn + Q6_K dense) but its BF16 embd is excluded as a gather;
  its 13.2 GB/token makes it the traffic floor of the published set (Xylolabs IQ1_S is close, ~12.7, but its
  numbers are extrapolated). The dense part dominates Flash exactly as it
  dominates Nano (section 3): experts are only 10-21 % of a token's reads.
- An MTP draft re-reads the head (1.57 Q8 / 1.21 Q6_K / 2.95 BF16) + blk.52 (~0.12 GB active experts); the
  draft-head-over-likely-vocab cut (NEW-MODEL-CHECKLIST 5) applies the same as Nano.

**State a conversation** (Ken Q5's rules carry over: int8 K/V + int8 indexer keys at every context):

| Part | Bytes / token | 1,048,576 tokens | Tier |
|---|---:|---:|---|
| Main K/V, 12 DSA + 1 MTP layer, int8 (K 256 + V 256 + scales) | 13 x 528 = 6,864 | 7.20 GB | VRAM window, then the host tier (Nano: 4.98) |
| Indexer keys, 13 layers x (128 int8 + scale) | 13 x 132 = 1,716 | 1.80 GB | VRAM: every decode step scores all of them (Nano: 1.25) |
| GDP recurrent state, 40 x 40 x 128 x 64 FP32 + conv history 40 x 3 x 28,160 x 4 B | fixed | 52.4 + 13.5 = **65.9 MB** | vram/host for parking (Nano: 31.7) |

**Expert sizes** (up+down per expert, 1536 -> 7168 -> 1536): MXFP4 11.70 MB, Q3_K 9.47, Q2_K-file pair 9.46
(up MXFP4 5.85 + down Q2_K 3.61), IQ3_XXS 8.43, IQ2_XS 6.38, IQ2_XXS 5.68, IQ1_M 4.82, IQ1_S 4.30.
All-experts-resident at MXFP4 = 215.6 GB (36 blocks x 5.99) - the number that decides Flash's placement (6F).

## 4. Layer by layer: the MIT source, our closest code, what is new

"Build from" names where the design or code comes from. "Ours" = a kernel in our tree re-shaped; llama.cpp / Basalt
= the MIT reference for the math (read, and lifted with its notice where code is copied); "new" = written here, with
its job in section 7.

| Component | Build from (MIT) | Closest Saguaro code | New / to do | Job |
|---|---|---|---|---|
| GGUF load, hparams, tensor views | llama.cpp conversion/nemochonk.py (blk.N names), the release's safetensors names (original map) | ARCH 11 `GgufSource` + sidecar index (IK2/Ling precedent); engines/qfn/src/artifact/gguf_reader.cpp | two name maps; `describe()` -> ModelSpec | N0.2 |
| Embedding | llama.cpp | QFN embeddings | keep it in host RAM (a lookup; saves 0.8-1.5 GiB of VRAM) | N0.9 |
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
| Vision (Pixtral 30 layers, patch 14, merge 2, max 1540 px) | llama.cpp tools/mtmd (Pixtral mmproj graph + preprocessing) | our external vision process (D-012 loan; the DS4/Hy4/MM3 towers) | the Pixtral tower + its image preprocessing in our vision path; IMG1 ABI (P8) | N1.6 |
| Protocol, conversations, sampler, threads | - | the 1.4 runtime (conv/, sched/, sample/, serve/) | nothing | - |
| Tokenizer, template, tool parser | Basalt (parser incl. #3201's in-string marker bug), llama.cpp (Tekken vocab from the GGUF); Mistral's v15 template | serve/ families | `families/mistral5.py` | N1.5 |

**Multi-conversation.**
- The 1.4 shared step (SCHED-1) needs `decode()` over any number of rows. So every kernel above gets a rows dimension:
  GDP step over (row, head), the indexer and MQA with per-row K/V views, grouped MoE over all rows' picks.
- Basalt 0.9.0 is the MIT reference that does this (64 requests, drafts in one chain).

### 4F. Flash geometry-by-config mapping (r3): what each Nano job must read instead of hard-code

Every Nano N0/N1 job was checked against Flash's numbers (section 3F). "Reads" = the value comes from the file's
hparams / tensor shapes via N0.2's `describe()`, never a literal. Nothing here forks the family code: one kernel
library, two geometries.

| Nano job | Nano-fixed value in the plan | Flash value | Where the Flash item lands |
|---|---|---|---|
| N0.1 fixtures | slice "layers 0-6: GDP, dense, first DSA + MoE" | Flash slice must be chosen from the block map: blk.0 (GDP+dense), blk.3 (first DSA+MoE), blk.6 (GDP no FFN), blk.48 (late DSA), blk.52 (MTP) | N0.1: a Flash fixture slice from the same tiny-GGUF writer; roles read from the file, not the plan |
| N0.2 loader | 40/41 blocks, dim 3072, one expert type per file | 52 blocks; per-block lists (`head_count_kv` 0/1, `feed_forward_length`, `expert_feed_forward_length`); per-block mixed expert types (Q2_K file, Xylolabs step-ups, Q3_K_XL); 3 MTP topologies; licence keys present (ggml-org) or absent (Xylolabs/mag) | N0.2: `describe()` emits block roles, per-block type map, all 3F geometry; the loader test enumerates types per file (also identifies mag's small BF16 `output.weight`) |
| N0.3 GDP | 24 heads x 128 x 64, conv 16,896 ch, no decay floor stated | 40 heads (`ssm.group_count`), K 128 / V 64 same per-head shape, conv **28,160 = q+k+v widths** (computed), **decay clamped at `ssm.decay_min` = -20.0** | N0.3: conv channels and head/state dims from hparams (`group_count`, `state_size`, `inner_size`, `conv_kernel`, `time_step_rank`); the -20 floor is a config-driven clamp, Flash-only in effect |
| N0.4 GDP prefill | chunked WY, tiers by arch | same math at 40 heads / 28,160 ch | N0.4: dims parameterised; no new tier |
| N0.5 DSA indexer | 4 x 128, scale 1/sqrt(512) | **8 x 128**, scale **1/sqrt(1024)**, top_k 2048 same | N0.5: `indexer.head_count` / `key_length` / `top_k` read; scale computed 1/sqrt(heads x dim) |
| N0.6 MQA-256 | 16 query heads | **32 query heads** x 256, 1 K/V head, scale 1/16, top-2048 same | N0.6: `attention.head_count` read; Q tile 32 rows |
| N0.7 MoE | latent 768, expert 4096, **score-space bias**, IQ3_S/IQ2_M (+ nc-n0-7b: IQ2_XXS/XS/S, IQ1_S) | latent **1536**, expert **7168**, **logit-space bias** (`router_bias_space`), formats + IQ1_M/Q2_K/Q3_K/Q5_K/Q6_K/IQ4_NL/BF16 + per-block type maps | N0.7 + nc-n0-7b: bias space is the one arithmetic branch (read the hparam); the format list is exact in 3F; expert group size 512 x 11.70 MB (MXFP4) |
| N0.8 CPU lane | latent expert shape 768/4096 | 1536/7168 latent shape; K-quant rows (Q5_K/Q6_K/Q3_K/Q2_K) on the lane | N0.8: shape parameterised (DS4's rule: bit-identical across tiers); K-quant CPU rows join the IQ rows |
| N0.9 dense + head | dim 3072, dense 12288, head 262K x 3072, BF16/Q8_0 | dim **5632**, dense **22528**, head 262K x 5632; **+ Q5_K/Q6_K/IQ4_NL/BF16 GEMV-GEMM** (Xylolabs/mag dense+attn are not Q8) | N0.9: widths from `embedding_length` / `feed_forward_length`; the extra formats land here (QFN MMQ covers most K-quants; gaps enumerated by N0.2) |
| N0.10 MTP | 1 layer, sidecar-less, eh_proj 6144->3072 | **3 topologies**: ggml-org sidecar (own embd+head copies), mag embedded blk.52 + separate MTP file, Xylolabs none; eh_proj over concat(emb 5632, h 5632); mag's small `output.weight` unresolved | N0.10: topology read from the file set; no MTP = drafts disabled for that layout (setup says so) |
| N1.1 Model | state: kv 9 layers, index_keys 9, gdp 31.7 MB, experts 28+1 | state: kv **13** layers (12 DSA + MTP), index_keys **13**, gdp **65.9 MB**, experts **36+1** groups; block roles from describe() | N1.1: all state sizes computed in `describe()` (3F arithmetic) |
| N1.2 placement | ~10 blocks a card, experts mostly resident | **13 trunk blocks a card**; experts 215.6 GB MXFP4 can never be resident on 58.7 GiB - RAM tier is primary, VRAM a cache; shortcut-MoE overlap unchanged (`hc_moe_read` present) | N1.2: placement solves 52 blocks + the RAM-primary expert plan; same P9/TP path later |
| N1.3 Residency | VRAM cache warms most experts | cache holds ~20-25 % of MXFP4 experts; RAM tier + file tier carry the rest; D-002 give-way order unchanged | N1.3: cache fractions per layout; the 1.4 memory work it rides on: ARCH 18 / experts::Residency, MEM-3 ledger reconcile, P3 conversation claims (exact P-item ids live in PLAN-migration.md, not this tree) |
| N1.4 K/V host tier | 8+1 layers, 6.23 GB at 1M | **12+1 layers, 7.20 GB K/V + 1.80 GB indexer keys in VRAM at 1M** | N1.4: layer count and cell size from describe(); indexer VRAM share grows 1.25 -> 1.80 GB |
| N1.5 server family | Tekken, v15, sampling 1.0/1.0/0.005 | identical (same vocab 262144, same card defaults) | nothing Flash-specific |
| N1.6 vision | mmproj -> 3072 | mmproj -> **5632** (`mm.1` [2048,5632], `mm.2` [5632,5632]); Xylolabs ships **no mmproj** - borrow ggml-org's or mag's | N1.6: projector width read from the mmproj file; setup pairs any main with any mmproj (same tower) |
| N1.7 setup | Nano files only | Flash file lists per repo (3F), licence-by-provenance for Xylolabs/mag (section 2), fit via `--plan`, D-041 warning text for stream-only hosts (6F), MTP-availability note per layout | N1.7: Flash rows added; no new job |
| N1.8 harness | Nano G2/G3/G4 rows | Flash rows on the same harness; G2 base question open (QUESTIONS QF5) | N1.8 + the Flash card round (section 7) |

**Flash-only items, explicitly:** router bias in **logit** space -> N0.7 (one hparam-read branch); decay lower
bound **-20** -> N0.3 (clamp from `ssm.decay_min`); **92 sublayers = 40 GDP / 12 DSA / 36 MoE / 4 dense** -> N0.1 +
N0.2 (block-role map from the file; no job may assume 40 blocks); **dim 5632** -> N0.2/N0.9/N1.1 (every width from
`embedding_length`). No new job row is needed for the geometry itself - it rides the existing N0/N1 jobs as deltas
(section 7 prices them).

## 5. Our hardware: how each piece runs

None of our four GPUs has an FP4 matrix format. Only gfx1201 has FP8 matrix instructions. MXFP4's E2M1 codes doubled
are exact int8 values (0, +-1, 2, 3, 4, 6, 8, 12) and its E8M0 scale is a power of two. So every backend can run the
experts exactly in the WEIGHTS on an int8 or FP16 path. The activations are quantised to q8 per 32-block, as llama.cpp
and DS4 do (E1, gate G2).

| Piece | P40 sm_61 (no TC, dp4a, FP16 1/64 rate) | T4 sm_75 (FP16 + INT8 TC, no BF16/FP8) | 9070 XT gfx1201 (WMMA f16/bf16/iu8/fp8, wave32) | M2 Max Metal (simdgroup f16/f32) |
|---|---|---|---|---|
| MXFP4 expert decode (GEMV, memory-bound) | E2M1 -> int8 LUT + `__dp4a` vs q8 activations: DS4 mx_dot (ds4_gguf.cu:465) | same dp4a path (exists) | `v_dot4` via the same HIP source (DS4 mx_dot on HIP) | NEW: dequant -> half dot in SIMD (llama.cpp Metal MXFP4 as reference) |
| MXFP4 expert prefill (grouped GEMM) | dp4a tiles (llama.cpp DP4A MMQ for MXFP4; QFN dp4a_mmq.cu) | INT8 IMMA tiles, E2M1 x 2 exact (QFN MMQ table, moe_mmq_tab.cuh) - INT8 is 2x FP16 peak on T4; or FP16 WMMA (DS4 :1005): pick by A/B | iu8 WMMA, or FP16 WMMA (DS4 :1105), or FP8 WMMA (E2M1 is exact in e4m3: DS4 :1355, opt-in); tuned in N0.11 | NEW: dequant to half tiles + simdgroup_matrix |
| IQ3_S / IQ2_M experts (published quants) | dp4a (DS4 ds4_iq.cu) | dp4a / IMMA (DS4, QFN MMQ) | v_dot4 / iu8 | NEW |
| BF16 dense (MXFP4+BF16) | widen to FP32 by a shift (exact): QFN gemm.cu:1004 bf16_to_f32 + SGEMM; GEMV reads BF16 directly | prefill BF16 -> FP16 TC (exact in FP16's range, clamp outside: QFN gemm.cu:980-1000); decode BF16 GEMV | native BF16 WMMA | convert at load to FP16 (exact in range) |
| Q8_0 dense (IQ3_S+Q8, IQ2_M) | dp4a | dp4a GEMV, IMMA GEMM (QFN) | iu8 | int8 -> half |
| FP8 | not used in 1.4 (Ken Q6): BF16 as released, no FP8 rounding, no FP8-checkpoint input. FP8 matrix hardware where it pays (gfx12 FP8 WMMA, sm_89+/sm_90+) is on the after-1.4 list | | | |
| Indexer scores (n keys x 4 heads x 128) | dp4a over int8 keys | INT8 TC (`DS4_INDEX_TC_SM75`) | iu8 WMMA (DS4's gfx11 int8 path) | NEW |
| MQA-256 over 2048 picked rows | FP32 | FP16 TC on int8-dequantised K/V tiles | WMMA; test ubatch > 64 explicitly: llama.cpp #35129 (FA corrupts reasoning after ubatch 64 on gfx1201) | NEW |
| GDP decode step (FP32 state) | FP32 (no TC needed: 24 heads x 8K state, latency-bound) | FP32, QFN GDN thread-per-column layout | FP32 | FP32 |
| GDP prefill (chunked WY) | FP32 FMA scan (QFN's pre-Volta tier) | FP16 hi/lo mma (QFN gdn_chunk_sm75.cuh) | NEW WMMA tier (QFN's HIP path is the FMA scan only) | NEW |
| CPU lane (experts in RAM) | Paul: Ryzen 5 3600 AVX2 (DS4 tier `avx2`) | mangonel: E5-2660 v2 AVX1 (DS4 tier `avx1`, MXK_128, ds4_gguf_cpu.cpp:138-140) | mortar: 9800X3D AVX-512 VNNI (DS4 tier; PolyStrata #872's two-row MXFP4 idea) | NEON tier NEW (unified memory: no lane needed until RAM > budget) |
| Build | CUDA 12.x only (D-014). Every WMMA/MMA user behind an arch guard, as QFN's gdn_chunk.cu:253 does; a P40-only dp4a/FP32 set (Strata #10138 claims sm_61 and is the idea source). Not verified here: this box has no CUDA 12 | CUDA 13.x | ROCm, wave32 WMMA for gfx11/12 | Metal inside metal-unify (Ken Q14) |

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
- TP = 2 inside a socket pair (P9 `exec::choose`) is the second step, measured. A TP all-reduce that polls P2P flags
  can wedge on boards with false P2P (a public report). On mangonel, P2P works within a pair (NCCL PHB, measured
  +1 % = noise). So the plan's PeerComm / HostBounceComm choice applies.
- EP across the 4 cards (Qwen4-EP precedent) is a later option, if the expert share is the bottleneck. At 2-4
  conversations it is not: dense dominates (section 3).

## 6. Fit per host at 1M context

Capacity per D-019: host RAM = MemTotal - max(4 GiB, 10 %) - ram_cap. The usable VRAM per card subtracts ~0.9 GiB
(CUDA/HIP context, logits window, 4K read scratch). Sizes in GiB.

- MXFP4+BF16 = 55.84 GiB: experts 44.63 + MTP experts 1.59 + dense 6.31 + head 1.50 + embedding 1.50 + MTP dense 0.15.
- IQ3_S+Q8 = 42.7 GiB (community); IQ2_M = 34.5 GiB (ggml-org) / 35.95 GiB (community).

**Per-host default (Ken Q2): the fastest published file that fits and passes the KL bar, picked from the G3 runs on our
engine** (mangonel / mortar: MXFP4+BF16 vs the community Q8-dense quants; Paul: unsloth UD-IQ2_XXS, Ken Q12
revised). Revisited as needed.

| Host | Candidates (G3 picks) | VRAM use | RAM use | 1M context, 1 conversation | Notes |
|---|---|---|---|---|---|
| **mangonel** 4 x T4 (62.3 GiB usable 58.7), 251 GiB RAM, AVX1 | MXFP4+BF16 vs IQ3_S+Q8 (community) | MXFP4+BF16: 54.2 (all experts on cards); IQ3_S+Q8: ~41.9 | embedding + host K/V + saves | MXFP4+BF16: 4.5 GiB left = 3 conversations' 1M indexer keys, rows in RAM; IQ3_S+Q8: ~16.8 GiB left = 2 conversations fully on cards or ~14 conversations' 1M keys | no expert leaves VRAM at 1-2 conversations; at 4 x 1M on MXFP4+BF16 ~150 MiB of experts give way (D-002 order) |
| **mortar** 9070 XT 16 GiB (~14.3 usable, desktop on the iGPU), 96 GiB RAM, AVX-512 | MXFP4+BF16 vs IQ3_S+Q8 (community) | dense 8.0 (BF16) / 4.3 (Q8) + 1.16 indexer keys at 1M + experts 5.2 GiB (~1,660 MXFP4 slots, 11 %) / 8.8 GiB (~3,500 IQ3_S slots, ~24 %) | MXFP4+BF16 ~47, IQ3_S+Q8 ~34 GiB (experts + host K/V 4.6 at 1M) | yes; RAM leaves 45-60 GiB for the desktop; a game wins per D-008 (give back everything, pause) | PolyStrata #872 on the same card: 53.5 tok/s decode, 830 tok/s read at 116K, 2,273 experts in VRAM; never pin experts |
| **Paul** P40 24 GB (~20.8 usable), ~31 GiB RAM (~18 GiB ours by his rules), AVX2; GTX 1080 never | **ggml-org IQ2_M at <= 256K** (Ken Q12) | dense 4.3 + 0.29 indexer keys (256K) + experts ~16 of ~30 GiB (~52 %) | ~16-17 GiB at 256K; ~20-21 GiB at 1M | 1M is over our 18 GiB share but within D-019 capacity (~27): load, warn, red bar (Ken 12-16) | IQ3_S+Q8 (42.7) physically fits (VRAM 20.8 + RAM ~27) with heavy page cache; MXFP4+BF16 (55.8 > ~47.8) SSD streaming only: both load with a loud warning, never refused. Not Paul's production default |
| **the Mac** M2 Max 32 GiB unified (capacity 24.5) | IQ2_M (Ken Q14) | unified: ~24.5 GiB of 34.5 resident | the rest (~10 GiB of experts) from SSD | technically yes; ESTIMATE 5-10 tok/s | supported with a warning, never the Mac default; kernels inside metal-unify |

**Speed estimates.** From section 3's traffic and the cards' bandwidth, NOT measurements; replaced by the N1 G3 rows,
which are the only speed measure (Ken Q1).
- **mangonel** (4-way layer split, ~250 GB/s effective a T4, ~5 ms launch + hop overhead a token):
  - MXFP4+BF16 ~24 tok/s plain, ~34 with MTP (public MTP gain ~1.4x, e.g. Basalt 204 -> 283);
  - IQ3_S+Q8 ~38 plain / ~53 MTP;
  - two conversations ~1.7-1.8x the solo aggregate (dense shared by the rows).
  - Today's QFN Q4 solo on mangonel is ~34 tok/s.
- **mortar:** ~45-55 plain (PolyStrata's 53.5 anchors it), ~60-70 MTP.
- **Paul:** UD-IQ2_XXS ~20-30 plain (IQ2_M-class estimate; the file's own rows come from N0.2 + G3).
- **The Mac:** <= 10.
- Flash's estimates are in 6F (its traffic is 1.4-3.7x Nano's; the same G3 rule applies, mangonel only for the
  card round).

### 6F. Flash fit per host (r3; Ken Q10 revised - Flash lands with Nano, users pick either)

Capacity per D-019; usable VRAM per card per section 6. Flash's experts alone are 215.6 GB at MXFP4 (36 x 512 x
11.70 MB), so **no host holds Flash with all experts resident**: the RAM tier is primary everywhere and the cards
carry attn/dense/head/K/V/indexer plus an expert cache. State at 1M: 7.20 GB K/V + 1.80 GB indexer keys + 65.9 MB
GDP (3F). Weights + state vs host capacity:

| Host | Capacity (weights+state) | Flash files that fit | Setup offers / says (D-041: warn, never refuse) | ESTIMATE tok/s (G3 replaces) |
|---|---|---|---|---|
| **mangonel** 4 x T4 (58.7 GiB usable), 251 GiB RAM (~243 GB capacity), NVMe **~243 GB free** | ~302 GB combined | Q2_K+MTP+mmproj 203.4; Q3_K_XL+mmproj 198.6; IQ3_XXS (xyl/mag) ~177-179; IQ2_XXS (xyl/mag) ~122-128; MXFP4_MOE+mmproj 235.2 (no MTP, 8 GB disk headroom); **MXFP4+MTP+mmproj 244.6 and mag MXFP4+mmproj 258.3 exceed the free NVMe - the disk question, QUESTIONS QF1** | all of the above, default from the G3 rows; mag MXFP4 only after QF1 frees the disk | 19-20 GB/token layouts (MXFP4/Q2_K/Q3_K_XL/IQ3_XXS): 6-12; IQ2_XXS class (13-15): 8-15; mag MXFP4 (34.8): 3-6; MTP x1.3-1.4 where available |
| **mortar** 9070 XT 16 GiB (~14.3 usable), 96 GiB RAM (~86 capacity), DDR5, NVMe | ~100 GB combined | xyl IQ1_S+mmproj 93.6 (+9 state = marginal over: loads with a warning); IQ1_M+mmproj 106.5 streams; everything else streams | IQ1_S offered as the "fits, marginal" row; IQ1_M and up offered as SSD-streaming with the expert cache; the setup line: "runs from SSD with an expert cache; not a production default; a game wins per D-008" | IQ1_S: 5-9; IQ1_M: 3-6; IQ2_XXS and up: 1.5-4 |
| **Paul** P40 24 GB (~20.8 usable), ~18 GiB RAM | ~39 GB combined | nothing resident: every layout streams (IQ1_S 91.7 the least) | same pattern as his Nano Q12 row: loads with a loud warning, never refused, never his production default; no dedicated card round (section 7: the Flash round is mangonel-only), his row stays an ESTIMATE until he runs G3 | 1-3 |
| **the Mac** M2 Max 32 GiB (24.5 capacity) | 24.5 combined | nothing resident: streams (IQ1_S the least) | supported with a warning, never the Mac default (Ken Q14 pattern); Metal kernels inside metal-unify | 1-2 |

- **What the streaming hosts ride on (the 1.4 memory work):** the RAM tier, the VRAM expert cache and the SSD
  file tier are N1.3 (Experts::Residency: ARCH 18, MEM-3 ledger reconcile, P3 conversation claims; QFN
  expert_source.cpp is the file-tier precedent); the K/V host tier is N1.4 (P3 claims); the placement solver is
  N1.2. The exact P-item ids for the memory work live in PLAN-migration.md, which is not in this worktree - the
  mapping above is by name (REPORT notes this). No Flash-specific memory work: the machinery is Nano's, the
  fractions change (mangonel's cache holds ~18-25 % of MXFP4 experts; mortar/Paul/Mac hold less).
- **mangonel placement sketch (N1.2 solves it for real):** 13 trunk blocks a card over 4 cards; per card ~4.5 GB
  of attn/dense/shared/latent/router/head/embd (Q8_0 layouts) + K/V window + indexer keys 1.80 GB spread + the
  expert cache in what is left (~35-40 GiB a card at MXFP4 = ~3,000+ slots of 18,432). The shortcut-MoE overlap
  (lane experts before the mixer, section 5) matters more here than on Nano: the routed reads are the RAM-bound
  part. At 2-4 conversations the dense part is shared by the rows, so the experts' share grows - same as Nano.

## 7. Where it lands in 1.4

A family plug-in (ARCH 3) under `models/nemochonk/`. Its kernels are compile-definition variants in the one CUDA/HIP
source tree (ARCH 0). They are libraries with their own tests from the first commit, never written into a `main()`.
"QFN is the reference" applies at each step: every brief quotes the QFN (or DS4) code it ports from, names its MIT
outside source (llama.cpp / Basalt / Strata / PolyStrata) and says where neither has an answer. Every brief carries the
D-043 line.

**ModelSpec** (`describe()`):
- `caps`: read_beside, keep_read, layer_pause, images (via the external tower), kv_host_tier = true;
  parallel = {layer_split, cpu_lane}, tp later (P9); drafts = {mtp}; turbo = {} (Ken Q13: revisit when a lossy Turbo
  mode exists for this model);
- `state`:
  - `kv` (tiers vram|host, 4,752 B/cell over the 9 attention layers);
  - `index_keys` (vram, 1,188 B/cell);
  - `gdp` (fixed 31.7 MB, vram|host for parking);
  - `mtp_windows` (fixed, while drafting);
- `experts`: 28 + 1 groups of 512 x 3.342 MB (MXFP4) or the IQ sizes;
- `det` = E1; `answer_reserve` 32,768 (our default for thinking models).

### Jobs

Units from PLAN-migration's calibration: S = 1-2 h, M = 3-5.5 h, L = 8-9 h, actual agent wall hours incl. own builds
and CPU tests. The high end is x1.3 rework. Card time is separate.

**N0 - kernels and model math as libraries.** No runtime dependency, CPU-only tests + the fake. **Started 12-18 on
spare slots (Ken Q3): queued as nc-n0-1..10; N0.11 waits for its card batch.**

| # | Job | Build from | Depends | Unit | h |
|---|---|---|---|---|---:|
| N0.1 | Reference + fixtures: our own tiny-GGUF writer for both name maps; golden logits / intermediates from llama.cpp 3ea58b12 run on mangonel's CPU (no card) on the tiny model and on real-weight slices (layers 0-6: GDP, dense, the first DSA + MoE) | llama.cpp (MIT), our gguf tools | - | M | 3-5.5 |
| N0.2 | Loader + `describe()` + `--describe` JSON: both GGUF name maps, MXFP4 / BF16 / Q8_0 / IQ3_S / IQ2_M, sidecar expert index; numbers equal section 3/6 (a test) | QFN gguf_reader; llama.cpp nemochonk.py names; release names | N0.1; P8 item 3 if landed | M | 3-5.5 |
| N0.3 | GDP: conv4 + 3-update step + gated norm, rows dimension, FP32 state in QFN's (S, H_v, S) layout; MTP rollback by update count; CUDA/HIP one source | QFN gdn.hpp / gdn.cu; llama.cpp + #35025 | N0.1 | L | 8-9 |
| N0.4 | GDP chunked WY prefill as DeltaProduct (3T updates, decay at token boundaries): sm_75 FP16 hi/lo (from gdn_chunk_sm75.cuh), sm_70+ WMMA (CUDA), NEW HIP WMMA tier for gfx11/12, FP32 FMA for sm_61; parity vs the step kernel | QFN gdn_chunk.cu tiers; llama.cpp chunked GDN numerics | N0.3 | L | 8-9 |
| N0.5 | DSA: indexer (DS4's int8 TC / WMMA / dp4a, re-shaped to 4 x 128, NoPE, LayerNorm q/k), top-2048 to 1M (DS4 topk), dense below 2048 keys; int8 K/V + key store | DS4 ds4_kernels.cuh; llama.cpp nemochonk.cpp:333-349 | N0.1 | M | 3-5.5 |
| N0.6 | MQA-256 over picked rows (new kernel): decode split-K + merge, prefill tiles; from VRAM or a host-tier gather; ubatch > 64 cases in the parity set (#35129) | llama.cpp sparse attention (math); Basalt (batched shape) | N0.5 | L | 8-9 |
| N0.7 | MoE: router (sigmoid, score-space bias, top-10 of 512, x 3.16), latent down/up + norm, MXFP4 up/down with relu^2-clamp epilogue, grouped over rows, shared expert; IQ3_S / IQ2_M variants for the published quants | DS4 mx_dot / WMMA re-shaped, DS4 ds4_iq.cu; llama.cpp | N0.1 | L | 8-9 |
| N0.8 | CPU lane: DS4 ds4_mx_kern.inc tiers for the latent expert shape (no gate, relu^2), AVX1 / AVX2 / AVX-512; IQ rows; bit-identical across tiers (DS4's rule) | DS4; PolyStrata #872 (AVX-512 two-row) | N0.7 | M | 3-5.5 |
| N0.9 | Dense + residual + head: BF16 / Q8_0 GEMV-GEMM per backend (QFN paths), wide-residual read/write fused with RMSNorm, squared-ReLU dense FFN, FP32 logits into the runtime window | QFN gemm.cu, gr.hpp; llama.cpp | N0.1 | M | 3-5.5 |
| N0.10 | MTP head (DSA + MoE layer, eh_proj, depth-3 chain), its K/V and indexer state; draft head over a likely-vocabulary subset (QFN precedent) | llama.cpp #35052; QFN mtp.cpp; Basalt #3084 | N0.3, N0.5, N0.7 | M | 3-5.5 |
| N0.11 | gfx1201 tuning pass for GDP chunk / MQA-256 / grouped MXFP4 MoE (tile shapes, wave32, LDS), off-card first, then one short card batch on mortar of our own kernels; target PolyStrata #872's published rows | PolyStrata #872 numbers + ideas; DS4 HIP WMMA :1105 | N0.4, N0.6, N0.7; its card batch | M | 3-5.5 |
| | **N0 total** | | | 4 L + 7 M | **53-97** (likely ~68) |

**N1 - the family on the runtime.** After P4 (Model interface) + P5 (wire 3, shared step); one 1.4.x release.

| # | Job | Build from | Depends | Unit | h |
|---|---|---|---|---|---:|
| N1.1 | `models/nemochonk` Model: bind / prefill / decode (N rows, 1 + d draft), state parts, register | ARCH 3; Basalt (multi-request shape) | N0.*, P4, P5 | L | 8-9 |
| N1.2 | Placement: layer split over 4 cards and one card, CPU-lane plan per NUMA node, shortcut-MoE overlap (lane experts before the mixer) | QFN layer split; PolyStrata / Basalt overlap | N1.1 (P9 for TP later) | M | 3-5.5 |
| N1.3 | Experts::Residency hook-up: VRAM cache, RAM tier, file tier, warm profile, give-way order (D-002) | DS4, QFN expert_source.cpp | N1.1 | M | 3-5.5 |
| N1.4 | DSA K/V host tier: index keys VRAM, rows streamed by pick; elastic growth to 1M | ours (section 3 arithmetic) | N1.1, P3 claims | M | 3-5.5 |
| N1.5 | Server family: Tekken tokenizer (tekken.json / GGUF vocab, tiktoken-style), v15 template (Mistral's jinja), reasoning effort low/high/max, [TOOL_CALLS]/[ARGS] streaming parser with in-string markers (Basalt #3201's bug), sampling defaults 1.0 / 1.0 / min_p 0.005, `families/mistral5.py` | Basalt, llama.cpp (MIT); the model card | - (can run beside N0) | M x 2 | 6-11 |
| N1.6 | Vision: the Pixtral tower (30 layers, patch 14, merge 2) + its preprocessing in our external vision process (D-012/D-031), from llama.cpp's mtmd / mmproj graph; reads the published mmproj GGUF; IMG1 | llama.cpp tools/mtmd (MIT); our vision path | N1.1, P8 item 2 | M | 3-5.5 |
| N1.7 | Setup: downloads of published files only (ggml-org MXFP4+BF16 + mmproj primary, its Q2_K 44.2 GB where the unpublished IQ2_M was offered - Ken Q12 revised; Flash's file set per 3F; community GGUFs importable as published), fit via `--plan`, per-host defaults from the G3 rows (sections 6/6F), licence notices (by header for ggml-org, by repo provenance for Xylolabs/magnitudedev - section 2), price-table entry | our setup | N0.2, N1.1, N1.8's G3 rows for the defaults | S | 1-2 |
| N1.8 | Card harness rows: G2 KL vs the CPU reference, G3 PERF-3 row per candidate layout (picks the defaults), G4 1M smoke + pictures + drafting, GM; the load-based parity test script | our harness | N1.1 | S | 1-2 |
| | **N1 total** | | | 1 L + 6 M + 2 S | **28-60** (likely ~37) |

(N1.5 counts as two M.)

**Total 81-157 agent-hours, ~105 likely** (N0 53-97 + N1 28-60). Versus the D-043 revision (83-161, ~108): N1.7
shrinks M -> S (no local quant to make). The evaluation job is gone (it was not counted). Not counted:
- Metal kernels (inside metal-unify, Ken Q14: ~2 L + 1 M = 19-25 h);
- TP inside a socket pair (a P9 M);
- nc-n0-7b (IQ2_XXS/XS/S + IQ1_S expert formats, Ken Q12 revised - queued beside the Nano N0 jobs, priced there).

### 7F. Flash delta jobs (r3, Ken Q10 revised: Flash lands with Nano)

Same units as above. **Ken's standing observation applies to every figure: our estimates run ~10x high - actuals
have landed far below them repeatedly, so read these as ceilings.** The deltas are small because the family code is
geometry-by-config from the first commit (4F): Flash is a second set of numbers through the same jobs, not a fork.

| # | Delta job (rides) | Unit | h |
|---|---|---|---:|
| F1 | Flash fixture slice + block-role map test (N0.1): blk.0/3/6/48/52 slices, tiny-GGUF writer for the 52-block geometry | S | 1-2 |
| F2 | Flash geometry in the loader (N0.2): per-block hparam lists, per-block mixed expert types (Q2_K pair, Xylolabs step-ups, Q3_K_XL), 3 MTP topologies, licence-key absence (Xylolabs/mag), `describe()` Flash test vs 3F, identify mag's small BF16 `output.weight` | M | 3-5.5 |
| F3 | GDP config-driven (N0.3/N0.4): conv channels = q+k+v widths (28,160), 40 heads, **decay clamp at `ssm.decay_min` = -20** | S | 1-2 |
| F4 | DSA config-driven (N0.5/N0.6): indexer 8 x 128 + scale 1/sqrt(1024), MQA 32 query heads | S | 1-2 |
| F5 | MoE formats (N0.7 + nc-n0-7b): **logit-space bias branch** (`router_bias_space`), IQ1_M, Q2_K (mixed up/down), Q3_K (+ MXFP4-bumped blocks), Q5_K, Q6_K, IQ4_NL, BF16 weights, per-block type maps in the sidecar index | L | 8-9 |
| F6 | CPU lane (N0.8): 1536/7168 latent shape, K-quant rows on the lane, bit-identical across tiers | S | 1-2 |
| F7 | Dense + head (N0.9): widths from config (5632 / 22528 / 262K x 5632), Q5_K/Q6_K/IQ4_NL/BF16 GEMV-GEMM per backend | M | 3-5.5 |
| F8 | MTP topologies (N0.10): sidecar (ggml-org) / embedded + separate (mag) / none (Xylolabs), eh_proj over concat(emb 5632, h 5632), no-MTP layouts disable drafts with a setup note | M | 3-5.5 |
| F9 | Runtime state + placement (N1.1-N1.4): 13-layer K/V + indexer tier (7.20 + 1.80 GB at 1M), 65.9 MB GDP, 36+1 expert groups, 13 blocks a card, RAM-primary residency (cache ~18-25 % at MXFP4) | M | 3-5.5 |
| F10 | Vision (N1.6): mmproj -> 5632, cross-repo mmproj pairing (Xylolabs ships none) | S | 1-2 |
| F11 | Setup (N1.7): Flash file lists per repo, licence-by-provenance for Xylolabs/mag, `--plan` fit rows (6F), D-041 streaming warning text, MTP-availability note per layout | S | 1-2 |
| F12 | Harness (N1.8): Flash G2/G3/G4 rows on the same harness | S | 1-2 |
| | **Flash delta total** | 1 L + 4 M + 7 S | **27-45** (likely ~35) |

**Combined: 108-202 agent-hours, ~140 likely** (Nano 81-157 + Flash 27-45), with the ~10x-high caveat above.

**Order.** F1-F8 ride the nc-n0 queue beside their parent jobs - the geometry is free now and expensive to retrofit
later (that retrofit is the fork 4F exists to prevent). nc-n0-7b's formats land inside F5's scope. F9-F12 ride N1
(which starts after P3, Ken Q3 revised). The Flash card round (below) runs after Nano's G2/G3 rows pass on
mangonel - one round, shared CPU-reference infrastructure, both geometries' gates in one visit.

**Card time** (our engine only, Ken Q1):
- N0.11: ~1 h on mortar.
- The Nano N1 gates: mangonel 4-6 h and mortar 3-4 h (each incl. ~1 h of G3 rows per candidate layout for the
  default), Paul 2-3 h (idle only, P40 only), plus one more round after review fixes: ~14-22 h in total incl. N0.11.
- **The Flash card round (r3): mangonel only, ~9-15 h cards + ~3-5 h after review fixes = ~12-20 h** (checks
  below). No Flash card time on mortar, Paul or the Mac - their rows stay ESTIMATEs until a user runs G3 (6F).
- Not card time: the Nano G2 reference logits from llama.cpp on mangonel's CPU, ESTIMATE ~3-6 h of host CPU wall
  for the 2K / 32K / 120K prompts; **the Flash CPU parity + KL base (F-G0 below), ESTIMATE ~10-20 h of idle
  mangonel CPU wall** (Flash's active params are ~3.6x Nano's; AVX1, run at an idle time below the agents, never
  during a timing test).

### 7G. The Flash card round (r3; NEW-MODEL-CHECKLIST style, mangonel only)

- **F-G0 - CPU parity, no card:** llama.cpp at 3ea58b12 (#35028 model + #35052 MTP, the same reference as Nano's
  G2) on mangonel's CPU: the tiny model + the sliced layer set blk.0 (GDP+dense), blk.3 (first DSA+MoE), blk.6
  (GDP no FFN), blk.48 (late DSA+MoE), blk.52 (MTP), on the ggml-org MXFP4 file (the QF5 base candidate). Golden
  logits/intermediates become the F-G1 base and the N0.1 fixtures. ESTIMATE ~10-20 h idle wall.
- **F-G1 - KL (G2 equivalent):** each candidate layout vs the F-G0 base at 2K / 32K / 120K; bar = 1.5x the
  base-vs-base floor (our usual rule); needle retrieval at 250K and 1M past llama.cpp's verified 128K (Basalt's
  method, Nano's NR3 guard). ~2-3 h cards.
- **F-G2 - decode/read at 1 and 2 conversations (G3 equivalent):** the PERF-3 row per candidate layout (QUESTIONS
  QF2 picks the set): 1/2 conversations, 8K/32K reads, TTFT under load, decode during a 65K read, resume. The
  fastest layout passing F-G1 becomes mangonel's Flash default (Ken Q2 pattern). ~3-5 h cards.
- **F-G3 - the long agent-style context (NEW-MODEL-CHECKLIST section 1):** 4 conversations at ~30K / 100K / 250K
  decoding; a 64K+ read arriving under 3 decoding; a displaced conversation back; a reload with all saved; 10
  minutes of tokens a minute and per-card busy %. This is Flash's load-based parity gate - no agent or Hermes
  default moves to Flash on mangonel before it passes (the Nano rule, extended). ~3-5 h cards.
- **F-G4 - 1M smoke:** one 1M read + generation on the default layout, K/V host tier + indexer VRAM tier under
  load, MTP drafting on/off greedy-identical where the window is exact. ~1-2 h cards.
- Published numbers are targets only: Xylolabs' KL ladder and magnitudedev's forward-KL numbers are context (their
  methods differ, 3F); PolyStrata #872 remains mortar's anchor for Nano.

### Gates and the load-based parity test

- **Per kernel (N0):** parity against the llama.cpp CPU fixtures at the tiny and slice level. FP32 tolerances for the
  exact parts; bitwise across CPU tiers; greedy-identical drafting vs no drafting (DRAFT-1).
- **G2 (KL) on the full model (Ken Q9):** base = llama.cpp at 3ea58b12 run on mangonel's CPU, BF16 + MXFP4 = the
  release bytes; F32 logits saved once. Bar = 1.5 x the base-vs-base floor, our usual rule.
  - Prompt lengths 2K / 32K / 120K. Each published layout is KL-checked against the same base.
  - llama.cpp verified retrieval only to 128K (64K with MTP, #35028's table). So beyond 128K the check is needle
    retrieval at 250K and 1M (Basalt's method).
- **G3 (the only speed measure, Ken Q1):** the PERF-3 row on each host, on our engine: 1/2/4 conversations, 8K/32K
  reads, TTFT under load, decode during a 65K read, resume, edits. Run per candidate layout; the fastest one that
  passes G2 becomes the host's default (Ken Q2). First rows become the family's floors (D-011). Published numbers
  (PolyStrata #872 on mortar's card) are targets only.
- **The load-based parity test (NEW-MODEL-CHECKLIST section 1)** on mangonel and mortar, clock-locked:
  - 4 conversations at ~30K / 100K / 250K decoding;
  - a 64K+ read arriving under 3 decoding;
  - a displaced conversation back;
  - a reload with all saved;
  - 10 minutes of tokens a minute and per-card busy %.
  - The comparison is production Qwen4 on QFN (our engine): mechanics (reads, restore, beside) and, for the
    model-switch decision ("no agent or Hermes default moves before this passes"), time-to-correct-answer (Ken 11-03
    rule), thinking on, 128K cap.
- **Correctness context.** Mistral's vLLM fork cannot run here (Hopper/Blackwell FP8 sparse-MQA kernels) and differs
  by design (FP8 W8A8). Basalt's published comparison against it (KLD 0.00601, top-1 97.32 %) is context only.

## 8. Upstream churn: what to take and when (Ken Q15)

- **llama.cpp.** 3ea58b12 (#35028 + #35052) is the read / compare reference, not built into Saguaro. Read #35025
  (GDP replay) for the rollback design. Watch #35124 (GDN vector loads) for ideas and #35129 as a gfx1201 hazard
  class. One re-pin before the G2 gate, to the newest commit with no NemoChonk fix in the 48 h after it; the CPU
  reference logits and the fixtures move together.
- **Basalt.** v0.9.0 now; its next tag when N1.1 starts (docs/models/mistral5.md, docs/precision/mistral5.md). Its
  open #3173 (placement-invariant expert arithmetic) is the rule our DS4 lane already keeps; #3196 (expert-slot leak)
  is a class to test for (NR8).
- **Strata #10138 / PolyStrata #872.** Read when merged or at N0.11, for the sm_61 and gfx1201 ideas. Do not depend
  on them.
- No Maya pin. Exact changes as they are, KL-check inexact ones. Never daily.

## 9. Flash (422B-A24B): lands WITH Nano (Ken Q10 revised 12-19)

"Let's plan the support to go in along side the smaller version, so folks can go either way at their discretion."
r2 planned Flash for a later 1.4.x bump; that is superseded. Flash is one family with Nano: the same jobs, the same
kernel libraries, the geometry read from each file's config (section 4F maps every job; section 3F carries the
numbers). What follows is what changed from r2's section 9 and what is still open.

- **Shape (verified against the files, 3F).** 92 sublayers = 52 GGUF trunk blocks: 40 GDP + 12 DSA mixers,
  36 MoE + 4 dense FFN sublayers; every DSA block carries a MoE FFN, 12 GDP blocks carry none; MTP = blk.52.
  Dim 5632; experts 1536 latent x 7168, 512 a layer, top-10 + 1 shared; decay lower bound -20 (`ssm.decay_min`);
  router bias in logit space (`router_bias_space`); indexer 8 x 128 (Nano: 4 x 128); MQA 32 query heads (Nano: 16).
- **Sizes (computed, 3F).** Experts 405.9 B params = 215.6 GB MXFP4 (11.70 MB an expert, up+down); dense ~16 B
  params (32 GB BF16, 17 GB Q8_0). Active ~24 B a token; decode traffic per layout 12.7-34.8 GB (3F table) -
  dense-dominated exactly as Nano, experts 10-21 % of a token.
- **Files (16 published, all read by header, 3F).** ggml-org MXFP4 233.3 / Q2_K 192.1 + MTP sidecar 9.4 + mmproj
  1.9; Xylolabs IQ1_S 91.7 .. MXFP4_MOE 233.3 (7 files, imatrix, early-block step-ups, no MTP, no mmproj);
  magnitudedev IQ2_XXS 124.7 / IQ3_XXS 175.5 / MXFP4 254.9 (MTP embedded) + MTP 6.5 + mmproj 3.4 (IQ4_NL/Q6_K/BF16
  layout). All Mistral 5 licence; only ggml-org's headers carry the licence fields (section 2).
- **Fit (6F).** mangonel holds every layout except the two that exceed its ~243 GB free NVMe (ggml-org
  MXFP4+MTP+mmproj 244.6; mag MXFP4+mmproj 258.3) - the disk question for Ken (QUESTIONS QF1), not an action.
  No host holds Flash with all experts resident: the RAM tier is primary everywhere (N1.3), mangonel's card cache
  ~18-25 % at MXFP4. mortar/Paul/Mac: stream-only rows with the D-041 warning, never refused, never a production
  default. ESTIMATE speeds per host in 6F; G3 replaces them.
- **Kernel formats (3F list).** Beyond nc-n0-7b's IQ2_XXS/XS/S + IQ1_S: IQ1_M, Q2_K (mixed up-MXFP4/down-Q2_K),
  Q3_K (+ MXFP4-bumped blocks), Q5_K, Q6_K, IQ4_NL, BF16 weights, per-block mixed-type expert maps (F5/F7).
- **Work (7F/7G).** Deltas F1-F12 = 27-45 agent-hours (~35 likely; estimates run ~10x high), riding the nc-n0
  queue and N1; one card round, mangonel only, ~12-20 h incl. the review round, after Nano's G2/G3 pass.
- **Open (QUESTIONS-nemochonk-flash.md):** QF1 mangonel disk; QF2 the G3 candidate set; QF3 stream-only hosts;
  QF4 magnitudedev's layout quirks (incl. its unidentified small `output.weight`); QF5 the Flash G2 KL base.

## 10. Risks

| # | Risk | Guard |
|---|---|---|
| NR1 | Dense BF16 traffic makes MXFP4+BF16 slow on T4 (estimate 24 tok/s solo) | the published Q8-dense quants measured in G2/G3 and taken as the default if faster and within the KL bar (Ken Q2); TP within a pair later |
| NR2 | GDP rollback bugs under MTP (both llama.cpp and PolyStrata shipped one) | N0.3 test: drafts vs no drafts identical at depths 1-3 with forced-wrong drafts and partial accepts |
| NR3 | Long-context correctness past 128K unverified by our reference | needle retrieval at 250K / 1M in G4 (Basalt's method); index-key int8 KL at 120K |
| NR4 | gfx1201 attention bug class (#35129) | ubatch / chunk 32-4096 sweep in the MQA parity tests on HIP |
| NR5 | Slower on RDNA4 without a tuned MIT kernel to start from | N0.11 against PolyStrata #872's published rows; G3 floors |
| NR6 | sm_61 build: our WMMA/MMA users assume sm_70+ | arch guards (QFN gdn_chunk.cu:253 pattern) + a P40-only dp4a/FP32 kernel set from the start; CUDA 12 CI cell (D-014) |
| NR7 | mortar RAM: MXFP4+BF16 ~47 GiB while a game runs | D-008 give-back, mortar default from G3 (IQ3_S+Q8 is ~34), experts never pinned |
| NR8 | Expert-slot double reservation (Basalt #3196 class) | the ledger's reconcile (MEM-3) catches it; the planner counts sessions once |
| NR9 | A published community quant changes or disappears (we make none) | setup records the file's sha256 and repo revision; the KL check runs per file; ggml-org files stay the primary |
| NR10 | A brief or review reads attribution-licensed code by mistake | the D-043 line in every brief; the review checks the cited sources |
| NR11 (r3) | mangonel's NVMe (~243 GB free) cannot hold the best-quality Flash layouts (MXFP4+MTP+mmproj 244.6; mag MXFP4+mmproj 258.3) | QUESTIONS QF1 (move a named model to ZFS - Ken's call, not an action); setup's `--plan` checks free disk against the file set before offering (N1.7/F11); until then the <=199 GB layouts carry mangonel |
| NR12 (r3) | magnitudedev's layout is outside the ggml-org pattern (IQ4_NL attn, Q6_K dense, BF16 embd/router/indexer, a small BF16 `output.weight` of unidentified role, MTP embedded AND a separate MTP file) | F2's loader test identifies every tensor before its files ship; unresolved -> offered with a warning, never refused (D-041); QUESTIONS QF4 |
| NR13 (r3) | MTP and mmproj availability differs per repo (ggml-org sidecar / mag embedded+separate / Xylolabs none; no Xylolabs mmproj) | N0.10/F8 handles all three topologies; no-MTP layouts disable drafts with a setup note; mmproj pairs cross-repo (same Pixtral tower, F10) |
| NR14 (r3) | published KL numbers are not comparable across repos (Xylolabs: llama-perplexity 160x512; magnitudedev: own forward-KL) and neither is our G2 | our bar is set on our own base (QUESTIONS QF5); published numbers are context/targets only (7G) |

## 11. Not done here

No code, no card time, no downloads beyond GGUF header range reads (Nano: ~25 MB + ~25 KB of one weight slice;
Flash r3: 26 x 32 MiB ranges - shard 1 and the last shard of each file - plus repo API/file-list/card reads).
Not verified, and left to the jobs above: the sm_61 build of any kernel (no CUDA 12 on this box); real speed on our
cards; the CPU time of the llama.cpp reference runs (Nano and Flash). Flash-specific disclosures (full list in
REPORT-nemochonk-flash-plan.md):
- **Middle shards of the 10 split Flash files (split.count 3-6) were not read** (the brief scopes headers to
  shard 1; the last shard was read too, to complete the non-expert tensor set). For ggml-org MXFP4/Q2_K and
  Xylolabs IQ1_M/IQ2_XXS the unread middle tensors are experts only (tensor counts close), so their type tables
  and traffic are complete; for the rest the middle also holds non-expert tensors and the 3F traffic rows are
  marked extrapolated. Expert types of unread middle blocks are assumed uniform with shard 1 / the last shard -
  true for ggml-org (all MXFP4 / up-MXFP4+down-Q2_K) and magnitudedev; for Xylolabs the documented step-ups are
  at the first MoE blocks (visible in shard 1), so the middle is assumed base-tier. N0.2's loader test enumerates
  every tensor of every full file before a layout ships.
- magnitudedev's small BF16 `output.weight` (46.1 M elements) is unidentified (NR12/QF4); its separate 6.5 GB MTP
  file's pairing (all three of its mains embed blk.52) is unexplained by the card.
- The Xylolabs/magnitudedev traffic figures marked "extrap." in 3F are block-role scalings of partial header reads,
  not full sums.
- PLAN-migration.md is not in this worktree, so the P3/P4/P5/MEM-3 ids in 4F/6F are cited by name as the Nano plan
  cites them.
- Published KL numbers were taken from the repos' cards/benchmarks as published; none was reproduced (Ken Q1).
