# REPORT-kl-settings-file.md — tools/qfn/kl.py passes --settings-file like the server (GitHub #33)

Branch `saguaro/q1-kl-settings-file`, base `f1664b305` (saguaro/q1-int-14v, LOCAL). Five commits carry the work
(`303226d7e`, `0444972a6`, `9feb34669`, `959faf3cf`, `de4c2629b`); this report is the sixth. Nothing pushed, no
VERSION change (the rc1 cut and the bump are the manager's at tag time, the `9cf7ef517` precedent).

## 1. The bug and the fix

`tools/qfn/kl.py`'s `engine_cmd()` built the engine command from `cfg["args"]` and never added `--settings-file`,
so a key in a config's `"settings"` block was OFF in every KL run the tool started — the engine's reader
(`engines/qfn/include/strata/core/settings_file.hpp`) only sees the block through the config's path on argv. The
server has always done it right (`serve/server.py`'s `qfn_settings_args`: validate the block, then
`--settings-file <absolute config path>` — the path, never the values).

The fix, per the plan: the helper is **moved, not copied** — `tools/settings_schema.py`'s new
`qfn_settings_args(cfg, config_path)` is the one implementation (validate the block, `SettingsError` carrying every
problem on a failure, then the flag; a config without the block is valid and still carries it, the engine's reader
defaulting it). `serve/server.py`'s `qfn_settings_args` keeps its `ConfigInvalid` contract as a thin wrapper over
it (same `config_invalid: ...` messages; `serve/test_settings_load.py`'s `from serve.server import ConfigInvalid,
qfn_settings_args` stands). Every tool that starts the QFN engine from a config now calls the shared builder
(section 3 lists them all, fixed and not).

`serve/qfn_engine.py`: zero diff (the plan's hand-edit ban; the change never needed it — the tools build the argv
themselves).

## 2. What changed, by commit

| commit | files | what |
|---|---|---|
| `303226d7e` (step 1) | `tools/settings_schema.py`, `serve/server.py`, `tools/qfn/kl.py` | the shared `qfn_settings_args` builder; the server wrapper; `kl.py`'s `engine_cmd(cfg, short_read, config_path=None)` appends the flag, `cmd_run` always passes `a.config` and stops a bad block as `config_invalid` before the spawn. `tools/accuracy/vs_llamacpp.py`'s arms ride the fix through `kl.py`'s `cmd_run` (its `arm-config.json` — the arm's own copy of the config — is the settings file the engine reads) |
| `0444972a6` (step 2) | `tools/qfn/speed.py`, `tools/calibrate_driver/qfn.py`, `tools/calibrate_driver/__init__.py`, `saguaro.py`, `tools/maya_bench.py`, `tools/test_bench.py` | the sweep (section 3): speed.py's new `engine_cmd(cfg, config_path, extra)`; the calibrate driver's `start_qfn_engine(cfg, config_path=None)` (+ `run`/`run_family`/`_measure`/`main` thread the config's file through; `saguaro.py`'s `qfn_hardware_calibration` and `qfn_draft_calibration` pass `cfg_path`); `saguaro.py`'s `bench_start_command(cfg, tok=None, config_path=None)` for the qfn family on both `--bench` call paths; `maya_bench.py`'s `start_command` for `engine_kind == "batch"` through the other build's own `qfn_settings_args` when it has one (`cfg_file` resolved before that build's Python sees it; an older build starts as it always did — the `hasattr` guard). `test_bench`'s recording builder follows the new signature |
| `9feb34669` (step 3) | `tools/test_kl_settings_file.py` | the tests (section 4) |
| `959faf3cf` (step 5) | `CHANGELOG.md` | the one **Fixed since rc1** bullet (tools), placed above **Fixed since beta.16** (newest first) |
| `de4c2629b` (step 6 fixes) | `saguaro.py`, `tools/test_maya_bench_compare.py`, `tools/test_cfg7_completeness.py` | the suite's three regressions from the new signature and the moved read: the compare fake's signature; `bench_compare`'s `side_start` passes `cfg_path` for BOTH sides (the mapped `ocfg` only remaps exe/cwd — the user's config's block is what both sides read, and the two sides' commands stay equal but for the mapped exe and the session folder, the 11-30 mortar fault's guard `test_bench.OneCommandPerSide` pins); `test_cfg7_completeness`'s pin follows the read (`serve/server.py`'s `"settings"` entry out — the wrapper no longer reads the block itself — `tools/settings_schema.py`'s in with the same reason) |

## 3. The sweep — every tool that starts an engine from a config

Grep surface (the plan's): `'"--serve"'` / `engine_cmd` / `cfg["exe"]` over `tools/*.py`, `tools/qfn/*.py`,
`tools/card_tests/`, `tools/calibrate_driver/`, `tools/qwen4/`, `tools/accuracy/`, `tools/gate/`, `saguaro.py`,
plus the `bench/` harnesses and the `serve/`-driven ones. Only the QFN engine reads `--settings-file`
(`engines/qfn` only), so the fix applies where a config starts saguaro-qfn / a Qwen4 config.

**Fixed (5 tools + the shared builder):**

1. `tools/qfn/kl.py` — `engine_cmd` (the plan's named bug). `cmd_run` passes the config path; a bad block stops
   the run. `tools/qfn/make_kl_depths.py` and `tools/accuracy/vs_llamacpp.py` import `kl` — the former uses only
   `cuts()` (unaffected), the latter runs arms through `QK.cmd_run` (fixed by inheritance).
2. `tools/qfn/speed.py` — the speed sweep's start (new `engine_cmd`; `main` stops a bad block as `config_invalid`).
3. `tools/calibrate_driver/qfn.py` — `start_qfn_engine` (both the drafter A/B's `run` and the hardware
   calibration's `CALH.run(cfg, ..., start_engine=CQ.start_qfn_engine(cfg, cfg_path))` in `saguaro.py`); the
   config's file threads through `run`/`run_family`/`_measure`/`main` so the CLI path
   (`python tools/calibrate_driver.py qfn <config>`) carries it too. `tools/qfn_calibrate.py` is the re-export
   shim — unchanged, signatures backwards compatible.
4. `saguaro.py` — `bench_start_command` (the ONE builder `--bench` and `--bench --compare` use for both sides;
   `MB.start_command` is barred in the compare flow — `test_bench`/`test_maya_bench_compare` pin that). The qfn
   family's argv gains the flag; a bad block fails the bench with the server's wording. Both call paths pass the
   config's file (`_bench_held`: `cfg_path`; `bench_compare.side_start`: `cfg_path` for both sides — section 2).
5. `tools/maya_bench.py` — `start_command` (the A/B builder that asks the OTHER build's `serve.server`): for
   `engine_kind == "batch"` it adds `SV.qfn_settings_args(c, <resolved cfg_file>)` guarded by `hasattr` (an older
   build without the helper starts as it always did); a line-engine config's command is byte-identical (pinned by
   `test_bench.EngineStartMatchesServer`).

**Swept, no change needed (listed per the plan):**

- Other engines' starters — none of these engines reads `--settings-file` (only `engines/qfn` has the reader):
  `tools/ik2/{bench,t4_check,par_check,conv_check}.py`, `tools/ds4/{parallel_test,slot_keep_test,slot_image_test,
  agent_bench}.py`, `tools/hy4/slot_keep_test.py`, `tools/ling/exactness_check.py`, `tools/glm_turns.py`,
  `tools/maya_quant/zs_engine.py`, `tools/card_tests/ds4_w4a8_kl.{py,sh}`.
- Server-driven harnesses — they start `serve/server.py`, which carries the flag itself: `tools/card_tests/
  cardrun.py` (and `pcie_fast_link_ab.py` through it), `tools/qwen4/{served_smoke,vision_smoke,long_answer_check,
  long_ctx_check,prepare_long_session}.py`, `bench/spec-pipe-ab/` (fresh server per arm).
- Config-less starters — no config (and no settings block) to carry: `tools/qwen4/restore_check.py` (`--exe` +
  `--engine-args`), `tools/qwen4/crosscheck.py` (command built from CLI args), `tools/qwen4/vision_pair.py`'s
  `encode()` (the vision encoder's own line, not the text engine).
- Already correct: `tools/gate_plan_precheck.py`'s `plan_command` passes `--settings-file` (with `--plan`);
  `saguaro.py`'s `plan_verdict` (`:4583`, the `--plan --settings-file <config> --json` check `--update`'s CTX-8
  check and `setup_plan_check` ride) already passes it.
- Not engine starters: `tools/card_tests/p100_kl.py` (compares `--dump-logits` files), `tools/gate/*` (judge
  recorded results or run the above), `tools/qwen4/{ckpt_reuse_bench,engram_check,gate_work}.py`,
  `tools/qfn/{bf16_ref,decode_branches,make_kl_depths,quant_census}.py`, `tools/ci/t1.py`, `tools/release_gate.py`.

**Pre-existing breakage found while sweeping (not touched, not part of this plan — for the manager):**
`tools/qwen4/vision_pair.py` calls `VS.LineEngine`, a class that left `tools/qwen4/vision_smoke.py` in `26b213023`
("drop what only saguaro-qwen4-metal used") — the tool raises `AttributeError` on any run today. Likewise
`tools/accuracy/vs_llamacpp.py:77` reads `QK.IM_START`/`QK.IM_END`, constants `tools/qfn/kl.py` dropped in
`bdb5b633a` (the ids moved into the tokenizer) — that module fails at import; it is outside the tools suite
(`tools/accuracy/` has no `__init__.py`, so discovery never loads it).

## 4. Tests

New module `tools/test_kl_settings_file.py` — 15 tests, CPU only, no engine, no GPU, no card probe (the calibrate
driver's `StrataEngine` patched; the bench builders' card class seeded `["other"]` so nothing runs `nvidia-smi`;
temp files under `scratch/`). One per fixed tool, plus the shared builder and the server wrapper:

- `SharedHelper` (4): the block carries `--settings-file <absolute path>`; a relative path comes out absolute; a
  config without the block still carries the flag; a bad block raises `SettingsError` naming the key. The values
  never appear on argv.
- `ServerWrapper` (2): the wrapper returns what the shared builder returns; a bad block stops as `ConfigInvalid`
  with the `config_invalid: ` prefix — `serve/test_settings_load.py`'s contract, pinned here so the tools suite
  covers the refactor.
- `KlEngineCmd` (3): **the plan's test** — `engine_cmd` for a config with a settings block carries
  `--settings-file <abs path>` (after the run's own args); without a path nothing changes; `cmd_run`'s dry run
  prints the flag and stops a bad block as `config_invalid`.
- `SpeedEngineCmd` (1): the sweep's start carries it, the run's extra args last.
- `CalibrateStart` (2): both sides (the config dict and the args list) carry it; without a path unchanged; a bad
  block stops the start before `StrataEngine`.
- `BenchStartCommand` (2): the qfn family carries it; without a path unchanged; a bad block fails the bench.
- `MayaBenchStartCommand` (1): the A/B builder's REAL subprocess gives the other build's batch-engine start the
  flag (a line-engine config unchanged).

**Runs (the plan's named checks, one at a time):**

- Tools suite, run 1 (at `959faf3cf`): `Ran 4451 - 4357 ok, 86 skipped, 8 failed` — the 3 known-base failures
  below plus 4 regressions of mine (the compare fake's old signature x2 ERROR, `OneCommandPerSide`'s
  one-command-per-side pin — the per-side settings-file paths made the two sides' commands differ, and
  `test_cfg7_completeness`'s stale `"settings"` pin for `serve/server.py` after the read moved). Fixed in
  `de4c2629b` (section 2).
- Tools suite, run 2 (at `de4c2629b`, final): `Ran 4451 - 4362 ok, 86 skipped, 3 failed` — the 3 remaining are
  the documented base state (`f1664b305`'s own record): `test_rename_upstream.RealTree` x2 (the known base pair)
  and `test_repo_tidy.test_no_task_files_tracked` red solely on the three tracked task papers (`FIX-REPORT.md`,
  `REPORT-int-14v.md`, `REVIEW-RESULT.md` — the standard task-branch state; this report joins them at the merge
  drop, the house pattern). No failure touches this diff; the 15 new tests pass in both runs. Logs:
  `scratch/tools-suite.{out,err}`, `scratch/tools-suite-2.{out,err}`.
- HIP syntax check (never deferred), the brief's exact command (`--rocm /data/llm/toolchains/rocm-7.1-syntax
  --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`): **rc 0, 646 of 646 clean for gfx1201
  compile-only** (app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/
  192/192, tests/ 75/75, tools/ 2/2) — byte-shape identical to the base's record. Log: `scratch/hip-syntax-check.out`.
- No CUDA build: the plan names none and the diff carries no CUDA source (the changes are Python only).
- `serve/test_settings_load.py` was NOT run here (the plan names the tools suite only, and the run rules name no
  other module); the new `ServerWrapper` tests pin the same contract from inside the suite. The manager may want
  it in the next CPU pass (it is CPU-only).

**Disclosure (dev-time, not in any committed test):** while verifying the calibrate and bench builders by hand
before writing the tests, two light read-only `nvidia-smi --query-gpu=compute_cap` queries ran (the batch
driver's drafting-suggestion card probe, before I patched `_CARD_CLASS` in the tests). No GPU work, no engine, no
load; every committed test patches the probe, and the suite runs never reach it.

## 5. AUDIT — 1.4 KL / A-B verdicts whose switch lived only in a settings block

The plan's ask: every verdict recorded in docs/ and the tree's logs whose switch existed ONLY in a settings block
(not in args/env) measured the switch OFF (the bug) — listed here for the manager to re-run.

**Sources checked in this worktree:** all of `docs/*.md` (incl. `DIVERGENCE.md` — the tree's divergence register,
`AMD_SAGUARO.md`, `RELEASE-1.4.0.md`, `SETTINGS*.md`, `UPGRADING-1.4.md`, `P100-TESTING.md`, `SM61-FP16-AUDIT.md`,
`design/`, `triage/`, `models/`, `dev/`), the `bench/` results (`bench/results/*` — Oct/Nov 2026 quant KLs of the
1.0.x era, `bench/hy4/RESULTS.md`, `bench/spec-pipe-ab/`), the in-tree task papers (`REPORT-int-14v.md`,
`FIX-REPORT.md`, `REVIEW-RESULT.md`), `CHANGELOG.md`, the root `DESIGN-*.md`/`ROADMAP-*.md`. There is no `logs/`
directory in the tree, and no `REPORT*` file under `docs/` (none ever added in this repo's history).

**Finding: the tree records NO verdict that meets the criterion.** The list for the manager to re-run from the
tree is therefore empty. Why each candidate class is sound:

1. Every verdict recorded in `docs/` (`DIVERGENCE.md`'s QFN/GLM/DS4/MM3/HY4/IK2 entries, `AMD_SAGUARO.md`'s
   RX 9070 XT KL figures, `bench/results/`' quant tables, `p100_kl.py`'s sm_60 arms) toggles **env** switches
   (`SAGUARO_BF16_TC`, `SAGUARO_SELECT_SM75`, `SAGUARO_MMQ_*`, `SAGUARO_ROUTE_TAIL_SKIP`,
   `SAGUARO_GDN_CHUNKED_SM75`, `SAGUARO_Q8_SM60`, `SAGUARO_HGEMM_SM60`/`SELECT_SM60`, `SAGUARO_SM75_*`, …) or is
   a cross-platform / quant comparison under default settings. Env reaches the engine in every run, fixed or not —
   those verdicts stand.
2. The one settings-block A/B in the tree — `bench/spec-pipe-ab/` (`spec_pipe`, settings-only since the 1.4 env
   ban) — starts a **fresh server per arm** (`tools/card_tests/cardrun.py` → `serve.server`), and the server has
   always passed `--settings-file`: unaffected. Its reference numbers (the tester's 2x P40,
   `ref/issue-17-tester-results.md`) are 1.3.11-era, when `SAGUARO_SPEC_PIPE`'s env read still worked.
3. `p40_expert` (settings-only): the 14-22 %-decode figure (D-063 / GitHub #34 — `docs/SETTINGS.md:2562`, the
   unmerged branch `saguaro/q1-p40-expert-on`) — a NON-ZERO delta itself proves the toggle reached the engine (with
   the bug, both arms would have run the same settings-off engine and shown none), so that measurement went
   through a path that carries the flag. Sound.

**For the manager's ledger files** (`ref/PERF-LEDGER.md`, `ref/reports/REPORT-*.md`, `ref/ROLLBACK.md`,
`ref/live-stack-notes.md`, `ref/issue-17-tester-results.md` — cited by `docs/DIVERGENCE.md` but NOT in this
worktree nor in its git history; `ref/` here carries only `forced-paul.out` and `gguf-headers-nemochonk.md`):
apply this criterion — any 1.4-era KL / A-B verdict in them whose arm toggled a switch from groups 1-2 below,
through `tools/qfn/kl.py`, `tools/qfn/speed.py`, the calibrate driver or `--bench`/`--bench --compare`, on a config
carrying that key in its `"settings"` block, measured the switch OFF and needs a re-run:

- **Group 1 — 1.4-new keys (no old form exists at all):** `memory_mode`, `oom_priority`, `ram_cap_mib`,
  `vram_cap_mib`, `full_context_conversations`, `ignore_machine_profile`, `rank_ceiling`, `turbo`.
- **Group 2 — 1.3.11 conversions (the env read is gone — "the env switch no longer works", `docs/SETTINGS.md`):**
  `spec_pipe` (+ `spec_pipe_rows/_chain/_gate/_copy/_copy_rows/_adapt/_rows_lo/_gate_lo`), `hc_p40`, `qkv_packed`,
  `p40_shgate`, `attn_p40`, `p40_expert`, `router_p40`, `router_p40_dry`, `scores_p40`, `topk_p40`, `no_peer`.
- **Group 3 — 1.3.12/13 conversions (the old env names STILL work** through the engine reader's
  `legacy_env_settings` shim, `settings_file.hpp`, even with no `--settings-file`): `dirty_cap_mb`, `qsa_beside`,
  `gdn_p40`, `prefill_mmq_skip`, `sm61_dense_mmq`, `sm61_dense_mmq_skip` — a verdict toggling one through env is
  sound even from a buggy run; one toggling it through the block is not.

A second, milder class the manager may want to eyeball in the ledger: verdicts whose arms toggled an args/env
switch (sound) but whose config ALSO carried a settings block with other keys — those runs measured the engine
without the block's other keys (e.g. a P40 config's `p40_expert = true`, which the setup now writes —
`saguaro/q1-p40-expert-on` step 3). The comparison stays apples-to-apples (both arms equally off), but it measured
the switch in a settings-off context, not the production one.

## 6. GPU tests left to the manager (this run: no GPU, no engine, no load)

1. A real `tools/qfn/kl.py run` on a QFN config whose `"settings"` block names a key with an observable effect
   (e.g. `spec_pipe` on a two-card split, or `memory_mode = "dedicated"`): the engine's log must show the block
   read (`spec_pipe: ACTIVE`, the dedicated-mode load line), and `compare`'s verdict must move with the key.
2. The same for `tools/qfn/speed.py --config` (one depth, `--decode 8` is enough to see the engine's INFO).
3. `./saguaro.sh --calibrate` / `--speed-calibration` on a QFN config with a settings block: the calibration's
   engine starts carry `--settings-file` (the engine log's load lines show the block).
4. `./saguaro.sh --bench` and `--bench --compare <other>` on a QFN config with a settings block: both sides'
   `saguaro-bench*.log` show the block read; `--compare` still passes its one-command-per-side and INFO-fingerprint
   checks.
5. `tools/calibrate_driver.py qfn <config>` (the CLI path) on a config with a settings block.
6. `serve/test_settings_load.py` (CPU — not run here; the plan names the tools suite only; the new
   `ServerWrapper` tests pin the same contract).
7. The branch `saguaro/q1-p40-expert-on`'s own card list (its plan's P40 runs) — unaffected by this diff, but it
   touches `saguaro.py` and the config writers; the merge with this branch should be checked for conflicts
   (different regions of `saguaro.py` — expected clean).

## 7. Open questions

1. **The issue number.** The plan labels this bug "GitHub #33"; the CHANGELOG's beta.16 list carries #33 as the
   PSS/`/proc/smaps` stall. I followed the plan (the code comments and the CHANGELOG bullet say #33) — if #33 is
   the stall issue and this one has another number, the manager may want the references corrected at merge.
2. **`ocfg_file` stays write-only.** `bench_compare` writes `.bench-builds/other-config.json` but nothing reads it
   (true before this branch too — `side_start` builds the other side's command from the in-memory `ocfg`). Left
   as it was; the settings file both sides read is `cfg_path` (section 2).
3. **`vision_pair.py` / `vs_llamacpp.py` breakage** (section 3): pre-existing, outside this plan — repair, delete
   or keep is the manager's call.
4. **The CHANGELOG block's placement.** "Fixed since rc1" sits above "Fixed since beta.16" in the prerelease
   section; this worktree has no rc1 cut (VERSION is `1.4.0-beta.16`; the manager's `9bbb77004` adds the rc1 line
   on its own branch). At merge the manager may want the rc1 line above the new block — ordering is editorial.
5. **`tools/accuracy/` and `tools/qfn/` have no `__init__.py`**, so the suite never discovers their test files
   (`tools/accuracy/test_vs_llamacpp.py` is dead weight to the suite; a new `tools/qfn/test_*.py` would not be
   discovered either — hence the new tests live flat in `tools/`). Whether to add the `__init__.py`s is the
   manager's call.

## 8. Rules checked

No GPU, no engine binary, no `nvidia-smi` load anywhere in the committed runs (the two dev-time read-only
compute_cap queries are disclosed in section 4); worktree-contained (the toolchain paths appear only as the
brief's HIP arguments, the venv python only as the brief sanctions it); relative paths only; `scratch/` for every
log and temp file (git-ignored); no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`; no sub-agents; no questions
asked (unattended); one test run at a time, the plan's named ones only (tools suite x2, the new module during
development); named-path commits, no `git add -A`; no `Co-Authored-By`/`Claude-Session`/`Assisted-by` lines;
nothing pushed; `serve/qfn_engine.py` zero diff (the hand-edit ban — the change never needed it); `BLOCKED.md`
not needed (nothing blocked: every step was doable here). The HIP syntax check ran and passed (section 4), never
deferred. The plan's steps all landed: the helper shared (moved, not copied), kl.py fixed, the sweep done and
listed, one test per fixed tool, the AUDIT listed (section 5), the CHANGELOG bullet (section 2), the tools suite
run (section 4), this REPORT.