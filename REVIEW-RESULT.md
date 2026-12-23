# REVIEW-RESULT - rc2-upgrade-rehearsal (diff 2ed10d94ad..HEAD: cbdb4370cb, 0aa3bd888e, 8cf03ef4ed, 42fe0a74e1, 9bcf47d74c)

VERDICT: MERGE-WITH-NITS

Read-only review of `git diff 2ed10d94ad200efe6614bde3adb73e8b3a003c23..HEAD` (5 files, +334/-10: saguaro.py's three
fixes, two test modules, docs/UPGRADING-1.4.md, the REPORT) against PLAN-rc2-upgrade-rehearsal.md and
REPORT-rc2-upgrade-rehearsal.md. Every load-bearing claim re-verified first-hand; CPU/build only, no GPU test binary,
no engine, no nvidia-smi; scratch/ for every log; relative paths only (the harness's HIP/CUDA toolchain arguments
excepted).

## Findings

### FIX-FIRST

None. Every plan item is done with commits (table below); no test changed from answered to refused, no assertion
weakened (the two test additions are purely new cases; the one edited test's neighbors untouched).

### Nits (non-blocking)

1. REPORT-rc2-upgrade-rehearsal.md:175 calls `scratch/up/summary.txt` "the final matrix's per-case digest", but
   summary.txt is the runs-fixAB (0aa3bd888e) matrix's digest - its contents show `head=0aa3bd888e` and it predates
   the `scratch/up/runs/` directory (mtime 04:50 vs 05:21). The final-tip matrix's own records are in `scratch/up/runs/`
   (target 42fe0a74e1, 18 case/base JSON records) and I verified them programmatically: every rc as the report's table
   claims (settings-conn 1/1/0 on both bases, all eight other cases 0/0/0), every config byte-identical between
   update 1, update 2 and the way back, every non-refused checkout at 42fe0a74e1 after update 1 and at 115ebcfaac
   after the way back, the settings-conn checkout at 9bbb77004f (rc1 base) / 115ebcfaac (v1.3.13 base) - i.e. rolled
   back on both. A mislabeled pointer in the report's artifact list; the underlying evidence is all there.

### Observations (no action)

- `aside_checkout_conflicts` (saguaro.py:4500) is never dry and runs inside `checkout_ref` before the checkout
  (saguaro.py:4563), including under `--update --check`. That matches `checkout_ref`'s own documented contract
  ("the checkout itself is not a dry run's: --setup --check --ref has always checked the ref out", saguaro.py:4538-4541)
  and the new docstring says so (saguaro.py:4506-4507); the moved files are kept and named one line each, so a
  `--check` run that previously would have died on git's "would be overwritten" abort now lists the move and proceeds.
- The reflog recovery (saguaro.py:5193-5196) is guarded three ways: only when `SAGUARO_UPDATE_FROM` is absent AND
  `SAGUARO_UPDATE_REEXEC` is set (so a normal 1.4+ run never reaches it - the feature-OFF path is byte-identical),
  `--verify --quiet` so a missing entry is a no-op, and `!= running` so a same-ref checkout entry cannot masquerade
  as a move. `HEAD@{1}` is exactly "the entry before this run's own checkout" as the commit claims. The pre-fix
  defect and the fix are both confirmed in the rehearsal's own records: runs-prefix v1313/settings-conn leaves the
  checkout at 2ed10d94ad (the new ref - the old version unable to start), runs-fixAB and runs leave it at 115ebcfaac.
- The keeps-report move (saguaro.py:5338-5348) cannot double-report: the `elif ch.action == "keep"` branch inside
  `if ren:` was removed in the same hunk, and both migrations' `changed()` exclude keeps (tools/migrate_renamed_env.py:277-280,
  tools/migrate_live_config.py:289-291 - "Keeps ... are reported and change nothing"), so a keeps-only config is
  never rewritten and no .bak appears - which is what the new test pins and what the final-tip logs show
  (scratch/up/runs/v1313/unknown-key.update-1.log: "1 env key(s) kept, reported: SAGUARO_NO_SUCH_SWITCH=7 (no home yet)",
  exactly once; the pre-fix log of the same case is silent - the defect was real). The `moved` list rebinding at
  saguaro.py:5327 shadows the outer bool, but that is pre-existing and the outer `moved` is read only at :5205/:5216,
  both before the loop - no interaction with this diff.
