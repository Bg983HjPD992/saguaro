# REVIEW-RESULT - update-env-migrate (D-063 / GitHub #34): --update moves renamed env switches into settings

VERDICT: FIX-FIRST

Reviewed `git diff f1664b3052a622859c60614e78d95be9a6a7d80f..HEAD` (commits 2a0755ac8, d28f5468f, 7e005b33a)
against PLAN-update-env-migrate.md and REPORT-update-env-migrate.md. Read-only review: no code edited; this
file is the only file written and committed. The plan names no PLAN-UPDATE and no RCA as binding.

The fix's shape is right and most of it is excellent: the rename table is genuinely derived (never
hand-copied), the 24 names match docs/UPGRADING-1.4.md's two tables exactly, the conversions match the
schema, the CHANGELOG and the wiring test are as described, and every check the report claims was re-run
here and reproduced. But `migrate()` has a hard crash on a realistic legacy-config shape - the very config
class GitHub #34 is about - and the report's purity claim is false for a second shape. Both are one small
coder-fixable defect with one fix; neither is a manager action, so no BLOCKED.md.

## Findings (by severity)

### F1 - FIX-FIRST: `migrate()` crashes with KeyError on a no-settings config carrying a deleted name before a renamed one

- tools/migrate_renamed_env.py:230-234 - the move branch assigns `new["settings"] = settings` only inside
  `if new is None:` (line 233), i.e. only when the MOVE is the first change; `_set_path(new["settings"], ...)`
  at :234 then assumes the key exists.
- tools/migrate_renamed_env.py:239-241 - the drop branch creates `new = dict(cfg)` WITHOUT a settings key.
  When a deleted-name drop (e.g. SAGUARO_ALLOWED_HOSTS) is processed before a renamed-name move and the
  config carries no "settings" block, `new["settings"]` does not exist and :234 raises `KeyError: 'settings'`.
- Reproduced first-hand, both entry points: `scratch/review_purity_probe2.py` - the module call and the CLI
  (`python3 tools/migrate_renamed_env.py --write <cfg>`) both die with the traceback (main() does not catch
  it: tools/migrate_renamed_env.py:324).
- Production path: saguaro.py:5016 calls `migrate_renamed_env.migrate(cfg)` unguarded per config, so
  `./saguaro.sh --update` aborts with a traceback on a 1.3.x config with no settings block whose env lists a
  deleted name (any of the 13, SAGUARO_ALLOWED_HOSTS included) before a renamed switch - exactly the legacy
  configs this fix targets. The plan's own test config avoids the crash only by env ORDER (its three moves
  precede the drop: tools/test_migrate_renamed_env.py:124-127, and the same order in the wiring test,
  tools/test_update_cli.py's FakeInstall config) - the pin set never exercises the failing order.
