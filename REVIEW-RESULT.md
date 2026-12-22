# REVIEW-RESULT - int-14v (the 1.4.0-rc1 integration: beta.16 + the gate-tool fixes + the PSS docs note)

FIX-FIRST

Read-only review of `git diff 712723e10..HEAD` (8d7a8f8c2; 30 commits: the five --no-ff merges, their task-paper
drops, the CHANGELOG, the REPORT) against PLAN-int-14v.md and REPORT-int-14v.md, every load-bearing claim
re-verified first-hand rather than taken on the report's word. The five merges that happened are clean and
well-executed - each a true --no-ff, the one conflict resolved keeping both behaviours, the tests real and
strictly stronger - but the integration is NOT complete against the plan: two of the plan's six branches are
not in HEAD, one of them silently (the report never mentions it), and the report's nit claims for two branches
are stale. The FIX-FIRST grounds are all coder-fixable git operations; nothing here is a manager action, a
missing tool or a scope decision, so no BLOCKED.md is owed.

## Findings

### FIX-FIRST

1. **The plan's sixth branch `saguaro/q1-contributing-settings` is not merged - and REPORT-int-14v.md never
   mentions it.** PLAN-int-14v.md:3-5 names six branches to merge "--no-ff ... in order"; HEAD carries five
   (`git merge-base --is-ancestor saguaro/q1-contributing-settings HEAD`: not an ancestor; the report's merge
   table, REPORT-int-14v.md:10-16, has five rows). The branch has 2 commits over the base: 6e3f823e7
   (CONTRIBUTING.md's "New settings" bullet rewritten - a config/settings.toml key, never a SAGUARO_* env
   variable, GitHub #33) and fb0fad6a5 (its REPORT paper). Both were committed 14:03, before the coder's
   CHANGELOG commit (14:09:01) and the REPORT commit (14:42:14), so this is a skipped plan item, not a branch
   that appeared too late. Fix: merge it --no-ff (drop the task paper per the rule), decide its CHANGELOG
   placement (the plan's "one bullet per user-visible item" parenthetical names only the PSS note; a
   CONTRIBUTING.md rewrite is contributor-facing - the coder's call, disclosed either way), re-run the named
   checks, and correct REPORT-int-14v.md.

2. **`saguaro/q1-gs-clock-under-load` was merged at b943c5048 but the branch has moved on - its code commit
   7fc505513 is not in HEAD.** The merge 891870764 (13:58:11) took the branch's then-tip b943c5048 (gate's
   lock-first clock reading + its tests). The branch since gained 7fc505513 (14:04:45: tools/p3_exit.py
   +74/-18 - the timing guard reads the driver's lock like the gate does, and a check's measured JSON rides
   only from a result file THIS run wrote, a refused run's REFUSE lines staying in its tail - plus
   tools/test_p3_exit.py +152), c963ce4c3 (REPORT paper) and 359f32ee1 (REVIEW-RESULT.md). HEAD still carries
   the old `ls -t | head -1` measured dump (tools/p3_exit.py:247-255) and the live-clock-only timing guard
   (tools/p3_exit.py:691, `GATERUN.clocks_state` alone). Whatever the reason (the branch materialized and
   moved mid-run, as the report's own provenance note discloses), the plan's merge item is not satisfied at
   this tip. Fix: merge the branch again at its tip 359f32ee1 (resolve any tools/p3_exit.py conflict in
   favour of both behaviours, the plan's standing rule), drop the task papers, re-run the named checks. Note
   for the fixer: 7fc505513 carries the one narrowed assertion (test_p3_exit.py's "nvidia-smi" ->
   "--query-gpu=memory.used") that the branch's own review (359f32ee1, observation O1) already judged
   "directed, not weakened" - no re-litigation owed.

3. **The plan's nit rule (PLAN-int-14v.md:5) is not satisfied for branch 5: its REVIEW-RESULT.md exists and
   its nit is neither fixed in a follow-up commit nor listed.** 359f32ee1 (14:37:41 - before the REPORT
   commit at 14:42:14) is gs-clock-under-load's review, verdict MERGE-WITH-NITS, nit N1: the event-reason
   CSV form vouches on all-"Active" without counting rows - no `cards` floor, while the `-q` path floors at
   `len(blocks) < cards` (tools/gate/run.py:527-530 vs :542-543 at HEAD; reachable only via
   SAGUARO_CLOCK_LOCK_CMD set to the CSV query answering fewer rows than cards; the review's suggested fix:
   a floor + a pin, "not blocking"). The plan: "each branch's REVIEW-RESULT.md nits: fix the small ones in a
   follow-up commit, list the rest." N1 is small and outstanding. Fix: fold it with finding 2's merge in a
   follow-up commit, or list it as left.

### Nits

- N1 REPORT-int-14v.md's per-branch nit claims are stale/wrong for branches 3 and 5: :14 says
  g4-pin-residency carries "no REVIEW-RESULT.md" and :16 says gs-clock-under-load carries "no REVIEW-RESULT.md
  and no task paper" - both false at the report's own commit time (ed413097c landed 14:20:07, 359f32ee1
  14:37:41, REPORT 14:42:14). The g4 one is harmless in substance (ed413097c is the round-2 re-review, verdict
  MERGE, "None new" nits; 1ec0c0b8e is FIX-REPORT only - both task papers, nothing to fold, verified via git
  show --stat), but the report must be corrected when the fix lands.

### INFO (no action asked)

- I1 tools/test_repo_tidy is red at this tip solely because REPORT-int-14v.md is tracked (the only tracked
  task file per git ls-files; the test's TASK regex, tools/test_repo_tidy.py:12). The coder's "1 test OK"
  run (scratch/repo_tidy.out, 14:35) predates their 14:42:14 report commit and was accurate then; the tip
  state is the repo's standard task-branch state (precedent: the docs-pss-stall branch's own review, note 1 -
  task papers drop at the manager's merge). The plan's check item is satisfied.
- I2 The tools suite re-run here: Ran 4432, FAILED (failures=3, skipped=86) - the known base pair
  test_rename_upstream.RealTree x2 (pre-existing; the diff touches no rename machinery) + test_repo_tidy
  (I1). The report's "failures=2 ... NONE new" was accurate at its run time (scratch/tools-suite.out, 14:34,
  pre-report-commit). The suite's other "FAIL:" text (scratch/review-tools-suite.out:166) is echoed
  generated-script output inside a passing test, exactly as the report says.
- I3 The plan's premise "all are tools/docs; no engine change" (PLAN-int-14v.md:3) did not hold:
  p3-exit-arena-na carries one engine line - the serve-setup INFO (engines/qfn/src/program/generate.cpp:18372,
  `INFO kv_host_arena=%d` beside pregrow_wired). Disclosed by the report (:62) and verified here: inside
  main()'s `if (o.serve)` block (opened generate.cpp:10827), emitted once at serve setup in the established
  protocol_printf shape; serve folds INFO key=value facts into /metrics (serve/server.py:2019, 2037) so
  p3_exit's signal 1 reads it; the arena really is off by default (engines/qfn/src/core/layer.cpp's
  host_arena_on(): opt-in via SAGUARO_KV_HOST_ARENA=1 or dedicated mode). The line is additive diagnostics;
  the HIP syntax check compiles engines/qfn 264/264 clean with it.
- I4 The code cites "D-061" as the source of "kv_host_arena=0 is 1.4.0's default" (generate.cpp:18368,
  tools/p3_exit.py's ARENA block, tools/test_p3_exit.py) but no D-061 record exists anywhere in the tree
  (grep: only the new code cites it). The underlying fact is verified in layer.cpp, so this is a loose
  citation only.
- I5 The CHANGELOG's "Fixed since beta.16" block (CHANGELOG.md:208-216, top of the 1.4.0-beta prerelease
  section's lists) matches the house pattern (676571cc9's "Fixed since beta.7" went in the same place): one
  user-visible bullet (the PSS/smaps note, GitHub #33) + one internal "Release gate tools: ..." line, exactly
  the plan's shape. VERSION has no diff (stays 1.4.0-beta.16, verified).

## Verified first-hand (evidence, this review)

- The five merges are true --no-ff (each merge commit has 2 parents: b06186136, 974e1ed94, 1f02eaf8c,
  674ca90ea, 891870764). The merge-4 conflict (tools/p3_exit.py's run_host docstring) resolved keeping BOTH
  behaviours: HEAD's arena-na FAIL-dependency wording AND the branch's host_is_here here-check comment
  (tools/p3_exit.py:902-911), the code auto-merged (`ssh = ssh or RG.ssh_run`, :910).
- The p3_exit changes are correct and tested: the dependency graph is one edge, gs -> everything
  (tools/p3_exit.py:658-660, pinned by test_the_dependency_graph_is_gs_and_nothing_else over every host); the
  replaced FAIL-stops-run test is STRICTER, not weaker (test_a_fail_stops_only_the_checks_that_depend_on_it +
  test_a_gs_fail_voids_every_number_below_it cover both directions - a g1 FAIL leaves the independent checks
  running, a gs FAIL voids all with the reason in each detail); arena_off's four signals are conservative -
  no signal, an "error" config, or a non-0/1 report keeps the hard rule (tools/p3_exit.py:747-800, pinned by
  ArenaNotApplicable incl. the probe source run against fake configs under scratch/); the N/A row carries the
  reason and the host verdict counts N/A as settled (host_verdict, tools/p3_exit.py:850-862).
- The gate clock layering (tools/gate/run.py:509-674): lock reading first, live CSV fallback, both silent ->
  unknown -> the refusal naming both readings and the fix (tools/gate/run.py:662-666; PERF-6 preserved:
  unknown still refuses, no fabricated lock); the event-reason "Not Active" vouches for nothing; fewer blocks
  than cards -> unknown; the tests pin the real 620.70.06 shape, the under-load CSV, and the end-to-end
  GS-under-load pass, with the lock seam injected (no test runs nvidia-smi).
- release_gate.py's host_is_here (tools/release_gate.py:2519-2530): one source for the here-check, aliases
  from the host table (paul/paulish), case and dot-part handled, `(host,)` fallback for unknown hosts;
  ssh_run uses it (tools/release_gate.py:2547); pinned by HostAlias with gethostname/subprocess.run faked
  (no ssh, no card touched).
- The G4 pin: cardrun.set_flag/drop_flag/test_config's pin_residency default OFF so every other step's path
  is unchanged (tools/card_tests/cardrun.py:219-310), pause.py's residency-floor NOTE (control != control ->
  NOTE, never the pause's FAIL), layer_pause.sh's park-resume acceptance + C2 probe; the tests run the
  script's REAL heredocs and slot-read block (tools/test_card_tools.py's LayerPauseConfigWriter /
  LayerPauseSlotReadResume), including the 59899-from-RAM shape and the bare-flag edges.
- serve/qfn_engine.py: zero diff (the generated-file rule trivially satisfied); no serve/ path in the diff at
  all (git diff --name-only), so the report's "no serve module touched" is verified.
- No locks or threads introduced (the clock runner is a sequential subprocess with a 30 s timeout,
  tools/gate/run.py:601-614; the new prints are flush=True line prints in one process); no nested lock
  acquisition anywhere in the diff; no stdout-interleaving surface beyond the existing per-line prints.
- Commit hygiene: no Co-Authored-By / Claude-Session / Assisted-by trailers in 712723e10..HEAD (grepped);
  named-path commits, never git add -A; the REPORT force-added past the shared exclude (the house pattern for
  integration reports).
- No secrets in the diff (the api_key hits are the test copy dropping the key and a fixture's dummy "secret"
  asserting the drop); no new out-of-repo paths (/etc/ksmtuned.conf and /proc/<pid>/smaps are the
  troubleshooting doc's content; /tmp/gpu-status and ~/.cache are pre-existing).

## Checks run here (CPU only, one at a time, sanctioned venv python)

| check | result |
|---|---|
| tools suite `python -m unittest discover -s tools -p 'test_*.py'` | Ran 4432, FAILED (failures=3, skipped=86): the known base pair (I2) + test_repo_tidy-on-the-report-itself (I1); no failure touches anything the diff changed (log scratch/review-tools-suite.out) |
| serve suite modules touched | NONE (no serve/ path in the diff - verified) |
| tools/check_env_ban.py | rc 0 - 3139 reads, all in the allowlist (2282 pairs), matching the report (log scratch/review-check-env-ban.out) |
| tools.test_repo_tidy | 1 test, red at tip solely from the tracked REPORT-int-14v.md (I1; log scratch/review-repo-tidy.out) |
| HIP syntax check `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201, compile-only, matching the report's record exactly (log scratch/review-hip-syntax-check.out) |
| CUDA build | not run: the plan names none and the diff carries no CUDA source (the one C++ change compiles clean under the HIP check above); the reachable compile check is the HIP one, run and never deferred |

## GPU tests left to the manager

None created by this integration (tools/docs + one engine INFO line; the HIP check is compile-only). The
branches' own card-side runs stay with the branches' managers, as REPORT-int-14v.md:66-73 lists them: the G4
residency pin's on-card runs, the gs-clock-under-load clock check on a busy mangonel (whose branch-side
review adds the busy-host gate run, the locked-card `-q -d CLOCK` re-probe, the llm-gpu-clocks range
semantics and the p3_exit-on-mangonel runs), and p3_exit's arena N/A on a real arena-off engine. The rc1 tag
itself (VERSION bump + gate runs on every host) is the manager's, at tag time.

## Plan conformance

| # | Plan item | Status |
|---|-----------|--------|
| 1 | --no-ff merge saguaro/q1-docs-pss-stall | done - b06186136 (task papers dropped 846f6cd65) |
| 2 | --no-ff merge saguaro/q1-p3-exit-arena-na | done - 974e1ed94 (paper dropped 001aef5ab) |
| 3 | --no-ff merge saguaro/q1-g4-pin-residency | done - 1f02eaf8c (paper dropped 53d90fa25); the branch's later commits are task papers only (1ec0c0b8e FIX-REPORT, ed413097c the round-2 review: MERGE, "None new" nits - verified via git show --stat), nothing to fold |
| 4 | --no-ff merge saguaro/q1-gate-host-alias | done - 674ca90ea (the run_host docstring conflict resolved keeping both behaviours; paper dropped f9445a7d0) |
| 5 | --no-ff merge saguaro/q1-gs-clock-under-load | MISSING - merged at b943c5048 only (891870764); the branch tip 359f32ee1's code commit 7fc505513 is not in HEAD (finding 2) |
| 6 | --no-ff merge saguaro/q1-contributing-settings | MISSING - not merged, not mentioned in the report (finding 1) |
| 7 | each branch's REVIEW-RESULT.md nits: small ones fixed in a follow-up commit, the rest listed | MISSING for branch 5 - 359f32ee1's nit N1 (tools/gate/run.py:527-530) unfixed and unlisted (finding 3); branch 3's round-2 review carries no nits; branch 1's is MERGE with two informational notes (read - nothing to fix); branches 2 and 4 carry no REVIEW-RESULT.md (verified via git ls-tree) |
| 8 | CHANGELOG 1.4.0 "Fixed since beta.16": one bullet per user-visible item (the PSS/smaps note) + at most one internal "release gate tools: ..." line | done - 9cf7ef517 (I5); revisit the bullet list when finding 1's merge lands |
| 9 | VERSION stays 1.4.0-beta.16 | done - no VERSION diff (verified) |
| 10 | checks: tools suite, failures vs the base only | done - re-run here (I2): the base pair stands, no new failure from the diff |
| 11 | checks: serve suite modules touched | done - none touched (verified) |
| 12 | checks: tools/check_env_ban.py | done - re-run here rc 0 (3139/2282) |
| 13 | checks: test_repo_tidy | done - the coder's run OK pre-report (14:35); red at tip solely from the tracked report (I1, standard task-branch state) |
| 14 | CPU only | done - every run here CPU-only; the HIP check compile-only |
| 15 | Commit; REPORT-int-14v.md (merges, conflicts, checks, nits left) | done with a defect - 8d7a8f8c2 exists and covers the merges/conflicts/checks, but its table omits branch 6 and its branch-3/5 REVIEW-RESULT claims are stale (nit N1); correct it with the fix |

Rules checked: PERF-6 (spec.lock:136 - the clock check's layered reading still refuses unknown and never
fabricates a lock: both readings silent -> the refusal naming both, tools/gate/run.py:662-666, pinned) and
PERF-9 (spec.lock:139 - the arena-off N/A keeps the hard rule whenever the arena is on or any signal is
missing/erroneous, tools/p3_exit.py:747-800's four signals, pinned); plans/arch-next/SPEC-saguaro.md and
ref/SPEC-saguaro.md absent from this worktree (verified), ids from spec.lock per house precedent.

REVIEW-RESULT.md the only file written and committed (named-path add -f past the shared info/exclude:1841
that names it, the house pattern); no code/plan/config/test/generated file edited; no BLOCKED.md (the
FIX-FIRST grounds - the two missing merges and the unfixed nit - are all coder-fixable git operations, not a
manager action, a missing tool or a scope decision); no GPU/engine/nvidia-smi/CUDA/HIP test binary (the HIP
check is compile-only); the two /data/llm/toolchains paths appear only as the brief's HIP command's tool
arguments; no path outside the worktree read, listed or written; scratch/ for every log
(review-tools-suite.out, review-check-env-ban.out, review-repo-tidy.out, review-hip-syntax-check.out);
relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no
Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the manager's).