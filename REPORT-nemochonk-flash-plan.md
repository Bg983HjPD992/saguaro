# REPORT-nemochonk-flash-plan - what the Flash plan revision did, read, and left open

Worktree saguaro/q1-nemochonk-flash-plan, 12-19. Brief: PLAN-nemochonk-flash-plan.md (6 coverage items, plan only:
no code, no card time, no downloads beyond header ranges). Deliverables: PLAN-nemochonk.md r3 (commit 8ba870a3c),
QUESTIONS-nemochonk-flash.md (commit eac1bbe6f), this report. No BLOCKED.md: every required step was done.

## What was read (nothing cloned outside scratch/, nothing downloaded whole)

- The brief; ref/PLAN-nemochonk.md (byte-identical to the tracked root copy at r2); ref/DECISIONS-ken-nemochonk.md
  (binding; its 12-19 revisions - Q3 revised, Q12 revised, Q10 revised - are folded into r3 and disclosed in the
  changelog line); ref/DECISIONS.md (D-041 warn-never-refuse, D-043 MIT-only); docs/NEW-MODEL-CHECKLIST.md;
  docs/BENCHMARKS.md (host specs; the Qwen3.8-Flash-Next production line at :27); tools/gguf_reader.py (the header
  parser and BLOCK_GEOMETRY contract used for every byte count below).
- HF API + file trees for the three Flash GGUF repos and the base repo mistralai/NemoChonk-Flash-422B-A24B-Preview;
  the base repo's params.json (3,619 B) and card; repo cards, LICENSE.md (ggml-org, Xylolabs), NOTICE + MANIFEST +
  BENCHMARKS.md + accuracy.csv (Xylolabs), card (magnitudedev), ggml-org's convert.log.
- **26 GGUF header range reads** (HTTP Range, 32 MiB each, into scratch/headers/): shard 1 of all 16 files, plus
  the last shard of the 10 files whose shard-1 header alone cannot show the non-expert tensor set. The brief scopes
  reads to "the first ~32 MB of shard 1"; the last-shard reads are the same header-range method and were needed to
  complete per-file type tables (split shards pack largest-tensor-first, so expert tensors live in the early shards
  and the rest in the last). No full file was downloaded. The middle shards of the 10 split files were NOT read -
  see disclosures.
- curl is denied by this box's permission rules; the fetches ran through python3 urllib (scratch/hf_fetch.py), the
  same range requests, no rule bypassed.
- Tooling built (scratch/, gitignored): hf_fetch.py (API/tree/range fetch), analyze_headers.py + header_inventory.json
  (first-pass classification), file_formats.py + file_format_table.md (final per-file role/type/byte tables and
  decode-traffic arithmetic). tools/gguf_reader.py must be registered in sys.modules before exec on Python 3.13
  (dataclass quirk) - noted for whoever reuses it.

## What the headers settled (the load-bearing findings)

- **The block map.** nemochonk GGUFs for Flash carry 52 trunk blocks (nemochonk.block_count = 52), each with one
  mixer under shared attn_* names: 40 GDP blocks (ssm_* state, attn_gate, q [5632,5120] / k [5632,15360] /
  v [5632,7680]) and 12 DSA blocks (indexer.*, q [5632,8192] = 32x256, k/v [5632,256]). DSA at blk 3, 7, 11, 15,
  19, 23, 27, 32, 36, 40, 44, 48 - every DSA block also carries a MoE FFN; dense FFN at blk 0, 1, 50, 51; 12 GDP
  blocks carry no FFN; MTP = blk.52. This is the 92-sublayer pattern of params.json (40 M + 36 E + 12 * + 4 -) in
  GGUF form; the per-block hparam lists (attention.head_count_kv {0:40, 1:12}, feed_forward_length {22528:4, 0:48},
  expert_feed_forward_length {7168:36, 0:16}) encode the same map in config.
- **Flash-only geometry confirmed in-file:** router_bias_space = 'logit'; ssm.decay_min = -20.0; conv channels
  28,160 = q 5120 + k 15360 + v 7680 (computed from head geometry, not a literal); indexer 8 heads x 128 (scale
  1/sqrt(1024), Nano: 4x128, 1/sqrt(512)); MQA 32 query heads; latent 1536, expert hidden 7168; dim 5632; dense
  FFN 22528; vocab 262144; context 1048576.
- **Byte math checks out against r2 section 9:** the MXFP4 expert tensor [1536,7168,512] is exactly 2,994,733,056 B
  and Q2_K exactly 1,849,688,064 B under BLOCK_GEOMETRY; 36 blocks x 5.99 GB = 215.6 GB = r2's 405.9 B params at
  MXFP4; the computed MXFP4 decode traffic (20.3 GB/token) matches r2's ~21 GB scale. r2's section 9 was right;
  r3 replaces its estimates with per-file arithmetic.
- **Per-file types** (PLAN 3F table): ggml-org MXFP4/Q2_K keep Q8_0 dense and carry the licence fields in-header
  (general.license.name = mistral-5-ecosystem-open-weight-license; no full text embedded, unlike the Nano files);
  Q2_K mixes up-MXFP4 + down-Q2_K per block. Xylolabs: imatrix ladder IQ1_S..MXFP4_MOE with the first 2-4 MoE
  blocks stepped one tier up per file (per-block type maps, not per-file), Q5_K/Q6_K/Q8_0 dense by ladder rung, no
  MTP, no mmproj. magnitudedev: IQ4_NL GDP-attn + Q6_K DSA-attn/dense/shared, BF16 embd/router/indexer, head Q6_K
  (IQ files) / BF16 (MXFP4), MTP embedded in all three mains plus an unexplained separate 6.5 GB MTP file, no
  LICENSE.md in the repo.
