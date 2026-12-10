# REPORT-rc1-soak-tool

The soak report tool for verifying a production Saguaro install is stable on the build now deployed, and no worse
than the build before it - built, unit-tested and smoke-run here. The plan's last step (running it over mangonel's
live log and reading the result) is the manager's: this worktree never reads a path outside itself, and the live log
(`saguaro-qwen4-35b-a3b-ud-q4_k_xl.log` under the production install) is such a path. Everything the manager needs
to run it - the command, a sample of the output, and how to read it - is below.

Branch: `saguaro/q1-rc1-soak-tool`, from this worktree's checkout `015264caea` - an ancestor of the plan's base
`saguaro/q1-int-136b` (tip `0f8aac4cf1`, "Saguaro 1.3.6-rc1 (prerelease)"), so this branch does not carry the rc1
tip. The tool is a stdlib log parser and does not depend on the engine code, so the base changes nothing about it;
the CHANGELOG reading below is this worktree's, and which rc1 build mangonel actually runs is open question 1.

## What changed, and the files

Two new files, nothing else touched (no engine, no `serve/qfn_engine.py`, no generated file, no doc, no config):

- `tools/soak_report.py` (new, 444 lines) - the tool. Stdlib only (`argparse`, `re`, `sys`, `datetime`); no
  dependency, so it runs on the production box's own `python3`. Read-only over the log: it opens the log, never
  writes it, sends no request and restarts nothing.
- `tools/test_soak_report.py` (new, 249 lines) - its unit tests, on small fixture logs built inside the module.

