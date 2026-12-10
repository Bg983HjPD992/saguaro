# REPORT-rc1-soak-paul

Task: run `tools/soak_report.py` (from `saguaro/q1-rc1-soak-tool`) on Paul's production log
(`/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log`, rc1 deployed 2026-12-10 12:54 PST) with
`--baseline-hours 24`, and report anything worse than 1.3.5 (exits, stalls, faults, error-ended answers,
slower decode/reads). Read-only on production.

## What changed and the files

- `tools/soak_report.py`, `tools/test_soak_report.py` - brought in from `saguaro/q1-rc1-soak-tool`,
  byte-for-byte, no change (commit `a1e35a4f4f`; `git diff saguaro/q1-rc1-soak-tool -- <both>` is empty).
  The soak report tool: stdlib only, read-only over the log (opened, never written; no request sent,
  nothing restarted), two windows (deploy since `--since`, baseline `--baseline-hours` before it) side by
  side.
- Nothing else edited. The PLAN is left uncommitted (the house way).

## Tests run and their results (CPU only, one at a time)

- `tools.test_soak_report` - **22 tests OK** (`/opt/llm/saguaro/.venv/bin/python -m unittest
  tools.test_soak_report -v`). No server, no GPU, no engine build, no nvidia-smi; the only disk reads are
  the two `main()` cases' temp files.
- Smoke-run end to end over the tracked production-shape fixture
  `serve/fixtures/mangonel-p124q-refusals.txt` (the real mangonel refusal lines of 11-28): rc 0, the report
  renders both windows, the error answer is counted under answers and its engine-error line as a fault.
- Smoke-run over a synthetic paul-shape fixture built in `scratch/soak-paul/paul-shape.log` (NOT Paul's
  actual log - a stand-in with one line of every kind the report counts, deploy at 12:54): rc 0, both
  windows render with every metric populated. Sample output below.

## The production log read is blocked - the run is the manager's

