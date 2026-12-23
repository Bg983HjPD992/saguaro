# FIX-REPORT - the fix pass over REVIEW-RESULT.md (7155ad9c3c), update-env-migrate (D-063 / GitHub #34)

The review's two FIX-FIRST findings (F1, F2 - one root, one fix) and both nits are addressed: F1/F2 fixed
and pinned, F3 fixed, F4 left to the manager with the reason (the review reserves it). Every fix is a
commit on this branch; the finding-by-finding account is below, with the red runs recorded before the
fix and every check re-run at the fix tip. All work CPU-only in this worktree: no GPU, no engine, no
nvidia-smi, no CUDA/HIP test binary (the HIP syntax check is compile-only). Relative paths only (the
toolchain paths appear only as the harness's HIP arguments; the test runs' temp files kept inside the
worktree via TMPDIR=scratch/tmp); scratch/ for every log; named-path commits, never `git add -A`; no
attribution lines; nothing pushed (the manager's); no sub-agents; no questions asked; no cd, no git
stash, no pkill -f/pgrep -f; no BLOCKED.md owed (the review itself found both FIX-FIRST grounds
coder-fixable - they were).

## FIX-FIRST findings

### F1 - `migrate()` crashed with KeyError 'settings' on a no-settings config carrying a deleted name before a renamed one - FIXED (c2374633ee, pinned d1eb2aad00)

- The defect: the move branch attached the deep-copied settings only inside `if new is None:` (the
  first-change-only site), while the drop branch made the rewrite with `new = dict(cfg)` and no settings
  key - so a deleted-name drop processed before a renamed-name move on a config with no settings block
  left the move writing into a key that did not exist. `do_update` calls `migrate()` unguarded, so
  `./saguaro.sh --update` aborted with a traceback on exactly the 1.3.x legacy configs #34 is about;
  the plan's own test config avoided the crash only by env order (its three moves precede the drop), and
  the pin set never exercised the failing order.
- The fix, the review's direction: `_rewrite_start()` gives the rewrite migrate()'s own deep-copied
  settings at EVERY creation site (already / move / drop - when the input carries one; a config that
  carries none gains the block only when a move needs it, so a drop-only config's shape is unchanged),
  and the move branch attaches the deep copy before `_set_path` whatever made the rewrite first. The
  move now lands on every env order, through `migrate()`, the CLI `--write` and `do_update` alike.
- Red recorded first (the pins written against the unfixed code): `scratch/fix_pass/red_module.err` -
  `KeyError: 'settings'` on the no-settings deleted-name-first shape; `scratch/fix_pass/red_wiring.err`
  - the same KeyError through the do_update wiring (fake install).
- Pins (d1eb2aad00, the review's asks (a) and (b)): `tools/test_migrate_renamed_env.py`'s
  `TheDeletedFirstAndTheAliasedSettings` - (a) F1's shape through `migrate()`: no settings block,
  `SAGUARO_ALLOWED_HOSTS` before `SAGUARO_SPEC_PIPE` (the reverse of the plan config's order): the drop,
  the move, the settings block the move lands in, the input untouched, the second run nothing to do;
  (b) F2's aliased shapes: a move after an already (case A) and after a drop (case B), both with a
  pre-existing settings block - the input's block gains not one key, and the rewrite carries its own copy
  (`assertIsNot`). Plus `tools/test_update_cli.py`'s do_update wiring on F1's shape (a): the settings
  block, the `[ok]` move line, the `[!]` dropped dead-name line, the `.bak` verbatim, the idempotent
  second run.
- The review's own probes re-run post-fix: `scratch/review_purity_probe2.py`
  (`scratch/fix_pass/probe2_after.out`) - the module call AND the CLI `--write` through the failing shape
  now migrate, write and verify, rc 0 (before: the traceback).

### F2 - `migrate()` mutated the input config's settings block in place; the purity claim was false - FIXED (same commit c2374633ee)

- The defect: the creation sites' `new = dict(cfg)` is a shallow copy, so `new["settings"]` aliased
  `cfg["settings"]`, and the move branch's `_set_path` wrote through the alias into the INPUT config
  when the move was not the first change - falsifying the module docstring's, `migrate()`'s and
  REPORT-update-env-migrate.md :34-35's purity claims. No current caller observed it (do_update rebinds
  `cfg = ren_cfg` and drops the mutated original; the CLI migrates each file once), but the contract was
  false and the next in-process caller would have inherited the landmine.
- The fix closes it: the move writes into migrate()'s own deep copy and only there (`new["settings"] =
  settings` before `_set_path`, at every creation order), and `_rewrite_start` attaches the deep copy at
  the already / drop sites too, so the returned config never aliases the input's block. `migrate()` is
  now pure and total on every env order - the docstrings' claim is true again, and the pins hold it
  (above (b): input equal to its deepcopy + `assertIsNot`).
- Verified with the review's own probe: `scratch/review_purity_probe.py`
  (`scratch/fix_pass/probe1_after.out`) - case A (already->move) and case B (drop->move), both with a
  pre-existing settings block: "input mutated: False" on every case (before: the input's settings gained
  `p40_expert` / `spec_pipe`).
- REPORT-update-env-migrate.md corrected per the review's note (14a6f2c739): the header carries the
  fix-pass correction; the section-1 purity bullet now states what the fixed code guarantees on every
  shape (F1 and F2 named); the files table's four rows updated to the fix tip. The section-3 run counts
  stay as the record of the original commit's runs - this report carries the fix pass's re-runs.

## The review's nits

### F3 - per-config re-parse cost ~0.65 s per config in --update - FIXED (60d57f25cd)

- The defect: `migrate()` re-derived the rename table and re-parsed serve/server.py (874 KB, ast) on
  every call - measured here: the ast parse is 0.578 s of the 0.583 s per call - and `do_update` loops
  over every config, so N configs cost N x ~0.6 s. The feature-OFF path also read the two source files
  per config, and a missing/unreadable one would crash do_update where it previously ran.
- The fix, the review's direction, both halves: `tools/migrate_renamed_env.py` gains `sources()` - the
  (table, deleted) pair derived ONCE per process (the sources are repo files and do not move under a
  running update), and `migrate()`'s table / deleted arguments default through it (an explicit argument
  still wins, per argument); `saguaro.py`'s `do_update` derives the pair once before the config loop and
  passes it to every `migrate()` call. The one try: a source that cannot be read (OSError / ValueError -
  the CLI's main() already caught ValueError from the same two calls) now warns and skips the migration
  for the run instead of aborting the update.
- Measured: 5x `migrate()` 3.27 s -> 0.43 s including the one derivation; the module's test run 13.6 s
  -> 3.9 s (the review's record: 55 s for the derivations alone); the whole tools.test_update_cli module
  (every test drives do_update) 64 OK in 13.5 s.

### F4 - the plan's "[!!]" marker renders as the house "[!]" - NOT FIXED, the manager's call

- Left as-is on the review's own grounds: it marks the finding "disclosed, manager's call" - "the
  manager may want the literal marker or an explicit acceptance of '[!]'". The house vocabulary
  (setup.py's ok/say/warn) carries no "[!!]"; the line's text matches the plan ("dropped (no 1.4
  setting)"); the deviation is disclosed in REPORT-update-env-migrate.md's Q2 with the one-line-change
  offer. Choosing between the plan's literal marker and the house marker is a user-facing wording
  decision the review explicitly reserves to the manager, not a coder fix - so the house "[!]" stands,
  and the decision is the manager's at merge (the Q2 offer stays open).

## Checks re-run by this pass (the plan's named ones, one at a time, CPU-only, the sanctioned venv python)

| check | result | log |
|---|---|---|
| tools.test_migrate_renamed_env | 24 OK in 3.9 s (the review's 22 + the 2 new pins; TMPDIR=scratch/tmp) | scratch/fix_pass/tip_module.out/.err |
| tools.test_update_cli (whole module) | 64 OK in 13.5 s (the review's 63 + the 1 new wiring pin; the system-python jinja2 artifact the review saw does not occur under the .venv python) | scratch/fix_pass/tip_update_cli.out/.err |
| tools suite (tools/run_tests.py, .venv python) | Ran 4462 - 4373 ok, 86 skipped, 3 failed, rc 1: the review's 4459 + this pass's 3 pins (all passing), and the SAME 3 failures as the review's run and the known base state, none touching the diff - test_rename_upstream's two whole-tree checks (56 files flagged; grep over the run's output for migrate_renamed_env / test_update_cli / saguaro.py / CHANGELOG: zero hits - no diff file is flagged) and test_repo_tidy on the tracked task papers (FOUR at the tip: FIX-REPORT.md, REPORT-int-14v.md, REPORT-update-env-migrate.md, REVIEW-RESULT.md - the standard task-branch state the review records, dropped at the merge) | scratch/fix_pass/tip_suite.out/.err |
| HIP syntax check `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201 (646/646, matching the review's record exactly); compile-only, nothing built or run. Never deferred | scratch/fix_pass/tip_hip.out |
| red runs (the pins against the unfixed code, evidence for F1/F2) | KeyError 'settings' through migrate() AND the do_update wiring; the F2 aliasing: the input config's settings gained the moved key on both subtests | scratch/fix_pass/red_module.err, red_wiring.err |
| the review's own probes, re-run post-fix | probe 1: "input mutated: False" on cases A, B, C; probe 2: the CLI --write through the F1 shape written and verified, rc 0 | scratch/fix_pass/probe1_after.out, probe2_after.out |

No CUDA build: the plan names none, and the house precedent (int-14v's review) is the same. The diff
carries no CUDA/HIP source - the fix is config-migration Python plus prose - and the HIP check above is
the compile-only check the harness requires, run here, never deferred.

## GPU tests left to the manager

Nothing in this diff needs a card (config-migration Python only; the HIP check is compile-only), and no
GPU test was run here - none was possible or needed. What a manager may still want, in the review's own
order (REVIEW-RESULT.md's "GPU tests left to the manager"):

1. a real `./saguaro.sh --update` on a 1.3.x install carrying a renamed switch (the coder's REPORT
   section 4; the manager's call - the wiring tests cover the path on a fake install);
2. after the fix: `--update` on a no-settings config with a deleted name listed BEFORE a renamed name
   (the F1 shape - now pinned at the module and do_update levels, scratch/fix_pass/red_* shows the
   pre-fix abort);
3. after the fix: `--update` on a config with a pre-existing settings block plus both an already-set and
   a movable name (the F2 shape - now pinned at the module level, scratch/fix_pass/red_module.err shows
   the pre-fix input mutation).

## What this pass did NOT change, and why

- The "[!!]" marker (F4): left to the manager - the review reserves the decision (above).
- CHANGELOG.md: no new bullet - the fix delivers the Fixed-since-rc1 bullet's claim on every env order
  (the crash and the aliasing were defects against the documented behaviour, not new user-facing
  features), and F3 is internal performance.
- serve/qfn_engine.py and serve/: untouched (the generator rule; zero serve/ paths in the fix pass's
  diff - tools/migrate_renamed_env.py, saguaro.py, the two test modules, REPORT-update-env-migrate.md,
  FIX-REPORT.md - and zero in the full branch diff f1664b305..HEAD).
- The 22 original tests: not one assertion weakened - the pins are purely additive (the suite's 4459 ->
  4462 tests, every original test still present and passing).
- The CLI's main(): still derives the pair once per CLI invocation with its own ValueError catch - the
  process-level cache serves the in-process callers (do_update, the test runs); no behaviour change.
- No BLOCKED.md: nothing blocked - both FIX-FIRST grounds were coder-fixable (as the review said), every
  check ran here, and F4 is a disclosed manager's call, not a missing tool or access.

## Commits of this pass (oldest first)

| commit | what |
|---|---|
| c2374633ee | the F1/F2 fix: `_rewrite_start()` - migrate()'s deep-copied settings at every creation site, attached before every move's `_set_path` whatever made the rewrite first; migrate() pure and total on every env order |
| d1eb2aad00 | the two test pins: `TheDeletedFirstAndTheAliasedSettings` (F1's order through migrate(); F2's already->move and drop->move shapes with a pre-existing settings block) + the do_update wiring on F1's shape |
| 60d57f25cd | F3: `sources()` - the pair derived once per process; do_update derives once before the config loop, behind one try (warn + skip on an unreadable source) |
| 14a6f2c739 | REPORT-update-env-migrate.md corrected per the review's note (the purity bullet, the header's fix-pass note, the files table) |
| (this commit) | FIX-REPORT.md, force-added past the shared exclude that names it (the house pattern; it replaces int-14v's FIX-REPORT.md, whose content stays in history at 344d46594) |