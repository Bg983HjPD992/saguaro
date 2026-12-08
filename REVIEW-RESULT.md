Verdict: MERGE-WITH-NITS

# REVIEW-RESULT.md - p40-port-audit (review of the 39-branch Pascal sm_61 port audit)

The diff under review (ec20e9978..HEAD) is exactly one commit (040e35003), one file, +198/-0:
REPORT-p40-port-audit.md. No code, no generated file, and the plan names no test module (it is a "Read only"
plan), so the correctness / feature-OFF byte-identity / lock / thread / stdout-interleaving /
generated-file (serve/qfn_engine.py untouched - extractor rule not engaged) / test-exercise checks are
vacuously satisfied: nothing in the tree can change behaviour. What a review can still find wrong is the
report's own factual content - its file:line citations, its quotes of the branch reports, its counts and its
GPU-test instructions. I re-verified the load-bearing claims independently (anchors in the section below);
three nits came out, none of which changes the audit's verdicts or the manager's decisions.

## Findings

### N1 (minor) - "run.sh exists on the branch" is false for ling-topk; the ds4-decode-graphs row names a script the branch does not carry either
- REPORT-p40-port-audit.md:154 (section 6 item 1, the batch's top-priority row): "`run.sh p40` ... (run.sh
  exists on the branch)". The ling-topk branch tree contains no run.sh and no scratch/ path at all
  (git ls-tree -r saguaro/q1-port-ling-topk | grep -c scratch -> 0). The port's own committed
  REPORT-port-ling-topk.md:6 says "the card script is scratch/port-ling-topk/run.sh" and :135 gives its usage
  - scratch, untracked, never committed on that branch. Contrast the branches that do commit it with -f
  (strata-mtp-vram's scratch/port-strata-mtp-vram/run.sh, ds4-layer-yield's, basalt-gate-expf's are all in
  their trees), a distinction this audit otherwise tracks carefully. A manager following item 1 finds no
  script on the branch; the committed port REPORT documents the path and the p40 mode, so it is recoverable,
  but the parenthetical as written is wrong.
- REPORT-p40-port-audit.md:83 (section 3.3 ds4-decode-graphs row) likewise measures "eager-against-graphs
  tok/s (run.sh per class)" - that branch's REPORT-port-ds4-decode-graphs.md:130 states the card script is
  "scratch/port-ds4-decode-graphs/run.sh (scratch, not committed ...)". Softer (no on-branch claim is made
  there) but the same gap: the script the row names is not in the branch.
Suggested fix: correct the :154 parenthetical to point at the ports' committed REPORTs for the script
locations (or note which ports commit run.sh and which keep it in scratch), and give ds4-decode-graphs' row
the same pointer.

### N2 (minor) - section 4's "default-on changes a P40 build does get" enumeration omits two default-on changes the report's own tables classify
- REPORT-p40-port-audit.md:130-133 lists ling-topk, glm-hc3-deadlock and the three host-side robustness ports.
  Omitted: maya-630's SAGUARO_GLM_ROUTE_ONE - on by default (the branch diff's docs row reads
  "SAGUARO_GLM_ROUTE_ONE | on"; src/kernels/cuda/glm_fast.cu reads the env with a default-on path and =0 as
  the A/B arm) - which the report's own :92 classifies "new path for a GLM-on-P40 run only (default on)"; and
  maya-941-metal's server half (serve/server.py, PAUSE keep when SAGUARO_CANCEL_STOP != 1), on by default per
  :112. The section's headline still holds - ROUTE_ONE is bit-for-bit identical ("The same experts, weights,
  plan, table edits and request bit for bit", the diff's own words) and GLM-target-only, and 941's half is
  serve/server.py host-side, not an engine build - but the enumeration contradicts the report's own 3.4/3.7
  rows, and glm-hc3-deadlock (also GLM-only) is in the list while maya-630 is not.
Suggested fix: add the two names to the :130-133 list; both are already correctly classified in 3.4/3.7.

