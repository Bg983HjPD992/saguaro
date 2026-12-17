# REPORT - update-no-stamp

`--update` must not report success when an engine's build folder is empty. Base: `int-140b2`
(HEAD `2cb9dc67ec`, "Saguaro 1.4.0-beta.3 (prerelease)"). CPU only; no GPU, no engine, no `nvidia-smi`.

## The defect (the plan's record)

mortar, 12-17, v1.4.0-beta.3: `/opt/llm/saguaro-beta/build-hip` was EMPTY - an earlier, failed
Makefiles->Ninja migration of beta.1 (before `update-ninja-migrate`) moved it to
`/opt/llm/saguaro-beta-build-hip.makefiles-prev` and never put it back. Every later `--update`
printed, per config, "engine not checked (no build stamp in .../build-hip: nothing to compare the
engine with) - ./saguaro.sh --setup --rebuild compiles it here", ended "0/3 configs current" and
**exited 0** - so `release_gate`'s update step counted PASS, and the served smoke then failed with
"No such file or directory: .../build-hip/qfn/saguaro-qfn".

Two holes let that through: `--update` decided "current" from the build stamp alone (a missing
engine file was never looked at), and the gate took the update's exit code and nothing else.

## What changed

### 1. A missing engine is built, not reported up to date (`saguaro.py`, commit `9b507466f8`)

- `do_update` (`saguaro.py:4757`): a `("current", ...)` stamp verdict whose engine file is not
  there is downgraded to `"rebuild"`, so the engine takes the same clean rebuild a differing
  stamp's engine takes (`stamp_clean_rebuild`). A build that fails fails the run through the
  rollback that was already there. Before, an install whose engine file was deleted could print
  "N/N configs current" and exit 0.
- `stamp_clean_rebuild` (`saguaro.py:4301`): with no build record (`MAYA-BUILD.json` missing or
  empty) there is no compiler, no arch list and no llama.cpp to build with. An engine that is
  merely **unstamped but present** keeps today's answer (`refresh_engine`'s "nothing to compare"
  -> the "engine not checked" notice, rc 0). A config whose engine **file is missing** now
  `fail()`s - exit 1 - naming `--setup --rebuild`, instead of handing the run a "not checked"
  answer that exits 0.
- `engine_file_present(cfg)` (`saguaro.py:4195`) is the new helper for "the engine file is there".
- `stamp_clean_rebuild` takes `engine_present`: `do_update` passes its own notion - on Windows a
  running engine's file has been moved aside by `aside_if_in_use` before the check, so the config's
  path is momentarily empty while the engine from before is on disk. Passing `old.is_file()` keeps
  that case out of the new failure (a first cut using `exe.is_file()` broke
  `test_a_running_engine_that_is_up_to_date_moves_back`; it passes now).

### 2. The migration's leftover folder is named (`saguaro.py`, commit `d0a6a31e56`)

- `makefiles_leftover()` (`saguaro.py:4203`): `<tree>-<build-dir>.makefiles-prev` beside the tree
  (`ROOT.parent / f"{ROOT.name}-{BUILD.name}.makefiles-prev"`), the name the plan gives and the one
  mortar's failed migration used. `None` when it is not there.
- `note_makefiles_leftover()` (`saguaro.py:4212`): when the build folder is EMPTY and that folder
  exists, one line - where the folder from before is, and that it can be deleted once a good build
  is in it. A build folder that holds anything is not explained by a leftover, so nothing is said
  there.
- Called from `stamp_clean_rebuild`'s no-build-record branch, before the item-1 failure, so the
  operator sees the cause and the reason for the stop together.

### 3. The gate's update step reads the update's report (`tools/release_gate.py`, commit `5776d2f72b`)

- `_update_report_check(log)` (`tools/release_gate.py:560`): the generated bash block. The step
  fails on `0/N configs current`, on any `not checked` line (naming up to five), and on a run that
  wrote no report at all. A healthy report passes.
- `_step_update` (`tools/release_gate.py:582`): the update's whole output is kept
  (`2>&1 | tee update-gate.log`, inside the install), its own exit code is still honoured through
  `${PIPESTATUS[0]}` (a non-zero update still ends the step at once), and then the report is read.
