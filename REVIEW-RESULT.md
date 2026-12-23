# REVIEW-RESULT - int-14v (the 1.4.0-rc1 integration: beta.16 + the gate-tool fixes + the PSS docs note) - round 2, at the fix tip

MERGE

Read-only review of `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (344d46594 - the fix pass's
tip: the six --no-ff merges including branch 5's re-merge at its tip and the sixth branch's merge, the
task-paper drops, the CHANGELOG, the corrected REPORT, FIX-REPORT and the nit-N1 follow-up) against
PLAN-int-14v.md, REPORT-int-14v.md and FIX-REPORT.md. This is the re-review after round 1's FIX-FIRST
(b33c91da7): every FIX-FIRST ground is fixed and verified first-hand, every plan item is done, and the
plan's checks were re-run at this tip. The diff is clean - the remaining items are all pre-existing,
environmental, the standard task-branch state, or the manager's (the GPU runs, the rc1 tag), so the
verdict is MERGE with no nits. Nothing here is a manager action, a missing tool or a scope decision, so
no BLOCKED.md is owed.

## Findings

### FIX-FIRST

None. Round 1's three FIX-FIRST findings, each re-verified at this tip:

1. **The sixth branch `saguaro/q1-contributing-settings` (round 1 finding 1) - FIXED.** Merged --no-ff at
   its tip fb0fad6a5: 1e103aa6f (`git merge-base --is-ancestor saguaro/q1-contributing-settings HEAD`:
   yes), its REPORT paper dropped at 6c39935b2 (the task-paper rule; the branch carries no
   REVIEW-RESULT.md - verified via git ls-tree). The CHANGELOG decision (no bullet - a contributor-facing
   doc rewrite is neither the plan's one named user-visible item nor a gate-tool fix) is disclosed in the
   merge commit, REPORT-int-14v.md section 2 and FIX-REPORT.md; the plan's bullet list stays exactly one
   user-visible bullet + the one internal line, as written.
2. **Branch 5 merged at a stale tip (round 1 finding 2) - FIXED.** Re-merged --no-ff at the branch tip
   359f32ee1: 8711278c5; 7fc505513 is now an ancestor of HEAD (verified). Its three pieces are in HEAD and
   in the code: the timing guard's lock-first read (`GATERUN.clocks_verdict(facts["clocks_lock"], ...)`,
   tools/p3_exit.py:719), the this-run's-file measured dump with GATE_START (tools/p3_exit.py:251-286,
   GATE_START at :286; the old `ls -t | head -1` is gone from the code), and the REFUSE-tail block
   (tools/p3_exit.py:1015-1021). The REVIEW-RESULT.md add/add conflict kept HEAD's integration review (the
   branch's is a task paper and leaves the tree; its substance - nit N1 - is folded per finding 3, its
   observations O1/O2/L1 are recorded in the report's row 5 and sections 5-6). tools/p3_exit.py and
   tools/test_p3_exit.py auto-merged with both behaviours kept - verified in the code (HEAD's arena-na
   FAIL-dependency wording and the host-alias here-check comment, plus the branch's lock-first guard /
   this-run's dump / REFUSE tail). The branch's REPORT paper dropped at 9ec33ee49.
3. **The plan's nit rule for branch 5 (round 1 finding 3) - FIXED.** N1 was the only nit any branch
   carried. The follow-up 03b46ebb7 floors the event-reason CSV form at cards like the -q path does
   (tools/gate/run.py:531-532 - fewer rows than cards cannot vouch for every card: unknown, the live-clock
   fallback decides), pinned at both ends in tools/gate/test_gate_run.py: the unit floor
   (test_clocks_lock_state_reads_the_shapes, :512 - one "Active" row for cards=2 and cards=4 unknown, two
   rows for cards=2 vouch) and the end-to-end (test_the_event_reason_reading_vouches_only_when_active,
   :490 - a lone "Active" row on the 2-card fake config refuses unknown, never "clocks: locked"). PERF-6
   preserved: the floor only ever turns a would-be vouch into unknown, never the reverse. tools.gate.
   test_gate_run re-run here: 83 OK.

### Nits

None. Round 1's report nit (the stale branch-3/5 REVIEW-RESULT claims) was corrected in a99b54f1f and
verified in the corrected report: row 3 now carries the round-2 re-review ed413097c (MERGE, no new nits)
and the FIX-REPORT paper 1ec0c0b8e as task papers, row 5 carries the re-merge and the N1 fix, and the
provenance note matches the branch refs.

### INFO (no action asked)

- I1 (carried) tools/test_repo_tidy is red at this tip solely on the three tracked task papers
  (REPORT-int-14v.md, REVIEW-RESULT.md, FIX-REPORT.md) - the repo's standard task-branch state; they drop
  at the manager's merge (re-run here, log scratch/review-repo-tidy.log).
- I2 The tools suite re-run at this tip (log scratch/review-tools-suite.log): Ran 4436, FAILED
  (failures=4, errors=1, skipped=86). Every failure is outside the diff or environmental: the known base
  pair test_rename_upstream.RealTree x2 (pre-existing - the rename residue it lists touches none of the
  diff's files); test_repo_tidy (I1); `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen`
  (the pre-existing host-state error the fix pass diagnosed - the test reads the machine's real card-hold
  folder, zero diff 712723e10..HEAD across every file in the traceback, the module errors identically run
  alone; the hold folders are outside this worktree and were not touched; the follow-up is the manager's,
  REPORT section 6 Q4); and `test_setup_dash.IdleScreen.test_ready_and_quiet_slows_the_timers_and_lays_out_
  rarely` - NEW against the fix pass's run of the SAME tip (theirs failures=3), a load-induced flake, not
  a regression: it passes run alone at this tip (45 tests, only the Start error above), the same code
  passed in the fix pass's run, the assertion is wall-clock dependent (a 1.6 s pilot pause against the
  quiet-counter's ~1 s idle transition, tools/setup_tui.py:62,209 - DRAIN_S 0.05 vs IDLE_DRAIN_S 0.25,
  the 0.05 != 0.25 it reported is the app simply not having gone quiet in the pause window under the
  suite's load), and the diff touches none of the traceback's files (setup_tui.py, setup.py, saguaro.py,
  test_setup_dash.py). The suite's other "FAIL:" text lines are echoed generated-script output inside
  passing tests, as the report says.
- I3 (carried) The plan's premise "all are tools/docs; no engine change" (PLAN-int-14v.md:3) did not
  hold: p3-exit-arena-na carries one engine line - the serve-setup INFO `kv_host_arena=%d`
  (engines/qfn/src/program/generate.cpp:18370, once at serve setup, inside the pregrow-wiring block) -
  disclosed by the report and verified (round 1's I3; the HIP check compiles engines/qfn 264/264 clean
  with it).
- I4 (carried) The "D-061" citation is loose (no record in the tree; the underlying fact - the arena off
  by default - is verified in layer.cpp's host_arena_on). Left as INFO by the fix pass; nothing asked.
- I5 The CHANGELOG's "Fixed since beta.16" block (CHANGELOG.md:208-216, top of the 1.4.0-beta prerelease
  section's lists) matches the house pattern (676571cc9's "Fixed since beta.7" went in the same place)
  with the plan's exact shape: one user-visible bullet (the PSS/smaps note, GitHub #33) + one internal
  "Release gate tools: ..." line. VERSION has no diff (stays 1.4.0-beta.16, verified).
- I6 No CUDA build: the plan names none (its Checks line names the tools suite, the serve modules
  touched, tools/check_env_ban.py and test_repo_tidy), and the diff's only C++ change (generate.cpp's
  INFO line) compiles clean under the HIP syntax check. The HIP check was run first-hand here and never
  deferred (the table below).

## Verified first-hand (evidence, this review)

- The merge structure: six true --no-ff merges (each has 2 parents) in the plan's order - b06186136
  (docs-pss-stall @24ead632b), 974e1ed94 (p3-exit-arena-na @320f53049), 1f02eaf8c (g4-pin-residency
  @ae0cfea9d), 674ca90ea (gate-host-alias @503817adb), 8711278c5 (gs-clock-under-load @359f32ee1, the
  re-merge after 891870764's b943c5048), 1e103aa6f (contributing-settings @fb0fad6a5). Five of the six
  branch refs are ancestors of HEAD; the g4-pin-residency branch sits beyond the merged ae0cfea9d by two
  task papers only (1ec0c0b8e FIX-REPORT, ed413097c the round-2 review - MERGE, no new nits; verified via
  git show --stat), nothing to fold.
- Both conflicts resolved in favour of both behaviours: 674ca90ea's run_host docstring carries HEAD's
  arena-na FAIL-dependency wording AND the branch's host_is_here here-check comment (tools/p3_exit.py:936-
  944, `ssh = ssh or RG.ssh_run` auto-merged); 8711278c5's p3_exit.py/test_p3_exit.py auto-merge keeps
  both sides (verified in the code, finding 2 above).
- The clock layering (tools/gate/run.py:509-674): the driver's lock reading answers first
  (clocks_lock_state, every shape the plan names plus the event-reason CSV with N1's cards floor), the
  live CSV is the fallback, both silent -> unknown -> the refusal names BOTH readings and the fix
  (:665-669); clocks_verdict layers them with the source named (:620-633); the timing guard uses the same
  verdict (tools/p3_exit.py:719). PERF-6 preserved: unknown still refuses, no fabricated lock, and the
  N1 floor only ever withholds a vouch.
- arena_off's four signals (tools/p3_exit.py:781-822): the engine's report, then the step facts'
  presence, then the config's two arms (env SAGUARO_KV_HOST_ARENA first char "1" / memory_mode
  dedicated - matching layer.cpp:1348-1355's host_arena_on and generate.cpp:3434's dedicated read), then
  the hard rule stands on any missing or erroneous signal; the N/A row carries the reason and
  host_verdict counts N/A as settled (tools/p3_exit.py:884-894). The config-hash probe matches the
  gate's own result naming (tools/gate/run.py:284 sha256-16 vs the dump's hashlib probe,
  tools/p3_exit.py:257-259).
- The tests really exercise the change: the dependency graph is one edge, gs -> everything, pinned in
  both directions (a g1 FAIL leaves the independent checks running, a gs FAIL voids all with the reason);
  arena_off pinned by ArenaNotApplicable incl. the probe run against fake configs; the measured dump
  pinned by MeasuredDump against real bash (stale never rides, this run's does, a refused run dumps
  nothing); the residency pin pinned via the script's real heredocs (tools/test_card_tools.py); the host
  alias pinned with gethostname/subprocess faked. No test changed from answered to refused; the one
  replaced test (FAIL-stops-run) is strictly stronger; the one narrowed assertion ("nvidia-smi" ->
  "--query-gpu=memory.used") is directed with compensating new assertions (the branch review's O1 - no
  re-litigation owed).
- Feature-OFF paths unchanged: with the lock reading silent (the test seam's default (None, "")) the
  live-clock fallback is the unchanged old path; cardrun.test_config's pin_residency defaults OFF so
  every other step's config path is unchanged; host_is_here keeps the tools' name among the aliases and
  falls back to (host,) for unknown hosts, so ssh_run's here-check is the old one for every name but the
  aliases.
- serve/qfn_engine.py: zero diff; no serve/ path in the diff at all (git diff --name-only), so the
  report's "no serve module touched" is verified. No generated file touched.
- No locks or threads introduced (the lock runner is a sequential subprocess with a 30 s timeout,
  tools/gate/run.py:604-617; collect_facts' new read is one more sequential ssh); no nested lock
  acquisition anywhere in the diff; the new prints are flush=True single-process line prints.
- No secrets in the diff (the api_key hits are the test copy dropping the key and a fixture's dummy);
  no new out-of-repo runtime paths (the /opt/... and /tmp/... strings in the diff are test-fixture data
  or the pre-existing /tmp/paul.hold convention).
- Commit hygiene: no Co-Authored-By / Claude-Session / Assisted-by trailers in 712723e10..HEAD (grepped);
  author Ken Sanislo only; named-path commits, never git add -A.

## Checks run here (CPU only, one at a time, sanctioned venv python)

| check | result |
|---|---|
| tools suite `python -m unittest discover -s tools -p 'test_*.py'` | Ran 4436, FAILED (failures=4, errors=1, skipped=86) - every failure explained in I2: the known base pair x2, repo_tidy on the tracked papers, the pre-existing host-state Start error, and one load-flake IdleScreen failure that passes alone at this tip; no failure touches anything the diff changed (log scratch/review-tools-suite.log) |
| serve suite modules touched | NONE - 0 serve/ paths in the diff (verified), so no serve module was run |
| tools/check_env_ban.py | rc 0 - 3139 reads, all in the allowlist (2282 pairs), matching the report (log scratch/review-check-env-ban.log) |
| tools.test_repo_tidy | 1 test, red at tip solely on the three tracked task papers (I1; log scratch/review-repo-tidy.log) |
| HIP syntax check `python tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201 (646/646), compile-only, matching the report's record exactly; never deferred (log scratch/review-hip-syntax-check.log) |
| CUDA build | not run: the plan names none (I6); the diff's only C++ change compiles clean under the HIP check above |
| fix-relevant modules, one at a time | tools.test_p3_exit 89 OK; tools.gate.test_gate_run 83 OK - both matching the fix pass's counts (logs in the suite log's modules; the two re-run here directly) |

