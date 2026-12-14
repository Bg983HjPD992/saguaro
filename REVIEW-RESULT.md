# REVIEW-RESULT - up-forks-1213 (the wider upstream sweep: active forks + llama.cpp + ik_llama.cpp, read + rank only)

**Verdict: MERGE-WITH-NITS.**

Range reviewed: `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` - 5 commits (`30a66eedad` batch 1 the fork
sweep, `19aa610aa8` batch 2 llama.cpp, `ad9c93ee56` batch 3 ik_llama.cpp, `71e8601b39` batch 4 the top 8 + closing
sections, `0a22a7d0aa` a REPORT fixup), **one file**: `REPORT-up-forks-1213.md`, +335 lines, markdown only. No code,
no build file, no generated file, no test touched; worktree clean; the PLAN and BRIEF uncommitted per the plan;
scratch/ gitignored (.gitignore:22) and uncommitted as stated. Reviewed read-only against PLAN-up-forks-1213.md and
REPORT-up-forks-1213.md.

## The brief's checklist

- **Correctness bugs**: N/A - no code in the diff. The report's substantive claims were spot-verified statically at
  this base instead (coverage below): every ALREADY-HAVE verdict I opened holds, and the load-bearing anchors are
  exact or within 1-2 lines (the two exceptions are NIT-1/NIT-2 below).
- **Feature OFF unchanged**: trivially - markdown-only diff, no code path exists.
- **Locks / threads / stdout interleaving**: N/A - no code.
- **Generated file**: `serve/qfn_engine.py` absent from the diff (the generator rule is moot); `engines/qfn/serve/server.py`
  also untouched.
- **Tests that exercise the change**: the plan is read + rank only and names **no** test module; the report discloses
  NONE run (REPORT §7) and lists the static verification instead - consistent with the plan and the run brief, so
  nothing was run here either.
- **No paths outside the repo**: grep for `/data/|/tmp/|/opt/|/home/|/Users/` in the report: zero hits. The skip-list
  (shortlist-138 + the three 1213 surveys) was read via `git show` from this repo's own history - the four commits
  `0d2cbe255f` / `26d04839cd` / `96e7ec0b0f` / `7d97c54a98` all resolve - and the unreadability of up-sweep-1213b is
  disclosed with the six parent-PR leads flagged for manager dedup (REPORT §8.1). The scratch inventory in §6 is real:
  `scratch/up-forks-1213/` holds 31 files including every named artifact (fork_heads.py, do_compare.py, cmp/, the
  forks/cand/diverged tsvs, triage.txt, deep1-3.txt, prev-*.md x4, report-draft.md, llama_cuda.tsv, llama_metal.tsv,
  ik_llama.tsv).
- **No secrets**: grep (ghp_/github_pat/sk-/api key/secret/password/Bearer) - zero real hits (only the harmless
  substrings "mask-scan" and "sk-tier" inside ordinary words).
- **Plan conformance**: all three plan sources covered; per-source tables carry the plan's columns (item, commit/PR,
  what, exact?, our file:line, hosts, cost); the top 8 have five-line briefs each; the ranking rule (crash/wrong-output
  first, then throughput for 1-2 chats + agent workloads on the four boxes, then TTFT) is followed; the fork method is
  the plan's (forks lists, pushed-since filter, per-fork compare ahead-test); the disclosed limits are honest (Strata
  1000 of 7062 - the API sorts by creation - and up-sweep-1213b dedup unverifiable from here). No GPU, no sub-agents,
  no questions: consistent with every constraint; §9 leaves the manager a 9-item card list.

## Verification coverage (this review, CPU-only, in-worktree)

