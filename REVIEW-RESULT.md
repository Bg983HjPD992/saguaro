# REVIEW-RESULT - kl-settings-file (GitHub #33: the engine-starting tools never passed --settings-file) - round 1, at bb5d6c2fe

FIX-FIRST

Read-only review of `git diff f1664b3052a622859c60614e78d95be9a6a7d80f..HEAD` (6 commits: 303226d7e, 0444972a6,
9feb34669, 959faf3cf, de4c2629b, the report bb5d6c2fe) against PLAN-kl-settings-file.md and
REPORT-kl-settings-file.md. The fix itself is sound - the helper is moved, not copied, the server's contract stands,
the five swept tools carry the flag, the feature-OFF paths are byte-identical and pinned, the tests really exercise
the change - but the plan's sweep item (binding: "sweep every other tool that starts an engine from a config ...
and fix each the same way; list them") is not fully done: one QFN engine start-from-config path is neither fixed nor
listed (F1). Per the brief's conformance rule a required item not done is FIX-FIRST whatever the reason; the ground
is coder-fixable here (a code change plus a test in the worktree, nothing missing), so no BLOCKED.md is owed. The
plan's named checks were re-run first-hand at this tip: the tools suite (only the base's documented state fails)
and the HIP syntax check (rc 0, 646/646, matching the report's record exactly).

## Findings

### FIX-FIRST

**F1 - the sweep missed the calibrate driver's strata family: its default engine launcher still starts the QFN
engine from a config without --settings-file, on a documented CLI path.**

- The strata family IS QFN's hardware tuning: `tools/calibrate_driver/strata.py:4` ("QFN's hardware tuning:
  saguaro.py's qfn_hardware_calibration runs it through the QFN batch driver"), `saguaro.py:119` ("QFN's engine
  family: the PCIe share, the draft floor, the CPU workers"), and `tools/calibrate.py:1-10` (the shim that
  re-exports it, printed command at :25).
- Its own default launcher - used whenever no `start_engine` is injected - builds the QFN start with no
  --settings-file: `tools/calibrate_driver/strata.py:123-127`
  (`StrataEngine(cfg["exe"], args, cwd=..., log=..., env=child_env(cfg))`).
- Reachable paths: (a) the CLI `python tools/calibrate_driver.py strata <config>` - the exact command
  `tools/calibrate.py:25,30` prints: `main` -> `run_family(..., config_path=a.config)`
  (`tools/calibrate_driver/__init__.py:196-198`) -> `_measure` threads `config_path` ONLY into the qfn family
  (`tools/calibrate_driver/__init__.py:68-70` passes nothing to `strata.run`, which does not take the parameter,
  vs :86-88 for qfn) -> `strata.run` builds its own launcher (:126-127). (b) `setup.py`'s `calibrate_config`
  (`setup.py:1049,1055`, `import calibrate as CAL` -> `CAL.run(cfg, say=say)`, no start_engine) - no production
  caller in the tree today (the tests call it), same default launcher.
- The production path IS fixed - `saguaro.py:7510` injects `CQ.start_qfn_engine(cfg, cfg_path)` - so
  `./saguaro.sh --calibrate` on a QFN config is covered; the driver's own documented entry for the same family is
  not. Impact: `calibrate_driver.py strata <config>` on a QFN config whose "settings" block names a key measures
  the tuning sweep with the block OFF (the plan's bug class, verbatim) and writes the tuned --pcie-frac /
  --spec-min-p / --pool-workers into the config from that measurement.
- Why this is a plan item, not a nit: the plan's sweep grep surface is `'"--serve"' / engine_cmd / cfg["exe"]`, and
  `strata.py:127` matches `cfg["exe"]`; the report's sweep (REPORT-kl-settings-file.md:38-53) says it covered
  `tools/calibrate_driver/` and lists the calibrate driver under "Fixed" - but the fix covers only the qfn family
  (REPORT section 2's own claim is scoped to `calibrate_driver.py qfn`), and the strata launcher appears in neither
  the fixed list nor the "no change needed" list (REPORT:63-80). The CHANGELOG bullet (CHANGELOG.md:208-214)
  already claims "the calibrate driver ... start[s] now carry the config's 'settings' block" - true for the qfn
  family and the saguaro.py paths, not for this one.
- The fix (the pattern the branch itself establishes): give `strata.run` a `config_path=None` parameter and
  `settings_schema.qfn_settings_args(cfg, config_path)` in the default launcher's argv (the same one builder,
  `tools/settings_schema.py:494-511`), thread it through `_measure`'s strata branch (`tools/calibrate_driver/__init__.py:68-70`),
  and add the one test the plan's "one test per fixed tool" pattern names (the CalibrateStart class shape,
  `tools/test_kl_settings_file.py:156-189`, is the model). `setup.py:1055` rides the same fix.