## GPU tests left to the manager

None created by this integration (tools/docs + one engine INFO line; the HIP check is compile-only). The
branches' own card-side runs stay with the branches' managers, in REPORT-int-14v.md section 5's order:

1. the G4 residency pin's on-card runs (REPORT-g4-pin-residency, in the branch's history);
2. the gs-clock-under-load clock work: the busy-host gate run on mangonel (a locked card under load - the
   fix's whole point; expected still REFUSE under load on 620.70.06, passing idle), the locked-card
   `nvidia-smi -q -d CLOCK` re-probe after an llm-gpu-clocks lock, the llm-gpu-clocks range's semantics
   (+ SAGUARO_CLOCK_LOCK_CMD wiring if read-only - the manager's production-ops call, the branch review's
   O2), and p3_exit on mangonel (the ssh PATH for the lock fact, --dry-run, the real --only gs refusal
   behaviour); plus the note that a driver reload clears the -lgc lock;
3. p3_exit's arena N/A on a real arena-off engine;
4. the rc1 tag itself (VERSION bump + gate runs on every host) is the manager's, at tag time - and the
   CHANGELOG block's placement under a 1.4.0-rc1 heading is theirs to adjust (REPORT section 6 Q3).

Plus the fix pass's Q4 follow-up (the manager's call, not a branch run): tools/test_setup_dash.py's Start
test isolation flaw - it reads the machine's real card-hold folder, so it errors on any host whose hold
folder carries an expired/ended hold file (I2); point it at a scratch folder via SAGUARO_HOLD_DIR or
clean the host's hold folder.

