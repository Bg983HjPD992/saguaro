# REPORT - U1b: rebase u1 (`./saguaro.sh --update` for supervised installs + update channels) onto 1.3.1

Plan: `PLAN-u1b-supervised-update-rebase.md` (owner). Branch: `saguaro/q1-u1b-supervised-update-rebase`, base
`saguaro/dev` (= 1.3.1 + i8, tip `5ae90f1c5`). The work ports the commits of `saguaro/q1-u1-supervised-update`
(whose review PASSED - MERGE-WITH-NITS) onto 1.3.x with `git cherry-pick`, resolving `saguaro.py` against 1.3.x, with
the behaviour exactly as the reviewed u1. All work CPU-only: no GPU command was run (no CUDA/HIP test binary, no
engine, no nvidia-smi load). Nothing outside the worktree was read or written; temp files and logs are under
`scratch/`. Every changed file compiles and `import serve.server` is clean.

## What changed

### The port

17 code commits cherry-picked from `saguaro/q1-u1-supervised-update` onto the 1.3.x base, in order, each its own
commit (original author and message preserved). The three report-only commits were skipped, as the plan says (they
never go in the repo): `7cb7bd5eb` (REPORT-u1-supervised-update.md), `f943b1fa4` and `cde3213b3` (FIX-REPORT.md). No
REVIEW-RESULT / FIX-REPORT / REPORT file is in the tree (`git ls-files` clean of them).

