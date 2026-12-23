# REVIEW-RESULT - rc2-upgrade-rehearsal (diff 2ed10d94ad..HEAD, through the fix round 86799955d1)

VERDICT: MERGE-WITH-NITS

Read-only review of `git diff 2ed10d94ad200efe6614bde3adb73e8b3a003c23..HEAD` (7 files, +546/-10: saguaro.py's three
fixes cbdb4370cb / 0aa3bd888e / 8cf03ef4ed, two test modules, docs/UPGRADING-1.4.md's way-back sentence 42fe0a74e1,
the REPORT 9bcf47d74c, the prior REVIEW-RESULT bfb93fac61 and this round's fix 2d7e65b679 + FIX-REPORT 86799955d1)
against PLAN-rc2-upgrade-rehearsal.md and REPORT-rc2-upgrade-rehearsal.md. Every load-bearing claim re-verified
first-hand this round; CPU/build only, no GPU test binary, no engine, no nvidia-smi; scratch/ for every log; relative
paths only (the harness's HIP/CUDA toolchain arguments excepted).

## Findings

### FIX-FIRST

None. Every plan item is done with commits (table below); no test changed from answered to refused, no assertion
weakened (the three test additions are purely new cases; the only edit to existing test code is one import line,
tools/test_settings_refusal_start.py:25, adding `sh`). The prior round's single nit (REPORT:175's summary.txt
mislabel) is fixed and verified: REPORT:174-177 now names summary.txt for what it is (the runs-fixAB - 0aa3bd888e -
matrix's digest; the file's own contents show head=0aa3bd888e) and names the final matrix's records next to it.

### Nits (non-blocking)

1. REPORT-rc2-upgrade-rehearsal.md:177 says the scratch install "scratch/up/v1313 - left at the rename commit with
   phase B's leftover asided ... stay for inspection". Not the install's state: the clone sits at v1.3.13
   (`git -C scratch/up/v1313 log --oneline -1` -> 115ebcfaac; reflog HEAD@{0} = "checkout: moving from
   42fe0a74e1... to v1.3.13" - the final matrix's way-back), and `.update-aside-2026-12-23/` is gone - the driver's
   per-case reset runs `git clean -fdx -e .venv` (scratch/up/drive.py:92), and the final matrix re-ran AFTER step 4
   (mtimes: step4-phaseA-final.log 05:18:31, step4-phaseB-final.log 05:19:11, runs/*.json 05:20:03-05:20:45, the
   v1313 dir 05:21:47; the REPORT commit 9bcf47d74c is 05:41:22 - the claim was already wrong when written). The
   rename commit itself is intact in the clone's history (65958628db, parent 42fe0a74e1 - the final tip - plus the
   earlier round's c1585ce278), and every substantive artifact the REPORT points at (the runs/ records, the phase
   logs, summary.txt) is there and verified. A mislabeled resting-state pointer in the artifact list - the same
   class as the nit fixed in 2d7e65b679; a docs-only relabel would close it.

### Observations (no action)

- The reflog recovery (saguaro.py:5193-5196) has one exotic shape where HEAD@{1} is not the start ref: HEAD on a
  branch X, `--ref <local branch B>` with B behind origin/B. The first run's checkout then moves HEAD twice
  (`git checkout B` to B0, then the H2 ff-merge - present in v1.3.13's own checkout_ref, v1.3.13:saguaro.py:4350 -
  to B1), so HEAD@{1} = B0, the intermediate, and a refused update rolls back to B0 instead of X0. Strictly better
  than the pre-fix behavior in that shape (no rollback at all - the checkout stays on the new ref); every shape the
  rehearsal tested (detached HEAD + tag ref) and every common one (already on the target branch: one ff-merge move,
  HEAD@{1} = the start; local B == origin/B: no re-exec, recovery never fires) is correct. The feature-OFF path is
  byte-identical: v1.4.0-rc1 records SAGUARO_UPDATE_FROM (v1.4.0-rc1:saguaro.py:4957, 4971) so the reflog path fires
  only on pre-1.4 bases, and v1.3.13 sets SAGUARO_UPDATE_REEXEC but no FROM (v1.3.13:saguaro.py:4500-4509) - the
  exact split the fix targets.
- `aside_checkout_conflicts` (saguaro.py:4500-4532, call :4563) is never dry, `--update --check` included - per
  checkout_ref's documented contract ("the checkout itself is not a dry run's", saguaro.py:4538-4541) and the
  function's own docstring; observed and left as-is in the prior round, consistent here.
- The keeps-report move (saguaro.py:5342-5348) cannot double-report: the `elif ch.action == "keep"` branch inside
  `if ren:` was removed in the same hunk, and both migrations' `changed()` exclude keeps
  (tools/migrate_renamed_env.py:277-280, tools/migrate_live_config.py:289-292), so a keeps-only config is never
  rewritten and no .bak appears - the final logs show the line exactly once (scratch/up/runs/v1313/unknown-key.update-1.log:
  "1 env key(s) kept, reported: SAGUARO_NO_SUCH_SWITCH=7 (no home yet)"; tail-skip: 2 keeps; the unknown-key record
  holds only the config file, no .bak). The `moved` list rebinding at saguaro.py:5327 shadows the outer bool -
  pre-existing, the outer `moved` is read only at :5205/:5216, both before the loop; no interaction with this diff.
- A renamed env key whose value is not the schema's type is still reported twice on --update (the ren keeps line and
  the live keeps line) - the REPORT's open question 3, pre-existing, disclosed, config untouched; no action.

## Checks re-run first-hand (CPU + build only, no GPU)

- HIP syntax check, the brief's exact command (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, 646/646 clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192,
  tests 75, tools 2) - scratch/review2-hip-check.log; matches the REPORT's 646/646 and the FIX-REPORT's re-run.
  Never deferred. Compile-only; nothing GPU-executed.
- CUDA build as this review's sanity build - fresh dir, no download (the local pinned checkout, not FetchContent):
  `cmake -S . -B scratch/review2-cuda-build -DCMAKE_BUILD_TYPE=Release -DMAYA_ENABLE_CUDA=ON
  -DMAYA_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257 -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc
  -DCMAKE_CUDA_ARCHITECTURES=75` then `cmake --build -j 16`: BUILD_RC=0, 102 targets built, 121 CUDA objects, 0
  errors; 131 warning lines, every one a pre-existing nvcc/GCC diagnostic in GPU/C++ sources (src/mm3, src/kernels,
  src/core/weights.cpp, ...) that this Python-only diff never touches (`git diff --name-only`: no GPU file). Built,
  nothing run - scratch/review2-cuda-configure.log, scratch/review2-cuda-build.log. (The prior round's "0 warnings"
  is their count under their filters; mine stands on its own: rc 0, every warning pre-existing.)
- The plan's test modules, one at a time, with `PYTHONPATH=scratch/pylibs` (the jinja2 gap is real - the system
  python has no jinja2; scratch/pylibs carries 3.1.6): tools.test_update_cli 74 OK, tools.test_settings_refusal_start
  9 OK, tools.test_update_check 10 OK, tools.test_migrate_renamed_env 24 OK, tools.test_migrate_live_config 25 OK
  (skipped=4) - every count the REPORT (REPORT:121-128) and the FIX-REPORT claim, re-run at the post-fix tip.
  (test_settings_refusal_start is the module holding the reflog fix's pinning test; the prior rounds ran it as part
  of the plan's set.)
- The final matrix verified programmatically, all 18 case/base records (scratch/up/runs/): every rc as the table
  claims (settings-conn 1/1/0 on both bases, the other eight 0/0/0); every head right (42fe0a74e1 after update 1 and
  update 2, 115ebcfaac after the way back; settings-conn rolled back - v1313 base at 115ebcfaac, rc1 base at
  9bbb77004f, which is the v1.4.0-rc1 commit - the annotated tag's object b3b927fdcb dereferences to it); the config
  files byte-identical across update 1 / update 2 / way back in all 18 records (the blocked note differs only in its
  time stamp, which is its design).
- The REPORT's case-table spot-checks: env-speed's config after update 1 carries `env: {}` and
  settings.spec_pipe=true / spec_pipe_rows=8 / hc_p40="auto" with one [ok] line each; the "engine not checked (no
  build stamp ...)" line names the folder and the --setup --rebuild command; the unknown-key keeps line as quoted.
- Phase A (scratch/up/step4-phaseA-final.log): five leftovers under the old AND new folder names each moved aside
  with one naming line, kept under .update-aside-2026-12-23/, rc 0. Phase B (scratch/up/step4-phaseB-final.log):
  the collision leftover moved before the checkout ("the ref 65958628db22 tracks it"), the checkout crossed the
  rename (42fe0a74e1 -> 65958628db), rc 0 - the pre-fix log's useless "Aborting" replaced by a kept, named move.
  Both fixes pinned by new tests that fail by construction on the pre-fix code (the keeps test: pre-fix silence;
  the reflog test: pre-fix VERSION stays at the new ref; the collision test: pre-fix checkout aborts).
- The rename ran in the scratch clone only (65958628db "rename_folders on the final tip (rehearsal target)", parent
  42fe0a74e1, in scratch/up/v1313's history); this worktree is untouched by it (include/maya still tracked, git
  status clean - 0 lines).
- The docs' way-back claim (42fe0a74e1, docs/UPGRADING-1.4.md:22-24) re-verified directly in the v1.3.13 tree: no
  settings_schema.py, no `cfg["settings"]` / `cfg.get("settings"` read anywhere in that tree - the only "settings"
  reads are the calibration store's (cal["settings"], res["settings"]) and the dashboard/model-API namespaces, a
  different namespace. The sentence is true.
- No secrets: the only key-shaped strings are the invented test fixtures ("sk-do-not-show-7f3a", asserted absent
  from stdout and the blocked note; "rehearsal-invented-key..."); the diff's markdown carries none. No absolute
  paths outside the worktree in scratch/up/drive.py (grep: no /tmp, /opt/, /data/ matches); the tests' tempfile
  fixtures are the modules' pre-existing pattern. serve/qfn_engine.py and engines/qfn/serve/server.py: zero diff
  (the generated-file rule untouched). No locks, threads or stdout-interleaving surface added: the three fixes are
  sequential code in do_update / checkout_ref, one say/warn line per event.

## GPU work owed to the manager (listed, never run here - the cards serve other work)

The REPORT's five items stand as listed (REPORT:133-147): (1) a real-engine update on a card-holding host from
v1.3.13 and v1.4.0-rc1 with the engines really rebuilding (CUDA and HIP) - the stamp verdict, the clean rebuild and
the failed-build rollback this rehearsal stubbed; (2) the CTX-8 plan check with a real engine answering
`--plan --settings-file <config> --json` for the migrated configs (the verdict branches the fake engines could not
exercise); (3) the renamed tree's build - full CPU + the CUDA build + the HIP syntax check after rename_folders.py
lands on the branch (my sanity CUDA build and HIP check above are of the UN-renamed tree); (4) the mangonel
regression end to end - a QFN build with a stale untracked include/strata/ present; (5) the release VERSION bump
(still 1.4.0-rc1). Plus the push (the manager's; the branch carries the commits through 86799955d1).

## Plan conformance

| # | PLAN item | state |
|---|---|---|
| 1 | Scratch installs under ./scratch/up/: clones at v1.3.13 and v1.4.0-rc1 with a fake .venv/bin, engine builds/restarts stubbed, everything else of `./saguaro.sh --update --ref <q1-rc2 commit>` for real | done - scratch/up/v1313 + scratch/up/rc1 + drive.py exist; the stub is the honest no-build-stamp shape (the update's own "engine not checked" line stands - the phase logs and every case log show it); SAGUARO_SH=1 keeps the fake venv's re-exec artifact out of the logs |
| 2 | The nine config cases, one per case (plain Qwen4; speed switches in env under the 1.3 names; P40 old+new; a settings block with api_key/allow/host; a deleted name; an unknown key; tail skip on; a llama-swap multi-config install; a Mac config) | done - all nine in drive.py's CASES and all nine present in the runs/ records on both bases (18 case/base records, rc/head/config-identity matrix re-verified programmatically here) |
| 3 | Per case: exit code, config after, every printed line checked (true, clear, says what to do), the second --update, the way back; the answer stated for docs/UPGRADING-1.4.md | done - REPORT's case table + "The way back" section; the docs answer committed in 42fe0a74e1 (docs/UPGRADING-1.4.md:22-24), its v1.3.13-never-reads-settings claim re-verified in the v1.3.13 tree this round |
| 4 | Untracked leftovers: rename_folders.py run in the scratch target commit; prove the update passes with stale untracked files in the old AND new folder names, or fix it | done - the rename ran in the scratch clone (65958628db on 42fe0a74e1); phase A's proof passed (five leftovers, old and new names, rc 0, step4-phaseA-final.log); phase B's collision found and FIXED in 8cf03ef4ed (saguaro.py:4467-4497, 4500-4532, call :4563), the rerun rc 0 (step4-phaseB-final.log), pinned by the new UpdateAsidesStaleShadows test |
| 5 | Fix what is wrong (small commits, a test each) | done - cbdb4370cb (keeps reported whatever the config's fate; pinned by test_a_config_whose_only_env_keys_are_kept_is_still_reported), 0aa3bd888e (reflog recovery for a pre-1.4 base's refused update; pinned by the new test_settings_refusal_start case), 8cf03ef4ed (the checkout conflict pass; pinned by the new collision test) - each one fix, one test, one commit |
| 6 | REPORT-rc2-upgrade-rehearsal.md with the case \| result \| fixed-in table | done - 9bcf47d74c, relabeled at 2d7e65b679; the table's every row re-verified against the runs/ records and the phase logs this round; the one inaccurate artifact pointer is the nit above (docs-only relabel would close it) |

Constraints honored throughout: base saguaro/q1-rc2 at 2ed10d94ad, /opt/llm/* untouched, no real config files (the
cases' keys are invented), CPU only - no GPU test binary, no engine, no nvidia-smi, no download (the CUDA build took
ggml from the local pinned toolchain checkout, not FetchContent); serve/qfn_engine.py untouched; everything inside
the worktree with logs under scratch/. The REPORT's "Left for the manager" and "Open questions" sections are
correctly framed (the five items are card/build/release work; the five open questions are disclosed pre-existing
shapes or wording calls, none a plan item). Nothing was pushed (the manager's).

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md both absent from this worktree -
verified by ls and git ls-files; the diff touches no SPEC rule - update mechanics, tests and one docs sentence).

No BLOCKED.md: nothing required of the coder here was a manager action, a missing tool or a scope decision - the
HIP check ran (rc 0, 646/646), the CUDA build ran as this review's sanity build (rc 0), every plan item landed, and
the single nit is a docs relabel. tools/review_lint.py on this file: OK. REVIEW-RESULT.md the only file written and
committed; no code/plan/report/config/test/generated file edited; no GPU test binary run, no engine, no nvidia-smi
load (the HIP check and CUDA build are compile-only); worktree-contained; scratch/ for every log; relative paths
only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no Co-Authored-By/
Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the manager's job).