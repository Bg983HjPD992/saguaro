# REPORT-moe-down-sum.md - moe-down-sum: Avalon BRIEF 4's prefill expert down, ported off-card

PLAN-moe-down-sum.md carried out on branch saguaro/q1-moe-down-sum (worktree of /data/llm/maya). BRIEF 4 of
ref/REPORT-up-avalon.md (section 6): the prompt path's expert down - FP16 down rows first (Avalon f0ba896), the
summed down behind a gate (Avalon b7d8f5a / e09e775 / 3370955 / b8eb909), exactness and VRAM saved per the brief,
CPU tests where possible. No GPU, no engine run, no nvidia-smi: every card check is listed for the manager below.
Commits: 9f67af6d30 (the switch), fc3337088f (the notes), 234bf4f0a4 (the per-shape entry points + the full-build
link). PLAN-moe-down-sum.md and ref/ stay untracked (the shared info/exclude names them; the house way - the
BRIEF's four attachments are in ref/ on disk: ggml.c :3511-3545, llama-graph.cpp :2533-2585, ggml-cuda/mmq.cuh,
moe-weighted-reduction.cu; the credit is in NOTICE.md, Avalon MIT, no code copied).

## 1. What the switch does - SAGUARO_PF_DM_F16 (new, =1 on, default off)

The prompt path's expert-down rows (Dm, T x K x N - ~626 MB at a 9536-token chunk on Qwen4 (K=8, N=2048):
9536 x 8 x 2048 x 4 = 625 MB, the BRIEF's figure) were FP32, a transient competing with the expert cache on 16 GB
cards. With the switch they are kept as FP16 (Dm16, half), and the down products - the pinned llama.cpp MMQ writes
FP32 only, and mmq.cuh is not ours to patch (the SAGUARO_MMQ_TAB scheduler hash refuses a modified one,
engines/qfn/CMakeLists.txt:2475-2501) - run in batches into an FP32 staging buffer, each batch's rows converted
into Dm16 as they land, and the combine reads the FP16 rows.

- **The buffers** (carve, prefill.cpp): Dm16 (T x K x N uint16) replaces Dm; Dm_s, the staging, dm_stage_rows(T) =
  max(1, T*K/8) rows - a typical 16-expert group at 128 experts (T x K x 16 / n_expert = T*K/8); dm_ids, the batch
  row map (T x K + the MMQ ids pad, as ids_identity); dm_split, the slice-bounds pair. Qwen4 at T=9536: Dm16 313 MB
  + staging 78 MB + the map ~0.3 MB = ~391 MB against the FP32 Dm's 625 MB - ~234 MB (37 %) freed back to the
  expert cache's loan (more slots); at T=8192, ~201 MB. The loan prices it: moe_set_bytes takes the dm16 flag and
  bytes_needed_impl passes the same pure decision (dm16_chunk(T, src)) - the two cannot disagree, and the pricing
  direction stays the safe one (over-count) if a peer were set between pricing and carving.
- **The decision** (dm16_chunk): the env, and none of the paths that need Dm whole in FP32 - not a fused layout
  (fused_layout), not the WMMA tiles (pf_wmma declines the chunk; opt-in SAGUARO_PF_WMMA), not a --peer-device box
  (core::peer_portable(), set from o.peer_device before any allocation, generate.cpp:3967), no fo layer (a fo layer
  - no MMQ, the fused kernels cover its formats - would be left without an expert path once the fused path is forced
  off). A DM_F16 chunk also forces the fused int8 prompt kernels off per layer (fused_l &= !m.dm16 - they write a
  layer's rows in one launch, no batch-local row map); the peer's prompt share is a named error (backstop; the box
  declines already).
- **The batches** (the group's down, prefill.cpp): a group of the staging's rows or fewer runs as one product with
  the identity row map (the common case at 128 experts). A bigger group's experts pack into whole-expert batches of
  the staging's rows or fewer (the group bounds at the batch's first expert - the group-local bounds array already
  on the device - the weights striding with the expert index as the MMQ launch expects); an expert of more than the
  staging runs as row slices (the bounds pair dm_split, up through the pinned ring, #1996's shape). A batch's rows
  land at the staging's head, so an oversized group uploads its row map once (dm_ids: group-local row -> the batch's
  staging row, through the pinned ring too); total_rows stays the group's nr - it is the row count Hq was quantized
  with and the q8_1 layout's row stride (mmq.cuh's by0 = y + ncols_y * ...; the batch's own count would address the
  wrong activations) - and the grid's column bound comes from the batch's max_rows (ncols_max), which covers every
  unit in both the compact and the plain ntx shapes. SAGUARO_MMQ_DIRECT's pointer table rides along (the batch's
  experts' addresses, sub-table per launch); the dp4a tiles take the same tables.
