# REPORT-up-maya-1209 — upstream intake survey: mw00/project-maya

REPORT ONLY, per PLAN-up-maya-1209.md: no code changes, no builds, no GPU runs, nothing run on any card.
Every speed/capacity figure below is upstream's or the PR author's own measurement on their hardware, quoted as
evidence — none of it is measured on our fleet. Working data (not committed, `scratch/` is excluded):
`scratch/mw00_project-maya.commits.txt` (the 71 commits), `scratch/mw00_project-maya.prs.txt` (the 31 open PRs
opened since 12-07), `scratch/commit-files.txt` (per-commit file lists), `scratch/REPORT-up-maya-1207.md` (the
previous survey, for carry-over status).

## 0. Summary

Since the 12-07 survey's base (`0131599a9`, upstream v1.2.5-era) upstream added **71 commits** (releases v1.2.6 →
v1.2.9) and carries **18 new open PRs** (#1609–#1655; the 13 PRs opened earlier on 12-07, #1584–#1608, keep their
12-07 verdicts and are not re-litigated here). The headline finding: **the commit side is almost entirely
license-blocked or not applicable** — ~55 of the 71 commits are the `qwen4moe` engine (Project Maya Attribution
License 1.0 → IDEA-only, §2), the rest are Intel SYCL (no Arc card), CI, version bumps and docs. **No main-tree
(`src/` non-qwen4moe) fix landed in this range.** The portable value is entirely in the **open PRs**, which are
main-tree MIT: a cluster of DeepSeek-V4.1 (DS4) PRs, two GLM-on-Pascal PRs, a Hy4 MTP requant tool, and a large
Ling long-context branch. Ten new PORT candidates are ranked in §4; the single best value/effort ratio is
**#1649** (DS4 `--mmap-experts auto` part-copy: answer-preserving, measured on a gfx1201 card — our 9070 XT's
family — 2x first-token, 48 lines). The 1.3.5 bug-class flags (§3) come first per the plan: the low-RAM and
small-card-VRAM classes have new main-tree candidates (#1649, #1615, #1629, and #1621/#1622 inside the #1648
bundle); the wrong-GPU-arch class has **no new main-tree fix** (upstream does the same work inside qwen4moe —
IDEA — and we already fixed it in 1.3.5 via `strata/core/image_arch.hpp` + `CMAKE_CUDA_ARCHITECTURES=native`);
the Windows class has two CI commits worth borrowing for our own CI. The 12-07 top-10 carry-overs are all still
open upstream and already have port plans in our tree (`PLAN-port-*`, in 1.3.6 or queued); none is displaced by
new evidence, and two new items interact with them (§4 notes).

## 1. Scope, inputs, method — deviations from the plan

- **The plan's input files are not in the worktree** (`plans/q1/upstream-1209/*.txt` — `plans/` does not exist
  here; `ref/` holds only glm.py/ling.py/load.py/upstream-llama.cpp). Inputs were reconstructed from the
  worktree's own `origin` (mw00/project-maya, full history, fetched 12-09) and `gh` (authenticated):
  `git log 0131599a9..origin/main` = 71 commits; `gh pr list --state open` filtered to `createdAt >= 2026-12-07`
  = 31 PRs. If the canonical plan lists differ, re-run the classification against them (open question Q1).
- **Commit scope.** The plan says "every commit since 2026-12-07". The 12-07 survey's `origin/main` was
  `0131599a9` (2026-12-07 09:00 UTC); 71 commits have landed since, of which 15 are dated 12-08/12-09 (the
  literal "since 12-07" set) and 56 are dated 12-07 afternoon UTC — after the previous survey's fetch, so none
  was classified there. This survey covers all 71 (`0131599a9..origin/main`, releases v1.2.6–v1.2.9): strictly
  more complete than the literal date cut, with nothing double-classified.
