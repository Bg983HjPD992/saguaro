# FIX-REPORT - the fix pass over REVIEW-RESULT.md (b33c91da7), int-14v

The review's FIX-FIRST findings and its report nit, fixed; the INFO items noted. Every fix is a
commit on this branch; the finding-by-finding account is below. All work CPU-only in this worktree:
no GPU, no engine, no nvidia-smi, no CUDA/HIP test binary (the HIP syntax check is compile-only).
Relative paths only; scratch/ for every log; named-path commits, never `git add -A`; no attribution
lines; nothing pushed (the manager's); no sub-agents; no BLOCKED.md owed (the review itself found
every FIX-FIRST ground coder-fixable - it was).

## FIX-FIRST findings

### 1. The plan's sixth branch `saguaro/q1-contributing-settings` was not merged - FIXED

- Merged --no-ff at the branch tip fb0fad6a5: merge 1e103aa6f (CONTRIBUTING.md's "New settings"
  bullet rewritten - a setting is a config/settings.toml key, never a SAGUARO_* env variable, GitHub
  #33; no conflict), the task paper REPORT-contributing-settings.md dropped at 6c39935b2 (the
  task-paper rule; the branch carries no REVIEW-RESULT.md, so no nits). `git merge-base
  --is-ancestor saguaro/q1-contributing-settings HEAD` now passes.
