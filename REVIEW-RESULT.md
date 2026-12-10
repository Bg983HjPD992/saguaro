# REVIEW-RESULT-rc1-soak-mortar

MERGE-WITH-NITS

## Findings

### INFO-1: The plan's subject (mortar's rc1) was never measured

The plan asked for `tools/soak_report.py` to be run over mortar's production log (`/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl-hip.log`). The report (REPORT-rc1-soak-mortar.md:8-16) states this log is not on this box: the worktree is on mangonel (4x Tesla T4 on CUDA), and mortar is the RX 9070 XT / HIP box, a different machine the run rules keep out of reach. The report ran the tool over mangonel's live production log instead and is transparent about the substitution.

The report's reading (REPORT-rc1-soak-mortar.md:158-197) answers the plan's categories for mangonel's rc1 window: 0 exits, 0 watchdog stalls, batch stalls below the most recent pre-deploy window's rate, every "fault line" the one benign shape `saguaro verify: ... (upload no error, sync no error)`, 3 error-ended answers all cut by a planned restart, decode p50 between the two baseline windows and above the most recent pre-deploy window's, prompt-read p50 likewise, MTP acceptance unchanged, batch throughput up. The report concludes "nothing worse than 1.3.5 shows in the deploy window" for mangonel.

The plan's actual question — is mortar's rc1 worse than 1.3.5? — is unanswered. The report leaves the mortar run to the manager with the exact command (REPORT-rc1-soak-mortar.md:217-224). This is a reasonable handling of an environmental constraint: the log is not on this box, the run rules keep this run inside the worktree, and the report did what it could with the log it had. The deviation is forced by the environment, not by the coder's choice.

### INFO-2: The report's open questions are well-noted

The report (REPORT-rc1-soak-mortar.md:226-245) flags seven open questions, including:
- The fault screen's false positives (every "fault line" is a passing verify whose text says "no error") — a fix candidate, not made because the plan asks only on a format failure.
- The expert cache's 95.2% resting on 3,519 lookups over 11 interval lines vs the baselines' millions over cumulative ones — the two windows' percentages are not measured on the same basis.
- The deploy window's shortness (3.3 h) — a healthy start, not a soak verdict.
- The undiffed 13:58:42 config change inside the window.
- The pre-existing TimeoutStopSec advisories (81 in the log, 3 in the window).

These are good observations that the manager should consider when reading the report.

## Checks passed

### Correctness bugs

None found. The tool (tools/soak_report.py) is a straightforward log parser and aggregator: it reads a time-stamped log, parses events (answers, exits, stalls, faults, prefill rates, batch summaries, MTP acceptance, expert cache hits, conversation reuse), aggregates them by window, and renders a report. The code is clean, the regexes are well-formed, the window boundaries are correct (deploy is `[since, log_end]` inclusive, baseline is `[since - hours, since)` exclusive, splits cut the baseline), and the percentile calculation matches numpy's default rule.

The tool's fault detection (tools/soak_report.py:184-188) correctly excludes answer lines and exit lines from the fault count, so a "killed by signal 6 (SIGABRT, Aborted)" death is counted as an exit, not double-counted as a fault. The batch stall detector's start-up line ("batch: stall detector on: ...") is not counted as a stall (tools/soak_report.py:77, test at tools/test_soak_report.py:116-119).

### Behaviour with the feature OFF

No existing code changed. The branch adds three new files (tools/soak_report.py, tools/test_soak_report.py, REPORT-rc1-soak-mortar.md) and modifies nothing else. serve/qfn_engine.py is untouched. No feature flag is involved.

### Locks, threads, stdout interleaving

The tool is single-threaded, stdlib-only (argparse, re, sys, datetime), no locks, no threads. N/A.

### Generated file (serve/qfn_engine.py)

Not changed. The generated-file rule is not engaged.

### Tests that really exercise the change

The branch brings in tools/test_soak_report.py (249 lines, 22 test methods), byte-for-byte identical to the source branch `saguaro/q1-rc1-soak-tool` (verified: `git diff saguaro/q1-rc1-soak-tool HEAD -- tools/soak_report.py tools/test_soak_report.py` is empty). The source branch's report (commit a8bf197539) states "22 tests OK, CPU only." The test module exercises the tool's parser (stamp and body, unstamped lines, lines before any stamp, every line kind), the aggregator (deploy and baseline windows, no overlap, event at --since falls in deploy), the percentiles (known values, empty, single), the report (both windows, decode triple, exit code and signal, --baseline-split reading as its own windows, deploy listing recent exits/stalls/faults), and main's exit codes (0 a good run, 2 a missing log, a bad --since, a bad --baseline-split, a non-positive --baseline-hours).

The report (REPORT-rc1-soak-mortar.md:209-210) states "no test module ran: the plan names none, and this branch changed no code (the tool and its 22-test module came in byte-for-byte from saguaro/q1-rc1-soak-tool, where they passed)." This is accurate: the plan names no test module to run, and the branch added new files only (no existing code changed). The tool and tests came from the source branch where 22 tests passed.

### No paths outside the repo, no secrets

The tool code has no hardcoded paths. The test module uses "scratch/does-not-exist.log" (relative, inside the repo) for the missing-log test case. The report mentions `/opt/llm/saguaro` paths, but those are in the report text (documentation), not in the code. No secrets in the diff.

## Summary

The branch is clean: it adds a new tool (byte-for-byte from the source branch, where 22 tests passed), its test module (byte-for-byte), and a thorough, honest report. No existing code changed. The tool is correct (no bugs found in static review). The report is transparent about the box deviation (mangonel vs mortar) and leaves the mortar run to the manager with the exact command. The report's reading answers the plan's categories for mangonel's rc1 window and concludes "nothing worse than 1.3.5 shows in the deploy window." The report's open questions are well-noted.

The only finding is INFO-1: the plan's actual question (is mortar's rc1 worse than 1.3.5?) is unanswered because mortar's log is not on this box. This is a reasonable handling of an environmental constraint. The verdict is MERGE-WITH-NITS to acknowledge the plan deviation, but the deviation is not a code issue — it is forced by the environment.