- `_update_report_check_win(log)` (`tools/release_gate.py:1462`) and `_step_update_win`
  (`tools/release_gate.py:1484`): the win host's step, same rule, `Tee-Object` to the same log
  name. Pinned as text only - the win host's shell is PowerShell, not bash, and is not run here.
- `indented(text)` (`tools/release_gate.py:1514`): the shared one-level indent for the pasted block.

### 4. Tests, CHANGELOG, this report

- `tools/test_update_cli.py` (+4): a missing engine is built even when its stamp says current; a
  missing engine with no build record fails the run; an empty build folder names the leftover in
  one line; a full build folder says nothing about a leftover. Two helpers (`run_update_said`,
  `update_said_lines`) capture what `do_update` said.
- `tools/test_build_stamp.py` (+2, 1 retuned): `test_no_build_info_at_all_falls_back_to_the_source_refresh`
  now writes the engine file first - its title is the *unstamped-but-present* case, which item 1
  keeps as it was; without that line it exercised the missing-engine path and failed. New:
  `test_a_missing_engine_with_no_build_info_fails_the_run` and
  `test_an_empty_build_folder_names_the_migrations_leftover_folder`.
- `tools/test_release_gate.py` (+3): the report is the verdict in both steps' generated text; the
  Linux check's logic is run in bash over four reports (clean passes, `0/3 configs current` fails,
  one `not checked` fails, no report fails).
- `CHANGELOG.md` (commit `b9fa7c18cf`): the bullet, in a new `### Saguaro 1.4.0-beta.4 (prerelease)`
  section - see open question 1. `VERSION` untouched.

## Plan conformance

| # | item | done | commit |
|---|------|------|--------|
| 1 | a missing engine is built (the stamp-differing build), non-zero when that build fails; unstamped-but-present keeps today's notice | done | `9b507466f8` |
| 2 | the update looks for `<tree>-<dir>.makefiles-prev` beside the tree and says so in one line when the build folder is empty | done | `d0a6a31e56` |
| 3 | `release_gate`'s update step FAILs on "0/N configs current" or any "not checked" | done | `5776d2f72b` |
| 4 | tests for 1-3; CHANGELOG bullet in the next 1.4.0 beta section; REPORT untracked | tests + CHANGELOG done; the REPORT is **committed**, not left untracked - see open question 2 | `5776d2f72b`, `b9fa7c18cf`, this file |

## Files

- `saguaro.py` - items 1 and 2
- `tools/release_gate.py` - item 3
- `tools/test_update_cli.py`, `tools/test_build_stamp.py`, `tools/test_release_gate.py` - tests
- `CHANGELOG.md` - the bullet
- `REPORT-update-no-stamp.md` - this file

## Tests run (CPU only, `TMPDIR=$PWD/scratch`, one module at a time)

The plan names no test module; these are the three that cover what changed.

| module | result |
|--------|--------|
| `python -m unittest tools.test_update_cli` | **63 OK** (59 pre-existing + 4 new) |
| `python -m unittest tools.test_build_stamp` | **28 OK** (26 pre-existing, one retuned + 2 new) |
| `python -m unittest tools.test_release_gate` | **157 OK** (154 pre-existing + 3 new) |

Also run, ad hoc: `python -m py_compile` on every changed file, and `bash -n` on the generated
`_step_update` script (rc 0).

Not run: the rest of the `tools/` suite (the plan's "run only the test modules the plan names"),
ctest, and everything that touches a card.

## Left to the manager (GPU / real host)

1. **The mortar scenario end to end**: an install whose `build-hip/` is empty with
   `saguaro-beta-build-hip.makefiles-prev` beside the tree - `./saguaro.sh --update --ref <ref>`
   must exit non-zero, name the leftover folder in one line, and name `--setup --rebuild`; then
   after a good `--setup --rebuild`, a second `--update` must be clean and exit 0.
2. **A real HIP engine compile** through the new "missing engine is rebuilt" path on mortar
   (RX 9070 XT): the update compiling a missing `saguaro-qfn` into an empty `build-hip/`.
3. **The gate's update step on a real host** (mangonel / mortar / paul / mac), and the win host's
   PowerShell step on the VM - neither is runnable from here.
4. **The full `tools/` suite and ctest** on the merged tree.

## Open questions

1. **The CHANGELOG section.** The plan says "the next 1.4.0 beta section"; `v1.4.0-beta.3` is
   tagged and released, so the section created here is `1.4.0-beta.4`. `VERSION` is untouched -
   bumping it is the release commit's job (the beta.3 release commit `2cb9dc67ec` did both the
   heading and the bump). A release that prefers a different heading, or the bullet folded into
   beta.3's section, moves one line.