`scratch/soak-smoke.log` and `scratch/soak-sample.txt` are the smoke fixture and its output; `scratch/` is
gitignored, so neither is committed (they are this worktree's working notes, per the plan's "temp files ... under
scratch/").

## What the tool reports

Input: an engine log path, `--since "YYYY-MM-DD HH:MM"` (the deploy time, the install's local clock),
`--baseline-hours N` (the baseline's length, default 24) and, optionally, `--baseline-split "YYYY-MM-DD HH:MM"`
(repeatable - it cuts the baseline into sub-windows at a knob change). It reads the install's time-stamped
server/engine log (`serve/logctx.py`'s `StampedLog`: the server's lines and the engine's stderr, every line prefixed
with its time). An unstamped line belongs to the last stamped line, so a multi-line engine message is read whole at
the time it began (the plan's rule).

Output: a short text report setting two windows side by side - the **deploy** window `[--since, end of log]` and the
**baseline** window `[--since - baseline-hours, --since)` (cut into sub-windows by `--baseline-split`) - each with
counts and per-hour rates (so windows of different lengths read against each other):

| figure | from the log's lines |
| --- | --- |
| engine starts | the engine's `session is up` (once per start) |
| engine exits | the server's death lines (`the engine had stopped`, `stopped unexpectedly`, `the engine exited`, `killed by signal`), with their exit codes and signals pulled out |
| stalls | the watchdog's `no progress` lines, and the batch stall detector's `batch: stall N ms` lines |
| fault lines | `error` / `fatal` / `illegal` / `abort` / `out of memory` / `non-finite` / `refus` (case-insensitive); the `done` summaries and the death lines are left out so nothing is counted twice |
| answers | the `[saguaro] done: N tokens in S s (X tok/s) (reason, cancel=...)` lines, by end reason, and the decode tok/s p10 / p50 / p90 of the answers that state a rate above 0 (a 0- or 1-token answer states 0.0, which is not a decode rate) |
| prompt-read speed | the engine's per-request read rate - the solo `prompt N tokens = R reused + X read in T ms (P tok/s)` line and the batch `admitted beside the decoding slots: N prompt tokens (R reused) read in M ms` line - as p10 / p50 / p90 |
| saved-conversation reuse | the engine's `conversation cache: retained K/V reused for X of its Y tokens` lines |
| expert cache hit % | the engine's `decode expert cache hit rate: H% (h hits / l lookups)` lines, summed over the window (the window's own rate, not the mean of the per-request ones) |
| batch summaries | the engine's `saguaro batch (pipelined, G groups of S): N group-steps, R rows in T ms = X rows/s` lines (group-steps, rows and ms summed, rows/s over the window) and the MTP line beside it (`MTP proposals accepted A of P (X%)`) |

The deploy window's recent exits, stalls and faults are listed (the baseline's are counted, not listed, to keep the
report short). The line shapes are the engine's and the server's own (`engines/qfn/src/program/generate.cpp`,
`serve/server.py`), the same shapes `tools/saguaro/check_monitor.py` already reads; a line that does not match a
shape is simply not counted, never a crash.

## Tests run, and their results

One test module, run one at a time, CPU only - no server, no GPU, no engine build, no `nvidia-smi`:

```
python -m unittest tools.test_soak_report        # 22 tests, OK
```

`Ran 22 tests ... OK` (0.012 s). What they pin:

- the parser: a stamp and its body; an unstamped line keeps the last stamped line's time; a line before any stamp has
  no time (and never falls in a window); every line kind - the done answer (reason / rate / tokens / cancel), an exit
  with its code and its signal, a death not double-counted as a fault, the two stalls (with the stall detector's
  start-up line *not* a stall), the prompt-read solo and batch, the reuse / expert / batch / MTP lines;
- the windows: the deploy and the baseline do not overlap, and an event exactly at `--since` falls in the deploy;
- the percentiles: known values, the empty list, the single value;
- the report: both windows present, the decode triple, the exit code and the signal, `--baseline-split` reading as
  its own windows, the deploy listing its recent exits / stalls / faults;
- `main`'s exit codes: 0 a good run, 2 a missing log, a bad `--since`, a bad `--baseline-split`, a non-positive
  `--baseline-hours`.

The tool was also smoke-run end to end over a fixture log that mimics the production shape (a baseline before the
deploy, a deploy after it, one line of every kind, an unstamped continuation line, an exit by code and one by signal,
a `--baseline-split` at the knob change): `scratch/soak-smoke.log` -> `scratch/soak-sample.txt`, exit 0. It was also
run over a tracked production fixture, `serve/fixtures/mangonel-p124q-refusals.txt` (the real mangonel refusal lines
of 11-28): its `[saguaro] done: ... (error, cancel=False)` line is read as an error answer - and, stating 0.0 tok/s,
stays out of the decode percentiles - and its `[saguaro] the engine reported an error:` line as a fault, so the shapes
the tool reads are the production ones, not only the fixture's.

No GPU test is owed by this plan: the tool is stdlib-only log analysis and touches no card. The one thing left to the
manager is the production run below.

## The mangonel run - the manager's, with the command and the reading

The plan's last step is to run the tool over mangonel's live log and read whether rc1 is worse than 1.3.5. I could
not do that step: the live log is outside this worktree, and this run never reads a path outside the worktree (such
a command is refused and ends the run). The tool is built, unit-tested and smoke-run; the production numbers are the
manager's. The command, for mangonel (rc1 deployed 2026-12-10 12:03; `SAGUARO_PIPED_MTP_MAX` moved 4->8 at 09:10, so
the baseline is split there):

```
python3 tools/soak_report.py <production>/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log \
    --since "2026-12-10 12:03" --baseline-hours 24 --baseline-split "2026-12-10 09:10"
```

(`tools/soak_report.py` is stdlib-only, so it runs from a checkout of this branch on the production box, or copied
there; `<production>` is the install's log folder.) The report has three windows:

- **deploy** `[12-10 12:03, end]` - rc1, MTP 8;
- **baseline 2/2** `[12-10 09:10, 12:03)` - the build before rc1, MTP 8;
- **baseline 1/2** `[12-09 12:03, 12-10 09:10)` - the build before rc1, MTP 4.

A sample of the output (the smoke fixture, trimmed to the deploy window; the baselines follow in the same shape):

```
=== deploy (since the build under test): 2026-12-10 12:03:00 -> 2026-12-10 13:00:01 (1.0 h) ===
  engine starts                     3  (3.2/h)
  engine exits                      2  (2.1/h)  [exit code 1 x1]  [signal 6 x1]
  stalls (no progress)              1  (1.1/h)
  batch stalls                      1  (1.1/h)
  fault lines                       2  (2.1/h)
  answers                           4  (4.2/h)
    by end reason: stop 2, length 1, error 1
  decode tok/s p10/p50/p90    16.4 / 18.0 / 20.7
  prompt-read tok/s p10/50/90 1536.0 / 1536.0 / 1536.0
  expert cache hit            85.0%  (1700 hits / 2000 lookups)
  saved-conv reuse lines            1  (1024 tokens reused)
  batch summaries             1 reports, 50 group-steps, 160 rows, 16.0 rows/s avg
  MTP drafts accepted         95.0%  (95 of 100)
  recent engine exits:
    2026-12-10 12:46:01  [saguaro] the engine stopped unexpectedly (killed by signal 6 (SIGABRT, Aborted))
    2026-12-10 12:25:00  [saguaro] the engine had stopped (exit code 1); starting it again (a minute or two) ...
  recent stalls:
    2026-12-10 12:45:01  saguaro serve: no progress for 30 s during a request (decode) - stopping the engine ...
  recent fault lines:
    2026-12-10 12:36:00  saguaro serve: non-finite logits (#879) in slot 0's fast-lane read at position 12: ...
    2026-12-10 12:36:00  because the K/V could not grow: out of memory at position 12
```

### Reading: is anything worse than 1.3.5?

The comparison that isolates the build is **deploy vs baseline 2/2** - both run MTP 8, so a difference between them
is the build (rc1 vs whatever ran before 12:03), not the knob. **Baseline 2/2 vs baseline 1/2** isolates the knob
(MTP 8 vs 4) on the same earlier build. "Worse than 1.3.5" would show as, in the deploy window against baseline 2/2,
per hour (the rates, not the raw counts - the windows are different lengths):

- more **engine exits** (any exit code, any signal) - rc1 crashing or being killed more;
- more **fault lines** - and the listed examples say which (an `out of memory` / `non-finite` / `illegal` cluster is
  the signal to look at; a single benign `error` line is not);
- more **stalls** (`no progress`, `batch: stall`) - rc1 holding the serve loop more;
- a lower **decode tok/s p50** or **prompt-read p50** - rc1 slower per answer;
- a lower **expert cache hit %** or **MTP acceptance** - rc1 caching or drafting worse.

What the code says to expect, so the reading has a baseline of its own: in this worktree's CHANGELOG the only
1.3.6 (unreleased) change is the small-desktop-card fix - the setup's `--vram-reserve-mib`
dropped to 1536 MiB where every card is 12 GB or less, and the engine's auto sizing shrinks a reserve that leaves the
expert tier no slot. Mangonel is 4x T4 (16 GB a card), so that fix does not reach it: on this build rc1 should behave
as 1.3.5 did on mangonel, and a soak difference would be workload or noise, not a code regression. Two cautions for
the manager, both open questions below: confirm which rc1 build mangonel actually runs (a later rc carries the expert
RAM-tier overcommit fix for the Paul box's OOM-killed engine - `0c3e45edb5`, not on this branch - which would change
the reading of any `out of memory` exit); and attribute a decode-speed difference between baseline 1/2 and baseline
2/2 to the MTP 4->8 move (more drafts kept), not to the build.

## GPU / production tests left to the manager

- **The production soak run** above, over mangonel's live log, and the reading of its three windows. (Not a GPU
  test - the tool is CPU-only and read-only - but it is a production-log read this worktree may not make.)
- No engine build, no card test, no `nvidia-smi`, no engine run is owed by this plan: nothing here compiles or runs
  GPU code.

## Open questions

1. **Which rc1 build is mangonel running?** This worktree is at `015264caea`, an ancestor of the plan's base
   `q1-int-136b`'s tip (1.3.6-rc1, `0f8aac4cf1`), so it cannot answer this. In this worktree's CHANGELOG the only
   1.3.6 change is the small-card vram-reserve fix (no effect on a 16 GB T4), but the rc1 tip - and the build mangonel
   actually runs - may carry more: a later integration branch has the expert RAM-tier overcommit fix (`0c3e45edb5`,
   the Paul box's OOM-killed engine), and if mangonel runs a build with it, the reading of any `out of memory` /
   exit cluster changes. The manager should name the deployed ref and read against that build's CHANGELOG.
2. **"The same window length before it" vs `--baseline-hours 24`.** The plan asks for a baseline of the same length
   as the deploy window, but also gives `--baseline-hours 24`, and mangonel's "split the baseline at 09:10" needs a
   baseline reaching back past 09:10 (2 h 53 m before the deploy) - which a matched-length baseline (the deploy
   window is about an hour at run time) would not reach. I read `--baseline-hours` as the baseline's length (default
   24), which satisfies the mangonel step; the per-hour rates make windows of different lengths comparable. If the
   manager wants a matched-length baseline instead, pass `--baseline-hours` equal to the deploy window's length in
   hours.
3. **The fault scan is a keyword scan** (the plan's words). It can catch a line that is not a true fault (an `error`
   inside a path or a quoted string) and miss a fault that carries none of the words (a bare `ERR` protocol line with
   no keyword). The deploy window's recent fault lines are listed so the reader can judge; the count is a screen, not
   a verdict.
4. **The tool reads the whole log into memory.** A 24 h log of a busy install can be large; if it strains the box,
   trim the log to the window or run it where the memory is. (Streaming line-by-line is a small change if it is ever
   needed; `check_monitor.py` reads the whole file too.)
5. **Decode percentiles exclude 0- and 1-token answers** (their done line states 0.0 tok/s, which is not a decode
   rate, and a p10 of 0 would read as "answers stall" when they never decoded). If the manager wants every answer
   counted, it is a one-line change in `aggregate`.

## Housekeeping

- Four commits: the tool, the tests, a trailing-newline hygiene fix on those two (the house's L-5 / NIT-2 precedent),
  and this report. Each names only its own files; no `git add -A`.
- No `Co-Authored-By`, `Claude-Session` or `Assisted-by` lines, no absolute paths or secrets in any diff.
- `serve/qfn_engine.py` untouched (the generated-file rule not engaged - no engine source changed).
- This report is force-added past the shared `info/exclude` that names `REPORT-*.md` (and `PLAN-rc1-soak-tool.md`),
  the house way for a task's review; like every task report it stays on the task branch and is dropped at the merge
  (`tools/test_repo_tidy.py` keeps such files out of the product tree).