## Plan conformance

| # | Plan item | Status |
|---|-----------|--------|
| 1 | --no-ff merge saguaro/q1-docs-pss-stall | done - b06186136 (papers dropped 846f6cd65); its review is MERGE with two informational notes, nothing to fix |
| 2 | --no-ff merge saguaro/q1-p3-exit-arena-na | done - 974e1ed94 (paper dropped 001aef5ab); the branch carries no REVIEW-RESULT.md (verified via git ls-tree) |
| 3 | --no-ff merge saguaro/q1-g4-pin-residency | done - 1f02eaf8c (paper dropped 53d90fa25); round-1 nits were folded ON the branch (22590a705, ae0cfea9d); the branch's later commits are task papers only (1ec0c0b8e, ed413097c the round-2 review: MERGE, no new nits - verified), nothing to fold |
| 4 | --no-ff merge saguaro/q1-gate-host-alias | done - 674ca90ea (the run_host docstring conflict resolved keeping both behaviours - verified; paper dropped f9445a7d0); no REVIEW-RESULT.md (verified) |
| 5 | --no-ff merge saguaro/q1-gs-clock-under-load | done - first merge 891870764 (b943c5048), re-merged at the tip 359f32ee1 in 8711278c5 (7fc505513 now in HEAD - is-ancestor verified, its three pieces in the code); paper dropped 9ec33ee49 |
| 6 | --no-ff merge saguaro/q1-contributing-settings | done - 1e103aa6f (fb0fad6a5 tip, is-ancestor verified; the CHANGELOG no-bullet decision disclosed); paper dropped 6c39935b2 |
| 7 | each branch's REVIEW-RESULT.md nits: small ones fixed in a follow-up commit, the rest listed | done - branch 5's N1 was the only nit any branch carried, fixed in 03b46ebb7 (floor + both pins, verified); branch 1's review MERGE with two informational notes; branch 3's round-2 review MERGE, no new nits; branches 2, 4, 6 carry no REVIEW-RESULT.md (verified via git ls-tree); nothing left to list |
| 8 | CHANGELOG 1.4.0 "Fixed since beta.16": one bullet per user-visible item (the PSS/smaps note) + at most one internal "release gate tools: ..." line | done - 9cf7ef517 (I5); the block's rc1 placement is the manager's (Q3) |
| 9 | VERSION stays 1.4.0-beta.16 | done - no VERSION diff (verified) |
| 10 | checks: tools suite, failures vs the base only | done - re-run here (I2): the known base pair + the tracked-papers repo_tidy + the pre-existing host-state error + one load flake; no failure touches the diff |
| 11 | checks: serve suite modules touched | done - none touched (0 serve/ paths in the diff, verified) |
| 12 | checks: tools/check_env_ban.py | done - re-run here rc 0 (3139/2282) |
| 13 | checks: test_repo_tidy | done - red solely on the tracked task papers (I1, the standard task-branch state, papers drop at the merge) |
| 14 | CPU only | done - every run here CPU-only; the HIP check compile-only; no GPU/engine/nvidia-smi |
| 15 | Commit; REPORT-int-14v.md (merges, conflicts, checks, nits left) | done - 8d7a8f8c2, corrected in a99b54f1f (the branch-6 row, the branch-5 re-merge row, the stale branch-3/5 claims, the nit-rule record, the fix-tip checks); the fix pass's account in FIX-REPORT.md (344d46594) |

