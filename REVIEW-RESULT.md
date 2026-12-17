# REVIEW-RESULT.md - review of git diff 8136ddd990..HEAD (the p11-calib-profile branch)

VERDICT: MERGE-WITH-NITS

Read-only review against PLAN-p11-calib-profile.md and REPORT-p11-calib-profile.md. Re-verified here, CPU-only,
relative paths only, under scratch/ for nothing new (no temp written): the two plan-named test modules run one
at a time - `tools.test_machine_profile` 41 OK and `serve.test_qfn_machine_tuning` 9 OK (both reproduce the
report's numbers exactly); the driver-choice conditional verified (`git merge-base --is-ancestor
saguaro/q1-p6-calibrate-driver 8136ddd990` says NOT-MERGED, so the plan's fallback - the current driver,
tools/calibrate.py - is the right one); the generator claim verified (see N2); working tree clean. No GPU, no
engine binary, no nvidia-smi; only the plan's test modules run, one at a time (check_env_ban NOT re-run here -
not a plan-named module; see N4 for the static check that backs the report's claim).

## Findings by severity

### Blocking

None.

### Nits

- **N1 - the report is committed against the plan's "untracked" note (disclosed, house precedent).**
  PLAN-p11-calib-profile.md item 3 ends "REPORT-p11-calib-profile.md untracked"; the coder committed it
  (`e0643f0ae3`, force-added past the shared exclude) and disclosed the deviation in the report's own header
  (REPORT-p11-calib-profile.md:5-8). The precedent is real and accepted: `638d0956e5` committed
  REPORT-int-p6a.md against its plan's same "untracked" note ("disclosed and accepted", per its own message),
  and `edc1808e66` likewise. The item is satisfied in substance (the report exists and maps every step), so
  this is a nit, not a plan-conformance failure - but the manager may want to confirm the deviation stands.
- **N2 - serve/qfn_engine.py edited directly; the brief's generator rule has no object in this tree.**
  The review brief says a generated serve/qfn_engine.py changes only via its source + generator
  (tools/saguaro/extract_qfn_engine.py). Verified: neither `tools/saguaro/extract_qfn_engine.py` nor
  `engines/qfn/serve/server.py` exists at the base `8136ddd990` (`git ls-tree` shows neither), because
  ancestor `3b064de7d9` ("QFN: serve/qfn_engine.py is the source; delete Strata's dead server") - an ancestor
  of the base, verified with `git merge-base --is-ancestor` - deleted them, and the file's own header
  (serve/qfn_engine.py:3) says "This file is the source: edit it directly". The report discloses this
  (REPORT-p11-calib-profile.md:68-72). The direct edit is therefore correct here; the rule is vacuously
  satisfied. Noted so the manager sees the deviation from the task instruction was forced by the tree, not
  skipped.
- **N3 - the load lines print without flush=True, unlike their neighbours.**
  tools/machine_profile.py:537,546,563,566 print via `say` (default `print`) with no flush, while the
  qfn_engine.py lines beside them (e.g. serve/qfn_engine.py:4094,4209) carry `flush=True`. Under a
  tee/pipe console the tuning lines can buffer out of order beside the engine's own. Cosmetic; no
  interleaving hazard beyond ordering (single-threaded, no locks anywhere in the diff).
- **N4 - the SAGUARO_PREFILL_PIPE literal rides a data table, read through a variable.**
  The engine's own env name sits as a bare string in the FIELDS table (tools/machine_profile.py:76) and the
  actual read is `env.get(env_name)` (tools/machine_profile.py:504), so check_env_ban's read shapes
  (tools/check_env_ban.py:48-52: `getenv(...)`/`environ.get(...)`/`env.get("SAGUARO_...")` literals) do not
  see it - the ban is sidestepped by indirection, the `gen_env_switch_table` shape the report names
  (REPORT-p11-calib-profile.md:128). I did not re-run check_env_ban (the brief limits runs to the plan's
  modules); the static pattern analysis is consistent with the claimed rc 0 and unchanged counts. The name
  is the engine's pre-existing env (engines/qfn/src/prefill/prefill.cpp:2721) mirrored for the override
  tier, not a new switch - acceptable, flagged for the manager's eye.
- **N5 - driver_major recorded, not checked.** The plan's validity rule is the build stamp alone, and the
  code follows it (tools/machine_profile.py:415-458 keys validity on the stamp; the device block carries
  driver_major for bug reports, tools/machine_profile.py:183-193). D-024's "another build/driver" is thus
  half-enforced; the report discloses this as its open question 5 (REPORT-p11-calib-profile.md:181-184).
  Conforms to the plan's wording; noted because the spec's S-16 tuning-ABI rule (also disclosed, open
  question 1) would close it once gen_tuning_table mints kTuningAbi.

### Verified clean (the brief's checklist)

- **Correctness**: the gain keys meet (tools/calibrate.py:243 writes `f"{k[0]}/{k[1]}"` over the sweep's
  floats; tools/machine_profile.py:295-297 rebuilds the same keys through `number()`, and the tests pin
  "0.20" -> 0.2 -> "0.2/0.7"); `number()` guards the bool/None/truncation cases
  (tools/machine_profile.py:84-97); `_gain` guards divide-by-zero (tools/machine_profile.py:127-132);
  the writer is atomic (`.tmp` + `os.replace`, tools/machine_profile.py:385-387) and a row a load would
  reject never survives a rewrite (tools/machine_profile.py:376-383, pinned by
  tools/test_machine_profile.py:153); all four injected flags are real engine flags
  (`--pool-workers` at engines/qfn/src/program/generate.cpp:3507, `--pcie-frac`/`--prefill-pipe` named at
  serve/qfn_engine.py:4181 and engines/qfn/src/prefill/prefill.cpp:2721); a profile that cannot be written
  never fails a calibration (tools/calibrate.py:150-155, try/except + one line).
- **Feature OFF unchanged**: no profile file -> `tuning_args` returns `list(args)` silently before any work
  (tools/machine_profile.py:541-542); `var/` does not exist in this tree, so the default path is OFF by
  default; pinned at the engine_args level by serve/test_qfn_machine_tuning.py:65-68 (byte-identical args,
  empty log) and the base's `test_qfn_pool_cores` shape. The only new module-load effect is the tools/ path
  append + `import machine_profile` (serve/qfn_engine.py:11-13,41), stdlib-only (tomllib; the venv is
  Python 3.13.5).
- **Locks/threads**: no locks and no threads added or touched anywhere in the diff; the say() lines are
  sequential (see N3 for the flush nit).
- **Tests exercise the change**: the plan's three named topics are all present and real - schema round-trip
  (tools/test_machine_profile.py:49-98), stale-stamp ignore with the exactly-one-line assertion
  (tools/test_machine_profile.py:187-287, serve/test_qfn_machine_tuning.py:95-102), precedence
  compiled < profile < env at both the `resolve` level (tools/test_machine_profile.py:290-324) and end to
  through engine_args (serve/test_qfn_machine_tuning.py:70-93). No pre-existing test was touched (the diff
  adds only two new test files), so nothing was weakened or flipped.
- **No paths outside the repo, no secrets**: the only absolute paths are the read-only CPU-only identity
  probes the plan's per-card-set key requires (/sys/class/drm, tools/machine_profile.py:53; /proc,
  :183,:196); every test's temp files stay under scratch/ (tools/test_machine_profile.py:28-32,
  serve/test_qfn_machine_tuning.py:30-35); no credentials or tokens in the diff.
- **Commits**: four commits, one per plan step plus the report (1d62b37db2, c303a6786c, a57ffadf63,
  e0643f0ae3), each with named paths in its message; no Co-Authored-By/Claude-Session/Assisted-by lines.

## Plan conformance

| # | PLAN item | Status |
|---|-----------|--------|
| 1 | The calibration driver writes its winners to the machine profile (versioned schema, per card set + build stamp; a stale build stamp ignored with one log line); the p6-calibrate-driver-if-merged conditional resolved to the current driver (verified NOT-MERGED) | done - `1d62b37db2` (tools/machine_profile.py, tools/calibrate.py:124-156) |
| 2 | The engine reads it at load, after the compiled tuning row and before env overrides; log which source set each value | done - `c303a6786c` (serve/qfn_engine.py:4114-4125, tools/machine_profile.py:522-567) |
| 3 | Tests: schema round-trip, stale-stamp ignore, precedence (compiled < profile < env) | done - `a57ffadf63` (41 + 9 tests, re-run here, both OK) |
| 3b | REPORT-p11-calib-profile.md untracked | done with the disclosed, precedent-backed deviation of N1 (committed `e0643f0ae3` instead of untracked; substance - the report - present) |

No item skipped or held back; the two conditional branches in the plan (the driver choice, the "if merged"
clause) were both resolved correctly and verified above.

## GPU owed to the manager (none run here - the coder listed the same five)

1. A real calibration on a card machine (`./saguaro.sh --calibrate` / tools/calibrate.py) per card set -
   the measurement itself is card work; this branch proved only the write path.
2. The device key on card machines and on Windows (no sysfs there -> every profile keys on `unknown`).
3. The stamp comparison against a real built engine (`build/<target>.stamp` vs `made_by.build_stamp`).
4. An engine start with a live profile: the `[saguaro] tuning:` lines and the engine honouring the injected
   flags.
5. Re-calibration after a tree change (the stale-stamp ignore on a real second build).

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this worktree, as the int-14b
review noted; the rule ids the report cites - CFG-4, CFG-6, ARCH 4.2, D-024, DET-6, BLD-2, S-16 - are taken
at face value and map onto the code as checked above). Review-process rules honoured: read-only review (no
code edited; REVIEW-RESULT.md the only file written), verdict line first, relative paths only, no cd/cd ../
no git stash, no GPU/engine/nvidia-smi, the plan's test modules one at a time, no sub-agents, no questions
asked, no paths outside the worktree.