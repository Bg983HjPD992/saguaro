# REVIEW-RESULT — tune-small-sm (diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD)

**Verdict: MERGE-WITH-NITS** — one commit (6c1d68ff9a) adding only REPORT-tune-small-sm.md (48 lines, doc-only). No code, no switch, no generated file, no NOTICE.md change; that matches the report's own DOES-NOT-APPLY verdict and the plan's trace-first rule. The report's load-bearing claims were re-verified independently this run (CPU-only, in-worktree, no GPU of any kind).

## Scope of the diff

- `git diff --name-only bb4060d8..HEAD` → exactly one file: `REPORT-tune-small-sm.md`. Nothing else changed: feature-OFF behaviour is trivially byte-identical (no code path touched), no locks/threads/stdout introduced, `serve/qfn_engine.py` untouched (no regeneration owed), no test module added (the plan names none — consistent with the report's "Tests run: NONE").
- Commit hygiene: single named-path commit, no `Co-Authored-By` / `Claude-Session` / `Assisted-by` trailers (grep of the commit body: 0 hits), no `git add -A` footprint (only the report in the tree). `scratch/REPORT-up-forks-1213.md` exists and is gitignored (`.gitignore:22`), left uncommitted as the plan requires ("no scratch/ or root-level notes committed").
- No paths outside the repo, no secrets on any added line. The one external read the report discloses is `git show` of this repo's own history (0a22a7d0aa, verified present) — within the run brief's "git history included".

## Claim re-verification (spot checks, all confirmed)

- The cited report is in git history: `git log -1 0a22a7d0aa` resolves; `scratch/REPORT-up-forks-1213.md:268-274` matches the plan's excerpt verbatim, and :116 / :327 carry the §1.4-F1 row and the §9 item-1 A/B the report quotes.
- huimengya anchor: deferred commit is host-coordinated — `deferred_copy` is cudaMemcpy2DAsync D2D save/restore (engines/qfn/src/core/verify.cpp:5012-5040); the commit path waits via cudaEventRecord/cudaStreamWaitEvent on a watch stream with a cudaStreamSynchronize fallback, no device spin (verify.cpp:5145-5180). The "20 s spin window" is a HOST-side `_mm_pause` timeout — `adapt_gate_wait` (verify.cpp:3441-3455). So there is indeed no device-side lazy-commit spin to disable here.
- antoinewakim anchor: no standalone read-ahead kernel beside the MoE combine — `moe_combine_kernel` at engines/qfn/src/kernels/cuda/shared_expert.cu:147 (launched :533); the in-kernel one-stage-ahead prefetch is `pf_l2`/`prefetch_sb`, PF = 2, of the same block's own next weight stage (engines/qfn/src/prefill/moe_fused_iq.cu:650-663); the host IO read-ahead gate that closes below 0.10 useful share is real (engines/qfn/src/core/expert_source.cpp:2046-2058, incl. the -9..-16% RAM-tier note); the commit-kernel register prefetch with the 53.8 -> 42.9 numbers is real (engines/qfn/src/kernels/cuda/verify_kernels.cu:508-514).
- SkyVence anchor: `grep -rn 'pair_rows\|pair-rows' engines/qfn/src` → 0 hits; `route_topk<256, 8>` is a portable dim3(32,8) launch (engines/qfn/src/kernels/cuda/native_router.cu:434); the sm_90 cluster gates are `__CUDA_ARCH__ >= 900` (sampler.cu:205, qsa_select.cu:1765) with the runtime per-device fallback ("1 = runs, 2 = does not - sm_90+", sampler.cu:1195-1199).
- DarthCY-K anchor: `DOWN_BLOCKS = LR / WARPS` (:49) / `UP_BLOCKS` (:51) are model-geometry-sized (engines/qfn/src/kernels/cuda/fused_gr.cu:47-52), not a 70-SM assumption.
- The class-already-handled argument: every device spin is single-block — `wait_flag_ge_kernel<<<1,1>>>` (definition verify_kernels.cu:1289-1293, launch :1627), `wait_flag_ge_or_kernel<<<1,1>>>` (:1590), `wait_flag_ge_stamped_kernel<<<1,1>>>` (:1633), `wait_handoff_kernel<<<1,1>>>` (:1357), `wait_copy_i32_kernel<<<1,128>>>` (:1622), `doorbell_wait_kernel<<<1,1>>>` (engines/qfn/src/kernels/cuda/elementwise.cu:217-225). Grids are SM-aware: `min(tiles..., d.sms * d.occ)` (moe_fused_iq.cu:1901-1902) and the sm120 `d.sms >= 80` gate (:1775). NT512 is ported: SAGUARO_GU_NT512 at engines/qfn/src/kernels/cuda/iq_kernels.cu:2012/:2024/:2294/:3978-3981.
- The NT512 prior review exists: commit fdef374246 ("REVIEW-RESULT-port-gu-nt512: MERGE-WITH-NITS ..."), and the card list this report echoes (P40+T4 decode A/B, identity gate first, speed grading/default-flip, optional HIP =1, sm_61+HIP compiles, KQL_GU_P=2 corner) matches that review's GPU list verbatim.

## Findings

### Nits

1. **REPORT-tune-small-sm.md:27 and :40 cite a file name that does not exist** — "reviewed MERGE-WITH-NITS (commit fdef374246, REVIEW-RESULT-port-gu-nt512)" / "already listed by the port's own review (fdef374246)". No `REVIEW-RESULT-port-gu-nt512.md` exists in this worktree or anywhere in `git log --all -- <path>`; commit fdef374246 committed its review as `REVIEW-RESULT.md` (55 lines). The commit hash is correct and unambiguous, so the reference is resolvable — but the file-name form is citation drift of exactly the kind the report's own open question 2 warns about. A one-word fix ("the review in commit fdef374246's REVIEW-RESULT.md") would close it; not worth a re-commit on its own.

### No correctness findings

- The verdict is sound: the four cited upstream changes are basalt-kernel-specific with no counterpart in this tree (each verified above), the class is handled by single-block spins / SM-aware grids / per-card tiles / sm_90-gated-with-fallbacks, and the one F1-class item that landed (NT512) is behind SAGUARO_GU_NT512 with its card A/B already owed from the port's review. The plan's trace-first DOES-NOT-APPLY path was the correct branch.
- The "F1 A/B is VACUOUS — drop it" card recommendation is consistent with the evidence: the cited arms (cseen/L2-prefetch spin on/off) do not exist in this tree, so there is nothing to toggle on mangonel/paul.

## GPU tests owed to the manager (none run here — this review is CPU-only, and the plan names no test module)

- None new from this task. The NT512 A/B owed from the port (fdef374246) stands as the report lists it: P40 + T4 decode A/B (UD-Q4_K_XL + UD-Q6_K_XL) through run.sh with the identity gate first, the speed-grading / default-flip decision, the optional HIP =1 A/B after the CUDA cards are green, the sm_61 + HIP compiles riding the card boxes' builds, and the KQL_GU_P=2 corner only if ever exercised. The up-forks §9 item-1 F1 A/B as written should be dropped per the report (no arms exist in this tree).

## Review-run constraints honored

CPU-only; no CUDA/HIP test binaries, no engine, no nvidia-smi; read-only except REVIEW-RESULT.md; relative paths only; no cd / git stash / pkill -f / pgrep -f; no sub-agents; scratch untouched (nothing new written there); REVIEW-RESULT.md committed named-path with -f past the shared exclude that names it (the house way); no attribution trailers.