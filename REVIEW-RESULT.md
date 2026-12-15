# REVIEW-RESULT.md - review of saguaro/q1-up-avalon (up-avalon study)

VERDICT: MERGE-WITH-NITS

Reviewed `git diff aaf9e5805a68cb598fca0620db7a5a79ad56b708..HEAD` (HEAD = b55c0757de) against
PLAN-up-avalon.md and REPORT-up-avalon.md, read-only. The diff is exactly one new file,
REPORT-up-avalon.md (+587 lines) - a STUDY deliverable; no code, docs, tests, switches or
serve/qfn_engine.py touched, matching the plan's "STUDY, ranked list; no engine code". The plan
has no numbered steps, so the single report commit is the whole delivery; the report is committed
force-added past the shared exclude that names it (info/exclude:1377), the 47e250a4d7 precedent,
and PLAN-up-avalon.md / ref/ stay untracked (exclude:1376, :39) - the report's §9 housekeeping
claims check out (`git ls-files` names exactly one tracked REPORT*/PLAN*/REVIEW* file).

## Findings - NITs (all in the report's citations; none blocking)

1. REPORT-up-avalon.md:80 - "memset_now before a counter read (399d5a5)": the Avalon commit is
   **399d5a8** (ref/avalon-log.txt:63, "ggml_cuda_memset_now, every device counter zeroed and
   waited for before a kernel reads it"). The description matches 399d5a8 exactly; the hash is off
   by one digit. (Every other hash in the report resolves - see "Checked" below.)
2. REPORT-up-avalon.md:437 - BRIEF 2's "Attach as ref/" names `dflash2-kernels.cuh`, which does
   not exist under ref/avalon/ (a find over the whole copy comes up empty). The fused kernels are
   in ref/avalon/ggml/src/ggml-cuda/dflash2-kernels.cu:2403-2591 (df2_fuse_row :2415,
   df2_fuse_last :2465); the tree carries dflash2.cuh and dflash2-strata.cuh. The porter will hit
   a missing file; the brief should name the two that exist.
3. REPORT-up-avalon.md:90 - "T <= 8: `QWEN4_HC_MAX_TOKENS` :24": the definition is at
   ref/avalon/ggml/src/ggml-cuda/qwen4-hc.cu:25 (`static constexpr int QWEN4_HC_MAX_TOKENS = 8;`);
   :24 is a blank line.
4. REPORT-up-avalon.md:540 - open question 1 cites "the in-tree 92 one-chat (1.3.0,
   `docs/TUNING.md:81`)"; the sentence ("one chat 92 tok/s with drafting ... CHANGELOG 1.3.0") is
   at docs/TUNING.md:83. The §5.1 table's range citation (docs/TUNING.md:79-85) does cover it.
5. REPORT-up-avalon.md:137 - §3.3 cites "`draft_cum.hpp`" alongside our options as if it were a
   tree file; no such file exists here. It is the upstream basalt file (a6052564) from which the
   calibrated bins were taken - engines/qfn/src/spec/draft_policy.cpp:46 and
   engines/qfn/include/strata/spec/draft_policy.hpp:66 carry the same reference (and the same
   ambiguity). The report's own parenthetical ("plus basalt's DraftRule and cal-prior options")
   mostly resolves it; a reader could still go looking for the file in-tree.
6. REPORT-up-avalon.md:173 - "2 (peer card computes, `peer_experts.cpp:248`)": :248 is
   `PeerExperts::launch`, the peer-compute path's entry point, not a kind-2 marker. The kind-2
   dispatch is expert_source.cpp:5683 ("kd = 2; // multi-GPU: the second GPU computes it"), which
   the same sentence cites. Defensible as a pointer to the mechanism; noted for precision.
7. REPORT-up-avalon.md:76 - §2 #6's "PARTIAL: `rt/draft_vocab.bin`" names a runtime artifact, not
   a tracked file: tools/draft_vocab.py's docstring says "The engine reads rt/draft_vocab.bin",
   and the tool writes it (data/draft_vocab.bin base + --add/--out). The claim is consistent with
   the tool's documentation, but the file is not in the tree to cite.

