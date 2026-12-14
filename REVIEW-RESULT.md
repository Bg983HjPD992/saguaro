# REVIEW-RESULT - check-hip-topk-1024 (I7, the HIP top-k ncols > 1024 crash audit; static-only run, host qfn HIP kernels + Maya GLM)

**Verdict: MERGE-WITH-NITS.**

No correctness bug and nothing blocking. The diff is the audit report and nothing else - markdown only, no code, no
build file, no generated file, no test - and the report's DOES-NOT-APPLY verdict holds under re-verification: the
upstream bug's code (`k_topk_select` / `ggml_cuda_op_top_k`) does not exist anywhere in this tree, the vendored ggml
is built CPU-only, and every top-k kernel the HIP build does compile is column-unbounded by construction (the
grid-stride wide kernel, the strided sampler split, the strided router/DSA/topk_512 walks), with the one bounded
family (df2_topk, GLM DSA winners) guarded by throws/load checks or shape-fixed far below 1024. The nits below are
citation drift inside the report's own text; none owes a code change.

Range reviewed: `git diff 29b4387f77c9bfd8a05d72b5db7cd836dc330e3d..HEAD` - one commit (`25c23e41a4`, the REPORT),
**one file**: `REPORT-check-hip-topk-1024.md`, +54 lines, markdown only. Worktree clean; PLAN/BRIEF/REPORT untracked
per the house pattern; `scratch/` gitignored (.gitignore:22) and holding only the recovered
`scratch/REPORT-up-forks-1213.md`. Reviewed read-only against PLAN-check-hip-topk-1024.md and
REPORT-check-hip-topk-1024.md. No code edited, nothing committed but this file; no GPU of any kind touched (no
CUDA/HIP test binaries, no engine, no nvidia-smi, nothing built); no sub-agents; no questions asked; relative paths
only; no `cd`, no `cd ..`, no `git stash`, no `git add -A`; the plan names no test module, so none was run.

## The brief's checklist

- **Correctness bugs**: N/A - no code in the diff. The report's substantive claims were re-verified statically at
  this base instead (coverage below); every load-bearing anchor holds, the few exceptions are ±1-2 line citation
  drifts (NIT-2) and one wrong-polarity citation (NIT-1).
- **Feature OFF unchanged**: trivially - markdown-only diff, no code path exists.
- **Locks / threads / stdout interleaving**: N/A - no code.
- **Generated file**: `serve/qfn_engine.py` absent from the diff (the source+generator rule is moot);
  `engines/qfn/serve/server.py` also untouched.
