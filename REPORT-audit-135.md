# REPORT-audit-135 - read-only audit of the Saguaro 1.3.5 integration branch

Per PLAN-audit-135.md. Five checks run against the integrated tree; one documentation gap found and fixed (item 3), the other four clean. No GPU run, no engine build or run, no nvidia-smi, no CUDA/HIP test binary; nothing outside the worktree read, listed or written. CPU-only analysis (git/grep plus scratch scripts under scratch/audit135/).

## Base and branch topology (decision disclosed)

The plan names "Base: saguaro/q1-int-135 (the 1.3.5 integration branch)". That ref is `ec20e9978` ("Merge Saguaro 1.3.4 back into dev") - the family root and **pre-integration**: at `ec20e9978` none of the integration's switches exist (SAGUARO_KV_RESIDENT_ELASTIC, SAGUARO_BURST_EDIT, SAGUARO_SLOT_TAKEOVER, SAGUARO_SOLO_IN_PLACE all absent) and the CHANGELOG's 1.3.5 section carries only the Windows line. Every audit item concerns the **integrated** tree, which lives on the `q1-int-135*` family in git history:

| ref | tip | round |
|---|---|---|
| saguaro/q1-int-135  | ec20e9978 | root, pre-integration |
| saguaro/q1-int-135b | 0cf19f656 | round 1 (20 branch merges) |
| saguaro/q1-int-135c | 89f6d6ffc | round 2 |
| saguaro/q1-int-135d | d047c29e0 | round 3 (only unique change: the stall-gate int cast) |
| saguaro/q1-int-135e | 5172c5b1f | round 4, "the last 1.3.5 merge round" |

`saguaro/q1-int-135e` = `5172c5b1f` is the most complete tree: `5172c5b1f` (= `de15649af`, the win-builtins round, + the stall-gate fix) carries win-builtins **and** the stall-gate fix, and subsumes 135d's only unique change (stall_gate_run.py lands at blob `9425c946d`, identical at 135d and 135e). The audit was therefore run against `5172c5b1f`, and the audit branch `saguaro/q1-audit-135` was fast-forwarded to it (`git reset --hard saguaro/q1-int-135e`; the tree was clean, the move a fast-forward, `ec20e9978` still reachable via `saguaro/q1-int-135`). The docs fix commits on top of `5172c5b1f`.

## Item 1 - leftover conflict markers: CLEAN

Whole tracked tree searched (git grep, fixed strings and anchored regexes):
- no `<<<<<<<` or `>>>>>>>` (7-char) anywhere;
- no diff3 `|||||||` own-line marker;
- no standalone exactly-7-equals `=======` separator line (`^={7} ?$` -> 0 matches).

The many `=======` hits are C++ comment section dividers (`// ==== NAME ====`, e.g. engines/qfn/include/strata/core/layer.hpp:110, engines/qfn/include/strata/kernels/qsa.hpp:27). `ref/` is tracked (ref/glm.py, ref/ling.py, ref/load.py, ref/upstream-llama.cpp/README.md) and clean. The only gitignored files are PLAN-audit-135.md and opencode.json (task/config, not integration artefacts).

## Item 2 - duplicate CMake targets/tests: none integration-introduced