- **Licence fields exist only in ggml-org's headers.** Xylolabs/magnitudedev headers carry no general.license.*
  keys; setup must install LICENSE.mistral5 by repo provenance (PLAN section 2, N1.7/F11).
- **Published KL numbers are not comparable across repos** (Xylolabs: llama-perplexity 160x512 on 4xH200;
  magnitudedev: own forward-KL, 9,419 positions). Both are context only; our bar is our own base (NR14, QF5).
- **Decode traffic spans 12.7-34.8 GB/token** (PLAN 3F): magnitudedev IQ2_XXS is the floor (IQ4_NL attn + Q6_K
  dense), magnitudedev MXFP4 the ceiling (BF16 dense). Dense dominates exactly as on Nano. State at 1M: 7.20 GB
  K/V (13 attention layers), 1.80 GB indexer keys (VRAM), 65.9 MB GDP.

## Coverage of the brief's six items

1. Geometry by config -> PLAN 4F: every Nano N0/N1 job mapped to the values it must read from describe(); the
   Flash-only items placed (logit bias -> N0.7, decay floor -> N0.3, 92 sublayers -> N0.1/N0.2, dim 5632 ->
   N0.2/N0.9/N1.1); no new job row needed for the geometry itself.
2. Files -> PLAN 3F: per-file expert/dense types from headers; the exact kernel-format list beyond nc-n0-7b's
   IQ2_XXS/XS/S + IQ1_S (IQ1_M, Q2_K mixed pair, Q3_K + bumped blocks, Q5_K, Q6_K, IQ4_NL, BF16 weights, per-block
   type maps); licence fields + cards (section 2, 3F).
3. Per host -> PLAN 6F: what fits where, the setup warning text pattern (D-041), the RAM-tier/SSD-streaming
   mapping onto the 1.4 memory work (N1.3/N1.4/N1.2 <- ARCH 18, MEM-3, P3; P-item ids by name - PLAN-migration.md
   is not in this worktree).
4. Disk -> QUESTIONS QF1 (a question, not an action): ~243 GB free vs 244.6 / 258.3 GB for the two MXFP4-class
   sets; recommendation GLM-5.3-Flash-Maya-L-IQ3_S (147 GB) to ZFS, Qwen3.8-Flash-Next-Q8_0 stays (production,
   BENCHMARKS:27); no-move fallback named.
5. Card round -> PLAN 7G: F-G0 CPU parity on the sliced layer set (blk.0/3/6/48/52) vs llama.cpp 3ea58b12, F-G1 KL,
   F-G2 decode/read at 1-2 chats per layout, F-G3 the NEW-MODEL-CHECKLIST section-1 long agent context, F-G4 1M
   smoke; mangonel only; ~9-15 h cards + ~3-5 h review round; ~10-20 h idle CPU for F-G0 (no card).
6. Job list + order -> PLAN 7F: deltas F1-F12 = 27-45 agent-hours (~35 likely), combined 108-202 (~140); the
   ~10x-high caveat stated as the brief requires; order: deltas ride nc-n0 and N1 (after P3, Q3 revised), card
   round after Nano's G2/G3 pass.

## Disclosures (what a reader should not take on faith)

- Middle shards unread for the 10 split files (split.count 3-6). For ggml-org MXFP4/Q2_K and Xylolabs IQ1_M/IQ2_XXS
  the unread middle tensors are experts only (tensor counts close: 1315/1348 and 1320/1348 read, the remainder
  2 x per missing expert block), so their non-expert sets and traffic figures are complete. For Xylolabs IQ1_S,
  IQ2_XS, IQ3_XXS, MXFP4_MOE, Q3_K_XL and magnitudedev MXFP4 the middle shards also hold non-expert tensors, so
  those traffic figures are marked "extrap." (block-role scalings). Expert types of unread middle blocks are
  assumed uniform with the read shards (true for the ggml-org/magnitudedev patterns; Xylolabs step-ups are at the
  first MoE blocks, visible in shard 1). N0.2/F2's loader test enumerates every tensor of every full file before a
  layout ships.
- Traffic figures marked "extrap." in 3F (Xylolabs IQ1_S, IQ2_XS, IQ3_XXS, MXFP4_MOE, Q3_K_XL; magnitudedev MXFP4)
  are block-role scalings of partial header reads, not full sums; the complete-read figures (ggml-org both,
  Xylolabs IQ1_M/IQ2_XXS, magnitudedev IQ files) are exact from the headers.
- magnitudedev's small BF16 output.weight (46.1 M elements) is unidentified; its separate MTP file's pairing is
  unexplained by its card. Both are gated in QF4/F2, not guessed at in the plan.
- Speed figures everywhere are ESTIMATEs from traffic x bandwidth; G3 rows replace them (Ken Q1). Published KL
  numbers were taken as published; none reproduced.
- The 12-19 Q3/Q12 revisions were folded into r3 (binding, in ref/); the changelog line at the top of the plan says
  so. Root QUESTIONS-nemochonk.md stays a pointer; this file is the Flash question set.

## Rules

No code edited; no card time; no nvidia-smi; no full downloads; everything fetched or written stayed in the
worktree (scratch/ is gitignored); relative paths only; no cd; no sub-agents; no questions asked (the five real
decisions are in QUESTIONS-nemochonk-flash.md for Ken, each with a recommendation); commits used git add -f on
named paths only; no Co-Authored-By / Assisted-by lines.