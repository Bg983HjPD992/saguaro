# REVIEW-RESULT — review of 78ceac1f6f..HEAD (review-p6-deletions) against PLAN/REPORT-review-p6-deletions.md

MERGE

Reviewed `git diff 78ceac1f6f2b5425cbfb91c9f1674d4f42a69bb6..HEAD`: two commits, two new Markdown files only —
`DELETIONS-FOR-KEN.md` (87 lines, `54d5ea2f23`, the deliverable) and `REPORT-review-p6-deletions.md` (102 lines,
`8bcca0268a`, the report). No product code, no config, no test, no generated file in the diff, so feature-OFF
behaviour is byte-identical by construction, no locks/threads/stdout surfaces, and `serve/qfn_engine.py` is
untouched. Read-only review; the only file written is this one.

## Plan conformance

The PLAN (PLAN-review-p6-deletions.md) is one paragraph with no numbered items; it names no PLAN-UPDATE or RCA
as binding. Its requirements, each verified against the tree:

| # | PLAN requirement | status | evidence |
|---|---|---|---|
| 1 | Read p6-names-classify's REPORT and classification table | done | the deliverable's sources (DELETIONS-FOR-KEN.md:3-4) are `REPORT-p6-names-classify.md`, `config/names.csv` and the `tools/names_scan.py` ledgers — all present and read; the CSV's 4 BCD rows (`config/names.csv:760,835,891,2229`) and the `DEAD_NAMES`/`BCD_NAMES` ledgers (`tools/names_scan.py:901,927`) match the doc's rows and counts |
| 2 | Write DELETIONS-FOR-KEN.md | done (54d5ea2f23) | the file exists, 87 lines, the commit carries that one file only |
| 3 | One row per deletion that changes what a user's config or env does (not dead/unused names) | done | exactly the 4 BEHAVIOUR-CHANGING-DELETE names have rows (DELETIONS-FOR-KEN.md:23-25 saguaro-glm, :31 saguaro-qfn); the 9 DEAD names are explicitly not rows (:33-49, listed separately with their deletion flags) — matches the CSV's class counts (recounted: TUNING 2076, DEBUG 273, KEEP-SETTING 38, DEAD 9, BCD 4, 2400 rows) |
| 4 | Columns: name / what it did / default today / after deletion (the pinned value) / who might set it (docs, repo configs/, tools/, CHANGELOG) | done | header at :21-22 and :29-30 carries all five; the "who might set it" cells cite docs, `configs/`, `tools/`, `serve/`, CHANGELOG and the one test setter, each cite spot-checked (see below) |
| 5 | Group by engine | done | `:19` saguaro-glm (the top-level `src/` tree — `CMakeLists.txt:989` target `maya` → output `saguaro-glm`, verified), `:27` saguaro-qfn (`engines/qfn/`) |
| 6 | Counts at the top: deleted total, behaviour-changing, pinned to today's default = no visible change | done | `:9-17` — deleted total 13 (DEAD 9 + BCD 4; the reading is disclosed as the REPORT's open question 3 and the rows are identical under any reading), behaviour-changing 4, pinned 4 of 4 with the KDA_GRAPH live-config exception flagged (`:16`) |
| 7 | Check each "unused" claim with git grep; flag any actually read somewhere | done | re-verified independently on this tree — see the verification section below; every claim held, nothing "unused" is actually read, the one real setter (`tests/glm_pack_graph_test.cpp:13,15`) is flagged at `:23` and in follow-up 4 (`:83-84`) |
| 8 | Commit DELETIONS-FOR-KEN.md only | done (54d5ea2f23) | `git show --stat 54d5ea2f23` = that one file; the second commit is the plan-mandated report (house pattern, as p6) |

No required item is missing or deferred; no test was changed or weakened (the diff touches no test).

## Verification this review re-ran (the plan's git-grep requirement, independently)

- **The 4 read sites are the only reads** — confirmed: `SAGUARO_GLM_KDA_GRAPH` at `src/core/glm_fast_path.cu:8642`
  (inside `kda_graph_wanted()`, read at every call per the `:8640` comment); `SAGUARO_GLM_CPU_PIN` at
  `src/core/glm_fast_path.cu:4159` (`=0` early-out), `:4183` (`=1` force past the `rest<4` guard — the guard at
  `:4184` is `P.rest.size() < 4 && !(pin1 ... != 0)`, so the doc's description is exact), `:4384` (split's
  per-part `env ? atoi != 0 : numa_nodes >= 2`, verified at `:4385`); `SAGUARO_GLM_MULTI_BOUNDARY` at
  `src/program/generate.cpp:3267` (`env_num(..., 32)` — default 32 confirmed); `SAGUARO_SM75_Q8G_ROWS` at
  `engines/qfn/src/kernels/cuda/native_mmvq.cu:3061` (`q8g_env_int(..., 2)` — default 2 confirmed, the 1/2/4
  clamp and the 5-8-column cap at `:3063-3064`, the `g_q8g_rows` override at `:3062` as the doc describes).
  The remaining occurrences are comments or the different name `SAGUARO_GLM_CPU_PIN_1S` (`:4548`) — the doc
  flags that distinction (`DELETIONS-FOR-KEN.md:24`). CSV where_read matches site for site.
