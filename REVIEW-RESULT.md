# REVIEW-RESULT.md - review of 44f08f4131 (REPORT-qwen4-kvstream-prefill.md)

VERDICT: MERGE-WITH-NITS

Reviewed `git diff aaf9e5805a68cb598fca0620db7a5a79ad56b708..HEAD` (base aaf9e5805a = int-1310d,
matching the plan's "Base: int-1310d") against PLAN-qwen4-kvstream-prefill.md and
REPORT-qwen4-kvstream-prefill.md. Read-only review; no code edited, nothing else committed.

## 1. What the diff is

One commit, 44f08f4131, adding one file: REPORT-qwen4-kvstream-prefill.md (217 lines). `git diff
--name-status` shows exactly `A REPORT-qwen4-kvstream-prefill.md`. The deliverable is the plan's
"if no, REPORT why not with file:line" branch: the coder traced the prompt path and found the
staging scoria added already exists in-engine, so `SAGUARO_QSA_PF_STAGE` would gate nothing.

## 2. Brief's checklist

- **Correctness bugs**: no code changed, so none possible in the tree. The report's central claim
  was verified against the code (section 3 below); it holds.
- **Feature OFF = byte-identical**: trivially satisfied - the diff touches no code path.
  `git diff aaf9e58..HEAD -- serve/ engines/ src/ tools/` is empty (0 lines).
- **Locks / threads / stdout interleaving**: nothing added; the only change is a markdown report.
- **Generated file serve/qfn_engine.py**: unchanged (not in the diff; `git diff -- serve/` empty).
- **Tests really exercise the change**: no code change and the plan names no test module (its "no"
  branch deliverable is the report itself), so there was nothing to run; the report says so
  (REPORT section 4) and lists the GPU tests owed to the manager (section 5: kv_stream_parity,
  qsa_prompt_attn_parity, the end-to-end staged A/B, the refusal check, HIP SAGUARO_KV_HOST_DMA).
  Consistent. No GPU binary was built or run during this review either; no CPU-testable module is
  named by the plan.
- **No paths outside the repo, no secrets**: the report cites only in-repo relative paths
  (engines/qfn/..., docs/FEATURES.md, ref/scoria-*). No absolute paths, no secrets. The commit
  message likewise. The scoria credit the plan required ("idea from scoria") is in the commit
  message and the report's header, with ./ref/scoria-LICENSE present.
- **Force-add claim**: verified. `git check-ignore --no-index -v` shows the shared info/exclude
  names REPORT-qwen4-kvstream-prefill.md (and PLAN-...), so the report had to be force-added -
  "the house way" claim is accurate (same pattern as int-1310d's history).

## 3. Verification of the report's evidence chain (spot-checked, all in engines/qfn unless noted)

Every citation below was opened and matched. The chain the report's NO verdict rests on:

1. Streamed mode selection: kv_plan sets `p.mode = 1` exactly when resident pages < context's -
   src/core/layer.cpp:1553-1572 (the `if (r < p.pages) { p.mode = 1; p.slots = r; }` at :1568).
2. Host K/V allocation: kv_host_alloc, layer.cpp:643-680 - cudaHostAlloc(Mapped) first, and under
   WSL2 cudaHostRegister of anonymous memory (the comment at layer.cpp:635-642 says exactly this).
   Elastic variants at layer.cpp:684-712 and generate.cpp:6674-6681.
3. The prompt path stages before it attends: `const bool staged = st.kv_mode == 1;`
   src/prefill/prefill.cpp:4510 (comment :4509-4511); the per-chunk prefix stage
   `kv_stage_blocks_from_host` at prefill.cpp:4562-4565, under the comment "the largest host READ
   in the engine" (:4558-4561); the kernel splits it into cudaMemcpyAsync runs,
   src/kernels/cuda/kv_stream.cu:301-309 via memcpy_async_split
   (include/strata/kernels/split_copy.hpp:23-38).
4. Side-stream prefetch overlapping compute: kv_prefetch_after, prefill.cpp:3997-4040, staging
   enqueued on m.kv_copy at :4024-4026.
5. The chunk's cells append into BOTH copies: prefill.cpp:4613-4631 (`kv_append(..., mirror ? &hk
   : nullptr, staged ? &sk : nullptr)` / `kv_append_q4(..., host_w, staged ? stg : nullptr)`); the
   HIP-only SAGUARO_KV_HOST_DMA unstage `kv_unstage_to_host` at prefill.cpp:4627-4631 (env read
   :4586, constexpr false on CUDA :4588).
6. Attention reads the VRAM pool through the identity page table: `pools = staged ? pools_of(*stg,
   m.ident_table) : core::qsa_attn_pools(st)` prefill.cpp:4800-4801; the three prompt kernels
   called with those pools prefill.cpp:4811-4825; pools_of prefill.cpp:1199-1206; the cudaMalloc'd
   identity table prefill.cpp:1814-1823; kernels resolve every cell via `p.page_table[cell /
   page_size]` at src/kernels/cuda/qsa_prompt_attn.cu:247, :361, :778.
7. Over-reach is refused, never read from host: prefill.cpp:3944-3958 (kRefusalStagingHold /
   kRefusalLoanShort, plus the elastic `check_backed` min at :3950).
8. Budget rule: take_stage prefill.cpp:1183-1191 (SAGUARO_KV_STAGE_OWN env at :1144, comment
   :1140-1143; spill take is cudaMalloc, Alloc::take prefill.cpp:574-601); sizing
   stage_cells_for/stage_cells_elastic prefill.cpp:2147-2158/2160-2170, serve-side pricing
   generate.cpp:20147-20157 (stage_covers) and :20193-20200; bytes_needed counts the pool in
   prefill.cpp:2948-2951; a pool that does not fit fails the layout with "device buffers for a
   chunk of N tokens do not fit" prefill.cpp:1848-1858 and :2095-2103. No host-read fallback
   exists on the prompt path.
9. Decode never reads host per token either: resolve's copy_kernel kv_stream.cu:171-182 (queued
   before attention, inside the captured graphs - kv_stream.hpp:8-17); overflow cells masked
   (score -FLT_MAX, weight 0) at src/kernels/cuda/qsa_decode_attn.cu:197-201 and :648-651; the
   n_slots rule kv_stream.hpp:105-110.
10. Production callers of the attention kernels all read VRAM pools: prefill.cpp:4811-4824,
    layer.cpp:3991 (after qsa_kv_resolve, defined layer.cpp:3725-3734), mtp.cpp:1356-1357/1964,
    verify.cpp:2254-2326 (qsa_kv_resolve at :2298, :2316).
11. Bit-identity by construction (byte copy) + the parity test's claims:
    src/kernels/kv_stream_parity.cpp:7-13 (checks 1-4 as the report describes), built at
    engines/qfn/CMakeLists.txt:1755-1758; qsa_prompt_attn_parity at CMakeLists.txt:776-778; the
    tensor-core kernel's bounded-difference caveat quoted from
    include/strata/kernels/qsa_prompt_attn.hpp:16-17.
12. Keep default off: prefill.cpp:1150-1157 (SAGUARO_KV_PREFIX_KEEP); the keep's
    fingerprint/commit machinery at prefill.cpp:3501-3503 and :4633-4644; the KV-staging
    measurement fields at prefill.cpp:1104-1114.
13. Metal: the question does not arise - prefill.cpp:1660-1672 runs the unified-memory window;
    the kv_stream references under engines/qfn/metal are `missing()` link stubs
    (engines/qfn/metal/src/engine/stubs.cpp:239-245).
14. `SAGUARO_QSA_PF_STAGE` appears nowhere in the tree except the plan and this report's subject
    (grep over engines/, src/, docs/, include/ and the whole worktree excluding .git: only
    REPORT-qwen4-kvstream-prefill.md and PLAN-qwen4-kvstream-prefill.md).
15. Git history: 0616dfb74e ("KV streaming for the QSA layers (engine 0.1.5)", introduces the
    staging with the comment "one layer's whole K/V, staged from the host copy per layer and chunk
    (identity layout)" - confirmed in its diff), 1644719418, e0003152b2, 6e6efd1d96 all exist with
    the titles the report claims; 6e6efd1d96's message does name the per-chunk prefix stage "the
    largest host read in the engine".
16. Scoria references: ref/scoria-DESIGN.md:47-52 (the staging paragraph, 16K 168 -> 3,672, 130K
    131 -> 1,364, SCORIA_PF_STAGE=0, "allocated after the prefill buffers if it fits"),
    ref/scoria-src_kernels_qsa_pf.h:114-125 (the kp8/vp8 re-point at C.H_K8/C.H_V8 on a cache
    miss), ref/scoria-docs_EXP-KV-STREAM.md:6-12 (hipHostMallocMapped, slot collision falls back
    to mapped host RAM) - all as the report characterizes them. ref/scoria-LICENSE present.
17. docs/FEATURES.md:154-157 (root): the --kv-resident bullet, "the setup writes 32768" - as
    cited. Help text generate.cpp:1190-1191. geo::kQwen4 set at load: the comment at
    generate.cpp:262-268 states it; the call site is generate.cpp:3384.

The report's NO answer is sound: during a prompt read the engine's attention reads a VRAM staging
pool through an identity page table, a segment reaching past the loan's staged cells is refused
(prefill.cpp:3952-3956), and a pool that does not fit fails the layout - there is no per-query-token
host-read path for SAGUARO_QSA_PF_STAGE to gate, so the report-only deliverable is the right
outcome for the plan's "if no" branch.

## 4. Findings

### High / Medium

None. No correctness issue found in the change (there is no code change) or in the report's
reasoning; every substantive claim checked out against the tree.

### Low (nits - citation precision only, no conclusion changes)

1. REPORT section 1.2.7 and section 6.2 cite "kv_stream.cu:145-146" for the overflow comment
   "never happens with a legal n_slots"; the comment is actually at src/kernels/cuda/kv_stream.cu:150
   (`if (k >= placed) { m.page_table[b] = -1; continue; }   // overflow: never happens with a
   legal n_slots`). Off by a few lines; the substance is right.
2. REPORT section 1.2.2 says "The header documents the call as 'the prompt path's staging of one
   layer. Not capturable (DMA)' (kv_stream.hpp:124-127)". The quoted text is at kv_stream.hpp:124-127
   but documents the sibling `kv_stage_from_host`; the function prefill.cpp:4562 actually calls is
   `kv_stage_blocks_from_host`, whose own doc is kv_stream.hpp:129-130 ("The same for blocks [b0,
   b1) only ... Not capturable (DMA)"). Same substance (DMA, not capturable), wrong function's line.
3. REPORT section 1.2.7's parenthetical "(kv_host_block_match, prefill.cpp:3500-3501, 4633-4644)"
   conflates two things: kv_host_block_match occurs only at prefill.cpp:3501-3503; prefill.cpp:4633-4644
   is the keep's watermark commit and fingerprint (kv_keep_commit, kv_pool_block_hash). Both are the
   keep's verification machinery, but the cited range does not contain kv_host_block_match.
4. (Very minor) REPORT section 1.2 cites "src/program/generate.cpp:262-268" for "geo::kQwen4 is set
   at load" - those lines are the df2_vram_note comment stating the fact; the actual call is
   generate.cpp:3384 (select_geometry_for_file). The comment is legitimate in-tree evidence; the
   call site would be stronger.

### Notes (not findings)

- The report's open questions (section 6) are honest about what is unmeasured (the scoria-style
  traffic heuristic vs unconditional staging, the keep's default, the decode overflow mask) and
  correctly defer them to GPU measurement.
- The report is unusually well-sourced for a NO-branch deliverable: every step of the claim chain
  carries a file:line, and the spot-check found the chain intact.

## 5. Tests run during this review

None - the plan names no test module and the diff changes no code (its own deliverable is the
report). Per the run's rules nothing GPU was built, run, or loaded; no engine; no nvidia-smi. The
GPU tests owed to the manager are the report's section 5 list (kv_stream_parity,
qsa_prompt_attn_parity, the end-to-end staged A/B on a streamed config watching the KV-staging line
prefill.cpp:1104-1114, the kRefusalStagingHold refusal check, and optionally SAGUARO_KV_HOST_DMA=1
on HIP), quoted accurately at engines/qfn/CMakeLists.txt:1755-1758 and :776-778.

## 6. Verdict

MERGE-WITH-NITS. The single commit is a well-evidenced report-only deliverable that answers the
plan's question correctly (the staging scoria added already exists in-engine; SAGUARO_QSA_PF_STAGE
would gate a path that does not exist). The only findings are four low-severity citation
imprecisions listed above; none changes any conclusion. No code to fix, nothing owed before merge.