No correctness bugs exist to find (the diff moves no code), and the brief's other gates are
vacuously or affirmatively satisfied:

- Behaviour with the feature OFF unchanged: N/A - no engine file is in the diff
  (`git diff --stat aaf9e5805a..HEAD` = the one report file).
- Locks / threads / stdout interleaving: N/A - no code.
- Generated file serve/qfn_engine.py: untouched (not in the diff; engines/qfn/serve/server.py and
  tools/saguaro/extract_qfn_engine.py likewise untouched).
- Tests that really exercise the change: the plan names no test module (a study changes nothing),
  and the report §9 says so and runs none - consistent. Nothing was run in this review either
  (no GPU, no engine, no nvidia-smi; the plan names no CPU test module to run).
- Paths outside the repo / secrets: the report contains no absolute path (grep for /data, /tmp,
  /opt, /home, /Users is clean) and no secret material (grep for api key / password / secret /
  token= is clean). `git diff --check` is clean.

## Checked (spot-verification behind the verdict)

- **Plan conformance**: ranked table with gain x confidence / cost (§2, 10 rows), top-5 port
  briefs PLAN-shaped with Avalon file paths to attach as ref/ and the Avalon (MIT) credit clause
  (§6), cross-check against the five named queued/running work items (§4), published-numbers
  comparison with the gap explained (§5), QFN checked first, base int-1310d named, GPU work owed
  to the manager listed (§7, eight items), open questions (§8, nine). All present.