- **Tests that really exercise the change**: no change exists to exercise, and the plan names no test module (its
  Action line is "S static audit"; the off-card-test and mortar-smoke clauses are both conditional - "if a limit is
  found", none was). REPORT:41 discloses "None" run, accurately; none owed.
- **No paths outside the repo, no secrets**: the report carries no absolute path (the sibling-worktree path is not
  even spelled out - REPORT:37 names it only as "the sibling worktree path the plan named"); a credential-pattern
  scan of the report is clean (the only hit is "one warp per token" at REPORT:25). The recovered reference
  `scratch/REPORT-up-forks-1213.md` is byte-identical to `git show 0a22a7d0aa:REPORT-up-forks-1213.md` (diffed
  IDENTICAL) and gitignored, so nothing outside the repo was read or committed.

## Plan conformance

The plan (I7 row, base saguaro/q1-rel-139) asked for: a static audit of the top-k kernels' column handling on the
HIP build, tracing the cited anchors (qsa_select.cu:162/:1148, native_router.cu:434) and deciding whether the bug
exists here; "Not present -> REPORT verdict DOES-NOT-APPLY with the evidence (file:line, the reasoning), no code"; a
mortar smoke "if a limit is found". The report follows exactly that shape: verdict DOES-NOT-APPLY (REPORT:5-7),
evidence with file:line throughout (§2.1-2.3), no code (§3/§5), the conditional smoke not fired with an optional
confirmation listed for the manager instead (§6). The plan's first action ("Copy
/data/llm/saguaro-q1-up-forks-1213/REPORT-up-forks-1213.md into your worktree first") was deviated from - the file
was recovered from this repo's own git history (0a22a7d0aa) into gitignored scratch/ because the sibling worktree was
off-limits under that run's boundary (the same boundary this review runs under). The deviation is disclosed
(REPORT:37) and content-equivalent: the scratch copy diffs IDENTICAL against history, and the up-forks report's I7
material (its :210 table row, :261 section, :329 smoke lead) matches the plan's item and the report's treatment.

## Verification coverage (anchors opened at this base)

Absence claims (REPORT §2.1):

- `k_topk_select` / `ggml_cuda_op_top_k`: zero hits tree-wide (git grep over *.cu/*.cuh/*.cpp/*.h/*.hpp plus a
  whole-tree grep); no ik_llama checkout exists in the tree. The only `ggml_top_k` mention is the semantics comment
  at `engines/qfn/src/kernels/cuda/qsa.cu:6` - exactly as REPORT:13 states.
- Vendored ggml is headers + VERSION.txt (+ LICENSE) only (`engines/qfn/third_party/ggml/`); its VERSION.txt pin
  3cf03257f2 equals the FetchContent GIT_TAG at `engines/qfn/CMakeLists.txt:2192`; GGML_CUDA OFF at :2157, ggml-cpu
  linked at :2252 - no ggml-cuda backend compiled (REPORT:14's cited ranges bracket but do not include the load-
  bearing lines; INFO-1). TQ overlay: option at `engines/qfn/CMakeLists.txt:100`, CUDA/HIP-gated at :2335, and
  `engines/qfn/cmake/strata_ggml_tq_overlay.cmake` (207 lines) has zero top-k hits - MMQ instances only (REPORT:15).

Kernel claims (REPORT §2.2), all re-opened:

- `block_topk_kernel` `qsa_select.cu:162`, TOPK_T=256 at :37, per-thread contiguous-run split `per = (nb + TOPK_T -
  1) / TOPK_T` at :179, fixed tiny shared memory (hist[256] + s_a/s_b at :165-166), strided loops - REPORT:21 exact.
- `block_topk_reg_kernel` :1148, caller-check comment "<= PER (the caller checks)" at :1165, TK_T=1024/TK_PER=33 at
  :1108-1109, TK_PER_MAX=66 on HIP / =TK_PER on CUDA at :1110-1116 with the 192-VGPR/270,336-cell reason comment,
  "identical ids" parity comment at :1104-1106 - REPORT:22's substance exact (the VGPR-budget-wrong worst case is
  indeed spill-not-crash: __launch_bounds__(TK_T) forces the compiler to fit by spilling).
- `block_topk_wide_kernel` :1266, header comment :1255-1262 (campaign3 HIP note at :1261-1262), grid-stride
  histogram walk `for (b = t; b < nb; b += TK_T)` at :1292, strided emit walk at :1350 (REPORT:23 cites :1349;
  NIT-2) - unbounded by construction, exact.
- Dispatch `qsa_block_topk` :3145-3235: HIP excludes the cluster path (call-site guard `#if !defined(__HIPCC__)` at
  :3151-3160 AND an in-function HIP early-return `return false` at :2616-2619 - REPORT:24's ":2617 `#if
  !defined(__HIPCC__)`" has the polarity/line wrong; NIT-1, claim true and doubly enforced), split kernels :3161-
  3171, sample path :3221-3226 (REPORT's ":3222" is the condition line - accurate), HIP `counted` at :3173-3174,
  `fit = TK_T * (counted ? TK_PER_MAX : TK_PER)` at :3188, HIP kRegMinBlocks/too_small at :3189-3205, wide dispatch
  `if (reach > fit || ...)` at :3220 with launches :3224/:3227, reg dispatch `TK_PER`/`TK_PER_MAX` at :3229-3232
  (launches :3230/:3232) - REPORT:24's line cites accurate except NIT-1.
- Arithmetic re-checked: TK_T*TK_PER = 33,792; TK_T*TK_PER_MAX = 67,584; 4*1024*66 = 270,336; R=4 confirmed by the
  static_assert at qsa_select.cu:34-35; 256K context = 65,536 blocks > 33,792 -> wide kernel on uncounted decode
  (fit = 33,792 there); 1M = 262,144 blocks -> wide; counted 256K (65,536 <= 67,584) keeps reg<TK_PER_MAX>, which
  is exactly what the :1110-1113 comment claims ("the 262,144 --max-context keep the register kernel"). The >1024-
  columns-per-thread regime is the wide kernel's designed input on HIP, as REPORT:24 states.
- `route_topk<256,8>` `native_router.cu:260` (V = NE/32 = 8 registers/lane, one warp per token, 8 tokens/block),
  launched :434; the 512x10 path is the pinned `router_top10.cu` kernels (dispatched at native_router.cu:435-439,
  RT_MAX_THREADS=512 at router_top10.cu:65) - REPORT:25 exact.
- Sampler `sampler.cu`: split span constants at :639-643 (kSplitWarpSpan 1,024/lane-set at :640, kSplitBlockSpan
  4,096 at :642, kSplitMaxBlocks 64 "n_vocab <= 262,144" at :643), "a row is 61 such blocks" comment at :636-638,
  248,320 vocab cited at :104/:190/:280, fallback gate `n_blocks <= kSplitMaxBlocks` at :1277 (clean fallback for a
  wider vocab), `sampler_one_block_kernel` __launch_bounds__(1024) at :561-562 strided over n_vocab - REPORT:26
  exact.
- DFlash2 `dflash2.cu`: df2_topk :970 with throw guard :971, df2_topk_band :980 with guard :983, TK_CHUNK_MAX=4,096
  at :623; kDf2TopBlocks=64 at `engines/qfn/include/strata/kernels/dflash2.hpp:21`; load-time check
  `engines/qfn/src/core/dmtp.cpp:562`; 64 x 4,096 = 262,144 max, throw-not-crash - REPORT:27 exact except the
  unverifiable draft-vocab figure (INFO-2).
- GLM DSA `src/kernels/cuda/dsa_topk.cuh`: select_top_pools at :26 (REPORT cites :27; NIT-2), contract comment "1
  <= top <= 1024" at :23, s_win[NT=1024] at :32, strided n_vis walk at :45, winners walks at :71/:92 (REPORT's ":68"
  is the chunk-derivation line; NIT-2); defaults idx_top_k=2048/idx_kpool=4 -> top_pools_max()=512 at
  `include/maya/core/glm_model.hpp:78`/:91; loader validates kpool>1 + divisibility at `src/core/glm_model.cu:593`
  with NO top_pools <= 1024 check - the out-of-scope observation (REPORT:28, REPORT:53) is real, and the Maya HIP
  build exists (`CMakeLists.txt:55` MAYA_ENABLE_HIP). Pre-existing, out of I7 scope, correctly flagged not actioned.
- Flash-Next `qsa.cu`: TOPK_THREADS=256 at :326, topk_kernel :328 (the topk_512 kernel; wrapper topk_512_step at
  :648), per-thread contiguous chunks :336-339 (REPORT:29 cites :334-337; NIT-2), launch <<<1, 256>>> at :662 -
  unbounded, exact.
- HIP targets: `engines/qfn/cmake/hip_backend.cmake` wave32 RDNA2/3/4 statement at :1-2, default arch :6, validated
  gfx1100/gfx1201 :13, community :14, unvalidated gfx1010..gfx1152 :15 - every listed target is wave32, so the
  kernels' 0xffffffff masks and `warp = t >> 5` are consistent (REPORT:19's ":5-15" region accurate).
- `qsa_topk_active_parity` is a real test (`engines/qfn/CMakeLists.txt:787-791`, add_test + SKIP_RETURN_CODE 77;
  referenced from the dispatch comment qsa_select.cu:3181) - REPORT:49's pointer for the manager checks out.

## Findings

- **NIT-1** REPORT:24 cites the cluster exclusion as ":2617 `#if !defined(__HIPCC__)`". At :2616 the guard is
  `#if defined(__HIPCC__)` (the in-function early `return false` at :2617-2618); the `#if !defined(__HIPCC__)`
  call-site guard is at qsa_select.cu:3151 (wrapping the :3158 call). The claim - HIP never runs the cluster path -
  is true and enforced twice; only the citation's polarity/line is wrong.
- **NIT-2** ±1-2 line citation drifts inside the report, all with the cited substance present at or adjacent to the
  cited line: wide-kernel emit walk is qsa_select.cu:1350 not :1349 (REPORT:23); reg-kernel parity comment is
  :1104-1106 not :1105-1107 and the wide header comment ends at :1262 not :1263 (REPORT:49); topk_512 chunk lines
  are qsa.cu:336-339 not :334-337 (REPORT:29); select_top_pools is dsa_topk.cuh:26 not :27 and its second walk is
  :71/:92 not :68 (REPORT:28). No claim changes meaning at the corrected lines.
- **NIT-3** the commit message of 25c23e41a4 says the report was "force-added past the shared info/exclude that
  names it (the house way)", but `git check-ignore -v REPORT-check-hip-topk-1024.md` matches no rule today (the
  shared exclude names REVIEW-RESULT.md at :42; it does not name this report). Either the force-add was a no-op or
  the message overstates the exclude state; cosmetic - the commit itself contains exactly the one file (verified by
  `git diff --stat 29b4387f..HEAD`).
- **INFO-1** REPORT:14's ggml citations (`engines/qfn/CMakeLists.txt:2143-2146`, `:2187-2198`) bracket the claim
  "built as ggml-cpu only ... no ggml-cuda backend is compiled" without citing the load-bearing lines: GGML_CUDA OFF
  at :2157 and the ggml-cpu link at :2252. The claim is true.
- **INFO-2** REPORT:27's "Draft vocab is ~106K (chunk 1,661)" is not verifiable from the tree (n_dvocab_ is a
  runtime GGUF value; the config check at dmtp.cpp:345 does not name a vocab size). The safety argument does not
  depend on it: the guard math (64 blocks x 4,096 = 262,144 max; throws at dflash2.cu:971/:983; load-time check at
  dmtp.cpp:562) is verified and bounds any vocab, whatever its size.
- **INFO-3** the plan's copy-first action was deviated from as disclosed (REPORT:37): the up-forks report was
  recovered from this repo's history (0a22a7d0aa) into gitignored scratch/ rather than read from the sibling
  worktree. Verified equivalent: scratch copy byte-identical to the history version; the sibling worktree was not
  read (no path outside the repo was touched).
- **INFO-4** the GLM observation (no load-time `top_pools <= 1024` validation at src/core/glm_model.cu:593; winners
  buffer s_win[1024] at dsa_topk.cuh:32; default 512 via glm_model.hpp:78/:91) is re-verified real and correctly
  scoped out: pre-existing, default config far inside the bound, flagged for the GLM loader owner. Not I7's to fix.

## GPU list left to the manager

None owed by this diff - no code changed and no limit was found, so the plan's conditional mortar smoke does not
fire. The report's §6 optional confirmation stands as written for the manager's §9 list: a mortar (gfx1201)
long-context decode smoke at 256K-1M `--kv-resident` - shape: greedy long-prompt decode past 33,792 blocks (the
reg->wide dispatch line, qsa_select.cu:3220) and past 67,584 (the counted reach, :3188), bar: no crash and ids equal
to a CUDA-host run at the same context (`qsa_topk_active_parity`, engines/qfn/CMakeLists.txt:787-791, if the manager
wants it on the card). Nothing here was built or run on a card.

## Process notes

Read-only review: `REVIEW-RESULT.md` is the only file written, and it is committed named-path force-added past the
shared exclude that names it at line 42 (the house way the two prior REVIEW-RESULT commits used); nothing else edited
or committed; no sub-agents; no questions asked; no attribution lines; relative paths only; no `cd`, no `cd ..`, no
`git stash`, no `git add -A`; no GPU work of any kind; the plan names no test module so none was run (the report's
static claims were re-verified by reading the cited file:line at HEAD instead, coverage above).