2. **The REPORT's fate.** The plan says "REPORT-update-no-stamp.md untracked", and
   `tools/test_repo_tidy.py::test_no_task_files_tracked` fails on a tracked `REPORT-*.md` (the
   shared `info/exclude` names it, and the manager force-added and then `git rm --cached`'d
   `REPORT-int-140b2.md` for exactly that reason). This run's instruction says to commit it, so it
   is committed here with `-f` past the exclude. `git rm --cached REPORT-update-no-stamp.md`
   restores the lint if the manager wants the tree clean before the merge.
3. **A missing engine on a foreign path (M1).** A config naming an engine built elsewhere
   (`version_engine_targets` does not know the file) still takes `refresh_engine`'s M1 warning and
   is "not checked" with rc 0 - `--update` does not build an engine it does not build. Item 3 makes
   the gate fail it, but `--update` itself still exits 0. Should a *missing* engine on a foreign
   path also exit non-zero?
4. **The leftover's name.** `makefiles_leftover()` looks for exactly
   `<tree>-<build-dir>.makefiles-prev` beside the tree, the one name the plan gives. An install
   whose migration used another name, or moved the folder elsewhere, gets no line - the run still
   fails on the missing engine (item 1), so nothing passes silently.
5. **An install with no configs.** `--update` prints "No installed configs: there is nothing to
   rebuild" and returns 0 with no "configs current" line, so the gate's new check passes it (only
   `0/N configs current` and `not checked` fail, per the plan's wording). Deliberate, or should a
   gate run with no installed configs fail?
6. **Cosmetic:** the item-1 `fail()` prints setup.py's "Setup stopped. Fix the item above and run it
   again" footer inside an `--update` run, where the wording is about a setup. Left as it is (one
   `fail` call, the house idiom); a dedicated update-time footer would touch every `fail` in the
   update's path.

## Rules checked

`SPEC-saguaro.md` is not in this worktree, so the rules are named as the code and the plans name
them: **BLD-1** (every setup build is Ninja; a folder configured with another generator is migrated,
never refused - items 1-2 work inside that rule, the leftover line explains a folder the migration
moved), **BLD-5** (per-object freshness - untouched: the new `"rebuild"` downgrade happens before
the manifest check and takes the same clean rebuild), **UPDATE 1** (the update never rebuilds
incrementally - item 1 sends a missing engine to the same `stamp_clean_rebuild`), **H1** (a
non-CUDA config's stamp and engines live in that backend's build folder - `makefiles_leftover`
follows `BUILD`, so `build-hip/`, `build-metal/`, `build-sycl/` all name their own leftover),
**M1/L1/L2** (an engine built elsewhere and an unstamped engine keep their answers - asserted by
`test_a_config_whose_engine_is_not_one_of_this_versions_says_so` and
`test_no_build_stamp_says_not_checked`, both unchanged and passing), and **VER-6/R24** as the reason
item 3 exists (a gate that passes a step that checked nothing). `spec.lock`, the `@rule` tags and
`serve/qfn_engine.py` untouched.

## Run notes

- No GPU, no CUDA/HIP build, no engine, no `nvidia-smi`; no path outside the worktree; relative
  paths only; no `cd`, no `git stash`, no `git add -A` (named paths only, one commit per numbered
  step); no sub-agents; no questions asked; scratch under `scratch/` only.
- `scratch/` holds the two intermediate copies of the edited files used to split items 1 and 2 into
  separate commits; `scratch/` is git-ignored.