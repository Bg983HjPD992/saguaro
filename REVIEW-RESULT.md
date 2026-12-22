# REVIEW-RESULT - gs-clock-under-load

VERDICT: MERGE-WITH-NITS

Read-only review of `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (3 commits: b943c5048 the gate's
clock reading + its tests, 7fc505513 p3_exit's guard + the measured dump + its tests, c963ce4c3 the report;
5 files +712/-42) against PLAN-gs-clock-under-load.md and REPORT-gs-clock-under-load.md. Every checkable claim
re-verified first-hand, not taken on the report's word.

## What I verified first-hand (CPU only, this worktree)

* **The four plan-named test modules, one at a time, with the sanctioned venv python** - counts match the
  report's exactly: `tools/gate/test_gate_run.py` **83 OK** (11.0 s), `tools/gate/test_gate_fold.py` **43 OK**
  (2.3 s), `tools/test_gate_plan_precheck.py` **13 OK** (0.6 s), `python -m unittest tools.test_p3_exit`
  **73 OK** (10.2 s). Logs under scratch/ (gitignored): review-test-gate-run.log, review-test-gate-fold.log,
  review-test-gate-plan-precheck.log, review-test-p3-exit.log. No card touched - the tests inject the lock seam
  (test_gate_run.py:167 patches `clocks_lock_runner`; the MeasuredDump class runs the dump's bash against a
  fake install under scratch/, test_p3_exit.py:426-489) and the house rule holds: no test ever runs nvidia-smi.
* **The HIP syntax check, as the task names it (never deferred)**: `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -
  **compiles clean for gfx1201, rc 0**, every count matching the report's (app 2/2, engines/qfn 264/264,
  ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2); log under
  scratch/review-hip-check.log. Compile-only, nothing executed. The plan names no CUDA build (the diff is
  Python-only in tools/ - no GPU source changed), so there is no CUDA build step to run; the HIP check above is
  the reachable one and I ran it.
* **The lock-reading layering, traced through the code**: `clocks_lock_state` (tools/gate/run.py:509-550)
  parses every shape the plan names - "Locked Clocks"/"Locked Clocks Target" Graphics at the pin vouches, off
  the pin contradicts (False), "Applications Clocks" Graphics (the -ac setting), "Clocks Event Reasons"
  "Applications Clocks Setting : Active" vouches, a "Clock Policy" line saying locked vouches / unlocked
  contradicts, deprecated / N/A / Not Active vouch for nothing, fewer blocks than cards or a silent block is
  unknown (run.py:542-549); the event-reason CSV form reads too (run.py:527-530). `clocks_verdict` (run.py:617-630)
  lets the lock answer first and the live CSV only when the lock says nothing; `clocks_refusal` (run.py:633-674)
  uses them with the `lock_run` seam, the notes unchanged ("clocks: locked"/"unlocked"/"unknown"), the unknown
  refusal now naming both readings and the fix. `timing_guard` decides with the same layered verdict
  (tools/p3_exit.py:643-644) and `collect_facts` rides the read-only `nvidia-smi -q -d CLOCK` along for the
  multi-card NVIDIA hosts only (p3_exit.py:679; mortar's AMD skip and Paul's single-card skip untouched, pinned
  at test_p3_exit.py:570-576).
* **The this-run's-file-only measured dump**: `_gate_script` sets `GATE_START=$(date +%s)` before the gate runs
  (p3_exit.py:241); `_measured_dump` (p3_exit.py:206-231) takes the run's own config hash's file - sha256 of
  $CFG first 16 hex, which matches the gate's own result naming `gate-<GATE>-<host>-<sha256-16>.json`
  (run.py:282-284, 900, 936; $CFG is the same file passed to run.py at p3_exit.py:249) - when it is fresh
  (mtime >= GATE_START, GNU `stat -c %Y` with BSD `stat -f %m` after `||`), else any matching file with a fresh
  mtime, else nothing; the old `ls -t | head -1` is gone (pinned at test_p3_exit.py:483-489). The MeasuredDump
  tests exercise the real bash against a fake install: a 1-hour-old stale file never rides, this run's hash file
  does, a fresh other-config file rides by mtime, a refused run (nothing written) dumps nothing
  (test_p3_exit.py:455-481). `run_host`'s FAIL row keeps every REFUSE line in the tail (p3_exit.py:855-862) -
  with no REFUSE lines the tail is byte-identical to before (last 6 lines), and the pinned refused-run test
  (test_p3_exit.py:908-926) shows the REFUSE lines riding with no measured.
