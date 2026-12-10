# REVIEW-RESULT-rc1-soak-paul

MERGE

Range reviewed: `git diff 015264caea..HEAD` (two commits: `a1e35a4f4f` the tool, `e43bc40392` the report).
Plan: PLAN-rc1-soak-paul.md. Report: REPORT-rc1-soak-paul.md.

## What the diff is

Three new files, nothing else touched: `tools/soak_report.py` (444 lines), `tools/test_soak_report.py`
(249 lines), `REPORT-rc1-soak-paul.md` (137 lines). No existing file edited; `serve/qfn_engine.py`
untouched (the generated-file rule is not engaged); no locks, no threads, no stdout interleaving (a
single-threaded CLI tool); no feature flag, so "behaviour with the feature OFF" is the whole diff -
additive only.

## Verification carried out

- **Byte-for-byte claim** (REPORT:11): `git diff saguaro/q1-rc1-soak-tool -- tools/soak_report.py
  tools/test_soak_report.py` is empty. Verified.
- **Tests** (REPORT:19-21): ran `tools.test_soak_report` - 22 tests OK, CPU only, no GPU, no engine
  build, no nvidia-smi. The two `main()` cases write temp files via `tempfile.TemporaryDirectory`
  (disclosed at REPORT:21).
- **Mangonel fixture smoke run** (REPORT:22-24): ran the tool over `serve/fixtures/mangonel-p124q-refusals.txt`
  - rc 0, both windows render, the two error answers counted under answers and their engine-error lines
  as faults. Verified.
- **Regexes against the real log shapes** (the report's open question at REPORT:126-130 - whether the tool
  handles the live log's format): checked every pattern in `tools/soak_report.py` against the line the
  repo actually writes:
  - `DONE_RE` vs `serve/server.py:8295` (`[saguaro] done: {n} tokens in {el:.0f} s ({rate:.1f} tok/s)
    ({finish}, cancel={cancel.is_set()})`) - the finish values are plain words (`stop`, `length`, `error`,
    `cancel`, `disconnect`, `tool_calls`; `serve/server.py:7897-8203`), none carries a comma or paren, so
    `([^,()]+)` matches all of them.
  - `PREFILL_SOLO_RE` vs `engines/qfn/src/program/generate.cpp:28044` (`prompt %lld tokens = %lld reused
    + %s read in %.0f ms (%.1f tok/s)`) - `%s` is `read_txt`, `"%lld"` or `"%lld of %lld"`
    (`generate.cpp:28034-28038`), which the `(?: of \d+)?` arm covers.
  - `PREFILL_BATCH_RE` vs `generate.cpp:15413` (`slot %d admitted beside the decoding slots: %lld prompt
    tokens (%lld reused) read in ...`).
  - `BATCH_RE` / `MTP_RE` vs `generate.cpp:18419` / `:18424` (the pipelined batch summary and its MTP line).
  - `EXPERT_RE` vs `generate.cpp:28076`, `REUSE_RE` vs `generate.cpp:12574`.
  - `EXIT_MARKS` / `EXIT_CODE_RE` / `EXIT_SIG_RE` vs `serve/server.py:4472,7550` and
    `serve/qfn_engine.py:484-493,1795` (`killed by signal N (SIG..., ...)`, `exit code N`, `the engine
    stopped unexpectedly (exit code N)`).
  - `STALL_MARK` / `BSTALL_RE` vs `generate.cpp:544` (`batch: stall %.0f ms:`) and the watchdog's
    `no progress` line; the detector's start-up line (`generate.cpp:11883`, `stall detector on:`) is
    correctly not counted (`\d` does not match `d`), and the test at `tools/test_soak_report.py:116-119`
    pins it.
  All shapes match. The report's open question (whether the live log's format is handled) is honest: it
  could not be tested here, and the shapes above are the repo's own.
- **Ancestry claim** (REPORT:124-125): `015264caea` is an ancestor of `saguaro/q1-int-136b` (tip
  `0f8aac4cf1`, "Saguaro 1.3.6-rc1 (prerelease)"). Verified.
- **PLAN uncommitted** (REPORT:15): `PLAN-rc1-soak-paul.md` and `REVIEW-BRIEF.md` are untracked and
  excluded (the house way). Verified.
- **Commit hygiene**: two named-path commits, no `Co-Authored-By` / `Claude-Session` / `Assisted-by`
  lines, only the intended files. Verified.
- **No outside paths, no secrets**: the tool takes a log path argument and opens it read-only; the report
  names `/opt/llm/...` only as the command the manager runs (REPORT:43-48), not as a read by this run.
  The tests' `tempfile` use is internal to the specified test module and disclosed.

## Findings by severity

### INFO-1 - the non-pipelined MTP line is not counted (a coverage note for the manager)

`MTP_RE` (`tools/soak_report.py:103`) requires `saguaro batch (pipelined): MTP proposals accepted ...`,
which is the line that follows the pipelined batch summary (`generate.cpp:18424`). The non-pipelined
batch path also writes an MTP line - `saguaro batch: MTP proposals accepted %lld of %lld (%.1f%%)`
(`generate.cpp:17455`, inside `if batch_mtp:`) - and that variant is not matched, so MTP reads `n/a`
when the box runs non-pipelined batches. The tool's docstring scopes MTP to "the MTP line that follows
it" (the pipelined summary, `tools/soak_report.py:39-40`), so this is disclosed scope, not a bug, and
the report does not claim to count the other variant. Flagged so the manager reading the production
report knows a `n/a` MTP figure may mean "non-pipelined", not "no MTP activity". Whether Paul's box is
pipelined is not determinable from this worktree.

### INFO-2 - the tests write temp files under /tmp (disclosed)

`tools/test_soak_report.py:210,224` use `tempfile.TemporaryDirectory()` for the two `main()` cases.
The report discloses this (REPORT:21: "the only disk reads are the two `main()` cases' temp files").
Running the plan-named test module is permitted; the `tempfile` use is internal to it. Noted for
completeness.

### INFO-3 - the report's open questions are accurate

REPORT:122-137 lists six open questions (which rc1 build Paul runs, the live log's format, the
baseline-length reading, the keyword fault screen, the whole-log read into memory, the decode
percentile's 0-rate filter). Each is accurate against the code: the fault screen is a keyword scan
(`tools/soak_report.py:80,186-188`), the whole log is read with `f.read()` (`:430`), and a 0- or
1-token answer's 0.0 tok/s is left out of the decode percentiles (`:248-251`). No overclaim found.

## Verdict

MERGE. No correctness bugs found: every regex matches the line the repo actually writes, the windows
do not overlap (`tools/soak_report.py:384,394`; pinned by `tools/test_soak_report.py:153-157`), the
exit/signal extraction is correct, the fault scan excludes answer and exit lines to avoid
double-counting (`:184-188`), and the 22 tests pass. The diff is additive (a new tool and its tests),
touches no existing behaviour, no generated file, no locks or threads. The report is accurate and its
open questions are honest. INFO-1 is a coverage note for the manager, not a defect.

## GPU / production tests left to the manager

- The production soak run itself (REPORT:39-50 gives the exact command) and its reading - the deploy
  window against the baseline, "worse than 1.3.5" or not. This run could not read the live log (the run
  rules keep it inside the worktree), and the report is right that the run is the manager's.
- No engine build, no card test, no nvidia-smi is owed by this task - the tool is pure host-side Python
  over a log.