All 17 CMake files parsed (scratch/audit135/cmake_dupes.py: multi-line commands, comments, visibility/ALIAS keywords handled). Every within-file duplicate target/test name is **pre-existing** - the identical set is present at v1.3.4 (v1.3.4's two large CMakeLists extracted to scratch/audit135/v134/ and re-parsed) - and each sits in a mutually-exclusive conditional branch or is a loop template:
- engines/qfn/CMakeLists.txt:737 vs :748 `qsa_select_bench` (+ its two tests): `SAGUARO_ENABLE_HIP` vs `SAGUARO_ENABLE_CUDA`;
- engines/qfn/CMakeLists.txt:2583 vs :2587 `pool_affinity_test` (+ its test): `if(WIN32)` vs `elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")`;
- CMakeLists.txt:2385 vs :2413/:2436 `maya_mmq`: `if(...)` vs `elseif(MAYA_PREFILL_MMQ)`;
- `native_expert_parity_${_name}` is a per-name loop template, not a duplicate.

Cross-file root<->qfn name sharing is by design: CMakeLists.txt:2548-2551 documents engines/qfn as "Strata's tree with its own CMake project - its targets share names with this project's, so it builds as an external project". The integration (v1.3.4..HEAD) introduced **no** new duplicate target or test. No fix owed.

## Item 3 - env switches added since v1.3.4 missing from the docs: GAP, FIXED

Enumerated `SAGUARO_*` tokens read in code at HEAD vs v1.3.4 (git grep over `*.py *.cpp *.cu *.cuh *.hpp *.h *.cc`; sets in scratch/audit135/tokens_head.txt / tokens_v134.txt, the 21 new ones in new_tokens.txt). Of the 21 switches new since v1.3.4:
- 10 already carry docs/SETTINGS.md rows (SAGUARO_CKPT_LIVE_REUSE, SAGUARO_EXIT_SAVE, SAGUARO_LOG_CLIENT_META, SAGUARO_SESSION_IO_PRIO, SAGUARO_SOLO_IN_PLACE, SAGUARO_STALL_WARN_MS, SAGUARO_TURN_SAVE_DELAY_S, SAGUARO_TURN_SAVE_MIN_TOKENS, SAGUARO_TURN_SAVE_QUIET, SAGUARO_WRITE_BUDGET_GIB);
- 11 did not. Split:
  - **SAGUARO_WIN_SYNTAX** - a test/tool switch, read only by tools/test_win_syntax_check.py:120,126 and tools/win_syntax_check.py:27 (the live check skips without it). Correctly absent, test-only like the TEST_ONLY exemptions in tools/test_settings_doc.py. Not a gap.
  - **The other 10 are four user-facing opt-in switch families and their tuning companions**: SAGUARO_BURST_EDIT, SAGUARO_KV_ELASTIC_VRAM (+_STEP, +_LOG_S), SAGUARO_KV_RESIDENT_ELASTIC (+_MAX, +_STEP) and SAGUARO_SLOT_TAKEOVER (+_BUDGET, +_QUEUE). The CHANGELOG names the four parents and three of the companions with their defaults (CHANGELOG.md:30, :31, :32, :45); the other three companions are documented in the switches' source comments. None carries a settings row, while their siblings do - SAGUARO_SOLO_IN_PLACE (docs/SETTINGS.md:2281), SAGUARO_CKPT_LIVE_REUSE, SAGUARO_TURN_SAVE_QUIET, SAGUARO_KV_VRAM_ELASTIC. These are the same class as the documented siblings (new in 1.3.5, off by default, performance/behaviour, token-identical), so their absence is a documentation gap.

**Fix - commit 3ef10e6cd, docs/SETTINGS.md only (+4 rows / -0).** Added to the Qwen3.8-Flash-Next env table, each beside its topical siblings, companion knobs named inline per the table's convention:
- docs/SETTINGS.md:2282 `SAGUARO_BURST_EDIT` (after SAGUARO_SOLO_IN_PLACE);
- docs/SETTINGS.md:2273 `SAGUARO_SLOT_TAKEOVER` (+_BUDGET default 1 / +_QUEUE default 4) (after SAGUARO_SLOT_ADMIT_CHUNK, the admission pipeline it extends);
- docs/SETTINGS.md:2292 `SAGUARO_KV_ELASTIC_VRAM` (+_STEP 8192 / +_LOG_S 5) and :2293 `SAGUARO_KV_RESIDENT_ELASTIC` (+_MAX 0 / +_STEP 8192) (after SAGUARO_KV_VRAM_ELASTIC, the K/V VRAM family).

Descriptions drawn from the CHANGELOG 1.3.5 entries and the switches' own source comments (engines/qfn/include/strata/core/kv_elastic_vram.hpp:43-57,144-147; core/kv_resident_elastic.hpp:15-16,42-43; program/slot_takeover.hpp:18-32; spec/draft_policy.hpp:81,111 and spec/suffix_drafter.hpp:43). Additive only - no existing row touched (`git diff --numstat`: 4 insertions, 0 deletions); each new row carries the table's 3-cell format. The Qwen4 section (docs/SETTINGS.md:2588, "every row ... applies as it is" at :2594) references this table, so both models are covered.

Coverage checks remain green: replicating tools/test_settings_doc.py's logic (scratch/audit135/settings_doc_check.py; TEST_ONLY/ENGINE_CHECKED parsed from its AST, the module not executed) shows no serve//saguaro.py-read switch and no ENGINE_CHECKED name missing from docs/SETTINGS.md. No test validates the table's row structure (test_settings_doc checks name coverage; test_tuning_doc checks TUNING.md's references resolve and headings exist), so the additive rows break nothing.

**docs/FEATURES.md - noted, not fixed.** It mentions none of the 21 new switches, but it is a narrative per-engine feature doc that no test enforces and that was last touched 2026-12-06 (before the integration) with **zero** commits during v1.3.4..HEAD - it does not even carry 1.3.4-era features (give-back / RAM cap: 0 mentions). Its staleness is pre-existing, not a 1.3.5-integration defect; bringing it current is a larger doc project outside "fix only docs/CHANGELOG gaps". Left to the manager.

## Item 4 - CHANGELOG 1.3.5 missing items: CLEAN

`git log v1.3.4..HEAD --merges` yields 41 distinct merged branch names (scratch/audit135/merge_branches.txt). Cross-referenced against the CHANGELOG 1.3.5 section (CHANGELOG.md:22-50, ~27 entries): every user-visible branch carries a line - batch-admit-fallback:46, burst-a:32, card-kv-elastic/kv-elastic-vram:30, ckpt-usage:50, conv-titles:25, eidle-nonblocking:24, evict-skip-saved:41, kv-priority:48, kv-vram-elastic:31, models-page-metal:35, no-hard-stalls:43, pascal-ple:42, ple-disk-stalls:37-39, qfn-windows:26, qwen4-minp-05:44, qwen4-mtp-graft:28, q1-win-builtins:27, save-tuning:49, save-write-volume:47, slot-alone-speed:29, slot-takeover-stall:45, ui-drafts-kept2:36, win2-ik2:40, win2-ling:34, win2-update:33. The branches without a line are tool-only, docs-only, CI/harness, test-only or empty report-only merges, each with a documented reason matching the int-135b CHANGELOG convention (b7ac8f8d5): burst-replay and card-prompt-reserve (empty, report-only), ci-gpuless-1 and win2-ci (CI), gate-prod-stop and harness-flock (harness/gate), gguf-reader-clash (test-only), lowmem-docs-check, speeds-mac-mtp and win-docs-135 (docs-only), win2-tools, win2-crosscheck-all and win2-drafter-audit (tooling), win2-hy4 (its .exe/process.h fixes land in the same unreleased Windows tier, so no user ever sees the broken state). **No missing CHANGELOG item.** No fix owed.

## Item 5 - default-changed switches not called out: CLEAN

The only existing switch whose default changed in the integration is **SAGUARO_ELASTIC_IDLE_FAST_S** (1.3.4's 2 s -> 1.3.5's 0/off), a regression fix. It is called out in all three places: CHANGELOG.md:24, docs/SETTINGS.md:2289 ("Off by default since 1.3.5"), and the engine's own comment (the v1.3.4..HEAD diff replaces "(default 2, 0: off)" with "(1.3.5: default 0 - off ...; 1.3.4's 2 s default ...)"). The two CLI-flag default changes are called out too: `--ple-io` direct -> auto (CHANGELOG.md:37, docs/SETTINGS.md:2475) and Qwen4's `--spec-min-p` 0.7 -> 0.5 (CHANGELOG.md:44, with the migrate_qwen4_spec_min_p migration in saguaro.py). A bounded code-diff search (SAGUARO_* + default-change language, engine C++ and Python) found no other default change; every other "default" hit is a new 1.3.5 switch's own default. **No uncalled-out default change.** No fix owed.

## What changed

- docs/SETTINGS.md: +4 rows (commit 3ef10e6cd), the item-3 fix. No other file touched. The CHANGELOG needed no change (item 4 clean); no code changed (the audit is read-only plus this docs gap).

## Files

- docs/SETTINGS.md - the only changed file (commit 3ef10e6cd).
- scratch/audit135/ - analysis artefacts, untracked, under scratch/ per the rules: cmake_dupes.py, settings_doc_check.py, tokens_head.txt, tokens_v134.txt, new_tokens.txt, merge_branches.txt, v134/CMakeLists.txt, v134/qfn_CMakeLists.txt.

## Tests run and results

- **No repository test module was run.** PLAN-audit-135.md names none, and the run rules restrict execution to plan-named modules. The audit is read-only analysis plus one additive docs fix.
- Verification was by read-only inspection and scratch analysis scripts (python 3.13.5, CPU-only): the CMake duplicate parse (all 17 files, HEAD vs v1.3.4), the settings-doc coverage replication (test_settings_doc's logic reimplemented, the module not run), and the git-grep conflict-marker / switch-enumeration / default-change searches.
- The docs fix is verified: the four new rows each carry the table's 3-cell format (4 pipes), no existing row was touched (git diff --numstat 4/0), and no test validates the table's row structure, so nothing is broken.
- No GPU run, no engine, no nvidia-smi, no CUDA/HIP test binary. Nothing outside the worktree was read, listed or written (the shared info/exclude was queried through `git check-ignore`, not read).

## GPU / Windows tests for the manager

- **None from this audit.** It is a read-only documentation audit plus one additive docs/SETTINGS.md row set; nothing here exercises a GPU, an engine or Windows. The integration's own card/Windows list (its reports and reviews) stands unchanged; this audit adds nothing to it.

## Open questions

1. **Base branch.** The plan's "Base: saguaro/q1-int-135" is the pre-integration family root; the audit was run against the final integration tip saguaro/q1-int-135e (5172c5b1f), the only tree the audit items describe. If the manager intended a different round (e.g. 135d), the findings would need re-running against it - but 135e's tree subsumes 135d's only unique change (the stall-gate fix), so 135e is the complete target.
2. **The item-3 fix is a judgment call.** The four families are user-facing opt-in switches the CHANGELOG names, and their siblings are documented, so they were added to the SETTINGS.md table. If the house intends these specific families to stay source-comment-only (like the engine's "few hundred further SAGUARO_* switches" the table's intro at docs/SETTINGS.md:2248-2250 excludes), the four rows can be dropped; the commit is additive and self-contained.
3. **docs/FEATURES.md is stale** (pre-dates the integration; carries no 1.3.4 or 1.3.5 features). Out of this audit's scope; flagged for the manager.
4. **card-prompt-reserve.** The merge (9309430db) records that the prompt-reserve code (beca19411) is NOT merged and whether to take it into 1.3.5 (and its CHANGELOG line, which the previous integration carried) is the manager's decision; not a gap in this integration, noted for completeness.
5. **REPORT committed per the task instruction.** PLAN-audit-135.md says "never commit REPORT/PLAN files"; this report is committed on its own force-added commit (past the shared info/exclude that names it, line 865 - the house way), kept out of the named-path fix commit, and PLAN-audit-135.md is left uncommitted, matching the house pattern in the integration's own commits.