- **Our-tree citations** (~60 spot-checked, all resolve to the claimed content):
  native_dense.cpp:58-105 (`hc_q8_env`: Qwen4 true on every card, gfx1151/gfx12 default-on,
  CUDA `#else return false` - the report's central BRIEF 1 claim) and :440-515 (load-time Q8
  path); fused_gr.cu:101/270/322/383/449 (`gr_up75_kernel` at :458)/631/1269/1627-1631 (the
  1.20 -> 0.65 GiB note is at :1629)/2734; verify.cpp:1511/1673/1688/2812; weights.cpp:584;
  dflash2.cu:289/358/460/522/546/568 (the six separate launches); ds4_kernels.cu:529-559 (the
  atomicAdd-per-token, last-block-runs-the-epilogue counter - the pattern BRIEF 2 names);
  prefill.cpp:498-501 (HC_UPMIX gated to gfx11 + CUDA sm_80+ chunks 33+, with the parity-switch
  note), :845, :1943-1948 (`Dm = c.take<float>(T * K * N)`), :2696, :4393-4394, :4417, :4423,
  :6133; expert_source.cpp:936/4206/5537/5628/5655/5683 and the dispatch ending ~:5700;
  generate.cpp:1947/3617/4946/4962/10590/10610/10613/12182/14501-14543/16210/25766-25770/
  28021-28030 (the spec-cost window and the --spec-min-p cut at :28023-28026);
  draft_policy.hpp (158 lines, cal prior at :66-68, the cost rule at :78); sampler.cu:13-21;
  mtp_prefill_elision.hpp plus mtp_prefill_elision_test.cpp (both exist); layer.hpp:334-338
  ("the new memory zeroed"); verify.hpp (include/strata/core) :195-268 (set_stage/hand-off);
  CMakeLists.txt:708-726 (every qsa file the report names is in the range); qsa_pattn.cu:85/240/
  450; qsa_pattn_qwen4.cu:1; gdn_chunk.cu:1/230; gdn_chunk_sm75.cuh:24-25 (the T4 "prep 1.8 ms +
  scan 8.5 ms" line); kernel_geo.hpp:20 (`kVHeads = Q4 ? 32 : 48`); foresight_swap.hpp:1-30;
  ple.cu (kernels/cuda/), native_router.cu, router_top10.cu, moe_f16_kq.cu, qfn_prefetch.cpp,
  tools/gguf_reader.py, tools/draft_vocab.py, tools/test_setup_memlock.py (all exist);
  SETTINGS.md:2550/2732; SETUP.md:284; CHANGELOG.md:217/344-348/352/353-354/508; BENCHMARKS.md:
  38/44/51/52 (figures match to the digit: 97.9, 1020/1423, 57.2/58.9/68.7; 62.0, 619/635;
  108.6, 2273/4438, 75.3/78.0; 70.0, 857/990, 42.8); SPEEDS.md:11/15 (113.0/105.0/109.6/108.6/
  4438, the ~40/524 Flash-Next cell, M2 Max 62.0/635 and 17.2/317); TUNING.md:79/85;
  AMD_EXPERT_KERNELS.md:12/133; make_synthetic.py:172 (hc_ffn written as Q8_0); USING.md:340-362;
  bench/card-1310/README.md (ckpt-live-reuse); AMD_RDNA4.md:1-5.
- **Avalon citations** (~25 spot-checked): moe-cache.cu:10818 (the quoted "Strata's
  STRATA_ROUTE_TAIL_SKIP, the same rule" is verbatim), :8479 (PREGATE router), :18-32 (hosted
  block/wait); qwen4-hc.cu:1-16/248-250/462/712-714/857; dflash2-kernels.cu:2403-2404 (the
  nicejunjie 25c78ed credit line, as claimed) and the fused kernels within 2403-2591; ggml.c:
  3511-3545 (`ggml_mul_mat_id_sum`); llama-graph.cpp:2533-2538 ("rounding only" at :2537) and
  :2585; llama-kv-cache.cpp:448-454; qwen4exp.cpp:281-290 (TAIL_SKIP forced 0 for 35B_A3B);
  speculative.cpp:1009 (`draft_len_rule`); gdn-wmma.cu:11-26; moe-f16.cu:1-21; qattn-i8.cu:413/
  1076; llama-context.cpp:2574-2579; README.md:53-58/62-63/79-93/150/176-177/184-186/225-230/
  301-306/324-356/336-343/375-385/402-414/444-459 (the credits do name buun and Strata, as the
  report's convergence claim says); data/draft-vocab/, benches/, docs/speculative.md,
  docs/multi-gpu.md, AGENTS.md (all present).
- **Hashes**: all 146 distinct 7-10-char hex strings in the report were checked - every one is
  either in ref/avalon-log.txt (300 lines, as claimed) or a commit of this repo verified with
  `git cat-file` (47e250a4d7, aaf9e5805a, 194fbecd65, 5a7e5612f5, 99770deb6e, a7a9ae1425,
  00e7815c44). 25c78ed is the external Strata-rdna3 credit (present in the file, not the log -
  as expected). The single miss is NIT 1 (399d5a5 -> 399d5a8).
- **Branch claims**: saguaro/q1-qwen4-hc-fuse carries docs/HC-FUSE-MAP.md and the step 1-3
  commits (194fbecd65 map, 5a7e5612f5 SAGUARO_HC_FUSE, 99770deb6e hc_router_fuse_test);
  saguaro/q1-plan-qwen4-ep carries DESIGN-qwen4-ep.md (779 lines; its :10 and :651 cite
  ref/DESIGN-per-arch-kernels.md exactly as the report says); ref/DESIGN-per-arch-kernels.md is
  absent from this worktree, consistent with the report's "another worktree, not readable from
  here" disclosure.
- **This review's own conduct**: read-only, worktree-only, relative paths only; the one artifact
  is scratch/hashes.txt (the hash-extraction list, gitignored); no sub-agents; no GPU, no engine,
  no nvidia-smi; no test module run (the plan names none).

## GPU work owed to the manager

None added by this review. The report's §7 list (eight items: the two HC_Q8 card A/Bs, the DFlash2
fusion parity + A/B riding the pending Qwen4 DFlash2 run, the mortar stall look, the Dm
measurement + FP16-rows A/B, the mangonel prompt-upmix A/B after the per-arch-tables check, the
hc-fuse branch's owed HIP compile, the SAGUARO_SPEC_COST default decision, the gfx1201 tuning
references) stands as written; none of it was run here, and none is owed by the report itself
beyond what it already discloses.