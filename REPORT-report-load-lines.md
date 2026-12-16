# report-load-lines - REPORT

**issue #18**: `--report`'s "speed and memory lines" section came out `(last 80 of 0) (nothing)` on 1.3.9 for a
Qwen4 (`saguaro-qfn`) log that had the load lines (`ref/report-139.txt`).  Fixed in `saguaro.py`.  CPU-only: no
GPU, no CUDA/HIP binary, no engine, no `nvidia-smi`.

## What changed

The section filters the engine log with `REPORT_LINES`, applied line by line by `speed_lines`.  Two defects made a
Qwen4 section empty:

1. **The time stamp defeated the `^` anchors.**  Every engine log line starts with the time - `serve/logctx.py`'s
   `StampedLog` puts `2026-12-16 17:19:00.000 ` in front of each (the engine's own stderr arrives through
   `logctx.copy_lines`).  `REPORT_LINES` matches QFN's lines with `^`-anchored patterns (`^VRAM dev=`,
   `^STAT tok_s=`, `^saguaro batch: `, `^saguaro serve: ...`) that read the line's start - but the line starts with
   the stamp, so none matched.  The one line a 1.3.9 report did show was an NVML error matching `ERR` inside
   "Errno".
2. **The load lines were not in the filter at all.**  The engine's load-time decisions - `INFO ... expert_slots=`,
   `saguaro generate: elastic slots ...`, `saguaro generate: KV streaming ...` and the new configured-context
   guarantee (`saguaro generate: ... guaranteed at load`, 1.3.10's WARNING / OK line) - had no `REPORT_LINES`
   pattern.

The fix, all in `saguaro.py`:

- `speed_lines` matches each line **without its leading stamp** (`unstamp`, serve/logctx.py's, kept local so this
  standalone script keeps running without the `serve` package).  A picked line keeps its stamp - the report shows
  the log's own lines.
- `REPORT_LINES` gains QFN's load lines: `^INFO .*expert_slots=`, `^saguaro generate: elastic slots`,
  `^saguaro generate: KV streaming`, `^saguaro generate: .*guaranteed at load` (matches both the OK and the "not
  guaranteed" WARNING).
- The section shows the **last load's** lines: `last_load` slices the log from the last `engine started:` marker
  (`serve/qfn_engine.py:1134`, #779), so a restart no longer leaves an older start's lines in the report.  A log
  with no marker (an engine that prints none, or a log older than the marker) falls back to the whole log.  Applied
  to the config's log and to `--bench` / `--compare`'s log.

## Plan steps 1-3

### 1. The filter, and why it matched 0 lines

- The filter is `REPORT_LINES` - `saguaro.py:7414` (before the fix), applied in `speed_lines` (`saguaro.py:7434`),
  called from `report` at `saguaro.py:7706` (the config's log) and `saguaro.py:7721` (`--bench` / `--compare`).
  There is no `tools/report*`; the section is built inside `saguaro.py`'s `report`.
- Why 0: the `^` anchors vs the `StampedLog` time stamp, and the load lines absent from the pattern.  Reproduced in
  `scratch/diag.py`: 14 realistic Qwen4 load+speed lines matched **0** before the fix and **10** after (the 4 that
  still do not match are the `engine started` marker and three load lines the issue does not name).

### 2. The fix

`saguaro.py` (commit `report-load-lines step 2`): `unstamp` + the match in `speed_lines`; four QFN load patterns in
`REPORT_LINES`; `ENGINE_STARTED` + `last_load`, applied at both report call sites.  `serve/qfn_engine.py` was not
touched - its `engine started` line is only read.

### 3. CPU tests

`tools/test_setup_qfn.py`'s `ReportLoadLines` (commit `report-load-lines step 3`): a Qwen4 engine log shaped like
`ref/report-139.txt` (stamped, `engine started` marker, the load lines, the answers that followed) and a 1.3.7-shaped
log (no guarantee line - that came with 1.3.10).  It pins: `unstamp` takes only the leading time; `speed_lines`
matches the stamped load lines; `last_load` slices after the last marker and falls back to the whole log without
one; the report's section shows the load lines (not `(last 80 of 0)`), shows the last load only, still shows a
1.3.7 log's load, and shows the guarantee's WARNING variant.

## Files changed

- `saguaro.py` - the fix (step 2).
- `tools/test_setup_qfn.py` - `ReportLoadLines` (step 3).
- `REPORT-report-load-lines.md` - this report.

(`scratch/diag.py`, `scratch/commitmsg.txt` are scratch; `scratch/` is gitignored.)

## Tests run and results

All CPU-only, `/opt/llm/saguaro/.venv/bin/python`, no GPU, no engine:

| command | result |
|---|---|
| `python -m unittest tools.test_setup_qfn.ReportLoadLines -v` | 7 OK |
| `python -m unittest tools.test_setup_qfn` (whole module) | 226 OK, 1 skipped |
| `python -m unittest tools.test_setup_qfn.ReportBenchLog tools.test_setup_qfn.ReportHandMadeEngine` | 10 OK |
| `python -m unittest tools.test_maya_hip.HipSetupTests.test_report_rocm_smi_json_and_engine_speed_lines tools.test_maya_hip.HipSetupTests.test_report_carries_minimax_engine_lines` | 2 OK (GLM / MiniMax `speed_lines` unchanged) |
| `python -m unittest tools.test_setup_qwen4.Bench.test_report_takes_its_speed_lines` | 1 OK |
| `python -m unittest tools.test_qfn_calibrate.BenchQfn.test_speed_lines_pick_qfn_stat_lines` | 1 OK |
| `python -m py_compile saguaro.py tools/test_setup_qfn.py` | clean |

`tools.test_setup_qfn`'s ResourceWarnings (unclosed `/proc/cpuinfo` in `setup.py`) are pre-existing and unrelated.

## Rules checked

- The section shows the last load's lines, from the last `engine started` - `last_load`, pinned by
  `test_the_section_shows_the_last_load_only`.
- Works for every engine kind - the stamp strip and the `last_load` fallback are engine-agnostic; the new patterns
  are QFN's and the existing GLM / DS4 / MiniMax / Ling / Hy4 / Ik2 patterns are untouched (their tests pass).  A
  log with no `engine started` marker uses the whole log.
- The new `guaranteed at load` WARNING / OK line is included - both variants match `^saguaro generate: .*guaranteed
  at load` (`test_the_guarantee_warning_is_shown_too`, `test_the_load_lines_are_shown_not_an_empty_section`).
- `serve/qfn_engine.py` was not hand-edited (the `engine started` marker is only read).
- CPU-only: no GPU, no CUDA/HIP test binary, no engine, no `nvidia-smi`.
- Existing behaviour kept: `speed_lines` picks the same lines for stamp-less logs (the strip is a no-op) and the
  report's "last 25 lines" section is untouched.

## GPU tests left to the manager

None run here (CPU-only rule).  To confirm end to end on real cards:

- Start a real Qwen4 / Flash-Next (`saguaro-qfn`) engine on the cards, answer once, then `./saguaro.sh --report`:
  the config log's "speed and memory lines" section should list the load (`VRAM dev=`, `INFO ... expert_slots=`,
  `elastic slots`, `KV streaming`, the guarantee) and the answer's `saguaro serve:` / `saguaro batch:` / `STAT`
  lines - not `(last 80 of 0) (nothing)`.
- Restart the engine once and re-run `--report`: only the last start's lines should appear.

## Open questions

- The `INFO` pattern is `^INFO .*expert_slots=` (the plan named "INFO ... expert_slots=").  The engine's other
  load-time `INFO` lines (`engine_kind=qfn`, `turbo_skip`, `vision_lend`) and its runtime `INFO` lines
  (`sess_event=`, `ram_pressure_stage=`) are deliberately not matched, to keep the section to the load's memory
  facts; widen if the reporter wants them.
- `last_load` keys on the literal `engine started:` that `serve/qfn_engine.py:1134` writes.  If the marker's wording
  changes, the section falls back to the whole log (still correct, just not scoped).
- The section still caps at the last 80 matched lines; a load with more than 80 matched lines after it could push
  the earliest load lines out of view (pre-existing cap, unchanged).