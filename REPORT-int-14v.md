# REPORT-int-14v - the 1.4.0-rc1 integration: beta.16 + the gate-tool fixes + the PSS docs note

Base: `saguaro/q1-int-14u` at 712723e10 (v1.4.0-beta.16, LOCAL branch). Plan: PLAN-int-14v.md.
All work CPU-only in this worktree; no GPU, no engine, no nvidia-smi, no CUDA/HIP binary run.
Relative paths only; scratch/ for every log; named-path commits, never `git add -A`; no attribution
lines; nothing pushed (the manager's).

Corrected by the fix pass over the review (b33c91da7, REVIEW-RESULT.md): branch 5 re-merged at its
tip, branch 6 merged, nit N1 fixed, this report's stale branch-3/5 claims corrected, and the plan's
checks re-run at the fix tip. The finding-by-finding account is FIX-REPORT.md. Passages the fix pass
changed are marked "fix pass".

## 1. The merges (the plan's order, each --no-ff)

| # | branch | tip merged | merge commit | conflicts | nits |
|---|--------|-----------|--------------|-----------|------|
| 1 | saguaro/q1-docs-pss-stall | 24ead632b | b06186136 | none | review's verdict MERGE, two informational notes only - nothing to fix; its REVIEW-RESULT.md + REPORT dropped from the tree at 846f6cd65 (task-paper rule) |
| 2 | saguaro/q1-p3-exit-arena-na | 320f53049 | 974e1ed94 | none | branch carries no REVIEW-RESULT.md - no nits; REPORT dropped at 001aef5ab |
| 3 | saguaro/q1-g4-pin-residency | ae0cfea9d | 1f02eaf8c | none | fix pass corrects this row: the branch DOES carry a REVIEW-RESULT.md - the round-2 re-review ed413097c (landed 14:20, after the merge, before this report's first commit): verdict MERGE, no new nits, nothing to fold; with the FIX-REPORT paper 1ec0c0b8e both are task papers. Round-1's nits 2-3 were already folded ON the branch (22590a705 the bare `--expert-profile-save` gets the out folder's path, ae0cfea9d the `--expert-profile-save-every` argument drops with its target) plus the MANAGER NOTE 12-22 park-resume pass (053cac2b5); REPORT dropped at 53d90fa25 |
| 4 | saguaro/q1-gate-host-alias | 503817adb | 674ca90ea | tools/p3_exit.py's run_host docstring - resolved keeping BOTH behaviours: HEAD's arena-na FAIL-dependency wording AND the branch's host_is_here here-check comment (the code itself auto-merged) | no REVIEW-RESULT.md - no nits; REPORT dropped at f9445a7d0 |
| 5 | saguaro/q1-gs-clock-under-load | fix pass re-merged at 359f32ee1 (the first run merged b943c5048 only - 891870764 - the review's FIX-FIRST 2: the branch's code commit 7fc505513 was not in HEAD) | 8711278c5 (first: 891870764) | fix pass: REVIEW-RESULT.md add/add - kept HEAD's integration review (the branch's is a task paper and leaves the tree); tools/p3_exit.py + tools/test_p3_exit.py auto-merged keeping BOTH behaviours (HEAD's arena-na FAIL-dependency wording and the host-alias here-check, plus the branch's lock-first guard / this-run's-file measured dump / REFUSE tail) | fix pass corrects this row: the branch carries a REVIEW-RESULT.md (359f32ee1, MERGE-WITH-NITS, landed 14:37) and a REPORT paper (c963ce4c3). The review's one nit, N1 - the event-reason CSV form vouching all-"Active" without counting rows (no cards floor) - is FIXED in the follow-up 03b46ebb7 (the floor + the unit and end-to-end pins, tools.gate.test_gate_run 83 OK); the paper dropped at 9ec33ee49. The review's observations O1/O2/L1 are informational (O2's SAGUARO_CLOCK_LOCK_CMD wiring is the manager's production-ops call - section 5) |
| 6 | saguaro/q1-contributing-settings | fb0fad6a5 | 1e103aa6f | none | fix pass merges the branch the first run skipped (the review's FIX-FIRST 1 - the branch's commits landed 14:03, before the run's CHANGELOG 14:09 and REPORT 14:42): CONTRIBUTING.md's "New settings" bullet rewritten (a setting is a config/settings.toml key, never a SAGUARO_* env variable, GitHub #33). No REVIEW-RESULT.md - no nits; the task paper dropped at 6c39935b2; CHANGELOG: no bullet, the decision disclosed in section 2 |

Provenance note on branch 5: when this run started, `saguaro/q1-gs-clock-under-load`'s reflog showed
only "branch: Created from saguaro/q1-int-14u" and the branch sat at the base with zero unique
commits; the single commit b943c5048 (tools/gate/run.py + tools/gate/test_gate_run.py, the clock
check reading the driver's lock first with the live SM clock as the idle fallback) materialized on
the branch during the run (committed 12-22 13:51 from the branch's own worktree) and was merged
as-is at 891870764. Fix pass: the branch then gained 7fc505513 (p3_exit's timing-guard lock-first
read + this-run's-file measured dump + REFUSE tail), its REPORT paper (c963ce4c3) and its review
(359f32ee1), so the plan's merge item is satisfied only at the tip - the fix pass re-merged at
359f32ee1 (8711278c5) and folded the review's nit N1 (03b46ebb7).

Conflict detail (merge 4): the one conflict was the `run_host` docstring in tools/p3_exit.py - HEAD
carried the arena-na branch's "a FAIL stops ONLY the checks that depend on it" wording, the branch
carried its own older wording plus the comment that `RG.ssh_run`'s here-check reads the host table's
aliases. Resolution keeps HEAD's newer behaviour wording and the branch's comment; the surrounding
code (the dependency graph, `ssh = ssh or RG.ssh_run`) merged clean. Pinned by the branch's own test
with the ssh faked (tools/test_p3_exit.py).

The plan's nit rule, fix pass: each branch's REVIEW-RESULT.md nits fixed in a follow-up commit, the
rest listed - branch 5's N1 was the only nit any branch carried and it is fixed (03b46ebb7), nothing
is left. Branch 1's review is MERGE with two informational notes (nothing to fix); branch 3's
round-2 review is MERGE with no new nits (round 1's were folded on the branch); branches 2, 4 and 6
carry no REVIEW-RESULT.md (verified via git ls-tree, per the review's plan-conformance row 7).

## 2. CHANGELOG + VERSION

- CHANGELOG.md: a "**Fixed since beta.16**" block at the top of the 1.4.0-beta (prerelease)
  section's lists (the house pattern - 676571cc9's "Fixed since beta.7" went in the same place):
  one bullet per user-visible item (the PSS/smaps troubleshooting note, GitHub #33) and the one
  internal line "Release gate tools: ..." for the four gate-tool fixes (commit 9cf7ef517).
- VERSION stays `1.4.0-beta.16` - the rc1 bump is the manager's, at tag time (the plan's word).
- Fix pass, branch 6 (CONTRIBUTING.md's settings.toml rewrite): no CHANGELOG bullet - the plan's
  "one bullet per user-visible item" names only the PSS/smaps note, and a contributor-facing doc
  rewrite is neither a user-visible item nor a gate-tool fix. The review left the placement to the
  coder's call; the decision is disclosed here and in FIX-REPORT.md.

## 3. The checks (all CPU-only, one at a time, sanctioned venv python)

Fix pass: re-run at the fix tip (the first run's logs remain - scratch/tools-suite.out,
scratch/check_env_ban.out, scratch/repo_tidy.out, scratch/hip_syntax_check.out - and the review
re-ran everything at b33c91da7, its own table):

| check | command | result |
|-------|---------|--------|
| tools suite | `python -m unittest discover -s tools -p 'test_*.py'` | Ran 4436, FAILED (failures=3, errors=1, skipped=86) - the failures are exactly the house-recorded known base pair `test_rename_upstream` RealTree x2 (pre-existing; no rename machinery in the diff) + `test_repo_tidy` on the tracked task papers (the standard task-branch state, the review's I1); the 1 error is `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen`, a PRE-EXISTING host-state failure, NOT from this integration: the test reads the machine's real card-hold folder (it sets no SAGUARO_HOLD_DIR) and an expired/ended hold file on this host now yields a note that crashes `say()` against the test's SimpleNamespace UI (no `.say`) - zero diff 712723e10..HEAD across every file in the traceback (saguaro.py, setup.py, tools/card_hold.py, tools/test_setup_dash.py, serve/server.py), the module errors identically run alone (45 tests, 1 error), and the review's suite run at b33c91da7 had errors=0, so the host's hold-folder state changed between the two runs; the hold folders are outside this worktree and were not read, listed or touched. The suite's other "FAIL:" text lines are echoed script output inside generated-script tests, not test failures. Log scratch/fix-tools-suite.log |
| serve suite modules touched | - | NONE: the merged diff touches no serve/ file (`git diff --name-only 712723e10..HEAD` has 0 serve/ paths at the fix tip), so no serve module was run |
| env ban | `python tools/check_env_ban.py` | rc 0 - 3139 reads, all in the allowlist (2282 pairs); log scratch/fix-check-env-ban.log |
| repo tidy | `python -m unittest tools.test_repo_tidy` | red at the fix tip solely on the tracked task papers (`REPORT-int-14v.md`, `REVIEW-RESULT.md` - `FIX-REPORT.md` joins them with this pass's companion commit; the standard task-branch state, the papers drop at the manager's merge, the review's I1); log scratch/fix-repo-tidy.log |
| HIP syntax check | `python tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201 (646/646, matching the review's record exactly); compile-only, no binary built or run; log scratch/fix-hip-syntax-check.log |

Test modules run during the fix pass itself (one at a time): tools.test_p3_exit 89 OK (after the
branch-5 re-merge), tools.gate.test_gate_run 83 OK (after the nit N1 fix), tools.test_setup_dash 45
(the 1 host-state error above - diagnosed, not caused by the fix). The tools suite above covers the
rest at the fix tip.

## 4. What changed (files, vs the base)

Fix pass: 17 files, +1976/-134 - 15 product files plus the two task papers this integration's own
reports (REPORT-int-14v.md, REVIEW-RESULT.md, force-added past the shared exclude, the house
pattern): CHANGELOG.md, CONTRIBUTING.md (branch 6's settings.toml rewrite, GitHub #33),
docs/TROUBLESHOOTING.md (the PSS/smaps entry, GitHub #33),
engines/qfn/src/program/generate.cpp (the arena INFO line, `kv_host_arena=`, at serve setup -
p3-exit-arena-na's engine half), tools/card_tests/{cardrun.py,layer_pause.sh,pause.py,test_card_checks.py}
(the G4 residency pin), tools/gate/{run.py,test_gate_run.py} (the clock check's driver-lock-first
read + the nit N1's CSV cards floor), tools/{p3_exit.py,release_gate.py,test_p3_exit.py,test_release_gate.py}
(the arena N/A, the host-alias here-check, and the branch-5 re-merge's timing-guard lock-first read,
this-run's-file measured dump and REFUSE tail), tools/test_card_tools.py. No engine behaviour change
beyond the one INFO line; serve/qfn_engine.py untouched (and not touchable - the generator rule);
no spec.lock, no env allowlist movement.

## 5. GPU tests left to the manager

None created by this integration (tools/docs + one INFO line; the HIP syntax check is compile-only).
The branches' own card-side runs stay with the branches' managers (fix pass: the list now carries
the gs-clock-under-load branch's own review's runs, 359f32ee1, in its order):

1. the G4 residency pin's on-card runs (REPORT-g4-pin-residency, in the branch's history);
2. the gs-clock-under-load clock work: the busy-host gate run on mangonel (the fix's whole point -
   a locked card under load; expected still REFUSE under load on 620.70.06, passing idle), the
   locked-card `nvidia-smi -q -d CLOCK` re-probe after an llm-gpu-clocks lock, the llm-gpu-clocks
   range's semantics (+ SAGUARO_CLOCK_LOCK_CMD wiring if read-only - the manager's production-ops
   call, the branch review's O2), and p3_exit on mangonel (the ssh PATH for the lock fact,
   --dry-run, the real --only gs refusal behaviour); plus the branch report's note that a driver
   reload clears the -lgc lock;
3. p3_exit's arena N/A on a real arena-off engine.

The rc1 tag itself (VERSION bump + gate runs on every host) is the manager's, at tag time.

## 6. Open questions

1. Fix pass, resolved: the gs-clock-under-load branch's review exists (359f32ee1, MERGE-WITH-NITS) -
   merged at the tip with its nit N1 fixed (03b46ebb7); its O2 observation's production-ops decision
   (SAGUARO_CLOCK_LOCK_CMD wiring on mangonel's 620.70.06) is the manager's, section 5.
2. The tools suite's known base pair (test_rename_upstream RealTree x2) still fails at this tip -
   unchanged by this integration, listed per the plan's "report only failures vs the base".
3. The CHANGELOG's "Fixed since beta.16" block sits in the prerelease section's list head; when the
   manager cuts rc1 they may want it moved under a 1.4.0-rc1 heading - the plan left the bump to
   them, so the block's final placement is theirs to adjust.
4. Fix pass: tools/test_setup_dash.py's Start test carries a pre-existing isolation flaw - it reads
   the machine's real card-hold folder, so it errors on any host whose hold folder carries an
   expired/ended hold file (section 3's evidence). Not this integration's (zero diff touches any
   file in the traceback); a follow-up task should point the test at a scratch folder via
   SAGUARO_HOLD_DIR, or the host's hold folder should be cleaned - the manager's call.

Committed with `git add -f` past the shared info/exclude that names REPORT-int-14v.md (the house
pattern for the integration reports); the fix pass's correction is committed the same way.