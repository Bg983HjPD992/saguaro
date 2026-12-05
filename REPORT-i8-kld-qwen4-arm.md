# REPORT - i8-kld-qwen4-arm

Plan: `PLAN-i8-kld-qwen4-arm.md` (one step, from GitHub issues #3/#4): `tools/accuracy/vs_llamacpp.py` has a
`qfn` arm and glm/ds4/mm3 hooks but none for Qwen4; 1.3.0 runs Qwen4-35B-A3B on `saguaro-qfn-qwen4` (QFN's engine
compiled for its sizes - the only Qwen4 engine since d9fb15b53 removed the q36 runtime driver), so issue #4's
"KLD not measured" needs an arm for that engine. Done, committed per step; no GPU touched.

## What changed

**Step 1 (commit 7793f0333) - the arm** (`tools/accuracy/vs_llamacpp.py`, `tools/accuracy/test_vs_llamacpp.py`):

- `ARMS["qwen4"]`: three arms, each the compiled engine's own documented answer-changing switch, each citing
  docs + source (verified in this tree):
  - `kv-fp16` - `--kv fp16` over the compiled config's `--kv int8` (docs/SETTINGS.md:2347; parser
    `engines/qfn/src/program/generate.cpp:3076`); the qfn arm's suspect 1 on the same engine source.
  - `hc-q8-off` - `SAGUARO_HC_Q8=0`: the hyper-connection projections (`hc_*_up`, `hc_*_down_inject`,
    `output_hc_*`) from the pack's BF16 copy instead of the GGUF's own Q8_0 rows (docs/SETTINGS.md:2498;
    `engines/qfn/src/core/native_dense.cpp:54`, the BF16 rounding note at :58).
  - `ab-q8-off` - `SAGUARO_AB_Q8=0`: the GDN gates (`ssm_beta_alpha`, `blk.1.ple_value`) from the pack's BF16
    copy instead of the GGUF's Q8_0 rows (docs/SETTINGS.md:2499; `native_dense.cpp:426`).
- `check_arch_cfg(arch, cfg_path)` (vs_llamacpp.py, next to `arms_for`): `--arch qwen4` runs only against the
  setup's compiled-path config - `exe` must be the qwen4 build's binary (`saguaro-qfn-qwen4`, `.exe` suffix
  tolerated for the Windows build) and `args` must carry `--pack` and `--native`. A Flash-Next config (same
  `--pack`/`--native` on `saguaro-qfn`), a 1.2.x runtime-path Qwen4 config (`--native`, no pack) or a
  hand-written config is refused with what is missing, not silently scored against the wrong engine. Wired into
  `cmd_run` and `cmd_attribution`; other archs are untouched.
- The base measurement is the qfn arm's machinery unchanged: `run_arm` -> `tools/qfn/kl.py`'s `cmd_run`, so
  every Qwen4 arm dumps the same logits (`SAGUARO_LOGPOS` top-64 + `SAGUARO_DUMP_FIRST_LOGITS`), and the
  engine command is the config's own (`saguaro-qfn-qwen4 --serve` + its `--pack`/`--native` + kl.py's FIXED
  block + the arm's trailing overrides / env).
- Help/docs in the tool: module docstring paragraph (what the arm is, what is verified and what is not), and
  both `--arch` helps (`run`, `attribution`) now read `qfn / qwen4 (filled) / glm / ds4 / mm3 (hooks)`.
- Tests (`Qwen4Arms`, +2): the table carries the three documented switches with their exact args/env and a
  file:line citation in every `why`; `arms_for("qwen4", ...)` selects; `check_arch_cfg` accepts the
  compiled-path config (and the `.exe` name), ignores other archs, and refuses a Flash-Next, a 1.2.x
  runtime-path and a pack-less hand-written config, each naming what is missing. Test docstring updated.

**Step 2 (commit 49e2a6979) - the docs** (`docs/SETTINGS.md`): a "Measuring these switches against llama.cpp"
note after the path-B Build-switch table (the one documenting `SAGUARO_HC_Q8`/`SAGUARO_AB_Q8`): the tool, its
compiled-path-config base and refusal, the shared logits dump, `attribution --arch qwen4`'s arms, `--dry-run`
prints, the runs are the manager's.

No engine, setup or serve code touched; no GPU code built (nothing to build - Python + docs).

## Tests run and results (CPU only, one at a time)

- `tools/accuracy/test_vs_llamacpp.py` - the module for the file changed: **31 OK** (29 baseline before the
  change + the 2 new `Qwen4Arms`).
- The plan's `tools/test_setup_*.py`, each as its own `python -m unittest tools.test_setup_<m>`:
  amd 37 OK, buildlog 6 OK, **dash 45 ran / 3 failures (pre-existing, see below)**, download 2 OK, ds4 83 OK,
  hy4 35 OK, ik2 69 OK, intel 14 OK, ling 37 OK, memlock 9 OK, mm3 31 OK, qfn 169 OK (1 skipped), qwen4 97 OK,
  server_settings 6 OK, tui 25 OK, vswhere 10 OK.
- `tools/test_settings_doc.py` (CI's docs check for the file step 2 edits; not plan-named, run because it
  covers docs/SETTINGS.md): **6 ran / 1 error (pre-existing, see below)**; the 5 that read SETTINGS.md pass
  with the new note.
