# REPORT-qwen4-kvstream-prefill.md

PLAN-qwen4-kvstream-prefill.md: does our Qwen4 engine's prompt read make attention read host-resident
K/V per query token (scoria's ~130 tok/s problem), and if so, port scoria's staging behind
SAGUARO_QSA_PF_STAGE (bit-identical, with the VRAM budget rule)? Source: thiefyzheng/scoria (MIT,
(c) 2026 WeiZheng Huang; ./ref/scoria-LICENSE, ./ref/scoria-DESIGN.md, ./ref/scoria-docs_EXP-KV-STREAM.md,
./ref/scoria-src_kernels_qsa_pf.h - idea from scoria). Base: int-1310d. No GPU: none run, none built,
no engine started, no nvidia-smi.

## 1. The answer: NO - and the reason it is already staged

During a prompt read our engine's attention NEVER reads host-resident K/V per query token. The
prompt path already implements exactly the staging scoria added (b2e5054, `SCORIA_PF_STAGE`): for a
streamed layer the whole prefix the chunk reads is copied from the authoritative host copy into a
VRAM staging pool with one bulk DMA per layer per chunk, the chunk's own cells are appended into
both copies, and the attention kernels then read the VRAM pool through an identity page table. A
read that reaches past what its loan staged is REFUSED, never served from host. There is therefore
no un-staged prompt-read path for SAGUARO_QSA_PF_STAGE to gate, and per the plan's "if no, REPORT
why not with file:line" this report is the deliverable. No code was changed.

### 1.1 What scoria does (the design checked against)

- ref/scoria-DESIGN.md:47-52 ("Long-context KV staging", b2e5054): with KV streaming, prefill
  attention reads every selected token outside the GPU hot-group cache from mapped host RAM, once
  per query token (~130 tok/s at 60K-250K). When that traffic exceeds the layer's whole K/V, rows
  [0, pos) are copied to a VRAM buffer with one SDMA copy and the attention reads it there (272 MiB
  at 262K int8, allocated after the prefill buffers if it fits; `SCORIA_PF_STAGE=0` disables it).
  Logits bit-identical; 16K 168 -> 3,672 tok/s, 130K 131 -> 1,364.
- The per-query-token host read itself, in the kernel: ref/scoria-src_kernels_qsa_pf.h:114-125 -
  `qsa_attn_pf` walks the selected tokens; on a hot-cache hit it reads the VRAM slot, on a miss it
  re-points `kp8`/`vp8` at `C.H_K8`/`C.H_V8` - the mapped host pointers - and the WMMA tile loads
  read host memory inside the attention loop (ref/scoria-docs_EXP-KV-STREAM.md:6-12: the full K/V
  sits in `hipHostMallocMapped` memory; "a slot collision reads straight from mapped host RAM").

### 1.2 What our engine does instead (the evidence chain, file:line)

All paths in engines/qfn (the qfn engine serves the Qwen4 pack - `geo::kQwen4` is set at load,
src/program/generate.cpp:262-268 - and Flash-Next through the same QSA prompt path).

1. **When host K/V exists** (the plan's three configs): `--kv-resident N` (the setup writes 32768
   on low-VRAM boxes, docs/FEATURES.md:154-157; help text src/program/generate.cpp:1190-1192)
   makes `kv_plan` put a QSA layer in mode 1 - streamed - exactly when the resident pages are fewer
   than the context's ("past the VRAM K/V budget"): src/core/layer.cpp:1553-1572 (`if (r < p.pages)
   { p.mode = 1; ... }`, layer.cpp:1568). The authoritative K/V then lives in pinned,
   device-mapped host RAM (`KvHostPools`, include/strata/kernels/kv_stream.hpp:30-42; allocated by
   `kv_host_alloc`, src/core/layer.cpp:643-680 - cudaHostAlloc(Mapped) or, under WSL2,
   cudaHostRegister of anonymous memory). The elastic variants (SAGUARO_KV_HOST_ELASTIC,
   SAGUARO_KV_RESIDENT_ELASTIC, SAGUARO_KV_VRAM_ELASTIC; layer.cpp:684-712,
   generate.cpp:6674-6681) pin/back the host copy and the resident VRAM window as the conversation
   grows - they change WHERE the bytes live, never who reads them during a prompt read (below).
2. **The prompt path stages the prefix before it attends**: src/prefill/prefill.cpp:4509-4511 -
   "KV streaming: this layer's cells [0, p0) come in from the host copy to the staging pool, and
   the chunk's cells go to the host copy, the staging pool, and the VRAM slots of resident blocks"
   (`const bool staged = st.kv_mode == 1;`). The stage is `kv_stage_blocks_from_host`
   (prefill.cpp:4558-4566), commented in-tree as "the per-chunk prefix stage - the largest host
   READ in the engine (a split memcpy over every array's [from_block, p_blocks))" - and it is a
   bulk DMA, not a kernel read: src/kernels/cuda/kv_stream.cu:301-309 splits the copy into
   `cudaMemcpyAsync` runs (`memcpy_async_split`, include/strata/kernels/split_copy.hpp:23-38, so no
   copy spans two elastic registration pieces). The header documents the call as "the prompt
   path's staging of one layer. Not capturable (DMA)" (kv_stream.hpp:124-127). A side-stream
   prefetch (prefill.cpp:3997-4040, `kv_prefetch_after`, staging enqueued at 4021-4026) starts the
   NEXT QSA layer's prefix copy while the current layer computes, so the DMA overlaps compute -
   scoria's staging has no equivalent overlap.
3. **The chunk's own cells go to both copies**: the append writes the host copy and the staging
   pool in the same call (prefill.cpp:4598-4632: `kv_append(..., mirror ? &hk : nullptr, staged ?
   &sk : nullptr)` / `kv_append_q4(..., host_w, staged ? stg : nullptr)`), so after the append the
   VRAM pool holds exactly the bytes [0, p0+T) the chunk's attention will read. (HIP-only
   SAGUARO_KV_HOST_DMA=1 inverts the append's host write into one DMA back, `kv_unstage_to_host`,
   prefill.cpp:4581-4591, 4628-4631 - still a bulk copy, still not an attention read.)
4. **Attention reads VRAM, through an identity page table**: prefill.cpp:4800-4801 -
   `const QsaAttnPools pools = staged ? pools_of(*stg, m.ident_table) : core::qsa_attn_pools(st);`
   and the three prompt attention kernels are called with those pools (prefill.cpp:4811-4825:
   `qsa_prompt_attn_batch`, `qsa_pattn_batch`, `qsa_decode_attn_batch`). `pools_of` (prefill.cpp:
   1200-1206) pairs the staging pool's pointers with `m.ident_table` - a cudaMalloc'd identity
   table (prefill.cpp:1815-1823). The kernels resolve every cell through `p.page_table[cell /
   page_size]` (e.g. src/kernels/cuda/qsa_prompt_attn.cu:247, 361, 778) - here always the VRAM
   staging pool. The host copy is NEVER passed to an attention kernel: the production callers of
   the attention kernels are prefill.cpp:4811-4824 (prompt, staged), src/core/layer.cpp:3991
   (the decode graph, after `qsa_kv_resolve`, layer.cpp:3725-3734), src/core/mtp.cpp:1356-1357,
   1964 (the drafter's ring, VRAM slots, static table) and src/core/verify.cpp:2254-2326 (after
   `qsa_kv_resolve`) - every one reads VRAM pools/slots.
5. **A read the pool cannot cover is refused, never read from host**: prefill.cpp:3944-3958 -
   "the K/V staging holds the cells its loan was laid out for: a segment reaching past them is
   refused, never read" (`kRefusalStagingHold` / `kRefusalLoanShort`); on an elastic conversation
   the guard also checks what the session is BACKED for (`check_backed`, prefill.cpp:3945-3951,
   P124e round 8 - "cells past the backed end have addresses but no memory: an index into them
   faults, it does not refuse").
6. **The staging pool is always VRAM, and the VRAM budget rule is the loan**: `take_stage`
   (prefill.cpp:1183-1192) carves the pool for a streamed state out of the prompt path's borrowed
   region (or its own cudaMalloc under SAGUARO_KV_STAGE_OWN, prefill.cpp:1140-1144; a spill take
   is a cudaMalloc too, `Alloc::take`, prefill.cpp:574-602) - never host memory. Sizing is the
   read's reach with headroom (`stage_cells_for`, prefill.cpp:2147-2158) or, for an elastic
   conversation, backed cells plus the one grow step (`stage_cells_elastic`, prefill.cpp:2160-2170;
   the serve path prices and re-lends loans with it, generate.cpp:20147-20157, 20193-20200), and
   `bytes_needed` counts the pool into the loan (prefill.cpp:2948+). A pool that does not fit fails
   the layout with "device buffers for a chunk of N tokens do not fit" (prefill.cpp:1848-1858,
   2095-2103) - the read errors out; there is no host-read fallback anywhere. This is the engine's
   answer to scoria's "allocated after the prefill buffers if it fits": the staging is priced INTO
   the same budget as every other prompt buffer, and the refusal guard makes the fit check total.
7. **Who does read the host copy, then**: only bulk copiers and the keep's verification -
   `kv_stage_blocks_from_host` (the prompt stage, above), the decode resolve's `copy_kernel`
   (kv_stream.cu:169-181: one block per CUDA block, 16 B per thread, host -> VRAM slot, queued by
   `kv_stream_resolve` BEFORE attention and inside the captured graphs, kv_stream.hpp:8-17),
   `kv_ring_restore` (the drafter's resume refill, kv_stream.cu:283-294), and the opt-in
   read-prefix keep's one-block fingerprint check (`kv_host_block_match`, prefill.cpp:3500-3501,
   4633-4644; SAGUARO_KV_PREFIX_KEEP, default off, prefill.cpp:1150-1157). Even the DECODE
   attention never reads host per token: a block the resolve could not make resident (overflow,
   "never happens with a legal n_slots", kv_stream.cu:145-146; kv_stream.hpp:105-110) keeps page
   -1 and its cells are MASKED (score -FLT_MAX, weight 0) instead of being read
   (src/kernels/cuda/qsa_decode_attn.cu:193-201, 643-651) - unlike scoria, whose decode misses
   read mapped host memory directly (ref/scoria-docs_EXP-KV-STREAM.md:10, 64).

### 1.3 This staging is the engine's own, and predates the question

- 0616dfb74e "KV streaming for the QSA layers (engine 0.1.5)" (2026-09-27) introduced the prompt
  path's staging with the comment "one layer's whole K/V, staged from the host copy per layer and
  chunk (identity layout)" - the same design scoria's b2e5054 later added.
- 1644719418 "KV streaming: the prompt path stages the K/V its reads reach, not the whole
  --max-context" (reach-based sizing, SAGUARO_KV_STAGE_REACH).
- e0003152b2 (2026-11-20) "the read-prefix keep" (SAGUARO_KV_PREFIX_KEEP: a read keeps each QSA
  layer's staged prefix on the card across its chunks and copies only what is new - beyond scoria,
  which re-copies rows [0, pos) per chunk).
- 6e6efd1d96 (P125z2 review #11 FIX-FIRST 1) hardened the staging enqueues against the host
  give-back gate and names the per-chunk prefix stage "the largest host read in the engine".
- P125z2 added the side-stream prefetch (prefill.cpp:3997-4040) and SAGUARO_KV_HOST_DMA.

So the plan's "port the staging behind SAGUARO_QSA_PF_STAGE" has nothing to port: the switch would
gate a path that does not exist. The engine's equivalents of scoria's knobs: `--kv-resident`
(whether host K/V exists at all), SAGUARO_KV_STAGE_REACH=0 (stage the whole --max-context instead
of the read's reach), SAGUARO_KV_PREFIX_KEEP (skip re-staging what already matches),
SAGUARO_KV_STAGE_OWN (A/B arm). Scoria's conditional ("when that traffic exceeds the layer's whole
K/V") has no counterpart because the engine always stages the read's reach - see open question 1.

### 1.4 Bit-identity

The port would have required bit-identical logits. The existing staging is bit-identical by
construction: it is a byte copy (DMA), so the prompt attention reads exactly the bytes a fully
resident pool would hold - there is no reassociation, no rounding, no masked-cell difference on
the prompt path (the refusal guard refuses rather than degrade). The engine's own parity test
asserts the streamed readers see exactly the resident values: src/kernels/kv_stream_parity.cpp:5-8
("the attention outputs are BITWISE equal (the streamed readers see exactly the resident values)"),
for INT8, FP16, Q4_0 and K8V4 pools, plus the residency-map consistency and the ring restore
(kv_stream_parity.cpp:9-13). (A GPU test; not run here - section 4.)

## 2. What changed

Nothing in the tree. No code, no docs, no env switches: SAGUARO_QSA_PF_STAGE appears nowhere in
the tree (grep: only this plan and this report name it) and there is no un-staged prompt-read path
for it to gate. The only file written is this report (force-added past the shared info/exclude
that names it, the house way).

## 3. Files

- Written: REPORT-qwen4-kvstream-prefill.md (this file).
- Read (evidence, all in engines/qfn unless noted): src/prefill/prefill.cpp, src/kernels/cuda/
  kv_stream.cu, include/strata/kernels/kv_stream.hpp, include/strata/kernels/split_copy.hpp,
  src/kernels/cuda/qsa_decode_attn.cu, src/kernels/cuda/qsa_prompt_attn.cu,
  include/strata/kernels/qsa_prompt_attn.hpp, src/core/layer.cpp, include/strata/core/layer.hpp,
  src/core/session.cpp, src/program/generate.cpp, src/kernels/kv_stream_parity.cpp,
  src/basinkv/basinkv.hpp (checked and set aside: the opt-in BasinKV offload, off by default and
  not wired to the QSA layers), CMakeLists.txt; docs/FEATURES.md; ref/scoria-DESIGN.md,
  ref/scoria-docs_EXP-KV-STREAM.md, ref/scoria-src_kernels_qsa_pf.h.
- Git history read: 0616dfb74e, 1644719418, e0003152b2, 6e6efd1d96.

## 4. Tests run and their results

None. The plan names no test module (its deliverable for the "no" branch is this report), no code
changed, so there was nothing to build or run; per the run's rules only plan-named modules would
have been run anyway. No GPU binary was built, run, or loaded; no nvidia-smi; the working tree was
already clean (git status empty) and stays clean apart from this report.

## 5. GPU owed to the manager (none run here)

- kv_stream_parity (engines/qfn/CMakeLists.txt:1756-1759): the bitwise streamed-vs-resident
  equality and the residency-map/ring checks - the empirical underpinning of section 1.4.
- qsa_prompt_attn_parity (engines/qfn/CMakeLists.txt:776-778): the prompt attention kernels' pool
  reads (the tensor-core kernel's bounded difference vs the decode kernel is its own, pre-existing
  question - include/strata/kernels/qsa_prompt_attn.hpp:16-17).
- An end-to-end A/B on a card, which is what would actually confirm this report's claim under
  load: a long prompt read on a streamed config (--kv-resident, e.g. the setup's 32768) with
  SAGUARO_KV_PREFIX_KEEP=0 and =1, watching the engine's own KV-staging line (one per read: bytes
  copied host->VRAM, stream ms, layer passes, what the keep saved - prefill.cpp:1101-1114, emitted
  at the read's end) - the host traffic should scale with the prefix bytes (bulk DMA), not with
  the query count, and the prompt tok/s should not show scoria's ~130 tok/s long-context collapse.
- The refusal check: a loan sized below a read's reach should error with kRefusalStagingHold
  (prefill.cpp:3952-3956) rather than slow down - a serve-side test of the guard in section 1.2.5.
- (Optional) SAGUARO_KV_HOST_DMA=1 on HIP: the unstage DMA path (prefill.cpp:4628-4631).

## 6. Open questions

1. Scoria's staging is conditional - it copies to VRAM only "when that traffic exceeds the layer's
   whole K/V" (ref/scoria-DESIGN.md:49) - while ours is unconditional for a streamed layer (the
   whole read reach, every chunk, unless the keep skips it). For a SHORT read on a small resident
   window the bulk DMA could in principle cost more than per-token host reads would; the engine's
   design answers that with the loan sizing (the pool is priced into the budget and the read is
   refused if it does not fit) rather than a traffic heuristic. Whether a scoria-style heuristic
   would ever win on a card is unmeasured here (GPU owed, section 5).
2. The decode-path overflow mask (qsa_decode_attn.cu:193-201): cells of a block the resolve could
   not make resident are masked, which differs from a fully resident run's output - by design
   "never happens with a legal n_slots" (kv_stream.hpp:105-110: n_slots must hold one call's
   distinct blocks). Out of the plan's prompt-read scope; noted for completeness, and the counter
   (kv_stream_counters, kv_stream.hpp:150-155) would show it if a config ever broke the bound.
3. SAGUARO_KV_PREFIX_KEEP defaults off (prefill.cpp:1150-1157): with it off, every layer of every
   chunk re-stages the whole prefix into the one shared pool (still bulk DMA, still VRAM reads,
   still correct - just more PCIe traffic than the keep saves). Whether the keep should default on
   for long reads is a measurement question (GPU owed).
4. The plan's switch name SAGUARO_QSA_PF_STAGE is free (named nowhere in the tree) should a future
   prompt path ever skip staging; today adding it would mean adding a switch that turns OFF
   nothing.
5. Metal: the question does not arise there - the Mac path has no host/streamed K/V (the Metal
   branch of Prefill::init, prefill.cpp:1659-1672, runs the unified-memory window; the kv_stream
   references under engines/qfn/metal are link stubs only).
6. The plan's parenthetical "(QSA layers, host K/V on low-VRAM configs and past the VRAM K/V
   budget, elastic K/V)" was read as the three configs under which host K/V exists, and each was
   traced through the same prompt path (section 1.2.1): --kv-resident on a low-VRAM box, a context
   past the resident window (kv_plan's `r < p.pages`), and the elastic host/window growth. No
   config was found under which a prompt read takes a different attention path.