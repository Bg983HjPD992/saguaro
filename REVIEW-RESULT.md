# REVIEW-RESULT - up-sweep-1214 (second pass, diff 6741fa171e..HEAD)

MERGE-WITH-NITS

The first review (b14e10429a) returned FIX-FIRST on the truncated REPORT; the fix commits
186dcafef3 (completion) + 83f47406df (NIT-1..4) + def0c2052d (FIX-REPORT.md) resolve it. This
pass re-reviewed `git diff 6741fa171e8302fd5785dbed3c5af00b95af38b4..HEAD` (def0c2052d) against
PLAN-up-sweep-1214.md and the completed REPORT-up-sweep-1214.md (678 lines, ends cleanly), and
re-verified FIX-REPORT.md's claims. The diff carries three files - REPORT-up-sweep-1214.md (the
plan's deliverable), FIX-REPORT.md, REVIEW-RESULT.md (this review) - and no code, so the brief's
code checklist stays vacuous: feature-OFF paths byte-identical trivially (nothing changed), no
locks/threads/stdout work, serve/qfn_engine.py untouched (the source+generator rule is not owed),
the plan names no test module so none run and none are owed. The remaining findings are all
NIT/INFO: citation and window-stat slips in the report; no finding blocks merge.

## 0. What was verified this pass (beyond the first review's ~30 anchors)

- **Prior findings re-checked against the current text**: HIGH-1 resolved - §0-§8 all present,
  §2.1's card-test-owed bullet finished, §2.2-§2.6/§3/§4/§5/§6/§7/§8 and the footer written, the
  file ends cleanly (678 lines, no trailing newline, matching the house convention the
  FIX-REPORT.md discloses). NIT-1 fixed: REPORT:15 and :324 now cite drafting.py:146 for
  `ENGINE_SERVES_DFLASH2 = False` and :141-145 for the flip note - both re-verified against
  `engines/qfn/strata_control/drafting.py` (the comment block at :141-145, the flag at :146).
  NIT-2 fixed: REPORT:168 now cites frontend.py:1268-1290 / :1278-1280 (anyOf/oneOf loop) /
  :1281-1283 (allOf) - re-verified exact (`def may_be_string` at :1268, the `("anyOf", "oneOf")`
  loop at :1278, the allOf branch at :1281). NIT-3 fixed: REPORT:90-91 now cite the hold-back
  decisions frontend.py:2269 `_hold` (verified at :2269), :2313-2349 written-marker hold-back
  (verified at :2313-2316 and `keep = self._hold(...)` at :2349), :2421 call_start hold (verified
  at :2421-2422); the finish() docstring the CHECK verdict stands on is exact at :2563-2564.
  NIT-4 fixed: "three main-commit JSONs (basalt/poly/strata; Maya unmoved, none fetched)" at
  REPORT:62 and :649, "62 PR bodies" at :49/:63/:619 - bodies/ holds 62 files, 20 basalt + 10 maya
  + 13 poly + 19 strata, verified; the three JSONs exist in scratch/. The headline's count is now
  "three items closed with anchors this run" (REPORT:19), matching §1's three ALREADY-HAVE
  closures (Strata #9240 §1.3, Basalt #2373 §1.4, Basalt #2305 §1.5) - the first review's
  un-checkable "six" is gone. INFO-1: no change, as the first review found the recovery sound.
- **The numeric partition, re-derived programmatically from the surviving scratch data** (the
  FIX-REPORT.md's central claim): window_pr_nums.txt 258 distinct, prev_pr_numbers.txt 584
  distinct, intersection 91, difference 167 - exact. Per-repo (line-leading numbers of the four
  prs_*.txt lists, basalt including prs_basalt_p2.txt): Strata 91 window / 60 unmatched, Basalt
  136 / 84, Maya 12 / 8, PolyStrata 19 / 15 - the FIX-REPORT's "(strata 60, basalt 84, maya 8,
  poly 15)" breakdown exact, and 91+12+19+136 = 258 consistent with §0's window contents. The
  report's §3.1-§3.6 + §1 + §2 + §2.6 number lists were extracted and diffed against the computed
  167: **exact set equality** - 167 listed, zero listed-but-not-unmatched, zero
  unmatched-but-not-listed; §3.2-§3.5's 134 (42 strata + 76 basalt + 6 maya + 10 poly) plus §3.1's
  10 unmatched plus §1's 9 plus §2's 5 plus §2.6's 9 = 167, with §3.1 row 7's #2646-#2654 counted
  in §3.3, not twice. §3.6's Maya four (#941 #1673 #1687 #1722) match Maya's 12-8.
- **§4's tag comparison against the surviving data**: strata_v0231_files.txt = 109 files, the only
  `engine/` entry `engine/CMakeLists.txt`, no engine source - the "app-layer in substance" claim
  holds; strata_main.json 46 commits tip 53f58154dc, basalt_main.json 68 commits first
  2026-12-14T03:15:43Z, poly_main.json 20 commits - the §0 window contents' commit counts exact.
- **§2's figures against the surviving PR bodies** (the FIX-REPORT's verification claim): #8809
  (+26-30%, the 182/157/144-vs-159/129/130 gfx1100 report at bodies/strata_8809 line 34, md5
  009cafa0..., 436/584, 544 MiB vs 2.2 GiB) all exact; #9774 (7.02->6.66 s, 172.4->165.8 s,
  1,078.4->1,119.4 tok/s, 178 sizes bitwise OK, T 2048/4096 crossovers, output projections left out
  at 0.86-1.00, based on 53f58154d) all exact; #9770 (3.961->3.610 s, 22.882->19.439 s, control
  3.969) exact; #9748 (395.23->461.80, the three pairs, 148->50 launches 67.77->22.85 ms,
  8,849->50 39.77->19.69 ms, +1.60% trunk+GDN) exact; #6176 (664.5 vs 669.0, 3608 vs 3079 +17.2%,
  KL 0.06949 vs 0.06238, +0.00530, t +3.44, top-1 98.31%) exact. The FIX-REPORT's two
  conflation corrections check out: #9774 is based on 53f58154d (v0.2.31), and the parity-tool
  anchors are gemm_f32_parity.cu:4-7 / :9 (--qwen4) / :12-13 (the experimental-CUDA-12 exit note -
  verified at those exact lines).
