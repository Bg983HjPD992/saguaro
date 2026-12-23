# FIX-REPORT - review findings of REVIEW-RESULT.md against this branch

Verdict was MERGE-WITH-NITS: no FIX-FIRST findings, one nit, several no-action observations. All work here was CPU/build
only (the HIP syntax check is compile-only): no GPU test binary, no engine, no nvidia-smi, no download; worktree
contained; scratch/ for every log; relative paths only (the harness's toolchain arguments excepted).

## Finding -> what I changed or why not

### FIX-FIRST

None. The review found nothing to fix first; the plan-conformance table in REVIEW-RESULT.md marks all six items done
with commits. Nothing to do.

### Nits

1. **REPORT-rc2-upgrade-rehearsal.md:175 mislabeled `scratch/up/summary.txt` as "the final matrix's per-case digest"**
   - FIXED in 2d7e65b679. The review is right: summary.txt's own contents show `head=0aa3bd888e` (the runs-fixAB
     matrix) and it predates `scratch/up/runs/`. The artifact list now names summary.txt for what it is (the
     runs-fixAB - 0aa3bd888e - matrix's per-case digest) and names the final-tip matrix's actual records next to it
     (`scratch/up/runs/`, 18 case/base JSON). Docs-only change; the underlying evidence the review verified
     programmatically was already all there.

### Observations (no action) - not changed, per the review's own "no action" framing

- The never-dry `aside_checkout_conflicts` under `--check`: left as is - it matches `checkout_ref`'s documented
  contract ("the checkout itself is not a dry run's") and the fix's docstring says so; changing it would be a scope
  decision beyond the review's verdict.
- The reflog recovery, the keeps-report move, the `moved` shadowing, the root="" collision pass, and the absence of a
  CUDA build by the original coder: the review verified all as correct; no change requested, none made.

## Checks re-run after the fix (all first-hand, CPU + compile only)

- HIP syntax check, the brief's exact command (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, 646/646 clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192,
  tests 75, tools 2) - scratch/fix-hip-check.log. Never deferred. Compile only; nothing GPU-executed.
- The plan's five test modules, one at a time, `PYTHONPATH=scratch/pylibs`:
  - tools.test_update_cli: 74 OK
  - tools.test_settings_refusal_start: 9 OK
  - tools.test_update_check: 10 OK
  - tools.test_migrate_renamed_env: 24 OK
  - tools.test_migrate_live_config: 25 OK (skipped=4)
  All pass at the post-fix tip (2d7e65b679). The fix commit is docs-only, so these are confirmation runs, not a
  regression hunt - every count matches what the REPORT and the review claimed.

## GPU work owed to the manager (listed, never run here - the cards serve other work)

Unchanged from the REPORT and the review (REPORT-rc2-upgrade-rehearsal.md:133-147, REVIEW-RESULT.md "GPU work owed"):
1. A real-engine update on a card-holding host from v1.3.13 and v1.4.0-rc1 with the engines really rebuilding
   (CUDA and HIP) - the stamp verdict, the clean rebuild and the failed-build rollback this rehearsal stubbed.
2. The CTX-8 plan check with a real engine answering `--plan --settings-file <config> --json` for the migrated
   configs (the verdict branches, which the fake engines could not exercise).
3. The renamed tree's build - full CPU + the CUDA build + the HIP syntax check after rename_folders.py lands on the
   branch (this rehearsal exercised the update mechanics on top of it, not its build; this run's HIP check is of the
   un-renamed tree).
4. The mangonel regression end to end - a QFN build with a stale untracked include/strata/ present.
5. The release VERSION bump (still 1.4.0-rc1).
6. The push (the manager's; the branch carries the commits, now through 2d7e65b679).

## Commits this run

- 2d7e65b679 - the nit fix (REPORT-rc2-upgrade-rehearsal.md:174-176, artifact list relabeled).

## Rules

No FIX-FIRST findings existed, so nothing was forced; one cheap nit fixed and committed; FIX-REPORT.md committed.
No BLOCKED.md - nothing required here was a missing tool, file, access, model or manager decision: the HIP check ran
(rc 0), every plan-named test module ran and passed, and the single nit was a docs relabel. serve/qfn_engine.py
untouched (no code changed at all - docs only). No GPU test binary run, no engine, no nvidia-smi load; the HIP check
and (as the review's) any builds are compile-only. Worktree-contained; scratch/ for every log; relative paths only;
no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no Co-Authored-By/Claude-Session/
Assisted-by lines; no git add -A; nothing pushed (the manager's job).