About 50 file:line anchors opened at this base; the exact ones include: sampler.cu:184/:269/:378/:623 (the
`(wi < n_vocab) ? wi : 0` no-candidate map at every argmax output site - C1's doubly-closed claim holds, with the
tie edge written down at :183), iq_kernels.cu:55/:60/:612 + :169/:173/:228/:232/:255/:256/:260/:279/:283 (the
same-named vec_dot_iq*_q8_1 functions with the old `(const uint8_t*)&qs_packed` byte-cast pattern I1 targets - all
exact), dflash2.cu:35/:812/:821/:837 (the tap family), ds4_model.cu:10 (sqrt-softplus router) /:566/:600 (sinkhorn
params) /:7292 (`cudaEventSynchronize(c.filled[half])`) /:7799 (`cudaStreamWaitEvent(c.cs, c.ring_free[r])`) /:4581 +
:16249 (hc_fuse region) + zero hits for rms_norm_mul/norm_mul_mat/rms_mm anywhere under engines/ (I4's no-counterpart
claim holds), expert_source.cpp:772/:782/:805/:880 (the O_DIRECT tier, #286/#3237) + :860-870 (the touch loops) +
:4005/:6057 (slot_of readers) + zero prefault/POPULATE_WRITE/interleav hits in expert_source.cpp and pinned.cu,
ple_reader.cpp zero O_DIRECT hits (the PLE gap stands), pinned.cu:1 (the P2.S1 arena comment, verbatim),
native_mmvq.cu:1544-1831 (`#if !defined(__HIPCC__)` CUDA-only IL family), :1705 (`__launch_bounds__(4 * WARP)`),
:1706 (native_mmvq_il_kernel), :3469/:3567 (sm_75 tables "measured on an RTX 2080 Ti"), :3473/:3482 (kIlRows_75 /
kIlRows_75_qwen4), :3507-3514 (kIlRows58_61, the P40 Q8_0 rows), :3564-3573 (kIlArch incl. {1201, kIlRows_120}),
:3574-3580 (SAGUARO_MMVQ_IL_ROWS override), ds4_store.hpp:170-238 (cls_[] size classes), native_router.cu:434
(route_topk<256,8>) /:440 (the 512 x 10 SAGUARO_ROUTE_RESIDENT comment), qsa_select.cu:162/:1148 (block_topk /
block_topk_reg), :1259, :1865 (__match_any_sync), :3190-3193 (SAGUARO_TOPK_REG_MIN_BLOCKS, the 7,168-block line),
glm_fast.cu:1675/:1761 (mvc_mma_q8_0 / mvc_mma_q4_K) /:1945 (the sm_80+ device query), glm_fast_path.cu:1901 (the
side-arena comment, verbatim) /:3727/:4593 (the IQ3_S/IQ4_XS + 2-socket Xeon 6152 comments) /:8361-8382 (the
dsa_indexer region, call at :8382), qsa_decode_attn.cu:8-9 (kv_q8/kv_q4 includes) /:27-29 (HD 256) /:36-39 (full-width
warp_sum) /:373 ("2051 selected cells"), verify.cpp:606/:1249 (wait_flag_ge) /:838 (SAGUARO_HC_Q8_COALESCED, verbatim)
/:2045-2073 (QsaIndexerBuffers{idx_tail, idx_dead, idx_pooled, idx_block_pos}) /:3417-3423 (the 20 s spin window) /
:5013-5030 (deferred_save_live), fused_gr.cu:64/:140/:211 (the sigmoid-into-GR sites), ik2_kernels.cu:501-505
(conv4_fused, the "y must not alias x" comment at :504) /:609/:709/:763 (FUSED_RMS), native_moe.cu:44, moe_mmq_tab.hpp:1,
mtp.cpp:1419/:1423 (bf16_gemv_fp32_mmvf), generate.cpp:17 (captured layer graphs) /:5688-5690 (SAGUARO_PEER_HOT) /
:20515-20523 (adm_deepest_slot), conversation_cache.hpp:282-294 (conversation_prefix, tokens AND picture keys) /
:662-671 (put()'s four parallel push_backs - the #9486 non-transactional shape), session_dir.cpp:851-856 (match via
conversation_prefix), server.py:569-591 (claim_yield give-way) /:3223-3246 (the image loader, urlopen at :3229, the
data:/http/local rule), frontend.py:705-706/:786 (tool_call_id) /:884/:2193 (MalformedToolCall) /:1088-1096 (the
$ref/oneOf parsing), loop_guard.py:52-53 (P_MIN 8 / P_MAX 2048), response_schema.py:1 ("not constrained decoding") /
:6-8 (KEYWORDS) /:71 (unsupported), DIVERGENCE.md:45-48/:191-193 (the AVX1 rows + SAGUARO_DS4_IQ_OWN), layer.cpp:637-650
(SAGUARO_KV_HOST_REGISTER) /:1676-1690/:1813-1822 (kv_window_map_start / follow_fill_locked), layer.hpp:545 (k8v4),
glm_fast_state.hpp:55-65 (wait_event), peer_experts.hpp:42-46 (complement-only open), ik2_cpu.cpp:141 (avx512 target),
ik2_lane.cpp:37-38 (T512/T256), dmtp.cpp:315 (sliding_window), kv_q8.cu:54-60, native_head.cpp:21/:80-81 (Q6_K pack),
glm_dflash.cu:1044 (the attention window), logit_bias.hpp:30 (the -100 -> -inf map). Every cited in-tree file exists,
including kv_window_parity.cpp, test_ds4_restore_points.py, pin_budget.hpp, qfn_prefetch.cpp, glm_layer_graphs.hpp,
moe_mmq_tab.cuh, the EXL3 docs, ROADMAP-gemma4.md (repo root + ref/), ref/gemma4, mtp_gguf.cpp + mtp_gguf_check.cpp
(engines/qfn/src/core/), and the parity/test files. The "house way" claim checks out through git only:
`git check-ignore --no-index -v` shows the shared exclude naming REPORT-up-forks-1213.md at line 1233 and
REVIEW-RESULT.md at line 42, so the force-adds were required. No attribution trailers in any of the five commit bodies
(grep clean); author Ken Sanislo, as the rest of the repo.

## Findings (none blocking, none owing a code change - there is no code)

- **NIT-1** - REPORT:150 (C1) and REPORT:310 (§7) cite the whole-vocab-ban refusal as `logit_bias.hpp:34`; at this
  base it is `engines/qfn/include/strata/core/logit_bias.hpp:35` (`if (banned == vocab) { error = "logit_bias bans the
  entire vocabulary"; return false; }`). The companion anchor :30 (the `-100` -> `-inf` map) is exact. Off by one;
  the doubly-closed verdict is unaffected.
- **NIT-2** - REPORT:127 (F12) inherits the #2373 audit list's "direct slot_of readers (generate.cpp:8875/:9894/
  :10715 ...)" from up-basalt-1212 (attributed in-row, but that list was written on the pre-#2373-port base). At this
  base `engines/qfn/src/program/generate.cpp:8875` is the read_batch lambda, :9894 is a `return 1;` in the gpu-only-full
  error path, and :10715 is `++kvg.trims;` in the K/V trim path - none is a slot_of reader. The readers are at
  generate.cpp:8913/:8929/:9106/:9206/:9233/:9264/:9967/:10788/:10844/:11066. The paired expert_source.cpp:4005/:6057
  anchors are exact and the audit substance (range validation before a serve) holds at the corrected lines; a reader
  following the three generate.cpp numbers lands on unrelated code.
