# REPORT-rc1-soak-mortar

The plan asked for `tools/soak_report.py` (from `saguaro/q1-rc1-soak-tool`) to be run over mortar's production log
(`/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl-hip.log`, rc1 deployed 2026-12-10 ~11:45 PST) with
`--baseline-hours 24`, and the result read for anything worse than 1.3.5 (exits, stalls, faults, error-ended answers,
slower decode/reads).

**The log the plan names does not exist on the box this run is on.** This worktree sits on **mangonel** (its
`hostname`: mangonel; the production log's own lines show the install is 4 x Tesla T4 on CUDA, layer split
11,22,33) - mortar is the RX 9070 XT / HIP box (`docs/RELEASE-CHECKS.md`: "| mortar | RX 9070 XT (HIP) |"), a
different machine, and the run rules keep this run inside the worktree, so mortar's log was unreachable. A search of
`/opt/llm/saguaro` for any `*hip*` file found only source trees, no `-hip.log`; the git history carries no mortar
production log either. What this host does have is the live production log of the same model -
`/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log` (340 MB at run time, still being written) - so the tool was
run over that, read-only and `nice -n 19`, exactly as the plan directs for the log it names. Everything below is
**mangonel's** reading; the mortar run itself stays with the manager, with the exact command at the end.

## What changed, and the files

- `tools/soak_report.py` and `tools/test_soak_report.py` - brought into this branch byte-for-byte from
  `saguaro/q1-rc1-soak-tool` (commit `b2af234b03`), nothing edited. **The tool did not fail on this log's format**:
  both runs below exited 0 and its counts verify against independent greps of the raw log (see Verification), so per
  the plan's own clause there was no tool fix to make, and with no code changed the plan names no test module to
  run, so none ran.
- `REPORT-rc1-soak-mortar.md` - this report.
- `scratch/` (gitignored, not committed): `soak-mortar-report.txt` (the plan-parameters run),
  `soak-mortar-report-split.txt` (the corrected-parameters run), `read_mortar.py` / `read_mortar2.py` and their
  outputs (the fault-shape classification and the error-answer context checks), `deploy-window*.txt` (the raw
  deploy-window extract the verification greps ran over).

No engine, no `serve/`, no config, no doc change; nothing on the production box was written, restarted or sent a
request - the log was only opened and read.

## The deploy time on this box: 12:03, not ~11:45