### N3 (trivial) - attribution of the gu-nt512 "P40 ... 14 SM" note
- REPORT-p40-port-audit.md:68 attributes "P40 ... 14 SM - the few-SM case ... worth a card A/B" to "upstream's
  own note". The phrase lives in the gu-nt512 port's committed REPORT-port-gu-nt512.md:114, introduced there
  as "The report itself flags exactly these cards as the open A/B" immediately after quoting upstream's own
  rule for unmeasured cards - whether it is upstream's note or the port's is ambiguous, and it appears nowhere
  in the branch's code diff (grep of scratch/p40-audit/diffs/gu-nt512.diff: no hit). Substance unaffected: the
  few-SM A/B is owed either way and the quoting REPORT is committed where the manager can read it.

## What I verified (independent re-checks; all read-only, inside the worktree)

Diff scope and hygiene:
- ec20e9978..HEAD is exactly 040e35003, one file, +198/-0 (git diff --stat); worktree clean before and after
  my review; named-path commit; no Co-Authored-By / Claude-Session / Assisted-by lines (grep of the commit
  message: 0 matches).
- The plan's "never commit REPORT/PLAN files" deviation is disclosed at REPORT:10-12 and matches the three
  cited precedents, all present and identical in pattern: 9d2234182 (REPORT-port-maya-1045.md), d38c6bec3
  (REPORT-port-basalt-sizing.md), ff2e8b2b7 (REPORT-port-poly-defect-audit.md) - each force-added past the
  shared exclude with the same precedence note, PLAN left uncommitted.
- Exclude claims exact: REPORT-p40-port-audit.md is named at the shared info/exclude line 837 and
  PLAN-p40-port-audit.md at :836 (git check-ignore --no-index -v, rc 0 - probed through git only, never read
  directly); the wildcard REPORT-*.md is at :28 and REVIEW-RESULT.md at :42.
- No secrets and no paths outside the repo in the report (grep for /data, /tmp, /opt, api-key, token, secret,
  password, sk-: the only matches are technical "token(s)" throughput usages).

The audit's factual anchors:
- 39 q1-port-* branches (git branch -a | grep -c -> 39); card-batch has 0 commits over dev
  (git rev-list --count saguaro/dev..saguaro/q1-port-card-batch -> 0), matching REPORT:56-58.
- tools/check_pre75.py: scan set = IK2_TARGETS / LING_TARGETS + its three CUDA tests / DS4_TARGETS /
  QFN_TARGETS (strata, strata_kq, strata_kq_tab) (tools/check_pre75.py:57-62); worlds __CUDA_ARCH__=610 plus
  the build's own macros (SAGUARO_PRE75_BUILD, SAGUARO_IK2_PASCAL, MAYA_DS4_IQ_ONLY/DS4_IQ_MIN_FORMS)
  (:51-55); offender patterns __nanosleep / wmma / __reduce_*_sync / __match_*_sync / grid sync /
  mma.sync|wgmma|ldmatrix|cp.async (:36-44) - the report's description (REPORT:23-27) is exact. The maya (GLM)
  target is absent from the scan set, so open question 1 (REPORT:173-176) is real and correctly framed.
- scratch/p40-audit/pre75.txt: 40 runs, 40 rc=0, 0 non-zero; 181 sources on the base and on 37 branches, 182
  exactly on hip-int8-prefill and poly-draft-head - matching REPORT:39-41, 125-127, 143-145. The two 182s are
  the two .cu additions I confirmed in their CMakeLists hunks (i8_dir.cu into the HIP-language mmq source list;
  mtp_head2.cu into the strata_kernels source list). The 13 report-only branches' diffs are 0 bytes (trees
  byte-identical to the base), and scratch/p40-audit/trees/ is empty - the exports were deleted as
  REPORT:194-196 claims.