- **INFO-1** - REPORT:82 (M1) cites `hy4_lane.cpp:485/:522/:525` as the lane-lock pre-fix shape: :485 is the
  `Lane::parallel_for` entry (correct) and :522/:525 are the handoff stores (`p->f = &f;`, `gen.fetch_add`), with the
  lane mutex's `lock_guard` two lines later at :527. Within the right region; the lock itself is not one of the cited
  lines.
- **INFO-2** - REPORT:300 (§5) says the report was "committed in four batches"; the branch carries five commits -
  the fixup `0a22a7d0aa` landed after batch 4. It is self-disclosed in its own message (it corrects §6's §3 section
  range 3.1-3.5 -> 3.1-3.4, and §6 now reads "3.1-3.4" correctly at REPORT:304), so the only staleness is §5's batch
  count.
- **INFO-3** - two ds4_model.cu anchors are within 1-2 lines of the cited text: REPORT:243's ":852 per-device wording"
  (the wording spans :850-851; the eg_read_seq/eg_copied_seq declaration is at :852 - the M3 row's :852 citation is
  exact) and REPORT:135's ":856-857 (at/at_k/at_il watchdog, #539/#494)" (at_k/at_il at :857, `at` at :858, the
  #539/#494 comment at :855-856). Substance unaffected.
- **INFO-4** - REPORT:104 (P3) cites the "every rows count is bitwise the same" comments at native_mmvq.cu:3480/:3492;
  they are at :3481 and :3490. Every table/override anchor in the same row is exact (see coverage above).

## GPU

No GPU of any kind was touched in this review (no CUDA/HIP binary, no engine, no nvidia-smi; nothing built). The
report's own manager list (§9, nine items: F1 A/B on mangonel+paul, I4 parity+tok/s on the DS4 hosts, I7 the mortar
long-context top-k smoke, Q3/I2/S2 the mortar crossover + HIP IL, I9 cold-start timing + 8/8, I6 the GLM fill curve,
I3 dflash2+grammar agent workload, F2 the layer-split stress, C5/I12/I8 static-first) stands as written and is
complete for the report's findings; this review adds nothing to it.

## Close-out

REVIEW-RESULT.md is the only file written and committed (it replaces the tracked slot-picture-saves result from the
base commit; named-path force-add past the shared exclude that names it at line 42, the house way - verified via
`git check-ignore`); nothing else edited or committed. Reviewer runs: CPU-only file reads/greps/git reads inside the
worktree, one command at a time; no scratch files were needed. Relative paths only, no `cd`, no `git stash`, no
`git add -A`, no sub-agents, no questions asked, no attribution lines.