The plan names the log at `/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log` and says to read it with
`sudo -n -u llm cat`. The run rules for this task keep the run inside the worktree: never read, list or
write any path outside it (no `/tmp`, no `/opt/llm`, no other `/data/llm` folders) - such a command is
refused and ends the run. The log is outside the worktree, and it is not in the worktree nor in any of git
history (verified: `find` over the tree, `git log --all -S` over the filename and the log's shapes). So the
production soak run itself is the manager's, exactly as the `q1-rc1-soak-tool` and `save-write-volume`
tasks left theirs. The tool is ready and verified; the manager runs it on the box.

The exact command (read-only over the log; the tool opens it, never writes, sends no request, restarts
nothing):

```
python3 tools/soak_report.py /opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log \
    --since "2026-12-10 12:54" --baseline-hours 24
```

If the log is not readable by the running user, read it as the plan says and feed the tool a copy:
`sudo -n -u llm cat /opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log > <copy>` then point the tool at
the copy. The tool's own exit codes: 0 a good run, 2 a missing log / a bad `--since` / a bad
`--baseline-split` / a non-positive `--baseline-hours`.

## The reading

"Worse than 1.3.5" reads as, in the deploy window (rc1) against the baseline (the 24 h before the deploy):

- **more engine exits per hour** (the death lines, with their exit codes / signals listed under the deploy
  window's "recent engine exits"),
- **more stalls per hour** (the watchdog's "no progress" lines and the batch stall detector's "batch: stall
  N ms" lines),
- **more fault lines per hour** (the keyword screen `error|fatal|illegal|abort|out of memory|non-finite|refus`,
  the `[saguaro] done:` summaries and the engine-death lines left out so nothing is double-counted),
- **more error-ended answers** (the `by end reason:` line's `error` count),
- **a lower decode tok/s p50** or **a lower prompt-read tok/s p50** in the deploy window than the baseline
  (the 0- and 1-token answers state 0.0 tok/s and stay out of the decode percentiles, so a burst of short
  error answers does not drag the decode figure down - it shows under "by end reason" instead).

The expectation for this box: the 1.3.6 changes that reach Paul's P40 are the `qfn-ram-tier-overcommit`
fixes, made for exactly this box (31 GB RAM + a P40, Qwen4-35B-A3B UD-Q4_K_XL) - the expert RAM tier never
exceeds MemAvailable, so the 19.92 GiB stock arena that OOM-killed the 1.3.5 engine (anon RSS 22.4 GB over
20.71 GiB available) shrinks to the room and the engine loads the resident file tier instead. So rc1 should
read as **stable where 1.3.5 was not**: if the baseline shows exits / OOM faults and the deploy window does
not, rc1 is better than 1.3.5, not worse. A deploy window with exits / stalls / faults the baseline did not
carry, or a lower decode / prompt-read p50, is the "worse than 1.3.5" signal.

Sample output (from the synthetic `scratch/soak-paul/paul-shape.log` stand-in, NOT Paul's actual log - it
shows the shape and what to read, the figures are invented):

```
soak report
  log span: 2026-12-09 13:02:11 -> 2026-12-10 14:18:22 (25.3 h)
  deploy:   since 2026-12-10 12:54:00
  baseline: 24 h before it

=== deploy (since the build under test): 2026-12-10 12:54:00 -> 2026-12-10 14:18:22 (1.4 h) ===
  engine starts                     1  (0.7/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                      0  (0.0/h)
  fault lines                       0  (0.0/h)
  answers                           3  (2.1/h)
    by end reason: stop 2, cancel 1
  decode tok/s p10/p50/p90    17.6 / 22.0 / 24.9
  prompt-read tok/s p10/50/90 800.0 / 800.0 / 800.0
  expert cache hit            79.3%  (1586 hits / 2000 lookups)
  saved-conv reuse lines            0  (0 tokens reused)
  batch summaries             1 reports, 18 group-steps, 36 rows, 10.9 rows/s avg
  MTP drafts accepted         76.4%  (55 of 72)

=== baseline: 2026-12-09 12:54:00 -> 2026-12-10 12:54:00 (24.0 h) ===
  engine starts                     1  (0.0/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                      0  (0.0/h)
  fault lines                       1  (0.0/h)
  answers                           6  (0.2/h)
    by end reason: stop 4, length 1, error 1
  decode tok/s p10/p50/p90    21.9 / 24.0 / 25.1
  prompt-read tok/s p10/50/90 424.8 / 790.7 / 796.1
  expert cache hit            75.4%  (4523 hits / 6000 lookups)
  saved-conv reuse lines            1  (410 tokens reused)
  batch summaries             1 reports, 22 group-steps, 44 rows, 10.7 rows/s avg
  MTP drafts accepted         75.0%  (66 of 88)
```

## GPU / production tests left to the manager

- The production soak run above and its reading (the deploy window against the baseline, "worse than 1.3.5"
  or not).
- No engine build, no card test and no nvidia-smi is owed by this task - the tool is pure host-side Python
  over a log, and nothing here touched the GPU.

## Open questions

- Which rc1 build Paul runs: this worktree is at `015264caea`, an ancestor of the `q1-int-136b` rc1 tip, and
  cannot say which rc1 tip was deployed on 12-10 12:54.
- Whether the tool handles Paul's actual log format: it could not be tested against the live log (the run
  rules keep this run from reading it). The tool is tested against production-shape fixtures (the mangonel
  refusal lines and the 22 unit tests cover every line kind it counts), so a format failure would show as a
  metric reading zero where the log plainly carries the line - the plan's "fix the tool (with a test) and say
  so" applies if the manager sees that.
- The baseline-length reading: `--baseline-hours 24` is the plan's ask; "the same window length" as the
  deploy would be a different figure (the deploy window is only as long as the log since 12-54).
- The fault scan is a keyword screen (`error|fatal|illegal|abort|out of memory|non-finite|refus`), not a
  semantic one - a benign line carrying one of those words counts as a fault.
- The whole log is read into memory (`f.read()`), fine for a day's log, worth noting for a multi-week one.
- The decode percentile's 0-rate filter: a 0- or 1-token answer states 0.0 tok/s and is left out of the
  decode percentiles (it is not a decode rate), so it shows under "by end reason" instead.