### Nits

None.

### INFO (no action asked)

- I1 The same default-launcher pattern sits in the draft family (`tools/calibrate_driver/draft.py:162-166`), but it
  is not QFN-reachable today: the draft CLI guard requires `--dflash` in the config's args
  (`tools/calibrate_driver/__init__.py:181`), QFN configs draft with `--mtp`, and `saguaro.py:7281-7282` routes
  the qfn family's speed calibration to `qfn_draft_calibration` (the fixed qfn path). Worth taking in the same pass
  as F1 (one line each), not a ground on its own.
- I2 The report's sweep list (REPORT:63-80) does not list the calibrate driver's other family launchers -
  `glm.py:299`, `ds4.py:111`, `ds4_tp.py:242`, `mm3_prefill.py:88`, `draft.py:166`. I verified each: they start
  saguaro-glm / saguaro-ds4 / the MiniMax engine (mm3's is not even a --serve start), none of which reads
  --settings-file (only engines/qfn has the reader), so "no change needed" is right - but the plan says "list
  them"; list them at the F1 fix.
- I3 The tools suite at this tip (my run, log scratch/review-tools-suite.err): Ran 4451 - failures=4, errors=1,
  skipped=86. Every one is the base's documented state, none touches the diff: the known `test_rename_upstream.
  RealTree` pair (the residue it lists - serve/test_read_rate.py, src/ds4/ds4_arch_defaults.cpp,
  tools/lint/raw_alloc.py, tools/test_layering.py, tools/test_calibrate_driver.py:207, ... - is in no diff file);
  `test_repo_tidy.test_no_task_files_tracked` on the FOUR tracked task papers (the coder's run 2 saw three -
  REPORT-kl-settings-file.md joins them at bb5d6c2fe, after their run; the standard task-branch state, the papers
  drop at the merge); `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen` (ERROR - the host-state
  error the int-14v round-2 review documented AT THIS BASE: f1664b305 is that review's own commit, 344d46594 is an
  ancestor; the traceback's files - test_setup_dash.py, saguaro.py's card_hold_refusal at :7919/:7929 - have zero
  diff from this branch, and the card-hold folder it reads is outside this worktree, untouched);
  `test_setup_dash.IdleScreen.test_ready_and_quiet_slows_the_timers_and_lays_out_rarely` (the load flake the same
  review documented - wall-clock assertion; re-run alone at this tip: OK, 7.3 s, log
  scratch/review-idlescreen-alone.out). The 15 new tests pass; the suite's failure set equals the base's plus
  repo_tidy's fourth paper.
- I4 HIP syntax check re-run first-hand (the brief's exact command): rc 0, "app 2 of 2, engines/qfn 264 of 264,
  ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2
  of 2 HIP compiles clean for gfx1201" (log scratch/review-hip-syntax-check.out) - the report's record exactly.
  No CUDA build: the plan names none and the diff carries no CUDA source (Python only).
- I5 The report's disclosed pre-existing breakage verified: `tools/qwen4/vision_pair.py:63` calls `VS.LineEngine`,
  which vision_smoke.py no longer defines (the class left in 26b2130237, "drop what only saguaro-qwen4-metal
  used"); `tools/accuracy/vs_llamacpp.py:77` reads `QK.IM_START`/`QK.IM_END`, constants kl.py dropped in
  bdb5b633a (kl.py carries them only in a comment, :25) - both outside this plan, both noted for the manager
  (REPORT:82-87, Q3).
- I6 The AUDIT's citations check out: no `logs/` directory and no `docs/REPORT*` in the tree (verified); `ref/`
  carries only the two files the report names; `docs/SETTINGS.md`'s SAGUARO_P40_EXPERT row (~:2562, "The env
  switch no longer works: `p40_expert` ...") backs the group-2 list and the p40_expert soundness argument (the
  nonzero 14-22 % delta proves the toggle reached the engine); the p40-expert-on work exists in the tree's history
  (7ea02ee817, e7b0c09601). The empty in-tree list plus the criterion handed to the manager for the ref/ ledger
  files (absent here) satisfies the plan's AUDIT ask as far as this worktree allows.
- I7 Commit hygiene: six commits, author Ken Sanislo only, no Co-Authored-By / Claude-Session / Assisted-by
  trailers (verified), named-path commits matching the report's table (verified per commit). `serve/qfn_engine.py`
  zero diff (verified - the hand-edit ban is kept; the change never needed it). One wording slip, no action: step
  2's commit message says "--compare's side_start per side: cfg_path / the mapped other-config.json" while the
  final code (de4c2629b) passes cfg_path for BOTH sides - the report's section 2 discloses the fix and the reason
  (map_cfg deep-copies and remaps only exe/cwd, `tools/maya_bench.py:1582-1589`, so both sides read the same
  block), and the 11-30 guard `test_bench.OneCommandPerSide` (tools/test_bench.py:1480-1529) pins the equality.

## Verified first-hand (evidence, this review)

- The shared builder is the one implementation, moved not copied: `tools/settings_schema.py:494-511`
  (validate -> resolve -> `["--settings-file", abspath]`, path never values), the server's wrapper is a thin
  ConfigInvalid-preserving shell over it (`serve/server.py:12241-12256`), and every fixed caller imports the
  builder (kl.py:36,235; speed.py:17,28; calibrate_driver/qfn.py:121-123; saguaro.py:8451-8458 via the module
  import at :100; maya_bench.py:1658 through the OTHER build's own helper, hasattr-guarded for older builds).
- Feature-OFF paths unchanged: `engine_cmd`/`engine_cmd`-equivalents with no config path are byte-identical to
  the base (pinned: test_kl_settings_file.py:121-123,180-181,206-207; the maya line-engine argv pinned at
  :233-236); the server wrapper returns what the shared builder returns and stops a bad block with the same
  `config_invalid: ` wording (pinned :87-105 - serve/test_settings_load.py's import surface stands); a config
  without the block still carries the flag exactly as the server has always done (the engine's reader defaults
  it, serve/server.py:12247-12249).
- The sweep I re-ran myself over the plan's grep surface (`'"--serve"'` / `engine_cmd` / `cfg["exe"]` over
  tools/*.py, tools/qfn/*.py, tools/calibrate_driver/*, saguaro.py, setup.py, bench/): every QFN start-from-config
  path carries the flag EXCEPT F1's strata default launcher. The non-QFN starters are correctly left alone (only
  engines/qfn has the reader): the calibrate driver's glm/ds4/ds4_tp/draft/mm3 families, tools/glm_turns.py,
  bench/hy4, bench/card-1310 and card-138 (server-driven through cardrun - serve/server.py carries the flag at
  its own start, serve/server.py:12269), tools/ci/t1.py:186 (rides maya_bench's fixed start_command),
  bench/spec-pipe-ab (fresh server per arm).
- The compare flow's both-sides cfg_path (de4c2629b) is right: `map_cfg` deep-copies the config and remaps only
  exe/cwd (`tools/maya_bench.py:1582-1589`), so the user config's block is the block both sides read, and the two
  sides' argv stay equal but for the mapped exe and the session folder - the mortar-fault guard pins it
  (`test_bench.py:1505-1529`, shape check :1522-1528).
- The cfg7 pin move is not a weakening: the "settings" exclusion pin moved from serve/server.py's table to
  tools/settings_schema.py's with the same reason (de4c2629b's diff; the new pin sits at
  tools/test_cfg7_completeness.py:441-447), the scan iterates `set(KEY_FILES) | set(KEY_PINS)` (:553) so the new
  home is scanned, both directions still asserted (:556-557), and serve/server.py no longer reads the block
  directly (verified - the wrapper delegates), so the stale-pin direction holds.
- No locks, threads or stdout changes in the diff (the new prints are flush=True single-process lines; maya_bench's
  subprocess is a synchronous capture); no generated file touched; no out-of-repo runtime path or secret in the
  diff (the /opt/... and /packs/... strings are test-fixture data; the toolchain paths appear only as the brief's
  HIP arguments).

## Checks run here (CPU only, one at a time, sanctioned venv python)

| check | result |
|---|---|
| tools suite `python -m unittest discover -s tools -p 'test_*.py'` | Ran 4451 - failures=4, errors=1, skipped=86: every one the base's documented state (I3); no failure touches the diff; the 15 new tests pass (logs scratch/review-tools-suite.{out,err}) |
| tools.test_kl_settings_file (the plan's new tests, run first) | 15 tests OK (log scratch/review-kl-tests.err) |
| tools.test_setup_dash.IdleScreen (the flake, alone) | OK - passes run alone at this tip, as the base's record says (log scratch/review-idlescreen-alone.out) |
| HIP syntax check `python tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - 646/646 clean for gfx1201 compile-only, the report's record exactly; never deferred (log scratch/review-hip-syntax-check.out) |
| CUDA build | not run: the plan names none and the diff carries no CUDA source (I4) |
| serve modules | not run: the plan names the tools suite only; serve/test_settings_load.py's contract is pinned from inside the suite (ServerWrapper) and left to the manager (the report's GPU list item 6) |

