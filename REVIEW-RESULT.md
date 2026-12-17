# REVIEW-RESULT - int-140b5 (the v1.4.0-beta.4 integration: update-no-stamp + ci-stock-configure onto int-140b4)

Verdict: MERGE-WITH-NITS

Reviewed `git diff b5acf1c121..HEAD` (HEAD `3bddc73df9`; 3 first-parent commits: the two --no-ff merges 8e87cc7451
and 9e3a5f03f4 in the plan's order, then the report 3bddc73df9) read-only against PLAN-int-140b5.md and
REPORT-int-140b5.md. 9 files +937/-23 (8 files +832/-23 excluding the report - the report's own count, consistent).
No correctness bug found; no required plan item missing or deferred. One disclosed deviation (the report's tracking
state, nit N1) and one cosmetic nit; the rest are observations.

## Merge fidelity (re-verified first-hand, not from the report)

- Both merges are real merge commits: 8e87cc7451's parents are b5acf1c121 (int-140b4's tip, the plan's base) and
  f6d1dbb874 (q1-update-no-stamp's tip, `git merge-base --is-ancestor` confirmed); 9e3a5f03f4's parents are
  8e87cc7451 and 47a1f114cc (q1-ci-stock-configure's tip, likewise). 8e87cc7451 is an ancestor of 9e3a5f03f4 -
  the plan's order (update-no-stamp first, ci-stock-configure second) holds.
- Both branches' merge-base with the integration line is 2cb9dc67ec ("Saguaro 1.4.0-beta.3 (prerelease)", int-140b2's
  tip) - the plan's "built on int-140b2" holds.
- Merge 1's branch carries its own review record: FIX-REPORT.md ("every FIX-FIRST finding ... fixed") plus the four
  review-follow-up commits in its history (76197b0843 the stray `}}` + brace pin, 4d9f026c65/2bd912e899/db3499a26a
  the wording/comment/footer nits 3-5). FIX-REPORT.md is dropped from the merged tree per afbbc11d3b's rule
  (verified: not in HEAD's tree). Merge 2's branch has no in-tree review artifact (observation O1 - the plan asserts
  "both passed review"; the manager holds the record).
- The one conflict, CHANGELOG.md: HEAD carries exactly one "### Saguaro 1.4.0-beta.4 (prerelease)" section
  (grep -c = 1) - int-140b4's own (d6172cbaef: intro + the ten 1.3.11-fix bullets) with merge 1's bullet folded in
  as its last bullet, both intents present. The branch's duplicate header/intro is gone. This is exactly the plan's
  condition ("one beta.4 section if int-140b4 has none yet" - int-140b4 has one, so no new section was written).
- Merge 2's auto-merge of tools/release_gate.py verified: both intents side by side - the docstring's two-local-
  pre-checks paragraph and the exit-code line (tools/release_gate.py:129-148), the update step's report check in
  `_update_report_check`/`_update_report_check_win` (:566, :1468) with both steps' tee + exit-code capture
  (:588, :1490), and the stock-configure pre-check wired into `main()` after check_non_linux and before run_host
  (:2275-2287). --dry-run returns at :2241-2263, before both pre-checks - the docstring's claim holds.
- The stray `}}` (76197b0843): the generated win update step's braces balance on HEAD (counted: 10/10) and the
  brace-balance pin is in tools/test_release_gate.py (WinUpdateStep.test_the_update_report_is_the_verdict_too,
  `assertEqual(s.count("{"), s.count("}"))`).
- serve/qfn_engine.py and engines/qfn/serve/server.py: 0-line diff - the generated-file rule is not engaged.
- VERSION stays 1.4.0-beta.4 (neither branch moves it; serve/test_update.py's heading pin unaffected).

## Correctness trace of the saguaro.py change (merge 1's core)

- `engine_file_present` (saguaro.py:4237), `makefiles_leftover` (:4245), `note_makefiles_leftover` (:4254): the
  leftover line fires only when the build folder is empty/missing AND `<tree>-<build-dir>.makefiles-prev` exists
  beside the tree - one line via the existing `say`, no new stdout channel.
- `stamp_clean_rebuild` (saguaro.py:4344): the new `engine_present` parameter is consumed only in the no-build-info
  branch (:4364-4381). Engine missing -> `fail(...)` naming `--setup --rebuild` with the house "Update stopped"
  footer (:4374-4378); `fail` ends in `sys.exit(1)` (setup.py:71-80), so there is no fall-through to
  `refresh_engine`. Engine present -> `return refresh_engine(cfg)`, byte-for-byte the old behaviour.
- `do_update`'s flip (:4802-4806): `verdict == "current" and not old.is_file()` -> "rebuild". `old` comes from
  `aside_if_in_use(exe)` (:4568), which returns a Path unconditionally (p itself on Linux even when the file is
  absent; the moved-aside path on Windows), so `old.is_file()` is a safe, correct test. The flip cannot fire for
  an "unknown" verdict. A fail() inside the engine phase is caught by `except SystemExit: broken = True`
  (:4832-4833), the config lands in `failed`, and do_update returns 1 (:4918-4920) - the run fails, it does not
  print a tidy summary. The rollback restores nothing when there was no engine from before (backup is None,
  stamp_before None - verified the branch at :4839-4870).
- Feature-OFF byte-identity: with the engine present and the stamp matching, the flip's condition is False and the
  path is untouched; with the engine present and no build record, `engine_present=True` (both call sites pass
  `old.is_file()`, :4815-4816 and :4825) takes the old `refresh_engine` answer. The only behaviour changes are the
  feature's own three: missing engine + stamp current -> rebuild; missing engine + no record -> fail; the leftover
  line. Both call sites are in do_update; no other caller of `stamp_clean_rebuild` exists (grep verified).

## Release-gate change (both merges)

- `_update_report_check` (tools/release_gate.py:566): the generated bash keeps the update's own exit code via
  `${PIPESTATUS[0]}` read on the line after the tee pipeline (valid under the step's `set -e` - the pipeline's
  status is tee's, 0), then fails on "0/N configs current" (`: *0/[0-9]+ configs current`, matching saguaro.py:4912's
  footer) or any "not checked" line, or a missing/empty log. The regex was checked against the footer's actual
  format; the "not checked" strings are only printed at saguaro.py:4906/:4916 (the other grep hits are comments/
  docstrings), so no plausible false-positive path.
- `_update_report_check_win` (:1468) applies the same rule in PowerShell; `$LASTEXITCODE` after `Tee-Object` is the
  native command's code (Tee is a cmdlet), so the update's exit is what the step judges. Pinned as text (the win
  host's shell is not bash) plus the brace pin - reasonable for a CPU-only review; the real PowerShell run is on
  the manager's list.
- The stock-configure pre-check in `main()` (:2275-2287) follows check_non_linux's exact pattern (capture, echo,
  refuse with 2). tools/check_stock_configure.py (new, 324 lines): CPU-only by construction - the option list is
  read from saguaro.py's own builders (`compile_engine`/`compile_engine_hip` under a patched `cmake_steps` that
  raises before any build step - signatures verified against saguaro.py:3489/:3818/:3615), only `-B` is repointed
  into `scratch/check-stock-configure/<variant>/`, then `ninja -n` over the default target and every manifest
  target. SKIPs (exit 0): Windows, no llama.cpp checkout, no compiler for a backend. Verified here: the module
  SKIPs on this box (no third_party/llama.cpp) with exit 0, as the report says.

## Tests exercise the change (verified, not taken on trust)

- tools/test_update_cli.py: five new tests drive the real `do_update` on a fake install - missing engine + matching
  stamp builds it (rc 0, engine file written), missing engine + no record exits 1 with nothing compiled, the
  leftover line is said once and only for an empty folder, and a full folder says nothing about a leftover.
- tools/test_build_stamp.py: three new/extended tests call `stamp_clean_rebuild` directly - the SystemExit fail,
  the leftover line, and the present-but-unstamped fallback (the pre-existing test gained one line writing the
  engine file so its premise is explicit; its assertions - `refresh_engine` called once, `compile_engine` never -
  are unchanged: an adaptation to the new behaviour, not a weakening).
- tools/test_release_gate.py: the generated bash check is RUN (bash -c on four synthetic logs: healthy passes,
  mortar shape fails with both messages, partial fails, missing log fails) - the check's logic is exercised, not
  just pinned as text.
- tools/test_check_stock_configure.py: the drift guard compares the check's captured line against a second,
  independent capture of the same builders, plus the shape pins (SAGUARO_QFN=ON, both ggml dirs, the tree's build/
  as -B, Ninja, the builder's cmake first).
- No test changed from answered to refused; no assertion weakened anywhere in the diff (the only pre-existing
  test touched is the build_stamp one above).

## Re-run verification (CPU only, one module at a time, counts matching the report)

| module | report | this review |
|---|---|---|
| tools.test_build_stamp | 28 OK | 28 OK |
| tools.test_update_cli | 63 OK | 63 OK |
| tools.test_check_stock_configure | 4 OK | 4 OK |
| tools.test_release_gate | 157 OK | 157 OK |
| tools/check_stock_configure.py run | SKIP, exit 0 | SKIP, exit 0 |

No GPU built or run; no engine, no nvidia-smi, no CUDA/HIP test binary. The plan names no test modules of its own;
the four above are the modules the merged branches' own commits name (grep over both branch ranges).

## Plan conformance

PLAN-int-140b5.md is prose without numbered items; each requirement it states, as a row:

| # | plan requirement | status |
|---|---|---|
| 1 | Base: int-140b4 | done - b5acf1c121 is merge 1's first parent (8e87cc7451) |
| 2 | Merge update-no-stamp (reviewed, built on int-140b2) | done - 8e87cc7451, second parent f6d1dbb874, merge-base 2cb9dc67ec; review record in the branch history (FIX-REPORT + nit fixes) |
| 3 | Merge ci-stock-configure (reviewed, built on int-140b2) | done - 9e3a5f03f4, second parent 47a1f114cc, merge-base 2cb9dc67ec; in the plan's order, after merge 1 (O1: no in-tree review artifact for this branch - the plan's premise, the manager's record) |
| 4 | Conflicts keep both intents | done - CHANGELOG.md: one beta.4 section, int-140b4's content intact, the branch's bullet folded in (verified byte-level against the branch's own section) |
| 5 | A check failing also on int-140b4 is listed, not fixed | done - nothing to list: no conflict resolution touched a check that failed on int-140b4; every named module green on the final tree |
| 6 | CHANGELOG: one beta.4 section IF int-140b4 has none yet, naming the two | done - condition not met (int-140b4 carries the section, d6172cbaef), no new section written; merge 1's bullet joined it; merge 2's branch touches no CHANGELOG (verified) |
| 7 | REPORT-int-140b5.md | done with disclosed deviation - the file exists and describes the work, but is committed (3bddc73df9) where the plan says "untracked"; force-added past the shared exclude, flagged in the report's open question 1 (N1) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this worktree, as in the int-140b4 and
p25 reviews; the diff changes only --update's CLI path, the release-gate tooling and a new CPU-only pre-check -
SPEC BLD-5 is cited in the touched code's comments but its behaviour is unchanged, and no engine/runtime rule
surface moves).

## Findings by severity

Blocking: none.

N1 (nit, disclosed): REPORT-int-140b5.md is committed where PLAN-int-140b5.md says "untracked". The deviation is
flagged in the report's open question 1 with the drop command offered; it follows the run brief ("until its report
is committed") and the line's precedent - int-140b4's report was committed the same way (afa6803da2) and its review
(170d713a7e) accepted it as done-with-deviation, and the p25-merge review (0db05d5ecf) judged the identical case
N1. A tracking-state deviation touching no code; the manager's call.

N2 (nit, cosmetic): tools/test_release_gate.py:185 - a comment line sits after the `return` inside the nested
`run()` helper of test_a_clean_update_report_passes_and_a_checked_nothing_one_fails, indented as if it guarded
code it does not. Dead comment, no behavioural effect.

O1 (observation): merge 2's branch (q1-ci-stock-configure) carries no in-tree review artifact (no REVIEW-RESULT/
FIX-REPORT commit in its 3-commit range), while the plan asserts "both passed review". Merge 1's branch proves its
review in-history. The plan's parenthetical is the plan author's premise, not a coder deliverable; noted so the
manager can cross-check the record from outside the worktree.

O2 (observation): tools/check_stock_configure.py's docstring says the capture writes nothing into build/ - true of
the capture itself, but `compile_engine` calls `fresh_qfn_build(BUILD / "qfn")` (saguaro.py:3346) before the
capture point, which would delete a real `build/qfn` whose CMakeCache.txt still holds pre-rename STRATA_* options.
That folder cannot re-configure anyway and the stock setup itself drops it on the next build, so the effect is the
setup's own repair arriving one step early; a box with such a cache is repaired by running the check. No action
owed; noted for accuracy.

O3 (observation): the gate's report check fails a hypothetical zero-config beta install ("0/0 configs current"
matches `: *0/[0-9]+ configs current`). Fail-closed, and the gate's beta install is always set up with a model
config, so unreachable in practice; noted only for completeness.

GPU / real-box checks owed to the manager (the report's list, verified plausible - none run here): (1)
check_stock_configure.py for real on a box with a llama.cpp checkout and CUDA 12.x (sm_75/sm_61) and/or ROCm;
(2) the win host's update step under real PowerShell; (3) a real `saguaro.py --update` against an install with an
empty/migrated build folder; (4) the full release gate end to end on the rc.

## Review-run notes

REVIEW-RESULT.md the only file written and committed. The shared exclude (the common git dir's info/exclude) names
both REVIEW-RESULT.md (line 42) and REPORT-int-140b5.md (line 1659) - the report's cite verified - but both files
are already tracked in this worktree (int-140b4's review, and the coder's force-add), so a plain named-path add
works; no force-add was needed here. No code edited; no attribution lines in the range (grep over b5acf1c121..HEAD commit bodies:
0). No GPU, no engine, no nvidia-smi; no path outside the worktree read, listed or written; relative paths only;
no cd, no cd .., no git stash, no git add -A (named-path add); the plan-named test modules run one at a time,
CPU-only; no sub-agents; no questions asked.