What the feature is (unchanged from the reviewed u1): `./saguaro.sh --update [--ref <tag|branch|commit>]` - fetch and
check out a ref (default: the latest release tag), then rebuild the engines and picture readers of every installed
config whose source changed, in the install's own build dirs, never starting a server; a failed build leaves the
engine from before in place (its copy kept beside it and restored, the stamp going back with it) and exits non-zero.
A supervised start says in one loud line when the engine is stale (it never compiles: that would time out the
supervisor's health check), `/health` carries the note and the dashboard's About shows it. The channels (release /
beta <branch> / commit) and `--update`'s / the Updater's behaviour within a channel. `--ref` also goes with `--setup`
(a beta branch sets up exactly like a release). `--config` is repeatable; `--configs-dir DIR` rebuilds a supervisor's
own configs too.

### The three conflicts resolved against 1.3.x

1. **`7870bc78e` (the --update core, saguaro.py).** The new `--update` block (RELEASE_TAG, `_git`, `_git_last`,
   `latest_release_tag`, `refresh_vision`, `do_update`) landed where 1.3.x had added `refresh_metal_inputs` (the
   Mac's own-stamp Qwen4 / Inkling-2-Mini reader + `--mtp` check). Both kept: `refresh_metal_inputs` first, then the
   `--update` block. The block itself is byte-identical to the reviewed u1 (verified by extraction + diff).

2. **`adfc77cbf` (L8, CHANGELOG).** The auto-merge put the U1 bullet at the end of the *1.2.17* section (it matched a
   `### Saguaro 1.2.16` context). This branch has no `1.3.0 (unreleased)` section any more - its top is the released
   `### Saguaro 1.3.0 (2026-12-04)`, whose "Known issues (fixed in 1.3.1)" names 1.3.1 as the next release. The bullet
   now opens a new `### Saguaro 1.3.1 (unreleased)` section at the top (see open question 4). The commit was amended
   (unpushed) and its message notes the rebase; the bullet text is the reviewed u1's.

3. **`85f36cc8d` (M1, refresh_engine).** 1.3.x added `qfn_qwen4_exe().resolve(): QFN_QWEN4_TARGET` to the `own` map
   (Qwen4's compiled target - "Qwen4 setup is compiled-only"). M1's restructure (split `if not meta` from
   `if exe not in own`, warn and leave an engine that is not one of this version's builds) is applied on top, keeping
   1.3.x's `qfn_qwen4_exe` entry. The resulting `refresh_engine` differs from the reviewed u1's only by 1.3.x's
   additions (verified by function-level diff): the `refresh_metal_inputs` call for metal, the `QFN_QWEN4_TARGET`
   entry, and the metal branch's `target in (QFN_TARGET, QFN_QWEN4_TARGET)`.

### `saguaro.py` resolved against 1.3.x (the plan's list)

- **The q36 runtime setup branch is gone:** nothing in the update path or its tests references q36 (`grep -i q36
  tools/test_update_cli.py` empty).
- **Qwen4 setup is compiled-only:** `refresh_engine`'s `own` map knows `qfn_qwen4_exe` (the compiled Qwen4 target) and
  the metal branch compiles `QFN_QWEN4_TARGET`; the Mac's own-stamp Qwen4 engine (`qwen4_metal_exe`) is handled by the
  `mac` dict's early return, as in 1.3.x. So `--update` checks and rebuilds a stale compiled-Qwen4 config.
- **New flags `--allow` / `--idle-unload`:** present in 1.3.x's argparse, no clash with `--update` / `--ref` /
  `--configs-dir` (verified in `--help` and the parse_args validation region).
- **saguaro-data folder rule, per-quant packs:** 1.3.x behaviours outside the u1 diff; untouched.

### Verified identical to the reviewed u1 (byte-for-byte, by extraction + diff)

The `--update` block; `vision_step`, `vision_encoder_ready`, `qfn_vision_reader`, `compile_vision`,
`compile_vision_qfn`; `main()`'s whole parse_args-to-banner validation region (the `--update` / `--ref` /
`--configs-dir` options, the `--config` repeat handling, the `--update --setup` and `--configs-dir` refusals, the
repeated-`--config`-without-`--update` warning, the `--setup --ref` `checkout_ref` block); `saguaro_version.py`
(RELEASE_TAG); `serve/update.py` (channel, engine_stale_note, Updater._fetch_branch, beta newer()/_update,
info()["channel"]); `serve/test_update.py`; `tools/test_update_cli.py`; `serve/web/settings.js`. `serve/server.py`'s
added lines are identical (auto-merge clean): the `engine_stale_note` import, `svc.engine_stale`, the start's stale
check + loud `!!! ENGINE STALE` line after the supervisor is known, `/health`'s `engine_stale`.

## Files

- `saguaro.py` - `--update` / `--ref` / `--configs-dir`, repeatable `--config`, `checkout_ref`, `do_update`,
  `refresh_vision`, `vision_stamp_current`, `latest_release_tag`, `_git`, `_git_last`; `RELEASE_TAG` now imported from
  `saguaro_version`; `refresh_engine`'s M1 warning.
- `saguaro_version.py` - `RELEASE_TAG` (the one release-tag shape, shared by `--update` and the dashboard's compare).
- `serve/update.py` - `channel`, `engine_stale_note`, `Updater._fetch_branch`, beta `newer()` / `_update`,
  `info()["channel"]`, `RELEASE_TAG` import.
- `serve/server.py` - the start's stale check + loud line, `svc.engine_stale`, `/health`'s `engine_stale`.
- `serve/web/settings.js` - About: stale warning + channel line.
- `docs/SETUP.md` - the "Running under llama-swap / systemd" section, the "Next time, and updating" pointer, the
  `--update` / `--ref` / `--configs-dir` / `--config` option rows.
- `CHANGELOG.md` - the U1 bullet, in a new `### Saguaro 1.3.1 (unreleased)` section (see open question 4).
- `tools/test_update_cli.py` (new, 34 tests), `serve/test_update.py` (extended).
- `serve/qfn_engine.py` and `engines/qfn/serve/server.py`: untouched (no regeneration needed - the u1 diff never
  touches them; confirmed by `git diff --stat 5ae90f1c5 HEAD`).

## Tests run (CPU only, one module at a time, venv Python, TMPDIR under scratch/)

The plan names `tools/test_update_cli.py` and `tools/test_setup_*.py`; those are the only modules run.

| Module | Result |
| --- | --- |
| `tools.test_update_cli` | **34 OK** (the reviewed u1's count) |
| `tools.test_setup_amd` | 37 OK |
| `tools.test_setup_buildlog` | 6 OK |
| `tools.test_setup_dash` | 45 tests, **4 FAILED** - the plan's pre-existing braille/Start four (3 braille goldens: `test_the_dots_come_from_graphs_braille`, `test_the_tall_form_is_two_rows_of_eight_levels`, `test_the_two_forms_are_pinned`; 1 Start: `test_only_maya_s_tabs_and_starting_maya_before_it_runs`) |
| `tools.test_setup_data_folder` | 14 OK |
| `tools.test_setup_download` | 2 OK |
| `tools.test_setup_ds4` | 83 OK |
| `tools.test_setup_hy4` | 35 OK |
| `tools.test_setup_ik2` | 69 OK |
| `tools.test_setup_intel` | 14 OK |
| `tools.test_setup_ling` | 37 tests, **1 FAILED** - `test_model_step_checks_the_sha256`, a **pre-existing flake** (see below) |
| `tools.test_setup_memlock` | 9 OK |
| `tools.test_setup_mm3` | 31 OK |
| `tools.test_setup_qfn` | 169 OK (skipped=1) |
| `tools.test_setup_qwen4` | 86 OK |
| `tools.test_setup_server_settings` | 11 OK |
| `tools.test_setup_tui` | 25 OK |
| `tools.test_setup_vswhere` | 10 OK |

`saguaro.py --help` lists `--update` / `--ref` / `--configs-dir` / the repeatable `--config`; `python -m py_compile`
clean on every changed file; `import serve.server` clean.

### The two non-green modules

- **`test_setup_dash`'s 4** are exactly the pre-existing braille/Start failures the plan names (the 3 braille goldens
  are the `D.spark` vs `graphs.braille` pin and the tall form; the Start one is the `Starting Saguaro` card text).
  They are base-side, not touched by this diff (which changes no dashboard code).
- **`test_setup_ling`'s `test_model_step_checks_the_sha256`** is a **pre-existing flake**, not one of the plan's four
  and not caused by this rebase: it fails ~3 runs in 5 and passes on a re-run (measured: OK/FAILED/FAILED/FAILED/OK,
  and the full module FAILED/FAILED/OK). The test file and every function under test (`ling_model_step`,
  `ling_choose_quant`, `set_up_ling`) are **byte-identical to the base** `5ae90f1c5`, and this diff touches none of
  the sha256 / manifest / Ling code (confirmed by `git diff 5ae90f1c5 HEAD` and a function-level diff). It is left
  unfixed as out of scope, noted for transparency.

## Push

The plan says "and push", but this run's permission rules deny `git push` (the `git push*` pattern is denied), so the
branch is committed locally and ready, not pushed. The branch is `saguaro/q1-u1b-supervised-update-rebase`, 18 commits
on `5ae90f1c5` (17 cherry-picked code commits + this report); the sibling task branches live on the `saguaro` remote
(ksanislo/saguaro), which is where this one should be pushed (`git push saguaro
saguaro/q1-u1b-supervised-update-rebase`). Left to the manager.

## GPU work left to the manager (none run here)

Carried from the reviewed u1's report and fix-report, unchanged by this rebase:

- A real `./saguaro.sh --update` on a production box (nvcc / hipcc rebuild of the real engines, the stamp swap).
- A real `./saguaro.sh --update` on a **HIP / Metal / Intel** box - where H1 shows: before the fix every config said
  "already up to date" and nothing was rebuilt; after it, the config's own build folder (`build-hip/` etc.) is checked
  and the stale engine rebuilt there.
- `./saguaro.sh --update --ref <branch>` on a host whose **local branch exists and is behind origin** - where H2
  shows: HEAD must end at origin's tip after the fix (and a diverged branch must be refused, not silently left).
- A real supervised start under llama-swap with a stale engine: the `!!! ENGINE STALE` line in the journal, the About
  warning, and that the health check is not timed out by the start (including the source-hash cost, M2/L2).
- The two-model supervised start (M3: the stale note stays silent by design).
- A real `--update` with a picture reader whose compile fails (exit 1, the engine and reader from before in place).
- The dashboard's About in a browser: the channel line (release / beta / commit) and the Update button within a beta
  channel against a real origin (L1: the channel line is hidden while the model is off).
- `tools/run_qfn_serve_tests.py` / the QFN engine card tests (unchanged code paths, listed for completeness).

## Open questions

1. `engine_stale_note` compares the shared build stamp; the Mac's own-stamp engines (Qwen4 / Inkling 2 Mini on Metal)
   have their own currency check (`qwen4_metal_current`) and could be warned about while current, or not warned about
   while stale. A warning only - never a compile - so it was left simple, as in the reviewed u1.
2. `--update` runs the checkout with the already-loaded (old) `saguaro.py`: the engines are rebuilt from the new
   source by the old code, as a `git pull` + restart does today. A two-pass update (re-exec after the checkout) was
   not added.
3. The channel of an install that sits on the repo's default branch (`main`) is reported as `beta main`, and its
   dashboard Update fast-forwards to the branch tip rather than offering the latest release tag. That is the owner's
   rule read literally ("updates within it"); if production boxes should keep the release-tag flow while on `main`,
   the channel rule needs one more word from the owner. (H2's fix makes that fast-forward real for the CLI path too.)
4. **(this rebase)** The CHANGELOG bullet (L8) now opens a `### Saguaro 1.3.1 (unreleased)` section: this branch's
   CHANGELOG has no `1.3.0 (unreleased)` section (its top is the released 1.3.0, whose "Known issues (fixed in 1.3.1)"
   names 1.3.1). If the `release/1.3.0` branch's real `### Saguaro 1.3.1 (2026-12-05)` notes are merged into dev later,
   the two 1.3.1 sections need reconciling - the manager's merge call.
5. **(this rebase)** `tools/test_setup_ling.py::test_model_step_checks_the_sha256` is flaky on this host (fails ~3/5
   runs, passes on a re-run). Pre-existing and unrelated to this diff (the test and the code under test are
   byte-identical to the base); left unfixed as out of scope. Worth a separate look if it keeps biting the gate.
6. The four `test_setup_dash` failures are pre-existing/base-side (the plan says so; re-verified here as the same
   four). Not touched by this diff.