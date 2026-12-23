# REVIEW-RESULT - kl-settings-file (GitHub #33: the engine-starting tools never passed --settings-file) - round 2, at 53bf192f84

MERGE

Read-only review of `git diff f1664b3052a622859c60614e78d95be9a6a7d80f..HEAD` (9 commits: the coder's five -
303226d7e, 0444972a6, 9feb34669, 959faf3cf, de4c2629b - the report bb5d6c2fe, round 1's review cbf68ddb6d, the F1
fix 3fcc9f77a4 and the fix report 53bf192f84) against PLAN-kl-settings-file.md, REPORT-kl-settings-file.md and
FIX-REPORT.md. Round 1's one FIX-FIRST (F1: the calibrate driver's strata family started the QFN engine from a
config without --settings-file through its own default launcher) is FIXED at 3fcc9f77a4 and re-verified first-hand
here, exactly on the pattern the round-1 finding prescribed. Every load-bearing claim of both papers was re-checked
against the code at this tip, and the plan's named checks were re-run first-hand: the tools suite (Ran 4454 - the
only failures are the base's documented state plus three load flakes, both modules re-verified OK alone) and the
HIP syntax check (rc 0, 646/646 clean for gfx1201, the records matching exactly). No new correctness finding, no
nit, no plan item missing or deferred.

## Findings

### FIX-FIRST

None. Round 1's F1 is answered by 3fcc9f77a4 and verified here (I1 below); the sweep item is now fully done.

### Nits

None.

### INFO (no action asked)