* **Behaviour with the feature OFF**: there is no switch; the equivalent - when the lock reading says nothing
  (mangonel's driver today) - the live-clock fallback runs exactly the old `clocks_state` path and the note
  strings, the GS verdict line and the result JSON read as before (the pre-existing clock tests pass unchanged
  through the patched seam, test_gate_run.py:163-168). The two intended text changes are the unknown refusal
  (names both readings now) and the FAIL tail (REFUSE lines kept; byte-identical without them).
* **Hygiene**: serve/qfn_engine.py and everything under serve/, engines/, src/ untouched (the diff is the 5
  named files); no new locks, no threads, no stdout-interleaving surface (the tail assembly is sequential
  string work in one process); no paths outside the repo introduced (GATE_OUT's ~/.cache and STATUS_FILE's
  /tmp/gpu-status are pre-existing; the dump tests write under the repo's scratch/); no secrets in the diff
  (grep for api_key/secret/token/password/Bearer: nothing); commit hygiene clean - 3 commits, author/committer
  Ken Sanislo only, no Co-Authored-By / Claude-Session / Assisted-by trailers (verified by grep over the raw
  messages).

## Findings by severity

**N1 (nit) - the event-reason CSV form has no cards floor (tools/gate/run.py:527-530).** The -q text path
refuses to vouch when there are fewer GPU blocks than cards (run.py:542-543), but the CSV form returns True on
`all(v == "active")` without counting rows: with `cards=4` and a one-line "Active" answer it vouches locked for
4 cards from 1 answer. Reachable only when `SAGUARO_CLOCK_LOCK_CMD` is set to the
`--query-gpu=clocks_event_reasons.applications_clocks_setting` query AND that command answers fewer rows than
the host has cards (a broken driver state); the default `nvidia-smi -q -d CLOCK` path is unaffected. Suggested
fix (not blocking): apply the same floor - `if cards is not None and len(vals) < cards: return None` before
the all-Active vouch, pinned by a shape test.

**O1 (observation, not a finding) - one pre-existing assertion was narrowed, directed, not weakened.**
test_p3_exit.py's collect_facts test changed `assertFalse(any("nvidia-smi" in c ...))` to
`assertFalse(any("--query-gpu=memory.used" in c ...))` (test_p3_exit.py:570) because the plan's new read-only
lock query legitimately rides on the multi-card NVIDIA hosts; the narrowed assertion still pins the GPU-USE read
as Paul's alone, and the test GAINS assertions - paul reads no `nvidia-smi -q -d CLOCK` (:575), mortar reads no
nvidia-smi at all (unchanged, :577). No test went answered -> refused and no assertion lost coverage, so the
brief's FIX-FIRST trigger does not fire; noted for the record.

**O2 (observation) - the plan's premise does not hold on mangonel's 620.70.06, and the report says so plainly.**
The plan assumed the driver reports the lock; the coder's read-only probe (REPORT section 2: Applications
Clocks deprecated, no "Locked" section, the applications-clocks event reason the -ac setting's and not -lgc's)
found it reports none. The implementation parses every shape a driver could report and is unit-pinned on the
real 620.70.06 shape (test_gate_run.py's REAL_Q_NO_LOCK_REPORT, test_p3_exit.py's NO_LOCK_REPORT_Q), and the
plan's scenario passes end to end on a driver that DOES report the lock (test_gate_run.py:535-545). On THIS
driver under load the check still refuses honestly (unknown, never a fabricated lock) - the report discloses
this as open question 1 with the manager's three options, and the code supports option (b) with no change via
`SAGUARO_CLOCK_LOCK_CMD`. That is a production-operations decision for the manager, not a defect of the
delivery: every item the plan names is implemented and committed (table below).

**L1 (limitation of this review) - I could not re-run the read-only driver probe.** This box IS mangonel, and
the plan names `nvidia-smi -q -d CLOCK` read-only here, but the harness denies every nvidia-smi command (per the
run brief's "no nvidia-smi" rule), so the probe is the one check I could not redo first-hand. I verified the
finding against what is checkable: the report's three specific probe answers, the fixtures the tests pin to
that shape, and the parser's behaviour on them (all green above). Re-probing a LOCKED card is already manager
test 2 below. This is a review-side limitation, not a blocked step - every step the review itself requires was
run here; no BLOCKED.md.

## Plan conformance

| # | PLAN-gs-clock-under-load item | Status |
|---|-------------------------------|--------|
| 1 | The clock check reads the LOCK, not the live SM clock: `nvidia-smi -q -d CLOCK` "Locked"/"Clock Policy" lines or the `clocks_event_reasons.applications_clocks_setting` query | done (b943c5048) - `clocks_lock_state`/`_lock_block_state`/`clocks_lock_runner`/`clocks_verdict` (run.py:509-630), `clocks_refusal` layered with the `lock_run` seam (run.py:633-674); every shape the plan names parsed and test-pinned, incl. the real 620.70.06 shape |
| 2 | Find what mangonel's driver reports for a locked card (read-only probe) and parse that | done (b943c5048 + REPORT section 2) - probe run read-only 12-22, findings documented (Applications Clocks deprecated, no Locked section, event reason is the -ac setting's); parser reads every shape a driver could report, unit-pinned on the real shape; the premise's failure on 620.70.06 disclosed as open question 1 (O2 above), the `SAGUARO_CLOCK_LOCK_CMD` seam covers a readable lock with no code change |
| 3 | Keep the live-clock reading only as a fallback when idle | done (b943c5048) - `clocks_state` unchanged as the second reading (run.py:445-493), reached only when the lock reading says nothing (run.py:655-657); it vouches only when EVERY card reads the pin, which in effect happens only when idle (a locked card under load sags below the pin -> unknown -> honest refusal), matching the plan's intent |
| 4 | p3_exit's measured JSON takes only a file THIS run wrote (mtime after the start, or the run's own config hash) | done (7fc505513) - `_measured_dump` hash-first + `GATE_START` mtime rule, `ls -t` gone (p3_exit.py:206-231, 241); the gate's own naming confirmed identical (run.py:282-284, 900, 936); real-bash tests (test_p3_exit.py:426-489) |
| 5 | Keep the run's REFUSE lines in the tail | done (7fc505513) - run_host's FAIL row appends every REFUSE line (p3_exit.py:855-862), pinned by test_p3_exit.py:908-926 |
| 6 | Tests in tools/test_gate_* and tools/test_p3_exit* | done (b943c5048, 7fc505513) - test_gate_run.py +8 tests (incl. the GS end-to-end under load with a locked driver, :535-545), test_p3_exit.py +4 tests/1 updated (MeasuredDump class, the guard's lock tests :518-535, the refused-run tail :908-926); all four modules re-run green here at the report's exact counts |
| 7 | Commit; REPORT-gs-clock-under-load.md | done (b943c5048, 7fc505513, c963ce4c3) - the report is committed; the branch's push is the manager's job per the brief, satisfied by the local commits |

Nothing above was skipped or left to a later pass by the coder; the only open items are the driver-premise
decision (O2) and the GPU verifications below, which are the manager's by the run brief's own rule.

Rules checked: PERF-6 (the GS clock-lock clause this change reworks - the gate may not call a measurement
clock-locked it cannot read: the layered reading keeps that rule, unknown still refuses, "Not Active"/N/A never
fabricate a lock), VER-6 (the review conformance this review itself carries); spec.lock names both (spec.lock:136,
:168); plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from this worktree (verified), ids
from spec.lock and the in-tree citations, per the house precedent.

## GPU / host tests left to the manager (none run here - the cards serve other work)

The report's four items, confirmed against the code and restated in order:

1. The busy-host gate run on mangonel (the plan's own scenario) - on 620.70.06 the expected verdict is still
   REFUSE [clock lock] "cannot be read" under load (the driver reports no -lgc lock; O2), passing with
   "clocks: locked" when the cards are idle.
2. The locked-card shape: after `sudo -n llm-gpu-clocks lock`, run `nvidia-smi -q -d CLOCK` (read-only) and
   record whether a "Locked Clocks" section appears - if it does, the parser already reads it (pinned in
   test_gate_run.py's LOCKED_Q) and needs no change. (This also re-probes L1's check on a truly locked card.)
3. `llm-gpu-clocks range`: establish its semantics (read-only report or setter); if read-only, wire it as the
   lock reading via `SAGUARO_CLOCK_LOCK_CMD` (no code change) and re-run 1 - this is open question 1's option
   (b).
4. p3_exit on mangonel: confirm the non-interactive ssh shell has nvidia-smi on PATH for the guard's new lock
   fact read, then `--dry-run` and a real `--only gs` run to see the tail/measured behaviour on a refusal (no
   stale gate-GS-*.json rides; the REFUSE lines are the tail).

Also noted while probing per the report: a driver reload clears any -lgc lock (GPU Uptime was ~83 min at the
probe), so the manager may want `llm-gpu-clocks lock` re-run before gating.

## Review hygiene

REVIEW-RESULT.md is the only file written and committed (named-path `git add -f` past the shared
info/exclude:1841 entry that names it, the house pattern); no code/plan/config/test/fixture/report edited; no
BLOCKED.md - nothing blocked, every step runnable here was run (L1 is a harness denial on a probe, not a
review step); scratch output only under the gitignored scratch/ (the four test logs, review-hip-check.log);
relative paths only; no cd, no cd .., no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked;
no git add -A; no GPU/engine/nvidia-smi (the harness denies nvidia-smi; the HIP check ran compile-only as the
task names it; the plan names no CUDA build - the diff is Python-only in tools/); no push (the manager's job).