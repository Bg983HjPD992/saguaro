# FIX-REPORT - rc135-cardplan: the review's findings, fixed

Task: `PLAN-rc135-cardplan.md` (Ken 12-08). Role: coder. Review: `REVIEW-RESULT.md` (local agent review,
verdict FIX-FIRST). Base `ec20e9978`, branch `saguaro/q1-rc135-cardplan`. No GPU anything in this run: no
CUDA/HIP test binary, no engine, no nvidia-smi - the fixes are verified CPU-only (below) and every GPU run
is left to the manager (listed at the end). No attribution lines.

**The commits, and why the fixes are not one per finding.** The nine drivers, `common.py`, `RUN.md` and
the fakes live under `scratch/rc135-cardplan/`, untracked BY DESIGN (the plan: the drivers are "not in
git"; `.gitignore:22`; the review verified the untracked state as correct and the diff scope with it).
Force-adding them would break the plan, the review-verified design, and `tools/test_repo_tidy.py`'s
`^scratch/` rule - so the driver fixes carry no commits of their own. The committed record is two commits:
the corrected `REPORT-rc135-cardplan.md` (`b2ce68002` - the two claims corrected with what the review
found, plus the fix disclosure) and this file. `test_repo_tidy` stays red over the tracked task files
(the report, and this file once added - its regex names `FIX-REPORT` too): the house pattern - int-135
tracked its own `REPORT-int-135.md`/`FIX-REPORT.md`/`REVIEW-RESULT.md` on the task branch and dropped
them at the merge; the merge commit drops them and re-runs the tools suite, so the red is not a surprise.
`serve/qfn_engine.py` (the generated file) is untouched - no driver references it.

## HIGH

### H1 - the switch A/B's "switch took effect" gate never failed the run - FIXED
`scratch/rc135-cardplan/common.py`, `run_switch_ab`'s verdict: `if off.get("log_line") is False:` became
`if on.get("log_line") is False:`. The key is only ever set on the ON arm (the arm loop sets
`fig["log_line"]` under `if arm == "on" and log_re is not None`); the off arm never carries it, so `ok`
stayed True and check 2 (`drv_qfn_t4.py`'s kvelastic mode, `log_re=KV_ELASTIC_RE`) printed PASS and
exited 0 even when the settle's borrow line never appeared in the on arm's log - the run passed while
measuring the off path twice. Fix is the review's one word.
Verification: the review asked for a real-run test or at least a hand re-read - both done. Hand re-read
of the whole verdict path (arm loop -> `log_line` set on the on arm only -> verdict block). Plus
`scratch/rc135-cardplan/test_review_fixes.py::test_switch_verdict_gates_on_the_on_arm`: the REAL
`run_switch_ab` with `serve_arm`/`measure_arm` faked (no GPU, no server, no card) - on-arm log WITH the
line -> rc 0 + PASS; WITHOUT -> rc 1 + FAIL. The dry runs still cannot reach this path (real-mode only);
the unit test is what covers it now.

### H2 - the k4c mode deadlocked against its own batch script - FIXED
`scratch/rc135-cardplan/common.py`, `main()`: the window is built with
`in_window = a.in_window or a.skip_window or mode.skip_window` (the old form mapped skip_window to
`skip_prod` only, so the window still claimed). `--skip-window`'s help text and `Window.claim`'s
in-window message updated to say what it now means: no claim, no VRAM check, no production handling -
the batch tool does all three. `drv_glm_mortar.py`'s docstring + the `mode_k4c.skip_window` comment and
RUN.md's k4c bullet say the same.
Why option one of the review's two fixes (keep `mode_k4c.skip_window`, make it skip claim/VRAM/production)
over dropping it for `--in-window`: the batch script's own shape is "it claims the cards, stops saguaro
and removes its line itself", which is exactly `in_window`'s semantics; dropping the mode flag would have
made the documented shape (`REPORT-rc135-cardplan.md`'s k4c line, the driver's docstring, RUN.md) wrong
and forced the manager to pass a flag the mode already carries.
Re-verified against the script the review named: `saguaro/int-135:tools/card_tests/k4c_glm_start_batch.sh`
- its claim loop `while grep -E '^(CLAIM|BUSY|WAIT) ' "$STATUS" | grep -qv 'normal use'; do sleep 20;
done` has no timeout and waits for EVERY line to disappear: with the fix the driver writes no line, the
loop passes at once, and the script stops saguaro itself (its step 2) - the loaded-box state the old
VRAM fail-fast would have refused before delegating. The dry run now prints "no claim of my own"; the
real run is the manager's (listed at the end).

### M1 - a failed window entry leaked its CLAIM line forever - FIXED
`scratch/rc135-cardplan/common.py`, `Window.__enter__`: the body is wrapped in
`try/except BaseException` - on failure it unlocks the clocks (if locked), calls `restore_production()`
and `release()`, then re-raises. Python never calls `__exit__` when `__enter__` raises, so the old form
left the CLAIM line in `/tmp/gpu-status` permanently after a `sudo -n` failure, the VRAM fail-fast's
`SystemExit(1)` or Paul's designed AWAY (`paul_idle_check`'s `sys.exit(254)`) - every later window read
it as a stale claim and k4c's claim loop blocked on it forever. Paul's AWAY is a designed, expected
outcome; it leaked every time it fired. The cleanup mirrors `__exit__` exactly (win4.sh's EXIT-trap
promise, d80033229's precedent). One accepted edge: on Paul's box with `PROD_RELOAD_CMD=` set and an AWAY
before the stop, the failure path issues that one request (the knob is the manager's opt-in; the default
path only prints the no-forced-reload note) - harmless, and the alternative (gating restore on how far
entry got) would re-leak the mangonel hold file on a failed `systemctl stop`.
Verification: `test_review_fixes.py::test_failed_entry_releases_the_claim` - a real `Window` with
`GPU_STATUS_FILE`/`GPU_STATUS_LOCK` under `scratch/` and a failing `PROD_STOP_CMD`: `__enter__` raises
and the status file holds no CLAIM line, `w.claimed` False.

### M2 - orphaned test servers - FIXED
`scratch/rc135-cardplan/common.py`, `main()`: the mode call is wrapped in `try/finally` that stops
everything left in `ctx["servers"]` (exceptions swallowed per server), so a mode that raised mid-arm can
no longer leave a test server running on the port and the card while the window restores production
beside it. `drv_qfn_t4.py`'s holder phase B (`srv.start()` + `wait_ready()` with no finally) got phase
A's `try/finally: srv.stop()`. `CardServer.stop` is a no-op on a server never started (`proc is None`)
and safe to call twice (verified in `tools/card_tests/cardrun.py:351-376`), so the per-arm finallys in
the modes need no coordination with the sweep.
Verification: `test_review_fixes.py::test_main_sweeps_leftover_servers` - the real `main()` (dry window)
with a mode that appends a fake server to `ctx["servers"]` then raises: the failure propagates out of
`main()` and the server's `stop` was called exactly once.

### M3 - Paul's GPU-1 VRAM recheck ran once at window entry - FIXED
`scratch/rc135-cardplan/common.py`, `serve_arm`: on host "paul" it now runs `paul_gpu1_recheck` right
after `paul_guard` - i.e. before EVERY arm's model load (run_ab's two arms, minutes apart; the bl37b
on-arm serve; the arms modes' serves), matching `saguaro/q1-int-135b:tools/release_gate.py`'s
"right before the step" rule around every model step. The entry-time recheck inside `stop_production`
stays (the gate's prod block runs it too). A llama-swap reload between arms is now caught before the
next arm measures beside it; if production will not stay off, the run is AWAY (254) with the reason.
Verification: the refreshed p40 dry runs show the recheck line per arm (qfn_p40-ab: window entry + the
two arms; ik2_p40-ab likewise); the real nvidia-smi query per arm is the manager's on his box.

## Nits (all cheap ones fixed; the one observation recorded)

- **L1 - FIXED.** `common.py compile_mode` + `drv_ik2_amd.py mode_hipcompile`: the two `run()` calls now
  pass `check=False` and the captured output is printed before the `verdict(False, ...)` line - a failed
  compile ends with the house's one FAIL line (cardrun.verdict's shape) instead of dying inside `run()`'s
  SystemExit, which made the verdict lines unreachable.
- **L2 - FIXED.** `common.py two_chat`: each thread's body is wrapped; an exception is recorded and
  re-raised in the caller as a clean `SystemExit` naming the failed chat - `measure_arm` no longer dies
  with `TypeError: cannot unpack non-iterable NoneType`. The Barrier is deliberately left without a
  timeout: the review notes no thread can die before it and `ask`'s 1800 s cap bounds the wait - adding
  one would only create a new failure mode on a loaded box.
- **L3 - FIXED.** `drv_mm3_t4.py mode_tp`: `park_beside.sh` now gets `--out <out>/tp-park` as an
  ARGUMENT; the dead `OUT=` env entry is removed. Verified in `tools/card_tests/park_beside.sh:55-60`:
  it assigns `OUT=scratch/park-beside-card` unconditionally and takes `--out` only as a CLI argument, so
  the park evidence would have landed in the repo's scratch, not the run's `out/`. The dry text shows the
  argument now.
- **L4 - FIXED.** `drv_ik2_amd.py mode_rdna`: the per-test env (`IK2_RQ_ALL=1`) is saved before the
  ctest and restored in a `finally` (unset when it was unset) - the pf/at/kernels tests in the same
  process no longer inherit it.
- **L5 - FIXED.** `drv_qfn_t4.py mode_holder`: phase A's dry branch no longer returns early; the
  real-mode body moved into an `else:` (without that, the dry path would have fallen into the server
  start). The default `HOLDER_PHASE=both` dry run now prints phases A, B and C - RUN.md's "prints the
  whole plan". Visible in the refreshed `dry/qfn_t4-holder.out`.
- **L6 - FIXED.** `common.py acceptance_from_log(out)` became `acceptance_from_records(log)`; the spec
  mode passes `ctx["log"]`. The old version summed the append-only `runs.jsonl` - which `main()` writes
  only AFTER the mode returns - so a re-run over the same `--out` mixed previous runs' records into the
  figure, and a first run found no file at all ("n/a"). Now the figure is this run's, always.
- **L7 - FIXED (all three).** `env()`'s unreachable else branch dropped (no caller passes
  `default=None` - checked); `vram_check` now prints the compute-apps query's output (the holder's
  pid/name/memory) to stderr before the SystemExit instead of discarding it; the stale-claim comment in
  `claim()` now matches the code (holding the flock means no live window can be mid-claim, so the line
  is by definition stale - the old comment claimed a live-holder check the code does not do).
