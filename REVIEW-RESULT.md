# REVIEW-RESULT - update-env-migrate (D-063 / GitHub #34): --update moves renamed env switches into settings

VERDICT: MERGE-WITH-NITS

Reviewed `git diff f1664b3052a622859c60614e78d95be9a6a7d80f..HEAD` - nine commits: the original three
(2a0755ac8 the migration + wiring + tests, d28f5468f the CHANGELOG, 7e005b33a the REPORT), the prior review
(7155ad9c3c), and the fix pass (c2374633ee the F1/F2 fix, d1eb2aad00 the two pins, 60d57f25cd F3, 14a6f2c739
the REPORT correction, b962bd8165 FIX-REPORT.md) - against PLAN-update-env-migrate.md and
REPORT-update-env-migrate.md. Read-only review: no code edited; this file is the only file written and
committed. The plan names no PLAN-UPDATE and no RCA as binding.

The prior review's two FIX-FIRST findings are FIXED and verified first-hand here: F1 (the KeyError 'settings'
on a no-settings config carrying a deleted name before a renamed one) and F2 (the shallow-copy alias writing
through into the input config's settings block) - one root, one fix, `_rewrite_start()` + the move branch's
unconditional `new["settings"] = settings` (tools/migrate_renamed_env.py:203-212, :257-263), with the two
failing shapes now pinned (tools/test_migrate_renamed_env.py:164-202) and the F1 shape pinned through the
do_update wiring too (tools/test_update_cli.py's
test_a_renamed_env_switch_moves_when_a_deleted_name_comes_first). F3 (the per-config re-parse) is fixed:
sources() derives the pair once per process and do_update derives it once before the config loop behind one
try (saguaro.py:4995-5002). The module test run went 55 s -> 3.1 s, corroborating the fix's measurement.
What remains are two nits, neither a blocker; nothing here is a manager action, a missing tool or a scope
decision, so no BLOCKED.md.

## Findings (by severity)

### N1 - nit (carried from the prior review's F4, disclosed, manager's call): the plan's "[!!]" marker renders as the house "[!]"

- saguaro.py:5064-5065 goes through the house `warn()` (marker "[!]"); the plan wrote "[!!]" for the
  dropped-dead-name line. The text "dropped (no 1.4 setting)" matches the plan, the deviation is disclosed
  (REPORT Q2) with a one-line-change offer, and the house vocabulary has no "[!!]". The fix pass explicitly
  leaves it (b962bd8165: "F4 NOT FIXED - left to the manager on the review's own grounds"); the prior review
  classified the item done with the marker as a nit, and this review keeps that classification: the plan
  item's substance (remove + report the dead name) is implemented and pinned. The manager may still want the
  literal marker or an explicit acceptance of "[!]".

### N2 - nit (new, prose only): REPORT Q5's "kept in env line on every --update" holds only when the config is otherwise written

- A config whose ONLY table hit is an unconvertible value (e.g. `SAGUARO_SPEC_PIPE=maybe` and nothing else)
  gets no line at all: `migrate()` returns a keep-only Change set, `changed()` is False (tools/
  migrate_renamed_env.py:277-280), so `ren` is False and do_update's report block (saguaro.py:5041) is
  skipped - verified first-hand: the live-config pass also keeps the name without changing the config
  (scratch probe: ren changed False, live changed False). REPORT Q5 (REPORT-update-env-migrate.md:140-141)
  says such a config "will show the kept-in-env line each update"; that is true only once some other
  migration writes the config. Not a code defect - the plan requires no keep line at all (it covers moves
  and drops), the keep behaviour (never written on a guess, CFG-1) is right, and the value stays visible in
  the config - but the report sentence overstates. A one-word Q5 correction, or a follow-up that reports
  keep-only configs, is the manager's call.

## What I verified (first-hand, CPU-only, one at a time)

- The F1/F2 fix, by my own probes (scratch/review2_probes.py, all ok): the drop-then-move shape on a
  no-settings config migrates (the block the drop made the rewrite without now carries the move's key),
  the input config untouched on every order, idempotent; the already-then-move and drop-then-move shapes on
  a config WITH a settings block leave the input's block exactly as it was and the rewrite carries its own
  copy (`assertIsNot` shape); a drop-only config gains no settings block (shape unchanged); a
  no-renamed/deleted config gets the same dict back (`new is cfg`), no changes - the feature-OFF path is
  byte-identical as before; the CLI `--write` path on the F1 shape writes, keeps the .bak verbatim, rc 0.
- The fix's code reading: `_rewrite_start()` (tools/migrate_renamed_env.py:203-212) gives the rewrite a
  deep-copied settings block at every creation site when the input carries one; the move branch attaches
  migrate()'s own deep copy unconditionally before `_set_path` (:262-263) whatever made the rewrite first;
  the settings deep copy is made once (:231) and never aliases the input; the "already" branch's
  `cfg["settings"]` read (:247) cannot KeyError because the branch is unreachable when the input has no
  dict settings block (:242 checks against {} then). do_update: sources derived once before the loop, one
  try, warn + skip on an unreadable source (saguaro.py:4995-5002, :5026-5032); the migration runs BEFORE
  migrate_live_config (:5029 vs :5037); the backup condition `if ren or live` (:5042-5043) keeps the
  pre-existing .bak-<date>-pre-live-config behaviour and extends it to the rename step; the ren report lines
  go through the house ok/say/warn inside the existing single-threaded block, one line per key.
- The 24-name table re-derived independently against docs/UPGRADING-1.4.md: the derived table (24 names) is
  a subset of the doc's table names (37), and the 13 doc names not in the table are exactly
  DELETED_ENV_NAMES' 13 (verified by set difference, scratch run above); the pin test
  (tools/test_migrate_renamed_env.py:54-79) re-pins the derivation, and the convention + SWITCHES checks
  ran in the module's tests. The prior review's row-for-row verification stands.
- Tests: the fix pass added ZERO deleted lines to either test file (git diff 7e005b33a..HEAD over
  tools/test_update_cli.py and tools/test_migrate_renamed_env.py: 0 "-" lines) - no assertion weakened
  anywhere in the branch. The pins are real: the module's 24 include the two F1/F2 shapes through migrate()
  and the F1 shape through the do_update wiring on a fake install.
- Re-ran, one at a time: `tools.test_migrate_renamed_env` - **24 OK** (3.1 s); the two wiring tests -
  **2 OK**; `tools.test_update_cli` whole module - **64 OK** (15.1 s, matching the fix pass's count);
  the tools suite (`/opt/llm/saguaro/.venv/bin/python tools/run_tests.py`, log
  scratch/review2_tools_suite.out/.err) - **Ran 4462, 4373 ok, 86 skipped, 3 failed, rc 1** - the same 3
  as the report and the known base state: test_rename_upstream's two whole-tree checks and test_repo_tidy
  on the tracked task papers (four at HEAD - the standard task-branch state, dropped at the merge). Grep
  over the run's output: none of the diff's files is flagged by the rename checks (the single "saguaro.py"
  hit is the warn-only attr-lint's pre-existing count, tools/test_attribution.py, unrelated to the diff).
- HIP syntax check re-run as the harness requires (the plan names none; the coder ran it - re-verified,
  never deferred, compile-only, no GPU touched): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  - rc 0, **646/646 clean** for gfx1201 (app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/
  14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2; log scratch/review2_hip_syntax_check.out) -
  matches the report and the prior review exactly.
- CUDA build: the plan names none - none run (house precedent: the prior review on this branch, int-14v's).
- serve/qfn_engine.py: zero diff; no engines/, src/ or generated file in the diff (the 8 changed files:
  CHANGELOG.md, saguaro.py, tools/migrate_renamed_env.py, tools/test_migrate_renamed_env.py,
  tools/test_update_cli.py + the three tracked task papers FIX-REPORT.md / REPORT-update-env-migrate.md /
  REVIEW-RESULT.md). No locks, no threads; the ren lines print one at a time through the house helpers.
- No secrets in the diff; no hardcoded out-of-repo paths (grep over the diff's added lines for /data, /opt,
  /tmp, /home: zero hits; the tool is ROOT-relative, the CLI takes user-named config paths). Tests write
  only under scratch/ (gitignored). The toolchain paths appear only as the harness's HIP arguments.
- Commit hygiene: nine named-path commits over the branch, no attribution trailers (git log trailers over
  the range: empty for all nine).

## Plan conformance

| # | Item the PLAN requires | State |
|---|---|---|
| 1 | In the --update config migration (saguaro.py), for every env name in the rename table: set settings.<key> to the converted value (bool/int/string per type; "1"/"0" -> true/false), remove the env entry | done - 2a0755ac8 + c2374633ee: tools/migrate_renamed_env.py coerce()/migrate() (:158-274), saguaro.py:5026-5032; verified first-hand on every env order |
| 2 | Rename table read from the source of truth the tree has (settings.toml's old-name field or env_switches.py), NOT hand-copied | done (disclosed adaptation, REPORT Q1): the plan's old-name field does not exist in this tree (verified in the prior review, re-confirmed); derived from settings.toml's doc lines + the SAGUARO_+upper-key convention + the env_switches cross-check; re-derived against UPGRADING-1.4.md here (24 == the doc's two tables, the other 13 doc names are exactly the deleted set) |
| 3 | Print "[ok] <config>: SAGUARO_X=v -> settings.x = v" per move | done - saguaro.py:5059-5060 via the house ok(); the exact line pinned in both wiring tests |
| 4 | Dead env name with no setting: remove + "[!!] ... dropped (no 1.4 setting)" | done - saguaro.py:5064-5065; remove verified, text pinned; the house "[!]" marker instead of the plan's "[!!]" (N1, disclosed REPORT Q2, manager's call) |
| 5 | Keep the config backup the migration already writes | done - saguaro.py:5042-5043 (backup condition extended to ren; .bak-<date>-pre-live-config); the wiring tests assert the .bak verbatim and no new backup on the second run |
| 6 | Values already set in settings win (log it) | done - tools/migrate_renamed_env.py:242-248, saguaro.py:5061-5063 (the say line); pinned at tools/test_migrate_renamed_env.py:249-253 and the F2-A shape (:187-202) |
| 7 | Tests: the 1.3.13 P40 config (SAGUARO_SPEC_PIPE=1, SAGUARO_P40_EXPERT=1, SAGUARO_SM61_DENSE_MMQ=1, one dead name) -> expected settings block and lines; idempotent second run | done - pinned twice (ThePlanConfig tools/test_migrate_renamed_env.py:124-161; the do_update wiring test tools/test_update_cli.py:470-516), the prior review's order gap closed by the F1-shape pins (:173-185 and the second wiring test); all re-run OK here |
| 8 | CHANGELOG (Fixed since rc1) | done - d28f5468f: CHANGELOG.md:208-217, a new "Fixed since rc1" section above "Fixed since beta.16" (disclosed REPORT Q3) |
| 9 | Tools suite | done - the coder's run and my re-run agree: 4462 / 4373 ok / 86 skipped / 3 failed, the 3 the known base state, none touching the diff |
| 10 | Commit; REPORT | done - nine named-path commits; REPORT-update-env-migrate.md corrected at 14a6f2c739 (its purity bullet now states the fixed copy semantics, matching the code); FIX-REPORT.md the fix pass's account |

No plan item is absent: the prior review's two FIX-FIRST grounds are fixed with pins, F3 is fixed, and the
only open deviations are the two disclosed nits above (the marker glyph - N1 - and the Q5 prose - N2),
neither of which the plan requires beyond what is implemented.

Rules checked: CFG-1 (spec.lock:148) and CFG-2 (spec.lock:149) - CFG-1: an out-of-type/range/choices value
stays in env, reported, never written on a guess (tools/migrate_renamed_env.py:158-200, :249-256; the
schema is re-loaded per migrate() call and every conversion checked against it); CFG-2: no new env read -
values move into the config's settings block, the 1.4 home, and the table excludes every name the engines
still read (SWITCHES; settings_file.hpp's block-over-env resolution keeps the six shimmed names'
behaviour). plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from this worktree
(re-verified here); ids from spec.lock per house precedent.

## GPU tests left to the manager

The plan names no card run and the change is config-migration Python only - nothing here needs a card, and
none was run (no CUDA/HIP test binary, no engine, no nvidia-smi; the HIP check above is compile-only).
For the record, what a manager may still want (the coder's REPORT §4 and the prior review's list, unchanged
by the fix pass):

- a real `./saguaro.sh --update` on a 1.3.x install carrying a renamed switch (the wiring tests cover the
  path on a fake install);
- --update on a no-settings config with a deleted name listed BEFORE a renamed name (the F1 shape) and on a
  config with a pre-existing settings block plus an already-set and a movable name (the F2 shape) - both
  now pinned in the unit and wiring tests, a card-side confirmation is the manager's call;
- the N1 marker decision (the literal "[!!]" or an acceptance of the house "[!]"), and whether Q5's prose
  (N2) gets corrected.

## Process

Read-only review: no code edited, no test changed; REVIEW-RESULT.md is the only file written and committed
(named-path add -f past the shared exclude that names it, the house pattern; it replaces the prior review's
tracked copy, whose content stays in history at 7155ad9c3c). No BLOCKED.md - the verdict is a merge
verdict and nothing blocked. No sub-agents; no questions asked; worktree-contained (relative paths only,
no cd, no git stash, no pkill -f/pgrep -f); temp files and command output under scratch/ (gitignored:
review2_probes.py, review2_probes/, review2_tools_suite.out, review2_tools_suite.err,
review2_hip_syntax_check.out); the toolchain paths appear only as the harness's HIP arguments; no
GPU/engine/nvidia-smi; no attribution lines; no git add -A; nothing pushed (the manager's).
tools/review_lint.py on this file: run after writing.