- **Tree anchors in the newly written sections**, all re-verified this pass: gemm.cu:1072-1080
  `dense_f32_on` (cc 60-69 gate inside), :1087 `dense_f32_min_t`, :1088-1095 the kQwen4 branch
  with the :1089-1090 "not yet measured on a P40" comment and the :1091-1093 placeholders
  (256/512/4096 - the report's "their crossovers sit ABOVE our placeholders" is right: 2048/4096
  vs 256/512), :2015 the cc 60-69 route gate; nv_defaults.cpp:85 `{"SAGUARO_DENSE_F32", "1"}`
  inside the `mj == 6 && mn == 1` (sm_61) branch - "on sm_61 it is already a default" exact;
  arch_defaults.cpp:117 `{"SAGUARO_HIP_WMMA", "1"}` exact, and prefill.cpp includes
  qsa_prompt_attn.hpp with the WMMA gate at :361; generate.cpp:1180-1185 the --kv ladder (fp16|
  int8, q4_0 "4-bit K/V after a Hadamard rotation (PR #21)", k8v4), kv_q4.cu:1-2 the Walsh-
  Hadamard header, :7226-7228 SAGUARO_MTP_DRAFT_PASSES default off, :7272 the serve/batch/split
  refusal (the §2.1 gate claim), :12462-12487 the MTP pass runner; server.py:8923-8947
  `watch_client` (cancel.wait(every) 0.5 s, non-blocking select, MSG_PEEK - the §3.3 #2660
  DOES-NOT-APPLY verdict's evidence, exact); layer.cpp:2473-2565 the elastic KV window shrink
  (§1.12's cite, endpoints exact); conversation_copy.hpp / expert_source.cpp / pinned.cu all
  exist (§1.2/§1.8).
- **Hygiene**: no path outside the repo in REPORT or FIX-REPORT (the only /data mention in the
  three docs is this review's own disclosure that the plan's sibling-worktree path was not read);
  credential-pattern scan of REPORT + FIX-REPORT clean (the "token" hits are all token-cap/token-
  rate prose); the four fix commits are named-path single-file commits with no attribution
  trailers; PLAN-up-sweep-1214.md uncommitted (excluded via the shared info/exclude - confirmed
  through `git check-ignore`, the file itself outside the worktree and not read); scratch/
  gitignored (.gitignore:22) and uncommitted; the worktree was clean before this review's scratch
  writes.

## 1. Findings

### HIGH
None. The prior HIGH-1 is fixed and verified; the report now delivers all three plan items -
(1) §1's 15 crash/wrong-output/hang items each with our file:line and an APPLIES /
DOES-NOT-APPLY / ALREADY-HAVE / CHECK verdict, (2) §2.1-§2.5's top 5 speed items each with what /
their numbers and hardware / our file:line / the switch / the card test owed, (3) §3's ranked
remainder - plus §4's tag-code comparison and the disclosed skip-list method.

### NIT
- **NIT-1 §1.13 cites a file that does not exist** (REPORT:279): "Our slot logic (`slot_of`
  readers, `engines/qfn/src/core/generate.cpp` per the up-forks-1213 audit list)". There is no
  `engines/qfn/src/core/generate.cpp`; the slot_of readers live in
  `engines/qfn/src/program/generate.cpp` (and `src/core/expert_cache.cpp` / `expert_source.cpp` /
  `remote_experts.cpp` / `peer_experts.cpp`), and the audit list itself (scratch/
  prev-up-forks-1213.md:127, recovered) cites "generate.cpp:8875/:9894/:10715, expert_source.cpp:
  4005/:6057" without a core/ prefix - the report inserted the directory. The substance (slot_of
  readers are the audit surface) holds; the path should read `engines/qfn/src/program/generate.cpp`
  or drop the directory.