- **L8 - FIXED (docs).** RUN.md's exe-check line now says what the code does: the DEV_EXE/INT_EXE path
  check is inside `run_ab` - after the claim and the production stop, inside the window. The code is
  unchanged: moving the check before the window would reorder the window protocol for no gain the review
  asked for (the review filed this as a doc timing nit).
- **L9 - FIXED.** `drv_qfn_p100.py mode_arms`: each per-arm log entry records the arm's own `arm_ok`
  instead of the cumulative `ok` (the verdict was already right; the record misled).
- **L10 - FIXED (both halves).** `drv_ik2_p40.py mode_bl37b`: (a) the engine A/B's off arm now names
  `SAGUARO_IK2_ATTN_ROWS=0` EXPLICITLY (run_ab `env_extra`; inert on the dev binary, which predates the
  switch) - the house's explicit-off rule the KL arms already follow; (b) the on arm names
  `SAGUARO_IK2_PASCAL_ATTN=1` alongside the rows switch, in both the server arm and the KL's on arm
  (`--arm on:SAGUARO_IK2_ATTN_ROWS=1,SAGUARO_IK2_PASCAL_ATTN=1`). Verified against
  `saguaro/int-135:src/ik2/ik2_pascal.cu:891-895`: `attn_rows_on()` requires BOTH switches not 0
  (`env_on` defaults on), so a config setting `SAGUARO_IK2_PASCAL_ATTN` 0 could make the on arm run the
  off path and the KL gate pass trivially at ~0. The mode's docstring, the dry text and RUN.md's bl37b
  bullet updated. The ctest still proves the kernel on card independently.
