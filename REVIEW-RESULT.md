# REVIEW-RESULT-up-maya-1209 — review of `git diff 39e2655b4f3203054c50a5efaefec470f6b6af8c..HEAD`

VERDICT: **MERGE-WITH-NITS**

The diff is a single commit (`4a6abef91c`) adding one file, `REPORT-up-maya-1209.md` (+337 lines). No code, no
build, no GPU run — a REPORT-ONLY survey, exactly as PLAN-up-maya-1209.md scopes it. The report is unusually
well-evidenced: I re-verified its structural claims against the repo and its headline numbers against the live
PRs (`gh`, the house way the plan sanctions), and every figure I checked was accurate. One factual error in a
scope statistic (M1) and two citation nits (N1, N2); none affects a classification, a ranking, or a verdict.
The feature-OFF / locks / threads / stdout / generated-file checks are vacuous (no code in the diff;
`serve/qfn_engine.py` untouched). The plan names no test module, so none was run and none is owed.

## Findings

### M1 (LOW-MED, factual error in a scope statistic) — REPORT-up-maya-1209.md:37-38

The report states: "71 commits have landed since, of which **15** are dated 12-08/12-09 (the literal 'since
12-07' set) and **56** are dated 12-07 afternoon UTC". The actual split is **23** and **48**:

- `git log --format='%ci' 0131599a9..origin/main` → 48 commits dated 2026-12-07, 13 dated 2026-12-08, 10 dated
  2026-12-09 (author dates `%ai` give the same 48/13/10).
- The coder's own working data agrees: `scratch/mw00_project-maya.commits.txt` has 23 lines dated 12-08/12-09
  and 48 dated 12-07.
