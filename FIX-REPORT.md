# FIX-REPORT-up-maya-1207 — response to REVIEW-RESULT.md (verdict FIX-FIRST)

Scope: `REVIEW-RESULT.md` against `REPORT-up-maya-1207.md` (the up-maya-1207 intake survey, commit `0b342dd8e`).
One HIGH (H1) and six nits (N1-N6) were found. **All seven are fixed**; each fix is its own commit on top of
`65a15b912` (the review commit). Documentation-only: no code, no builds, no GPU runs — the plan named no test
module ("No builds, no GPU runs", PLAN:6), so none was run and none was owed. GPU batches for the manager are
listed at the end.

| Finding | Fix | Commit |
|---|---|---|
| **H1** — top-10 slot 5 (#1231 GLM DSA indexer fused) is ALREADY-HAVE, not a PORT carry-over | Discharged per the review's recipe. Verified first: `5ad020ece` (2026-11-29) is an ancestor of the base `aad6b12c5`, of `51805f779` (Merge u90) and of HEAD; absent from `scratch/maya-prs-full.txt`, `scratch/prs-new.txt`, `scratch/prs-old.txt`; in-tree at `src/kernels/cuda/glm_dsa_indexer.cuh` (42,857 B), `gf::dsa_indexer` `src/kernels/cuda/glm_fast.cu:6385` (per-device sm_80+ check, `SAGUARO_GLM_DSA_INDEXER` default-ON at :6388-6390), callers `src/core/glm_fast_path.cu:7804`, `src/core/glm_window.cu:530`, decl `include/maya/kernels/glm_fast.hpp:196-197`, CHANGELOG.md:1484-1487. Changes: (a) a #1231 ledger row added to §7 with all those pointers; (b) §0 summary corrected — "Five 11-24 carry-overs keep their slots (#1231, …)" → five carry-overs hold slots counting #960's promotion, #1231 discharged, and "The top five are all new since 11-24" reworded to "Five items new since 11-24 make the top ten" (the old phrasing was also loose: #1590, one of the five named, sits at slot 9); (c) §3 table slot 5 replaced with **#960** (GLM DEMOTE/ADMIT=all — re-verified open at `scratch/maya-prs-full.txt:182` and unported: no `GLM_DEMOTE` in src/ or include/); (d) note 5 rewritten to record the discharge and the optional sm_75-retarget note (new kernel work, LATER, not a port of #1231 — the review's optional item, recorded); (e) note 6 and the runner-up list updated (#960 promoted out of runner-up; #1231 removed); (f) §4 delta rewritten: #1231 discharged as ALREADY-HAVE, #960 promoted, the other four carry-overs (#630/#1045/#1166/#941) untouched — the review verified them sound and I did not over-correct; (g) §8's 4x T4 batch line now reads "#630/#960 GLM batch". | `b5f3bf57f` |
| **N1** — §7 ledger's QFN router-residency row cited `src/program/generate.cpp` | Both citations now name `engines/qfn/src/program/generate.cpp:1396-1397,10722` (verified: SAGUARO_ROUTE_PRIOR/ROUTE_RESIDENT at :1396-1397, ROUTE_RESIDENT_MTP at :10722; absent from `src/program/generate.cpp`, which is GLM's). The §6 #1608 line's bare "generate.cpp" disambiguated the same way. The pins at `tools/test_repeatable_switches.py:65-67` re-verified. The other three `src/program/generate.cpp` refs in the report (GLM suffix drafter, snapshot-position code :2350, picture-checkpoint img hash) are GLM's and were left alone. | `32692f2a5` |
| **N2** — hash typo `2d9c3e5d4` | Corrected to `2d9c3e5d8` (verified: "v1.1.94", 2026-12-03). The claim ("version bumps and friends") still fits. | `5b70226a4` |
| **N3** — `f804d8d1f` cited as a "Windows host pass" example under ds4 N/A | Example removed (verified: `f804d8d1f` is "qwen4moe: the new tensor-core HC, QSA and GDN prompt paths run on NVIDIA cards only", touching only `src/qwen4moe/gpu/q4g_backend.cu`; no Windows-host-pass commit exists in the ds4 group). The mis-citation is disclosed inline so a re-reader of an older copy is not confused; the N/A verdict is unaffected. | `5b70226a4` |
| **N4** — §6 coverage 157/158: #985 cited nowhere | #985 added to the §6 DS4 list (verified in `scratch/prs-new.txt:146`: olobarius, branch `ds4-ablated-slots`, "DeepSeek: abliterated conversations kept as slots and shared starts too, taken back only with the same projection", updated 11-25). Graded **LATER** (cf. #1277 conversation slots — the same shape, graded LATER in §6's Hy4 group); the review gave no grade and this is the closest in-report precedent. The DS4 list now matches its (62) header; the 14 group headers still sum to 158 (62+18+16+5+5+3+5+1+6+4+2+1+13+17). | `7baebde77` |
| **N5** — §2 named the license-blocked area "`engines/qwen4moe`"; RDNA set mis-descriptor | §2 now names the engine **qwen4moe** and gives the real paths (`src/qwen4moe/`, with `docs/qwen4moe/` and `tests/qwen4moe/`), disclosing that the `engines/qwen4moe` path never existed (verified: `engines/` holds only `qfn` here; zero commits ever touched `engines/qwen4moe` on origin/main; `src/qwen4moe` commits verified). The license citation itself (`docs/qwen4moe/LICENSE`, `4aee8fed7`) was correct and stays. The "no code is ported" verdict reworded to "No code from the qwen4moe engine". Related slip fixed: in the ik2 LATER RDNA set, `bc4ddbfeb` (verified: "ik2_rdna_pf_test — the dense products' read rate (IK2_RP_DENSE)") is no longer lumped into "all 'the generic rows to the bit'"; it is described as the read-rate test it is. | `fad8fe7c5` |
| **N6** — #1474 port recommendation never noted upstream merged it in-range | Clarifier added in all three citing spots (§3 note 4, §3 runner-up, §5 glm PORT): upstream merged #1474 on 2026-12-03 inside `aad6b12c5..origin/main` (verified: `ee43d2617` "Merge #1474: GLM role tokens at generation boundaries", `99285227e` "GLM role-token stop (#1474) as an opt-in: MAYA_GLM_ROLE_STOP=1", `c85e8ae19`), so the port source is the merged commits, not an open-PR diff, and the PR reads closed. The recommendation's substance re-verified and stands: `154826` absent tree-wide, `154828` only at `src/program/generate.cpp:2350` (`kAsstTok`, snapshot-position code). | `f39bb5dcd` |

