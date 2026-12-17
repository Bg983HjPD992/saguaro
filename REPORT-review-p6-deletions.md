# REPORT-review-p6-deletions — the deletions list for Ken (P6 item 5's review page)

Base: `78ceac1f6f` (p6-names-classify, reviewed MERGE-WITH-NITS). One deliverable, one commit:
`DELETIONS-FOR-KEN.md` (`54d5ea2f23`, the plan's "commit DELETIONS-FOR-KEN.md only"), then this report.
Docs/review only: no code changed, no build, no GPU, no engine.

## What changed

One new file, `DELETIONS-FOR-KEN.md` (87 lines), built from p6-names-classify's deliverables —
`REPORT-p6-names-classify.md`, `config/names.csv` (2400 rows) and the two reviewed ledgers in
`tools/names_scan.py` (`DEAD_NAMES`, `BCD_NAMES`) — per PLAN-review-p6-deletions.md:

- **One row per deletion that changes what a user's config or env does** (the 4 BEHAVIOUR-CHANGING-DELETE
  names; the 9 DEAD names are explicitly not rows — "not dead/unused names"), with the plan's five columns:
  name | what it did | default today | what happens after deletion (the value it is pinned to) | who might set
  it (docs, our configs under `configs/` or `tools/`, CHANGELOG mentions).
- **Grouped by engine**: saguaro-glm (the top-level `src/` tree — `SAGUARO_GLM_KDA_GRAPH`,
  `SAGUARO_GLM_CPU_PIN`, `SAGUARO_GLM_MULTI_BOUNDARY`), saguaro-qfn (`engines/qfn/` —
  `SAGUARO_SM75_Q8G_ROWS`).
