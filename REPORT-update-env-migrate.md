# REPORT-update-env-migrate - D-063: --update moves renamed env switches into settings (GitHub #34)

Plan: PLAN-update-env-migrate.md. Base: saguaro/q1-int-14v (f1664b305). Branch: saguaro/q1-update-env-migrate.
Commits: 2a0755ac8 (the migration + the wiring + the tests), d28f5468f (the CHANGELOG), this report's commit.
Corrected at the fix pass over REVIEW-RESULT.md (the account in FIX-REPORT.md): the section-1 purity bullet
now describes the fixed copy semantics (the review's F1/F2 - a deleted name before a renamed one on a
no-settings config crashed the move; a move after an already / a drop wrote through a shallow copy into the
input config's block), and the fix pass's commits, pins and re-run counts are c2374633ee, d1eb2aad00,
60d57f25cd and FIX-REPORT.md.

## 1. What changed

**The bug (GitHub #34).** 1.3.11 shipped 18 env switches (the spec-pipe and P40 families) and 1.3.12/1.3.13 six
more; 1.4 turned every one into a `config/settings.toml` key and dropped the env read (the env ban, CFG-2). 1.4
ignores the old names, and nothing logged it: a 1.3.x config still carrying `SAGUARO_SPEC_PIPE=1` lost the switch
silently (-15..-29 % decode on the two-card P40 layer split).

**The fix.** The stock `./saguaro.sh --update` config migration now moves every renamed env switch into the
config's `"settings"` block:

- `tools/migrate_renamed_env.py` (new): the rename table is **derived, never hand-copied** (the plan's rule).
  `config/settings.toml` is the schema's source of truth and every converted entry's doc names the old switch
  (`was SAGUARO_X` / `was the SAGUARO_X env switch`); the table is `{that name: the settings key}`, checked
  against the name the schema's convention builds (`SAGUARO_` + the key's upper form - the same rule
  `engines/qfn/include/strata/core/settings_file.hpp`'s `legacy_env_settings` builds its shim names with) and
  against `serve/env_switches.py` (a derived name the engines still read is no rename and stays out). Result:
  exactly the 24 converted names - the 18 of docs/UPGRADING-1.4.md's "Gone" table and the 6 of its "Moved,
  still accepted" table. `DELETED_ENV_NAMES` (the 13 names 1.4 deleted with no setting) is read from
  `serve/server.py`'s source with `ast.literal_eval` - no import, because the server module pulls the chat
  stack (jinja2), which this tool must not need.
- Per env key: a renamed name's value converts to the settings key's schema type - `"1"/"0" -> true/false`,
  an integer literal an int, a decimal a float, a choice string's 1.3 forms (`"1"/"true"/"on" -> "on"`,
  `"0"`/empty `-> "auto"` where the key has one, as 1.3 read them: unset/`0` was the default mode, `1` forced
  on) - and moves into `"settings"`, the env entry goes. An env name 1.4 deleted with no setting is dropped,
  reported. A value the settings block already sets **wins** (the env entry goes, the line says so - for the
  eighteen the env is dead anyway, and the engine's reader lets the block stand over the env name for the
  six). A value that is not the schema's type, or is out of the key's range/choices, **stays in env and is
  reported** - an invalid value would fail the schema's load check (CFG-1), so nothing is written on a guess.
  `migrate()` is pure (the input config untouched) - corrected at the fix pass to say what the code now
  guarantees on every shape: the rewrite carries `migrate()`'s own deep copy of the settings block at
  every creation site, so a move after an already / a drop never writes through an alias into the input
  config's block (the review's F2), and a deleted name listed before a renamed one on a config with no
  settings block migrates instead of crashing the move (F1); the CLI follows the `migrate_env_names` /
  `migrate_live_config` precedent (dry run prints the fates + diff; `--write` keeps
  `.bak-<date>-pre-renamed-env` and verifies by parsing both files).
- `saguaro.py`'s `do_update`: the migration runs per config **before** `migrate_live_config` (whose
  unknown-key report would otherwise carry the names twice), the config backup the migration already writes
  (`.bak-<date>-pre-live-config`) now also covers this step (`if ren or live`), and one line per key prints:
  - `[ok] <config>: SAGUARO_X=v -> settings.x = v` (per move - the plan's format, via the house `ok()`);
  - `<config>: SAGUARO_X=v: settings.x is already set (= w) - the settings value wins; the env entry is dropped`
    (per already-set key, via `say()`);
  - `<config>: SAGUARO_X=v dropped (no 1.4 setting)` (per deleted name, via `warn()` - see open question Q2);
  - `<config>: SAGUARO_X=v kept in env: <reason>` (per unconvertible value, via `warn()`).
- `CHANGELOG.md`: a **Fixed since rc1** section in 1.4.0-beta's prerelease list carries the user-facing line
  (see open question Q3).

**Files** (all inside the worktree; `serve/qfn_engine.py` untouched, no `engines/`, `src/` or generated file):

| File | Change |
|---|---|
| `tools/migrate_renamed_env.py` | new: the derived rename table, the conversion, the pure `migrate()`, the CLI (fix pass: the deep-copied settings at every creation site, F1/F2; the once-per-process `sources()`, F3) |
| `tools/test_migrate_renamed_env.py` | new: 22 tests (below); 24 at the fix pass (+2: the review's F1/F2 shapes) |
| `saguaro.py` | the import; `do_update`'s migration call, backup condition and report lines (fix pass: the table / deleted names derived once per run, behind one try, F3) |
| `tools/test_update_cli.py` | the `do_update` wiring test (the plan's config on a fake install); the fix pass's deleted-name-first wiring test |
| `CHANGELOG.md` | the Fixed since rc1 bullet |

## 2. The plan's test

A 1.3.13 P40 config carrying `SAGUARO_SPEC_PIPE=1`, `SAGUARO_P40_EXPERT=1`, `SAGUARO_SM61_DENSE_MMQ=1` and
one dead name (`SAGUARO_ALLOWED_HOSTS`) migrates to:

- `settings`: `{"spec_pipe": true, "p40_expert": true, "sm61_dense_mmq": true}`; `env`: `{}` (all four entries
  go - three moved, one dropped);
- the lines above (three `[ok]` moves + the `[!] ... dropped (no 1.4 setting)`);
- the config's old copy kept beside it (`.bak-<date>-pre-live-config`, verbatim);
- a second run: the file unchanged, no migration line, no new backup (idempotent).

Pinned twice: the module's own tests (`tools.test_migrate_renamed_env.ThePlanConfig`) and `--update`'s own
branch (`tools.test_update_cli.UpdateOnAFakeInstall.test_a_renamed_env_switch_moves_into_the_settings_block_and_reports`,
the pattern PLAN-p6-live-config-migrate's N1 established).

## 3. Tests run (CPU only, one at a time) and results

- `python3 -m unittest tools.test_migrate_renamed_env -v`: **22 OK**. The table pinned to the 24 (the 18 +
  the 6, every name dead in `serve/env_switches.py`, every name `SAGUARO_` + the key's upper form, the two
  pre-ban allowlisted names - `SAGUARO_NO_LARGEPAGES`, `SAGUARO_DENSE_F32` - out); the deleted set (13, none
  renamed, all dead); the plan's config (moves, drop, input untouched, second run nothing to do, an existing
  settings block kept beside); the conversions (bools, ints, floats, the choice strings' 1.3 forms, the free
  strings), the range/choices guards (out-of-range and unparseable stay in env), the settings-already-set
  win, the non-table settings block, the CLI (dry run writes nothing; `--write` rewrites, keeps the `.bak`,
  verifies, idempotent; an unreadable config rc 2).
- `python3 -m unittest tools.test_update_cli.UpdateOnAFakeInstall.test_a_renamed_env_switch_moves_into_the_settings_block_and_reports`:
  **1 OK** (the wiring above).
- The tools suite (`tools/run_tests.py`, the .venv python): **4459 tests, 4370 ok, 86 skipped, 3 failed**.
  The 3 failures are the known base state, none touching the diff:
  - `test_rename_upstream.RealTree.test_check_passes_over_the_worktree` and
    `test_internal_tool_check_passes_over_the_worktree` - the rename tools' whole-tree check flags 56 files
    (`strata::` / internal-name residues across `runtime/`, `serve/`, `tools/` tests and more). Verified from
    the run's own output: none of this diff's files is in the flagged lists (grep over the traceback for
    `migrate_renamed_env`, `saguaro.py`, `CHANGELOG`: zero hits). The int-14v review (REVIEW-RESULT.md) names
    this pair "the known base pair x2" at this same base.
  - `test_repo_tidy.RepoTidy.test_no_task_files_tracked` - red solely on the three tracked task papers
    (`FIX-REPORT.md`, `REPORT-int-14v.md`, `REVIEW-RESULT.md`), the standard task-branch state the int-14v
    reports document (dropped at the merge, the house pattern).
  - The base's other two suite issues (the IdleScreen load-flake failure and the `test_setup_dash`
    host-state error, both diagnosed zero-diff/pre-existing in REPORT-int-14v.md) did not recur.
- HIP syntax check (`python3 tools/hip_syntax_check.py --rocm <rocm-7.1-syntax> --ggml
  <llama.cpp-3cf03257> --arch gfx1201 -j 16`): **rc 0, clean** - app 2/2, engines/qfn 264/264, ggml 56/56,
  models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 (646/646; the log at
  scratch/hip_syntax_check.out). The diff touches no compiled source; the check ran as required, never deferred.
- No CUDA build (the plan names none), no GPU, no engine, no nvidia-smi anywhere in this run.

## 4. GPU tests left to the manager

None: the plan names no card run, and the change is config-migration Python only - nothing in it needs a
card. (For the record, the one card-side validation the plan implies but does not require: a real
`./saguaro.sh --update` on a 1.3.x install carrying a renamed switch, e.g. the P40 hosts' spec-pipe configs -
the manager's call, the wiring test above covers the path on a fake install.)

## 5. Open questions

- **Q1 - the plan's "old-name field" does not exist in this tree.** The plan named "config/settings.toml's
  old-name field or env_switches.py" as the source of truth; settings.toml carries no field for old env names
  (`replaces` holds flags/config keys only) and env_switches.py carries the live reads only. The table is
  derived from settings.toml's own doc lines (`was SAGUARO_X`) plus the `SAGUARO_` + upper-key convention
  plus the env_switches cross-check - reading from a source the tree already has, per the plan's rule, with
  the 24-name test pin as the drift guard. If a machine-readable `old_env` field in settings.toml is wanted,
  it is a small follow-up (the migration's table function is the only reader).
- **Q2 - the plan's `[!!]` marker.** The tree's house markers are `[ok]` / `[!]` / `[X]` (setup.py); the plan
  wrote `[!!]` for the dropped-dead-name line. The line goes through the house `warn()` (`[!]`), UI-aware;
  the text matches the plan (`dropped (no 1.4 setting)`). A literal `[!!]` is a one-line change if wanted.
- **Q3 - "Fixed since rc1".** rc1 carries beta.16's code, and the post-rc1 fixes already have a section
  ("Fixed since beta.16", added after rc1 by 9cf7ef517). The plan's "(Fixed since rc1)" is honoured literally:
  a new **Fixed since rc1** section sits above it. The two sections cover the same window under the two names
  the history carries; merging them is the manager's call.
- **Q4 - the six 1.3.12/1.3.13 names.** They are still accepted by the engine through the reader's
  `legacy_env_settings` shim (the block's value wins over env there). The migration moves them too (the plan's
  test carries `SAGUARO_SM61_DENSE_MMQ`, so inclusion is intended): after the move the block's value stands
  and the env entry is gone - the same resolution, one less dead-looking name in the config.
- **Q5 - unconvertible values.** They stay in env and are reported on every `--update` until fixed (never
  dropped on a guess - the house rule). A config carrying one will show the `kept in env` line each update;
  that is deliberate, and the line names the reason and the key's type/range/choices.