## Not fixed / not owed

- **Observations O1-O5** — no action owed per the review; nothing changed for them.
- **The review's optional item** (sm_75 retarget of the fused indexer as a NEW LATER item) — recorded, but as
  one sentence in note 5 rather than a new graded table row: it is new kernel work needing its own measurement
  plan, and inventing a full grading (effort/risk/exactness) here would be unsound without that plan. The
  report states it is LATER, not a top-10 port.
- **No over-correction of the other carry-overs**: #630/#1045/#1166/#941 were verified sound by the review and
  were left exactly as graded; their §6/§7 rows are untouched.

## Tests

- The plan (`PLAN-up-maya-1207.md:6`) names no test module — "REPORT ONLY … No builds, no GPU runs" — and the
  diff under fix is documentation-only (`REPORT-up-maya-1207.md` + this file), so **no test module was run and
  none was owed**. Verification was CPU-only git/grep reads inside the worktree (ancestry checks, file:line
  greps, hash resolutions, scratch-list greps), all facts re-verified before each edit rather than taken on
  trust from the review.

## GPU tests left to the manager (none run here)

Nothing in this fix requires new GPU work; the corrected §8 batches stand as the hand-off:

- **4x T4 (sm_75):** DS4 LAYER_YIELD A/B under `--parallel 3` (#1390); DS4 graphs bit-identical + speed (#1590); DS4 exact-knob cluster batch; DS4 store size classes if ssd-cache is on (#1045); HY4_LEND A/B (#1432); GLM hc3 deadlock stress with DFlash2 ON + **#630/#960 GLM batch** (#1231 removed — its fused indexer is inert on sm_75 as ported); #1166 lookup drafts; MM3 32K pipelined-vs-not (#1414); Ling top-k same-tokens + speed (#1521).
- **RX 9070 XT (gfx1201, HIP):** DS4 knob cluster re-measure; IK2 RDNA drafter Q8_0 kernels if the drafter pack is Q8_0 (Q9); DS4 vision staging (#1400); #1580 retiming fixes.
- **P40 (sm_61):** none owed.
- **Mac M2 Max:** #941 prefix-state batch (KL checks + cancel-mid-read reuse test).
- **CPU-only (anywhere):** #1521's 10,800-case host equivalence; #1474's GPU-free stop tests (now from the merged commits `99285227e` et al.); #1045's store layout tests; the rename-layer `--check` after each port.

## Execution disclosure

Ran unattended, inside the worktree, relative paths only: git reads (merge-base/log/show/check-ignore),
grep/sed/read of in-tree and scratch files. No GPU, no builds, no engine, no nvidia-smi, no sub-agents, no
`cd`, no `git stash`, no `pkill`/`pgrep`, no paths outside the worktree, nothing written outside it (this
report is the only new file). FIX-REPORT.md is named by the shared `info/exclude` (verified with
`git check-ignore --no-index`), so it was added with `-f` — the house way the plan itself names for the
report. Six commits to `REPORT-up-maya-1207.md` (H1; N1; N2+N3 in one, both single-line citation fixes; N4;
N5; N6), each naming only that file, plus this report's own commit; no attribution lines.