- **PR scope.** Of the 31 open PRs opened since 12-07, the 13 opened earlier on 12-07 (#1584–#1608) were already
  classified by the 12-07 survey (§6 of REPORT-up-maya-1207.md) and are not repeated. This survey classifies the
  **18 new** (#1609–#1655, opened 12-07 22:21 UTC → 12-10 00:06 UTC). The 13 carry-overs' verdicts stand.
- **Carry-over status checked.** All ten 12-07 top-10 PRs (#1390, #1521, #1432, #1545, #960, #630, #1045, #1166,
  #1590, #941) are still **OPEN/unmerged** upstream (verified via `gh pr view`); their port plans exist in our
  tree (`PLAN-port-ds4-layer-yield`, `PLAN-port-ling-topk`, `PLAN-port-hy4-lend`, `PLAN-port-glm-hc3-deadlock`,
  `PLAN-port-maya-960/630/1045/1166`, `PLAN-port-ds4-decode-graphs`, `PLAN-port-maya-941-metal`). None is
  displaced; §4 notes the two new items that interact with them.
- **Hardware weighting per the plan and the 12-07 survey:** T4 sm_75 (4x/2x/1x), P40 sm_61 (1x/2x), RX 9070 XT
  gfx1201 (HIP), Mac Metal M2; first-class: exact results, speed, AMD = CUDA. **Host CPUs have AVX but no AVX2
  and no AVX-512** (re-verified on this host: `/proc/cpuinfo` shows `avx`, not `avx2`/`avx512f`; 40 cores) — every
  AVX2/AVX-512 kernel PR is N/A. No NVLink/P2P on T4/P40; no lead+helper GPU shape; no second AMD card; no
  mixed NVIDIA+AMD PC; no Intel Arc; no 80+-SM card (the qwen4moe "scal" series targets those).
- **Method.** Per commit: `git show --stat` for the file list (scratch/commit-files.txt), license check per the
  qwen4moe path rule (CONTRIBUTING: `src/qwen4moe/`, `tests/qwen4moe/`, `tools/qwen4/`, `docs/qwen4moe/`,
  `tools/qwen4moe_*.py`, `tools/test_qwen4moe_*.py`, `cmake/qwen4moe.cmake`). Per PR: `gh pr view` for body,
  files, measurements; `gh pr view --json state` for carry-overs. Applicability checked against our tree by grep
  (each PORT candidate's target symbol confirmed absent or present, §7).

## 2. License (checked per file, per the plan)

- **Main tree** (`src/` non-qwen4moe, `include/`, `serve/`, `tools/` non-qwen4moe, `docs/` non-qwen4moe,
  `.github/`): **MIT** (`LICENSE`: "Copyright (c) 2026 Peasant Smith and the Project Maya contributors / Niko1221
  and the Strata contributors") — portable with NOTICE credit. **Every PORT candidate in §4 lives here.**
- **qwen4moe** (`src/qwen4moe/`, `docs/qwen4moe/`, `tests/qwen4moe/`, `tools/qwen4/`, `tools/qwen4moe_*.py`,
  `cmake/qwen4moe.cmake`): **"Project Maya Attribution License 1.0"** (per the 12-07 survey §2 and the PR
  contributor checkbox). Requires prominent attribution and carries contributor terms. **Verdict: IDEA-only — no
  code crosses this boundary.** This blocks ~55 of the 71 commits in this range (the whole v1.2.6–v1.2.9 engine
  wave). Our QFN already serves Qwen4-35B-A3B, so the ideas feed QFN, not a new engine.
- **External PR authors** (TheOfficialAmos, router0mail, Noir-Lime, vdkcf, MakajiAI, iSevenDays, autemetry-james,
  One-sixth, nakedhavoc, dlaszlo): upstream's contributor terms cover merged code; unmerged PRs ported under the
  house procedure (merge, resolve, `tools/saguaro/rename_upstream.py`, cite "(upstream <hash>, ported)").

## 3. 1.3.5 bug-class flags (FIRST, per the plan)

The plan asks to flag anything fixing a bug class we hit in 1.3.5: low-RAM OOM at start, building for the wrong
GPU arch, small-card VRAM reserve, Windows build/setup. Our own fixes are in 1.3.5/1.3.6 (CHANGELOG.md:30-32,48,
64; 1.3.6:24). Upstream items in the same classes:

- **Low-RAM OOM at start** (our fix: `expert_tier_want` counts the expert tier's auto size, CHANGELOG.md:48):
  - **#1649** DS4 `--mmap-experts auto` part-copy — when RAM cannot hold all CPU-lane experts, copy the
    most-routed part (>= 80%) instead of all-or-none. **Main-tree MIT, answer-preserving, measured on gfx1201.**
    The closest new analogue; §4 rank 1.
  - **#1615** DS4 `MAYA_DS4_KV_GROW` — lends unused compressed-KV tails as expert slots + idle pre-fill; eases
    memory pressure. Main-tree MIT, opt-in. §4 rank 4.
  - **#1629** DS4 `DS4_STORE_PER_LAYER` — sizes RAM-store slots per layer, holds ~1.19x more experts in the same
    RAM. Main-tree MIT, conditional on `--ssd-cache`. §4 rank 9.
  - qwen4moe `#1593` (host CPU lane for RAM-tier experts) and the qwen4moe RAM-tier work — **license-blocked,
    IDEA only**. Our QFN fix stands on its own.
- **Building for the wrong GPU arch** (our fix: `strata/core/image_arch.hpp` + build for the build's own arch
  list, CHANGELOG.md:30; `CMAKE_CUDA_ARCHITECTURES=native`, CHANGELOG.md:106): **no new main-tree fix in this
  range.** Upstream does the same work inside qwen4moe — `123234b6eb` "default CUDA build to local GPU archs and
  parallelize nvcc (#1597)", `c957dc3d5e` "select CUDA fast kernels by device capability instead of sm_86
  (#1567)", `1fa1fa7542` "hip: per-device capability caches and family-based AMD arch checks" — all
  **license-blocked → IDEA**. The technique (capability-based kernel selection, per-device capability caches) is
  worth borrowing into QFN's HIP path (9070 XT), but no code crosses. We are already ahead here.
- **Small-card VRAM reserve** (our fix: 1.3.6 setup writes 1536 MiB reserve on <= 12 GB cards + engine shrinks a
  reserve that leaves the tier no slot, CHANGELOG.md:24; 1.3.5 stage-cache prompt-path room, CHANGELOG.md:64):
  - **#1615** DS4 KV_GROW (above) — lends unused KV room as expert slots.
  - **#1621 / #1622** (inside the **#1648** bundle) — "honor explicit `DS4_BORROW=1` by shrinking the borrowed
    prompt chunk (+30% decode at 1M)" and "opt-in `DS4_VRAM_MIN_A_LAYER` expert floor (2.6x faster borrowed
    prefill)". Tight-VRAM handling; main-tree MIT via the bundle. §4 rank 2.
  - qwen4moe `3310bb40d9` "cuda: scale TC prompt scratch reserve to free VRAM" and `#1589` "slab-packed VRAM
    plan" — **license-blocked → IDEA**.
- **Windows build/setup** (our fixes: engine-probe `lib_dirs` on PATH + NTSTATUS decode, CHANGELOG.md:31; Windows
  source build MSVC+CUDA/clang-cl, CHANGELOG.md:37; `--update` replaces a running engine, CHANGELOG.md:43):
  - `6c261c3adb` "ci: split Windows CUDA build to two architectures per job with 60 min limit" and `bc27041364`
    "ci: parallelize tests.yml and split qwen4moe CPU and emulated GPU jobs" — **`.github/workflows/` (main
    tree), but they configure qwen4moe's CI jobs. IDEA for our own CI** (splitting a long Windows CUDA build by
    architecture, parallelizing the test matrix), not a port.
  - qwen4moe `8701556d94` "fix Windows NVIDIA (nvcc+MSVC) portability", `b416f306a0` "fix MSVC /W4 /WX
    unused-local error", `3be6ef1066`/`b7db9ffa59` (Windows build fixes) — **license-blocked → IDEA**.
  - `#1602` "setup: point failed CUDA builds to their output" — already graded LATER by the 12-07 survey (setup
    UX, S); stands.

## 4. Top 10 PORT candidates (new since 12-07), ranked by expected value for us

Effort = rough agent-hours for port + rename layer + CPU tests (XS < 1h, S 1-3h, M 4-10h, L 12-24h); GPU A/B
batches are the manager's (§8). "Exact" = same tokens by construction or by the author's verification. All ten
are main-tree MIT (§2). Conditionality is flagged where it matters; the open questions are §9.

| # | Item | From | What it gives us (their numbers) | Our fit | Exact? | Effort | Risk |
|---|------|------|----------------------------------|---------|--------|--------|------|
| 1 | **#1649** DS4 `--mmap-experts auto` part-copy | new | RAM holds >= 80% of the CPU lane's experts → copy the most-routed part, DMA the prompt path: first-token +100 tok 3.90→1.96 s, prompt 2K 227→359 tok/s, decode essays 26.3→31.5 tok/s (R9700 gfx1201, UD-IQ1_M) | DS4 on 9070 XT (16 GB VRAM, experts in RAM) + 4x T4; low-RAM class (§3) | yes (same expert bytes, RAM copy vs file) | S | low |
| 2 | **#1648** DS4 lossless multi-request bundle (cherry-pick ~8 of 20 commits) | new | 1.5x–2.5x multi-request decode, default answers unchanged: 4 concurrent 1.48x, 8 concurrent 1.53x (2 GPU); 32-row ceiling; borrowed-room prompt on tight VRAM (#1621); per-layer VRAM floor (#1622); suffix-lookup reuse (#1246); CPU-lane quant parallel (#1639) | DS4 `--parallel` + dspark on 4x T4 and 9070 XT; helper-GPU sub-PRs N/A (no helper), #1625 sm_80+ N/A, #1642 AVX2 N/A | yes by default (lossless) | L | med-high (20-commit bundle on a diverged DS4) |
| 3 | **#1653 + #1650** GLM prefill on Pascal (tiled FP32 attention + MMQ dense) | new | prompt 2K 125→151 (+21%), 8K 187→262 (+40%) combined; #1653 alone 8K +23%, #1650 alone 8K +10.7% (2x P40, GLM-5.3-Flash Maya-S24) | GLM on P40 (supported, MODELS.md:36 #212; not yet in SPEEDS.md) | **no — changes answers on Pascal only** (#1653 FP32 sum order, KL 7.3e-7; #1650 Q8_1 rounding); 7-8 of 10 greedy requests identical | M | med (Pascal-only answer change; #1653 needs nvcc 12.4+ for `__maxnreg__`) |
| 4 | **#1615** DS4 `MAYA_DS4_KV_GROW` | new | agent_bench: output +8.0%, ttft_median -14.6%, ttft_p90 -36.6%, decode +3.1%; idle pre-fill warms ~24 GB of experts (8x 3090 TP4, 1M ctx) | DS4 on 4x T4; small-card-VRAM class (§3); brings HY4_KV_GROW to DS4 EXL3 | **opt-in; on = last-bits change, off = bit-exact** (3,866/3,866 row hashes) | M-L | med (tested on 8x 3090 TP4, not single-GPU/HIP) |
| 5 | **#1611** DS4 BF16 GEMV rows (commit 1 only) | new | `bf16_mv_rows_kernel`: 2-4 rows/warp, weights streamed past L1 (`__ldcs`, plain load on AMD): +9.8% at tp2 8-conversation, dense GEMV GPU time -27% at 8 columns (4x CMP 170HX) | DS4 BF16 GEMV path exists in our tree (src/ds4/ds4_gguf.cu, 18 bf16 refs); `__ldcs` is a plain load on the 9070 XT | **yes — commit 1 bit-identical** (512/512 logits, 248/248 multi-check); commit 2 (BF16 TC) is sm_80+ → N/A on T4/P40/HIP | S | low-med (conditional: applies only if our DS4 pack uses the BF16 GEMV path) |
| 6 | **#1613** DS4 `pick_path` spread per prompt-size class | new | first token of a 337-371-token turn 6.37→3.08 s (~2x); every turn takes the flow from the first start (R9700 gfx1201, UD-IQ1_M) | DS4 on 9070 XT + 4x T4; improves flow-vs-window prediction kept in lane-times.txt | likely (changes which read path is picked; verify rounding) | S-M | med |
| 7 | **#1638** DS4 fused warm tails | new | two queued warm continuations in one prefill pass: 4-tail completion 12.6/21.3 s → 9.2/9.6 s (dual 4090, `--parallel 16`) | DS4 `--parallel` agent workloads on 4x T4 | **no — opt-in `MAYA_DS4_FUSED_TAILS=1`, batched GEMM changes FP results/tokens** | M | med |
| 8 | **#1609 + #1610** DS4 `DS4_AR_F16=0` fix + `DS4_AR_ZC_BLOCKS` | new | #1609: exact FP32 all-reduce on the chunked prompt path (was silently FP16); #1610: grid cap, +9% prompt read at 4 blocks on PCIe Gen2 (4x CMP 170HX, no P2P, host-staged) | DS4 TP 3+ members; T4 has no P2P → host-staged, the same shape #1609/#1610 were measured on | #1609 changes answers only for `DS4_AR_F16=0` users (the exactness the setting promised); #1610 bit-identical at any value | S | low-med (conditional: only if we run DS4 TP with `DS4_AR_F16=0`) |
| 9 | **#1629** DS4 `DS4_STORE_PER_LAYER` | new | sizes each layer's RAM-store slots to its own experts: ~1.19x experts/GB (98→116/GB), decode 5.03→5.28 tok/s (RTX 4070 Ti, ISTA IQ2_XXS mixed pack) | DS4 `--ssd-cache` **iff our deployments use it** (12-07 Q3); mixed-type packs only | off = unchanged; on = "output can change in the last bits" (more experts to the CPU lane) | S-M | med (conditional on ssd-cache; tested Windows/MSVC) |
| 10 | **#1652** Hy4 MTP requant tool (`tools/hy4/requant_mtp.py`) | new | requants the BF16 MTP block to Q3_K experts / Q8_0 (others): the #1295 file byte-identical (sha256 `62b1212b…`); `--indexer-proj q8_0` a 144 KB smaller variant | Hy4 on 4x T4 / 9070 XT; we carry `tools/hy4/mtp_gguf.py` already; a tool, not an engine change | n/a (offline quant tool; output checked byte-identical to #1295) | S-M | low (needs the requantized block hosted at a revision of ours before it helps a deploy) |

Notes per item:

1. **#1649** — the best value/effort ratio in the set: 48 added lines, answer-preserving (the same expert bytes,
   read from a RAM copy instead of the file), measured on a gfx1201 card (our 9070 XT's family) with the exact
   shape we run (DS4 experts in RAM). `copy_part_auto()` is unit-tested next to `copy_all_auto()` (which our
   `src/ds4/ds4_prompt_mem.hpp` already carries — confirmed present, `copy_part_auto` absent). First pick.
2. **#1648** — a 20-commit, 5,544-line bundle consolidating 19 now-closed lossless DS4 PRs. Do **not** port it
   whole: triage the 20 commits. Applicable to us: #1631 (32-row ceiling), #1630/#1646 (two-batch overlap),
   #1643 (lossless sampled drafting for concurrent rounds), #1621 (borrowed-room prompt on tight VRAM), #1622
   (per-layer VRAM floor), #1246 (suffix-lookup reuse), #1639 (CPU-lane quant parallel), #1623 (timing logs).
   N/A: the six helper-GPU PRs (#1339/#1632/#1633/#1634/#1635/#1636 — no lead+helper shape), #1625 (Q8_0 TC GEMV,
   sm_80+), #1642 (AVX2 IQ1_S — no AVX2 on our hosts). Default path stays lossless, so an A/B gate is clean; the
   risk is graph capture / bookkeeping on a diverged DS4. L effort, cherry-pick.
3. **#1653 + #1650** — the biggest measured win for a card we own (P40), and GLM-on-P40 is a supported config
   (MODELS.md:36, "measured with two P40s #212"), though SPEEDS.md has no P40 GLM row yet. Both change answers on
   Pascal only (not bit-exact) — a real caveat against our exactness first-class, but the deltas are small
   (#1653 KL 7.3e-7 median, 7/10 greedy requests identical; #1650 8/10 identical) and the prompt win is +40%.
   #1653 needs nvcc 12.4+ (`__maxnreg__(255)`; older nvcc builds it off by default). Take both as one Pascal
   batch; gate on a P40 GLM run. If we do not run GLM on P40, drop to runner-up.
4. **#1615** — brings the HY4_KV_GROW idea (which we may already carry for Hy4) to DS4 EXL3 packs. Opt-in; off is
   bit-exact (verified 3,866/3,866). Tested on 8x 3090 TP4 — our DS4 is 4x T4 (TP or layer split, §9 Q4) and
   9070 XT; the idle-pre-fill + KV-grow geometry needs a re-measure on our shape. M-L.
5. **#1611** — commit 1 is bit-identical and on by default; `__ldcs` is a plain load on AMD, so the 9070 XT is
   safe. Commit 2 (BF16 tensor-core GEMV) is sm_80+ → N/A on T4 (sm_75) / P40 (sm_61) / HIP. Conditional on our
   DS4 pack actually using the BF16 GEMV path (our packs are GSQ-RCO IQ2_XS / UD-IQ1_M — verify, §9 Q6).
6. **#1613** — a prediction/calibration improvement (flow-vs-window pick per prompt-size class, kept in
   lane-times.txt). Measured on gfx1201. Changes which path is picked, so verify rounding on our packs.
7. **#1638** — agent-workload win (fused warm tails), opt-in and answer-changing. Take only if DS4 `--parallel`
   agent serving is a priority on the 4x T4 box.
8. **#1609 + #1610** — a correctness fix (#1609: the exact FP32 all-reduce the `DS4_AR_F16=0` setting promised was
   silently FP16 on the chunked prompt path) plus a bit-identical grid cap (#1610, +9% on a PCIe Gen2 host-staged
   link — the T4's shape). Only matters if we run DS4 TP with 3+ members and want exact prompt sums (§9 Q4).
9. **#1629** — conditional on `--ssd-cache` (12-07 Q3, still open). Helps mixed-type packs (ISTA IQ2_XXS has
   IQ2_XXS/IQ1_M/IQ1_S layers); the Maya-XS v2 pack (two layouts) gains ~1.08x and no decode speed. Off by
   default. Tested on Windows/MSVC — a Linux build is owed.
10. **#1652** — a tool, not an engine change: it requants the Hy4 BF16 MTP block to Q3_K/Q8_0. We already carry
    `tools/hy4/mtp_gguf.py`; this adds `requant_mtp.py` (and a docstring pointer). Value depends on whether a
    smaller Hy4 MTP block matters and whether we host the requantized file (the PR leaves the `download.json`
    entry out for that reason).

**Runner-up (swap-in order):** #1645 (DS4 `MAYA_DS4_FLY_WINDOW` — approximate speculative verification after FLy,
+1.2–8.0% steady tok/s, but **changes answers** and is opt-in; LATER against our exactness first-class, not a
top-10 port), #1620 (Ling long-context serving + KV persistence — 18,423 lines, 17 commits, sm_120-focused and
based on v1.1.87; IDEA: borrow the KV-persistence / prefix-tree / multi-session-concurrency approach, do not
port), #1628 (DS4 `--sampler-test` fresh draws — test-only, N/A), #1651 (qwen4moe `--drafting auto` same-backend
comparison — license-blocked, IDEA for QFN's drafting calibration), #1644 (docs: GPU_SCALE on a 4090 — N/A, no
80+-SM card), #1655 (Qwen4 UD-Q5_K_XL checksum — **ALREADY-HAVE**, §7).

## 5. Full classification — the 71 commits (0131599a9..origin/main), by area

Verdicts: **MARK** = ALREADY-HAVE (ledger §7), **PORT** = §4, **IDEA** = license-blocked or borrow-the-technique,
**N/A** = not applicable (reason). Group counts from `scratch/commit-files.txt`.

### qwen4moe engine — ~55 commits — IDEA (block; license §2) / N/A
The whole v1.2.6–v1.2.9 engine wave. Sub-areas:
- **"scal" scaling series (80+-SM cards)** — `2d66a2519a` (unified `q4_gpu_caps`, cached CUDA probes,
  scale/override switches), `d849874f63` (unit-count-adaptive decode planners), `5b79f41ac1` (graph-safe
  per-device decode attention `slots_max`), `9e676efe05`/`8c9f567eb8` (wide-row zero-LDS fast MoE behind
  `MAYA_Q4_GPU_MOE_WIDE`, on by default), `e073135bdf` (prompt TC GEMM occupancy, unit-count-adaptive tiles, L2
  swizzle), `723bf8d6cd` (GDN WY state TC S-split for high-SM GPUs), `c441a86d8b` (normalize Intel units to
  Xe-cores for >80-unit scaling). **N/A for our fleet** (no 80+-SM card: T4 40, P40 28, 9070 XT 32 CUs) — but
  the capability-adaptive technique is **IDEA** for QFN.
- **Capability-based kernel/build selection** — `c957dc3d5e` "select CUDA fast kernels by device capability
  instead of sm_86 (#1567)", `123234b6eb` "default CUDA build to local GPU archs and parallelize nvcc (#1597)",
  `1fa1fa7542` "hip: per-device capability caches and family-based AMD arch checks". **IDEA** (wrong-arch class,
  §3 — we already fixed ours in 1.3.5; the HIP capability-cache idea feeds the 9070 XT path).
- **VRAM reserve scaling** — `3310bb40d9` "cuda: scale TC prompt scratch reserve to free VRAM". **IDEA**
  (small-card class, §3).
- **Multi-GPU layer split** — `f6f8c9d77d`, `6f9fa77c72` (auto multi-GPU selection in setup), `0de74118e2`
  (merge; touches `maya.py`/`serve/server.py` glue). **IDEA** (our QFN already does layer split / TP).
- **AMD HIP perf** — `50189ded8f`, `1ad6b50a2b` (HIP prompt WMMA + streaming decode kernels). **IDEA** (9070 XT).
- **Kernel waves (Volta/FP22/half-warp/double-buffer)** — `9b56f65124` (Volta grouped MoE WMMA), `1e64bd7a33`
  (FP22 WMMA + fused hc_mix4 on sm_70), `7dcaf5b3ec` (half-warp Q4_K/Q5_K decode GEMV), `fef797d501`
  (double-buffered batched-token warp-shuffle q4k_gdn_scan), `5b3b70224c` (prefetch IQ2_XXS MoE down experts),
  `e605a63b28` (bit-for-bit q4_sum16 reduction tree). **IDEA**.
- **SYCL / Intel Arc** — `b67db49666`, `41bc9bd0a3`, `85a3347c94`, `e13fcadde7`, `69e7ae7d68`, `5ec04c074c`,
  `0c037b8950`, `c93bc0df01`, `adb7db78db`, `b6f9c5273b`. **N/A** (no Intel Arc).
- **Windows build fixes** — `8701556d94` (nvcc+MSVC portability), `b416f306a0` (MSVC /W4 /WX), `3be6ef1066`,
  `b7db9ffa59`. **IDEA** (Windows class, §3 — license-blocked).
- **MTP drafter migration** — `5a744c1674` (`--mtp` separate drafter file, default draft window 4),
  `0131d207e0` (migrate installs to the updated Q8_0 MTP drafter), `b81696eb98` (default setup to the updated
  Q8_0 MTP drafter), `246597cd58` (pin the revision in download.json). **MARK** — we did the equivalent in 1.3.5
  (the Unsloth Dec 7 MTP graft, CHANGELOG.md:38, `tools/qwen4_graft.py`); §7.
- **GSQ-RCO quants** — `aee1790ea8` (ISTA-DASLab GSQ-RCO quants paired with the Maya n-gram table; touches
  `tools/qwen4/`, `serve/model_pull.py`, `tools/maya_quants.py`). **IDEA/N/A** (qwen4moe quant table; our QFN
  carries GSQ-RCO for Flash-Next already, MODELS.md:43).
- **Misc** — `68d8bba1ab` (GPU embd_input for pictures, N/A/IDEA), `82847f5f86` (x86-64 fibers + shared launcher
  for GPU emulation, N/A), `0533c3ac44` (`[[maybe_unused]]` for nvcc 12.0, N/A), `7228cf8696`/`df0828877c`/
  `864b0540c4`/`07d488cd75`/`197e6a97de` (EMU tests, fast norm, SYCL test builds, ctest serial, parity scope —
  N/A/IDEA).

### intel_src_pass tooling — 3 commits — N/A (no Intel Arc)
`5dee03c560`, `db7cea5eee`, `92aa32bb64` (`tools/intel_src_pass.py` + test): the Intel configure's source-patch
line-number maintenance. N/A (Intel-only tooling).

### CI — 2 commits — IDEA (our CI; Windows class §3)
`6c261c3adb` (split the Windows CUDA build to two architectures per job, 60 min limit), `bc27041364`
(parallelize tests.yml, split qwen4moe CPU and emulated GPU jobs). `.github/workflows/` is main tree, but these
configure qwen4moe's jobs — **IDEA** for our own CI matrix, not a port.

### version / docs — 6 commits — N/A
`5353726f46` (v1.2.9), `78a565993b` (v1.2.8), `26ba581168` (v1.2.7), `cacec86d91` (v1.2.6) release bumps;
`ed98d3cbf9`, `e0b9bfa92f` (docs: multi-GPU split hardware, Qwen4 v1.2.6 speeds / GSQ-RCO / vision notes).

### setup glue for qwen4moe features — (counted above) — IDEA
The commits touching `maya.py` / `serve/server.py` / `serve/model_pull.py` / `tools/qwen4moe_setup.py`
(`0de74118e2`, `6f9fa77c72`, `aee1790ea8`, `0131d207e0`, `b81696eb98`, `c95f81a419`, `5a744c1674`) are glue for
qwen4moe-engine features (multi-GPU split, MTP drafter, GSQ-RCO quants). **IDEA** — the techniques (auto
multi-GPU selection in setup, MTP-drafter migration) inform our `saguaro.py`, but no code crosses the license
boundary and our equivalents already exist (1.3.5 MTP graft; QFN layer split).

**Net: the 71 commits yield no direct main-tree PORT.** This is the survey's key structural finding — since
12-07, upstream's commits have been engine-internal (qwen4moe, license-blocked) or platform-internal (Intel,
N/A); the portable value is in the open PRs (§6).

## 6. Full classification — the 18 new open PRs (#1609–#1655)

One line per PR; "T10" = §4 top 10. The 13 PRs opened earlier on 12-07 (#1584–#1608) keep their 12-07 verdicts
(REPORT-up-maya-1207.md §6) and are not repeated.

- **#1655** (nakedhavoc) Fix SHA-256 for Unsloth Qwen4 UD-Q5_K_XL part 1 — **MARK** (our
  `tools/qwen4/models.json:310` already pins the correct hash `22db74d3…`; §7). Files are qwen4moe paths
  (`tools/qwen4/`) but no port is owed.
- **#1653** (autemetry-james) GLM prefill register-tiled FP32 sparse attention for Pascal — **T10-3** (with
  #1650). `src/kernels/cuda/glm_batch.cu` (MIT); `mla_attn_f32t_kernel` absent from our tree (confirmed).
- **#1652** (router0mail) `tools/hy4/requant_mtp.py` (BF16 MTP → Q3_K/Q8_0) — **T10-10**. `tools/hy4/` (MIT,
  not a qwen4moe path); we carry `mtp_gguf.py`, no `requant_mtp.py` (confirmed).
- **#1651** (dlaszlo) qwen4moe `--drafting auto` same-backend comparison — **IDEA** (license; `src/qwen4moe/`).
  Concept informs QFN's drafting calibration.
- **#1650** (autemetry-james) GLM prefill quantized dense projections through MMQ on Pascal — **T10-3** (with
  #1653). `src/core/glm_prefill.cu` (MIT); `MAYA_GLM_PASCAL_MMQ` absent from our tree (confirmed).
- **#1649** (router0mail) DS4 `--mmap-experts auto` part-copy — **T10-1**. `src/ds4/ds4_prompt_mem.hpp` +
  `ds4_model.cu` (MIT); `copy_part_auto` absent (confirmed).
- **#1648** (Noir-Lime) DS4 1.5x–2.5x multi-request decode lossless bundle (20 commits) — **T10-2**. Main-tree
  MIT; cherry-pick ~8 applicable commits (§4 note 2).
- **#1645** (Noir-Lime) DS4 opt-in approximate speculative verification after FLy — **LATER** (changes answers,
  opt-in; `MAYA_DS4_FLY_WINDOW` absent from our tree). `src/ds4/ds4_fly.hpp` (MIT).
- **#1644** (kenking2536) docs: first `MAYA_Q4_GPU_SCALE` run on a 4090 (128 SMs) — **N/A** (docs, qwen4moe path,
  no 80+-SM card).