- CC floors, all as REPORT:18-22 states: QFN 61 (tools/qfn_fit.py:36), DS4 61 (saguaro.py:610, "Pascal on
  again" 1.2.8 P3), Ling 61 (tools/ling_fit.py:81), GLM 60 (saguaro.py:133, with "every Pascal card" at
  saguaro.py:884 - the report's citation is exact), ik2 60 (tools/ik2_fit.py:39), MiniMax 70/80
  (saguaro.py:713-714), Hy4 70 (tools/hy4_fit.py:17); CC_FLOORS at saguaro.py:885-886. CUDA 13 refuses
  Pascal/Volta up front (tools/build.py:72, 169, 187, 231). docs/SPEEDS.md's P40 rows carry exactly
  17.8/411 and 70.0/990 (1x) and 30.8/302, 18.1/339, 55.0/704 (2x), in the two Qwen columns only
  (docs/SPEEDS.md:12-13) - and the GLM/DS4/Ling/ik2 P40 cells are empty, matching "buildable but no
  served/measured row". The setup writes --ssd-cache only on HIP, non-Windows (saguaro.py:8722-8723), matching
  the maya-1045 row's "disabled by default on NVIDIA".
- Per-port switch/default spot checks against scratch/p40-audit/diffs/ - every one matches REPORT section 3:
  gate-expf (option(SAGUARO_GR_EXPF_GATES ...) OFF), draft-costing (SAGUARO_SPEC_CAL / SAGUARO_SPEC_DRAFT_RULE,
  cal_prior_ = false), c1-drafting (SUFFIX_CONS/DIGIT0 "unset (plain lookup)" / "unset (off)" rows), mtp-vram
  ("off ... the run is not bit-identical to the default start"), gu-nt512 (gu_nt512(): unset -> ON only at
  cc 12.0/8.9, OFF everywhere else, HIP off unless =1 - i.e. OFF at 6.1; kernels compiled into iq_kernels.cu),
  poly-draft-head (SAGUARO_MTP_HEAD2 off; mtp_head2.cu joins the strata_kernels sources; 152 MiB; the
  "the draft's guesses from a 2-bit copy" engine line), poly-basinkv (basinkv.cpp/.cu build only into
  basinkv_host_test/basinkv_test - no production target, the CMake comment itself says the QSA wiring is a
  follow-up), hip-kv-graphs (the whole block under #if defined(SAGUARO_USE_HIP)), hip-int8-prefill (PF_I8 and
  PF_FUSED_DIR both default-off getenv reads; the w11_direct kernel body under #if STRATA_NAT_WMMA,
  gfx11/gfx12 only; i8_dir.cu HIP-language with the header's #if !defined(__HIPCC__) stub), idx-fp16-rope-lazy
  ("Only HIP builds have the FP16-key scorers; elsewhere the setter" refuses), mmap-page-bound (three flags:
  --ssd-expert-cache-mib 0:off, --ssd-expert-cache-headroom-mib 0:off, --drop-expert-pages off), memhold
  (256 MiB mlock chunks, soft->hard RLIMIT_MEMLOCK raise), robustness (job_of reset on every dispatch return +
  the residency-table guard), ple-reader-lock (submits outside the lock, collect spins 2 ms), ds4-decode-graphs
  (off, fail-closed disarm), ds4-layer-yield (off, one GPU), maya-1045 (no new switch), glm-hc3-deadlock
  (cudaLaunchCooperativeKernel - a host API valid from CC 6.0 - with the "cooperative launch refused ... the
  spin barrier cannot run" fallback; glm_fast.cu + the HIP #define mapping), maya-630 (ROUTE_ONE on by
  default; files confined to glm_fast.cu / CMakeLists / docs / tests), maya-960 (DEMOTE/ADMIT off), maya-1166
  (GLM_LOOKUP unset off; glm_dflash.cu wiring), ling-topk (45 added lines, all inside the host-side
  build_target_dist of src/ling/ling_main.cu - no __global__/__device__ movement), hy4-lend (off; HY4F.MIN_CC
  70 refuses Pascal), poly-hip-gdn-mma (dispatch gated on gfx_arch_is_gfx12_wmma + SAGUARO_GDN_CHUNKED
  opt-in; the WMMA .inc is HIP-world).
- The QFN-unaffected claim for 941's server half checks out at the mechanism level: can_pause comes from the
  engine's READY capability words (the diff's StrataEngine hunk assigns e.can_pause from the READY parse,
  scratch/p40-audit/diffs/maya-941-metal.diff:832; serve/qfn_engine.py:921, :1019 parse ready_words), and the
  QFN engine prints only "READY %lld stop" (engines/qfn/src/program/generate.cpp:14365) - no pause word, so
  the new PAUSE-keep path cannot fire for QFN on a P40 box.
- The base pre-existing gates the report names are real: native_supported refuses everything but Q2_0/Q2_0 on
  t75 (engines/qfn/src/prefill/moe_fused_iq.cu:1433; t75 is set for major < 8 at :1310-1311, so the P40 is in
  that class), and the QSA thread scorer's default is sm75_default - Turing on, opt-in elsewhere via
  SAGUARO_SCORES_THREAD (engines/qfn/src/kernels/cuda/qsa_select.cu:1922-1934).
- "No port raises a CC floor, adds an sm_75+ gate, or changes a numerics-changing default ON" (REPORT:130):
  no diff touches saguaro.py / VERSION / CHANGELOG / any *_fit.py (0 matches across the 38 diff files), and 0
  added lines across all diffs contain __CUDA_ARCH__, >= 700/750 or SAGUARO_PRE75_BUILD guards. The only
  intrinsic-looking added lines are the __builtin_amdgcn_wmma_* builtins (HIP-only files/guards), the gfx12
  WMMA dispatch (gfx12-gated), comments, and cudaLaunchCooperativeKernel - exactly the report's
  characterisation at REPORT:128-129. No diff references src/ik2 (grep: 0 files), matching REPORT:119-121.
- Review-trail count (REPORT:177-183): 22 branches carry a committed REVIEW-RESULT.md and every one ends
  MERGE or MERGE-WITH-NITS (strata-mtp-vram's after H1's revert: "the FIX-FIRST blocker H1 is verifiably
  fixed"); maya-960's trail is its FIX-REPORT.md plus two fix commits ("merge-ready per the review") - 23
  total, matching the report; the other 16 branches have none, and the report's list of those 16 matches my
  enumeration exactly. No FIX-FIRST stands open on any branch head.
- The quotes the audit takes from the branch reports are verbatim there: strata-mtp-vram REPORT:144 ("The
  tight-card ladder is the P40's everyday shape - expect the note lines to fire"), gu-nt512 REPORT:114,
  ling-topk REPORT:155 (the P40 YES row) and :160-161 (upstream's +18% measured on gfx1100), ds4-decode-graphs
  REPORT:137 (P40 applies, CUDA 12.x required), maya-941-metal REPORT:90 ("P40 sm_61 APPLIES the same way if a
  pause-capable config").
- GPU discipline: nothing in the diff could run, and I ran nothing on a card - no CUDA/HIP binary, no engine,
  no nvidia-smi, no build, no test module (the plan names none, and the report says the same at REPORT:141-147:
  "No repo test module ran (none named by the plan; nothing in the tree changed, so none was owed)"). The
  check_pre75 runs I examined are source-analysis only, and the tool's own docstring confirms it reads sources,
  not binaries.

## GPU tests left to the manager

None added by this review - the diff is a report. The audit's own section 6 list (REPORT:149-169) stands as
the card batch's input, with N1's correction applied to item 1 (ling-topk's run.sh is scratch/port-ling-topk/
per the port's committed REPORT, not on the branch) and the same note for item 3's ds4-decode-graphs script.

## Reviewer disclosures

Read-only review: this file is the only thing written or committed (REVIEW-RESULT.md itself committed with -f
past info/exclude:42, named-path only, never git add -A). No sub-agents; no git stash; no pkill/pgrep -f;
relative paths only; no cd; the coder's scratch evidence under scratch/p40-audit/ left exactly as found;
nothing outside the worktree read, listed or written - the shared info/exclude was probed only through git
check-ignore (git's own metadata reads on every command, the house-disclosed pattern); no GPU, no engine, no
nvidia-smi, no build, no test module run.