# REPORT - i7b-report-bench-log-rebase

Plan: `PLAN-i7b-report-bench-log-rebase.md`. Branch: `saguaro/q1-i7b-report-bench-log-rebase`, from `saguaro/dev`
(`c37837e14`, VERSION 1.3.0-rc7 - the plan's "1.3.1" is the next release number; dev under the branch also carries
i4-buildsh-fresh-clone, merged after the plan was written). Two commits on top of dev:

- `cf5fb424e` - i7's code commit `f402abc71` cherry-picked (author and message kept; applied clean, no conflicts).
  i7's report commit `1d06bb6f6` (REPORT-*) skipped, per the plan. No other commits on `saguaro/q1-i7-report-bench-log`.
- `ae3964e1b` - the fixture fix that makes the cherry-pick green on dev (below).

No GPU was touched: no engine, no CUDA/HIP binary, no nvidia-smi load - everything below is CPU-only Python under
`/opt/llm/saguaro/.venv/bin/python` (3.13.5). No attribution lines on either commit.

## What changed

**The cherry-pick.** `saguaro.py report()` gains i7's change as reviewed on i7: when the config's own engine log does
not exist and `saguaro-bench.log` does, the note says "the server has not written it; --bench's engine log is
saguaro-bench.log, below" instead of "not written yet (start Saguaro once and ask it something)"; and the bench's
engine log(s) - `saguaro-bench.log` ("from --bench") and, when present, `saguaro-bench-other.log` ("from --compare,
the other build") - get their own report sections: the speed and memory lines (last 80 of N, through the same
`speed_lines` pick) and the last 25 lines, each titled with the log file's time ("(from --bench, <mtime>; last 80 of
N)") - the log holds the last run's session, overwritten each `--bench`. The code applied without conflict: dev never
touched `report()`'s engine-log part.

**What in dev broke the test - not the plan's two guesses.** The plan suspected i1's import changes or i5's
quiet-check text in saguaro.py's report code. Neither touched the report's engine-log section: i1 changed
`import_model`/`models_folder`/the data-folder rule, i5 changed `tools/maya_bench.py`'s quiet check and its tests.
The actual cause is in dev through r130-fixes: `0adeacc70` ("setup: Qwen4 drafts on AMD - say so; the runtime config
branch goes") deleted the q36 runtime driver path - `set_up_qwen4` refuses anything but the compiled engine since
1.3.0 - and with it the q36 speed-line pattern `^saguaro q36: (?!KV CHECK)` from `REPORT_LINES` (saguaro.py:6048-6052
now). i7's test fixture's first bench-log line was a q36 driver line ("saguaro q36: context 1048576 cells, ..."), so
`speed_lines` no longer picked it: the report's bench-log section said "last 80 of 1" instead of "last 80 of 2" and
`tools.test_setup_qfn.ReportBenchLog.test_right_after_bench_the_report_holds_its_engine_log` failed exactly as the
plan describes (verified on the cherry-pick before the fix: `AssertionError: Regex didn't match: ... last 80 of 2\)
not found in 'Engine log saguaro-bench.log: the speed and memory lines (from --bench, 2026-12-05 03:59; last 80 of
1)'`). Nothing in the tree prints a "saguaro q36:" line any more (the only remaining mentions are a CI comment and
`tools/qwen4/kv_check.py` parsing the old strata-q36 driver's output, which lives outside this tree).

**The fix - both work.** `ae3964e1b` adapts the fixture, not the feature: i7's `report()` code stands exactly as
reviewed, and dev's q36 removal stands (the pattern is not restored - the driver that printed those lines is gone).
The fixture's dead q36 line becomes the compiled Qwen4 engine's own bookkeeping line - `VRAM dev=0 pci=... total=...
free=... weights=... kv=... ...` in the QFN engine's format (`engines/qfn/src/program/generate.cpp:13757`; the
compiled Qwen4 runs the QFN engine on CUDA/HIP) - which `REPORT_LINES` picks (`^VRAM dev=`), keeping the section's
"last 80 of 2" and its role as the log's memory/placement line. One assertion follows it ("VRAM dev=0 pci=" in the
speed section). The session line ("saguaro serve: session 1: prompt 2048 tokens = ...") stands: it is still a real
engine format (the Mac Qwen4 engine, `src/metal/qwen4/q4_metal.cpp:1620`), still picked by dev's `REPORT_LINES`, and
dev's own `tools/test_setup_qwen4.py` fixture uses the same format. The `llama_model_load` control line (not a speed
line; only the last-25 section keeps it) is untouched.

## Files