- Serve tests: none - no serve file touched (the plan's "the serve tests you touched" is empty here).

### Pre-existing failures on the base (not from this change; both proven base-side)

1. `tools/test_setup_dash.py`, 3 braille tests (`test_the_dots_come_from_graphs_braille`,
   `test_the_tall_form_is_two_rows_of_eight_levels`, `test_the_two_forms_are_pinned`): 9a3630eb9 (in the base,
   12-02) made `setup_dash.spark_braille` draw `graphs.braille(..., area=True)` (filled to the baseline, btop's
   look) but left the tests' expectation (`G.braille(...)` unfilled) and the `tools/goldens/` files at the old
   output. The files under test are byte-identical to the base (this branch's diff is 3 files, none of them
   dash/graphs/goldens) and nothing here imports them. Owner's call which side moves (regenerate the goldens
   with `SAGUARO_SNAPSHOT=1`, or update the tests' expectation to `area=True`).
2. `tools/test_settings_doc.py::test_qwen4_engine_reads_are_documented`: `FileNotFoundError` on
   `engines/qfn/src/qwen35/q36_engine.cu` - d9fb15b53 (in the base) removed the q36 driver but the test's scan
   list still names the file. Same proof: untouched by this branch.

## CPU dry run of the argument plumbing (the plan's "if possible")

Fixtures and outputs under `scratch/qwen4-dryrun/` (gitignored): a compiled-path config shaped like
`write_config_qwen4`'s (exe `build/qfn-qwen4/saguaro-qfn-qwen4`, `--pack`/`--native` + the compiled args), a
Flash-Next-shaped config, and a minimal set.json. With
`/opt/llm/saguaro/.venv/bin/python tools/accuracy/vs_llamacpp.py`:

- `run --arch qwen4 ... --dry-run` (rc 0): prints `saguaro-qfn-qwen4 --serve --pack ... --native ...` + kl.py's
  FIXED block + `--short-read`, env carrying `SAGUARO_LOGPOS`/`SAGUARO_LOGPOS_TOPK=64`/`SAGUARO_DUMP_FIRST_LOGITS`
  - the qfn arm's same dump; `--expert-profile-save` dropped by kl.py's DROP_VALUE, as designed.
- `attribution --arch qwen4 ... --dry-run` (rc 0): all three arms print with their switch in place - `--kv fp16`
  trailing the engine command (the parser's last copy wins), `SAGUARO_HC_Q8=0` / `SAGUARO_AB_Q8=0` in the env -
  and the compare hint at the end.
- Guard: the Flash-Next config under `--arch qwen4` is refused (rc 1) naming `exe saguaro-qfn is not
  saguaro-qfn-qwen4`; the same config under `--arch qfn` runs untouched (rc 0). `--arm qsa-dense` under qwen4
  is refused listing the qwen4 arms.

## GPU runs left to the manager (none done here)

On a card box with the Qwen4 model installed (1.3.x compiled path):

1. `vs_llamacpp.py build --out <set>` with `QFN_TOKENIZER` pointed at the Qwen4 pack's tokenizer (the config's
   `"tokenizer"` entry) - CPU, but it is the set the ids come from. (kl.py's `IM_START`/`IM_END` = 248045/248046
   carry over: the repo's own Qwen4 tools use the same ids - `tools/qwen4/batch_bisect.py:103`,
   `tools/qwen4/mtp_speed.py:46`, and `tools/qwen4/vision_pair.py` encodes the markers through the tokenizer.)
2. `ref --exec ...` - the llama-perplexity Q8_0 reference logits from the SAME GGUF the engine reads (a card).
3. `run --arch qwen4 --config <the setup's saguaro-qwen4-*.json>` (the base arm) and
   `attribution --arch qwen4 ...` (the three arms; the engine loads per arm, like kl.py).
4. `compare --set <set> --ref <ref> <run dirs>` - the KLD / same-top / NLL / bucket table (CPU).

## Open questions / observations (for the owner)

- The two pre-existing test failures above (dash braille goldens, test_settings_doc's q36 file list) - both
  base-side, both need an owner decision on which side is right.
- Stale 1.2.x prose around the compiled path, left alone as out of plan scope: docs/SETTINGS.md's section is
  still titled "Qwen4-35B-A3B (runtime engine)" and describes the removed q36 driver, and carries two
  duplicate `SAGUARO_GEO_QWEN4` rows (2497/2500) and two duplicate `SAGUARO_QWEN4_PATH` rows (2568/2569) for a
  switch d9fb15b53 removed; docs/MODELS.md still says Qwen4 "runs on the runtime path". The step-2 note sits
  after the Build-switch table (next to the switches it measures) regardless.
- `check_arch_cfg`'s flag test is token membership in `args` (the tool's existing `override_args` convention);
  a pathological config could hide `--pack` as another flag's value - not worth more than the setup's own
  configs, which the guard was written for.
- The qwen4 arms are verified in the source and documented, never run on a card here - like the glm/ds4 hooks
  they sit beside, the numbers are the manager's (the docstring and the SETTINGS.md note both say so).