- All 48 of the 12-07 commits fall in 12:00–23:59 UTC (hour histogram: 12h×4, 13h×4, 14h×7, 15h×2, 16h×6, 17h×1,
  18h×2, 19h×3, 20h×3, 21h×1, 22h×5, 23h×10), i.e. after the previous survey's fetch of `0131599a9`
  (2026-12-07 09:00:18 +0000, verified) — so the *qualitative* claim ("after the previous survey's fetch, so
  none was classified there") is correct, and the total (71) is correct. Only the 15/56 split is wrong.

No classification, ranking, or verdict depends on the split (all 71 are classified regardless of date). Fix:
correct 15→23 and 56→48 in §1. Not merge-blocking; flagged because it is a wrong number in a committed document
and it contradicts the coder's own scratch data.

### N1 (NIT, citation not verifiable in-repo) — REPORT-up-maya-1209.md:26, 44-48

"their port plans exist in our tree (`PLAN-port-ds4-layer-yield`, `PLAN-port-ling-topk`, `PLAN-port-hy4-lend`,
`PLAN-port-glm-hc3-deadlock`, `PLAN-port-maya-960/630/1045/1166`, `PLAN-port-ds4-decode-graphs`,
`PLAN-port-maya-941-metal`)". No `PLAN-port-*` file is committed on **any** ref of this repo:
`git log --all --diff-filter=A -- 'PLAN-port-*'` is empty (the same pathspec form finds `REPORT-port-card-batch.md`,
so the search is sound), and the house pattern keeps PLANs uncommitted (sibling port commits say "the PLAN stays
uncommitted"). The *substance* holds via branches: all ten named workstreams exist as `saguaro/q1-port-*` branches
(`ds4-layer-yield`, `ling-topk`, `hy4-lend`, `glm-hc3-deadlock`, `maya-960`, `maya-630`, `maya-1045`, `maya-1166`,
`ds4-decode-graphs`, `maya-941-metal` — all confirmed present among the 39 `saguaro/q1-port-*` branches), so
"none is displaced" stands. The citation should point at the branches, not at PLAN files "in our tree".

### N2 (NIT, citation paths omit directory prefixes) — REPORT-up-maya-1209.md:24, 92, 126, 148, 220, 300, 326

- "MODELS.md:36" / "MODELS.md:43" → the file is `docs/MODELS.md`. Line numbers verified correct: `:36` is the
  GLM-5.3-Flash row carrying "measured with two P40s ([#212])"; `:43` is the Qwen3.8-Flash-Next row carrying
  GSQ-RCO.
- "strata/core/image_arch.hpp" → `engines/qfn/include/strata/core/image_arch.hpp`. The CHANGELOG uses the same
  short include-path form, so this follows house convention; noted only for completeness.

### Observation (not a finding) — REPORT-up-maya-1209.md:50-52

§1's host-CPU claim ("re-verified on this host: `/proc/cpuinfo` shows `avx`, not `avx2`/`avx512f`; 40 cores") was
not independently re-read here — `/proc/cpuinfo` is an out-of-worktree path under this run's rules. It is
disclosed, is a host-capability check rather than external data, and is load-bearing only for the #1642 AVX2
N/A verdict. No action.

## Verified clean (re-checked at file:line / against the live PRs)

- **Diff shape:** single commit `4a6abef91c`, one file `REPORT-up-maya-1209.md` (+337), named-path, tree clean
  after; no attribution trailers (`git log -1 --format=%B | grep -iE 'co-authored|claude|assisted'` empty).
- **Generated-file rule:** `serve/qfn_engine.py` untouched (diff is the report only); the rule is not engaged.
- **Commit scope:** `0131599a9..origin/main` = 71 commits (verified `git rev-list --count`); `origin/main` =
  `07d488cd75` (the report's §5 misc list names it); `0131599a9` dated 2026-12-07 09:00:18 UTC (verified).
- **PR scope:** 31 open PRs since 12-07; 13 carry-overs `#1584–#1608` (counted in `scratch/...prs.txt`), 18 new
  `#1609–#1655` (counted); the 12-07 survey classifies the carry-overs (25 mentions of `#158x–#160x` in
  `scratch/REPORT-up-maya-1207.md`).
- **Carry-overs still OPEN:** all ten 12-07 top-10 (`#1390, #1521, #1432, #1545, #960, #630, #1045, #1166, #1590,
  #941`) verified OPEN via `gh pr view` — matches the report's claim and the 12-07 top-10 list exactly.
- **Headline numbers (all verified against the live PR bodies):**
  - #1649 OPEN, +48/−5 lines; "+100 tok first-token 3.90→1.96 s", "prompt 2K 227→359 tok/s", "decode essays
    26.3→31.5 tok/s", R9700 gfx1201 / UD-IQ1_M; `copy_part_auto()` unit-tested next to `copy_all_auto`; "same
    expert bytes … RAM copy instead of the file" — all match REPORT:124, 137-140.
  - #1648 OPEN, 20 commits — matches REPORT:125, 141-147.
  - #1615 output +8.0%, ttft_median −14.6%, ttft_p90 −36.6%, decode +3.1%; default-OFF 3,866/3,866 row hashes
    bit-identical; `ds4_kv_grow_sim_test` — matches REPORT:127, 154-156, 317.
  - #1653 7/10 greedy identical, KL 7.3e-7 median, 8K +23% alone; with #1650 2K 125→151 / 8K 187→262; needs
    nvcc 12.4+ for `__maxnreg__(255)` — matches REPORT:126, 148-153.
  - #1650 8K +10.7% alone, 8/10 identical — matches REPORT:126.
  - #1611 commit 1 bit-identical (512/512 logits, 248/248 multi-check), +9.8% tp2 8-conversation, dense GEMV
    GPU time −27% at 8 columns — matches REPORT:128, 157-159.
  - #1613 337-371-token turn 6.37→3.08 s — matches REPORT:129.
  - #1638 4-tail 12.6/21.3 s → 9.2/9.6 s, opt-in `MAYA_DS4_FUSED_TAILS=1`, batched GEMM changes FP results/tokens
    — matches REPORT:130, 162-163.
- **Symbol presence/absence (grep over src/ include/ serve/ tools/ engines/):** `copy_part_auto` absent,
  `copy_all_auto` present (`src/ds4/ds4_prompt_mem.hpp`, `ds4_model.cu`), `mla_attn_f32t_kernel` absent,
  `MAYA_GLM_PASCAL_MMQ` absent, `PathSpreadCalibration` absent / `PathFlowCalibration` present, `MAYA_DS4_KV_GROW`
  absent, `FUSED_TAILS` absent, `STORE_PER_LAYER` absent, `MAYA_DS4_FLY_WINDOW` absent, `tools/hy4/requant_mtp.py`
  absent / `mtp_gguf.py` present, 18 `bf16` refs in `src/ds4/ds4_gguf.cu` — every one matches the report's
  §6/§7 "confirmed" claims.
- **ALREADY-HAVE ledger:** `tools/qwen4/models.json:310` pins `22db74d3…` (verified, exact line); CHANGELOG.md
  line refs 24/30/31/37/38/43/48/64/106 all resolve to the cited fixes; `docs/SPEEDS.md` has no P40 GLM row (the
  P40 rows' GLM cells are empty) — matches REPORT:126, 148-149, 298-303.
- **Plan deviations disclosed correctly:** `plans/` does not exist in the worktree and `ref/` holds only
  glm.py/ling.py/load.py/upstream-llama.cpp (verified) — the report's §1 reconstruction-from-git+gh disclosure
  and open question Q1 are accurate.
- **No secrets, no out-of-repo paths as instructions:** the report contains no `/data/`, `/tmp/`, `/opt/` paths
  and no key/token/secret material (the only `/proc/cpuinfo` mention is the disclosed method note above; the
  sha256 strings are public model-file checksums).
- **scratch/ hygiene:** `scratch/` is gitignored (`.gitignore:22`); the working files the report names
  (`mw00_project-maya.commits.txt` 71 lines, `mw00_project-maya.prs.txt` 31 lines, `commit-files.txt` 71 entries,
  `REPORT-up-maya-1207.md`) are present and untracked, as the report states.

## Tests / GPU

The plan names no test module (REPORT ONLY, "No builds, no GPU runs"), so none was run here and none is owed.
Nothing was run on any card; no engine, no `nvidia-smi`. The report's §8 GPU batches for the manager (RX 9070 XT
gfx1201, 4x T4 sm_75, P40 sm_61, Mac M2, plus the CPU-only test list) stand as written and are the manager's to
run.

## Reviewer run boundaries

Read-only in-worktree; relative paths only; no `cd`/`cd ..`, no `git stash`, no `pkill -f`/`pgrep -f`, no
sub-agents; no GPU/engine/`nvidia-smi`; network reads limited to `gh pr view` (the house way the plan sanctions
for PR facts); this file is the only thing written. No code edited, nothing else committed.