- CHANGELOG placement (the review left it to the coder's call, disclosed either way): NO bullet.
  The plan's "one bullet per user-visible item" parenthetical names only the PSS/smaps note, and a
  contributor-facing doc rewrite is neither a user-visible item nor a gate-tool fix (the plan's one
  internal line is for "release gate tools"). Disclosed in REPORT-int-14v.md section 2 and in the
  merge commit.
- REPORT-int-14v.md corrected (a99b54f1f): the merge table's branch-6 row, the nit-rule record, the
  section-2 disclosure.

### 2. `saguaro/q1-gs-clock-under-load` merged at a stale tip (7fc505513 not in HEAD) - FIXED

- Re-merged --no-ff at the branch tip 359f32ee1: merge 8711278c5. The branch's code commit 7fc505513
  (p3_exit's timing guard reads the driver's lock like the gate does; a check's measured JSON rides
  only from a result file THIS run wrote - config hash first, mtime at/after GATE_START; a refused
  run's REFUSE lines stay in its tail) is now in HEAD, with its +152 test lines.
- The one conflict: REVIEW-RESULT.md add/add (the branch's task-paper review vs HEAD's integration
  review) - resolved keeping HEAD's, so the branch's REVIEW-RESULT.md never enters the tree (the
  task-paper rule) and HEAD's review - the one directing this fix pass - is intact (verified: zero
  diff vs b33c91da7's version). The branch review's substance is not lost: its nit N1 is fixed
  (finding 3) and its observations O1/O2/L1 are recorded in REPORT-int-14v.md's corrected row 5 and
  section 5/6. The plan's "both behaviours" rule applied to code: tools/p3_exit.py and
  tools/test_p3_exit.py auto-merged, and both sides were verified in the result - HEAD's arena-na
  FAIL-dependency wording and the host-alias here-check comment in run_host's docstring,
  `ssh = ssh or RG.ssh_run`, the arena N/A logic; the branch's GATE_START-based _measured_dump (the
  old `ls -t | head -1` gone from the code, surviving only as a comment describing what it
  replaced), the lock-first timing_guard (`GATERUN.clocks_verdict(facts["clocks_lock"], ...)`) and
  the REFUSE-tail block. Pinned by tools.test_p3_exit: 89 OK (run one at a time, CPU-only).
- The branch's REPORT paper (c963ce4c3) dropped at 9ec33ee49 (the task-paper rule).
- The review's note honoured: 7fc505513's one narrowed assertion (test_p3_exit.py's "nvidia-smi" ->
  "--query-gpu=memory.used") was already judged "directed, not weakened" by the branch's own review
  (O1) - no re-litigation, nothing touched.
- `git merge-base --is-ancestor saguaro/q1-gs-clock-under-load HEAD` now passes.

### 3. The branch-5 review's nit N1 unfixed and unlisted - FIXED (the review's suggested fix: a floor + a pin)

- Follow-up commit 03b46ebb7: tools/gate/run.py's clocks_lock_state CSV branch now floors at cards
  like the -q path does - `if cards is not None and len(vals) < cards: return None` before the
  all-"Active" vouch (fewer rows than cards cannot vouch for every card: unknown, the live-clock
  fallback decides), and the docstring says so. Before: the CSV form vouched True on all-"Active"
  without counting rows (reachable only via SAGUARO_CLOCK_LOCK_CMD set to the CSV query answering
  fewer rows than cards). PERF-6 preserved: unknown still refuses, nothing fabricated - the floor
  only ever turns a would-be vouch into unknown.
- Pinned in tools/gate/test_gate_run.py (both ends): the unit floor in
  test_clocks_lock_state_reads_the_shapes (one "Active" row for cards=2 and cards=4 -> unknown; two
  rows for cards=2 -> vouch) and the end-to-end in test_the_event_reason_reading_vouches_only_when_active
  (a lone "Active" row on the 2-card fake config falls to the under-load live CSV and refuses
  "cannot be read"/"clocks: unknown", never "clocks: locked" - the assertion that fails without the
  floor). tools.gate.test_gate_run: 83 OK.
- The fix applies consistently where the CSV form is reachable: p3_exit's timing_guard passes
  HOST_CARDS' count into the same clocks_verdict, so a short CSV answer there is unknown -> the
  guard refuses "unreadable" (the conservative direction, PERF-6). No existing test changed meaning
  (the p3_exit clock tests use the -q block shapes, unaffected; the suite confirms).

## The review's nit (Nits section)

### REPORT-int-14v.md's stale branch-3/5 nit claims - FIXED

Corrected in a99b54f1f, marked "fix pass" in the file:
- Row 3 (g4-pin-residency): the original "no REVIEW-RESULT.md on the branch" was false at the
  report's own commit time - the round-2 re-review ed413097c (MERGE, no new nits) and the FIX-REPORT
  paper 1ec0c0b8e are task papers, both verified via git show --stat by this pass; nothing to fold,
  the row now says so. (The branch's tip is paper-only beyond the merged ae0cfea9d; per the review's
  plan-conformance row 3, nothing there needs merging.)
- Row 5 (gs-clock-under-load): the original "no REVIEW-RESULT.md and no task paper" was false -
  359f32ee1 (MERGE-WITH-NITS) and c963ce4c3 exist; the row now carries the review, the N1 fix and
  the paper drop, and the provenance note is updated.
- The plan's nit rule is now satisfied and recorded: N1 was the only nit any branch carried; it is
  fixed, nothing is left listed as outstanding.

## INFO items (no action asked - noted)

- I1 (test_repo_tidy red on the tracked REPORT-int-14v.md): persists as the standard task-branch
  state - at this tip the tracked task papers are REPORT-int-14v.md, REVIEW-RESULT.md and, from this
  pass's last commit, FIX-REPORT.md; they drop at the manager's merge. Restated in the corrected
  report's section 3. Not "fixed" - the red is the papers' presence by design (house pattern).
- I2 (the known base pair test_rename_upstream RealTree x2): unchanged, re-confirmed in the fix
  pass's suite run; listed per the plan's "failures vs the base only".
- I3 (the plan's "no engine change" premise; generate.cpp's one INFO line): disclosed in the report
  already; nothing to do - the HIP check re-run this pass compiles engines/qfn 264/264 clean with it.
- I4 (the D-061 loose citation): left as-is - the review asks nothing (the underlying fact is
  verified in layer.cpp), and re-citing would touch code outside this pass's scope.
- I5 (the CHANGELOG block matches the house pattern): confirmed; no action.

## Checks re-run by this pass (the plan's named ones, one at a time, CPU-only, sanctioned venv python)

| check | result | log |
|---|---|---|
| tools suite `python -m unittest discover -s tools -p 'test_*.py'` | Ran 4436, FAILED (failures=3, errors=1, skipped=86): the known base pair x2 + repo_tidy-on-tracked-papers (I1's state) + 1 error, `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen` - a PRE-EXISTING host-state failure, NOT from this integration: the test reads the machine's real card-hold folder (no SAGUARO_HOLD_DIR seam) and an expired/ended hold file on this host now yields a note that crashes `say()` against the test's SimpleNamespace UI (no `.say`). Evidence: zero diff 712723e10..HEAD across every file in the traceback (saguaro.py, setup.py, tools/card_hold.py, tools/test_setup_dash.py, serve/server.py - `git diff --stat` and `git log` both empty); the module errors identically run ALONE (45 tests, 1 error, scratch/fix-test-setup-dash-alone.log); the review's suite run at b33c91da7 had errors=0, so the host's hold-folder state changed between the two runs. The hold folders are outside this worktree: not read, listed or cleaned by this pass. Fixing the test's isolation is a follow-up for the manager (REPORT-int-14v.md section 6 Q4), not part of this integration - the plan's six branches touch none of these files | scratch/fix-tools-suite.log |
| serve suite modules touched | NONE - 0 serve/ paths in `git diff --name-only 712723e10..HEAD` at the fix tip; serve/qfn_engine.py untouched | - |
| tools/check_env_ban.py | rc 0 - 3139 reads, all in the allowlist (2282 pairs) | scratch/fix-check-env-ban.log |
| tools.test_repo_tidy | red solely on the tracked task papers (REPORT-int-14v.md, REVIEW-RESULT.md; FIX-REPORT.md joins with this commit - the standard state, I1) | scratch/fix-repo-tidy.log |
| HIP syntax check `python tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201 (646/646, matching the review's record exactly); compile-only, nothing built or run. Never deferred | scratch/fix-hip-syntax-check.log |
| fix-pass modules (part of the named suite, run one at a time) | tools.test_p3_exit 89 OK (after the re-merge); tools.gate.test_gate_run 83 OK (after the N1 fix); tools.test_setup_dash 45 (the 1 host-state error above - diagnosed) | scratch/fix-test-p3-exit.log, scratch/fix-test-gate-run.log, scratch/fix-test-setup-dash-alone.log |

No CUDA build: the plan names none and the diff carries no CUDA source (the one C++ change,
generate.cpp's INFO line, compiles clean under the HIP check above) - the review's record, unchanged.

## GPU tests left to the manager (none created by this integration)

The integration itself adds no GPU work (tools/docs + one engine INFO line; the HIP check is
compile-only). The branches' card-side runs stay with the branches' managers - now including the
gs-clock-under-load branch's own review's list (359f32ee1, in its order):

1. the G4 residency pin's on-card runs (REPORT-g4-pin-residency, in the branch's history);
2. the gs-clock-under-load clock work: the busy-host gate run on mangonel (a locked card under load -
   the fix's whole point; expected still REFUSE under load on 620.70.06, passing idle), the
   locked-card `nvidia-smi -q -d CLOCK` re-probe after an llm-gpu-clocks lock, the llm-gpu-clocks
   range's semantics (+ SAGUARO_CLOCK_LOCK_CMD wiring if read-only - the manager's production-ops
   call, the branch review's O2), and p3_exit on mangonel (the ssh PATH for the lock fact,
   --dry-run, the real --only gs refusal behaviour); plus the note that a driver reload clears the
   -lgc lock;
3. p3_exit's arena N/A on a real arena-off engine.
4. The rc1 tag itself (VERSION bump + gate runs on every host) is the manager's, at tag time.

Plus, newly surfaced by this pass (not a branch run): the host's card-hold folder state - if
/run/saguaro or /tmp/saguaro carries an expired/ended hold file, `tools/test_setup_dash.py`'s Start
test errors on this host (section above); cleaning it, or fixing the test's isolation via
SAGUARO_HOLD_DIR, is the manager's call.

## What this pass did NOT change, and why

- CHANGELOG.md: no bullet for branch 6 (the decision above, disclosed) - the plan's bullet list
  stays exactly one user-visible item + the one internal line.
- VERSION: untouched (1.4.0-beta.16; the rc1 bump is the manager's).
- serve/qfn_engine.py and serve/: untouched (the generator rule; 0 serve/ paths in the diff).
- tools/test_setup_dash.py's isolation flaw: diagnosed, not patched - it is pre-existing (zero diff
  touches the file), outside the plan's six branches, and a test-hygiene fix for a follow-up task,
  not an integration change. Patching it here would widen the integration diff beyond the plan.
- The D-061 citations (I4): left - INFO only, no action asked.
- No BLOCKED.md: nothing blocked - every FIX-FIRST ground was a coder-fixable git operation (as the
  review said), every check ran here, and the one new suite error is diagnosed with first-hand
  evidence and a named follow-up owner (the manager), not a blocker for this branch.

## Commits of this pass (oldest first)

| commit | what |
|---|---|
| 8711278c5 | the branch-5 re-merge at 359f32ee1 (the REVIEW-RESULT.md add/add kept HEAD's; p3_exit + tests auto-merged, both behaviours verified) |
| 9ec33ee49 | the branch-5 REPORT paper out (task-paper rule) |
| 03b46ebb7 | nit N1: the event-reason CSV's cards floor + the unit and end-to-end pins |
| 1e103aa6f | the branch-6 merge (CONTRIBUTING.md's settings.toml rewrite; no CHANGELOG bullet, disclosed) |
| 6c39935b2 | the branch-6 REPORT paper out (task-paper rule) |
| a99b54f1f | REPORT-int-14v.md corrected (branch-6 row, branch-5 re-merge row, the stale branch-3/5 claims, the nit-rule record, the fix-tip checks, the GPU list, Q1/Q4) |
| (this commit) | FIX-REPORT.md, force-added past the shared exclude that names it (the house pattern for the integration reports) |