- `_aside_unit(p, tracked_dirs, "")` in the conflict pass (saguaro.py:4529) passes root="" on purpose (the collision
  can sit anywhere in the tree, not just under a build root), so a leftover folder with no tracked file under it goes
  whole - stale_shadows' own rule, kept never deleted. Phase B's log shows it: the whole
  `engines/qfn/include/saguaro_qfn` folder moved aside before the checkout crossed the rename
  (scratch/up/step4-phaseB-final.log), where the pre-fix log showed the useless "could not check out ...: Aborting"
  (scratch/up/step4-phaseB.log:5).
- The coder ran no CUDA build ("the diff touches no GPU code and the plan stubs the engine builds",
  REPORT-rc2-upgrade-rehearsal.md:130-131) - the plan names none, and the diff is Python-only, so the ground holds.
  I ran one anyway as this review's sanity build (below): rc 0.

## Checks re-run first-hand (CPU + build only, no GPU)

- HIP syntax check, the brief's exact command (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, 646/646 clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192,
  tests 75, tools 2) - scratch/review-hip-check.log; matches the report's 646/646. Never deferred.
- CUDA build, fresh dir, nvcc 13.1: `cmake -S . -B scratch/review-cuda-build -DMAYA_ENABLE_CUDA=ON
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75
  -DMAYA_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257` then `cmake --build`: rc 0, 100% of the default targets
  (maya-hy4 last), 0 errors, 0 warnings, 121 CUDA objects compiled (one interrupted first pass resumed cleanly);
  built, nothing run - scratch/review-cuda-configure.log, scratch/review-cuda-build.log, scratch/review-cuda-build2.log.
- The report's five test modules, one at a time, with `PYTHONPATH=scratch/pylibs` (the report's jinja2 gap is real -
  the system python has no jinja2; scratch/pylibs carries it): tools.test_update_cli 74 OK, tools.test_settings_refusal_start
  9 OK, tools.test_update_check 10 OK, tools.test_migrate_renamed_env 24 OK, tools.test_migrate_live_config 25 OK
  (skipped=4) - every count the REPORT claims (REPORT-rc2-upgrade-rehearsal.md:121-128).
- The docs' way-back claim verified in the scratch v1.3.13 clone (scratch/up/v1313, at tag v1.3.13 = 115ebcfaac):
  no settings_schema.py in the tree, no `cfg["settings"]` read in saguaro.py or serve/ - the only "settings" reads
  are the calibration store's (saguaro.py:6194, 6603, 6792, 6992-6998 of that tree), a different namespace. The
  docs/UPGRADING-1.4.md:22-24 sentence (42fe0a74e1) is true.
