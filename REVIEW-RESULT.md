MERGE-WITH-NITS

Review of `git diff 2b171077577723fbc28b433e56eef9bb8546aaaa..HEAD` (the coder's two commits: 39d33cd482
REVIEW-RESULT.md, e787cf7952 REPORT-review-1311-changelog.md) against PLAN-review-1311-changelog.md and
REPORT-review-1311-changelog.md. This supersedes the coder's REVIEW-RESULT.md (39d33cd482), which is the
deliverable under review and stays in git history. Docs-only job (the plan: "review/doc job, no code"): the
diff touches no code, no test, no generated file, so the brief's correctness / feature-OFF / locks / threads /
stdout / generated-file / test-exercise checks are moot or vacuously met; serve/qfn_engine.py is untouched and
the generator (tools/saguaro/extract_qfn_engine.py) is absent from this tree, so the generator rule is moot and
honoured.

Method: read-only re-verification, first-hand against the tree and git history (git log / show / grep / file
reads). No build, no test run, no GPU - the plan forbids beyond git/grep and names no test module, so none was
run. Every substantive claim in the coder's deliverable was checked, not taken on trust.

## What was re-verified (all sound)

- All nine bullets of the 1.3.11 section (CHANGELOG.md:22-157) are TRUE; each bullet's file:line evidence was
  spot-checked at HEAD and reproduces: (1) gemm.cu:1088-1097 (640/768/8192) + nv_defaults.cpp:75 +
  gemm_f32_parity.cu:72-73 + test_dense_f32_thresholds.py:55-57, old 256/512/4096 confirmed in d24486e27d's
  diff; (2) saguaro.py:2338-2351 / :1855-1863 / :1534-1566 + the six wirings :6148/:9729/:10120/:10690/:13655/
  :14859 + Ling APU :14763/:14856 + the 3072/512 rule :1501-1503; (3) server.py:6462-6494 / :309 / :6601 /
  :6843-6849 + monitor.js:452-468 + monitor.css:156-158; (4) monitor.js:128-139 / :167 / :1311 +
  server.py:10321-10345; (5) qfn_engine.py:2424 / :2803 / :2865-2887 / :2904; (6) grow_wait.hpp:43-52 +
  generate.cpp:18717/:18771/:19025/:19059-19064 + grow_wait_test.cpp + test_grow_or_wait.py; (7) ctx_check.h +
  generate.cpp:5/:12787-12797/:17344-17408 + ctx_check_test.cpp:32-59 + macos.yml:183; (8) window.cpp +
  arena_budget.h (kv_idle_give/kv_take_cap) + generate.cpp:24696/:24750 (BIDLE) + vram_park_pick.hpp +
  arena_budget_test.cpp (+14); (9) qfn_fit.py:541-566 + saguaro.py:11661-11668/:11715/:12491-12500/:12565/
  :11826-11827 + peer_experts.cpp:55 + the 18 PeerTier tests (counted 6+8+4 in the three modules). All 53 cited
  commits are ancestors of HEAD; the 83-commit range count (v1.3.10..2b17107757) reproduces.
- F1 (the one real gap) is real and correctly the only one: the 11 merges in range (9 int-1311a + the peer
  merge + the base move) map nine user-visible changes to nine bullets, and the 226k core fix (5a6ade5747,
  merged 5c252087d0) is the one with no bullet - confirmed by the int-1311a report (742c3ec1aa: "only the 226k
  core was merged (merge 2) ... its bullet lives in the skipped grow branch"). Draft D2 is faithful to
  5a6ade5747 (batch_row_bound, strata/core/batch_rows.hpp, the solo-path-already-bounded claim, the card repro
  left to the manager).
- F2 (name at CHANGELOG.md:76), F3 (heading "(unreleased)" vs VERSION 1.3.11-rc1; serve/test_update.py:112-119
  pins only the numeric part - verified), F4 (ref/ absent, so the speed evidence is not tree-verifiable; the
  figures are in the commit messages - 71a5ac6e76/114e782fc6 carry the M2 Max run incl. 40.2/44.8 and
  1714 s/1811 s), F5 N1 (5e727bf276's NIT is the 319-vs-329 count) and N2 (test_qfn_fit.py is a qfn_fit
  unit-test module, not a setup-test module) all check out. The bullet-9 arithmetic reproduces (+39.5 / +44.1 /
  +41.7 %, 9152+1088 = 10240).
- The rc2 notes are right: sm61-q8rows1-off (6bac3bf328) and root-ckpt-batch (236db76e5e) carry bullets on
  bases that already have the 1.3.11 heading (merge clean); bench-gen-batch has no bullet (498c7bff85 is the
  fix; issue #18 confirmed in its message) and port-spec-pipe (7429299ad6) has one on an old 1.3.10 base;
  stop-save-backlog (84c8a61419) is test-only (+304 test + CMake entry). Drafts D3/D4/D6 are verbatim the
  branches' bullets; D5 is faithful to 498c7bff85.
- No em dashes in the section or the drafts (count 0). No secrets, no out-of-repo paths in either committed
  file. The force-add-past-exclude is real (git check-ignore --no-index: REVIEW-RESULT.md matches the shared
  exclude's line 42). The scratch/rc2_*.txt files exist and are not committed.

## Findings by severity

Nits (non-blocking):

- N1 (REVIEW-RESULT.md:5): the method note attributes a quote to the plan - "(the plan's 'and ./ref/ if
  present' - it is not present)" - but PLAN-review-1311-changelog.md contains no such phrase (it never mentions
  ref/). The substance is right (ref/ is absent, so the ref/*.log and ref/issue-*.md provenance cites are not
  tree-verifiable and are correctly flagged, not failed), but the quote is not the plan's. Drop the attribution
  or quote the plan accurately.

No other findings. No correctness bug (docs only), no feature-OFF path touched, no locks/threads/stdout change,
no generated file touched, no test changed or weakened, nothing answered->refused.

## Plan conformance (PLAN-review-1311-changelog.md; no PLAN-UPDATE or RCA named as binding)

1. Read CHANGELOG.md's 1.3.11 section - done (the deliverable reviews CHANGELOG.md:22-157).
2. For every bullet, find the commits and code, say TRUE/OVERSTATED/WRONG with file:line - done (the nine-row
   table, all TRUE; evidence re-verified here).
3. Flag any user-visible change in v1.3.10..HEAD with NO bullet - done (F1, the 226k core fix; the merge
   structure confirms it is the only one).
4. Flag rc labels, names of people, unmeasured speed claims - done (F3 rc label, F2 name, F4 speed evidence; no
   unmeasured claim - every figure is attributed to a measurement).
5. Note which bullets rc2 will need (the five branches) - done (the rc2 table; all five branches' CHANGELOG
   diffs read from saguaro/q1-<name>).
6. Draft the final section text (plain, measured claims only, no em dashes) - done (C1-C4 corrections + D2-D6
   drafts; no em dashes).
7. Output REVIEW-RESULT.md (verdict + table + draft), no commits to code - done (39d33cd482; the only committed
   files are REVIEW-RESULT.md and the REPORT, no code).
8. Do not build or run tests beyond git/grep - done (no build, no test run; the plan names no test module).

No required item is missing or deferred. No test changed from answered to refused/fails, no weakened assertion.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and tools/review_lint.py absent from the worktree).