- **Counts at the top**: 2400 names classified; deleted total 13 (DEAD 9 + BCD 4 — the other classes are
  value-preserving migrations or stay env, not deletions); behaviour-changing 4; pinned to today's default =
  no visible change for a user who never set the name: 4 of 4 (each deletion pins to the compiled default =
  today's unset default), with the one exception flagged — the live GLM profile sets KDA_GRAPH=0 today
  (DIVERGENCE §15), so the compiled-default pin flips it ON unless the deletion pins 0.
- **The "unused" claims checked with git grep** (the plan's requirement), all re-verified on this tree: the
  4 read sites are the only reads (site for site against the CSV); no repo config sets any of the 4 (the
  `configs/*.json` env blocks carry only the 13 HY4/IK2 KEEP-SETTING names); nothing under `tools/`, `bench/`,
  `serve/` or `saguaro.py` sets any of the 4 — the one setter found is `tests/glm_pack_graph_test.cpp:13,15`
  (setenv within one process, KDA_GRAPH), flagged in the row and in the follow-ups; the DEAD 9 re-grepped name
  by name, all nine confirmed read-nowhere — nothing to flag as "actually read"; the p6 REPORT's claims all
  hold. The verification section carries the results.
- **Follow-ups the deletions carry** (listed at the foot so Ken sees them with the rows): the two
  `config/env_reads_allow.txt` pairs and the regenerated `serve/env_switches.py` for KDA_GRAPH/CPU_PIN; the
  env-helper blind spot (MULTI_BOUNDARY/Q8G_ROWS are invisible to `check_env_ban`'s and
  `gen_env_switch_table`'s shapes, so nothing to remove there); the stale NEUTRAL entry in
  `tools/test_repeatable_switches.py:657` (`test_neutral_has_nothing_stale` fails once the read goes);
  `tests/glm_pack_graph_test.cpp`'s setenv mechanism breaking with the KDA_GRAPH read; and the doc rows to
  drop (SETTINGS.md's four, FEATURES.md:463, GLM-KDA-GRAPHS.md, the SETUP.md:384 + saguaro.py:15450 `--env`
  examples).

Flags surfaced for Ken's review (in the rows, not just here): CPU_PIN's auto behaviour is live — deleting the
read removes the `=1`/`=0` escape hatch in both directions, so it is not a pure near-miss (the p6 REPORT's
note, carried); DROP_CACHE_ON_EXIT's deletion must fix the stale hint (`expert_source.cpp:171`) and its
test's substring check (`file_expert_source_test.cpp:596`) with it; SAGUARO_OFFLINE's two writes
(`offline.py:60`, `qfn_engine.py:4584`) are the deletion's other half and may signal tools outside the tree.

## Files

- `DELETIONS-FOR-KEN.md` (new, committed `54d5ea2f23`) — the deliverable; the plan's "commit only".
- `REPORT-review-p6-deletions.md` (this file) — force-added past the shared `info/exclude` (line 1635 names
  it), the house way (the p6 REPORT did the same).

Nothing else touched; no code, no config, no test file edited.

## Tests run and their results

The plan names no test modules (docs/review only — no code changed, nothing to build or run). What ran, in
place of tests:

- `git grep` verification sweeps (the plan's "check each 'unused' claim with git grep"): the 4 BCD names over
  the whole tree and per directory (`configs/`, `tools/`, `bench/`, `tests/`, `serve/`, `docs/`, CHANGELOG);
  the 9 DEAD names name by name over the whole tree; the read sites re-read at the cited lines. Results: as
  recorded in DELETIONS-FOR-KEN.md's verification section — all p6 claims confirmed, one setter found
  (`tests/glm_pack_graph_test.cpp`, KDA_GRAPH), flagged.
- Line cites in the new doc checked against `git grep -n` (SETTINGS.md, FEATURES.md, TUNING.md, DIVERGENCE.md,
  CHANGELOG.md, env_reads_allow.txt, env_switches.py, test files) before committing; two cite fixes made
  (FEATURES.md "Dropped settings" :348-349, TUNING.md :210-211).

No test module was run because none is named and no code changed; no GPU work of any kind (no CUDA/HIP
binaries, no engine, no `nvidia-smi`) — there is nothing here with a GPU component.

## GPU tests left to the manager

None. The deliverable is a Markdown page built from source analysis; no code, config or build was touched.

## Open questions

1. **KDA_GRAPH's pin on deletion**: pin to 0 (keeps the live profile's behaviour, graphs stay off) or to the
   compiled default (graphs come ON on NVIDIA, matching the upstream default)? The doc flags both; the choice
   is Ken's.
2. **SAGUARO_OFFLINE's writes**: they may be a signal to tools outside this tree ("the third tells tools that
   ask that they are offline", `offline.py:45-46`'s comment) — the tree cannot rule external consumers out.
   Keep the write as a marker, or delete it with the name?
3. **The counts' "deleted total" reading**: this doc reads it as the classification's delete classes (DEAD 9 +
   BCD 4 = 13). If Ken meant a wider set (e.g. counting the TUNING→`tuning/*.toml` migration's env-read
   removals too), the counts row is the one to adjust — the rows themselves (the 4 behaviour-changing names)
   are the same under any reading.
4. **`ref/` is absent from this worktree** (the plan said "and ./ref/ if present" — it is not present; the
   p6 REPORT's `ref/PLAN-migration.md`, `ref/live-stack-notes.md` and `ref/PERF-LEDGER.md` cites are not
   readable here). The tree's own `docs/DIVERGENCE.md`, `docs/SETTINGS.md` and source comments stand in for
   every claim; where a live-config fact is cited (KDA_GRAPH=0), the cite is DIVERGENCE §15 and the live
   configs under `/opt/llm/saguaro/configs` were not read (outside the worktree, as in the p6 job).

## Rules checked

No GPU, no engine, no `nvidia-smi`; worktree containment (no path outside the repo read, listed or written —
`/opt/llm/saguaro/configs` not read, disclosed above); relative paths only; `scratch/` available and not
needed (no temp files written); named-path commits (the report force-added past the shared exclude, the house
way), no `git add -A`; no `git stash`; no sub-agents; no questions asked (the plan's judgement calls — the
counts reading, the pin question — are recorded as open questions above rather than blocked on); no
attribution lines; `serve/qfn_engine.py` not edited (read only, to confirm the SAGUARO_OFFLINE write); no
behaviour change (one new Markdown file); the plan names no test modules, so none ran.