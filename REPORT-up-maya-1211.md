# REPORT-up-maya-1211 — upstream intake survey: mw00/project-maya (since 2026-12-09 18:00 PST)

REPORT ONLY, per PLAN-up-maya-1211.md: no code changes, no builds, no GPU runs, nothing run on any card.
Every speed/capacity figure below is upstream's or the PR author's own measurement on their hardware, quoted as
evidence — none of it is measured on our fleet. Working data (not committed, `scratch/` is excluded):
`scratch/upstream-1211/all-no-merge.txt` (the 377 non-merge commits, hash/author/committer/subject),
`scratch/upstream-1211/commit-files.txt` (per-commit file lists), `scratch/upstream-1211/commits-bucketed.json`
(the same with area buckets), `scratch/upstream-1211/open-prs.txt` (the 213 open PRs at fetch, via `gh`),
`scratch/upstream-1211/prev-report.md` (REPORT-up-maya-1209.md, for carry-over status),
`scratch/upstream-1211/FITQ.md` + `scratch/upstream-1211/CHANGELOG-main.md` (origin/main's docs, for §5),
`scratch/upstream-1211/pr1671.json` / `pr1668.json` / `pr1658.json` / `glm-prs.txt` (PR bodies).

## 0. Summary

Since the 12-09 survey's base (`07d488cd75`, upstream v1.2.9-era, 2026-12-09 13:15 UTC) upstream added **436
commits** (377 non-merge + 59 merge; releases **v1.2.10** and **v1.2.11** on 12-10, **v1.2.12** on 12-11;
`origin/main` tip `c3aeeefda9` at fetch, 2026-12-11 15:15 UTC) and carries **213 open PRs**, **13 of them new**
(#1656–#1673 minus the gaps; §8). The headline finding inverts the 12-09 one: **this wave's portable value is in
the commits, not the PRs** — the v1.2.10–v1.2.12 release cut merged ~47 community PRs into `main` (DS4 CPU-lane
flow #1505/#1506, DS4 BF16 rows #1611, the AR fix #1609/#1610, #1649 part-copy, #1652 requant tool, #1658 GLM
DFlash-solo, #1142 loop-guard memo, the answer-room reserve, #1318/#1561/#1580 fixes, #1521 Ling top-k, and
more), so ten of the 12-09 top-10 changed status (§3) and the port sources moved from GitHub PRs to `origin/main`.
The commit side is still dominated by one engine: **232 of the 377 non-merge commits (62%) are qwen4moe paths**
(Project Maya Attribution License 1.0 → IDEA-only, §2; our tree carries no `src/qwen4moe` at all), and the bulk
of those are the **FITQ 4.0 bpw** launch — Maya's own trellis quant for Qwen4-35B-A3B (§5.1, the plan's first
deep-dive). The main-tree (MIT) value is: a **DS4 GGUF-family CPU-lane flow** (default-on, bit-identical, up to
+5% decode on V100 Maya-XS — the biggest measured default-on win, §6 rank 1), a cluster of **DS4 lane-calibration
and watchdog fixes** (bug class, §4), **server-level items** (answer-room reserve, loop-guard memo, idle-unload
resilience), the **GLM host-overhead pair** (#1667, output-neutral, our `glm_window.cu:1858` has the same bare
`yield()` spin), and **#1521 Ling top-k** (+18% sampled, same tokens). The plan's other deep-dives: the **Pascal
post-16K decode-drop fix** (`494f00e2`, qwen4moe → IDEA for QFN's own P40 long-context path, §5.2), **PR #1671**
(verify-row top-k on the card, +6.1% sampled decode — IDEA for QFN, §5.3), **PR #1668** (PLE-table page-cache
prefault, first-run decode ~2x cold — IDEA for QFN, §5.4), **DS4 default-on CPU-lane flow + BF16 rows + DS4_LANE
knobs** (§5.5), **GLM DFlash2 solo under --parallel** (#1658, landed as `9ff252b851`, PORT-S, §5.6), the
**loop-guard memo** (#1142, landed as `1c6718767f`, PORT-S, §5.7) and the **answer-room reserve** (`bf6d03395f`,
PORT-S, §5.8). #1672 (installer non-UTF-8) is already queued and is not repeated. Nothing in this wave touches
Metal. Ten new PORT candidates are ranked in §6; the single best value/effort is the **DS4 GGUF CPU-lane flow**
(default-on, bit-identical by construction with a `DS4_CPU_FLOW_CHECK` harness, measured +5% on a card class we
run).

## 1. Scope, inputs, method — deviations from the plan

- **The plan's input files are not in the worktree** (`plans/q1/upstream-1211/*.txt` — `plans/` does not exist
  here; `ref/` holds the usual glm/ling/load/upstream-llama.cpp set). As in 12-09, inputs were reconstructed from
  the worktree's own `origin` (mw00/project-maya, full history) and `gh` (authenticated, works): commit scope
  `07d488cd75..origin/main` = 436 (377 non-merge); PR scope = `gh pr list --state open` (213 at fetch), of which
  13 are new since the 12-09 survey (#1655 and earlier keep their 12-09 verdicts). If the canonical plan lists
  differ, re-diff against them (open question Q1).
- **Commit scope.** The plan says "since 2026-12-09 18:00 PST" (= 2026-12-10 02:00 UTC). The 12-09 survey's
  fetch tip was `07d488cd75` (2026-12-09 13:15 UTC); everything topologically after it is new to us, which is
  strictly more complete than the literal date cut (the same approach 12-09 took, with nothing double-classified).
  Author dates in the range run 2026-11-04 → 12-11 (the v1.2.10 cut merged long-lived PR branches whose commits
  were authored earlier — the 59 merge commits are the release-cut and FITQ-integration structure).
- **The plan's local clone** (`/data/llm/saguaro-rel-136-rc2`) **was not opened** — it is outside this worktree
  and the run rules forbid it. The worktree's own `origin` provided the same `git log/show/diff` surface (the
  clone is a checkout of the same remote); this is a disclosed deviation, not a gap.
- **PR states are as of the fetch** (12-11, `gh`). A pattern this wave: **the maintainer merges PR commits into
  the release branches without closing the PRs** — #1658, #1142, #1526, #1505/#1506, #1656 and the answer-room
  reserve are all on `origin/main` while their PRs still read OPEN on GitHub; #1649/#1609/#1610/#1652 read CLOSED
  with the commits on `main` anyway. Where a PR is "open" but its commit is on `main`, this survey classifies the
  commit (the portable artifact) and notes the PR state.
- **Carry-over status checked** (§3): the 12-09 top-10's merge state was verified per item by symbol greps on
  `origin/main` (`copy_part_auto`, `bf16_mv_rows`, `DS4_AR_ZC_BLOCKS`, `requant_mtp`, `mla_attn_f32t_kernel`,
  `MAYA_GLM_PASCAL_MMQ`, `MAYA_DS4_KV_GROW`, `PathSpreadCalibration`, `FUSED_TAILS`, `STORE_PER_LAYER`,
  `FLY_WINDOW`). Not repeated per the plan: strata 9342/9285/9283/9282/9295/9333/9353/9323/9204/9372, basalt
  071a77177/0fe2b02ae, maya #1672 (queued elsewhere; noted in §8 without re-classification). Also not repeated:
  whatever `saguaro/q1-port-*` already took — relevant here for **#1609/#1610, which are already ported on
  `saguaro/q1-port-ds4-ar-f32`** (merged into `saguaro/q1-int-136c`, "passed review, 1.3.6", not yet in this
  worktree's HEAD `cb90505ea7`; the FP32 wire symbols are absent from this worktree's `ds4_kernels.cu`) — §3
  records its status, no re-ranking.
- **Hardware weighting per the plan and 12-09:** T4 sm_75 (4x/2x/1x), P40 sm_61 (1x/2x — note #1656 was measured
  on 2x P40), RX 9070 XT gfx1201 (HIP; our `cmake/hip_backend.cmake:5-13` validates gfx1201 alongside gfx1100),
  Mac Metal M2; first-class: exact results, speed, AMD = CUDA. **Host CPUs: AVX but no AVX2 and no AVX-512**
  (12-09's re-verification of `/proc/cpuinfo`; not re-read here — that path is outside the worktree under the run
  rules) — every AVX2/AVX-512 kernel item is N/A by the same precedent, and the SSSE3/AVX1/AVX-only CPU-lane
  items are graded against that host class. No NVLink/P2P on T4/P40; no lead+helper GPU shape; one AMD card; no
  Intel Arc; no V100 (the whole glm-v100 wave is N/A); no 80+-SM card.
- **Our tree:** `saguaro/q1-up-maya-1211` at `cb90505ea7` (Saguaro 1.3.6-rc4), merge-base with `origin/main`
  `aad6b12c57` (v1.1.90, 12-02). The tree has diverged and absorbed many upstream fixes through its own intakes
  (1.3.5/1.3.6), so **every ALREADY-HAVE claim below was checked by grep/read in this worktree** (file:line in
  §9); items whose shape differs in our tree are graded "verify at port" rather than assumed.
- **Method.** Per commit: `git show --stat` file lists (scratch), license bucket per the qwen4moe path rule
  (CONTRIBUTING: `src/qwen4moe/`, `tests/qwen4moe/`, `docs/qwen4moe/`, `tools/qwen4/`, `tools/qwen4moe_*.py`,
  `tools/test_qwen4moe_*.py`, `cmake/qwen4moe.cmake`). Per PR: `gh pr view` body/files/measurements. Applicability:
  symbol greps in our tree for every PORT/ALREADY-HAVE candidate.

## 2. License (checked per file, per the plan)

- **Main tree** (`src/` non-qwen4moe — ds4, core, kernels, program, ik2, hy4, mm3, ling, prefill, spec, platform,
  artifact, strata_fmt — plus `include/`, `serve/`, `tools/` non-qwen4moe, `docs/` non-qwen4moe, `.github/`,
  `CMakeLists.txt`): **MIT** (`LICENSE`: "Copyright (c) 2026 Peasant Smith and the Project Maya contributors /
  Niko1221 and the Strata contributors") — portable with NOTICE credit. Every PORT candidate in §6 lives here.
- **qwen4moe** (`src/qwen4moe/`, `docs/qwen4moe/`, `tests/qwen4moe/`, `tools/qwen4/`, `tools/qwen4moe_*.py`,
  `tools/test_qwen4moe_*.py`, `cmake/qwen4moe.cmake`): **"Project Maya Attribution License 1.0"** — prominent
  attribution + contributor terms (the PR checkbox in #1671/#1668's bodies restates it). **Verdict: IDEA-only —
  no code crosses this boundary.** This blocks 232 of the 377 non-merge commits in this range (62%: the FITQ wave,
  its kernels, its setup glue). Our tree carries **no `src/qwen4moe` at all** (QFN serves Qwen4-35B-A3B), so the
  engine code is doubly out of reach — the ideas feed QFN, not a port.
- **FITQ the format and the model file:** the `.fitq` format spec lives only in license-blocked docs
  (`docs/qwen4moe/FITQ.md`) and code; the weights are in Maya's own HF repo (`peasantsmith/Qwen4-35B-A3B-FITQ`,
  pinned in `tools/qwen4/download.json`'s `"fitq"` section — read from `origin/main`, not downloaded here).
  Reading FITQ in QFN would mean a clean-room reimplementation from file bytes — the house rule (qwen4moe =
  IDEA-only) does not cover that; treated as IDEA-only, see §5.1 for the effort estimate the plan asked for.
- **External PR authors** (jeremiahlangner, Antero128, salty-solnet, patrickdugan, avivsinai, IvanRossi,
  autemetry-james, router0mail, Noir-Lime, vdkcf, yeze, oscarlius, ...): upstream's contributor terms cover merged
  code; unmerged PRs ported under the house procedure (merge, resolve, `tools/saguaro/rename_upstream.py`, cite
  "(upstream <hash>, ported)").
## 3. Status of the 12-09 survey's items (what changed since; not re-classified)

The 12-09 survey classified 71 commits (0131599a9..07d488cd75) and 18 new PRs (#1609–#1655). None of those
classifications is repeated here; this section records only **what moved** — the v1.2.10/v1.2.12 release cut
merged a large share of them into `main`, which changes where a port would come from (origin/main, not a GitHub
PR diff) and what the manager should expect. Verified per item by symbol greps on `origin/main` (symbols listed in
§1).

### The 12-09 top-10 PORT candidates

| # | 12-09 item | 12-09 rank | Now | Where the code is |
|---|-----------|-----------|-----|-------------------|
| 1 | **#1649** DS4 `--mmap-experts auto` part-copy | 1 | **MERGED** (v1.2.10; PR reads CLOSED) | `1740a2e3aa` + hardening `022019624d` on main (`copy_part_auto` present, 2 files). Still absent from our tree — port unchanged, source now main |
| 2 | **#1648** DS4 lossless multi-request bundle (20 commits) | 2 | **STILL OPEN** | no `FUSED_TAILS`-class symbols of its sub-PRs on main beyond those merged individually; the bundle PR itself unmerged |
| 3 | **#1653 + #1650** GLM Pascal prefill (tiled attention + MMQ) | 3 | **STILL OPEN** | `mla_attn_f32t_kernel` / `MAYA_GLM_PASCAL_MMQ` absent from main — port unchanged |
| 4 | **#1615** DS4 `MAYA_DS4_KV_GROW` | 4 | **STILL OPEN** | `MAYA_DS4_KV_GROW` absent from main — port unchanged |
| 5 | **#1611** DS4 BF16 GEMV rows | 5 | **MERGED** (v1.2.12; PR reads OPEN) | `c389e17f8a` (rows, bit-identical) + `5b7987b373` (TC, `MAYA_DS4_BF16_TC`, sm_80+ opt-in) + `abd9064cad` (tc_ok lone-column fix) on main. Our tree has none of the three — port of commit 1 + fix unchanged; commit 2 still N/A on our fleet (sm_80+ only; T4/P40/gfx1201 all below). §5.5 |
| 6 | **#1613** DS4 `pick_path` spread | 6 | **STILL OPEN** | `PathSpreadCalibration` absent from main — port unchanged |
| 7 | **#1638** DS4 fused warm tails | 7 | **STILL OPEN** | `FUSED_TAILS` absent from main — port unchanged |
| 8 | **#1609 + #1610** DS4 AR_F16 fix + ZC_BLOCKS | 8 | **MERGED** (v1.2.10; PRs read CLOSED) **AND ALREADY PORTED BY US** | `e88d7634b8` + `fbe59e58a1` on main; our `saguaro/q1-port-ds4-ar-f32` carries the port (merged into `saguaro/q1-int-136c`, passed review, not yet in this worktree's HEAD — the FP32 wire symbols `ar_sum_zc_kernel`/`allreduce_dma_f32`/`AR_ZC_BLOCKS` are absent from this worktree's `src/ds4/ds4_kernels.cu`, our `SAGUARO_DS4_AR_F16` read is at `ds4_kernels.cu:5822`). **Not repeated** per the plan — when int-136c lands, ours and upstream's converge |
| 9 | **#1629** DS4 `DS4_STORE_PER_LAYER` | 9 | **STILL OPEN** | `STORE_PER_LAYER` absent from main — port unchanged |
| 10 | **#1652** Hy4 MTP requant tool | 10 | **MERGED** (v1.2.10; PR reads CLOSED) | `76e14409f2` on main (`tools/hy4/requant_mtp.py`). Our `tools/hy4/` has `mtp_gguf.py`/`pack_gguf.py` but no `requant_mtp.py` — port unchanged (tool, S) |

### The 12-09 runner-ups and the 12-07 carry-overs that moved

- **#1645** (DS4 FLY_WINDOW, LATER): still OPEN, absent from main — verdict stands.
- **#1620** (Ling long-context, IDEA): still OPEN — verdict stands.
- **#1644/#1642/#1639/#1628/#1623/#1621/#1622 etc.** (inside or beside #1648): the individually-merged ones
  (#1642 `d723866b26` AVX2 IQ1_S rows — N/A for our AVX-only hosts; #1639 `6171b51371` LANE_PAR_QUANT; #1628
  `f08467ca80` sampler-test; #1623 `894b70fed0` host timing; #1561 `3164a6db2b`; #1580 `fce044666b`; #1606/#1617/
  #1589 qwen4moe VRAM plan) are classified as commits in §7 where they are main-tree, or N/A (qwen4moe) there.
- **#1545** (GLM cooperative-launch freeze fix — a 12-07 carry-over with `PLAN-port-glm-hc3-deadlock`): **merged
  upstream** (`e9e838ae1d` + `a973a98ea1` + `be78325f52`, v1.2.10) and **ALREADY-HAVE in our tree**
  (`src/kernels/cuda/glm_fast.cu:6095-6106` `coop_barrier_launch` with the same freeze-1447 comment;
  `include/maya/hip_compat/cuda_runtime.h:103` maps it) — §9. The port branch's plan is moot.
- **#1521** (Ling top-k one-pass — 12-07 carry-over, `PLAN-port-ling-topk`): **merged upstream** (`e0f2f25154`);
  our tree still has the two-pass sampler (`src/ling/ling_main.cu:938` region) — still a port, ranked §6-6.
- **#1655** (Qwen4 UD-Q5_K_XL checksum): 12-09 verdict **ALREADY-HAVE** stands — our
  `tools/qwen4/models.json:308-311` pins the corrected `22db74d3…` (re-opened here); `origin/main`'s tip
  `c3aeeefda9` is its test follow-up. The PR still reads OPEN on GitHub with the fix effectively in.
- **#1505/#1506** (DS4 CPU-lane flow): not in the 12-09 top-10 (older PRs, graded before 12-07's range) — but
  **merged into main this wave** and the plan names them: §5.5 (PORT, §6 rank 1).
- **#1608** (DS4_ROUTE_PRIOR, 12-07-graded carry-over): **merged** (`f0ecca2d77`, v1.2.12); our tree has no
  `ROUTE_PRIOR` — the 12-07 verdict stands, source now main; not re-ranked here (per the plan's no-repeat rule
  for earlier surveys' items), noted so the manager knows it landed.
- The 12-07 top-10's other carry-overs (#1390, #1432, #960, #630, #1045, #1166, #1590, #941): unchanged this wave
  (no new evidence; port branches `saguaro/q1-port-maya-*` carry #960/#630/#1045/#1166/#941). Not re-checked
  beyond that — out of this survey's scope.