- **#1638** (iSevenDays) DS4 fuse two queued warm tails in one prefill pass — **T10-7**. `src/ds4/` (MIT);
  `FUSED_TAILS` absent (confirmed).
- **#1629** (MakajiAI) DS4 RAM store `DS4_STORE_PER_LAYER` — **T10-9** (conditional on ssd-cache). `src/ds4/
  ds4_store.hpp` (MIT); `STORE_PER_LAYER` absent (confirmed).
- **#1628** (MakajiAI) DS4 `--sampler-test` `DS4_SAMPLER_FRESH` — **N/A** (test-only; we do not run
  `--sampler-test`). `src/ds4/ds4_main.cpp` (MIT).
- **#1620** (One-sixth) Ling-3.2-air long-context serving + KV persistence + sm_120 kernels — **IDEA** (18,423
  lines, 17 commits, based on v1.1.87, sm_120/Blackwell-focused; borrow the KV-persistence / prefix-tree /
  multi-session-concurrency approach, do not port). `src/ling/` + `serve/` (MIT) but far too large/risky and
  arch-mismatched.
- **#1615** (vdkcf) DS4 `MAYA_DS4_KV_GROW` — **T10-4**. `src/ds4/` (MIT); `KV_GROW` absent (confirmed).
- **#1613** (router0mail) DS4 `pick_path` spread per prompt-size class — **T10-6**. `src/ds4/ds4_path_policy.hpp`
  (MIT); we carry `PathFlowCalibration` only, no `PathSpreadCalibration` (confirmed).
- **#1611** (TheOfficialAmos) DS4 BF16 GEMV rows (commit 1, bit-identical) + BF16 TC (commit 2, sm_80+) —
  **T10-5** (commit 1 only; commit 2 N/A on T4/P40/HIP). `src/ds4/ds4_gguf.cu` (MIT); bf16 path present.
- **#1610** (TheOfficialAmos) DS4 `DS4_AR_ZC_BLOCKS` grid cap (bit-identical; stacked on #1609) — **T10-8**.
  `src/ds4/ds4_kernels.cu` (MIT); AR path present.
- **#1609** (TheOfficialAmos) DS4 fix `DS4_AR_F16=0` ignored on the chunked prompt path — **T10-8**.
  `src/ds4/ds4_kernels.cu` (MIT); AR path present.

## 7. ALREADY-HAVE ledger (MARK items verified in this survey)

| Upstream item | Our pointer |
|---|---|
| #1655 Qwen4 UD-Q5_K_XL part-1 sha256 `22db74d3…` | `tools/qwen4/models.json:310` (already the corrected hash; upstream's `download.json`/`spec_manifest.json` were wrong, ours is right) |
| MTP drafter migration to the Unsloth Dec 7 re-upload (`5a744c1674`, `0131d207e0`, `b81696eb98`, `246597cd58`) | 1.3.5 MTP graft, CHANGELOG.md:38; `tools/qwen4_graft.py`; the catalog pins the re-upload |
| Wrong-GPU-arch build fix (cf. qwen4moe `123234b6eb`/`c957dc3d5e`/`1fa1fa7542`) | 1.3.5 `strata/core/image_arch.hpp` + build for the build's own arch list, CHANGELOG.md:30; `CMAKE_CUDA_ARCHITECTURES=native`, CHANGELOG.md:106 |
| Small-card VRAM reserve (cf. #1615/#1621/#1622, qwen4moe `3310bb40d9`/`#1589`) | 1.3.6 setup writes 1536 MiB reserve on <= 12 GB cards + engine shrinks a starved reserve, CHANGELOG.md:24; 1.3.5 stage-cache prompt-path room, CHANGELOG.md:64 |
| Low-RAM OOM at start (cf. #1649/#1615/#1629) | 1.3.5 `expert_tier_want` counts the expert tier's auto size, CHANGELOG.md:48 |
| Windows build/setup (cf. CI `6c261c3adb`/`bc27041364`, qwen4moe `8701556d94`/`b416f306a0`) | 1.3.5 engine-probe `lib_dirs` on PATH + NTSTATUS decode, CHANGELOG.md:31; Windows source build, CHANGELOG.md:37; `--update` replaces a running engine, CHANGELOG.md:43 |

## 8. GPU batches for the manager (nothing was run here)

- **RX 9070 XT (gfx1201, HIP):** #1649 DS4 part-copy A/B (the PR was measured on a gfx1201 card — re-measure on
  ours); #1611 commit 1 BF16 GEMV rows (`__ldcs` is a plain load on AMD — confirm no regression); #1613
  pick_path spread; #1615 KV_GROW if DS4 TP is used. DS4 knob re-measures from 12-07 still owed.