- **No repo config sets any of the 4** — the three `configs/*.json` carry exactly 13 distinct `SAGUARO_*` names,
  all `SAGUARO_HY4_*`/`SAGUARO_IK2_*`, all KEEP-SETTING in the CSV (checked name by name).
- **Nothing under `tools/`, `bench/`, `serve/`, `saguaro.py` sets any of the 4** — the whole-tree grep's only
  hits there are the name lists (`tools/test_settings_doc.py:53,56`), the NEUTRAL data
  (`tools/test_repeatable_switches.py:657`), the generated `serve/env_switches.py:592,655`, the allowlist
  `config/env_reads_allow.txt:1044,1061`, the help text `saguaro.py:15450` and the ledger
  `tools/names_scan.py:928-934` — all as the doc's verification section (`:60-64`) states. MULTI_BOUNDARY and
  Q8G_ROWS appear in neither the allowlist nor `env_switches.py`, confirming follow-up 2's helper-blind-spot
  claim.
- **The DEAD 9 re-grepped name by name** — all nine appear only in docs, the ledger tool and the review files;
  `SAGUARO_DROP_CACHE_ON_EXIT` only in the stale hint (`engines/qfn/src/core/expert_source.cpp:171`, verified)
  and its test's substring check (`engines/qfn/tests/core/file_expert_source_test.cpp:596`, verified);
  `SAGUARO_OFFLINE` only in its two writes (`engines/qfn/strata_control/offline.py:60`, the `OFFLINE_ENV` entry,
  and `serve/qfn_engine.py:4584`, both verified, with the `offline.py:45-46` comment the doc quotes). None is
  read anywhere — nothing to flag as "actually read"; the p6 claims hold.
- **The test setter** — `tests/glm_pack_graph_test.cpp:13,15` (`_putenv_s`/`setenv` of KDA_GRAPH) verified; the
  doc's flag that deleting the read breaks the test's mechanism is correct.
- **Doc/CHANGELOG cites spot-checked** — `docs/SETTINGS.md:81` (CPU_PIN row), `:85` (KDA_GRAPH row, the
  on-NVIDIA/off-AMD default the doc quotes), `:143` (MULTI_BOUNDARY default 32), `:144` (`_READ` row), `:159`
  ("Composes with `SAGUARO_GLM_MULTI_BOUNDARY`"), `:2488` (Q8G_ROWS "(2)"), the DEAD rows `:2430,2451,2453,
  2461-2466`; `docs/DIVERGENCE.md:119` (KDA_GRAPH=0), `:125` (7.1 vs 16.7), `:129` (MULTI_BOUNDARY=8 FAIL),
  `:632` (Q8G_ROWS=4 no-ship); `docs/FEATURES.md:463,348-349,346,341-343,276,235`; `docs/TUNING.md:210-213`;
  `CHANGELOG.md:432` (the `CPU_PIN_1S` distinction), `:1704,2160` (KDA_GRAPH), `:1913,2054` (CPU_PIN);
  `docs/SETUP.md:384`, `docs/GLM-KDA-GRAPHS.md:3`, `CMakeLists.txt:989`. All land where the doc says.
- **No secrets** — the two files carry env names and behavioural descriptions only, no values or keys. The
  `/opt/llm/saguaro/configs` mention is a text cite with the not-read disclosure (`DELETIONS-FOR-KEN.md:5-7`,
  REPORT open question 4); `ref/` and `plans/arch-next/SPEC-saguaro.md` are absent from this worktree, as the
  REPORT discloses.

## Findings

No blocking findings, no correctness errors found: every claim I re-checked landed. Observations, no action
required:

1. `DELETIONS-FOR-KEN.md:14` reads "deleted total" as the classification's delete classes (13 = DEAD 9 + BCD 4).
   The plan's wording is ambiguous; the REPORT's open question 3 discloses the reading and notes the rows are the
   same under any wider reading. Acceptable as written — Ken sees the counts and the caveat.
2. `DELETIONS-FOR-KEN.md:51` dates the verification to "HEAD `78ceac1f6f`" (the base) — accurate, and this
   review's independent re-run on the tip confirms it still holds.
3. The REPORT's four open questions (the KDA_GRAPH pin, SAGUARO_OFFLINE's writes, the counts reading, `ref/`
   absent) are judgement calls for Ken, correctly recorded rather than decided — no plan item was deferred.

## Tests

The plan names no test modules (docs/review only — no code changed, nothing to build or run), so none ran; the
plan's own verification requirement is the git-grep sweeps, which this review re-ran independently (above) —
all confirmed. No test changed or weakened.

## GPU tests left to the manager

None — the diff is two Markdown files; no code, build or GPU component.

Rules checked: none touched (docs-only diff — no product code, no behaviour; `plans/arch-next/SPEC-saguaro.md`
absent from this worktree, so no rule ids to cite). Process rules honoured: read-only review, REVIEW-RESULT.md
the only file written, relative paths only, no path outside the worktree read/listed/written, no GPU, no engine,
no `nvidia-smi`, no sub-agents, no questions asked, no stash, named-path commit (`git add REVIEW-RESULT.md`,
never `git add -A`), no attribution lines. `tools/review_lint.py` run on this file: OK.