- Plan step 1's install shapes verified: scratch/up/v1313 and scratch/up/rc1 each carry a fake .venv/bin/python,
  the rc1 clone holds the full history (v1.4.0-rc1 = 9bbb77004f, the settings-conn record's head after update 1 on
  that base), drive.py sets SAGUARO_SH=1 and runs the real `./saguaro.sh --update --ref <commit>`; the engine stub is
  the honest no-build-stamp shape (the update's own "engine not checked" line stands, which the phase logs show).
- Plan step 4 verified end to end: the rename ran in the scratch clone only (65958628db in the phase logs; this
  worktree's include/ still tracks 153 maya files plus its own four saguaro-named files, git status clean - the
  worktree is untouched by it); phase A's five leftovers (old and new folder names) all moved aside with rc 0
  (scratch/up/step4-phaseA-final.log); phase B's collision fixed and pinned (saguaro.py:4500-4532, call at :4563;
  tools/test_update_cli.py's UpdateAsidesStaleShadows.test_an_untracked_file_the_ref_tracks_moves_aside_before_the_checkout
  - ref's file in place, leftover kept byte for byte, one line).
- Fix A pinned by tools/test_settings_refusal_start.py's
  test_a_refused_update_of_a_run_that_recorded_no_ref_still_puts_the_checkout_back (refused rc 1, REEXEC set,
  VERSION back at 1.0.0, "the checkout is back where it was"); fix B pinned by the keeps test in
  tools/test_update_cli.py (2 keeps reported, config byte-identical, no .bak, idempotent across two runs). Both
  pass; both fail-by-construction on the pre-fix code (the pre-fix logs show the silence and the aborted checkout).
- No locks, threads or stdout-interleaving surface added: the three fixes are sequential code in do_update /
  checkout_ref, one say/warn line per event. serve/qfn_engine.py has zero diff and no serve/ path appears in the
  diff (the generated-file rule is untouched). No secrets: the only key-shaped strings are the invented
  "rehearsal-invented-key" / "sk-do-not-show-7f3a" test fixtures, and the refusal test asserts the secret appears in
  neither stdout nor the blocked note. No paths outside the repo at runtime (the toolchain paths appear only as the
  harness's HIP/CUDA build arguments).

## GPU work owed to the manager (listed, never run here - the cards serve other work)

The REPORT's five items stand as listed (REPORT-rc2-upgrade-rehearsal.md:133-147): (1) a real-engine update on a
card-holding host from v1.3.13 and v1.4.0-rc1 with the engines really rebuilding (CUDA and HIP) - the stamp verdict,
the clean rebuild and the failed-build rollback this rehearsal stubbed; (2) the CTX-8 plan check with a real engine
answering `--plan --settings-file <config> --json` for the migrated configs (the verdict branches, which the fake
engines could not exercise); (3) the renamed tree's build - full CPU + the CUDA build + the HIP syntax check after
rename_folders.py lands on the branch (the rehearsal exercised the update mechanics on top of it, not its build; my
sanity CUDA build above is of the UN-renamed tree); (4) the mangonel regression end to end - a QFN build with a
stale untracked include/strata/ present; (5) the release VERSION bump (still 1.4.0-rc1). Plus the push (the
manager's; the branch carries the commits).

## Plan conformance

| # | PLAN item | state |
|---|---|---|
| 1 | Scratch installs under ./scratch/up/: clones at v1.3.13 and v1.4.0-rc1 with a fake .venv/bin, engine builds/restarts stubbed, everything else of `./saguaro.sh --update --ref <q1-rc2 commit>` for real | done - scratch/up/v1313 + scratch/up/rc1 + drive.py (scratch is gitignored by design; the fix commits below are the plan's commits); the stub is the no-build-stamp shape the update's own line answers, verified in the phase logs |
| 2 | The nine config cases, one per case (plain Qwen4; speed switches in env under the 1.3 names; P40 old+new; a settings block with api_key/allow/host; a deleted name; an unknown key; tail skip on; a llama-swap multi-config install; a Mac config) | done - all nine in scratch/up/drive.py's CASES and all nine present in the runs/ records on both bases (18 case/base records, rc matrix verified) |
| 3 | Per case: exit code, config after, every printed line checked (true, clear, says what to do), the second --update, the way back; the answer stated for docs/UPGRADING-1.4.md | done - REPORT's case table + "The way back" section; the docs answer committed in 42fe0a74e1 (docs/UPGRADING-1.4.md:22-24), its v1.3.13-never-reads-settings claim re-verified in the scratch clone |
| 4 | Untracked leftovers: rename_folders.py run in the scratch target commit; prove the update passes with stale untracked files in the old AND new folder names, or fix it | done - the rename ran in the scratch clone (65958628db); phase A's proof passed (five leftovers, rc 0, step4-phaseA-final.log); phase B's collision (a new-name leftover at a path the ref tracks) found and FIXED in 8cf03ef4ed (saguaro.py:4467-4497, 4500-4532, call :4563) with tools/test_update_cli.py pinning it |
| 5 | Fix what is wrong (small commits, a test each) | done - cbdb4370cb (keeps reported whatever the config's fate; pinned by test_a_config_whose_only_env_keys_are_kept_is_still_reported), 0aa3bd888e (reflog recovery for a pre-1.4 base's refused update; pinned by the new test_settings_refusal_start case), 8cf03ef4ed (the checkout conflict pass; pinned by the new UpdateAsidesStaleShadows case) |
| 6 | REPORT-rc2-upgrade-rehearsal.md with the case \| result \| fixed-in table | done - 9bcf47d74c; the table's every row re-verified against the runs/ records and the phase logs, every test count re-run here |

Constraints honored throughout: base saguaro/q1-rc2 at 2ed10d94ad, /opt/llm/* untouched, no real config files (the
cases' keys are invented), CPU only - no GPU test binary, no engine, no nvidia-smi, no download; serve/qfn_engine.py
untouched; everything inside the worktree with logs under scratch/. The REPORT's "Left for the manager" and "Open
questions" sections are correctly framed (the five items are card/build/release work; the five open questions are
disclosed pre-existing shapes or wording calls, none a plan item). Nothing was pushed (the manager's).

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md both absent from this worktree -
verified; the diff touches no SPEC rule - update mechanics, tests and one docs sentence).

No BLOCKED.md: nothing required of the coder here was a manager action, a missing tool or a scope decision - the
HIP check ran (rc 0, 646/646), the CUDA build ran as this review's sanity build (rc 0), and every plan item landed.
tools/review_lint.py on this file: OK. REVIEW-RESULT.md the only file written and committed (named-path add -f past
the shared info/exclude that names it, the house pattern); no code/plan/report/config/test/generated file edited; no
GPU test binary run, no engine, no nvidia-smi load (the HIP check and CUDA build are compile-only); worktree-contained;
scratch/ for every log; relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions
asked; no Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the manager's job).