The plan says rc1 deployed ~11:45 PST. The evidence on this box says the rc1 binary landed at **12:02:58** (the
mtime of `/opt/llm/saguaro/build/qfn/saguaro-qfn`, 110 MB, matches `build-engine.log`'s 12:02:58) and the engine
restarted at **12:03:06** ("engine started:", session up 12:03:40). The 11:43:10 restart ran the **old** binary on a
command line identical to the 10:07 one (diffed argument by argument: no difference), so a `--since "2026-12-10
11:45"` window includes ~15 min of the old build (until its planned QUIT at 11:57:41). Both runs are reported: the
plan's parameters, and the corrected ones. The engine's version string is `0.1.49.2` before and after - the log
cannot tell the builds apart; the binary's mtime is what pins the deploy.

The baseline carries a knob move of its own: `SAGUARO_PIPED_MTP_MAX` went 4 -> 8 at **09:10** on 12-10 (the log's
`SAGUARO_PIPED_MTP:` line reads "at most 4 conversations decode" through 08:38 and "at most 8" from 09:10:27 on;
the config backup `*.json.bak-20261210-pre-mtpmax8` is stamped 08:38:20). So the corrected run splits the baseline
at 09:10 - `baseline 2/2` (09:10 -> 12:03) is the last pre-deploy window on the same MTP setting as the deploy.

## The runs

Both over `/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log`, read-only, `nice -n 19`, with
`/opt/llm/saguaro/.venv/bin/python`.

### 1. The plan's parameters: `--since "2026-12-10 11:45" --baseline-hours 24`

```
soak report
  log span: 2026-12-04 14:32:47 -> 2026-12-10 15:00:22 (144.5 h)
  deploy:   since 2026-12-10 11:45:00
  baseline: 24 h before it

=== deploy (since the build under test): 2026-12-10 11:45:00 -> 2026-12-10 15:00:22 (3.3 h) ===
  engine starts                     3  (0.9/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                     23  (7.1/h)
  fault lines                     134  (41.2/h)
  answers                         996  (305.9/h)
    by end reason: stop 986, error 5, disconnect 5
  decode tok/s p10/p50/p90    35.2 / 44.7 / 55.4
  prompt-read tok/s p10/50/90 70.8 / 378.1 / 1241.7
  expert cache hit            98.3%  (4877006 hits / 4959344 lookups)
  saved-conv reuse lines            0  (0 tokens reused)
  batch summaries             18 reports, 400916 group-steps, 950754 rows, 115.2 rows/s avg
  MTP drafts accepted         69.0%  (550539 of 798400)
  (11 line(s) before the log's first stamp: no window)

=== baseline: 2026-12-09 11:45:00 -> 2026-12-10 11:45:00 (24.0 h) ===
  engine starts                     8  (0.3/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                    122  (5.1/h)
  fault lines                     636  (26.5/h)
  answers                        6749  (281.2/h)
    by end reason: stop 6715, length 3, error 14, cancel 4, disconnect 13
  decode tok/s p10/p50/p90    35.6 / 46.9 / 61.7
  prompt-read tok/s p10/50/90 71.7 / 375.3 / 1300.9
  expert cache hit            96.4%  (7025952 hits / 7285818 lookups)
  saved-conv reuse lines            0  (0 tokens reused)
  batch summaries             552 reports, 3473010 group-steps, 8289488 rows, 111.8 rows/s avg
  MTP drafts accepted         69.5%  (4817794 of 6927659)
  (11 line(s) before the log's first stamp: no window)
```

### 2. Corrected: `--since "2026-12-10 12:03" --baseline-hours 24 --baseline-split "2026-12-10 09:10"`

```
soak report
  log span: 2026-12-04 14:32:47 -> 2026-12-10 15:18:29 (144.8 h)
  deploy:   since 2026-12-10 12:03:00
  baseline: 24 h before it, split at 2026-12-10 09:10:00

=== deploy (since the build under test): 2026-12-10 12:03:00 -> 2026-12-10 15:18:29 (3.3 h) ===
  engine starts                     3  (0.9/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                     23  (7.1/h)
  fault lines                     114  (35.0/h)
  answers                        1098  (337.0/h)
    by end reason: stop 1090, error 3, disconnect 5
  decode tok/s p10/p50/p90    35.2 / 44.2 / 54.0
  prompt-read tok/s p10/50/90 69.3 / 357.3 / 1202.6
  expert cache hit            95.2%  (3349 hits / 3519 lookups)
  saved-conv reuse lines            0  (0 tokens reused)
  batch summaries             15 reports, 384832 group-steps, 913441 rows, 116.7 rows/s avg
  MTP drafts accepted         69.1%  (529294 of 766290)
  (11 line(s) before the log's first stamp: no window)
  recent fault lines:
    2026-12-10 14:18:55  saguaro verify: captured the 1-token window (upload no error, sync no error)
    2026-12-10 14:18:55  saguaro verify: captured the 1-token window (upload no error, sync no error)
    2026-12-10 14:18:55  saguaro verify: captured the 1-token window (upload no error, sync no error)
    2026-12-10 14:18:55  saguaro verify: captured the 1-token window (upload no error, sync no error)
    2026-12-10 14:18:55  saguaro verify: captured the 3-token window (upload no error, sync no error)

=== baseline 1/2: 2026-12-09 12:03:00 -> 2026-12-10 09:10:00 (21.1 h) ===
  engine starts                     4  (0.2/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                     97  (4.6/h)
  fault lines                     416  (19.7/h)
  answers                        6062  (287.1/h)
    by end reason: stop 6046, length 3, error 3, cancel 2, disconnect 8
  decode tok/s p10/p50/p90    37.4 / 47.1 / 61.9
  prompt-read tok/s p10/50/90 72.7 / 382.5 / 1310.6
  expert cache hit            96.0%  (5976001 hits / 6223750 lookups)
  saved-conv reuse lines            0  (0 tokens reused)
  batch summaries             518 reports, 3181794 group-steps, 7584745 rows, 111.9 rows/s avg
  MTP drafts accepted         69.5%  (4408238 of 6338542)
  (11 line(s) before the log's first stamp: no window)

=== baseline 2/2: 2026-12-10 09:10:00 -> 2026-12-10 12:03:00 (2.9 h) ===
  engine starts                     4  (1.4/h)
  engine exits                      0  (0.0/h)
  stalls (no progress)              0  (0.0/h)
  batch stalls                     27  (9.4/h)
  fault lines                     240  (83.2/h)
  answers                         612  (212.3/h)
    by end reason: stop 592, error 13, cancel 2, disconnect 5
  decode tok/s p10/p50/p90    25.0 / 41.1 / 62.0
  prompt-read tok/s p10/50/90 60.7 / 318.9 / 1277.2
  expert cache hit            98.4%  (5923608 hits / 6017893 lookups)
  saved-conv reuse lines            0  (0 tokens reused)
  batch summaries             36 reports, 225405 group-steps, 547595 rows, 105.3 rows/s avg
  MTP drafts accepted         69.4%  (318086 of 458097)
  (11 line(s) before the log's first stamp: no window)
```

## The reading - nothing worse than 1.3.5 shows in the deploy window, on every category the plan lists

- **Exits: 0** in the deploy window and in both baseline windows - no engine death of any kind. The three deploy
  window "engine starts" (12:03, 12:53, 13:59) are all planned admin restarts, each preceded by its own
  `stopping (SIGTERM)` / `the engine ended on QUIT` lines and an exit save of the live conversations (the 12:51:41
  and 13:53:27 stops); none is a crash. The config's mtime (13:58:42) shows an admin config change right before the
  13:58:44 restart - its content was not diffed (outside the plan's named inputs; open question 4).
- **Stalls: none.** Zero "no progress" watchdog lines in every window. Batch stalls: 7.1/h in the deploy window vs
  4.6/h in baseline 1/2 and 9.4/h in baseline 2/2 - the deploy rate is *below* the most recent pre-deploy window's,
  so the batch stall detector sees nothing new from rc1.
- **Faults: zero real ones.** Every "fault line" in every window - all 114 of the deploy window's, plus the
  baselines' 240 and 416 - is the one shape `saguaro verify: captured the N-token window (upload no error, sync no
  error)`: a passing verify whose text contains the word "error" inside "no error" (each window's fault lines were
  classified by shape: one shape, 100%). The tool's fault scan is a keyword screen (its own report says so); on this
  log it is pure false positive. Not "fixed" because the plan asks for a fix only if the tool fails on the format -
  it did not - but flagged as a tool improvement candidate (open question 3).
- **Error-ended answers: 3 in the deploy window, all planned.** All three are at 12:51:47, cut by the planned
  12:51:41 SIGTERM restart (`a request ended: the server is shutting down` beside each). The baseline's 13 (2/2)
  and 3 (1/2) error answers likewise each sit within a second of a planned shutdown or QUIT (09:10, 10:05, 10:06,
  11:57, 08:31 - checked line by line). No unexplained error answer anywhere; the rate is restart-driven, not
  build-driven.
- **Decode: not slower.** The deploy window's p50 (44.2 tok/s) sits between baseline 1/2's 47.1 (the MTP-4 night)
  and baseline 2/2's 41.1 (MTP 8, the same setting as the deploy) - and is *above* the most recent pre-deploy
  window's. The apparent dip against the 24 h baseline (46.9) is the baseline's own MTP 4 -> 8 move at 09:10 mixed
  into it, not rc1. The deploy window's p10 (35.2) is well above baseline 2/2's (25.0). The plan-parameters run
  (which folds in ~15 min of old-binary time) reads the same: 44.7 vs 46.9.
- **Prompt reads: not slower.** Deploy p50 357.3 tok/s vs baseline 2/2's 318.9 and baseline 1/2's 382.5 - between
  the two, above the most recent pre-deploy window.
- **MTP acceptance: unchanged.** 69.1% (deploy) vs 69.4% (2/2) and 69.5% (1/2). Batch throughput: 116.7 rows/s vs
  105.3 / 111.9. Answers per hour: 337 vs 212 / 287 - the deploy window ran busier and stayed healthy.
- **Expert cache: one caveat, not a verdict.** The deploy window's 95.2% rests on 3,519 lookups over 11 lines, while
  the baselines' ~96-98% rest on millions over the big per-conversation cumulative lines (e.g. "2044413 hits /
  2083191 lookups"). Both line kinds exist before *and* after the deploy (the small ~320-lookup interval lines read
  90-99% in both builds), but after the deploy the big cumulative lines were rare, so the two windows' percentages
  are not measured on the same basis. Nothing alarming in either; flagged for the manager (open question 5).

On this box, then: rc1 (the 12:02:58 binary) ran 3.3 h at higher throughput than the baseline windows with zero
exits, zero watchdog stalls, zero real faults, zero unexplained error answers, and decode/read speeds at or above
the most recent pre-deploy window's. The window is short (3.3 h) and the version string cannot prove the build
(0.1.49.2 throughout), so this is a healthy-start reading, not a soak verdict - the soak is the passing days.

## Verification

- Both tool runs exited 0; no format failure, so no tool fix was owed.
- The tool's deploy-window counts were re-derived from the raw log with independent greps over an extract cut at
  the same instant (12:03:00 -> 15:18:29): `[saguaro] done:` lines **1098** (tool: 1098), `batch: stall N` lines
  **23** (tool: 23), `(error,` done lines **3** (tool: 3), `no progress` **0** (tool: 0), engine-death lines
  **0** (tool: 0). Exact agreement.
- The fault classification and the error-answer/shutdown adjacency checks are `scratch/read_mortar.py` and
  `scratch/read_mortar2.py` (outputs kept beside them); both use the tool's own parser.
- No GPU, no engine, no server, no `nvidia-smi`, no request sent, nothing restarted; the production log was opened
  read-only at `nice -n 19`. No test module ran: the plan names none, and this branch changed no code (the tool and
  its 22-test module came in byte-for-byte from `saguaro/q1-rc1-soak-tool`, where they passed).

## GPU / production tests left to the manager

None owed by this branch (no code changed; everything above is CPU-only reads of a log). The plan's real subject -
mortar's rc1 - was never measured here, because mortar's log is not on this box. On mortar:

```
nice -n 19 /opt/llm/saguaro/.venv/bin/python tools/soak_report.py \
    /opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl-hip.log \
    --since "<mortar's rc1 deploy time, YYYY-MM-DD HH:MM>" --baseline-hours 24
```

(read-only over the log; add `--baseline-split` at any knob move inside the baseline, and expect the fault screen
to false-positive on `saguaro verify: ... no error` lines the same way.)

## Open questions

1. **Mortar's log was never read.** This run is on mangonel; the plan's `-hip.log` is absent here and mortar is out
   of this run's reach. The report above answers the plan's categories for mangonel's rc1 window; mortar's own
   numbers await the manager's run (or a follow-up on that box).
2. **Which build is "rc1" on each box, and when did it deploy there?** On mangonel the binary's mtime says
   12:02:58 on 12-10, not the plan's ~11:45; the engine version string (0.1.49.2) is identical before and after, so
   only the mtime distinguishes them. Mortar's deploy time is unstated here.
3. **The fault screen's false positives.** Every fault line on this log is a passing `saguaro verify` line whose
   text says "no error". A fix (skip lines matching `no error`, or anchor the keywords) would make the count mean
   something; the plan only asked for a tool fix on a format failure, so none was made.
4. **The 13:58:42 config change** (mtime) right before the 13:58:44 restart sits inside the deploy window; its
   content was not diffed against the `.bak-20261210-pre-mtpmax8` copy (outside the plan's named inputs). If it
   moved a knob, the deploy window is two windows.
5. **The expert-cache reporting basis.** The big per-conversation cumulative hit-rate lines were common before the
   deploy and rare after; whether that is intended rc1 behaviour or a load artefact is for the manager to say.
6. **The deploy window is 3.3 h.** The reading is a healthy start, not a soak verdict; re-run the tool after a day
   or two of rc1 for the real comparison (the same command, a later `--since` end).
7. Pre-existing, noticed in passing: the log carries 81 `TimeoutStopSec` advisories (llama-swap's stop timeout
   shorter than a full-context stop can take) - 3 of them in the deploy window, so not new with rc1.