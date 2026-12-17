# REPORT-review-1311-changelog.md

The review-1311-changelog job: check the 1.3.11 CHANGELOG section against the code before the final
release. Review/doc job, no code. Base int-1311b (v1.3.11-rc1, HEAD 2b17107757).

## What changed

No code changed. This is a read-only review (git log / git show / git grep / file reads only, per the
plan's "do not build or run tests beyond git/grep"). Two documentation files were written and committed:

- `REVIEW-RESULT.md` - the plan's deliverable: the verdict, the bullet-by-bullet table (bullet -> commits
  -> code evidence at HEAD -> verdict), the flags, the rc2 notes, and the draft final-section text.
- `REPORT-review-1311-changelog.md` - this report.

The full verdict, table and draft live in `REVIEW-RESULT.md` (committed as 39d33cd482). Summary:

**Verdict: MERGE-WITH-NITS.** All nine bullets of the `### Saguaro 1.3.11 (unreleased)` section
(CHANGELOG.md:22-157) are TRUE against the code at HEAD - every mechanism, file, symbol and test each
bullet names exists and does what the bullet says. The section is sound; it needs the corrections below
before the final.

## What the review found (the flags)

- **F1 - one user-visible change has NO bullet.** The `q1-hip-batch-fault-226k` core fix (5a6ade5747,
  merged 5c252087d0) is in v1.3.10..HEAD with no CHANGELOG bullet. It fixes the mortar 9070 XT (gfx1201,
  ROCm 7.1) fault where a batch window over a 226K-cell slot read a VMM address the session had given back
  ("unspecified launch failure", signal 11, "the card was dead to any HIP program until a reboot"). The
  int-1311a report (742c3ec1aa) confirms merge 2 took the core only and no bullet was extracted. rc2/final
  needs a bullet for it; draft D2 is in REVIEW-RESULT.md.
- **F2 - a person's name in the section.** "(Ken 12-16)" at CHANGELOG.md:76 (bullet 4). Remove or rephrase.
- **F3 - the rc label is stale.** The heading says "(unreleased)" (CHANGELOG.md:22) but VERSION is
  `1.3.11-rc1` (the rc1 commit 2b17107757 set VERSION and left the heading). `serve/test_update.py:112-119`
  pins only the numeric part, so the test passes either way; the label is a release-owner decision.
- **F4 - speed claims are measured but the evidence is not in the tree.** Bullets 1, 8 and 9 cite real
  measurements (the reporter's 2x P40 table for issue #16; the coder's M2 Max 32 GB run; Paul's P40 + GTX
  1080 box), but their sources (`ref/issue-16-thresholds.md`, the commit-message figures, `ref/paul-*.log`)
  are not in this tree (`ref/` is absent), so a reviewer cannot re-verify them here. The arithmetic in
  bullet 9 checks out (768->1071 = +39.5 %, 752->1084 = +44.1 %, 719->1019 = +41.7 %; 9152+1088 = 10240).
- **F5 - two small factual nits.** Bullet 5's "319 identical retries" (the wait-forever review 5e727bf276
  NIT-1 found the ref log carries 329); bullet 9's "the three setup-test modules' PeerTier classes" (one of
  the three, `tools/test_qfn_fit.py`, is a qfn_fit unit-test module, not a setup-test module).

No unmeasured speed claims: every figure in the section is attributed to a measurement. No em dashes in
the section (verified, count 0).

## Files

- `REVIEW-RESULT.md` (new, committed 39d33cd482) - verdict + table + flags + rc2 notes + draft.
- `REPORT-review-1311-changelog.md` (new, this file).
- `scratch/rc2_sm61.txt`, `scratch/rc2_rootckpt.txt`, `scratch/rc2_specpipe.txt` - the three rc2 branches'
  drafted CHANGELOG bullets, extracted for the draft (scratch only, not committed).

No code file was edited. `serve/qfn_engine.py` was not touched (read-only; the generator rule is moot -
the generator is absent from this tree).

## Tests run and their results

