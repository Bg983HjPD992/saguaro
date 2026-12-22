# REPORT-int-14v - the 1.4.0-rc1 integration: beta.16 + the gate-tool fixes + the PSS docs note

Base: `saguaro/q1-int-14u` at 712723e10 (v1.4.0-beta.16, LOCAL branch). Plan: PLAN-int-14v.md.
All work CPU-only in this worktree; no GPU, no engine, no nvidia-smi, no CUDA/HIP binary run.
Relative paths only; scratch/ for every log; named-path commits, never `git add -A`; no attribution
lines; nothing pushed (the manager's).

## 1. The merges (the plan's order, each --no-ff)

| # | branch | tip merged | merge commit | conflicts | nits |
|---|--------|-----------|--------------|-----------|------|
| 1 | saguaro/q1-docs-pss-stall | 24ead632b | b06186136 | none | review's verdict MERGE, two informational notes only - nothing to fix; its REVIEW-RESULT.md + REPORT dropped from the tree at 846f6cd65 (task-paper rule) |
| 2 | saguaro/q1-p3-exit-arena-na | 320f53049 | 974e1ed94 | none | branch carries no REVIEW-RESULT.md - no nits; REPORT dropped at 001aef5ab |
| 3 | saguaro/q1-g4-pin-residency | ae0cfea9d | 1f02eaf8c | none | no REVIEW-RESULT.md on the branch; the review's nits 2-3 were already folded ON the branch (22590a705 the bare `--expert-profile-save` gets the out folder's path, ae0cfea9d the `--expert-profile-save-every` argument drops with its target) plus the MANAGER NOTE 12-22 park-resume pass (053cac2b5); REPORT dropped at 53d90fa25 |
| 4 | saguaro/q1-gate-host-alias | 503817adb | 674ca90ea | tools/p3_exit.py's run_host docstring - resolved keeping BOTH behaviours: HEAD's arena-na FAIL-dependency wording AND the branch's host_is_here here-check comment (the code itself auto-merged) | no REVIEW-RESULT.md - no nits; REPORT dropped at f9445a7d0 |
| 5 | saguaro/q1-gs-clock-under-load | b943c5048 | 891870764 | none | branch carries no REVIEW-RESULT.md and no task paper - nothing to fold, nothing to drop |

Provenance note on branch 5: when this run started, `saguaro/q1-gs-clock-under-load`'s reflog showed
only "branch: Created from saguaro/q1-int-14u" and the branch sat at the base with zero unique
commits; the single commit b943c5048 (tools/gate/run.py + tools/gate/test_gate_run.py, the clock
check reading the driver's lock first with the live SM clock as the idle fallback) materialized on
the branch during the run (committed 12-22 13:51 from the branch's own worktree). It is merged here
as-is; no review artifact exists for it, so its nits (if any were reviewed) are unknown to this run.

Conflict detail (merge 4): the one conflict was the `run_host` docstring in tools/p3_exit.py - HEAD
carried the arena-na branch's "a FAIL stops ONLY the checks that depend on it" wording, the branch
carried its own older wording plus the comment that `RG.ssh_run`'s here-check reads the host table's
aliases. Resolution keeps HEAD's newer behaviour wording and the branch's comment; the surrounding
code (the dependency graph, `ssh = ssh or RG.ssh_run`) merged clean. Pinned by the branch's own test
with the ssh faked (tools/test_p3_exit.py).

## 2. CHANGELOG + VERSION

- CHANGELOG.md: a "**Fixed since beta.16**" block at the top of the 1.4.0-beta (prerelease)
  section's lists (the house pattern - 676571cc9's "Fixed since beta.7" went in the same place):
  one bullet per user-visible item (the PSS/smaps troubleshooting note, GitHub #33) and the one
  internal line "Release gate tools: ..." for the four gate-tool fixes (commit 9cf7ef517).
- VERSION stays `1.4.0-beta.16` - the rc1 bump is the manager's, at tag time (the plan's word).

## 3. The checks (all CPU-only, one at a time, sanctioned venv python)

| check | command | result |
|-------|---------|--------|
| tools suite | `python -m unittest discover -s tools -p 'test_*.py'` | Ran 4432, FAILED (failures=2, skipped=86) - the 2 failures are exactly the house-recorded known base pair `test_rename_upstream` RealTree x2 (the plan asks for failures vs the base only: NONE new; log scratch/tools-suite.out). The suite's other "FAIL:" text lines are echoed script output inside generated-script tests, not test failures |
| serve suite modules touched | - | NONE: the merged diff touches no serve/ file (`git diff --name-only 712723e10..HEAD` has no serve/ path), so no serve module was run |
| env ban | `python tools/check_env_ban.py` | rc 0 - 3139 reads, all in the allowlist (2282 pairs); log scratch/check_env_ban.out |
| repo tidy | `python -m unittest tools.test_repo_tidy` | 1 test OK (the task papers left the tree at the merges, so the tracked-task-file red is gone); log scratch/repo_tidy.out |
| HIP syntax check | `python tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201; compile-only, no binary built or run; log scratch/hip_syntax_check.out |

Test modules run during the merges themselves (the branches' own, one at a time):
tools.test_p3_exit 85 OK (after the merge-4 conflict resolution), tools.test_release_gate 199 OK,
tools.gate.test_gate_run 83 OK (after merge 5). The tools suite above covers the rest
(tools.test_card_tools, tools/card_tests/test_card_checks.py etc.) at the merged tip.

## 4. What changed (files, vs the base)

14 files, +1476/-114: CHANGELOG.md, docs/TROUBLESHOOTING.md (the PSS/smaps entry, GitHub #33),
engines/qfn/src/program/generate.cpp (the arena INFO line, `kv_host_arena=`, at serve setup -
p3-exit-arena-na's engine half), tools/card_tests/{cardrun.py,layer_pause.sh,pause.py,test_card_checks.py}
(the G4 residency pin), tools/gate/{run.py,test_gate_run.py} (the clock check's driver-lock-first
read), tools/{p3_exit.py,release_gate.py,test_p3_exit.py,test_release_gate.py} (the arena N/A,
the host-alias here-check), tools/test_card_tools.py. No engine behaviour change beyond the one
INFO line; serve/qfn_engine.py untouched (and not touchable - the generator rule); no spec.lock,
no env allowlist movement.

## 5. GPU tests left to the manager

None created by this integration (tools/docs/one INFO line; the HIP syntax check is compile-only).
The branches' own card-side runs stay with the branches' managers: the G4 residency pin's on-card
runs (REPORT-g4-pin-residency, in the branch's history), the gs-clock-under-load clock check on a
busy mangonel (the fix's whole point - a locked card under load), and p3_exit's arena N/A on a
real arena-off engine. The rc1 tag itself (VERSION bump + gate runs on every host) is the
manager's, at tag time.

## 6. Open questions

1. The gs-clock-under-load branch materialized mid-run (section 1) with no review artifact - if a
   review of it exists or is wanted before the rc1 tag, it is owed to that branch's reviewer.
2. The tools suite's known base pair (test_rename_upstream RealTree x2) still fails at this tip -
   unchanged by this integration, listed per the plan's "report only failures vs the base".
3. The CHANGELOG's "Fixed since beta.16" block sits in the prerelease section's list head; when the
   manager cuts rc1 they may want it moved under a 1.4.0-rc1 heading - the plan left the bump to
   them, so the block's final placement is theirs to adjust.

Committed with `git add -f` past the shared info/exclude that names REPORT-int-14v.md (the house
pattern for the integration reports).