Rules checked: PERF-6 (spec.lock:136 - the clock check's layered reading still refuses unknown and never
fabricates a lock: both readings silent -> the refusal naming both, tools/gate/run.py:665-669, and N1's
floor only withholds a vouch, pinned by test_gate_run's 83) and PERF-9 (spec.lock:139 - the arena-off
N/A keeps the hard rule whenever the arena is on or any signal is absent or erroneous,
tools/p3_exit.py:781-822's four signals, pinned by ArenaNotApplicable); plans/arch-next/SPEC-saguaro.md
and ref/SPEC-saguaro.md absent from this worktree (verified), ids from spec.lock per house precedent.

REVIEW-RESULT.md the only file written and committed (named-path add -f past the shared info/exclude that
names it, the house pattern); no code/plan/config/test/fixture/generated file edited; no BLOCKED.md (no
FIX-FIRST ground here, round 1's all fixed); no GPU/engine/nvidia-smi/CUDA/HIP test binary (the HIP check
is compile-only); the two /data/llm/toolchains paths appear only as the brief's HIP command's tool
arguments; no path outside the worktree read, listed or written (the card-hold folders the I2 Start error
points at were not touched); scratch/ for every log (review-tools-suite.log, review-check-env-ban.log,
review-repo-tidy.log, review-hip-syntax-check.log, review-p3exit.diff, review-layerpause.diff,
review-test-p3exit.diff); relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents;
no questions asked; no Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the
manager's).