- **The conversion** (kernels.cu): dm_rows_to_f16 - four values per thread, one float4 load, one uint2 store,
  through hf_sat, the house funnel (saturated at +-65504 as sums_to_f16 and every other FP16 image; a NaN stays
  NaN). Avalon's GEMM stored plain FP16 (hardware RN, inf past 65504); the house choice saturates - a difference
  the KL gate weighs (open question 4).
- **The combine** (kernels.cu): moe_combine16 - the same k order and the same expression as moe_combine over the
  FP16 rows, each widened as it is read; moe_combine4_16_kernel is bitwise moe_combine4_kernel's twin over uint2
  loads (the alignment dispatch as moe_combine's, plus N % 8 for the row stride), the scalar kernel for the rest;
  row_sd (NVFP4's s_down) applied as it is. Both through the per-shape entry points (STRATA_PREFILL_KERNELS_API's
  KGX lines - kernels.cu is compiled once per shape, core/kernel_geo.hpp; 234bf4f0a4).
- **The other Dm writers**: the non-MMQ gemm fallback (per expert, plain GEMM row splits through the staging) and
  the CPU pool's rows (staging-sized chunks, H2D then convert) go the same way; SAGUARO_DBG_NAN's Dm check reads
  the half patterns (Inf/NaN bits - hf_sat stores no Inf from a finite value).
- **Exactness: no** - the rows round to FP16 (their class of number: Avalon's KLD "rounding only", better than the
  fusions switched off, llama-graph.cpp:2536-2538). Opt-in; the card A/B + the KL gate decide the default (the
  SAGUARO_PF_FUSED_SM75 precedent, CHANGELOG 0.1.31's entry). Off (the default): the FP32 Dm byte-for-byte the
  path it was - every new branch hangs off m.dm16, and the default chunk never takes it.
- **The summed down (BRIEF 4 step 3) is not ported** - per the BRIEF's own gate ("ONLY if (2)'s measurement shows
  the rows are still the binding cost"; the measurement is the manager's, step 1 below) and because it needs the
  summed MMQ the pinned mmq.cuh lacks: ref/mmq.cuh shows the shape (sum_w / sum_n_used / sum_first, mmq_summed_store
  - the weighted per-token sum accumulated in the down launch, the [n_embd, K, n_tokens] product gone; their
  compute buffer 2636 -> 2180 MiB at -ub 9536, prefill +1-3 %, the atomic-add variant run-varying in the last
  bits). SAGUARO_PF_DOWN_SUM is therefore not read yet (the switch the BRIEF names "if ever"); a port would ride
  the overlay mechanism's shape (SAGUARO_MMQ_TQ_OVERLAY shadows mmq.cuh for strata_mmq, CMakeLists.txt:2449-2457)
  or a pin bump, and the SAGUARO_MMQ_TAB hash guard would have to be re-keyed.

## 2. Files

- engines/qfn/src/prefill/prefill.cpp - dm_f16_wanted / dm_stage_rows / dm16_chunk; the Impl's Dm16 / Dm_s /
  dm_ids / dm_split / dm16 / dm_ids_host; carve's allocation + the one-time start line; moe_set_bytes' dm16 price;
  bytes_needed_impl's price; fused_l's decline; the peer backstop; the group's batched down + the row map + the
  slice bounds; the gemm fallback's and the CPU pool's staging; moe_combine16 at the combine; bad16 at the debug.
- engines/qfn/src/prefill/kernels.cu - dm16_convert_kernel + dm_rows_to_f16; moe_combine16_kernel +
  moe_combine4_16_kernel + moe_combine16; the two KGX entry-point lines.
- engines/qfn/include/strata/prefill/kernels.hpp - the two declarations.
- serve/env_switches.py - regenerated (tools/gen_env_switch_table.py; the scan picks the new read; 1896 switches).
- CHANGELOG.md - the 1.3.10 entry; NOTICE.md - the Avalon credit (freriadoc/Avalon's summed-down MoE work,
  BRIEF 4's commits b7d8f5a / e09e775 / 3370955 / f0ba896 / b8eb909, MIT; the ref/ copies attached, no code copied).

## 3. Tests run and their results (CPU only; one at a time)

- `python3 tools/gen_env_switch_table.py --check` - rc 0 (the table is what the scan gives; SAGUARO_PF_DM_F16 in it).
- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_legacy_env_warn` - 13 tests OK (the table-current
  cases, the warning, the migrate round-trips).
- Build (no card touched - nvcc only): the standalone CUDA sm_75 configure (cmake -S engines/qfn -B
  scratch/build-dmf16 -DSAGUARO_ENABLE_CUDA=ON -DSAGUARO_GGML_DIR=scratch/llama.cpp -DCMAKE_CUDA_ARCHITECTURES=75
  -DSAGUARO_BUILD_TESTS=OFF; nvcc 13.1, ninja, -j 36; scratch/llama.cpp = the pinned 3cf03257f shallow-cloned -
  the disclosed deviation from FetchContent, int-1310d's precedent; third_party/llama.cpp is not in this worktree):
  strata_prefill rc 0, then the full default target - the saguaro-qfn executable links, rc 0. Zero warnings in
  prefill.cpp / kernels.cu / kernels_qwen4.cu (the tree's 274 warning lines are the baseline's, other files). The
  first full-build link caught the missing KGX entry points (234bf4f0a4); the static library had linked without
  resolving, the executable did not.
- The batch plan's one bug found by review before the build: a full open batch must close before the next expert
  joins it (the staging overflow) - fixed in 9f67af6d30's tree before the commit.

## 4. GPU work owed to the manager (nothing run here)

1. **BRIEF step (1) - the Dm measurement on mortar**: the switch's share of the prefill's transient allocation at
   8K/32K chunks (the region/loan bytes, the start log's figures, on vs off) and the expert-cache slots it costs
   (the slot delta). The plan's numbers to beat: ~234 MB freed at T=9536 (section 1), the BRIEF's "the freed VRAM
   is expert-cache slots (more hits) + +1-3 % prefill".
2. **The parity/quality gate**: top-1 agreement + KL of the DM_F16 path against the FP32 path on our packs (the
   SAGUARO_PF_FUSED_SM75 precedent). The default flips only on this gate.
3. **The batched products' parity** (mmq_qwen4_parity.cpp's discipline): a group run as batches (the oversized path
   - force it with a skewed prompt, or lower the staging) against the one-launch group product. Note for the
   tester: the batch's grid differs from the group's (ntx from the batch's max_rows), so the stream-k fixup's
   partial-sum order can differ in the last bits - bound it at the rounding level; the FP16 conversion's rounding
   dominates the difference anyway (the KL gate is the judge).
4. **compute-sanitizer on the dm16 path**: the batched products' ids tables (the pad reads past a group's last row
   - IDS_PAD's shape, moe_mmq.hpp:92-97), the staging bounds, the slice-bounds uploads.
5. **The card A/B**: prefill tok/s at 8K/32K reads + the cache-slot delta + the free VRAM during the read, on vs
   off, with the KL gate. Boxes: mortar (BRIEF's box; gfx1201 - the HIP compile first, item 7) and mangonel (4x
   T4, sm_75 - this build's architecture); note dm16 needs the single-GPU prompt path (a --peer-device box
   declines), so mangonel runs it per-card, not on the 4-card peer config.
6. **The A/B's arms must be like-for-like**: a DM_F16 chunk forces the fused int8 prompt kernels off - the baseline
   arm should run SAGUARO_PF_FUSED=0 (or measure the fused-vs-grouped difference as its own arm), else the
   comparison confounds the FP16 rows with the fused path's own numerics and speed.
7. **The HIP (gfx1201) compile** of the new kernels (moe_combine16 / dm_rows_to_f16 use the same FP16 intrinsics
   as moe_combine_peer16_kernel - expected clean; owed like the other branches', the hc-fuse branch's included).
8. **The skewed-routing watch**: the batch rate on real prompts (oversized groups -> extra launches + the row-map
   uploads through the pinned ring) and the staging size's fit - T*K/8 is fixed; a pack whose n_expert is not 128
   shifts the typical group (n_expert=60: groups ~2x the staging -> most groups batch; n_expert=256: under it).

## 5. The card plan (the PLAN's ask: reads at 8K/32K, VRAM, KL)

- **Reads**: 8K and 32K prompt reads per card (mortar gfx1201 after item 7; mangonel's T4 with this build's sm_75
  image): prefill tok/s, the first token's TTFT, switch off (the fused-matched baseline, item 6) vs on; the
  start-log line ("saguaro prefill: SAGUARO_PF_DM_F16: ...") as the on-arm's witness.
- **VRAM**: the loan's bytes at the chunk's size (bytes_needed's figures, on vs off - the ~234 MB at T=9536 /
  ~201 MB at T=8192 above), the expert-cache slot delta, and the free VRAM during the read (cudaMemGetInfo's
  figures at the chunk's peak) - the 16 GB card story (mortar's 16 GB; the BRIEF's "the freed VRAM is expert-cache
  slots (more hits)").
- **KL**: top-1 agreement + KL against the FP32 path's answers on the pack's checkable questions (the house
  quality-gate shape); the batched-product parity bound (item 3) and compute-sanitizer (item 4) before the answers
  are judged.
- **Verdict**: the switch's default flips only on the gate (numerics-changing, opt-in - the
  SAGUARO_PF_FUSED_SM75 precedent). Then BRIEF step (3): only if the Dm measurement shows the rows are still the
  binding cost, port the summed down (section 1's blockers) behind SAGUARO_PF_DOWN_SUM - Avalon's figure for the
  class: their compute buffer 2636 -> 2180 MiB, 19k prefill +1-3 %, the KLD "rounding only"; their atomic-add
  variant run-varying, which our parity culture must weigh (their answer: the KLD says rounding only).

## 6. Open questions

1. **The fused interaction**: a DM_F16 chunk runs the fused kernels' layers on the MMQ grouping path - the A/B's
   confound (item 6), and whether a later port composes the two (fused::experts would need a batch-local or staged
   write - a kernel change in moe_fused*.cu) is unmeasured.
2. **The staging's size**: T*K/8 fixed - adaptive to n_expert (T*K*16/n_expert, the typical group) would cut the
   batch rate on small-n_expert packs and the freed VRAM on large ones; the batch rate on real routing decides
   whether it is worth a knob.
3. **The peer path + dm16**: v1 declines a --peer-device box; extending it means converting the peer's rows (or
   sums) into Dm16 - a moe_combine_peer16 twin over the FP16 Dm, and the peer's own Dm_b buffers priced.
4. **hf_sat vs Avalon's plain store**: saturation at +-65504 (the house funnel) against hardware RN's inf past it
   - the KL gate weighs it; the house precedent (sums_to_f16, the KV append's q8_1_finite) is saturation.
5. **NVFP4 w4a4 and APR under dm16**: analyzed safe, untested on a card - the w4a4 y_scale is indexed by the
   group-local row (offset_y_scale = 0 with ids set, += col_low, mmq.cuh:1167-1204), which the batches keep;
   APR's had_d rotates H before the product, upstream of the staging.
6. **The summed down's go/no-go** (BRIEF step 3): after the Dm measurement; the blockers are section 1's (the
   summed MMQ, the tab hash, the overlay-or-pin route).
7. **Volta / the WMMA tiles**: pf_wmma() declines the chunk (the tiles write Dm whole per group with no row map);
   a Volta box that needs the VRAM relief would need the tiles' batched shape (gemm_iq_f16_grouped takes no ids -
   shifted bounds would move the H rows with them).
8. **The per-batch launches' overhead** on skewed routing (the grid re-derivation, the stream-k fixup per batch,
   the row-map uploads): measured by the A/B's batch-rate figure (item 8), not yet known.