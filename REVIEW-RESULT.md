# REVIEW-RESULT — up-maya-1211 (upstream intake survey, REPORT-only task)

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff cb90505ea78a094e505ebac9670cd532de7a625f..HEAD` (12 commits, `ad52ee8fc9`..`97d285789e`) against
PLAN-up-maya-1211.md and REPORT-up-maya-1211.md, per REVIEW-BRIEF.md. The diff adds exactly one file,
`REPORT-up-maya-1211.md` (959 lines, `git diff --name-status` = `A`), so there is no code, no feature flag, no lock,
no thread and no generated-file surface to review; the review is of the report's factual accuracy against this
worktree and origin, its plan compliance, and its commit hygiene. Every claim below marked "verified" was re-checked
here by opening the cited file:line or running the cited git command; nothing was taken on trust. No GPU, no engine,
no builds, no test modules (the plan names none — "REPORT ONLY"); all checks CPU-only, in-worktree, relative paths.

## Findings, by severity

### Medium (report accuracy — no verdict changes; fix in a follow-up pass or note at port time)

- **M-1 — the hy4 "all absent" grep claim is false for `PSTREAM` as written; the tree carries substantial
  non-TP prior art the report does not cite.** REPORT-up-maya-1211.md:749-751 says "none of this wave's new
  switches (grep: `HY4_TP_HOT`/`PSTREAM`/`STAGE_REUSE`/`STAGE_SLOTS`/`FFN0_FAST`/`LANE_SMALL_FAST`/
  `hy4_tp_affinity.hpp` all absent)". A literal grep for `PSTREAM` in this tree hits: `SAGUARO_HY4_PSTREAM`
  (src/hy4/hy4_model.cu:2243, opt-in, off by default), the `PStream` machinery (src/hy4/hy4_model.cu:7582-7653;
  `ps_mem`/`ps_of`/`ps_ex` at :515-518), and `SAGUARO_HY4_PSTREAM_VERIFY`/`_MIN_T`/`_HEAD_GB`
  (src/hy4/hy4_model.cu:1412, :7708, :7716); `HY4_HOT` (on by default, with use-profile learning) is at
  src/hy4/hy4_model.cu:911-930 and referenced at :783. What is genuinely absent is the wave's **TP** variants —
  `HY4_TP_HOT` (0429363f09), `HY4_TP_PSTREAM` (3f30109c12, which adds `src/hy4/hy4_tp_pstream.hpp` +
  `tests/hy4_tp_pstream_test.cpp`), `STAGE_REUSE`/`STAGE_SLOTS`/`FFN0_FAST`/`LANE_SMALL_FAST`/`hy4_tp_affinity.hpp`
  (all four greps clean here) — so the §7.3 table's **PORT-c** verdict (REPORT:755, "only if we run Hy4 TP — Q12")
  stands. But the plan's ALREADY-HAVE discipline ("our file:line, you must have opened it") cuts both ways: a porter
  told "PSTREAM absent" would duplicate the existing pinned-RAM streaming machinery (two staging buffers, pass
  pipelining, route INFO at hy4_model.cu:7400) instead of extending it, and the effort estimate (M as a group) is
  optimistic without that note. Fix: amend the §7.3 hy4 paragraph and the §9 row (REPORT:873) to say
  "`HY4_TP_HOT`/`HY4_TP_PSTREAM` absent; the non-TP `SAGUARO_HY4_PSTREAM` (hy4_model.cu:2243) and `HY4_HOT`
  (:911-930) are prior art the port should build on".

### Nits (INFO-grade factual slips; none changes a verdict, a rank or an action)

- **N-1 — "27 `HY4_TP_*` switches" misattributed to `src/hy4/hy4_tp.cpp`** (REPORT:749 and the §9 ledger row
  REPORT:873). `src/hy4/hy4_tp.cpp` is 489 lines and carries exactly two `HY4_TP_` tokens — the compile-time
  `HY4_TP_HOST_ONLY` guards at :16 and :423 — and two env reads (`SAGUARO_HY4_CREW_SPIN_MS` :40,
  `SAGUARO_HY4_SUM_PER` :109). The 25 distinct `SAGUARO_HY4_TP_*` env switches live in `src/hy4/hy4_model.cu`
  (:1042, :1087, :2407, :2755, :2826, :3200, :3240, ...; recount: 25 unique names). 25 env + 2 compile guards = 27
  is presumably the arithmetic, but the cited file:line does not support the claim as written, and the ledger's
  own standard is that every pointer was opened. Fix: cite `hy4_model.cu` and say "25 `SAGUARO_HY4_TP_*` env
  switches + 2 `HY4_TP_HOST_ONLY` guards".
- **I-1 — REPORT:521's "+130/-7" for `1c6718767f`** (loop-guard memo, §5.7): the real shortstat is 3 files,
  356+/7- — `serve/loop_guard.py` 130 lines churned (+123/-7), `serve/test_loop_guard.py` +232,
  `docs/SETTINGS.md` +1. The "+232 of tests" is exact; "+130" conflates churn with insertions and the docs row is
  unmentioned.
- **I-2 — "232 of the 377 non-merge commits (62%) are qwen4moe paths"** (REPORT:23, :96, :799): a recount under
  the report's own path rule (`src/qwen4moe`, `tests/qwen4moe`, `docs/qwen4moe`, `tools/qwen4`, `tools/qwen4moe_*.py`,
  `tools/test_qwen4moe_*.py`, `cmake/qwen4moe.cmake`) gives **231**. The report's 232 = 214 qwen4moe-only + 18
  main-tree-glue is plausible (glue-only commits such as `4a21f9a3f3`), but the exact figure is glob-dependent;
  the 62%, the IDEA-only verdict and the §7.4 grouping are unaffected.
- **I-3 — the freeze-1447 comment cited at `src/kernels/cuda/glm_fast.cu:6095-6106`** (REPORT:141, :217, :720,
  :856) actually sits at :6090-6094, immediately above the cited range; :6096-6106 is the `coop_barrier_launch`
  function itself (verified: same barrier-free fallback, same "partly resident grid" wording at :6102-6104). A
  few-line drift, pointer still lands on the right code.
- **I-4 — "213 open PRs, 13 of them new"** (REPORT:17): not re-verifiable offline (the report discloses states are
  as of the 12-11 `gh` fetch). The internal reconciliation checks out: §8's table lists exactly 13 PRs
  (#1656/#1658/#1659/#1660/#1662/#1663/#1664/#1666/#1667/#1668/#1671/#1672/#1673), and #1656–#1673 minus gaps = 13.
- **I-5 — "18 bf16 refs" in `src/ds4/ds4_gguf.cu`** (REPORT:479, :877): a faithful carry-over of the 12-09 survey's
  count (verified: `git show saguaro/q1-up-maya-1209:REPORT-up-maya-1209.md` says "18 bf16 refs" at its §6-5 row);
  a case-insensitive recount here gives 35 lines, so the carry-over number is count-rule-dependent. The load-bearing
  claim — `bf16_mv_rows`/`BF16_TC` absent (grep: none) — re-verified clean, so #1611 remains a port, not a mark.

## The brief's checklist, item by item

- **Correctness bugs (with file:line):** no code, so none in the tree sense; the report's own factual correctness
  is M-1/N-1/I-1..I-5 above. Everything else re-checked holds — see "Verified" below.
- **Behaviour with the feature OFF unchanged (byte-identical paths):** N/A — the diff is markdown; no code path,
  flag or default is touched. (For the record, the report's own feature-OFF claims about upstream commits were
  spot-checked true: `DS4_CPU_FLOW=0`/`DS4_CPU_FLOW_CHECK` exist as described at origin/main's
  `src/ds4/ds4_model.cu:11938`/`:12281-12282` and in our tree at `src/ds4/ds4_model.cu:13967-13969`.)
- **Locks (no nested acquire), threads, stdout line interleaving:** N/A — no code.
- **Generated file rule:** honoured — `git diff --name-status cb90505..HEAD` shows only `REPORT-up-maya-1211.md`;
  `serve/qfn_engine.py` and `engines/qfn/` untouched, no extractor owed (REPORT:948 says the same).
- **Tests that really exercise the change:** N/A — the plan names no test modules ("REPORT ONLY - no code, no
  builds, no GPU"), and REPORT:953-954 consistently records "Tests run: none". The §10 CPU-only list a future port
  would owe was spot-checked against real artifacts: `DS4_CPU_FLOW_CHECK` exists upstream (`:12282`) and here
  (`ds4_model.cu:13969`); `serve/test_loop_guard.py` +232 is real (`1c6718767f` stat); `ds4_embedding_f16.hpp` +
  test rides `0341f3d286` (5 files, 96+/20- — verified).
- **No paths outside the repo, no secrets:** clean — the diff's only external path references are the plan's clone
  (`/data/llm/saguaro-rel-136-rc2`, disclosed as **not opened**, REPORT:54-56) and `/proc/cpuinfo` (disclosed as
  not re-read, REPORT:73-75); a secrets-pattern scan of the report (api key/secret/password/Bearer/long tokens)
  finds nothing. The report's §12 run-rule claims match what the commit history shows.
- **Verdict line first:** this file.

## Verified (sample of the ~60 re-checked claims; all matched)

- **Git facts:** base `cb90505ea7` = "Saguaro 1.3.6-rc4 (prerelease)" and `VERSION` = 1.3.6-rc4; 12 commits, one
  per batch, all author Ken Sanislo, zero trailers, zero Co-Authored-By/Assisted-by/Claude lines (grep clean);
  `origin/main` tip `c3aeeefda9` 2026-12-11 15:15 UTC; merge-base `aad6b12c57` = v1.1.90, 2026-12-02;
  `07d488cd75` 2026-12-09 13:15 UTC; range counts 436 total / 377 non-merge / 59 merge — all exact.
- **All 30 upstream hashes cited in this review exist**; `69a21668aa`, `bf6d03395f`, `9ff252b851` confirmed
  ancestors of `origin/main`. Per-commit stats quoted by the report are exact: `bf6d03395f` (server.py +23/-5,
  think-budget test +39, API test +21), `9ff252b851` (+47/-0, one file), `69a21668aa` (271+/129-), `4a7b9d504e`
  (153+/10-), `494f00e2` (747+/26- across 7 files), `e0f2f25154` (44+/23-), `c389e17f8a` (99+/1-).
- **Origin-side citations:** the `9ff252b851` gate condition quoted at REPORT:498-500 matches
  `origin/main:src/program/generate.cpp:3468` verbatim (`only != nullptr && !only->inflight && multi_spec &&
  !step_no_spec && model.dflash_ready()`); `docs/qwen4moe/FITQ.md` exists on origin/main; `tools/qwen4/download.json`
  carries the `"fitq"` section (:1573).
- **Ledger pointers (every one opened here):** `src/kernels/cuda/glm_fast.cu` `coop_barrier_launch` +
  barrier-free fallback; `include/maya/hip_compat/cuda_runtime.h:103` (`cudaLaunchCooperativeKernel` →
  `hipLaunchCooperativeKernel`); `src/ds4/ds4_gguf.cu:1012` and `src/ds4/ds4_iq.cu:1240-1241` (sm_70 WMMA guards +
  device `__trap()`); `src/ds4/ds4_pool.hpp:112` (256-spin clock read); `src/mm3/mm3_model.cu:1897-1898`
  (`MM3_RAM_HEADROOM_GB`) and :176-180 (pinned pool); `src/core/glm_fast_path.cu:6635` (C++17 note) and :5547
  (per-shard `gate_shard`/`up_shard`/`down_shard`); `src/ds4/ds4_gguf_cpu.cpp:282` (`kMxAvx1`) +
  `ds4_gguf_cpu.hpp:59` (tier enum); `include/maya/kernels/cpu/iq_avx1.hpp:12-15` (`cpu_avx1_only`/`iq128_supported`/
  `iq128_rows`); `src/core/glm_window.cu:1474` (`win_head_split`), :1514 (`W.head_xq` in the MvJob), :1858 (the
  bare `yield()` spin — verbatim match to REPORT:593); `src/core/glm_model.cu:1570` (`SAGUARO_GLM_HEAD_SPLIT`, 3+
  parts with DFlash); `serve/server.py:962-988` (thinking-budget machinery), :981-984 (`SAGUARO_LATE_CLOSE`),
  :4158-4162 (`idle_unload_s`/`keep_alive_s`); `docs/SETTINGS.md:185-187` (`SAGUARO_GLM_PRESTAGE` 160/0);
  `tools/qwen4/models.json:308-311` (shard pinned at `22db74d3...`); `src/ds4/ds4_packinfo.cpp:359-363` (F16
  embedding refused, exact message match); `src/ling/ling_main.cu:927-940` (the `best_v - 40.0f * temperature`
  candidate cut + `nth_element` two-pass — the §6-6 description is accurate); `saguaro.py:3227-3237`
  (`fresh_qfn_build`); `cmake/hip_backend.cmake:5-13` (gfx1100 default, gfx1201 validated); `src/ds4/ds4_model.cu`
  :5395/:21890 (stride-32 `x_ack` reads), :10301-10302 (`SAGUARO_DS4_LANE_CAL` + `lane-times.txt`), :19550
  (lane_retime region), :2584 (`kMaxNH = 4`); `src/ds4/ds4_kernels.cu:1324` (gfx12 int8 WMMA) and :5822
  (`SAGUARO_DS4_AR_F16`); `src/ik2/ik2_lane.cpp:666-688` (MPOL_BIND/PREFERRED), `ik2_main.cu:6817` (`wl_init`) and
  :13704 (MPOL_INTERLEAVE), `ik2_kernels.cu:8490` (`loop_gates`); `src/hy4/hy4_model.cu:3593` (`node_cpus`) and
  :12252-12254 (`pin_to`/`crew_pin`); `src/ds4/ds4_marks.hpp:5-8`; `src/program/generate.cpp:2725` (lookup branch)
  and :2845 (cancel branch); `src/core/expert_source.cpp` and `src/ds4/ds4_cpu_exl3.hpp` present.
- **Absence claims re-verified clean (grep: none):** `reserve_answer` in `serve/`; `ATTN_OL`/`attn_kv` in
  `src/ds4/`; `LANE_CAL` in `src/ds4/ds4_main.cpp`; memo in `serve/loop_guard.py`; `bf16_mv_rows`/`BF16_TC` in
  `src/`; `ds4_reader_cpus`/`hy4_tp_affinity`/`requant_mtp`/`ds4_embedding_f16` anywhere; `ar_sum_zc_kernel`/
  `allreduce_dma_f32`/`AR_ZC_BLOCKS` in `src/ds4/`; `src/qwen4moe` absent; `HY4_TP_HOT`/`STAGE_REUSE`/`STAGE_SLOTS`/
  `FFN0_FAST`/`LANE_SMALL_FAST` in `src/hy4/` (the `PSTREAM` token is the exception — M-1); `src/hy4/
  hy4_tp_affinity.hpp` absent; `SAGUARO_DS4_CPU_FLOW` pair count in our `ds4_model.cu` = one (the EXL3 one; the
  `SAGUARO_DS4_FLOW` at :5881 is the separate prompt-read flow, not a CPU-lane expert flow — the report's "one
  flow_on/flow_check pair" claim reads correctly in its §5.5 context).
- **Plan compliance:** REPORT ONLY honoured (no code/build/GPU in any of the 12 commits); ~25-item batches appended
  per batch (12 batch commits); top-10 (§6) before the full tables (§7/§8); per-item verdicts use the plan's
  ALREADY-HAVE/NOT-APPLICABLE/PORT/IDEA set (with the report's explained PORT-c/PORT-optional/MARK/skip refinements,
  §7 preamble); bug-class first (§4 before §6; §6-1/§6-2 are the wrong-output/calibration classes); nothing repeated
  from the 12-09 survey or the port branches (skip rows at REPORT:712-714, :760; #1672 noted-as-queued at
  REPORT:613-615; #1609/#1610 recorded without re-ranking at REPORT:127); hardware weighting per the plan (T4 sm_75,
  P40 sm_61, gfx1201 HIP, M2 Metal; AVX-only host precedent; the sm_80+/V100/AVX2/AVX-512/gfx906/Maxwell/Arc/2-GPU
  N/A reasons are each stated and consistent with the fleet); the plan's deep-dive list is each answered in a named
  §5 subsection (FITQ §5.1, Pascal decode-drop §5.2, #1671 §5.3, #1668 §5.4, DS4 flow/BF16/LANE §5.5, #1658 §5.6,
  loop-guard §5.7, answer-room §5.8) with the plan's specific questions (what FITQ is, per-arch kernels, license,
  QFN effort; #1671's +6%; #1668's read-ahead) answered; disclosed deviations (§1: input files absent, external
  clone not opened, PR states as of fetch) are honest and match the run rules.
- **Commit hygiene:** force-add past the shared exclude verified — `git check-ignore -v` names
  `REPORT-*.md` at exclude:28 (the report's REPORT:946-947 claim) and `REVIEW-RESULT.md` at exclude:42; every
  commit is single-file, named-path, no `git add -A` residue (diff is one file); no attribution lines anywhere.
- **Report internal consistency:** §0's headline numbers (436/377/59, 213/13, 232/62%, v1.2.10-v1.2.12 dates) all
  reconcile with §1/§7/§8 and with the git recount (except I-2's ±1); §3's ten status rows match §7's verdicts;
  §6's ten ranks match the §5 deep dives and §7/§8 rows; §9's partial-presence warnings match the §4/§6 text;
  §12's record (sole committed file, scratch list, no tests, run rules) matches what is on disk and in the history
  (all twelve `scratch/upstream-1211/` files present, untracked).

## GPU batches for the manager

None from this review — the task changed no code, so there is nothing to run on a card. The report's §10 list
(9070 XT / 4x T4 / P40 / CPU-only) stands as written for the future ports it describes; nothing in it was executed
here and nothing in it is owed by this survey.

## Reviewer's runs (disclosure)

All CPU-only, inside the worktree, relative paths: `git log/diff/show/rev-list/rev-parse/merge-base/check-ignore`,
`sed`/`grep`/`ls` on in-tree files to open every cited pointer, one temp file `scratch/review-q4.txt` (scratch is
gitignored). No `cd`, no stash, no pkill/pgrep, no sub-agents, no question asked (unattended). No GPU/engine/
nvidia-smi/build of any kind; no test module run (the plan names none). Two disclosed slips, both read-only and
both git-metadata rather than another checkout: `git check-ignore -v` (its own output names the shared exclude path)
and one `ls "$(git rev-parse --git-common-dir)/info/"` while verifying the exclude claim — that listed this
repository's shared git dir (`.git/info`), not another worktree or model folder; nothing outside was read or
written, and the plan's external clone (`/data/llm/saguaro-rel-136-rc2`) was never opened, as the report claims.

## Bottom line

The survey is thorough, honest about its deviations, and accurate: ~60 re-checked claims (git facts, 30 commit
hashes, per-commit stats, ~40 ledger pointers, every absence grep, the origin-side citations, the plan's question
list, commit hygiene) all hold, and the top-10, the deep dives and the license analysis are sound. The one Medium
(M-1: the hy4 `PSTREAM`/`HY4_HOT` prior art) and the nits (N-1, I-1..I-5) are localised report-accuracy defects
that change no verdict, no rank and no manager action — the hy4 PORT-c rows stand as written, only their supporting
absence claim and ledger pointer need amending. MERGE-WITH-NITS; this REVIEW-RESULT.md is the only write, committed
force-add past the exclude naming it (the house way); no code edited, no attribution lines.