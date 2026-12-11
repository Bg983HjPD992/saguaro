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

## 4. Bug-class flags (FIRST, per the plan: crash, wrong output, hang, OOM at start, Windows setup)

Every main-tree (MIT) bug fix in the range, graded against our tree (1.3.6-rc4). qwen4moe-path fixes are listed
last as a group (license-blocked; IDEA where the class matters to us).

### Wrong output / wrong calibration (DS4 + serve)

- **`e32c50885e`** DS4 serial hand-off: replicate's copy-out ran on the device's own stream instead of the
  caller's — with `MAYA_DS4_ATTN_OL` on, another conversation's KV rows landed in this one's copies at its
  positions (GSM8K 0/50 with `--parallel`, layer split). **NOT-APPLICABLE as it stands**: the race needs the
  ATTN_OL second-stream writes (`15fa9a24e3`, `MAYA_DS4_ATTN_OL`, off by default upstream) and our tree has
  neither (`ATTN_OL`/`attn_kv` absent from our `src/ds4/`). **If we ever port ATTN_OL, this fix must ride with
  it** — they are one pair. Risk if separated: silent cross-conversation contamination.
- **`fce044666b`** (#1580) DS4 lane retiming bias/miss poisoning, lock-held `anon_free` shrink, null residency
  guard: RAM-store misses skewed lane timing (poisoned `lane-times.txt` → wrong resident/CPU split decisions),
  a null-residency-pointer guard (crash class), and the store mutex held over `anon_free`. Our tree has the
  lane-retime machinery (`src/ds4/ds4_model.cu:19550` region) and `lane-times.txt` (`ds4_model.cu:10301-10302`)
  but the fix's three parts are not visibly present — **PORT (S-M, verify each part at port; bug class)**.
- **`3164a6db2b`** (#1561) `--ppl`/transient failures poisoning `lane-times.txt` with sticky lane off:
  `--ppl`/`--profile-run` now default `DS4_LANE_CAL=none` and scope saved keys per device/thread layout. Our
  `src/ds4/ds4_main.cpp` has no `LANE_CAL` handling at all (grep: none) while `ds4_model.cu:10301` reads
  `SAGUARO_DS4_LANE_CAL` — **PORT (S; bug class: a benchmark run can permanently flip a host's lane policy)**.
- **`33f781d4c8` + `6dc7b29d4e` + `2b59fc5825`** (#1318) DS4 watchdog: handshake flag reads with the engine's
  stride of 32, `xcnt` out of the `where()` report, better diagnostics. Our tree already reads hand_ack/x_ack
  with stride 32 (`src/ds4/ds4_model.cu:5395`, `:21890`) — the read half looks **ALREADY-HAVE (verify the
  report-shape half of `6dc7b29d4e` at port; §9)**. Watchdog logging = hang-class diagnostics.
- **`bf6d03395f`** serve: **Qwen4 answer-room reserve** — when a thinking budget meets or exceeds `max_tokens`,
  a quarter of `max_new` (clamped 512..8192) is kept for the answer instead of the budget eating all output.
  Our `serve/server.py` has the thinking-budget machinery (`server.py:962-988` region) but no `reserve_answer`
  (grep: none) — **PORT (S; wrong-output/UX class: the answer gets truncated; §5.8)**.
- **`0341f3d286` + `604fb30f0b`** (#854) DS4: accept **exactly representable F16 token embeddings** (new
  `ds4_embedding_f16.hpp` + test); clarify which packs use exact F16 embedding storage. Our
  `src/ds4/ds4_packinfo.cpp:359-363` refuses F16 embeddings ("BF16, Q8_0, Q4_K, Q5_K or Q6_K") and there is no
  `ds4_embedding_f16.hpp` — **PORT (S; compatibility: a pack with an exactly-representable F16 embedding loads
  today's tree as refused; the guard keeps exactness — only exactly-representable F16 is accepted)**.
- **`7a586dca5c`** (#1560) DS4: accept F32/split-MLP vision tensors (mmproj) + respect `DS4_PROF=0`. No
  split-MLP handling in our `src/ds4/` (grep: none) — **PORT-conditional (S; only bites packs whose mmproj uses
  F32/split-MLP tensors; verify our mmproj files at port)**.
- **`d1cffe7313`** (#1400) DS4: stage vision weight copies via pinned buffers on Linux ROCm. Our tree's ROCm
  vision staging unverified — **PORT-conditional (S; only if we run DS4 vision on the 9070 XT)**.
- **`abd9064cad`** DS4 `bf16_tc_ok` admits a lone column whatever its unused column stride — part of the #1611
  landing; rides with §5.5's BF16 port (the TC half is N/A on our fleet, but the guard correctness matters if
  commit 1's rows path ever meets it).
- **`f4dfb09448`** lane: the look-ahead order passes only a batch it splits (oscarlius's catch — an all-early
  batch passed the identity order, holding the longest-jobs-first sort off fully RAM-resident hosts). Rides with
  the #1505/#1506 flow port (§5.5) — it is part of that PR's landing.
- **`74d8048f5f`** lane: rebase fix meeting `DS4_LANE_PAR_QUANT` (quant block fills from `xq_tok`, runs only
  when that opt-in is on; default path quantizes exactly once as before). Rides with §5.5.
- **`11608f927c`** (#1267) GLM: read expert roles from their own GGUF shards (multi-shard v4 packs). Our tree
  reads roles per shard already (`src/core/expert_source.cpp`; `src/core/glm_fast_path.cu:5547`
  `gate_shard`/`up_shard`/`down_shard`) — **ALREADY-HAVE (verify the v4-pack shape at port; §9)**.
- **`1bcf397380`** (#1419) DS4 `--parallel`: more drafters than one drafter pass holds, draft in groups (<= 3
  with DSpark's block 5 in a window of 16), the odd one out alone — the all-or-nothing drop of every draft at
  4+ conversations was tok/round 1.01 at 8 concurrent. Wrong-output-adjacent (throughput collapse): our
  `ds4_main.cpp` has no grouping (grep: none) — **PORT (S-M; DS4 --parallel with 4+ conversations; §6-8)**.

### Hangs / freezes / stalls

- **`e9e838ae1d` + `a973a98ea1` + `be78325f52`** (#1545) GLM: grid spin barrier only via cooperative launch
  (freeze-1447: a partly resident grid spun forever; `cudaLaunchCooperativeKernel` + barrier-free fallback +
  hip_compat mapping). **ALREADY-HAVE** — `src/kernels/cuda/glm_fast.cu:6095-6106` (same freeze-1447 comment),
  `include/maya/hip_compat/cuda_runtime.h:103`; §9. (12-07 carry-over port branch moot.)
- **`e586c44257`** (#1456) ik2: `MPOL_LOCAL` at startup on Linux — AutoNUMA scans default-policy VMAs and KFD
  evicts userptr pages, stalling all GPU queues seconds per request on multi-socket ROCm hosts with a large
  registered expert arena. Our ik2 sets MPOL_BIND/PREFERRED for lane binding (`src/ik2/ik2_lane.cpp:666-688`)
  and MPOL_INTERLEAVE elsewhere (`ik2_main.cu:13704`) but has no startup MPOL_LOCAL (grep: none) —
  **PORT-conditional (S; only bites multi-socket ROCm hosts — our AMD host's socket count is unknown, §11 Q5;
  hang-class)**.
- **`1e9f69124f`** (#1529) serve: `idle_unload` resilient across model switches, manual loads and in-flight
  restarts (`MAYA_IDLE_UNLOAD_S` fallback; `d280e17846` adds the test-stub lock). Our `serve/server.py:4158-4162`
  has `idle_unload_s` but the resilience fix is not visibly present — **PORT (S; server hang/leak class;
  verify at port)**.

### Build / setup (Windows, wrong-arch, AMD diagnostics)

- **`222b799cc8`** (#1578) DS4 Pascal (sm_61) build: the two WMMA kernels (`mx_set_tc_kernel`, `set_tc_kernel`)
  guarded to sm_70+ with a Pascal `__trap()` device pass. **ALREADY-HAVE** — `src/ds4/ds4_gguf.cu:1012` and
  `src/ds4/ds4_iq.cu:1240` carry the same guards (opened here); §9. (Wrong-arch class — we are ahead.)
- **`e7c3b54319`** (#1367) Windows setup: clear a stale `CMakeCache.txt`/`CMakeFiles` when the cached `cl.exe`
  mismatches the chosen MSVC toolset (upstream `maya.py` +60; ours is `saguaro.py`, which has CMakeCache handling
  for the QFN rename (`saguaro.py:3227-3237` `fresh_qfn_build`) but no MSVC-mismatch guard). **PORT (S; Windows
  setup class — our tree builds on Windows, `START-SAGUARO.bat`)**.
- **`7899d605aa`** setup: report unsupported or non-KFD AMD GPUs clearly instead of a bare "no NVIDIA GPU found"
  (and stop a leftover CPU config defaulting later setups to NVIDIA; `#1614`-adjacent). Setup glue — our
  `saguaro.py`/`setup.py` equivalents unverified — **PORT-conditional (S; AMD setup class; verify at port)**.
- **`2912cfbb07`** (#1614) setup/hip: pass `Q4_HIP_ARCHITECTURES` from the detected cards (single-arch HIP
  builds instead of all 12 targets). **NOT-APPLICABLE as code** (qwen4moe's `compile_engine_hip`); **IDEA** for
  our HIP builds — our `cmake/hip_backend.cmake:5` defaults `CMAKE_HIP_ARCHITECTURES` to gfx1100 and is
  configurable, so the technique (build only the detected card's arch) is worth checking against our setup.
- **`7cdfd8a2d9`** DS4: `_cvtsh_ss` → `_mm_cvtph_ps` in `iq1s_rows_avx2` for MSVC. Our
  `src/ds4/ds4_iq_cpu.cpp` carries neither intrinsic (grep: none — our AVX2 rows differ in shape) —
  **NOT-APPLICABLE (our rows' shape differs; re-check if we ever build DS4's AVX2 rows under MSVC; Windows +
  AVX2 + DS4 triple-condition)**.
- **`25c30bf727`** qwen4moe Windows Pascal (MSVC+nvcc `q4_neg_inf()`) build fix — **N/A (qwen4moe path; our tree
  has no qwen4moe; IDEA for QFN's own MSVC+nvcc Pascal path if it ever hits the same)**.
- **`d6f0aee20f`** ik2: `hip_peer_wl=false` on non-HIP builds in `wl_init` — our ik2's `wl_init`
  (`src/ik2/ik2_main.cu:6817`, gated `SAGUARO_IK2_WLEND=1`) has no `peer_wl` symbol (grep: none) —
  **NOT-APPLICABLE (our work-lending shape differs; verify if the upstream landing is ever taken)**.
- **`8ad2f965c6` + `56de1ad537`** test_setup_hy4 hermeticity/expectation updates — **N/A (upstream test
  maintenance)**.
- **`b94ec189e3`** ik2 HIP: gfx1100 `loop_gates` guard + 2-GPU AMD split prefill exactness — our ik2 has
  `loop_gates` (`src/ik2/ik2_kernels.cu:8490`) but the fix is gfx1100-gated and the split half needs two AMD
  cards; our AMD card is gfx1201 and we have one — **NOT-APPLICABLE (gfx1100 + 2-GPU-AMD; re-check the guard's
  family coverage if ik2-on-RDNA ever broadens; §11)**.

### OOM at start / memory

- Our 1.3.5/1.3.6 fixes stand (12-09 §3/§7: `expert_tier_want`, 1536 MiB reserve, stage-cache room). This wave's
  OOM-class items are qwen4moe (#1606/#1617/#1589 VRAM planning — N/A, no qwen4moe) and:
- **`5ac57407d3`** (#1534) mm3: refine the pinned-pool size and overflow into plain RAM under budget (+62/-1,
  `src/mm3/mm3_model.cu`). Our mm3 has a pinned pool (`src/mm3/mm3_model.cu:176-180`) and the headroom override
  (#1535, ALREADY-HAVE `mm3_model.cu:1897`) but the refinement is not visibly present — **PORT (S; Windows
  pinning-cap class upstream, general under-budget behavior here; verify at port)**.
- **`93479507f2`** (#1535) mm3 `MM3_RAM_HEADROOM_GB` override — **ALREADY-HAVE** (`src/mm3/mm3_model.cu:1897-1898`
  reads `MM3_RAM_HEADROOM_GB` under the SAGUARO prefix; opened here); §9.

### qwen4moe bug fixes (group — license-blocked, IDEA where the class matters)

The wave's qwen4moe fixes (#1637 CUDA 12.0 build, Windows nvcc+MSVC, `8701556d94`-class portability, the Pascal
post-16K decode-drop `494f00e2` — §5.2, the FITQ self-check/fallback guards, the serve request-id validation +
watchdog for request 0, the WSL2 memory-tier fix) are all `src/qwen4moe/` or `tools/qwen4*` paths → **IDEA-only**
(no code crosses; our tree has no qwen4moe). The classes that matter to us: **Pascal long-context decode drop**
(§5.2 — QFN's P40 path if it has the same hybrid-KV shape) and **Windows nvcc+MSVC** (QFN's own Windows build).

## 5. Deep dives — the items the plan names

### 5.1 FITQ 4.0 bpw (v1.2.10–v1.2.12) — what it is, per-arch kernels, license, QFN effort

**What it is** (from `docs/qwen4moe/FITQ.md` on origin/main, read in full — scratch copy):

- FITQ 1.0 is **Maya's own quant format, not a GGUF**. One folder holds exactly one `model.fitq` (30.17 GB; 30.2 GB
  with the small files) plus `tokenizer.json`/`tokenizer_config.json`/`chat_template.jinja`/`config.json`. The file
  holds the **whole model**: the trunk, the MTP drafting layer, and the **10.6 GB 4-bit-packed n-gram table** — read
  in place from the mapped file on the host, never copied to a GPU (so no `--ple`, no separate drafter file needed).
- **Storage**: each weight matrix in a **rotated basis** (fast Walsh-Hadamard transform with sign flips); values
  packed with a **trellis code of 2–6 bits a weight that decodes to 8-bit integers with a few integer operations
  and no lookup table**; rows carry their own scale; small/sensitive matrices stay plain 8-bit rows or BF16.
- **Compute**: activations are rotated and rounded to int8 **once per projection**, then the products run in **8-bit
  integer arithmetic on every backend** — CPU (AVX2/AVX-512/VNNI), NVIDIA from V100 on, AMD (HIP), Intel Arc
  (SYCL). `--repeatable` is the exact FP32 path (bit-identical tokens on every backend). `MAYA_Q4_GPU_FITQ_FAST=0`
  forces the canonical 32-bit-float arithmetic of the same weights.
- **FITQ-4.0bpw**: routed experts in 3–6-bit codes, **3.89 bits a weight** with scales and signs; placement: 19.2 GB
  the engine places, 18.7 GB on the GPU when it all fits, **2.6 GB without the routed experts** (a small card keeps
  trunk + hottest experts, the rest in RAM with use-based placement, live swapping and a saved expert profile —
  `MAYA_Q4_GPU_EXPERT_SWAP/_LEND/_RAM_EXPERTS`, plus `MAYA_Q4_GPU_DENSE8` (BF16 dense → int8 groups of 128, about
  half the VRAM, answers can differ a little) and `MAYA_Q4_GPU_KERNELS2` (rebuilt kernels, last-bits rounding)).
- **Source**: Maya's own HF repo `peasantsmith/Qwen4-35B-A3B-FITQ`, pinned by revision/size/sha256 in
  `tools/qwen4/download.json`'s `"fitq"` section (read on origin/main). Setup lists it first and pre-selects it
  wherever RAM+disk hold it (v1.2.11's `bd0d4b6460` flipped `FITQ_LIVE` on after v1.2.10 held it back).

**The claim, precisely** (v1.2.10 CHANGELOG, `./maya.sh --bench`, 128K q8 KV, vs `UD-IQ4_XS` on v1.2.9 unless
noted): 1x V100 32 GB — **+59.6% 2K prompt, +77.5% 8K prompt, +52.5% decode (drafting off), +36.5% (drafting on:
Q8_0 MTP file + lookup, 74% accepted)**; Radeon 8065S (192 GB unified) — +37.9%/+37.5% prompt, **+20.6% decode
(off), +39.3% (on)**; RX 7900 XTX (vs UD-IQ1_S) — +19.9%/+17.9% prompt, drafting-on decode +37.3%/+64.6% over
drafting-off; Arc B580 — ~25x prompt, +62.6%/+76.5% decode. The plan's "+37..60% decode over IQ4_XS" matches the
V100 (+36.5..+52.5%) and 8065S (+39.3%) rows. Community: RTX 3090 195.6 tok/s decode, 2x RTX PRO 4000 Blackwell
203–206 tok/s. **Caveat the CHANGELOG itself carries**: the sm_75 TC kernels are "compiled and tested in emulation,
not yet run on a real RTX 20 card here" — nothing in this wave is measured on a T4.

**Which kernels it needs on our cards** (from the FITQ sources on origin/main + the CHANGELOG's per-arch notes):

- **T4 (sm_75)**: decode/verify on the **shared 8-bit integer (dp4a) path** (`q4k_fitq_dp4a.h`, "Portable FITQ 1.0
  fast A8 dp4a kernels (decode/verify T <= 8, non-MMA prefill fallback…)") — int8 tensor cores (IMMA) start at
  sm_80, so T4 never gets them. Prompt: the **general FP16 tensor-core kernels (sm_70+)** for FITQ weights and
  dense layers (`18c19bfc30` "fitq integer-exact FP16 TC prompt GEMM with fused 128-pt FWHT"; the V100-tuned
  variants do not run on 7.5 and there are none for 7.5), **plus dedicated sm_75 TC kernels for the Gated DeltaNet
  chunked step and the attention scores** (`15edcae050` "probe HMMA ISA flags per device and add self-checked
  sm_75 DeltaNet/QSA paths"; `0b5e992738` is the Volta HMMA.884 cousin), behind a first-load self-check with
  fallback (`hmma1688:fallback`; `MAYA_Q4_SM75_TC=off`). **Emulation-tested only upstream — unverified on real T4
  hardware.**
- **P40 (sm_61)**: a **dedicated Pascal path exists** — `q4k_fitq_p4_gemm.h` ("Pascal (sm_61) tiled INT8 __dp4a
  GEMM for FITQ 1.0 dense (mode 0) and grouped MoE") and the v1.2.10 note "dedicated Pascal-only prefill and
  decode paths, compact output-head pruning, and an opt-in hybrid VRAM+RAM KV tier (`MAYA_Q4_GPU_KV_VRAM_CTX`)"
  (measured on a Tesla **P4** 8 GB at 131K: built-in MTP drafting +18.4% over off, 77% accepted). **But
  `docs/qwen4moe/FITQ.md`'s hardware table says "NVIDIA from the V100"** — a doc/code discrepancy the survey
  flags: the Pascal FITQ GEMM is on main, the doc does not mention Pascal. Treat P40 FITQ as "code present,
  undocumented support, unmeasured upstream" (open question Q8).
- **RX 9070 XT (gfx1201, HIP)**: `q4k_fitq_mma_amd.h:10` — "Dispatches to RDNA3/3.5 (gfx11 WMMA), **RDNA4 (gfx12
  WMMA)**, CDNA2/3/4 (MFMA), or RDNA2 (dp4a)", using `__builtin_amdgcn_wmma_i32_16x16x16_iu8_w32_gfx12`
  (int8 WMMA — RDNA4 has it, and our own DS4 already carries a gfx1201 WMMA path, `src/ds4/ds4_kernels.cu:1324`).
  Upstream's AMD measurements are RDNA3/3.5 (8065S, 7900 XTX); **gfx1201 is not explicitly measured upstream**
  (our hip build validates gfx1201, `cmake/hip_backend.cmake:8-9`). HIP graphs default on RDNA3/3.5; fused decode
  paths and compact 4-bit MTP weights are "discrete RDNA3+" per the CHANGELOG — whether gfx12 takes the compact
  MTP path is unverified.

**License**: engine code and docs are `src/qwen4moe/` + `docs/qwen4moe/` + `tools/qwen4/` → **Project Maya
Attribution License 1.0 → IDEA-only, no code crosses** (§2). The format spec exists only in those license-blocked
docs; the weights are in Maya's HF repo. A QFN reader would have to be **clean-room from the file bytes** — the
house rule does not cover that, so: **IDEA**. (The Qwen4 base weights themselves are under the Qwen license our
tree already carries, `LICENSE.qwen4`.)

**Effort to read it in QFN** (the plan's question): not a port — a project. QFN would need: `.fitq` header/section
parsing + the small-files checks; the FWHT+sign-flip rotation basis; the trellis decode (2–6-bit codes → int8,
no LUT) per row-group with per-row scales; int8 GEMV/GEMM kernels for every backend we serve (CPU lane, CUDA
sm_75 dp4a path, HIP gfx12 WMMA path — three kernel families); the in-file MTP layer; the 10.6 GB host-read
n-gram-table path; use-based expert placement + swap profiles + the DENSE8/KERNELS2/RAM_EXPERTS variants; and the
`--repeatable` exact path if we want bit-identical guarantees. Upstream spent the entire v1.2.10–v1.2.12 wave
(232 commits, §7.4) on exactly this for their engine. Rough agent-hours for a QFN reader: **weeks (L-XL), and the
measured wins would not transfer automatically** — the +37..60% figures come from Maya's tuned kernels, built-in
MTP drafting and the n-gram table together, on hardware they measured. **Verdict: IDEA — watch for real sm_75
(T4) and gfx1201 measurements and a public format spec; do not attempt.** If the manager ever wants it, the first
step is a format write-up from the file header (`tools/qwen4/fitq_table.json` on main describes the byte layout —
read it, do not copy it), then a QFN decode-only proof on one card.

### 5.2 The Pascal decode-drop fix past 16K (`494f00e2`, merged `00b01f0d66` → v1.2.12)

**What it is** (qwen4moe, `src/qwen4moe/gpu/`, 747+/26- across 7 files): "Fixes the severe post-16K decode drop
and MTP speedup loss on Pascal (sm_61) when hybrid VRAM+RAM Q8_0 KV pages spill into zero-copy pinned RAM over
PCIe" (e.g. Tesla P4 8 GB, 131K q8 KV, 16K in VRAM via `MAYA_Q4_GPU_KV_VRAM_CTX`). Adds **sm_6x-only**
`q4k_qsa_score_p4_dec` and `q4k_attn_p4_dec` (`q4k_attn_p4_dec.h`, 561 lines): load contiguous 32-pool QSA key
strips and 4-row Q8_0 K/V pools **once via coalesced uint4 into shared memory and share them across all T <= 4
MTP verify tokens**, with deterministic `(pool_id & 7)` split-K and per-pool softmax updates, so
**drafting-off == mtp == on bit-for-bit**; stages Q8_0 KV tiles via coalesced uint4 in Pascal prefill
(`q4k_attn_p4.h`, `q4k_qsa_p4.h`), **bit-identical to baseline prefill logits**; all dispatch guarded behind
`Q4_GPU_CUDA && !EMU && q4g_p4_compiled() && q4g_p4_cur_dev()` with **zero SASS diff across sm_70..sm_90**.
Measured (v1.2.12 CHANGELOG:36, 32K context vs v1.2.11): **about 2.3x faster prompt reading (2.25x–2.27x) and
+34% to +47% faster answers (+34.3% to +46.9%)**, bit-identical drafting parity, sm_70+ untouched. Related:
**#1673** (Maxwell sm_52, qwen4moe) touches the same `q4k_*_p4.h` files — N/A for us (no Maxwell, no qwen4moe).

**Our fit**: **NOT-APPLICABLE as a port** (qwen4moe path → license-blocked; our tree has no qwen4moe). **IDEA
for QFN's P40 path**: the bug class — long-context decode collapsing when KV spills to host RAM over PCIe, and
MTP/drafting gains lost past the VRAM-resident KV horizon — exists wherever QFN tiers KV the same way on a P40.
If QFN shows a post-16K decode drop on P40 with long contexts (open question Q9 — the QFN team should measure),
the technique to borrow is exactly this one: **coalesced uint4 staging of the KV/key strips into shared memory,
shared across all verify tokens of a step, deterministic split-K**, keeping prefill bit-identical. That is a
QFN-internal kernel task, not an upstream port; agent-hours M if the drop reproduces (estimate: the upstream fix
is 747 lines across 7 files for one engine's QSA shape; QFN's attention shape differs, so budget a fresh
implementation + a 32K-context A/B on a P40).

### 5.3 PR #1671 — verify-row top-k on the card (Antero128, OPEN, qwen4moe, +1082)

**What it is** (PR body read via `gh`): in a **sampled** request each verify step copies every row's full logits
back to the host — ~1 MB a row at Qwen4's 248K vocabulary — and the host NaN-checks, scans and zero-fills ~4 MB
every round, while a `top_k` sampler only reads that row's best k. The PR finds those **on the card**: a new op
`top_rows` (`q4k_row_top_p1`/`p2` in `q4k_head.h`, launched by `q4g_row_top`) takes each row's top-k by
(logit desc, id asc) in two stages plus a NaN/inf flag; the backend copies back **k entries a row**;
`sampler::sample_top()` draws from that list (steps 4–6 of `filter()` split into `cut()`/`draw()`, shared with
`sample()` so a fixed seed gives the same tokens and generator use). Fallbacks to whole rows: non-finite row,
split/sharded head, > 16 rows a step, no op on the device (SYCL). The draft loop asks for the list only when the
request has `top_k` 1..32, no bias/penalties/LP rows/start mask, and the drafts carry no distributions.
`MAYA_Q4_GPU_VERIFY_TOP=off` disables.
**Answers**: default unchanged claim — with a fixed seed, stock and the PR wrote identical text on 6 prompt/seed
pairs x 3 loads x 2,048 tokens; greedy after ~8K correct on every load. Disclosed oddity: with the trim on, the
drafter offered a few more drafts on 2 of 6 requests (1,668 vs 1,662 and 1,621 vs 1,618 kept), text identical,
counts stable across loads — the author suspects a tiny MTP-head-confidence rounding near the draft floor and
has not found the source; with the switch off, all 12 requests match stock exactly.
**Measured** (1x RX 7900 XTX gfx1100, ROCm 7.2.1, FITQ 4.0bpw resident, 131K ctx q8 KV, mtp+lookup, temp 1.0
top_p 0.95 **top_k 20**): decode **157.4 → 167.0 tok/s (+6.1%)**, verify step 13.37 → 12.61 ms (**-5.8%**,
4.8–7.2% per pair across 18 request pairs); `VERIFY_TOP=off` runs at stock speed; prompt speed unchanged; greedy
not measured (argmax path). Not tested: the generic path (vocab > 262,144), the non-finite fallback on hardware,
**CUDA**.
**Our fit**: **IDEA for QFN's sampled decode** — license-blocked (qwen4moe paths), but the technique is
engine-independent: when a request carries `top_k <= 32` and nothing that needs full rows, compute the per-row
top-k on the GPU and copy back k entries instead of the whole 248K-vocab row (~1 MB → ~k entries a row, a sampled
verify step's PCIe traffic and host scan shrink with k). QFN's sampled path (it serves Qwen4 with sampling) is
the same shape. Effort if taken: **M** (two-stage top-k kernel + NaN flag, sampler cut/draw split with a
fixed-seed parity test, the fallback conditions, a `SAGUARO_*_VERIFY_TOP` switch + SETTINGS row). The plan asked
what it gives us: **~+6% sampled decode** where top_k is set — our sampled traffic's share decides the value
(§11 Q7). Not a top-10 port: IDEA, qwen4moe license, CUDA-untested upstream.

### 5.4 PR #1668 — n-gram (PLE) table read into the page cache at load (Antero128, OPEN, qwen4moe, +292)

**What it is** (PR body read via `gh`): the GPU backend runs without a PLE row cache by default, so every step
decodes its PLE rows straight from the mapped table — after a fresh start the ~10.5 GB FITQ n-gram table is not
in the page cache, most rows wait on a drive read on the step thread, and warm-up lasts longer than a session.
The PR adds `q4_ple_prefault`: when there is no row cache, a **background thread at load** calls
`posix_madvise(WILLNEED)` on the table (FITQ: each shard's rows and scales) then **reads one byte of every
page**; the destructor stops (checked every 4096 pages) and joins it. `MAYA_Q4_PLE_PREFAULT`: unset (auto) reads
when the table is at most a quarter of RAM, `on`/`off` force. No value changes (page-timing only); non-POSIX
builds unchanged.
**Measured** (7900 XTX, FITQ, table dropped from cache with `fadvise(DONTNEED)` before each arm, stock/PR
alternating twice in the same hour): page-cache residency after load **62% → 97%**; first decode run **71.3 →
137.4 tok/s** (runs 2/3: 137.4/154.8/143.8 vs stock 71.3/97.8/103.9 — stock's warm-cache rate is ~148, so the
PR's first run is already near warm); prefill 4,386 → 4,658 tok/s; cost **+8 s of load time**. Greedy check
after ~8K correct on all four arms; token-for-token comparison not run (the change moves only when pages are
read).
**Our fit**: **IDEA for QFN** — license-blocked as code (qwen4moe), but the pattern is generic and cheap: **if
QFN reads a large host-resident table (n-gram/PLE-style) at load, prefault it** (madvise WILLNEED + a byte-per-
page reader thread, auto-gated on table-vs-RAM share, killable on shutdown). It buys first-request latency on
cold starts (their first run ~2x) for a few seconds of load. Effort if taken: **S**. Whether QFN has such a
table and a cold-start pain is an open question (§11 Q7 — the 12-09 survey noted QFN carries GSQ-RCO for
Flash-Next; the n-gram-table question is new). Not a top-10 port on its own; pair it with any QFN Qwen4 work.

### 5.5 DS4 default-on CPU-lane flow (#1505/#1506), BF16 rows (#1611), DS4_LANE knobs

**The flow** — four commits landed on main this wave (PRs #1505/#1506 still read OPEN; the commits are the
artifact):

- `69a21668aa` (#1505, 271+/129-, `src/ds4/ds4_model.cu`): the **GGUF family's two-phase experts as an
  entry-level flow**, borrowing `ds4_cpu_exl3.hpp`'s design — the gate/up jobs, the h-quant (the serial loop's
  one entry a job, node 0's pool) and the down jobs go as **one batch; a down job waits only for its entry's
  gate/up jobs, not a barrier every entry pays the slowest's tail**; "the jobs the phases' own, bit for bit";
  `DS4_CPU_FLOW=0` restores the phases, `DS4_CPU_FLOW_CHECK=1` checks each call's flow outputs against the
  steps' bit for bit (twice the time).
- `4a7b9d504e` (#1506, 153+/10-): the flow batch's **longest jobs first**, its rows' quantization as its first
  tickets.
- `f4dfb09448` (9+/3-): the look-ahead order **passes only a batch it splits** — an all-early batch (a fully
  RAM-resident host: every entry early every layer) passed the identity order every call, which held the flow's
  longest-jobs-first sort off the batch; now the identity cases pass none and the sort takes the batch (its
  bit-for-bit contract carries: the sort permutes only which entry a ticket index maps to).
- `74d8048f5f` (7+/6-): rebase fix meeting `DS4_LANE_PAR_QUANT` (the quant block fills from `xq_tok` and runs
  only when that opt-in is on; the default path quantizes exactly once as before).

Measured (v1.2.12 CHANGELOG:25): **Maya-XS answers on Tesla V100 up to 5% faster vs v1.2.11 — +4.7% single
request in A/B multi-check, +2.0% on `--bench` — with bit-identical answers; `DS4_CPU_FLOW=0` restores the
previous schedule.** This is the wave's biggest **default-on** measured win on main-tree MIT code.

**Our tree**: we carry the **EXL3** flow already (our own #495 landing: `src/ds4/ds4_model.cu:13965-13969`
reads `SAGUARO_DS4_CPU_FLOW`/`_CHECK` around `exl3_experts(...)`, with `src/ds4/ds4_cpu_exl3.hpp` present) —
but the **GGUF-family** flow is absent (our `ds4_model.cu` has one `flow_on`/`flow_check` pair, the EXL3 one;
upstream's main has two, at its :11938 and :12281). Our DS4 packs are GGUF-family types (GSQ-RCO IQ2_XS /
UD-IQ1_M, 12-09 §9 Q5) → the GGUF path is the one our RAM-expert hosts run. **PORT (M): default-on,
bit-identical by construction (the author's CHECK harness + the "jobs the phases' own" contract), an env escape
(`SAGUARO_DS4_CPU_FLOW=0`), and it subsumes the look-ahead/rebase fixes. Risk: low-med — it reworks the GGUF
CPU-lane scheduling in a file that has diverged (our tree carries 1.3.5/1.3.6 changes); the A/B gate is clean
because off == today bit-for-bit.** This is §6 rank 1.

**BF16 rows** (#1611, merged; §3 item 5): `c389e17f8a` — `bf16_mv` with several weight rows a warp at 4+
columns, weights streamed past L1 (`__ldcs`, a plain load on AMD), **same bits** (the 12-09 measurement: +9.8%
at tp2 8-conversation, dense GEMV GPU time -27% at 8 columns on 4x CMP 170HX; 512/512 logits and 248/248
multi-check identical); `5b7987b373` — BF16 GEMVs of 3+ columns on the tensor cores with activations split into
three BF16 parts (FP32 accuracy), behind `MAYA_DS4_BF16_TC`, **sm_80+ opt-in**; `abd9064cad` — `bf16_tc_ok`
admits a lone column whatever its unused column stride. Our tree has none of the three (grep: `bf16_mv_rows`/
`BF16_TC` absent; our DS4 BF16 GEMV path exists — 18 bf16 refs, 12-09 §4-5). **PORT commit 1 + the guard fix
(S, bit-identical, default-on; `__ldcs` is a plain load on the 9070 XT so no AMD regression expected); commit 2
(stacked-TC) is NOT-APPLICABLE on our fleet (sm_80+ only — T4 sm_75, P40 sm_61, gfx1201 all below; on AMD it
stays on the rows path).** Conditional on our packs actually using the BF16 GEMV path (12-09 Q5/Q6 still open).

**DS4_LANE knobs** (the plan's "DS4_LANE"): `6171b51371` (#1639) `MAYA_DS4_LANE_PAR_QUANT=1` — quantize the CPU
lane's inputs in parallel (opt-in; the flow's rebase fix `74d8048f5f` interacts with it); `96cdf6a8ce` (#1550)
`MAYA_DS4_LANE_WAVE=1` — wave-balanced CPU-lane row blocks for small calls (opt-in). Our tree has neither
(grep: none). **PORT-conditional (S each; opt-in, off by default — take with the flow only if the 9070 XT / T4
CPU-lane A/B shows the small-call or quant-parallel case; they change no default path).**

### 5.6 GLM DFlash2 alone under `--parallel` (PR #1658, salty-solnet — landed as `9ff252b851`, PR still OPEN)

**What it is** (PR body + the commit read): one new branch in `src/program/generate.cpp`'s `multi_step`, after
the MTP alone-branches: when **exactly one request is in flight**, it is not inflight, `multi_spec` is on, the
step is not a no-spec step, and `model.dflash_ready()` — the request decodes through `model.decode_dflash` with
the same emit path; once a second request arrives, the normal `multi_issue` pipeline takes over unchanged.
**47+/0-, one file, host-side only** — no device code, no CUDA/HIP API surface. Gated on `dflash_ready()` so
MTP-only configs are untouched. The branch is on `origin/main` at `src/program/generate.cpp:3468` (`only !=
nullptr && !only->inflight && multi_spec && !step_no_spec && model.dflash_ready()`); our tree has no such branch
(grep: none — our `generate.cpp:2725/:2845` are the lookup/cancel branches).
**Measured** (PR body; 4-GPU GLM rig, 2x RTX 6000 + 2x RTX 4000 Ada, `--dflash --parallel 4`, GLM-5.3-Flash
Maya-M): the problem — a single in-flight request **never speculates** under `--parallel > 1` (stock skips
DFlash; `draft_acc` sits at 0.0, ~31 tok/s non-speculating band with the drafter GPU idle). With the branch:
alone request **46.2 tok/s with real speculation vs 31** (v1.1.63 arm); the v1.2.10-build smoke: 50.2 tok/s
wall, 14/14 mixed-ladder runs, zero stalls. DFlash2 acceptance on that quant ~46% vs MTP 80.8% — the value is
the policy and slot reuse, not raw draft quality. Not tested: AMD/HIP hardware (host-only change).
**Our fit: PORT (S; 47 lines, one file, host-side, answers unchanged — the engine verifies every draft).** We
serve GLM; whether we run it with `--dflash --parallel > 1` decides the value (solo agent conversations on the
4x T4 box are exactly the shape it fixes — §11 Q10). Exact: same emit path, drafting acceptance-checked; the
12-09-era concern about measuring a different code path (the PR's own motivation) applies to our A/B too — gate
on `draft_acc` actually moving.

### 5.7 Loop-guard memo (PR #1142, vdkcf — landed as `1c6718767f`, PR still OPEN)

**What it is**: `serve/loop_guard.py` — `tool_blocked`, `echoes`, `tool_repeat`, `collapse` and `said_before`
walk every message of the conversation on every request (34 ms at 1,700 messages). With
`MAYA_LOOP_GUARD_MEMO=1` (default off), the three things they derive from one string alone are remembered **by
that string** in size-bounded memos (a call's arguments in one form, a tool result in one form, the keys of the
model's message pieces); everything that looks across messages (counts, runs, the window since the user's last
message) is still worked out per request from those — **no conversation state to go stale when a history is
edited, cut or interleaved**; the collapse limit is checked while counting instead of after. +130/-7 plus +232
of tests (random conversations with edits, cuts, roll-backs and interleaving, plain path vs memo).
**Measured**: the guard's time a request **34 → 5 ms on a 1,700-message history, 62 → 8 ms on 2,100 messages**
of tool rounds after one user message; no tokens/s effect — it comes off every request's **time to first token
in long agentic sessions**. Decisions identical (the tests compare paths). Server-side Python only, no GPU.
**Our fit: PORT (S; `serve/loop_guard.py` exists, memo absent — grep: none).** Python-only, off by default,
decision-identical; the rename layer applies mechanically. Take it if long agentic sessions on the server are a
priority (the TTFT win scales with history length).

### 5.8 Answer-room reserve for a thinking budget (`bf6d03395f`, on main; the v1.2.12 CHANGELOG:39 fix)

**What it is**: `serve/server.py` +23/-5 (plus `serve/test_qwen4moe_think_budget.py` +39, API test +21):
`lowered_think_budget(..., reserve_answer=...)` — a client's `max_tokens` at or below the thinking budget used
to leave the answer nothing; now (Qwen4 template: `reserve_answer=True`) the server **keeps a quarter of
`max_new` for the final answer, clamped 512..8192 tokens**, and lowers the budget to `max_new - reserve -
forced`; a larger `max_tokens` is the client's cap on the whole output and is left alone (unless
`MAYA_GLM_ANSWER_RESERVE` is on). The "thinking reached its budget" note moves to the sentence/line boundary
with the answer following. v1.2.12 CHANGELOG:39: "reserves output budget for the final answer when a thinking
budget meets or exceeds `max_tokens`."
**Our fit: PORT (S; wrong-output/UX class — a Qwen4 client setting `max_tokens <= thinking budget` gets a
truncated answer with no text today).** Our `serve/server.py` has the thinking-budget machinery
(`server.py:962-988` region, `SAGUARO_LATE_CLOSE` and friends) but no `reserve_answer` (grep: none). QFN serves
Qwen4 with thinking → applicable. Behavior change for affected clients is the point of the fix; the gate is
`test_qwen4moe_think_budget.py`-shaped (CPU-only).

### 5.9 The GLM PR batch (jeremiahlangner, all OPEN, all 4x V100-measured, all main-tree MIT)

- **#1662** GLM multi-block DSA top-k selection (`MAYA_GLM_DSA_SELECT_MB=1`, +412/-2, `glm_fast.cu` + test):
  the decode indexer's `dsa_select_kernel` radix passes over 32 resident blocks instead of one 1,024-thread
  block — **bit-exact by construction** (same radix cut, tie order, winner sort; the tie-heavy sweep
  memcmp-gates cells against the one-block kernel at 1k..62k pools; generation barriers with a bounded spin, a
  non-resident grid gives up and runs the one-block select itself — can never hang). Measured (4x V100,
  GLM-5.3-Flash Maya-M, 1M ctx): select is 13.8% of deep-decode GPU kernel time; 62k pools **172 → 45 us a
  launch**; decode **+7.7% @ ~131k, +8.9% @ ~264k**; flat at the canonical bench (contexts under the 4096-pool
  threshold). CUDA-only behind the existing per-device gate. **Our fit: PORT-conditional (M; opt-in, off;
  bit-exact — takes value only if we serve GLM at deep context, >= 4096 pools ~ 128K+; §11 Q2).** Our tree has
  the DSA machinery (`src/core/glm_fast_path.cu` DSA refs) but no multi-block select (grep: none).
- **#1663** GLM Volta tier for the batched rows DSA attention (`MAYA_GLM_ROWS_ATTN` on sm_70, +483/-12):
  **NOT-APPLICABLE — sm_70/V100-only tier; we have no V100** (T4 is sm_75, P40 sm_61).
- **#1664** GLM decode indexer scores on the tensor cores (`MAYA_GLM_DSA_SCORE_TC=1`, +65/-3): the decode's
  indexer scores run through the prompt path's FP16 TC scorer at T=1 (zero new kernels; sm_70+ probes; silent
  FP32 fallback). Measured: **+9.6% @ ~131k, +13.0% @ ~264k** — but **it changes answers**: FP16 operands round
  (worst rel-L2 7.69e-4 vs F32), near-tied pools can flip the DSA selection, greedy text differs coherently,
  and **MTP draft acceptance drops from 76–96% to ~61% at >= 126k context** (deep-context effect; needles 4/4
  retrieved at ~245k). **Our fit: LATER against our exactness-first rule** (the 12-09 precedent on #1645:
  answer-changing opt-ins rank below bit-exact ones); deep-context GLM + the acceptance drop make it a last
  resort; also conditional on deep-context serving like #1662.
- **#1666** GLM q8_1 activation staging fix + native-pack head split (`MAYA_GLM_MTP_HEAD_SPLIT`, +540/-40):
  (1) the q8_1 staging fix — `win_head_split`'s hi-half job never carried q8_1 activations for **non-EXL3**
  weight types, "a latent crash-class input bug that surfaced the first time the native path became reachable"
  (a per-request error otherwise; the fallback now completes the pick locally on any miss so a request can never
  fail on the split); (2) the native-pack head split — a stale EXL3-only clause killed `head_half_` after
  sizing on native packs; with it removed the pipelined window's vocabulary-half split (and the new NextN
  draft-sweep half) reaches native packs, **only with `MAYA_GLM_HEAD_SPLIT` set explicitly**. The split's own
  numbers are flat-to-negative on current main (+0.7%/-0.6%, inside spread) — "which is why nothing defaults
  on"; the pick is bit-for-bit with the unsplit sweep when it engages. **Our fit: mostly NOT-APPLICABLE — we
  carry `win_head_split` (`src/core/glm_window.cu:1474`) and `SAGUARO_GLM_HEAD_SPLIT`
  (`src/core/glm_model.cu:1570`), and our split job does carry the staged q8_1 (`glm_window.cu:1514` region:
  `W.head_xq` passed to the MvJob) — the native-hi-half gap this fixes is upstream's EXL3-first history, not
  obviously ours; verify the native path's reachability in our tree at port (likely N/A or latent-only), and the
  perf half has no measured value for anyone on main.** The diagnostic half (the `mv` refusal message gaining
  job index/dims/activation pointers — "the diagnostic that made this crash class findable") is worth borrowing
  if our split ever refuses a request (IDEA, trivial).
- **#1667** GLM host-overhead pair (+50/-9): (1) **sleep-backoff event waits** — the fast path's `wait_event`
  and the pipelined window's `win_pipe_pick` spun `cudaEventQuery` with a bare `yield()` loop (~2,880 polls a
  token in one profile; the pick's loop alone ~700 queries / 4–5 ms of API overhead a token; the pick gates the
  next draft's cancel, so ~50–100 us of added latency is the cheaper side) — now eight spin iterations then 50
  us sleeps; (2) `MAYA_GLM_KDA_BAK_PARALLEL` (off) — the round's recurrent-state backup (~150 MB, 34 layers)
  moves to a side stream ordered after the compute stream and joined back before the round's kernels. Both
  **output-neutral**; individually below canonical-bench noise — the value is removing a pathological spin (a
  core burned per draft round) and de-serializing the round head, matters under co-tenancy and windowed rounds.
  **Our fit: PORT (S; our `src/core/glm_window.cu:1858` has the exact bare-`yield()` spin loop
  (`while ((e = cudaEventQuery(WT.ev_pick[sl])) == cudaErrorNotReady) std::this_thread::yield();`) — the
  sleep-backoff half is a real fix for us; the KDA-backup half is opt-in and takes only with a DFlash2-window
  config (the PR's own rig ran `dflash=0` — flagged, not papered).**

### 5.10 The remaining new PRs

- **#1656** (autemetry-james, OPEN but **landed as `246d23c88b`**): docs — `MAYA_GLM_PRESTAGE=160` on splits
  that stream most of their experts, **measured on 2x P40** (our exact card pair). Our `docs/SETTINGS.md:185-187`
  already documents `SAGUARO_GLM_PRESTAGE` (160 default on one GPU, 0 on more; an explicit small buffer can help
  long cold prompts on multi-GPU) — **PORT as a docs row (S): add the 2x P40 measurement to our row; if we run
  GLM on the 2x P40 split, the manager's GPU list gets a PRESTAGE A/B (§10).**
- **#1659** (patrickdugan, OPEN, +6707/-53): **a new engine** — `maya-nb43` for Nanbeige4.3-3B + DFlash2 +
  Q5_K/Q6_K/BF16 Tensor Core MMA, Blackwell-focused (`docs/NANBEIGE43_5080.md`, `src/nb43/*`, `cmake/nb43.cmake`,
  touches `glm_dflash`/`glm_fast`). **NOT-APPLICABLE: we do not serve Nanbeige4.3 and have no Blackwell card
  (sm_120); a 6,700-line new engine is out of scope for intake.** IDEA at most (the DFlash2-into-a-new-engine
  wiring pattern).
- **#1660** (Antero128, OPEN, +10/-10): qwen4moe — gfx1100 takes the RDNA3 prompt paths gfx1151 has.
  **N/A (qwen4moe path; gfx1100/gfx1151 are not our cards — ours is gfx1201; and no qwen4moe in our tree).**
- **#1673** (avivsinai, OPEN, +94/-90): qwen4moe — CUDA Maxwell (sm_52) with 8-inst PTX PRMT+XMAD dp4a.
  **N/A (qwen4moe; no Maxwell card; our oldest NVIDIA is P40 sm_61).**
- **#1672** (IvanRossi, OPEN): installer tolerates a non-UTF-8 `product_name` — **already queued from this batch
  per the plan; not repeated** (noted here only so the count reconciles: 13 new PRs, 12 classified here, 1
  queued).

## 6. Top 10 PORT candidates (new since 12-09), ranked by expected value for us

Effort = rough agent-hours for port + rename layer + CPU tests (XS < 1h, S 1-3h, M 4-10h, L 12-24h); GPU A/B
batches are the manager's (§10). "Exact" = same tokens by construction or by the author's verification. All ten
are main-tree MIT (§2) — nine of the ten are already merged on `origin/main` (the 10th, #1662, is an open PR);
port sources are therefore `git show <hash>` on origin/main, not PR diffs. Bug-class items rank first per the
plan, then speed with their measured numbers. The 12-09 top-10 that are still open or merged-but-unported
(#1649, #1648, #1653+#1650, #1615, #1613, #1638, #1629, #1611-commit-1, #1652) keep their 12-09 ranks and are
not re-ranked here (§3); #1609/#1610 are already ported on `q1-port-ds4-ar-f32` and are not repeated.

| # | Item | From | What it gives us (their numbers) | Our fit | Exact? | Effort | Risk |
|---|------|------|----------------------------------|---------|--------|--------|------|
| 1 | **Answer-room reserve** for a thinking budget | `bf6d03395f` (main) | a Qwen4 client whose `max_tokens` meets the thinking budget gets its answer truncated today; the server keeps a quarter of `max_new` (512..8192) for the answer | QFN serves Qwen4 with thinking; `serve/server.py` (Python, all backends) | n/a — the fix changes when thinking closes (that is the point); unaffected clients untouched | S | low (gated by `test_qwen4moe_think_budget.py`-shaped tests) |
| 2 | **DS4 lane-calibration fixes**: #1561 `--ppl` poisoning + #1580 retiming/`anon_free`/null-guard | `3164a6db2b` + `fce044666b` (main) | a `--ppl`/profile run can permanently flip a host's resident/CPU lane policy (sticky lane off written to `lane-times.txt`); RAM-store misses skewed lane timing; a null residency pointer could crash; the store mutex was held over `anon_free` | DS4 on 4x T4 + 9070 XT — our `lane-times.txt`/`LANE_CAL` machinery is live (`src/ds4/ds4_model.cu:10301`) | yes — calibration inputs, not token paths (#1580's outputs are "the same either way") | S-M | low-med (two commits, one file family; verify each part at port) |
| 3 | **DS4 GGUF-family CPU-lane flow** (#1505/#1506 + look-ahead + rebase fixes) | `69a21668aa` `4a7b9d504e` `f4dfb09448` `74d8048f5f` (main) | default-on CPU-lane scheduling: **Maya-XS on V100 up to +5% faster** (+4.7% single-request A/B multi-check, +2.0% `--bench`), bit-identical; down jobs wait per-entry, not on a barrier; longest-jobs-first takes the batch | DS4 GGUF packs (IQ2_XS/IQ1_M) with RAM experts on 4x T4 / 9070 XT; we carry the EXL3 flow only (`ds4_model.cu:13965`) | **yes — bit-for-bit by construction** ("the jobs the phases' own"); `DS4_CPU_FLOW_CHECK=1` harness; `SAGUARO_DS4_CPU_FLOW=0` escape | M | low-med (reworks GGUF CPU-lane scheduling in a diverged file; off == today bit-for-bit, so the A/B gate is clean) |
| 4 | **GLM sleep-backoff event waits** (+ opt-in KDA-backup stream) | #1667 (open PR) | removes a pathological spin: bare `yield()` around `cudaEventQuery` (~700 queries / 4–5 ms API overhead a token in the pick loop upstream); **our `glm_window.cu:1858` has the same loop**; output-neutral, below bench noise — the win is a freed core per draft round and co-tenancy | GLM on 4x T4 / P40 / 9070 XT (host-side; no arch gate) | yes — "both arms output-neutral; the backoff changes only host waiting" | S | low (the KDA half is opt-in off; take the backoff alone if preferred) |
| 5 | **Loop-guard memo** (`MAYA_LOOP_GUARD_MEMO`, off) | `1c6718767f` (main; PR #1142 open) | the guard's per-request time **34 → 5 ms at 1,700 messages, 62 → 8 ms at 2,100** — off every long agentic session's TTFT; decisions identical (edits/cuts/roll-backs/interleaving tested) | `serve/loop_guard.py` exists, memo absent; Python, all backends | yes — "the guard's decisions are the same with it on" | S | low (size-bounded memos, no conversation state) |
| 6 | **Ling top-k in one pass** | `e0f2f25154` (main; 12-07 carry-over, `PLAN-port-ling-topk`) | sampled decode **+18% on RX 7900 XTX** (the old path lists every logit within 40/T of the best — nearly the whole vocabulary at T=1, ~3 ms a row on the CPU — then selects; the new path keeps the k best in a small heap in one pass) | Ling on 9070 XT / T4; our `ling_main.cu` still has the two-pass shape (`:938` region) | **yes — "same tokens"** (same order value-then-id picks the same k; same cut drops the same ones → same dist) | S | low |
| 7 | **DS4 exactly-representable F16 token embeddings** (#854) | `0341f3d286` + `604fb30f0b` (main) | packs whose token embedding is an exactly-representable F16 load today's tree as **refused** (`ds4_packinfo.cpp:363`); the fix accepts them with the exactness guard (new `ds4_embedding_f16.hpp` + test) | DS4 pack compatibility (any backend) | yes for the accepted case — only exactly-representable F16 is taken; the guard test pins it | S | low |
| 8 | **DS4 grouped drafting for 4+ conversations** (#1419) | `1bcf397380` (main) | at 4+ concurrent conversations the all-or-nothing draft drop made **tok/round 1.01 at 8 concurrent**; now drafts go in groups of what one drafter pass holds (<= 3 with DSpark's block 5 in a 16-window), the odd one out alone | DS4 `--parallel` agent serving on 4x T4; our `ds4_main.cpp` has no grouping | yes — drafting is acceptance-checked; the change is who holds which drafts | S-M | low-med (ds4_main.cpp diverged; the group logic is new) |
| 9 | **Setup/serve small-fixes bundle**: Windows stale-CMakeCache (#1367) + `idle_unload` resilience (#1529) + PRESTAGE=160 docs on 2x P40 (#1656) | `e7c3b54319` + `1e9f69124f` + `246d23c88b` (main) | Windows: a build folder whose cached `cl.exe` mismatches the chosen MSVC toolset failed obscurely — now cleared and reconfigured (our `saguaro.py` has the QFN-rename cache guard but not this one); server: `idle_unload` survives model switches, manual loads and in-flight restarts; docs: the 2x P40 measurement behind `PRESTAGE=160` on expert-streaming splits | Windows setup (START-SAGUARO.bat exists); `serve/server.py:4158`; `docs/SETTINGS.md:185-187` | n/a (setup/server/docs) | S each | low |
| 10 | **GLM multi-block DSA top-k selection** (`MAYA_GLM_DSA_SELECT_MB`, off) | #1662 (open PR) | the decode indexer's select is 13.8% of deep-decode GPU kernel time on one block; multi-block radix: 62k pools **172 → 45 us a launch**, decode **+7.7% @ ~131k, +8.9% @ ~264k**; flat below the 4096-pool threshold | GLM **iff we serve it at deep context** (§11 Q2); `glm_fast.cu` DSA present, no multi-block select; CUDA-only gate | **yes — bit-exact by construction** (same radix cut/tie order/winner sort; memcmp-gated 1k..62k; non-resident grid falls back, cannot hang) | M | low-med (generation barriers + spin fallback on a diverged `glm_fast.cu`; opt-in off) |

**Runner-up (swap-in order):** #1658 GLM DFlash2-solo (§5.6; S; takes value only with `--dflash --parallel > 1`
serving — Q10), #1611-commit-1 BF16 rows (12-09 T10-5, merged, conditional on our pack's GEMV path — Q5),
#1534 mm3 pinned-pool refinement (S; our mm3 has the pool + headroom, refine unverified), #1560/#1400 DS4 vision
fixes (S each; conditional on our mmproj shapes / ROCm vision), #1456 ik2 MPOL_LOCAL (S; multi-socket ROCm only
— Q5), #1557 NUMA prefill-reader ordering (S; multi-GPU NUMA hosts — `ds4_reader_cpus.hpp` absent), #1639/
#1550 DS4 lane knobs (S each; opt-in, ride with rank 3 only if the A/B asks), #1664 GLM TC indexer scores
(LATER — answer-changing, acceptance drops at depth), #1649/#1652 (12-09 carries, merged; sources now main).

**Not in the list, by verdict:** everything qwen4moe (232 commits + #1660/#1668/#1671/#1673 — IDEA, §2/§5);
FITQ in QFN (weeks, IDEA-watch, §5.1); #1659 nb43 (new engine, N/A, §5.10); the glm-v100 wave + #1663 (no
V100, N/A); the TP2 peer-AR + gfx906 items (no TP2-AMD / no gfx906, N/A); AVX2/AVX-512 CPU rows (#1642,
#1558/#1562, #980cf86df9, #1e924319cb, #d9bc2d438c — no AVX2/512 on our hosts, 12-09 precedent); #1628
(sampler-test, N/A); Intel/SYCL + `intel_src_pass` (no Arc, N/A); CI commits (IDEA for our CI, §7.3); release/
docs/README churn (N/A).

## 7. Full classification — the 377 non-merge commits (07d488cd75..origin/main)

Verdicts: **MARK** = ALREADY-HAVE (ledger §9, every pointer opened in this worktree), **PORT** = §6 (rank given),
**PORT-c** = PORT-conditional (the condition named), **IDEA** = borrow-the-technique (license-blocked or engine
shape differs), **N/A** = not applicable (reason), **skip** = covered by an earlier survey or already taken by a
port branch (not repeated, per the plan). Merge commits (59) are release-cut/FITQ-integration structure and are
not classified individually. qwen4moe-path commits are grouped in §7.4 (232 of them — 62% of the range).

### 7.1 DS4 (`src/ds4/`, `tools/ds4/`, DS4 tests) — ~55 commits

| Commit | Subject (short) | Verdict |
|--------|-----------------|---------|
| `69a21668aa` | lane: GGUF two-phase experts as an entry-level flow (#1505) | **PORT — §6-3** (M; bit-identical; default-on) |
| `4a7b9d504e` | lane: flow batch's longest jobs first (#1506) | **PORT — §6-3** (rides) |
| `f4dfb09448` | lane: look-ahead order passes only a batch it splits | **PORT — §6-3** (rides; oscarlius's catch) |
| `74d8048f5f` | lane: rebase fix meeting DS4_LANE_PAR_QUANT | **PORT — §6-3** (rides) |
| `c389e17f8a` | bf16_mv several rows a warp, 4+ cols, past L1 (same bits) (#1611 c1) | **PORT — §6 runner-up** (12-09 T10-5 carried, merged; S; conditional on our pack's GEMV path, Q5) |
| `5b7987b373` | BF16 GEMVs 3+ cols on tensor cores, 3-part BF16 (#1611 c2) | **N/A** — sm_80+ opt-in (`MAYA_DS4_BF16_TC`); T4/P40/gfx1201 all below |
| `abd9064cad` | bf16_tc_ok admits a lone column | **PORT — rides with §6 runner-up** (guard correctness) |
| `3164a6db2b` | --ppl/transient failures not poisoning lane-times.txt (#1561) | **PORT — §6-2** (S; calibration bug) |
| `fce044666b` | lane retiming bias/miss poisoning, anon_free lock, null guard (#1580) | **PORT — §6-2** (S-M; bug class) |
| `6dc7b29d4e` `33f781d4c8` `2b59fc5825` | #1318 watchdog: stride-32 handshake reads, report, diagnostics | **MARK** — stride-32 reads present (`src/ds4/ds4_model.cu:5395`, `:21890`); verify the report-shape half at port (§9) |
| `1bcf397380` | parallel: drafters beyond one pass draft in groups (#1419) | **PORT — §6-8** (S-M; tok/round collapse at 4+ conversations) |
| `0341f3d286` `604fb30f0b` | accept exactly-representable F16 token embeddings (#854) + docs | **PORT — §6-7** (S; compat, exactness-guarded) |
| `7a586dca5c` | accept F32/split-MLP vision tensors, respect DS4_PROF=0 (#1560) | **PORT-c** (S; iff our mmproj uses those tensors) |
| `d1cffe7313` | stage vision weight copies on Linux ROCm (#1400) | **PORT-c** (S; iff we run DS4 vision on the 9070 XT) |
| `222b799cc8` | Pascal sm_61: two WMMA kernels only from sm_70 (#1578) | **MARK** — `src/ds4/ds4_gguf.cu:1012`, `src/ds4/ds4_iq.cu:1240` (§9) |
| `8b0c4937dc` | pool: idle spin reads the clock every 256 spins (#1417) | **MARK** — `src/ds4/ds4_pool.hpp:112` (§9) |
| `7cdfd8a2d9` | iq1s_rows_avx2 MSVC `_mm_cvtph_ps` | **N/A** — our AVX2 rows differ in shape (neither intrinsic present; §4) |
| `d723866b26` | IQ1_S AVX2 rows without the scale table (#1642) | **N/A** — no AVX2 on our hosts (12-09 precedent) |
| `980cf86df9` | AVX-512 VNNI fused IQ1_S/IQ1_M/IQ2_XXS rows (#1558) | **N/A** — no AVX-512 |
| `1e924319cb` | AVX-512 VBMI+VNNI IQ3_S rows (#1562) | **N/A** — no AVX-512 |
| `d9bc2d438c` | SwiGLU epilogue out of AVX-512 row loops | **N/A** — AVX-512 |
| `99a8e95b53` | SSSE3 MXFP4 tier (#931) | **N/A** — no non-AVX x86 host (ours has AVX → kMxAvx1) |
| `2276a84af0` | AVX1 MXFP4 tier for CPUs without AVX2 (#1501) | **MARK** — `src/ds4/ds4_gguf_cpu.cpp:282` `kMxAvx1` "for CPUs without AVX2" (verify tier equivalence at port; §9) |
| `b1f32075de` `0fd1ed093c` `3f8449bb4c` `86df31f8b1` | MXFP4 software-FMA guarded fast path / default-on / unguarded mode / test pin | **N/A** — MXFP4-pack tiers; our DS4 packs are IQ2_XS/IQ1_M, not MXFP4 (revisit if a MXFP4 pack appears; `0fd1ed093c` is SSSE3-tied anyway) |
| `adcb4f49a6` | maya namespace in #931 MXFP4 headers/tests | **N/A** — rename-only (our tree carries its own namespace) |
| `79c571a0a7` | #889 HIP guards → MAYA_USE_HIP | **N/A** — gfx906 guard rename; no gfx906 |
| `7261e5772d` | gfx906 DS4_INDEX_SDOT4 (#889) | **N/A** — no gfx906 (our AMD is gfx1201) |
| `15fa9a24e3` | MAYA_DS4_ATTN_OL: KV/indexer chain on a second stream (#1507/#1543) | **PORT-c** (M; opt-in off; single-conversation window only; **must ride with `e32c50885e`**) |
| `e32c50885e` | serial hand-off on the rows' own stream (cross-conversation KV fix) | **N/A as it stands** — the race needs ATTN_OL, absent from our tree (§4); rides if ATTN_OL is ever taken |
| `b345768c09` | multi attention: ix_src indexer chains one call the window's runs | **PORT-c** (M; DS4 --parallel multi-conversation; picks bit-for-bit per the author; verify our indexer shape at port) |
| `96cdf6a8ce` | MAYA_DS4_LANE_WAVE: wave-balanced CPU-lane row blocks (#1550) | **PORT-c** (S; opt-in; rides with §6-3 only if the A/B asks) |
| `6171b51371` | MAYA_DS4_LANE_PAR_QUANT: parallel CPU-lane input quant (#1639) | **PORT-c** (S; opt-in; same) |
| `c323399312` | MAYA_DS4_DISK_SKIP_TO / SKIP_KEEP_MIN / SKIP_TOPP (#1564) | **PORT-c** (S; opt-in expert-skip bounds) |
| `894b70fed0` | DS4_TRUNK_HOST_TIMING: host time in a multi step (#1623) | **IDEA** (opt-in timing log; S; diagnostics only) |
| `f08467ca80` | --sampler-test DS4_SAMPLER_FRESH (#1628) | **N/A** — test-only (12-09 verdict stands) |
| `6de5bdd594` `34c2314663` | MAYA_DS4_READ_SLOTS: burst of long prompts read oldest-first, a piece at a time (#1478) + comment | **PORT-optional** (S; serve-side burst throttle; our `src/ds4/ds4_main.cpp` has no READ_SLOTS) |
| `11b250dafa` `4aac0c960c` | DS4_REUSE_CHECK / MAYA_REUSE_CHECK: prompt-reuse diagnostics (#1511) | **PORT-optional** (S; diagnostics; opt-in) |
| `d321dd4fcc` | --parallel: turn totals by how many answers shared them (#1352) | **PORT-optional** (S; STAT/metrics) |
| `75dee6e7c5` | batch marked prefill tails within scheduler pieces (#1279) | **PORT-c** (S; our `ds4_marks.hpp` carries the tail-point machinery (#668) but not this batching — verify at port) |
| `458d799294` | order per-GPU prefill readers from the NUMA node tail (#1557) | **PORT-c** (S; multi-GPU NUMA hosts; `ds4_reader_cpus.hpp` absent from ours) |
| `64f87fd7bf` | DS4_COPY_NUMA also sets the EXL3 CPU lane's NUMA parts (#1504) | **PORT-c** (S; multi-socket + EXL3 pack; our COPY_NUMA is the GGUF path, `ds4_model.cu:2584`) |
| `cd620d44f1` `07e7ed148b` `5c6f507d2a` `82ccb92049` `f46a0f7123` | TP2 decode-window peer AR, piece ring, PEER_VMM, DS4_AR_POST, latency test (#1157/#1450) | **N/A** — TP2 peer/NVLink shapes; one AMD card, T4/P40 have no P2P |
| `110cce655b` `82ccf5a902` `fecbcfa0d8` `08949a7079` `932a391d2d` | DS4_HELPER_DRAFT + READAHEAD_PICKED (#904/#1393) | **N/A** — helper-GPU shape; we have none (12-09 precedent) |
| `b574fd603d` | packed 3-bit EXL3 DSpark expert donors (tools) | **PORT-c** (S; iff we pack EXL3 DSpark sets — verify our `tools/ds4/` usage) |
| `f782bc53ff` `07e09cd255` `55b15af291` `a531ab5522` `64d63e3985` `6831ca8ac5` | DSpark GGUF drafter-pack workflow: Windows link reuse + source verify, copy fallback, docs, hardened output paths + atomic write, single-file --engram | **PORT-c** (S as a group; iff our DS4 drafter packing uses these paths — verify at port; the atomic-write hardening is the generally useful piece) |
| `1740a2e3aa` `022019624d` | --mmap-experts auto part-copy (#1649) + parsing hardening | **skip** — 12-09 T10-1 (merged; port unchanged, source now main) |
| `e88d7634b8` `fbe59e58a1` | DS4_AR_F16=0 chunked-path fix (#1609) + DS4_AR_ZC_BLOCKS (#1610) | **skip** — already ported on `saguaro/q1-port-ds4-ar-f32` (int-136c), per the plan's no-repeat rule |
| `f0ecca2d77` | DS4_ROUTE_PRIOR: residency-biased decode routing (#1608) | **skip** — 12-07-graded carry-over, merged this wave (§3); port plan unchanged |

### 7.2 GLM (`src/core/`, `src/kernels/` GLM files) — ~12 commits

| Commit | Subject | Verdict |
|--------|---------|---------|
| `e9e838ae1d` `a973a98ea1` `be78325f52` | cooperative-launch freeze fix (#1545) + hip_compat map + hc counter fix | **MARK** — `src/kernels/cuda/glm_fast.cu:6095-6106`, `include/maya/hip_compat/cuda_runtime.h:103` (§9) |
| `e812ca1355` | glm_fast_path.cu / glm_prefill.cu C++17 for nvcc+clang (#1530) | **MARK** — `src/core/glm_fast_path.cu:6635` carries the C++17 note (§9) |
| `11608f927c` | read expert roles from their own GGUF shards (#1267) | **MARK-c** — our `src/core/expert_source.cpp` + `glm_fast_path.cu:5547` read per-shard roles; verify the v4-pack shape at port (§9) |
| `246d23c88b` | docs: PRESTAGE=160 on expert-streaming splits (2x P40) (#1656) | **PORT — §6-9** (docs row; our `docs/SETTINGS.md:185-187`) |
| `131a6a357c` `9db521328b` `45fa70ddd9` | glm v100: TP=3+ Volta P2P AR, CUDA graphs, sharded head, DMA-ring prefill; auto TP=3+ on sm_70; cmake link | **N/A** — Volta sm_70/V100-only; we have no V100 (T4 sm_75, P40 sm_61); `include/maya/kernels/glm_v100.hpp` is a new file our tree lacks |
| `2aa9f6bfbe` `7d036ecba0` | glm: Volta sm_70 Q6_K/KDA-prep decode + DFlash2 split balance; Volta FP16-TC grouped IQ prefill, MLA WMMA, 3-GPU pipelining | **N/A** — Volta-only |
| `dfe5d8c9f5` | docs: PARITY.md + CHANGELOG draft for GLM auto TP=3+ | **N/A** — docs for the Volta work |
| (PR #1662/#1663/#1664/#1666/#1667) | the jeremiahlangner batch | §5.9 — #1662 PORT-c (§6-10), #1663 N/A, #1664 LATER, #1666 mostly N/A, #1667 PORT (§6-4) |
| (PR #1658 / `9ff252b851`) | multi scheduler: a lone request decodes through DFlash | **PORT-c — §6 runner-up** (S; iff GLM `--dflash --parallel > 1`; landed on main, `src/program/generate.cpp:3468` there, absent in ours) |

### 7.3 The rest of the main tree — ik2, hy4, mm3, ling, serve, program, tools, docs/CI/build

**Inkling 2 (`src/ik2/`) — 14 commits.** The wave's ik2 work is the **AMD Gorgon Halo + RX 7900 XTX multi-GPU
split** (v1.2.12's headline ik2 item) plus an RDNA3 perf ladder. Our ik2 carries RDNA kernels (`src/ik2/
ik2_rdna.inc`, `ik2_rdna_iq.inc`), a HIP build validated on gfx1100/gfx1201 (`cmake/hip_backend.cmake:8-9`) and
work-lending (`ik2_main.cu:6817`, `SAGUARO_IK2_WLEND=1`) — but **one AMD card (gfx1201, RDNA4), no Halo, no
XTX**:

| Commit(s) | Subject | Verdict |
|-----------|---------|---------|
| `2d21b9d62c` `4c494e448c` `57f2cb1eb0` `a783c50ae2` `183da8d018` | Halo+XTX split decode/verify/prefill, RDNA GEMM fallback, coherent mailbox + dual HIP graphs, 2-GPU KV/work-buffer lending + IK2_HOT peer_swap, 2K work lending + 16-slot peer-steal | **N/A** — two-AMD-card split shape; we have one AMD card (and it is RDNA4, not the RDNA3 these target) |
| `f597980c6f` `7b5b8e25dd` `6740887577` `30ee0e7622` | RDNA3 warp-parallel Halo kernel + lossless int24 prefill wire + lprof; vectorized RDNA3 prep_qkv_r + Q6_K <4,1> decode + fused MailQx32; RDNA3 decode launch fusion + FP16 router; HIP mail hoist + router/dual-KV fuse + peer_covers + lending | **N/A as ports / IDEA** — RDNA3 (gfx1100/gfx1151)-tuned; our card is gfx1201 and the peer/lending halves need two cards. If ik2-on-AMD becomes a priority, the arch gating of each kernel is the first check (§11 Q11) — several may run on gfx12 only if re-validated |
| `d1e2fe3c29` | match rq_fast_gu_pass lane<2 SwiGLU order in fused t1 kernels | **N/A** — our `ik2_rdna_iq.inc` has no `rq_fast_gu_pass`/fused-t1 shape (grep: none); the fix rides with any future adoption of those kernels |
| `b94ec189e3` | HIP gfx1100 loop_gates guard + 2-GPU AMD split prefill exactness | **N/A** — gfx1100-gated + two AMD cards (§4) |
| `d6f0aee20f` | hip_peer_wl=false on non-HIP builds | **N/A** — our wl_init has no peer_wl (§4) |
| `e586c44257` | MPOL_LOCAL at startup (#1456) | **PORT-c** (S; multi-socket ROCm hosts — Q5) |
| `89a9bf5183` | IK2_PIN_CAP_GB in the nopin budget split before VirtualAlloc (#1528) | **PORT-c** (S; Windows ik2 pinning) |

**Hy4-Flash (`src/hy4/`, `tools/hy4/`) — 13 commits.** We serve Hy4 and carry a large `HY4_TP_*` family
(`src/hy4/hy4_tp.cpp`, 27 switches) plus `node_cpus`/`pin_to` (`hy4_model.cu:3593`, `:12252-12254`) — but none
of this wave's new switches (grep: `HY4_TP_HOT`/`PSTREAM`/`STAGE_REUSE`/`STAGE_SLOTS`/`FFN0_FAST`/`LANE_SMALL_FAST`/
`hy4_tp_affinity.hpp` all absent):

| Commit(s) | Subject | Verdict |
|-----------|---------|---------|
| `0429363f09` `3f30109c12` `8a1b06272f` `6c6d4351b5` `480e446c22` | hy4(tp): between-request expert swaps (HOT), NUMA-local pinned-RAM stream (PSTREAM), stage-slot reuse + count, FFN0 0-miss bypass + GPU0 overlap (#1349/#1350/#1357/#1358/#1372/#1373) | **PORT-c** (M as a group; **all opt-in, off by default**; only if we run Hy4 TP — Q12) |
| `92ba264f16` | HY4_LANE_SMALL_FAST small-batch CPU-lane dispatch (#1373) | **PORT-c** (S; opt-in; same condition) |
| `cc781bcf6b` | intersect node_cpus()/pin_to() with inherited CPU affinity (#1348) | **PORT-c** (S; `hy4_tp_affinity.hpp` +69 absent; hy4 TP + inherited affinity) |
| `91504d0432` | --pin-experts / --pin-engram lock mapped pages in RAM (#1307) | **PORT-c** (S; Linux RAM-tier Hy4 — mlock the mapped pages) |
| `9ee8bb1422` `8c5d351734` `d8376508c2` | default setup to the published Q3_K MTP draft block (~1.63 GiB VRAM vs the BF16 block's 4) + setup prep + load-log rounding (#1295) | **PORT-c** (S; setup + `tools/hy4/download.json` — our `"mtp"` section pins BF16 only (`tools/hy4/download.json:12-15`); needs the Q3_K file hosted at a revision of ours first) |
| `76e14409f2` | tools/hy4/requant_mtp.py (#1652) | **skip** — 12-09 T10-10 (merged; port unchanged) |
| `8ad2f965c6` `56de1ad537` | test_setup_hy4 hermeticity / 512K expectations | **N/A** — upstream test maintenance |

**MiniMax-M3.1 (`src/mm3/`) — 2:** `5ac57407d3` pinned-pool refinement + plain-RAM overflow under budget
(#1534) — **PORT-c** (S; §6 runner-up); `93479507f2` `MM3_RAM_HEADROOM_GB` (#1535) — **MARK**
(`src/mm3/mm3_model.cu:1897-1898`, §9).

**Ling (`src/ling/`) — 2:** `e0f2f25154` top-k one-pass (#1521) — **PORT §6-6**; `83b314e52e` setup takes several
discrete RDNA cards, rejects mixed APU combos (#1343) — **N/A** (one AMD card).

**Server (`serve/`) + program (`src/program/`) — 8:** `bf6d03395f` answer-room reserve — **PORT §6-1**;
`1c6718767f` loop-guard memo (#1142) — **PORT §6-5**; `1e9f69124f` idle_unload resilience (#1529) — **PORT
§6-9**; `9308d67362` reply reuse across prompts (`MAYA_*_REPLY_REUSE=1`, #1526, off) — **PORT-c** (S; opt-in;
verify the answer-identity claim at port); `d280e17846` test-stub lock (#1529 follow-up) — **N/A** (test);
`4aac0c960c`/`11b250dafa` REUSE_CHECK (§7.1) — **PORT-optional**; `d321dd4fcc` turn totals (§7.1) —
**PORT-optional**; `9ff252b851` GLM DFlash-solo (#1658) — **PORT-c §6 runner-up**; `4a21f9a3f3` Qwen4 trained
context slider — **N/A** (qwen4moe serve glue; IDEA for the QFN dashboard).

**Tools / setup / docs / CI / build — the remainder:**

- `e7c3b54319` (#1367) Windows stale-CMakeCache guard — **PORT §6-9** (our `saguaro.py:3227-3237` has the
  QFN-rename cache guard, not this one).
- `7899d605aa` setup reports unsupported/non-KFD AMD GPUs — **PORT-c** (S; AMD setup class; our
  `saguaro.py`/`setup.py` equivalents unverified).
- `2912cfbb07` (#1614) single-arch HIP builds — **N/A as code** (qwen4moe's `compile_engine_hip`); **IDEA** for
  our setup (build only the detected card's arch; our `cmake/hip_backend.cmake` defaults gfx1100, configurable).
- `a0e5208079` intel-ocloc on Linux setup; `7cdecce50d` (#1607) GiB-headroom docs; `8be7f03842` skip
  `q4g_p4.cu` in check_hip_compat; `750a3d76f4` CONTRIBUTING terms — **N/A** (qwen4moe paths / docs; the
  check_hip_compat idea only bites if our tree ever carries a Pascal-only CUDA source — it does not).
- `tools/intel_src_pass.py` + its line-number updates (`6e671358ac` `8b17127dc3` `a433a86452` `9c2463fd5f`
  `89737f8476` `9fbde08575` `059edba4aa`) — **N/A** (Intel-only tooling; no Arc). The text-found-lines technique
  (`89737f8476`) is a nice idea for any line-patched build, noted as IDEA.
- CI (`5be48fdf89` MXFP4 tier tests, `b8b9ca6ffd`/`adf5053fe9` emulated-job runners, `51132cabf4` Windows
  60-minute limit, `148a6314a9` wording, `60ca53de69` qwen4moe limits) — **IDEA for our CI** (the Windows
  split-by-architecture idea is the 12-09 carry; the rest configure qwen4moe's jobs).
- Release/version/CHANGELOG/README/docs churn (`a3f2a3a07c` `7e93f9e635` `fd5ebf6270` `4e6d6bf77b` `1e873f10f1`
  `f509cbac06` `b9bbcd630b` `dfe5d8c9f5` `246d23c88b`*) — **N/A** except `246d23c88b` (PORT §6-9, the PRESTAGE
  docs row). (*counted in §7.2.)

### 7.4 qwen4moe — 232 commits (214 qwen4moe-only + 18 touching main-tree glue) — IDEA / N/A as a block

All `src/qwen4moe/`, `tests/qwen4moe/`, `docs/qwen4moe/`, `tools/qwen4/`, `tools/qwen4moe_*.py`,
`cmake/qwen4moe.cmake` paths → **Project Maya Attribution License 1.0: no code crosses (§2)** — and our tree
carries no `src/qwen4moe` at all (QFN serves Qwen4-35B-A3B), so even the glue commits (`maya.py`,
`serve/server.py`, `tools/qwen4moe_setup.py` touches) configure an engine we do not carry. The value is the
**technique**, which feeds QFN or our setup. Grouped by theme (counts from the file-list bucket,
`scratch/upstream-1211/commits-bucketed.json`):

| Theme | ~n | Representative commits | Verdict / what feeds us |
|-------|----|------------------------|--------------------------|
| **FITQ** format, kernels, setup, docs | 89+ | `26c266645a` (portable canonical FITQ 1.0 GPU backend), `bd0d4b6460` (FITQ_LIVE on), `873dacbda9` (setup/planner/detector), `1891e98408` (Q8_0 drafter switch), `33d0ce3fd3`/`1cb5853f73` (drafter defaults), `d4c0bd3f23` (SWITCHES.md, all 64 switches), `f1b4d4daf9`/`2aad4e5a76` (recommended-quant lists), `530b2afb2e` (setup fixes), `21f314b57e` (folder-keyed .fitq), `3cb65dd57e` (RAM-held experts, side step size) | **IDEA — §5.1** (the whole deep-dive: format, per-arch kernels, license, QFN effort = weeks, verdict watch-don't-port) |
| AMD/HIP kernels | 28 | `37e6ecd137` (HIP INT8 WMMA/MFMA prompt), `052ff94202` (fused K=2048 rot), `0c076d1376` (slab128 WMMA), `bf99419b78` (wave32 coalesced decode), `21fe5eec57` (2-stage pipelined loads), `26d65cd750` (fast attn/QSA/GDN port), `127024f5d0` (caps-driven dec512/slab128 + invariance test), `#1660` (gfx1100 RDNA3 prompt paths) | **IDEA** for the 9070 XT path (WMMA/MFMA dispatch, caps-driven decode, invariance-test pattern); N/A where gfx1100/1151-gated (our card is gfx1201) |
| SYCL / Intel Arc / WSL2 | 22 | `186863e871`, `178cbe6031`, `c8bf02e5e2`, `b53704d377` (WSL2 copy-engine), `cf606b9b87` (WSL2 gap) | **N/A** (no Intel Arc) |
| KERNELS2 rebuilt-kernel family | ~10 | `7c541ad64c` (KERNELS2 switch), `ddd90fe4d6` (norm_fast/hc vector loads), `7ca8eb87d3` (fused router/MoE/SwiGLU/GDN), `2a39eba14f` (adaptive draft-head vocab prefix), `a644b4e739`/`2d98846f85` (wave64 divergent-shuffle elimination, 32-lane guards), `92f88ce28c`/`91c52f65c0` (GDN WY prefill pairing/fusion), `22de06efd6` (shape classes) | **IDEA** (fusion + shape-class dispatch patterns for QFN's kernels; the adaptive draft-head vocabulary prefix is a QFN drafting idea) |
| Placement by use (expert swap) | ~9 | `3657918d98` (swapped between VRAM and RAM as use shifts), `700cae9170` (swaps must pay; measurement holds placement), `5ca7f4d64b` (prompt-chunk picks counted), `e1a0368d84` (swap partner from any layer; lane workers on their cores), `b20201441e` (every routed expert tensor has its table), `0910d5c135` (short-device default), `c5d29d8f69` (use profile written while running), `88d6ae8827` (resident experts packed contiguously), `33e7a40c58` (KV rule counts chunk reads) | **IDEA** — this is the FITQ small-card story (§5.1); our QFN's expert tiers (1.3.5 `expert_tier_want`) are static-placement today; the use-profile + saved-swap approach is the next step if QFN serves Qwen4 on small cards |
| VRAM plan / slabs / KV placement (#1589/#1606/#1617) | ~7 | `61dcd8bb43`/`725cf08d8a`/`1529311734`/`7d167e34a6` (slab packing, pooled step buffers, TC prompt workspace in the plan), `99642fdeff` (a card keeps KV pages, gives up experts), `13f892d2a6` (attention slots from unit count) | **IDEA** (OOM-at-start class — our 1.3.5/1.3.6 fixes stand per 12-09 §7; the "count the prompt workspace in the plan" and "KV-vs-experts trade" rules are worth borrowing if QFN shows start-OOM on 24 GB-class cards — we have none, but the 9070 XT's 16 GB is close) |
| sm_75 / DeltaNet / QSA self-check | ~4 | `15edcae050` (HMMA ISA flags per device, self-checked sm_75 DeltaNet/QSA), `d6022a6919` (WY kernel coverage bit), `ccb7a4e739` (self-check printf/ld_pools/coverage fixes), `10c4f85ab8` (preserve v1.2.8 bodies for GGUF) | **IDEA** — the per-device ISA-flag probe + startup self-check-with-fallback pattern is directly relevant to QFN on T4 (sm_75), the card our fleet has most of |
| IMMA / INT8 TC (sm_80+) | ~3 | `1847db6586`, `aaa422ee78`, `91024c6d91` | **N/A** (sm_80+; T4 sm_75 / P40 sm_61 below) |
| Volta / v100 | 9 | `2db7ce0c14`, `0cc0da8c3d`, `81f404040a`, `f5ade04f48` | **N/A** (no V100) |
| Pascal / p4 / Maxwell | 8 | `494f00e2` (post-16K decode-drop fix — §5.2), `#1673` (Maxwell sm_52), `8be7f03842` | **IDEA** for QFN's P40 long-context path (§5.2); N/A as ports |
| CPU lane (x86 tiers) | 5 | AVX2/AVX-512/VNNI FITQ strips, `452504e06a` (AVX-VNNI) | **N/A** (our hosts: AVX-only, no AVX2/512 — 12-09 precedent) |
| scaling / caps (80+-unit cards) | 4 | `MAYA_Q4_GPU_SCALE=auto` family | **N/A** (no 80+-SM card; T4 40, P40 28, 9070 XT 32 CUs — 12-09 precedent); the capability-record technique stays IDEA |
| Serve/setup glue + misc fixes | ~12 | `32438fe581` (log bad-rid refusals, watch rid=0), `7fb14961fb` (wait for pinned step-record upload before reusing host_rec(0) — a race), `50c81ea1b4` (model key never takes a folder's size — Windows/Linux differed), `4293b1f829` (nvcc 12.0 `[[maybe_unused]]`), `781468d255` (MTP drafter K/V-only on trunk steps, bit-identical), `26ffc8c7f5` (balance homogeneous multi-GPU auto split), `8dcbf2051a` (#1655's checksum landing), `73ccb1c8b7` | **IDEA/N/A**: the rid-validation + rid=0 watchdog is a technique for our `serve/server.py` (any engine); the host_rec(0) race and the folder-size key are cautionary tales for our setup; `8dcbf2051a` = **MARK** via 12-09's ledger (our `tools/qwen4/models.json:308-311` already pins `22db74d3…`, re-opened here) |
| tests / docs / CI (qwen4moe paths) | ~27 | `273a4d531e` (same-bits device rule), `294a2da382`, `3ae6e1f9a9`, `60ca53de69`, `51132cabf4`-class | **N/A/IDEA** (the "a device that does not repeat fails its cases; nothing untested counts as passed" rule is a good CI idea for our GPU matrix) |

**Net: the 232 qwen4moe commits yield no direct port** — the same structural finding as 12-09, at 3x the scale.
The FITQ wave is the wave (§5.1); everything else is technique that feeds QFN (sm_75 self-check, placement by
use, KERNELS2 fusion) or our setup (rid validation, the Windows folder-size key).

## 8. Full classification — the open PRs

**The 13 new PRs** (#1656–#1673, opened 2026-12-10 08:11 UTC → 12-11 10:04 UTC; states at the 12-11 fetch).
The 12-09 survey's 18 (#1609–#1655) keep their verdicts — §3 records the status changes; the 12-07 survey's 25
(#1584–#1608 and earlier) keep theirs (only #1608 moved — merged, §3). "Landed" = the commit is on `origin/main`
while the PR still reads OPEN (the maintainer's merge-without-closing pattern, §1).

| PR | Author | State | Size / paths | Verdict | Where |
|----|--------|-------|--------------|---------|-------|
| #1656 | autemetry-james | OPEN, **landed** `246d23c88b` | +1/-1, docs/SETTINGS.md | **PORT (docs row)** — PRESTAGE=160 on expert-streaming splits, 2x P40-measured | §5.10, §6-9 |
| #1658 | salty-solnet | OPEN, **landed** `9ff252b851` | +47/-0, src/program/generate.cpp | **PORT-c** — GLM DFlash2-solo under `--parallel` (S; iff GLM dflash+parallel) | §5.6, §6 runner-up |
| #1659 | patrickdugan | OPEN | +6707/-53, new `src/nb43/` engine + CMake + docs | **N/A** — new engine for Nanbeige4.3-3B, Blackwell-focused; we serve neither | §5.10 |
| #1660 | Antero128 | OPEN | +10/-10, src/qwen4moe | **N/A** — qwen4moe; gfx1100/1151 not our cards | §5.10 |
| #1662 | jeremiahlangner | OPEN | +412/-2, glm_fast.cu + test | **PORT-c** — multi-block DSA select (M; bit-exact; deep-context GLM only) | §5.9, §6-10 |
| #1663 | jeremiahlangner | OPEN | +483/-12, glm_batch/glm_fast | **N/A** — Volta sm_70 tier; no V100 | §5.9 |
| #1664 | jeremiahlangner | OPEN | +65/-3, glm_fast.cu | **LATER** — TC indexer scores; changes answers, acceptance drops at depth | §5.9 |
| #1666 | jeremiahlangner | OPEN | +540/-40, glm core+kernels | **mostly N/A** — q8_1 gap is upstream's EXL3-first history (our split carries `head_xq`); perf half flat/negative; verify native reachability at port; borrow the refusal diagnostic | §5.9 |
| #1667 | jeremiahlangner | OPEN | +50/-9, glm core+kernels | **PORT** — sleep-backoff (our `glm_window.cu:1858` has the same spin) + opt-in KDA-backup stream (S) | §5.9, §6-4 |
| #1668 | Antero128 | OPEN | +292, src/qwen4moe | **IDEA** — PLE-table page-cache prefault for QFN (S if taken) | §5.4 |
| #1671 | Antero128 | OPEN | +1082, src/qwen4moe | **IDEA** — verify-row top-k on the card for QFN sampled decode (M if taken) | §5.3 |
| #1672 | IvanRossi | OPEN | installer | **skip** — already queued from this batch per the plan; not repeated | §5.10 |
| #1673 | avivsinai | OPEN | +94/-90, src/qwen4moe | **N/A** — Maxwell sm_52; no Maxwell, no qwen4moe | §5.10 |

## 9. ALREADY-HAVE ledger (MARK items — every pointer opened in this worktree, 1.3.6-rc4 `cb90505ea7`)

| Upstream item | Our pointer (opened here) |
|---|---|
| #1545 cooperative-launch freeze fix (`e9e838ae1d`+`a973a98ea1`+`be78325f52`) | `src/kernels/cuda/glm_fast.cu:6095-6106` — `coop_barrier_launch` with the same freeze-1447 comment and the barrier-free fallback; `include/maya/hip_compat/cuda_runtime.h:103` maps `cudaLaunchCooperativeKernel` → `hipLaunchCooperativeKernel` |
| #1578 Pascal WMMA guards (`222b799cc8`) | `src/ds4/ds4_gguf.cu:1012` (`mx_set_tc_kernel`: `__CUDA_ARCH__ < 700` → `__trap()`) and `src/ds4/ds4_iq.cu:1240` (`set_tc_kernel`: same) |
| #1417 clock read every 256 spins (`8b0c4937dc`) | `src/ds4/ds4_pool.hpp:112` ("the clock read every 256 spins only: the loop itself is a few ns, the vDSO…") |
| #1535 `MM3_RAM_HEADROOM_GB` (`93479507f2`) | `src/mm3/mm3_model.cu:1897-1898` — `ram_headroom()` reads `MM3_RAM_HEADROOM_GB` under the SAGUARO prefix |
| #1530 C++17 for nvcc+clang (`e812ca1355`) | `src/core/glm_fast_path.cu:6635` ("the .cu files build as C++17: no std::atomic_ref…") |
| #495 EXL3 CPU-lane flow (our own landing) | `src/ds4/ds4_model.cu:13965-13969` — `SAGUARO_DS4_CPU_FLOW`/`SAGUARO_DS4_CPU_FLOW_CHECK` around `exl3_experts(...)`; `src/ds4/ds4_cpu_exl3.hpp` present. (The GGUF-family flow — #1505/#1506 — is **not** here: §5.5/§6-3) |
| #1501 AVX1 MXFP4 tier (`2276a84af0`) | `src/ds4/ds4_gguf_cpu.cpp:282` — `kMxAvx1` "for CPUs without AVX2"; tier enum `ds4_gguf_cpu.hpp:59`. Verify tier equivalence at port (our enum lacks upstream's `kMxSsse3`, which is N/A anyway) |
| AVX-without-AVX2 128-bit expert rows (`7b2362b7ad`) | `include/maya/kernels/cpu/iq_avx1.hpp:1-15` — "multi-token expert rows for CPUs with AVX but no AVX2 (Sandy / Ivy Bridge)", `iq128_rows`/`iq128_supported`/`cpu_avx1_only`. Verify equivalence |
| #1318 stride-32 handshake reads (`33f781d4c8`) | `src/ds4/ds4_model.cu:5395` (`hmap(sr.x_ack, … * 32 …)`), `:21890` (`wait_flags(sr.x_ack + (…) * 32, …)`). Verify the `where()` report-shape half of `6dc7b29d4e` at port |
| #1267 expert roles from their own shards (`11608f927c`) | `src/core/expert_source.cpp` (the adapter) + `src/core/glm_fast_path.cu:5547` (`role == 0 ? nl.gate_shard : …` per-shard roles). Verify the v4 multi-shard pack shape |
| #1655 UD-Q5_K_XL part-1 checksum | `tools/qwen4/models.json:308-311` — shard 1 pinned at `22db74d3…` (re-opened; 12-09 ledger stands; `origin/main`'s tip `c3aeeefda9` is the test follow-up) |
| DS4 `DS4_COPY_NUMA` (GGUF path, #1504's base) | `src/ds4/ds4_model.cu:2584` (`kMaxNH = 4` — one part per node of a 4-socket host). The EXL3 extension (`64f87fd7bf`) is not here (§7.1) |
| DS4 lane retiming machinery | `src/ds4/ds4_model.cu:19550` (lane_retime region) + `:10301-10302` (`SAGUARO_DS4_LANE_CAL` read). The #1561 `--ppl` guard and #1580's three parts are not here (§6-2) |
| serve thinking-budget machinery | `serve/server.py:962-988` region (budget/soft/hard close, `SAGUARO_LATE_CLOSE`). The answer-room reserve (`bf6d03395f`) is not here (§6-1) |
| serve `idle_unload` | `serve/server.py:4158-4162` (`idle_unload_s`, `keep_alive_s`). The #1529 resilience fix is not visibly here (§6-9, verify at port) |
| GLM PRESTAGE docs | `docs/SETTINGS.md:185-187` (`SAGUARO_GLM_PRESTAGE` 160 one-GPU / 0 multi, `PRESTAGE_PROP`, `PRESTAGE_ADAPT`). The #1656 2x P40 measurement row is not here (§6-9) |
| GLM head-split family | `src/core/glm_model.cu:1570` (`SAGUARO_GLM_HEAD_SPLIT`, 3+ parts with the DFlash drafter), `src/core/glm_window.cu:1474` (`win_head_split`), `:1514` region (the job carries `W.head_xq` — staged q8_1), `:1858` (the bare-`yield()` spin #1667 fixes) |
| Hy4 TP family | `src/hy4/hy4_tp.cpp` (27 `HY4_TP_*` switches) + `src/hy4/hy4_model.cu:3593`, `:12252-12254` (`node_cpus`/`pin_to`, `crew_pin`). This wave's HOT/PSTREAM/STAGE_REUSE/STAGE_SLOTS/FFN0_FAST/LANE_SMALL_FAST/affinity are not here (§7.3) |
| ik2 MPOL (partial) | `src/ik2/ik2_lane.cpp:666-688` (MPOL_BIND/PREFERRED lane binding), `src/ik2/ik2_main.cu:13704` (MPOL_INTERLEAVE). The startup MPOL_LOCAL (#1456) is not here (§7.3) |
| ik2 `loop_gates` | `src/ik2/ik2_kernels.cu:8490` (the kernel exists; `b94ec189e3`'s guard is gfx1100-specific → N/A, §4) |
| DS4 gfx1201 RDNA4 WMMA | `src/ds4/ds4_kernels.cu:1324` — `__GFX12__`/`__gfx1200__`/`__gfx1201__` int8 WMMA path ("gfx12: RDNA 4 — its iu8 WMMA is a _gfx12 intrinsic with another lane layout") — context for §5.1's gfx1201 answer |
| DS4 BF16 GEMV path (base for #1611) | `src/ds4/ds4_gguf.cu` — the 18 bf16 refs 12-09 §4-5 counted; `bf16_mv_rows`/`BF16_TC` absent (grep: none) → #1611 is a port, not a mark |
| setup CMakeCache handling (QFN rename) | `saguaro.py:3227-3237` — `fresh_qfn_build` drops a build folder whose cache holds old `STRATA_*` names. The #1367 MSVC-mismatch guard is not here (§6-9) |
| DS4 tail-point machinery (#668) | `src/ds4/ds4_marks.hpp:5-78` (marks line, tail point, `SAGUARO_DS4_RESTORE_TAIL`). The #1279 scheduler-piece batching is not visibly here (§7.1, verify) |
| mm3 pinned pool | `src/mm3/mm3_model.cu:176-180` (pinned blobs, file-readers ring). The #1534 refinement is not visibly here (§7.3, verify) |

**Partial-presence warnings** (the feature exists, the fix does not — do not mistake one for the other): DS4
`LANE_CAL` read without the #1561 guard; thinking budget without the answer-room reserve; `idle_unload` without
#1529's resilience; loop_guard without the memo; Ling `top_k` sampling in the two-pass shape; DS4 packinfo
refusing F16 embeddings; `win_head_split` carrying q8_1 but with unknown native-pack reachability (#1666).

## 10. GPU batches for the manager (nothing was run here — REPORT ONLY, no GPU, no engine, no builds)

- **RX 9070 XT (gfx1201, HIP):** DS4 GGUF-family CPU-lane flow A/B (§6-3: `SAGUARO_DS4_CPU_FLOW_CHECK=1`
  bit-identity gate first, then decode tok/s + `lane-times.txt` sanity); #1611-commit-1 BF16 rows (`__ldcs` is a
  plain load on AMD — confirm no regression, Q5); #1649 part-copy re-measure (12-09 carry, merged upstream);
  #1658 GLM DFlash-solo **iff** GLM runs `--dflash --parallel > 1` here (Q10); ik2 RDNA kernels **only if**
  ik2-on-AMD is a priority — check each kernel's arch gating for gfx1201 first (Q11).
- **4x T4 (sm_75):** DS4 flow A/B; #1419 grouped drafting under 4+ concurrent conversations (tok/round at 8);
  #1521 Ling sampled decode A/B (token-identity gate + tok/s); carries from 12-09 still owed where their PRs
  stay open (#1615 KV_GROW, #1648 bundle cherry-picks, #1638 fused tails, #1629 store-per-layer, #1613
  pick_path) and #1609/#1610 once int-136c lands (Q13). Note for any future FITQ consideration: upstream's
  sm_75 TC kernels are emulation-tested only — a real-T4 run is the first gate (§5.1), but the verdict is
  watch-don't-port.
- **P40 (sm_61):** #1656 `SAGUARO_GLM_PRESTAGE=160` A/B on the 2x P40 split (the PR's own measured shape —
  prompt tok/s on expert-streaming splits, decode unchanged); #1653+#1650 GLM Pascal prefill batch (12-09 carry,
  still open, nvcc 12.4+ for #1653); §5.2 — if QFN shows a post-16K decode drop on P40 long contexts with
  hybrid KV (Q9), the upstream fix is the technique reference, not a port.
- **Mac M2 (Metal):** nothing in this wave touches Metal.
- **CPU-only (can run anywhere, listed per the run rules):** `DS4_CPU_FLOW_CHECK=1` (the #1505 harness, twice
  the time, bit-for-bit vs the phases); #1561/#1580 lane-calibration tests; `serve/test_loop_guard.py` (memo vs
  plain over random edited/cut/interleaved conversations — upstream's +232 lines); answer-room tests in the
  `serve/test_qwen4moe_think_budget.py` shape; #854's `ds4_embedding_f16_test.cpp`; #1662's
  `glm_rows_attn_test --select-mb` parity gate (the memcmp cells are CPU-comparable; the full gate wants the
  author's V100); `tools/saguaro/rename_upstream.py --check` after every port; the existing
  `check_hip_compat`/`check_pre75` suite on any touched kernel file.

## 11. Open questions

1. **Inputs:** the plan's `plans/q1/upstream-1211/*.txt` are not in the worktree; lists were reconstructed from
   `origin` + `gh` (commit scope `07d488cd75..origin/main` = 436/377; PR scope = 213 open, 13 new). If canonical
   lists exist, re-diff against them.
2. **GLM deep context:** do we serve GLM-5.3-Flash at >= 128K (>= 4096 pools)? Decides #1662 (§6-10) and
   whether #1664's deep-context wins matter at all.
3. **DS4 serving shape:** (a) 4+ concurrent conversations? (#1419 §6-8.) (b) Which pack family do our DS4
   deployments run — GGUF-family (IQ2_XS/IQ1_M per 12-09 Q5) or EXL3? The §6-3 flow is the GGUF-family one;
   the EXL3 flow we already carry. (c) Do our packs use the BF16 GEMV path (#1611, 12-09 Q5/Q6 still open)?
4. **DS4 pack quant:** any MXFP4 packs in our deployments? (The §7.1 MXFP4 CPU tiers are N/A for IQ packs;
   they come back only with an MXFP4 pack.)
5. **AMD host topology:** is the 9070 XT's host multi-socket? Decides #1456 MPOL_LOCAL, #1557 NUMA reader
   ordering, #1504 EXL3 NUMA copies.
6. **Fleet CPU classes:** the survey host is AVX-only (12-09's `/proc/cpuinfo` verification; not re-read here —
   outside the worktree). If any fleet host has AVX2/AVX-512, #1642/#1558/#1562 and the AVX2/512 rows come
   back from N/A.
7. **QFN internals (for the IDEA items):** does QFN read a large host-resident n-gram/PLE-style table at load
   (#1668 prefault)? What share of QFN's sampled traffic carries `top_k <= 32` (#1671)? Does QFN's P40 path
   tier KV to host RAM on long contexts (§5.2's bug class)?
8. **FITQ:** any interest in clean-room format support (verdict: watch — real sm_75/gfx1201 measurements and a
   public spec first, §5.1)? And the `FITQ.md` ("NVIDIA from the V100") vs CHANGELOG ("Pascal sm_61 through
   Blackwell") discrepancy — worth asking upstream which is true before anyone acts on P40 FITQ.
9. **Hy4 TP:** do we run Hy4 with tensor parallelism (decides the §7.3 TP-control batch, all opt-in)?
10. **GLM `--dflash --parallel`:** do we serve GLM that way (decides #1658, §5.6)?
11. **ik2 on AMD:** is Inkling 2 on the 9070 XT a priority? (The upstream RDNA3 ladder is gfx1100/1151-tuned;
    per-commit arch gating is the first check, §7.3.)
12. **#1672:** the plan says it is already queued — confirm where it is tracked so this survey's skip reconciles.
13. **int-136c:** when does `saguaro/q1-int-136c` (carrying the #1609/#1610 AR port) merge to the mainline?
    Until then this worktree's HEAD lacks the FP32 AR wire (§3/§9).

## 12. Record — what changed, files, tests

- **What changed:** this survey only — `REPORT-up-maya-1211.md` (the sole committed file; force-added past the
  shared `info/exclude` that names `REPORT-*.md`, the house way), appended in 11 batches and committed per batch.
  **No code, no builds, no engine, no GPU** — per the plan (REPORT ONLY). `serve/qfn_engine.py` untouched; no
  extractor owed. VERSION/CHANGELOG/NOTICE untouched.
- **Files:** working data under `scratch/upstream-1211/` (gitignored, untracked): `all-no-merge.txt`,
  `commit-files.txt`, `commits-bucketed.json`, `open-prs.txt`, `prev-report.md`, `FITQ.md`,
  `CHANGELOG-main.md`, `pr1671.json`, `pr1668.json`, `pr1658.json`, `glm-prs.txt`, `gh-err.txt`.
- **Tests run:** none — the plan names no test modules and there is no code to test (the 12-09 survey's
  precedent). The CPU-only tests any port would owe are listed in §10.
- **Run rules:** stayed inside the worktree; relative paths only; the plan's external clone
  (`/data/llm/saguaro-rel-136-rc2`) was not opened (disclosed in §1); no `cd`/stash/pkill/pgrep; no sub-agents;
  no attribution lines on any commit; network used only for `gh pr view/list` (the plan sanctions it: "PR text:
  gh pr view/diff … if it works" — it works).
- **Commit hygiene:** named-path commits (`git add -f REPORT-up-maya-1211.md`), one per batch, no `git add -A`.
