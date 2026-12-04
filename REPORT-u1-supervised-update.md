# REPORT - U1: a stock update path for supervised installs (`./saguaro.sh --update`)

Plan: `PLAN-u1-supervised-update.md` (owner, 12-04). Branch: `saguaro/q1-u1-supervised-update`, base `dev`
(5f32e9315). All work CPU-only; no GPU command was run (no CUDA/HIP binaries, no engine, no nvidia-smi).

## What changed

### Step 1 - `./saguaro.sh --update` (saguaro.py)

- New options: `--update`, `--ref <tag|branch|commit>`, `--configs-dir DIR`; `--config` is now repeatable
  (append). `--ref` also goes with `--setup` (a beta / development branch sets up exactly like a release - the
  owner's CHANNELS rule): the checkout moves to the ref first, then the normal setup runs.
- `checkout_ref(ref)` (saguaro.py, after `refresh_engine`): refuses a folder changed by hand
  (`git status --porcelain --untracked-files=no`), `git fetch --tags` (origin when it exists), checks out the ref
  (default: the highest release tag, `latest_release_tag()` - numbers, not text, non-version tags ignored), and
  prints what moved (`before -> after (ref); VERSION ...`).
- `do_update(a)`: after the checkout, for EVERY installed config - the `saguaro-*.json` at the root
  (`configs()`, both name families via `config_names`), plus the configs a supervisor names (`--config` repeated,
  `--configs-dir DIR`) - runs `refresh_engine(cfg)` (the existing rebuild of an engine whose source hash differs
  from `build/MAYA-BUILD.json`'s stamp; all backends, all targets) and `refresh_vision(cfg)` (the picture readers:
  `vision-glm` / `vision-qfn`, their own stamps). It never starts a server. Clear output per config:
  `checking the engine ...` / `engine rebuilt` / `engine already up to date`, then the summary line with the new
  version.
- Failed build: the engine from before stays in place - its bytes are copied to `<exe>.update-prev` before the
  rebuild and restored (`os.replace`) if the build stops (the cmake paths build in place and leave the old binary
  on failure; the backup makes the guarantee exact), the stamp is untouched, the exit code is 1, and the other
  configs are still processed. No backup is left behind on success.

### Step 2 - the supervised server says a stale engine (serve/server.py, serve/update.py, serve/web/settings.js)

- `serve/update.py`:
  - `engine_stale_note(root, cfg)` - the config's engine's build stamp (`build[-hip/-metal/-sycl]/MAYA-BUILD.json`
    by the config's backend) against the folder's current source hash (`setup.source_hash(setup.ENGINE_SOURCES)`,
    imported lazily): one line naming `./saguaro.sh --update` (or `START-SAGUARO.bat --update`), or None when the
    build matches / there is nothing to compare.
  - `channel(root)` - `release` (HEAD exactly a release tag) / `beta <branch>` (on a branch) / `commit` (detached,
    no tag) / None (no git). The dashboard's About shows it.
  - `Updater`: a beta folder asks origin for the branch's tip instead of GitHub's latest release
    (`_fetch_branch`), offers the update only when strictly behind the tip, and fast-forwards to it
    (`_update`); `info()` carries `channel`. A prerelease's `VERSION` line says so (the tree's is `1.3.0-dev`).
- `serve/server.py`: at start (after the supervisor is known) `svc.engine_stale = engine_stale_note(ROOT, cfg)`;
  under a supervisor it prints one loud line - `[saguaro] !!! ENGINE STALE: ...` - and never compiles (a supervised
  start would time out the supervisor's health check). `/health` carries `engine_stale`.
- `serve/web/settings.js`: About shows the stale-engine warning (also under a supervisor, where the Update card is
  hidden) and the channel line.

### Step 3 - docs/SETUP.md

- New section **"Running under llama-swap / systemd"**: update = `./saguaro.sh --update` then restart the
  supervised servers; what `--update` does (every installed config, `--config` / `--configs-dir`, never starts a
  server, a failed build keeps the previous engine); the stale-engine line and where it shows; the channels
  (release / beta <branch> / commit, prerelease VERSION, `--setup --ref` or a fresh clone + normal setup); a second
  install side by side (`/opt/llm/saguaro-beta`) with its own configs, build dirs, `var/`, ports and supervisor
  entry, sharing only the model FILES (`--models-dir`), never state; the note that a `saguaro.sh --config` unit
  already compiles at every start while a direct `serve/server.py` start does not.
- "Next time, and updating" points at the new section; the Options table gained `--update`, `--ref`,
  `--configs-dir`, `--config` rows.

### Step 4 - tests (tools/test_update_cli.py, serve/test_update.py)

- `tools/test_update_cli.py` (new, 16 tests): `--update` on a fake install (throwaway git repo, two release tags,
  build dirs, stamp files, cmake replaced): moves to the latest release tag (and to a named `--ref`), rebuilds
  only the stale engines, a second update builds nothing, a failed build keeps the previous engines and exits 1
  with no backup left, configs a supervisor names (`--config` + `--configs-dir`, deduplicated) are rebuilt, a
  dirty folder is refused; two installs side by side - each update leaves the other's files byte-identical
  (tree snapshots); `checkout_ref` (`--setup --ref`); the server's stale warning: `engine_stale_note`'s rule
  (changed source names the command, matching stamp silent, no stamp nothing to compare, HIP's stamp in
  `build-hip/`) and serve/server.py's wiring (the note, the loud line, `/health`'s field).
- `serve/test_update.py` (+152 lines): `channel()` (release / beta / commit / no git), the beta channel end to
  end (the branch's tip offered with the branch's own VERSION, the update fast-forwards to it, a folder at the
  tip or with a commit of its own is not "newer"), `engine_stale_note`. The existing tests were adapted where the
  semantics legitimately changed: the GitHub-path unit tests now use a checkout-less root (the real tree is on a
  branch = beta), and the "past the release" case asserts the beta channel (origin's tip behind HEAD: nothing
  offered).

### Files

- `saguaro.py` - `--update` / `--ref` / `--configs-dir`, repeatable `--config`, `checkout_ref`, `do_update`,
  `refresh_vision`, `latest_release_tag`, `_git`, `_git_last`, `RELEASE_TAG`.
- `serve/update.py` - `channel`, `engine_stale_note`, `Updater._fetch_branch`, beta `newer()` / `_update`,
  `info()["channel"]`.
- `serve/server.py` - the start's stale check + loud line, `svc.engine_stale`, `/health`'s `engine_stale`.
- `serve/web/settings.js` - About: stale warning + channel line.
- `docs/SETUP.md` - the new section, the pointer, the option rows.
- `tools/test_update_cli.py` (new), `serve/test_update.py` (extended).
- `serve/qfn_engine.py` and `engines/qfn/serve/server.py`: untouched (no regeneration needed).

## Tests run (CPU only, one module at a time) and results

| Module | Result |
| --- | --- |
| `tools.test_update_cli` | 16 OK |
| `serve.test_update` | 29 OK |
| `serve.test_dashboard` | 102 OK |
| `serve.test_server` | 222 OK |
| `tools.test_config_names` | 22 OK |
| `tools.test_maya_models` | 58 OK |
| `tools.test_maya_parallel` | 11 OK |
| `tools.test_maya_hip` | 64 OK |
| `tools.test_docs_testing` | 4 OK |
| `tools.test_setup_memlock` | 9 OK |
| `tools.test_tuning_doc` | 3 OK |
| `tools.test_docs_new_engines` | 7 OK |

`saguaro.py --help` lists the new options; `python -m py_compile saguaro.py` clean; `import serve.server` clean.

## GPU work left to the manager (none run here)

- A real `./saguaro.sh --update` on a production box (nvcc / hipcc rebuild of the real engines, the stamp swap).
- A real supervised start under llama-swap with a stale engine: the `!!! ENGINE STALE` line in the journal, the
  About warning, and that the health check is not timed out by the start.
- The dashboard's About in a browser: the channel line (release / beta / commit) and the Update button within a
  beta channel against a real origin.
- `tools/run_qfn_serve_tests.py` / the QFN engine card tests (unchanged code paths, listed for completeness).

## Open questions

1. `engine_stale_note` compares the shared build stamp; the Mac's own-stamp engines (Qwen4 / Inkling 2 Mini on
   Metal) have their own currency check (`qwen4_metal_current`) and could be warned about while current, or not
   warned about while stale. A warning only - never a compile - so it was left simple.
2. `--update` runs the checkout with the already-loaded (old) `saguaro.py`: the engines are rebuilt from the new
   source by the old code, as a `git pull` + restart does today. A two-pass update (re-exec after the checkout)
   was not added.
3. The channel of an install that sits on the repo's default branch (`main`) is reported as `beta main`, and its
   dashboard Update fast-forwards to the branch tip rather than offering the latest release tag. That is the
   owner's rule read literally ("updates within it"); if production boxes should keep the release-tag flow while
   on `main`, the channel rule needs one more word from the owner.
4. `tools/test_repo_tidy.py` keeps REPORT-/PLAN- files out of the product tree; this report follows the
   task-branch precedent (e.g. cabd0b9eb) and must be dropped at the merge.