- **4x T4 (sm_75):** #1648 bundle cherry-picks (two-batch overlap, 32-row ceiling, borrowed-room prompt,
  per-layer VRAM floor, suffix-lookup reuse, CPU-lane quant parallel) under `--parallel`; #1615 KV_GROW; #1638
  fused warm tails under agent load; #1609/#1610 AR fix + grid cap if DS4 TP with `DS4_AR_F16=0`; #1629 store
  per-layer if `--ssd-cache` is on.
- **P40 (sm_61):** #1653 + #1650 GLM Pascal prefill batch (tiled attention + MMQ dense) — the +40% prompt win,
  gated on a P40 GLM run and the Pascal-only answer change; #1653 needs nvcc 12.4+.
- **Mac M2 Max:** nothing in this survey touches Metal.
- **CPU-only (can run anywhere):** #1649's `copy_part_auto` unit test; #1615's `ds4_kv_grow_sim_test` (5,000
  geometry trials + 20,000 sim steps); #1629's `ds4_store_test`; #1613's `ds4_path_policy_test`; #1645's
  `ds4_fly_test` (if ever taken); the rename-layer `--check` after each port.

## 9. Open questions

1. **Inputs:** the plan's `plans/q1/upstream-1209/*.txt` are not in the worktree; lists were reconstructed from
   git + gh (commit scope `0131599a9..origin/main` = 71; PR scope #1609–#1655 = 18 new). If canonical lists
   exist, re-diff against them.
2. **GLM on P40:** do we actually run GLM-5.3-Flash on a P40 (MODELS.md:36 says supported, #212 measured;
   SPEEDS.md has no row)? #1653/#1650 rank 3 on the answer; if not, they drop to runner-up.
3. **DS4 `--ssd-cache`:** still open from 12-07 (Q3). #1629 ranks on it.
4. **DS4 TP shape on 4x T4:** tensor-parallel or layer split, and how many members? Decides #1609/#1610 (AR
   fix + grid cap, TP 3+) and the #1615/#1648 re-measure shape. (12-07 Q4.)
5. **DS4 pack quant:** do our DS4 packs use the BF16 GEMV path (#1611 commit 1) and mixed-type layers (#1629)?
   Our rows are GSQ-RCO IQ2_XS (4x T4) and UD-IQ1_M (9070 XT in the PRs' tests) — verify.
6. **Hy4 MTP:** do we serve a Hy4 MTP block whose size #1652 would shrink, and would we host the requantized
   file? Decides #1652's value.
7. **License policy:** confirm qwen4moe = IDEA-only (no code), per §2 — this blocks ~55 of the 71 commits.
8. **Carry-overs:** the 12-07 top-10 are all still open upstream with port plans in our tree; confirm none was
   ported-and-forgotten since (the 12-07 ledger §7 covers what it could verify).