- **L11 - NOT CHANGED (observation, by design).** The gate's `/tmp/paul.hold` on mangonel is the GATE's
  own mechanism for keeping mangonel's agents off while IT drives Paul's box over ssh. The driver runs
  ON Paul's box (no ssh, no mangonel to hold); the idle check on his server log partially covers the
  same ground; and neither the report nor RUN.md claims otherwise. Nothing to reproduce - recorded here
  so the manager sees it was considered, as the review itself notes ("the report does not claim
  otherwise").

## Verification (CPU-only; no GPU anything)

- `python -m py_compile` over `common.py` + the nine drivers + the test file: rc=0.
- The 30 dry runs re-run, one at a time (the plan's only named test activity - "Dry-run each driver
  (--dry-run) only"): 29 rc=0 ending in their PASS line, `ik2_t4 bl37b` rc=1 BY DESIGN (the loud T4
  refusal). The `dry/` outputs are the post-fix ones; no `out/` folder exists afterwards (dry writes
  nothing). Fix evidence visible in them: the holder dry prints phases A/B/C (L5), k4c prints "no claim
  of my own" (H2), the p40 dry runs show the GPU-1 recheck per arm (M3), bl37b's dry text names the
  explicit off value + PASCAL_ATTN (L10), tp's dry text shows `--out` (L3).
- `scratch/rc135-cardplan/test_review_fixes.py` (new, CPU-only: no GPU, no server, no card; the window's
  status files live under `scratch/` and are removed after the run): H1's verdict path both cases, M1's
  claim release on a failed entry, M2's main() sweep. Output: ALL OK.
- Hand re-reads / ref checks behind the fixes: the whole `run_switch_ab` verdict path (the review's
  requirement for H1); `saguaro/int-135:tools/card_tests/k4c_glm_start_batch.sh`'s claim loop (H2);
  `tools/card_tests/park_beside.sh`'s OUT handling (L3); `cardrun.CardServer.stop`'s idempotency (M2);
  `saguaro/int-135:src/ik2/ik2_pascal.cu`'s `attn_rows_on()` + `env_on` (L10); `cardrun.family_of`
  (the test's fake config).
- The plan names no test modules, so none were run; `tools/test_repo_tidy.py` was not run either (its
  red state over the tracked task files is the disclosed house pattern above).

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order - the 30 real modes, each one window: mangonel
(qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by design, mm3
ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile, ik2
compile/bl37b/ab), the P100 host (qfn build/kernels/kl/serve/arms). The fixes put three new
first-real-run checks in the manager's hands:

- **check 2 (qfn_t4 kvelastic)** - H1's gate is real-mode only: the unit test covers the logic, the real
  run is the first exercise of the grading path on a card, and the first place a missing borrow line now
  FAILS the run as designed instead of passing.
- **check 11 (glm k4c)** - H2's fix: the real run verifies the delegation against the batch script's
  claim loop on mortar (the driver claims nothing, the script stops saguaro, proves the 58 granules and
  removes its own line).
- **Paul's modes** - M3's per-arm recheck fires a real GPU-1 query per arm, and M1 makes Paul's AWAY
  (254) leave no CLAIM line; both observable only on his box.

Bottom line: H1, H2, M1-M3 and nits L1-L10 fixed; L11 recorded as the observation it is; the drivers'
untracked-by-design state preserved; the report's two claims corrected (`b2ce68002`); verification
CPU-only; the GPU list above is the manager's.