- **NIT-2 §2.4's parenthetical mis-attributes an 8K policy to our ladder** (REPORT:414-415):
  "our KV ladder names the formats at generate.cpp:1180-1184 (fp16|int8 above 8K, ...)". The cited
  lines name `--kv fp16|int8` with "default fp16 until gate G-C accepts int8" - there is no
  above-8K condition in our ladder (the only 8192 in the file is the kv-verify gate at :23821);
  "above 8K" is Strata's engine policy stated earlier in the same item. One clause to fix; the
  lineage claim (the #21 q4_0 ladder, no q4u32) is exact.
- **NIT-3 §0's merge counts do not reconcile with the surviving data** (REPORT:55-58): Basalt
  "136 PRs updated, 50 merges" - the retained PR lists show 48 PRs with merged= in the window
  (2026-12-14T03:15Z onward; two could have merged just before the filter's edge, undisclosed),
  and basalt_main.json's 68 commits carry zero merge-prefixed commits. PolyStrata "7 merges
  (#690/#691/#692 + #721-#727, ...)" - poly_main.json shows 8 Merge-prefixed commits of which
  only 4 are PR merges (#721/#691/#692/#690), and the parenthetical enumerates 10 PRs against the
  "7". Descriptive statistics only; no classification in §1-§3 depends on them.
- **NIT-4 §3 departs from the plan's "the rest, one line each"** (REPORT:465-566): §3.1 gives 12
  ranked one-line rows, but the 134 not-analyzed remainders are grouped by class in §3.2-§3.5
  (one group-line per class carrying its numbers) rather than one line per PR, and §3.6 carries
  the 91 status notes as grouped bullets. A defensible reading (each group is one line, every PR
  number is carried, and the ranking basis is disclosed under §2), but a literal plan reading
  wants one line each - disclosed here so the manager can weigh it. No content is missing: the
  set-equality check above proves every unmatched number is carried.

### INFO
- **INFO-1 §2.3 lists `qsa_prompt_attn.cu` / `qsa_prompt_attn_qwen4.cu` without directories**
  (REPORT:387-388) beside `prefill/prefill.cpp` and `core/mtp.cpp`; the two .cu files are in
  `engines/qfn/src/kernels/cuda/` (found by glob), not prefill/. The names exist, prefill.cpp
  includes the header and gates on the matrix cores at :361, and the ALREADY-HAVE substance (our
  gfx12 matrix-core prompt attention ships and is default-on) holds.
- **INFO-2 FIX-REPORT.md:52 cites "REPORT:323"** for the §2.1 drafting.py cite; it is at line 324
  (line 15 is right). Cosmetic, inside the FIX-REPORT, not the deliverable.
- **INFO-3 the shared info/exclude line numbers** the fix commits cite (42/43/1249) could not be
  checked directly - the exclude file lives outside the worktree (core.excludesFile points at a
  sibling repo's .git) and the run rules forbid reading it; `git check-ignore -v` confirms the
  mechanism (it names PLAN-up-sweep-1214.md at that file's line 1248 and scratch/ at
  .gitignore:22), and REPORT/FIX-REPORT/REVIEW-RESULT are not ignored at HEAD, so the force-add
  story is consistent without needing the file read.
- **INFO-4 the GPU card list stands as the report writes it** (§6: mortar's DFlash2 CLI A/B, paul's
  gemm_f32_parity --qwen4, the three conditional arms) - nothing in this diff changes it, and this
  review ran no GPU work of any kind (no CUDA/HIP binary, no engine, no nvidia-smi).

## 2. Brief checklist, item by item

- **Correctness bugs**: N/A to code (the diff is three documents); the report's own claims were
  checked - every figure traced to a surviving PR body or the tree (see §0 above). The four NITs
  above are citation/stat slips, none affecting a verdict.
- **Behaviour with the feature OFF unchanged (byte-identical paths)**: trivially satisfied - no
  code in the diff; serve/qfn_engine.py and every engine/serve source untouched at 6741fa171e.
- **Locks / threads / stdout interleaving**: N/A - no code.
- **Generated file (serve/qfn_engine.py) only via source + generator**: N/A - untouched; the
  report's §7 says so and the diff confirms.
- **Tests that really exercise the change**: N/A - the plan is read+rank only and names no test
  module; §6's "none run, none owed" is correct. Nothing was run beyond git/grep/python reads of
  the worktree (CPU-only, inside the worktree, relative paths).
- **No paths outside the repo, no secrets**: verified for REPORT + FIX-REPORT + this file (the
  plan's /data skip path is named only to disclose it was not read; the exclude file was confirmed
  only through git check-ignore's own output). Credential-pattern scan clean.
- **Verdict line first**: this file.

## 3. Process conformance of this review

REVIEW-RESULT.md is the only file written (overwriting the first pass's, which is committed in
history); this review's scratch checks (review-w/p/unmatched/listed.txt under
scratch/up-sweep-1214/) are gitignored temp files. Committed by named path, no attribution
trailers; no code edited; no GPU touched; no sub-agents; no questions asked; relative paths only;
no cd, no git stash, no git add -A; the shared exclude file outside the worktree was not read.