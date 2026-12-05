# REPORT - i7-report-bench-log

Plan: `PLAN-i7-report-bench-log.md` (GitHub issues #3/#4, ksanislo/saguaro; base saguaro/dev = release/1.3.0, target 1.3.1).
Branch: `saguaro/q1-i7-report-bench-log`. Commit: `f402abc71` (fix + tests). No GPU was touched: no engine, no CUDA/HIP
binary, no nvidia-smi load - everything below is CPU-only Python.

## What changed

`./saguaro.sh --report` right after `./saguaro.sh --bench` said "Engine log <config>.log ... not written yet (start
Saguaro once and ask it something)" although `--bench` ran the engine: `--bench` writes the engine's log to
`saguaro-bench.log` (`--compare` also `saguaro-bench-other.log`), while `--report` only ever read the config's own
log (`cfg["log"]` or `<config>.log`), which the server writes and `--bench` never does.

`saguaro.py`, `report()` (the report's engine-log part, ~line 6197):

- When the config's log does not exist and `saguaro-bench.log` does, the note now says
  "the server has not written it; --bench's engine log is saguaro-bench.log, below" instead of telling the user to
  start Saguaro. The old "not written yet (start Saguaro once and ask it something)" stands when there is no bench
  log either.
- New sections for the bench's engine log(s): `saguaro-bench.log` (labelled "from --bench") and, when present,
  `saguaro-bench-other.log` (labelled "from --compare, the other build") - each with the speed and memory lines
  (last 80 of N, through the same `speed_lines` pick as the server's log) and the last 25 lines, placed before the
  "Benchmark (saguaro-bench.txt, from --bench)" section.
- "Say which run it is from": each bench-log section's title carries the log file's time
  ("(from --bench, 2026-12-04 23:33; last 80 of 2)") - the log holds the last run's session (MB.Session opens it
  "w" each run), so its mtime is the run's stamp. The server's own log sections keep their old titles.

The plan's alternative (point `--bench`'s engine at the config's log) was not taken: `MB.Session` opens its log
truncating ("w"), so benching would wipe the server's accumulating log (the server appends, and the report's
"last 80" of it spans restarts), and the bench log path is named in bench's own failure messages and its
`saguaro-bench.txt` engine-lines fallback. The report-side fix is self-contained.

## Files

- `saguaro.py` - `report()`: +16/-1 lines (the two changes above).
- `tools/test_setup_qfn.py` - new `ReportBenchLog` class (4 tests): the report right after a bench holds the bench
  log's speed lines and last 25 (and the config-log note points at it); the server's own log stays beside it;
  a `--compare` run shows both sides; with no bench log the old wording stands and no bench-log section appears.

## Tests run and their results

Interpreter: `/opt/llm/saguaro/.venv/bin/python` (3.13.5). The system `python3` lacks `jinja2` (3 pre-existing
errors in `tools/test_setup_qfn.py` - `import serve.server` -> `serve/frontend.py` -> `jinja2` - unrelated to this
change; they pass under the venv). Each module run once, on its own, per the plan.

| module | result |
| --- | --- |
| `tools.test_setup_qfn.ReportBenchLog` (new) | 4 tests, OK |
| `tools.test_setup_qfn` | 173 tests, OK (1 skipped) |
| `tools.test_setup_amd` | 37, OK |
| `tools.test_setup_buildlog` | 6, OK |
| `tools.test_setup_dash` | 45, 4 failures - **pre-existing, unrelated** (see below) |
| `tools.test_setup_download` | 2, OK |
| `tools.test_setup_ds4` | 83, OK |
| `tools.test_setup_hy4` | 35, OK |
| `tools.test_setup_ik2` | 69, OK |
| `tools.test_setup_intel` | 14, OK |
| `tools.test_setup_ling` | 37, OK |
| `tools.test_setup_memlock` | 9, OK |
| `tools.test_setup_mm3` | 31, OK |
| `tools.test_setup_qwen4` | 97, OK |
| `tools.test_setup_server_settings` | 6, OK |
| `tools.test_setup_tui` | 25, OK |
| `tools.test_setup_vswhere` | 10, OK |

`tools.test_setup_dash` failures (3x `GraphModes` braille sparkline goldens - the dot patterns differ systematically -
and `Start.test_only_maya_s_tabs_and_starting_maya_before_it_runs`, timing-flaky: "Ready for 0s"): verified
pre-existing by extracting clean HEAD (`git archive HEAD` into `scratch/clean-check`, since removed) and running the
same module there - the same 4 tests fail. Nothing in this change touches the dashboard.

No lint/typecheck command exists in the tree (`tools/ci/check.sh` is the GPU T1 harness, not run); both edited files
pass `python -m py_compile`.

## GPU tests left for the manager

None: this change is report-side Python only (`saguaro.py report()` + its tests), no engine or GPU code was built
or run, and no GPU test covers `--report`/`--bench`'s log handling (`tools/test_bench.py` stands in for the engine
with mock Python processes - it was not run, as the plan names only `tools/test_setup_*.py` and the serve tests
touched, of which there were none).

## Open questions

- `tools/test_maya_hip.py` also exercises `report()` (`run_report`), but it is not among the plan's named modules,
  so it was not run. Its tests use a temp ROOT that never holds `saguaro-bench.log`/`saguaro-bench-other.log`, so
  the new sections cannot fire there and the no-log path keeps the old wording (covered by the new
  `test_without_a_bench_log_the_old_wording_stands`). `python -m unittest tools.test_maya_hip` is CPU-only if the
  manager wants the extra assurance.
- "Which run it is from" is the bench log file's mtime - the only stamp the log itself carries (`MB.Session` writes
  no header line). If the owner wants the run stamped inside the log (a header line `--bench` writes), that is a
  small follow-up in `tools/maya_bench.py`'s `Session`/`run_session`.
- The pre-existing `test_setup_dash` braille golden failures look environment-related and are worth a separate look.
- `saguaro-bench-other.log` is included when present even after a later plain `--bench` (its mtime says which run
  it is from); if that stale-section noise bothers anyone, it can be limited to when `saguaro-bench.txt` holds a
  compare result.