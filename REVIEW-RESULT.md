# REVIEW-RESULT — up-strata-1207 (review of REPORT-up-strata-1207.md @ 14085eb51)

Verdict: **MERGE-WITH-NITS**

Diff reviewed: `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` = one file,
REPORT-up-strata-1207.md (+495, report-only per PLAN-up-strata-1207.md:1,5). Against the plan and the
coder's report. No code changed, so the feature-OFF byte-identical, lock/thread/stdout and
generated-file (serve/qfn_engine.py untouched) checks are trivially satisfied; the plan names no test
modules, so none were run and none were owed (REPORT-up-strata-1207.md:492-493 says exactly this, and
§6 lists the GPU card A/Bs for the manager). One substantive finding (N1: the survey's commit window is
narrower than the plan's input definition and the report's hedge points the wrong way), one minor
wording finding (N2), two observations. Everything inside the reviewed 172-commit window verified
accurate — see the verification summary at the end.

## Findings

### N1 — the "172 commits since 2026-12-04" window is a narrower cut than the plan defines, and open question 1 hedges in the opposite direction (REPORT-up-strata-1207.md:14, :160, :466-470)

- **What the report says**: the input is "172 commits since 2026-12-04" reconstructed "via `git log
  FETCH_HEAD --since=2026-12-04`" (REPORT-up-strata-1207.md:14, :468-469); §2's title repeats "the 172
  commits since 2026-12-04" (:160). The plan's input spec is "every commit since 2026-12-04, one line
  each" (PLAN-up-strata-1207.md:2).
- **What I verified**: the 172 set is exactly reproducible as the upstream-main commits with committer
  time >= 2026-12-04 11:17:05 -0800 — the timestamp of f0193c5da, the oldest member (the window is
  self-defined by its own oldest commit). But `--since=2026-12-04` date-only returns 117-123 in this
  environment, not 172 (and FETCH_HEAD is shared mutable state — it drifted between two of my review
  runs), so the stated method line does not reproduce the stated count. More importantly, the full
  Dec-4-to-5 window on upstream main is **474 commits** (by both author and committer date, `git log
  209be8e61` filtered on the date field): the surveyed 172 exclude **~302 commits from the first ~11
  hours of Dec 4**, including the whole f-0226/int-0226 **0.2.26 integration cycle** (95 of the 302 name
  0.2.26/f-0226/int-0226 explicitly — KV cache formats fp16, Strix Halo/SYCL enablement, the RDNA gr
  read table, metal STEPPROF, q4 host fixes, release tooling) and **1897420aa, the first q4lite commit**
  the report itself cites as the structural starting point of Strata's Qwen4 engine (:35-37). The
  0.2.26 cycle is also not covered by the previous intake: pk2 is the **0.2.25** batch (REPORT:17-18).
  So under the plan's natural reading the survey covers 172/474 of the window.
- **Why it is not FIX-FIRST**: the originals are genuinely outside the worktree (verified:
  plans/q1/upstream-1207/ is in neither the tree nor any ref's history, `git log --all --
  plans/q1/upstream-1207` empty), the run rules forbid reading them, the coder did the only possible
  thing (reconstruct + disclose + instruct re-run), and every classification inside the 172 is accurate
  (verification summary below). The gap is a scope question only Ken's original can settle.
- **The disclosure is real but mis-directed**: open question 1 (:466-470) warns "If Ken's originals
  differ (e.g. a narrower commit window or a curated PR list), re-run the survey against them" — that
  hedge assumes the reconstruction might be *wider* than Ken's set. The actual risk is the opposite:
  the reconstruction is *narrower* than the plan's "every commit since 2026-12-04". A reader of the
  report alone would not learn that ~302 same-window commits (the 0.2.26 cycle) went unsurveyed.
- **Recommended follow-up (for the manager, not a blocker to this report)**: before acting on the §1
  top-10, cross-check the window against Ken's original input file; if the intent was "all of Dec 4 on",
  schedule the 0.2.26-cycle triage (~302 commits) as a follow-up survey; tighten the method sentence at
  :14/:160 to the actual boundary (committer time >= 2026-12-04 11:17:05 -0800) and flip open question
  1's hedge direction.

### N2 — §2's accounting parenthetical mis-describes 3 of the 16 group-level commits (REPORT-up-strata-1207.md:163-167)

"the remaining 16 (the merge commits of the feature branches already covered, plus the Strata app /
Models-page / download commits)": 13 of the 16 fit that description (5 merges, 6 app/Models-page/
Terminal/desktop-app, 2 download), but 3 do not — 2bdd134a2 (serve: a Qwen4 GGUF run starts with a bare
--vision), 8c11b46e7 (settings register: the --loop help line) and fcffc7388 (qwen4: --vram-reserve
1536 on a Windows display card) are serve/settings/Windows commits, not app/Models-page/download. The
count of 16 is exact (I set-differenced the input file against the report: exactly 16 input hashes never
appear in it), and each of the 3 is still covered by a declared class (2e's --vision ALREADY-HAVE; the
Loop NOT-APPLICABLE rule; §5's Windows-specific class), so "All 172 are accounted for" (:163) holds —
the parenthetical is just incomplete. Wording-only nit.

### O1 — §3 subgroup counts are keyword/classifier-dependent (REPORT-up-strata-1207.md:310-326)

Independent scan of scratch/Niko1221_Strata.prs.txt reproduces P40/Pascal 4/4 and gfx12/RDNA4 16/16
exactly, and [GUI] 75, [Engine] 796, [TUI] 33+1=34 exactly — but T4/Turing comes out 19 vs the claimed
27, Mac/Metal 68 vs 70, and Intel/SYCL/Arc/Xe2/XMX 56 (title keywords) to 73 ([Engine] branch
keywords) vs the claimed 74. The counts are descriptive statistics for triage ordering, several rows are
hedged with "~", the report attributes them to the prs file, and none affects a §1 decision. Observation
only; a re-run against Ken's originals (N1) should recompute them anyway.

### O2 — §4's "data/draft_vocab_*.bin" names generated artifacts that are not in the tree (REPORT-up-strata-1207.md:415)

"mtp.cpp:802 — --draft-vocab, data/draft_vocab_*.bin": the flag and the generator are committed
(engines/qfn/src/core/mtp.cpp:802, tools/draft_vocab.py) but no data/draft_vocab_*.bin file is in the
repo (generated artifact, consistent with the repo's convention of gitignoring generated binaries such
as bench/tiny-*.gguf). The wording mirrors our own code comment (mtp.cpp:781 uses the same path
convention), so the claim "our mtp.cpp already carries --draft-vocab" is true and no reader is misled
into thinking a port is needed — only a moment's search for the bin. Observation only.

## Verification summary (what I checked, and it is clean)

1. **Diff scope**: `git diff --stat ec20e9978..HEAD` = REPORT-up-strata-1207.md only, +495/-0. No code,
   no generated file, no test, no doc touched. `git status` clean; nothing scratch-related committed
   (scratch/ is gitignored, .gitignore:22).
2. **Tests / GPU**: the plan names no test modules (PLAN-up-strata-1207.md:1 "REPORT ONLY - no code
   changes", :5 "No builds, no GPU runs"), so none were run and none were owed; the report says exactly
   this (REPORT:492-493) and lists the card A/Bs the ports need for the manager (§6, REPORT:444-462).
   I ran no GPU command, no build, no engine, no nvidia-smi, and no test module.
3. **Commit hygiene**: single commit 14085eb51, report only, named path; no Co-Authored-By /
   Claude-Session / Assisted-by lines (grepped the message); force-added past the shared exclude — I
   verified via `git check-ignore` (a git operation; I never read the external file) that the shared
   info/exclude names REPORT-*.md (line 28) and PLAN-up-strata-1207.md (line 708), and that the PLAN is
   left uncommitted exactly as the commit message declares (REPORT:494-495). House way honoured.
4. **Upstream evidence base**: all 16 cited upstream commits exist in this worktree's object store
   (`git cat-file -t`), and their subjects/dates match the report's descriptions: 9fd631cf9 / f2fb0fef8 /
   b5d5ea929 (int8 WMMA gfx11/gfx12), 032fe60b2 (one-stream MTP graphs, #7882), 34b21d389 (KV remap
   fix, #7884), c0120dde4 (GU_NT512), f0193c5da (PF_FUSED_KQD), a97fe55c7 (MTP VRAM reserve),
   de8d8c508 (C1 drafting), 597f5f86a (Metal hc tensor types), 1897420aa (q4lite first commit),
   46fb5a663 / ba384c847 / 9f7f0a994 / ce3a957d8 / 8f63c205a. FETCH_HEAD's tip is 209be8e61, dated
   2026-12-05 — matching "main @ 209be8e61 (pushed 2026-12-05)" (REPORT:9).
5. **Quoted measured numbers**: every number the report attributes to an upstream commit matches the
   commit body verbatim — x2.03/x2.05 (4K 1498->3036, 16K 1500->3078) and golden top-1 0.97587 / KL
   0.014301 4/4 (9fd631cf9); 46->129 tok/s and the window_ok()/GRAPH/ONE_STREAM mechanism (032fe60b2);
   the ROCm 7.10-7.13 fault string "forward: ids H2D: an illegal memory access", the R9700 gfx1201 +
   RX 6700 XT reproduction, the 7.16 pass and STRATA_Q4_ELASTIC_KEEP=0 (34b21d389); +4.6/+8.4 % (5090),
   +1.9/+6.1 % (4090), sm_86 no-gain, sha256-identical 36-probe dumps for UD-Q4_K_XL/Q5_K_XL/Q6_K_XL,
   "unset = on for compute capability 12.0 and 8.9" (c0120dde4); +11/+11/+15/+16/+17 % and
   0.96910/0.021524 -> 0.97031/0.020915, flips 2->0 of 4,659, off = bit-identical, RTX PRO 6000 ABBA
   medians of 6 (f0193c5da); the five OOM start failures, 457 MiB weights+experts, 350 + 0.07/chunk-token
   graphs, 300 MiB/slot, the "then no drafter; one log line per step, never a failed start" ladder
   (a97fe55c7); --lookup/--lookup-cons/--lookup-max-t/--num-draft, windows of 2..16 tokens, accept over
   16 argmax rows, --mtp-tail, --spec up to 8, --mtp-conf, STRATA_SUFFIX_CONS/STRATA_SUFFIX_DIGIT0,
   c1json 7 kinds x 1K/8K (de8d8c508); M5 Max golden 0.97951/0.010954, flip rate 0.00000, 73.7 tok/s
   (597f5f86a); x2.21 Compact (b5d5ea929).
6. **Our-tree file:line citations**: all verified — q8_warp_load.cuh:1 (SAGUARO_HC_Q8_COALESCED, "every
   global read 4 bytes wide and aligned ... byte for byte what q8_ld16 reads"); mtp.cpp:802
   (--draft-vocab); layer.cpp:709/:1400 (kv_per_slot, ElasticPool); qsa_pattn.cu:63 (static_assert
   G==12||G==8); gdn_chunk_sm75.cuh ("all 64 blocks are resident on a 40-SM T4", 32 KB XOR-swizzled
   hi/lo); generate.cpp:895/:3393 (--vision), :1832 (mrope table), :772 (vram_reserve_mib = 700);
   window.cpp:226 (the MTP draft layer, MTP GGUF from tools/mtp_pack.py); expert_cache.cpp:75
   (read_expert_profile, STRP magic) and :514 (the verbatim "K/V may later take some of them (and give
   them back)" structure); session_dir.cpp:747 (NVMe reader pool); moe_fused_iq.cu:91 (Aurora, "opt-in,
   HIP gfx11 only"); verify.cpp:1134 (HIP window-stream priority comment); fused_gr.cu:2336 (x.mixed,
   q8_down/q8_up); dflash2.cu:659 + dflash2.hpp:93 (shape-aware geometry fields); suffix_drafter.hpp:1
   and :33 (--lookup-chain); prefill.cpp:4566-4580 (SAGUARO_IDX_FP16_CHECK); stubs_144.cpp (NVFP4
   stubs); include/strata/kernels/mrope.hpp; NOTICE.md:7-9 (Strata MIT credit, "kept unchanged");
   docs/UPSTREAM.md:3-6 (the 2026-12-05 fork, "triaged (take / port / skip) ... ported by hand onto our
   own code"); tools/qfn/kl.py; engines/qfn/strata_control/vision_reader.py.
7. **Negative claims**: k_hc_nd is absent from engines/qfn (grep); no FP16 indexer-key path exists
   (only the CHECK tool and experiment comments); the pk2 switches (STRATA_DEQUANT_SIDE / PLE_COMPACT /
   PLE_COPY_STREAM / EMBED_VRAM / GRAPH_PRIO / MMVQ_IL_PF) have 0 matches in the 172, and the seven
   upstream switch commits exist, all dated 2026-10-26 (56d98f164, 8b95bffb0, 0049fa73f, dc390c386,
   884e37dfd, d6428bf29, 17b08c963) — the "Oct-26 ... not in the 172" claim (REPORT:17-21) checks out;
   branch saguaro/pk2-strata-0225 exists with the WIP parity-test commits; our-history citations
   26a5a741c / 1b5f547cf / 7bc1bbb3e / 6c812b2c5 all resolve with matching subjects.
8. **Input files**: scratch/Niko1221_Strata.commits.txt = 172 lines, scratch/Niko1221_Strata.prs.txt =
   1114 lines, matching the report's counts; every one of the 172 hashes exists in the object store and
   is an ancestor of main tip 209be8e61; a 72-number PR sample from the report's tables found 71 in the
   prs file (#3712 is legitimately absent — it is the merged PR that #3779's title references, not an
   open PR, and the file holds OPEN PRs only).
9. **Rules**: the report contains no absolute paths outside the repo (grep for /data, /tmp, /opt clean);
   no secrets in the report or the scratch inputs (token/key/credential greps clean); the reconstruction
   is disclosed as scratch working data, not committed. My review stayed inside the worktree: relative
   paths only, scratch files only under scratch/, the shared exclude pattern checked via git check-ignore
   (a git operation) and never by reading the external file, no cd, no git stash, no sub-agents, no GPU.

## GPU / test notes for the manager

None added: the plan names no test modules, so none were run (CPU-only inspection and git/object-store
queries only). The card A/Bs the §1 ports need are already listed in the report's §6 (REPORT:444-462:
RX 9070 XT int8-prefill / one-stream MTP / elastic-KV / dflash2 / IDX_FP16; T4 fused-prefill + GU_NT512;
P40 GU_NT512 + HC_Q8 staging; M2 hc-read tensor types; all-cards MTP reserve ladder). One review-side
item the manager may want before a re-run (N1): confirm whether Ken's original
plans/q1/upstream-1207/Niko1221_Strata.commits.txt covers all of Dec 4 (474 commits) or the 11:17-cut
window (172) — if the former, the 0.2.26 cycle (~302 commits) needs its own triage pass.