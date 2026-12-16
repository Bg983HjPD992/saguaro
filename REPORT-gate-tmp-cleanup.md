# REPORT-gate-tmp-cleanup

Plan: ./PLAN-gate-tmp-cleanup.md (the release gate left 63-78 GB of conversation saves in tmpfs /tmp on
mangonel, which starved the host it tests). All four steps done, one commit each, on this branch.

## What changed

**Step 1 - every gate step deletes its sessions/ at the end, PASS or FAIL** (commit 7b05cbb)
`tools/qwen4/{served_smoke,vision_smoke,long_answer_check,long_ctx_check}.py` each gained `drop_sessions(work)`
(`work/sessions` removed with `shutil.rmtree`), called in the step's `finally` - so it runs however the step
ends. `server.log` / `server.out` stay in the work folder for evidence. The four mkdtemp sites the plan names:
served_smoke.py:182 (now :206), vision_smoke.py:268 (now :292), long_ctx_check.py:325 (now :349),
long_answer_check.py:102 (now :126) - plus long_answer_check, the gate's long-answer step, which mkdtemped the
same way and was not named in the plan's list but is a gate step.

**Step 2 - work folders default to a disk path under the install's var/, never tmpfs /tmp** (commit 4d81692)
Same four tools: `default_work(root)` makes the folder with `tempfile.mkdtemp(prefix=WORK_PREFIX, dir=<root>/var/gate)`
(`<root>` is the tool's `--root`, the install/checkout; `--work` still overrides). The path is the step's first
printed line (`work ...`) - unchanged behaviour, now pinned by a test. `--work`'s help says so.

**Step 3 - release_gate.py prints the work folders it left and their size at the end** (commit ea10c3d)
`tools/release_gate.py`: `GATE_WORK_SUBDIR = "var/gate"`, `work_leftovers_script(host, beta)` (bash: the
`qwen4-*` folders under `$BETA/var/gate` and any older `/tmp/qwen4-*`, each sized with `du -sk`; the win host
gets a PowerShell equivalent), `work_leftovers(host, a)` (prints it; a failed read is a NOTE, never a verdict
change), and `run_host` is now a wrapper: `_run_steps` then the report - so it prints at the end of every run,
PASS or FAIL.

**Step 4 - CPU tests** (commit 66f9b56)
`tools/qwen4/test_gate_work_cleanup.py` (14 tests, all CPU): a fake `serve/server.py` (saves a conversation
into the config's `--session-dir`, writes the log, prints a load failure, exits) drives each tool's `main()`
end to end - asserting the work folder is under `<root>/var/gate` (its path in the first printed line), its
`sessions/` is gone, `server.log`/`server.out` stay, and the step ends FAIL 1 cleanly. `default_work` /
`drop_sessions` are unit-tested per tool; `drop_sessions(work)` is pinned inside each `main`'s `finally`;
release_gate's report script is pinned (bash -n, the folder patterns, `exit 0`, win backslashes) and
`run_host`'s end-of-run report is tested with `ssh_run` mocked. The real nvidia-smi is shadowed by a fake
(exit 1) on PATH, so no test touches the cards.

Also in step 4's commit: the four tools' stop/finally survived a server that died at once only by luck -
`p.poll()` reaps the zombie and the follow-up `os.killpg` then raised `ProcessLookupError` out of the
`finally`, which would have skipped the new cleanup and the step's verdict line. Both killpg calls now
tolerate it (`ProcessLookupError` -> done).

## Files changed

- tools/qwen4/served_smoke.py, tools/qwen4/vision_smoke.py, tools/qwen4/long_answer_check.py,
  tools/qwen4/long_ctx_check.py  (steps 1, 2, 4)
- tools/release_gate.py  (step 3)
- tools/qwen4/test_gate_work_cleanup.py  (step 4, new)

## Tests run (all CPU, /opt/llm/saguaro/.venv/bin/python, one module at a time)

- `python -m unittest tools.qwen4.test_gate_work_cleanup` - 14 tests, OK (the plan's item 1-3 tests)
- `python -m unittest tools.test_release_gate` - 144 tests, OK (run_host's wrapper changes nothing pinned)
- `python -m unittest tools.qwen4.test_long_ctx_check` - 9 tests, OK
- `python -m unittest tools.qwen4.test_vision_smoke_saves` - 2 tests, OK
- `python -m unittest tools.qwen4.test_qwen4_tools` - 9 tests, OK

## GPU tests left to the manager (never run here)

The cleanup's real proof is the next full gate on the hosts; these steps load a model:
- `tools/release_gate.py mangonel v1.3.10-rcN` (or per host) - the full gate, whose model steps are:
  served-smoke (`tools/qwen4/served_smoke.py`), restart-saves (`tools/qwen4/vision_smoke.py --saves`),
  long-answer (`tools/qwen4/long_answer_check.py`), long-ctx (`tools/qwen4/long_ctx_check.py`), load
  (`tools/parity_load.py` - SKIPs on this tree, it is not in it), soak (`ckpt_reuse_bench.py` loop).
- Quick per-tool check on one host: each tool `--config <the run config>` once; then look at the step's last
  lines and `ls <install>/var/gate/` - sessions/ gone, server.log/server.out there, and the gate's final
  "the work folders the gate left" listing shows only those two logs' folders.

## Rules checked

- Stayed inside the worktree: only relative paths typed (the one absolute path used is the allowed
  /opt/llm/saguaro/.venv/bin/python); temp files and test folders under ./scratch/ only (TemporaryDirectory
  removes them); nothing read or written outside the worktree.
- No GPU: no engine, no CUDA/HIP binaries, no nvidia-smi - the tests shadow nvidia-smi with a fake that
  exits 1; the report script's own run here only `du`'d existing folders.
- serve/qfn_engine.py not touched; no sub-agents; commit after each numbered step; `git add` of named files
  only; no Co-Authored-By / session lines.
- Test modules run: only the plan's own (test_gate_work_cleanup) plus the existing modules of the files
  changed (test_release_gate, test_long_ctx_check, test_vision_smoke_saves, test_qwen4_tools), one at a time.

## Open questions

- The host's /tmp still holds the OLD leftovers (this box: ~200 folders `/tmp/qwen4-{served,vision,long,
  longctx,xcheck}-*`, a few MB each; mangonel's 63 GB were its own). The plan does not say to delete them -
  the new end-of-run report names them with sizes, so the manager can `rm -rf` them once; say the word and
  they will be visible at every future gate's end.
- `crosscheck.py` and `vision_pair.py` (tools/qwen4) still mkdtemp under /tmp, but neither is a gate step
  (not in release_gate's steps), so the plan's "every gate step" does not reach them - left alone.
- The soak step's work folder (`scratch/gate-soak` under the install) was already a disk path and holds
  small JSON pass reports + the 0600 key (removed by soak_cleanup); its conversations save into the
  install's own config session dir (var/, disk) - unchanged. The load step's tool (tools/parity_load.py)
  is not in this tree; nothing to change.
- Work folders accumulate under var/gate (one per step run; sessions/ gone, logs kept). Pruning old ones
  was not asked for; the end-of-run report shows what is there if it ever matters.