- I1 The F1 fix, verified first-hand: `tools/calibrate_driver/strata.py:120-137` - `run(cfg, say, start_engine=None,
  config_path=None)`; when the run builds its OWN launcher (no `start_engine` injected) and a path is named, the ONE
  builder `tools/settings_schema.py:494-511`'s `qfn_settings_args(cfg, config_path)` appends `--settings-file
  <absolute path>` to every start argv (`list(args) + settings_argv`, :136); a bad block raises `SettingsError`
  before the first start; `None` leaves the argv byte-identical. `tools/calibrate_driver/__init__.py:61,70` threads
  `config_path` into the strata branch as it already did for qfn (:88); the CLI needed no change (`main` passes
  `config_path=a.config`, :198 - the positional `config`, :166). `setup.py:1055` rides it (`CAL.run(cfg, say=say,
  config_path=cfg_path)`; `import calibrate as CAL` -> the strata re-export, `tools/calibrate.py:20-25`'s printed
  command is the path it fixes). Production stays right: `saguaro.py:7510` injects `CQ.start_qfn_engine(cfg,
  cfg_path)`, so `./saguaro.sh --calibrate` never reaches the default launcher. The import resolves on every entry
  (the standalone `tools/calibrate_driver.py` shim puts tools/ on sys.path; `setup.py:1048` inserts it before the
  import). The per-tool test exists: `tools/test_kl_settings_file.py:194-274`'s `StrataDefaultStart` (3, CPU only -
  `serve.server.StrataEngine` a recording stand-in, the tokenizer faked over `strata_tokenizer`'s own file shapes,
  fixtures under scratch/): the default start carries the flag and the sweep runs; without a path the argv is the
  measured args unchanged; a bad block stops before the run reads a tokenizer. The signature fakes follow
  (`test_calibrate_driver`'s two recorders - the first now pins the CLI's threading reaching `strata.run`;
  `test_calibrate`'s `SetupIntegration` fake pins setup passing the file; `test_machine_profile_load`'s two).
- I2 Round 1's I1 answered with NO code change, and the evidence holds: the draft family's default launcher
  (`tools/calibrate_driver/draft.py:162-166`, `StrataEngine(c["exe"], engine_args(c), ...)`) is not QFN-reachable
  today - the CLI guard requires `--dflash` in the config's args (`tools/calibrate_driver/__init__.py:181-182`),
  QFN configs draft with `--mtp`, and `saguaro.py:7281-7282` routes the qfn family's speed calibration to
  `qfn_draft_calibration` (the fixed qfn path, `saguaro.py:7557`). Only `engines/qfn` carries the reader (verified
  first-hand: every `settings-file`/`settings_file` match under engines/ and src/ is inside engines/qfn/), and the
  src/-tree engine treats an unknown flag as FATAL (`src/program/generate.cpp:6184-6189`: "An unknown flag is an
  ERROR and not a warning ... unknown argument ... return 2") - appending the flag there would BREAK the GLM draft
  calibration, not fix it. Leaving it is right; the strata/qfn pattern is recorded for a future QFN-reachable draft.
- I3 Round 1's I2 list completed per the plan's "list them" (FIX-REPORT's I2) and re-verified:
  `tools/calibrate_driver/glm.py:299` (saguaro-glm), `ds4.py:111` and `ds4_tp.py:242` (saguaro-ds4),
  `mm3_prefill.py:88` (MiniMax - not even a --serve start), `draft.py:166` (saguaro-glm): none reads
  --settings-file, none needs the flag. The CHANGELOG bullet's "the calibrate driver" claim is now true of the
  driver's QFN paths (qfn + strata); no edit owed.
- I4 My tools-suite run's failure set, decomposed (log scratch/review2-tools-suite.{out,err}): Ran 4454 in
  1880.3s - failures=6, errors=0, skipped=86. Three are the base's documented state: the `test_rename_upstream.
  RealTree` pair and `test_repo_tidy.test_no_task_files_tracked` on the FOUR tracked task papers (FIX-REPORT.md,
  REPORT-int-14v.md, REPORT-kl-settings-file.md, REVIEW-RESULT.md - "First list contains 4 additional elements";
  the standard task-branch state, the papers drop at the merge). Three are load flakes, none in any documented run
  before mine: `test_setup_tui.Screen` x2 (the Ctrl+C/SIGINT screen tests - wall-clock timeouts, "took 5.001 /
  10.002 seconds") and `test_p40_sweep_disk`'s Ctrl+C-trap test (the bash `kill -INT` race, "0 != 130 :
  NOT-REACHED"). Both modules re-run ALONE at this tip: OK (13 tests, 0.59s - scratch/review2-p40-alone.err; 25
  tests, 24.1s - scratch/review2-tui-alone.err). My suite ran at roughly twice the documented per-test pace (the
  host was busy - another heavy run was on this box), which is the flake class's known trigger (the same class as
  the documented IdleScreen wall-clock flake, which passed in my run). Neither subject is in the diff:
  `tools/card_tests/p40_sweep.sh` has zero diff, and the `setup.py` change is one line in `calibrate_config` that
  the TUI's Ctrl+C tests never reach (their failures are signal-timing assertions, not signature errors). The
  documented `test_setup_dash.Start` host-state ERROR did not occur in my run (host-state dependent; the coder's
  run hit it, mine did not). No failure touches the diff; the 18 new-module tests pass inside the run (4454 =
  4436 + 18).
- I5 One sweep-list classification is slightly off, no action: REPORT section 3 lists `tools/ci/t1.py` under "Not
  engine starters", but t1.py:186 does start an engine - through the TARGET tree's own `MB.start_command`, which
  carries the fix (and the subprocess's hasattr guard covers an older target build). The fix reaches t1.py either
  way; the list's wording is the only inaccuracy.
- I6 The report's open questions 1-5 stand as disclosed and are the manager's calls, none a gap of this plan: the
  #33 double use (the CHANGELOG's beta.16 list carries #33 as the PSS/smaps stall), `ocfg_file` write-only (true
  before this branch too), the pre-existing `vision_pair.py`/`vs_llamacpp.py` breakage (verified round 1: the
  former calls a class that left `vision_smoke.py` in 26b213023, the latter reads `QK.IM_START`/`QK.IM_END` that
  kl.py dropped in bdb5b633a - both outside this plan), the CHANGELOG block's placement at merge (this worktree has
  no rc1 cut; the plan names the block, the coder placed it as named), and the `__init__.py`-less `tools/accuracy/`
  and `tools/qfn/`.
- I7 Commit hygiene at this tip: nine commits, author Ken Sanislo only, no Co-Authored-By / Claude-Session /
  Assisted-by trailers (verified per commit), named-path adds matching both papers' tables (3fcc9f77a4's seven files
  and 53bf192f84's one checked file-by-file). `serve/qfn_engine.py` zero diff across the whole branch (verified -
  the hand-edit ban kept; the change never needed it). Nothing pushed (the manager's).

## Verified first-hand (evidence, this review)

- The sweep, re-run myself over the plan's grep surface (`'"--serve"'` / `engine_cmd` / `cfg["exe"]` over tools/,
  tools/qfn/, tools/calibrate_driver/, saguaro.py, setup.py, serve/, bench/): every QFN start-from-config path now
  carries the flag - kl.py (`tools/qfn/kl.py:223-236,262-266`), speed.py (`tools/qfn/speed.py:22-28,75-79`), the
  calibrate driver's qfn AND strata paths (the injected `start_qfn_engine` and the strata default launcher, I1),
  saguaro.py's `bench_start_command` (`saguaro.py:8439-8460`, both --bench call paths - `_bench_held`'s `cfg_path`
  at :8763 and `bench_compare.side_start`'s `cfg_path` for both sides at :8919-8922), and maya_bench.py's
  `start_command` (`tools/maya_bench.py:1648-1667`, batch engines only via the other build's own helper,
  hasattr-guarded for older builds; `cfg_file` resolved before that build's Python sees it). The non-QFN starters
  are correctly left alone (only engines/qfn has the reader - verified; the src/ engine would treat the flag as
  FATAL, I2). Server-driven harnesses carry the flag at the server's own start (`serve/server.py:12269`);
  `tools/ci/t1.py` rides maya_bench's fixed builder (I5); `serve/qfn_engine.py:1179`'s popen receives argv from
  callers that already carry it.
- The server wrapper keeps its contract exactly (`serve/server.py:12241-12256`): same signature, same
  `config_invalid: ` wording from the shared builder's `SettingsError.problems`, `from serve.server import
  ConfigInvalid, qfn_settings_args` (serve/test_settings_load.py's surface) stands; `start_qfn` still stops a bad
  block before the vision encoder and the engine spawn (:12269).
- Feature-OFF paths byte-identical and pinned: `engine_cmd` without a path (test :123-125), `start_qfn_engine(cfg)`
  without a path (test :182-183), `bench_start_command` without a path (test :291-292), strata `config_path=None`
  (test :259-266), the maya line-engine argv (test :318-321), `maya_bench`'s older-build path via the hasattr
  guard; a config without the block still carries the flag exactly as the server has always done (the engine's
  reader defaults it).
- The tests really exercise the change: the command builders asserted end-to-end (flag position, absolute path,
  values never on argv - e.g. test :74, :256), `cmd_run`'s dry run prints the flag, bad-block paths assert the
  engine never spawns (`SE.assert_not_called` :191, `starts == []` :274), maya_bench's test runs the REAL
  subprocess the way test_bench's own runs it, and the calibrate driver's card probe is patched (`_CARD_CLASS`
  seeded "other") so nothing touches this box's cards. No test changed from answered to refused; no assertion
  weakened - the signature fakes follow the new parameters, two of them gained assertions that PIN the threading
  (test_calibrate_driver's `seen["config_path"]`, test_calibrate's `SetupIntegration`).
- The cfg7 pin move is not a weakening (re-verified the mechanism): the "settings" exclusion pin moved from
  serve/server.py's table to tools/settings_schema.py's with the same reason (`tools/test_cfg7_completeness.py:441-447`),
  the config-keys scan iterates `set(KEY_FILES) | set(KEY_PINS)` (:553) so the new home is scanned, both directions
  still asserted (unlisted/stale, :556-557), and serve/server.py no longer reads the block directly (the wrapper
  delegates - verified), so the stale-pin direction holds.
- No locks, threads or stdout changes in the diff (no new lock or thread anywhere; maya_bench's subprocess is a
  synchronous capture; the new prints are flush=True single-process lines); no generated file touched; no
  out-of-repo runtime path or secret in the diff (the /opt/... and /packs/... strings are test-fixture data never
  executed; the toolchain paths appear only as the brief's HIP arguments; the venv python only as the brief
  sanctions it).
- The AUDIT's in-tree claims re-checked: no `logs/` directory and no `docs/REPORT*` in the tree (verified); `ref/`
  carries only the two files the report names; the empty in-tree list plus the criterion and the three switch
  groups handed to the manager for the ref/ ledger files (absent from this worktree and its history) satisfies the
  plan's AUDIT ask as far as this worktree allows (round 1 verified the citations - docs/SETTINGS.md's p40_expert
  row, the env-switch verdicts, the server-driven spec-pipe A/B - I re-checked the load-bearing ones).

## Checks run at this tip (CPU only, one at a time)

| check | result |
|---|---|
| tools suite (`/opt/llm/saguaro/.venv/bin/python tools/run_tests.py`) | Ran 4454 in 1880.3s - failures=6, errors=0, skipped=86: the base's documented state (the rename pair, repo_tidy on the four tracked task papers) plus three load flakes re-verified OK alone (I4); the documented setup_dash.Start host-state error did not occur this run, the IdleScreen flake passed; no failure touches the diff; the 18 new-module tests pass (logs scratch/review2-tools-suite.{out,err}) |
| tools.test_p40_sweep_disk (flake, alone) | OK - 13 tests in 0.59s (log scratch/review2-p40-alone.err) |
| tools.test_setup_tui (flake, alone) | OK - 25 tests in 24.1s (log scratch/review2-tui-alone.err) |
| HIP syntax check `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" - the report's and the fix report's records exactly; never deferred (log scratch/review2-hip-syntax-check.out) |
| CUDA build | not run: the plan names none and the diff carries no CUDA source (Python only) |
| serve modules | not run: the plan names the tools suite only; serve/test_settings_load.py's contract is pinned from inside the suite (ServerWrapper, test :89-107) and left to the manager (CPU; the report's list item 6) |