## GPU tests left to the manager

The report's list (REPORT-kl-settings-file.md:191-207) stands as written - I add one to it:

1. (after F1's fix) `python tools/calibrate_driver.py strata <qfn-config-with-a-settings-block>` - the tuning's
   engine start must carry --settings-file (the engine log's load lines show the block read).
2. (the report's 1-7, unchanged) the real kl / speed / --calibrate / --speed-calibration / --bench / --bench
   --compare runs on a QFN config with a settings block; `tools/calibrate_driver.py qfn <config>`;
   serve/test_settings_load.py (CPU); the saguaro/q1-p40-expert-on merge-conflict check.

## Plan conformance

| # | Plan item | Status |
|---|-----------|--------|
| 1 | kl.py's engine_cmd carries --settings-file, reusing the server's helper (import or move to a shared module both use; no copy) | done - 303226d7e: moved to tools/settings_schema.py:494-511 as the one implementation, serve/server.py:12241-12256 wraps it (ConfigInvalid contract kept), kl.py:223-236,262-266 carries it and stops a bad block before the spawn; no copy (verified) |
| 2 | Sweep every other tool that starts an engine from a config (grep '"--serve"' / engine_cmd / cfg["exe"]) and fix each the same way; list them | not done (partial) - 0444972a6 + de4c2629b fixed and listed five tools (speed.py, the calibrate driver's qfn path, saguaro.py's bench builders, maya_bench.py) and the sweep's lists are honest for what they cover, BUT the calibrate driver's strata family default launcher (tools/calibrate_driver/strata.py:123-127, the documented CLI `calibrate_driver.py strata <config>` and setup.py:1055) is neither fixed nor listed - F1, the one ground |
| 3 | Test: kl.py's command for a config with a settings block carries --settings-file <abs path> | done - 9feb34669, test_kl_settings_file.py:112-119 (KlEngineCmd.test_engine_cmd_carries_settings_file, the abs path after the run's own args); re-run OK here |
| 4 | One test per fixed tool | done for the five fixed tools - SharedHelper (4), ServerWrapper (2), KlEngineCmd (3), SpeedEngineCmd (1), CalibrateStart (2), BenchStartCommand (2), MayaBenchStartCommand (1) - 15 total, all pass here; the strata launcher's test comes with F1's fix |
| 5 | AUDIT: list every 1.4 KL / A-B verdict in docs/ and the tree's logs whose switch lived ONLY in a settings block; write the list into the REPORT | done - REPORT section 5: the in-tree list is empty with per-class reasons (env-switch verdicts, the server-driven spec-pipe A/B, the p40_expert nonzero-delta argument), the criterion and the three switch groups handed to the manager for the ref/ ledger files (absent from the worktree - verified); citations spot-checked (I6) |
| 6 | CHANGELOG (Fixed since rc1, tools) | done - 959faf3cf, CHANGELOG.md:208-214, placed above Fixed since beta.16; note the bullet's "the calibrate driver" claim is one path ahead of the code until F1 lands (I3 of F1) |
| 7 | Tools suite | done - the coder ran it twice (run 1's four regressions fixed in de4c2629b); re-run at this tip by me: only the base's documented state fails (I3) |
| 8 | Commit; REPORT | done - the five code commits plus REPORT-kl-settings-file.md (bb5d6c2fe); hygiene verified (I7) |

Rules checked: CFG-1 (settings are config-file only - the shared builder carries the config's PATH, never the
values, tools/settings_schema.py:494-511, and the server's wrapper keeps its ConfigInvalid stop,
serve/server.py:12241-12256) and CFG-7 (the settings-completeness pin follows the block's read to its new home,
tools/test_cfg7_completeness.py:388-391,441-447, both pin directions still asserted); plans/arch-next/
SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from this worktree (verified), ids from spec.lock per house
precedent.

REVIEW-RESULT.md the only file written and committed (named-path add); no code/plan/config/test/fixture/generated
file edited; no BLOCKED.md (F1 is coder-fixable here - nothing missing, no manager action, no scope decision); no
GPU/engine/nvidia-smi/CUDA/HIP test binary (the HIP check is compile-only; the two dev-time compute_cap queries
the coder disclosed are theirs, my runs never reached a probe); the toolchain paths appear only as the brief's HIP
command's arguments; no path outside the worktree read, listed or written; scratch/ for every log
(review-tools-suite.{out,err}, review-kl-tests.{out,err}, review-idlescreen-alone.out,
review-hip-syntax-check.out); relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no
questions asked; no Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the
manager's).