- Fix direction: give `new` the deep-copied settings at EVERY creation site (already :215-217, drop :239-241,
  move :230-233 - one helper, or `new["settings"] = settings` in all three); this also closes F2. Add pins
  for the failing shapes: (a) no settings block, deleted name before renamed name, through both `migrate()`
  and the do_update wiring (the reverse of the plan config's order); (b) the aliased shapes of F2. Re-run
  the two test modules, the tools suite and the HIP check after the fix.

### F2 - FIX-FIRST (same defect): `migrate()` mutates the input config's settings block in place - the purity claim is false

- tools/migrate_renamed_env.py:215-218 (already) and :239-241 (drop) create `new = dict(cfg)` - a shallow
  copy, so `new["settings"]` ALIASES `cfg["settings"]`; the move branch's `_set_path` (:234) then writes
  through the alias into the INPUT config when the move is not the first change.
- Reproduced: `scratch/review_purity_probe.py` - case A (already->move) and case B (drop->move), both with a
  pre-existing settings block: the input config's settings gains the moved key (`p40_expert` / `spec_pipe`).
- This falsifies three claims: the module docstring (tools/migrate_renamed_env.py:28-29 "the input config
  never touched"), `migrate()`'s own docstring (:191-192 "the original is untouched"), and REPORT §1
  (REPORT-update-env-migrate.md:34-35 "migrate() is pure (the input config untouched)"). The purity pin
  (tools/test_migrate_renamed_env.py:141-143) covers only the no-settings shape (setUp :123-128 carries no
  settings key), so the suite's claim to pin it is incomplete.
- No current caller observes it - do_update rebinds `cfg = ren_cfg` (saguaro.py:5018-5019) and drops the
  mutated original; the CLI migrates each file once - but the contract is false, the report claim is false,
  and the next in-process caller inherits the landmine. The F1 fix closes it; pin both shapes.

### F3 - nit: per-config re-parse costs ~0.65 s per config in --update

- tools/migrate_renamed_env.py:195-196 - `migrate()` re-derives the table and re-parses serve/server.py
  (874 KB, ast) on EVERY call: measured 0.65 s/call (5 calls = 3.27 s; the module's 22-test run took 55 s
  for this alone). saguaro.py:4996 loops over configs, so --update pays N x 0.65 s. `migrate()` already
  accepts precomputed `table`/`deleted` - compute once per do_update run (or cache at module level). Also
  note the feature-OFF path now reads two extra files per config: a missing/unreadable config/settings.toml
  or serve/server.py would crash do_update where it previously ran (not realistic in a checkout - both are
  repo files - but a cache + one try would harden it).

### F4 - nit (disclosed, manager's call): the plan's "[!!]" marker renders as the house "[!]"

- saguaro.py:5052 goes through the house `warn()` (setup.py:62-64, marker "[!]"); the plan wrote "[!!]"
  for the dropped-dead-name line. The text "dropped (no 1.4 setting)" matches the plan. The house
  vocabulary has no "[!!]" and the deviation is disclosed (REPORT Q2, REPORT-update-env-migrate.md:120-123)
  with a one-line-change offer. Not a blocker; if the coder commits for F1/F2 anyway, the manager may want
  the literal marker or an explicit acceptance of "[!]".

## What I verified (first-hand, CPU-only, one at a time)

- The 24-name table == docs/UPGRADING-1.4.md's "Gone" (18, lines 151-168) + "Moved, still accepted" (6,
  lines 182-187) tables, row for row; the derivation reads config/settings.toml's doc lines ("was
  SAGUARO_X"), never a hand-copied list; the convention check ("SAGUARO_" + key upper) matches
  engines/qfn/include/strata/core/settings_file.hpp:119-123's runtime-built shim names; the SWITCHES
  cross-check correctly excludes SAGUARO_SLOT_ADMIT (a docs/SETTINGS.md:2393 "gone" row that the engines
  still read - engines/qfn/src/core/mtp.cpp:656 - so a naive hand-copied "gone" list would have been wrong)
  and the two pre-ban allowlisted names.
- All 24 schema entries are plain scalar types (no unions); ranges/choices match the conversions
  (spec_pipe_rows 2..8, router_p40 0..16, chain 1..7; hc_p40/qkv_packed auto/on/off; the two skip lists
  free strings). DELETED_ENV_NAMES: 13 names, read via ast from serve/server.py:3994-4008, no import -
  serve/__init__.py is a one-line docstring and `serve.env_switches` imports light (0.15 s, no jinja2/regex).
- The six shim names moved deliberately: the engine's reader lets the block stand over the env name
  (settings_file.hpp:107-123), so the move keeps the same resolution (REPORT Q4); the plan's own test carries
  SAGUARO_SM61_DENSE_MMQ, so inclusion is intended.
- Feature-OFF path: a config with no renamed/deleted names gets the same dict back, no print, no write -
  byte-identical output (the only addition is the two file reads of F3). No locks, no threads; the ren lines
  go through the house ok/say/warn, one line each (setup.py:43-64, flush=True).
- serve/qfn_engine.py: zero diff; no engines/, src/ or generated file in the diff (6 files, all named).
- Tests: purely additive (tools/test_update_cli.py +47/-0); no assertion weakened anywhere. The wiring test
  is real: fake install, exact [ok] lines, the drop line, the .bak verbatim, idempotent second run with no
  new backup.
- Re-ran: `python3 -m unittest tools.test_migrate_renamed_env -v` - 22 OK (55 s, see F3); the wiring test -
  1 OK; `tools.test_update_cli` whole module - 63 tests, 1 error = the system-python jinja2 artifact
  (ServerStaleWarning's mock server; documented in tools/run_tests.py's docstring; NOT among the suite's 3
  failures under the .venv).
- Tools suite (`/opt/llm/saguaro/.venv/bin/python tools/run_tests.py`, log scratch/review_tools_suite.out/.err):
  Ran 4459 - 4370 ok, 86 skipped, 3 failed, rc 1 - the same 3 as the report and the known base state:
  test_rename_upstream's two whole-tree checks (56 files flagged, strata::/internal-name residues; grep over
  the run's output for migrate_renamed_env / test_update_cli / saguaro.py / CHANGELOG: zero hits - no diff
  file is flagged) and test_repo_tidy on the tracked task papers. Note for the record: at HEAD repo_tidy
  flags FOUR papers (FIX-REPORT.md, REPORT-int-14v.md, REPORT-update-env-migrate.md, REVIEW-RESULT.md - the
  report's run predates its own commit, hence its "three"); standard task-branch state, dropped at the merge.
- HIP syntax check re-run as the harness requires (the plan names none, the coder ran it - verified, never
  deferred): `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` - rc 0, 646/646 clean for gfx1201 (app 2/2,
  engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75,
  tools/ 2/2; log scratch/review_hip_syntax_check.out) - matches the report exactly.
- CUDA build: the plan names none - none run (house precedent: int-14v's review, same).
- No secrets in the diff; no hardcoded out-of-repo paths (the tool is ROOT-relative; the CLI takes the
  user-named config paths, the migrate_live_config precedent); tests write only under scratch/ (gitignored).
- Commit hygiene: three named-path commits, no attribution trailers (grep over the range: none).

## Plan conformance

| # | Item the PLAN requires | State |
|---|---|---|
| 1 | In the --update config migration (saguaro.py), for every env name in the rename table: set settings.<key> to the converted value (bool/int/string per type; "1"/"0" -> true/false), remove the env entry | done - 2a0755ac8: tools/migrate_renamed_env.py migrate()/coerce() (:144-246), saguaro.py:5016-5019 |
| 2 | Rename table read from the source of truth the tree has (settings.toml's old-name field or env_switches.py), NOT hand-copied | done (disclosed adaptation, REPORT Q1): the plan's old-name field does not exist in this tree (verified); derived from settings.toml's doc lines + the SAGUARO_+upper-key convention + the env_switches cross-check; pinned to the 24 (tools/test_migrate_renamed_env.py:49-74, 88-97) - verified == UPGRADING-1.4.md's two tables |
| 3 | Print "[ok] <config>: SAGUARO_X=v -> settings.x = v" per move | done - 2a0755ac8: saguaro.py:5046-5047 via the house ok(); exact line pinned in the wiring test |
| 4 | Dead env name with no setting: remove + "[!!] ... dropped (no 1.4 setting)" | done - 2a0755ac8: saguaro.py:5051-5052; the house "[!]" marker instead of the plan's "[!!]" (F4, disclosed REPORT Q2); text matches |
| 5 | Keep the config backup the migration already writes | done - 2a0755ac8: saguaro.py:5028-5029 (backup condition extended to ren; .bak-<date>-pre-live-config); wiring test asserts the .bak verbatim and no new backup on the second run |
| 6 | Values already set in settings win (log it) | done - 2a0755ac8: tools/migrate_renamed_env.py:214-221 (already branch), saguaro.py:5048-5050 (the say line); pinned at tools/test_migrate_renamed_env.py:203-207 |
| 7 | Tests: the 1.3.13 P40 config (SAGUARO_SPEC_PIPE=1, SAGUARO_P40_EXPERT=1, SAGUARO_SM61_DENSE_MMQ=1, one dead name) -> expected settings block and lines; idempotent second run | done - 2a0755ac8, pinned twice (ThePlanConfig :119-156; the do_update wiring test); both re-run OK here - but the pin set misses the failing env ORDER (F1): the dead name must also be pinned BEFORE the renamed names, no settings block |
| 8 | CHANGELOG (Fixed since rc1) | done - d28f5468f: CHANGELOG.md:208-217, a new "Fixed since rc1" section above "Fixed since beta.16" in 1.4.0-beta's list (disclosed REPORT Q3) |
| 9 | Tools suite | done - coder's run and my re-run agree: 4459 / 4370 ok / 86 skipped / 3 failed, the 3 the known base state, none touching the diff |
| 10 | Commit; REPORT | done - 2a0755ac8, d28f5468f, 7e005b33a; REPORT-update-env-migrate.md (its F1/F2 claims need correcting with the fix - REPORT :34-35) |

No required item is missing or deferred; the FIX-FIRST verdict rests on F1 (a correctness bug on a realistic
production path) and F2 (a false purity claim in the code's contract and the report), both coder-fixable in
one small commit plus the two test pins.

Rules checked: CFG-1 (spec.lock:148) and CFG-2 (spec.lock:149) - CFG-1: an out-of-type/range/choices value
stays in env, reported, never written on a guess (tools/migrate_renamed_env.py:144-186, :222-229; verified
against all 24 schema entries); CFG-2: no new env read - values move into the config's settings block, the
1.4 home, and the table excludes every name the engines still read (SWITCHES; settings_file.hpp's
block-over-env resolution keeps the six shimmed names' behaviour). plans/arch-next/SPEC-saguaro.md and
ref/SPEC-saguaro.md are absent from this worktree (verified); ids from spec.lock per house precedent.

## GPU tests left to the manager

The plan names no card run and the change is config-migration Python only - nothing here needs a card, and
none was run (no CUDA/HIP test binary, no engine, no nvidia-smi; the HIP check above is compile-only).
For the record, what a manager may still want after the F1/F2 fix:

- a real `./saguaro.sh --update` on a 1.3.x install carrying a renamed switch (the coder's REPORT §4, the
  manager's call - the wiring test covers the path on a fake install);
- after the fix: --update on a no-settings config with a deleted name listed BEFORE a renamed name (the F1
  shape), and on a config with a pre-existing settings block plus both an already-set and a movable name
  (the F2 shape).

## Process

Read-only review: no code edited, no test changed; REVIEW-RESULT.md is the only file written and committed
(named-path add -f past the shared exclude that names it, the house pattern; it replaces int-14v's tracked
REVIEW-RESULT.md, whose content stays in history at f1664b305). No BLOCKED.md - the FIX-FIRST grounds are
coder-fixable, not a manager action, a missing tool or a scope decision. No sub-agents; no questions asked;
worktree-contained (relative paths only, no cd, no git stash, no pkill -f/pgrep -f); temp files and command
output under scratch/ (gitignored: review_purity_probe.py, review_purity_probe2.py, review_tools_suite.out,
review_tools_suite.err, review_hip_syntax_check.out, review_settings_gone.txt); the toolchain paths appear
only as the harness's HIP arguments; no GPU/engine/nvidia-smi; no attribution lines; no git add -A; nothing
pushed (the manager's). tools/review_lint.py on this file: run after writing.