# FIX-REPORT - the fix pass over REVIEW-RESULT.md (round 1, at bb5d6c2fe), kl-settings-file

The review's one FIX-FIRST finding (F1) is fixed and committed (`3fcc9f77a4`); the review carries no nits;
the INFO items are answered below (I1: no code change, with the evidence; I2: the list the plan's sweep item
asks for). Every check the plan names was re-run at the fix tip, CPU only. All work CPU-only in this
worktree: no GPU, no engine, no nvidia-smi load, no CUDA/HIP test binary (the HIP syntax check is
compile-only). Relative paths only; scratch/ for every log; named-path commits, never `git add -A`; no
attribution lines; nothing pushed (the manager's); no sub-agents; no BLOCKED.md owed (F1 was coder-fixable
here - the review said so, and it was).

## F1 (FIX-FIRST) - the calibrate driver's strata family: FIXED, `3fcc9f77a4`

The finding: the strata family - QFN's hardware tuning (`tools/calibrate_driver/strata.py:4`) - started the
QFN engine from a config WITHOUT `--settings-file` through its own default launcher (the one used whenever no
`start_engine` is injected), on two documented paths: the CLI `python tools/calibrate_driver.py strata
<config>` (the command `tools/calibrate.py:25` prints) and `setup.py`'s `calibrate_config`. On a QFN config
whose "settings" block names a key, the tuning sweep measured with the block OFF (the plan's bug class,
verbatim) and wrote the tuned `--pcie-frac` / `--spec-min-p` / `--pool-workers` into the config from that
measurement.

What changed - the branch's own established pattern, exactly as the finding prescribed:

- `tools/calibrate_driver/strata.py` - `run(cfg, say, start_engine=None, config_path=None)`: when the run
  builds its own launcher (no `start_engine` injected) and `config_path` names the config on disk, the ONE
  builder `tools/settings_schema.py`'s `qfn_settings_args(cfg, config_path)` appends `--settings-file
  <the absolute config path>` - the path, never the values (CFG-1) - to every start argv the launcher builds
  (the main sweep and each worker restart). A bad block raises `SettingsError` before the first start;
  `config_path=None` leaves the block off, byte-identical as before (the feature-OFF pin the branch keeps).
- `tools/calibrate_driver/__init__.py` - `_measure`'s strata branch threads `config_path` through, as the qfn
  branch already did (`:68-70`); the `_measure`/`run_family` docstrings now say qfn's AND strata's engines read
  the block from it. The CLI (`main` -> `run_family(..., config_path=a.config)`) needed no change - it already
  passed the config's file; the strata branch dropped it.
- `setup.py:1055` - `calibrate_config`'s `CAL.run(cfg, say=say, config_path=cfg_path)` rides the same fix (the
  review: "setup.py:1055 rides the same fix"; no production caller today, the tests call it - a bad block is
  caught by the existing `except Exception` and leaves the defaults, as any failed tuning does).
- Production was already right and stays untouched: `saguaro.py:7510`'s `qfn_hardware_calibration` injects
  `CQ.start_qfn_engine(cfg, cfg_path)`, so `./saguaro.sh --calibrate` on a QFN config never reaches the
  default launcher; `qfn_draft_calibration` likewise (`CQ.run(cfg, say=say, config_path=cfg_path)`).
- The fakes that follow the new signature (the suite's first run at the fix caught the two I first missed -
  disclosed below): `tools/test_calibrate_driver.py`'s two `strata.run` recorders (the first now also pins
  that the CLI's threading reaches `strata.run`: `run_family(..., config_path=...)` -> `seen["config_path"]`),
  `tools/test_calibrate.py`'s `SetupIntegration` fake (pins that setup passes the config's file),
  `tools/test_machine_profile_load.py`'s two recorders.
- The plan's "one test per fixed tool" test for this path - `tools/test_kl_settings_file.py`'s new
  `StrataDefaultStart` (3 tests, the `CalibrateStart` shape as the model; CPU only: `serve.server.StrataEngine`
  a recording stand-in, the tokenizer a fake over `strata_tokenizer`'s own file shapes, fixtures under
  `scratch/`): the default start carries `--settings-file <abs path>` and the sweep runs to its result;
  without a path the start argv is the measured args unchanged; a bad block stops the start before the run
  reads a tokenizer. The module is now 18 tests, all pass.

The CHANGELOG bullet (`CHANGELOG.md:208-214`, "the calibrate driver ... start now carry the config's
'settings' block") - the review's note that it was "one path ahead of the code until F1 lands" - is now true
of the driver's QFN paths (both the qfn and the strata family); no CHANGELOG edit is owed: the bullet is about
the tools that start the QFN engine, and the driver's other families start engines that have no reader at all
(I2 below), so there is nothing for them to carry.

## Nits

None - the review carries none ("### Nits: None.").

## INFO (no action asked) - answered

- **I1 (the draft family's same-pattern launcher, `tools/calibrate_driver/draft.py:162-166`): no code change,
  deliberately.** The review says the pattern is "worth taking in the same pass as F1", but also (I2, verified
  first-hand) that draft.py's launcher starts an engine that reads no `--settings-file`, so "no change needed
  is right". The evidence backs leaving it: the draft family's default launcher starts the config's own `exe`
  through `serve.server.engine_args`, and the family is reachable only for a config whose args carry `--dflash`
  (the CLI guard, `tools/calibrate_driver/__init__.py:181`) - today those are GLM configs (saguaro-glm:
  `families/glm.py`'s DFlash2 drafter); QFN configs draft with `--mtp`, and `saguaro.py:7281-7282` routes the
  qfn family's speed calibration to `qfn_draft_calibration` (the fixed qfn path). Only `engines/qfn` carries the
  reader (`engines/qfn/include/strata/core/settings_file.hpp`), and the `src/`-tree engine the other families
  start treats an unknown flag as FATAL (`src/program/generate.cpp:6184-6189`: "An unknown flag is an ERROR and
  not a warning ... unknown argument ... return 2") - so appending `--settings-file` to that launcher would
  BREAK the draft family for the GLM configs it serves the moment a config path is threaded, not fix it. If the
  draft family ever becomes QFN-reachable (a QFN config drafting with `--dflash`), the strata/qfn pattern
  applies there: a `config_path=None` parameter plus the one builder in the default launcher's argv.
- **I2 (the report's sweep list omits the driver's other family launchers): listed here, per the plan's "list
  them".** Each verified by the review first-hand, and re-confirmed against the code at the fix tip:
  - `tools/calibrate_driver/glm.py:299` - starts saguaro-glm (the GLM engine): no `--settings-file` reader.
  - `tools/calibrate_driver/ds4.py:111` - starts saguaro-ds4 (DeepSeek): no reader.
  - `tools/calibrate_driver/ds4_tp.py:242` - starts saguaro-ds4 (DeepSeek, --tp): no reader.
  - `tools/calibrate_driver/mm3_prefill.py:88` - starts the MiniMax engine, and not even a `--serve` start: no
    reader.
  - `tools/calibrate_driver/draft.py:166` - starts saguaro-glm (the DFlash2 vs MTP comparison; see I1 above):
    no reader.
  None of the five needs the flag: only `engines/qfn` reads `--settings-file`, and each of these families'
  configs names a non-QFN engine. The report's "swept, no change needed" section (`REPORT-kl-settings-file.md`
  section 3) listed the driver's qfn family under "Fixed" without enumerating these five; this list completes
  it.
- **I3 (the suite's failure set) / I4 (the HIP record):** re-run at the fix tip - below. The suite's failure
  set equals the base's documented state (this run: the IdleScreen load flake passed, so 3 failures + 1 error
  instead of the review's 4 + 1 - the same documented set less the flake).
- **I5 (the pre-existing `vision_pair.py` / `vs_llamacpp.py` breakage):** outside this plan, already noted for
  the manager in `REPORT-kl-settings-file.md` section 3 and Q3; untouched.
- **I6 (the AUDIT citations):** verified by the review; nothing further asked.
- **I7 (commit hygiene):** kept - the fix commit is one named-path add, no attribution lines,
  `serve/qfn_engine.py` zero diff (the hand-edit ban; the change never needed it - the family module builds its
  own argv).

## Checks run at the fix tip (CPU only, one at a time, the sanctioned venv python)

| check | result |
|---|---|
| tools.test_kl_settings_file (the plan's test module, run first) | 18 tests OK - the 15 prior plus the 3 new `StrataDefaultStart` (log `scratch/fix-kl-tests.{out,err}`) |
| the edited modules, one at a time | tools.test_machine_profile_load 17 OK; tools.test_calibrate_driver 57 OK; tools.test_calibrate 14 OK |
| tools suite (the plan's item 7), run 1 at the fix | Ran 4454 - failures=3, errors=3, skipped=86: the base's documented set PLUS 2 regressions of mine - `test_machine_profile_load`'s two `strata.run` recorders with the old signature (the suite caught what my first pass missed); fixed in the same commit `3fcc9f77a4` (logs `scratch/fix-tools-suite.{out,err}`) |
| tools suite (the plan's item 7), run 2 at the fix tip | Ran 4454 - failures=3, errors=1, skipped=86: every one the base's documented state - the `test_rename_upstream.RealTree` pair, `test_repo_tidy.test_no_task_files_tracked` on the four tracked task papers (the standard task-branch state; this report replaces the tracked `FIX-REPORT.md` in place, so the set is unchanged), and `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen` (the host-state error the int-14v round-2 review documented AT THIS BASE - zero diff on the traceback files); the IdleScreen load flake passed this run. No failure touches the diff; the 18 new-module tests pass (logs `scratch/fix-tools-suite-2.{out,err}`) |
| HIP syntax check (the brief's exact command, `--rocm ... --ggml ... --arch gfx1201 -j 16`, compile-only) | rc 0 - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" - the report's record exactly; never deferred (log `scratch/fix-hip-syntax-check.out`) |
| CUDA build | not run: the plan names none and the fix carries no CUDA source (Python only) |
| serve modules | not run: the plan names the tools suite only; `serve/test_settings_load.py`'s contract stays pinned from inside the suite (`ServerWrapper`) and left to the manager (CPU, below) |

## GPU tests left to the manager (this run: no GPU, no engine, no load)

1. (the review's addition, now that F1 is fixed) `python tools/calibrate_driver.py strata
   <qfn-config-with-a-settings-block>` - the tuning's engine start must carry `--settings-file` (the engine
   log's load lines show the block read), and the kept `--pcie-frac` / `--spec-min-p` / `--pool-workers` must
   come from a sweep measured WITH the block. `setup.py`'s `calibrate_config` rides the same launcher (no
   production caller today).
2. (the report's 1-7, unchanged) the real `tools/qfn/kl.py run` / `tools/qfn/speed.py --config` on a QFN config
   with a settings block; `./saguaro.sh --calibrate` / `--speed-calibration` / `--bench` / `--bench --compare
   <other>` on one; `tools/calibrate_driver.py qfn <config>`; `serve/test_settings_load.py` (CPU); the
   `saguaro/q1-p40-expert-on` merge-conflict check (`REPORT-kl-settings-file.md` section 6).

## Rules checked

CFG-1 (the fix carries the config's PATH, never the values - the one builder `tools/settings_schema.py:494-511`;
the new tests assert the values never appear on argv) and CFG-7 (no read moved: the block's read stays in the
shared builder; `tools/test_cfg7_completeness.py`'s pin is untouched by this diff). Worktree-contained (the
toolchain paths appear only as the brief's HIP arguments; the venv python only as the brief sanctions it);
`scratch/` for every log and temp file; relative paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`;
no sub-agents; no questions asked (unattended); one test run at a time; named-path commits, no `git add -A`; no
`Co-Authored-By`/`Claude-Session`/`Assisted-by` lines; nothing pushed; `serve/qfn_engine.py` zero diff; no
`BLOCKED.md` (nothing blocked - F1 was coder-fixable and was fixed; the review found no ground needing the
manager). The HIP syntax check ran and passed, never deferred. The review's FIX-FIRST is answered with a commit
(`3fcc9f77a4`) and its per-tool test; this FIX-REPORT is the second commit.