- `saguaro.py` - i7's `report()` change (+16/-1), via the cherry-pick; nothing else.
- `tools/test_setup_qfn.py` - i7's `ReportBenchLog` class (+106, 4 tests), via the cherry-pick; then the fixture's
  bench-log placement line and its one assertion adapted for dev's compiled-only Qwen4 (+5/-2).

## Tests run and their results

Each module run once, on its own, with `/opt/llm/saguaro/.venv/bin/python -m unittest` (the system `python3` lacks
`jinja2` - a pre-existing environment gap, i4's report). The plan's gate: `tools/test_setup_*.py` green, the 4
dashboard braille/Start failures pre-existing.

| module | result |
| --- | --- |
| `tools.test_setup_qfn.ReportBenchLog` (the plan's named test) | 4 tests, OK (1 FAIL before the fix, as the plan says) |
| `tools.test_setup_qfn` | 173 tests, OK (1 skipped) |
| `tools.test_setup_amd` | 37, OK |
| `tools.test_setup_buildlog` | 6, OK |
| `tools.test_setup_dash` | 45 - the known pre-existing 4: 3 `GraphModes` braille sparkline goldens (the dot patterns differ systematically) + `Start.test_only_maya_s_tabs_and_starting_maya_before_it_runs`, which ERRORed in one full-module run and passes run on its own (the timing flake - "Ready for 0s" - i7's report names); pre-existing per the plan, re-verified at base 43e74dacf by i5's review (4366e3c1d); nothing here touches the dashboard |
| `tools.test_setup_data_folder` | 14, OK |
| `tools.test_setup_download` | 2, OK |
| `tools.test_setup_ds4` | 83, OK |
| `tools.test_setup_hy4` | 35, OK |
| `tools.test_setup_ik2` | 69, OK |
| `tools.test_setup_intel` | 14, OK |
| `tools.test_setup_ling` | 37, OK |
| `tools.test_setup_memlock` | 9, OK |
| `tools.test_setup_mm3` | 31, OK |
| `tools.test_setup_qwen4` | 86, OK (i7's report counted 97 at 1.3.0 - `0adeacc70` deleted this module's runtime-path tests with the driver; a pre-existing dev-side count change, all green) |
| `tools.test_setup_server_settings` | 11, OK (i7's report counted 6 - r130-fixes added the --allow/--idle-unload tests; pre-existing, all green) |
| `tools.test_setup_tui` | 25, OK |
| `tools.test_setup_vswhere` | 10, OK |

`python -m py_compile` on both edited files: OK. No lint/typecheck command exists in the tree (`tools/ci/check.sh` is
the GPU T1 harness, not run).

## GPU tests left for the manager

None owed by this diff: it is report-side Python only (`saguaro.py report()` + its tests), no engine or GPU code was
built or run, and no GPU test covers `--report`/`--bench`'s log handling (`tools/test_bench.py` stands in for the
engine with mock Python processes; it is not a `test_setup_*` module and this diff does not touch it). One optional
on-box confirmation, if a card box has a working Qwen4 setup: `./saguaro.sh --bench` then `./saguaro.sh --report` -
the report should hold "Engine log saguaro-bench.log: the speed and memory lines (from --bench, <the bench's time>;
last 80 of N)" and "... the last 25 lines (from --bench, ...)" sections with the engine's real lines, the config's
own log entry pointing at the bench log, and (after a `--compare`) the `saguaro-bench-other.log` sections too.

## Open questions

- The plan's suspected causes (i1's import changes, i5's quiet-check text) were not it - the cause is r130-fixes'
  q36 removal (`0adeacc70`). Recorded so nobody looks for it in i1/i5.
- The fixture's session line ("saguaro serve: session 1: prompt ...") is the Mac Qwen4 engine's format inside a
  CUDA-backend fixture - kept from i7's reviewed version (still picked, still used by dev's own test_setup_qwen4
  fixture). If engine-purity for the config's backend is wanted, the per-turn line could swap to a QFN
  "PP ... new_read=" line (also picked): the count (2) and every other assertion would stand.
- `tools/test_maya_hip.py` also exercises `report()` (`run_report`) but is not among the plan's named modules, so it
  was not run; its temp ROOT never holds `saguaro-bench.log`/`saguaro-bench-other.log`, so the new sections cannot
  fire there (i7's open question, still standing).
- "Which run it is from" is still the bench log file's mtime - the only stamp the log carries. If the owner wants the
  run stamped inside the log (a header line `--bench` writes), that is a small follow-up in `tools/maya_bench.py`'s
  `Session`/`run_session` (i7's open question, still standing).
- The pre-existing `test_setup_dash` failures (braille goldens + the flaky Start test) are still worth a separate
  look (i7's open question, still standing).