GPU tests left to the manager: unchanged from the two papers (REPORT section 6's 1-7 plus FIX-REPORT's strata CLI
run with a settings-block config first) - no GPU, no engine, no nvidia-smi load in any run here.

## Plan conformance

| # | Plan item | Status |
|---|-----------|--------|
| 1 | kl.py's engine_cmd carries --settings-file, reusing the server's helper (import or move to a shared module both use; no copy) | done - 303226d7e: moved to tools/settings_schema.py:494-511 as the one implementation, serve/server.py:12241-12256 wraps it (ConfigInvalid contract kept, messages identical), kl.py:223-236,262-266 carries it and stops a bad block before the spawn; no copy (verified) |
| 2 | Sweep every other tool that starts an engine from a config (grep '"--serve"' / engine_cmd / cfg["exe"]) and fix each the same way; list them | done - 0444972a6 + de4c2629b fixed and listed five tools (speed.py, the calibrate driver's qfn path, saguaro.py's bench builders, maya_bench.py); round 1's F1 (the strata family's default launcher) fixed at 3fcc9f77a4 and verified here (I1); FIX-REPORT's I2 completes the list (the driver's glm/ds4/ds4_tp/mm3/draft launchers, verified no readers, I3); my own re-run of the grep surface finds no remaining QFN start-from-config path without the flag |
| 3 | Test: kl.py's command for a config with a settings block carries --settings-file <abs path> | done - 9feb34669, test_kl_settings_file.py:110-143 (KlEngineCmd: the abs path after the run's own args, the no-path pin, cmd_run's dry run + the bad-block stop); passes inside my suite run |
| 4 | One test per fixed tool | done - 18 tests, one per fixed tool plus the shared builder and the server wrapper: SharedHelper (4), ServerWrapper (2), KlEngineCmd (3), SpeedEngineCmd (1), CalibrateStart (2), StrataDefaultStart (3, with the F1 fix), BenchStartCommand (2), MayaBenchStartCommand (1); all pass in my suite run |
| 5 | AUDIT: list every 1.4 KL / A-B verdict in docs/ and the tree's logs whose switch lived ONLY in a settings block; write the list into the REPORT | done - REPORT section 5: the in-tree list is empty with per-class reasons (env-switch verdicts, the server-driven spec-pipe A/B, the p40_expert nonzero-delta argument), the criterion and the three switch groups handed to the manager for the ref/ ledger files (absent from the worktree - verified); citations re-checked here (I6 of round 1's INFO, load-bearing ones re-verified) |
| 6 | CHANGELOG (Fixed since rc1, tools) | done - 959faf3cf, CHANGELOG.md:208-214, placed above Fixed since beta.16 as the plan names; the bullet's "the calibrate driver" claim is now true of both the driver's QFN paths (I3); the block's placement at merge (no rc1 cut in this worktree) is disclosed as the report's Q4 - editorial, the manager's |
| 7 | Tools suite | done - the coder ran it twice (run 1's four regressions fixed in de4c2629b; the fix tip's two runs, run 1's two missed fakes fixed in 3fcc9f77a4); re-run at this tip by me: Ran 4454, only the base's documented state plus three load flakes verified OK alone (I4) |
| 8 | Commit; REPORT | done - the five code commits plus REPORT-kl-settings-file.md (bb5d6c2fe), round 1's review (cbf68ddb6d), the F1 fix (3fcc9f77a4) and FIX-REPORT.md (53bf192f84); hygiene verified (I7) |

Rules checked: CFG-1 (settings are config-file only - the shared builder carries the config's PATH, never the
values, tools/settings_schema.py:494-511, every fixed caller appends the builder's output, and the new tests assert
the values never appear on argv) and CFG-7 (the settings-completeness pin follows the block's read to its new home,
tools/test_cfg7_completeness.py:388-391 out, :441-447 in, both pin directions still asserted); plans/arch-next/
SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from this worktree (verified), ids from spec.lock per house
precedent.

REVIEW-RESULT.md the only file written and committed (named-path add, replacing round 1's in place); no
code/plan/config/test/fixture/generated file edited; no BLOCKED.md (nothing blocked - round 1's F1 was
coder-fixable and was fixed, every check here ran in the worktree); no GPU/engine/nvidia-smi/CUDA/HIP test binary
(the HIP check is compile-only); the toolchain paths appear only as the brief's HIP command's arguments; the venv
python only as the brief sanctions it; no path outside the worktree read, listed or written; scratch/ for every log
(review2-tools-suite.{out,err}, review2-p40-alone.err, review2-tui-alone.err, review2-hip-syntax-check.out);
relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no
Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the manager's).