None. The plan restricts this job to git/grep ("do not build or run tests beyond git/grep"), so no test
module was run, nothing was built, and no GPU was touched (no CUDA/HIP test binary, no engine, no
nvidia-smi). The review is read-only: every claim was checked against the tree and git history, not by
execution. The CPU/GPU test suites named in the bullets (grow_wait_test, ctx_check_test, arena_budget_test,
batch_rows_test, the PeerTier classes, the setup-test modules) were confirmed to EXIST and to carry the
arithmetic the bullets describe, but were not run here.

## The nine bullets (verdicts)

All nine TRUE. The table with file:line evidence is in REVIEW-RESULT.md. In brief:

1. P40 dense FP32 min T per Qwen4 shape - `engines/qfn/src/prefill/gemm.cu:1088-1097` (640/768/8192).
2. Single-card HIP setup re-run - `saguaro.py:2338-2351`, `:1855-1863`, `:1534-1566`.
3. Monitor context bar's red unbacked tail - `serve/server.py:6462-6494`, `serve/web/monitor.js:452-468`.
4. Red Monitor notice + /health over_allocated - `serve/web/monitor.js:128-139`, `serve/server.py:10321-10345`.
5. Wait-forever refusal bound - `serve/qfn_engine.py:2424`, `:2803`, `:2865-2887`, `:2904`.
6. A running answer is never ended for memory - `engines/qfn/include/strata/program/grow_wait.hpp:43-52`,
   `engines/qfn/src/program/generate.cpp:18717`/`:18771`/`:19025`.
7. Metal load-time context check - `engines/qfn/metal/src/engine/ctx_check.h`, `generate.cpp:12787-12797`.
8. Metal idle K/V gives way + parked slot capture - `71a5ac6e76`/`114e782fc6` (window.cpp, arena_budget.h).
9. Two mismatched NVIDIA cards run --peer-device - `tools/qfn_fit.py:541-566`, `saguaro.py:11661-11678`/`:12491-12510`.

## rc2 (the five queued branches)

- `saguaro/q1-sm61-q8rows1-off` - has a drafted bullet (6bac3bf328); base already has the 1.3.11 heading.
- `saguaro/q1-root-ckpt-batch` - has a drafted bullet (236db76e5e); base already has the 1.3.11 heading.
- `saguaro/q1-bench-gen-batch` - NO bullet on the branch (fixes issue #18, `--bench` stops on QFN); needs a
  new bullet (draft D5); old base (`1.3.10-rc4`), so re-insert under HEAD's section at merge.
- `saguaro/q1-port-spec-pipe` - has a drafted bullet (7429299ad6, issue #17, SAGUARO_SPEC_PIPE); old base
  (`1.3.10 (unreleased)`), re-insert under HEAD's section; keep its "a lead, not a claim" disclosure.
- `saguaro/q1-stop-save-backlog` - test-only (stop_save_backlog_test.cpp), no user-visible change, no bullet.

## Open questions (for the release owner)

1. F1: confirm the 226k core fix gets a bullet (D2) in rc2/final.
2. F3: set the heading's rc/final label to match VERSION (`1.3.11-rc1` today).
3. F4: whether the ref logs are retained with the release; if not, soften bullets 1/8/9's exact percentages.
4. N1: the "319" vs "329" retry count - correct to 329 (the review's count) or drop the exact figure.
5. The old-base rc2 branches' bullets must be re-inserted under HEAD's `### Saguaro 1.3.11` section at merge.

## Rules checked

- No GPU touched (no CUDA/HIP test binary, no engine, no nvidia-smi load); nothing built, no test run
  (the plan restricts the job to git/grep).
- Stayed inside the worktree: relative paths only; no path outside it read, listed or written; temp files
  under `scratch/`.
- No sub-agents; no questions asked (unattended); decided and carried on through every step.
- No `cd`, no `git stash`, no `pkill -f`/`pgrep -f`; `git add` by named path (force-added past the shared
  info/exclude that names REVIEW-RESULT.md and REPORT-*.md, the house way), never `git add -A`.
- No Co-Authored-By / Claude-Session / Assisted-by lines.
- `serve/qfn_engine.py` not edited (read-only; the generator rule is moot here).