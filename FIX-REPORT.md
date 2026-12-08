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

---

# Round 2 - REVIEW-RESULT.md's second pass (verdict FIX-FIRST: M-A + M-B, five nits - all fixed)

The second review pass cleared round 1 in full (H1/H2/M1-M3/L1-L11 verified fixed, the fix round's record
called honest) and found two NEW MEDIUM items on real-run paths the dry runs cannot reach - each
contradicting an explicit claim the report/RUN.md make - plus five nits.  Its two claims about M-A/M-B
were re-checked against the code before fixing (both accurate: the old rocm branch parsed
positionally, and `mode_ple`'s two failure paths set `ok = False` without a verdict line), and both
contradictions are now gone.  Same commit structure as round 1: the nine drivers, `common.py`, `RUN.md`
and the test stay untracked BY DESIGN (the plan's "not in git"; `.gitignore:22`; the review verified the
untracked state as correct), so the driver fixes carry no commits of their own.  The committed record is
four commits: the two report corrections the review named (`ac1f8f108` N4, `6d8e1bf7d` N5), the report's
round-2 note (`c694f7e28`), and this file.  No GPU anything in this run either: no CUDA/HIP binary, no
engine, no nvidia-smi, no rocm-smi - the rocm parse is unit-tested over synthetic shapes, not a live
query.  No attribution lines.

## M-A - the VRAM fail-fast could not work on mortar - FIXED

`scratch/rc135-cardplan/common.py`, `vram_held`'s rocm-smi branch: it parsed `rocm-smi --showmeminfo vram
--csv` positionally (skip the first field, take the first two numeric columns, `nums[0] > nums[1] / 2`,
docstring "the gate's awk shape, in python") and matched NONE of the three parses the repo ships for the
same invocation - `tools/card_tests/mortar_pressure.sh:172-181` (mortar's own sampler: long CSV, the
metric NAME in field 2, the value in field 3), `saguaro/q1-int-135b:tools/release_gate.py`'s
`_vram_block` awk (wide CSV: the header NAMES the columns), `tools/card_tests/elastic_start.py:89-93`
(`--json`: the names are the keys).  Re-checked against the old code before fixing: under the long shape
its `nums[0]` was the line's index column, so the comparison was `0 > value/2` for every line - never
true, the guard NEVER FIRED on the four mortar modes (ik2 ab/hipcompile/rdna, glm ab); under a wide
total-first shape it inverted (`total > used/2` true for any usage) and EVERY mortar mode was refused at
window entry.  The claims it contradicted: RUN.md's "The VRAM fail-fast refuses a card another process
holds mostly" and the two mortar drivers' "the VRAM fail-fast (rocm-smi answers)".

Fix, the review's own shape ("parse by metric name ... or take `--json` ... print the RAW rocm-smi output
in the fail-fast message ... make the first mortar window confirm it"):

- `common.py`: the rocm branch now parses BY METRIC NAME - `rocm_csv_held` handles both CSV shapes (the
  wide one by header name: the `/Used/`+`/Memory/` column is used, another `/Memory/` column total -
  release_gate's awk in python; the long one by the metric names in field 2 / values in field 3 -
  mortar_pressure's shape), and `rocm_json_held` handles `--json` (elastic_start's keys, plus the total
  key for the comparison).  The metric names and the bytes unit are the three parses' shared facts
  (`ROCM_TOTAL_NAMES` / `ROCM_USED_NAMES` at the parse); no value is trusted except by a name that says
  what it is.  The nvidia-smi branch is unchanged (it was already the gate's awk shape: `used >
  total/2`).
- `vram_held` now returns `(held, raw)` - the raw smi output the parse read - and `vram_check` prints it
  beside the held lines, so the box sees the shape the parse saw; `holder_start`'s call site takes the
  tuple.  The compute-apps query is wrapped in `try/except (OSError, SubprocessError)`: on mortar there
  is no nvidia-smi to query, and the old form would have died with a FileNotFoundError BEFORE the
  fail-fast message - the fail path itself could not complete on the box M-A is about.
- RUN.md's fail-fast bullet and the two mortar drivers' docstrings carry the first-window instruction:
  confirm the parsed shape against the printed raw output before trusting the guard on that box.  The
  true CSV shape cannot be settled from this worktree (no AMD box - the review's own words), which is
  exactly why the parse is name-based and the raw output printed rather than guessed.

Verification: `test_review_fixes.py::test_rocm_vram_parse_is_by_name` drives the REAL parse functions
over all three shapes, clear and held (the wide header-name shape, mortar_pressure's long shape,
elastic_start's `--json` - a clear card clear, a ~58%-used card held, both CSV shapes and the JSON).  No
GPU query was run anywhere: the shapes are the repo's own tools' encodings, fed synthetically.  The dry
runs cannot show the path (dry prints one generic line - the review's note) and are unchanged by it.  The
first REAL mortar window is the manager's (listed at the end).

## M-B - mode_ple could end rc=1 with a PASS line last - FIXED

`scratch/rc135-cardplan/drv_qfn_t4.py`, `mode_ple`: the ple_reader ctest failure and the SHARD2
real-table failure set `ok = False` WITHOUT printing a FAIL line; the mode then ran the engine A/B, which
printed its OWN verdict ("PASS: the greedy tokens match ..." when the tokens match), and the mode
returned `rc if ok else 1`.  A run whose ctest failed but whose A/B tokens matched therefore ended with
`PASS: ...` as the last line printed and exit code 1 - a false-pass signal on the interface the house
reads (the one PASS/FAIL line, cardrun.verdict's shape; RUN.md's "Every mode ends with one PASS/FAIL
line").  The exit code was always correct, so automation was safe; the human-visible verdict was not.
Re-checked: every other composite mode ends with a combined verdict (q5_0, rdna, bl37b, holder, ep, arms,
tp, kernels) - ple was the only exception, exactly as the review says.

Fix, the review's prescription ("end the mode with a combined `C.verdict(ok and rc == 0, ...)` line (and
print a FAIL line for the ctest/SHARD2 failures, as the other modes do)"):

- the ctest failure now prints `FAIL: the ple_reader ctest failed - the output above; the mode's verdict
  carries it` (stderr, the mode's existing FAIL-line shape);
- the SHARD2 failure prints the same kind of line naming the real-table check - and its `C.run` is
  wrapped for the review's N3 (a missing `ple_reader_test` binary used to die as a FileNotFoundError
  traceback; now `FAIL: ple_reader_test --gguf could not run: ...` + `ok = False`);
- the mode ends with `C.verdict(ok and rc == 0, "bs1p4's PLE reader: the ple_reader ctests (+ the real
  table when SHARD2= was set) and the engine A/B on the direct IO path")` - bl37b's combined shape - and
  the dry run ends with the same combined line ("dry run - the ple plan printed", bl37b's dry shape).
  The A/B's own verdict line still prints before it; the LAST line is the mode's, and it always agrees
  with the exit code.
- RUN.md's convention line made precise: every mode ends with its PASS/FAIL line as the LAST line - a
  composite mode's own combined verdict last, any sub-check's lines before it.

Verification: `test_review_fixes.py::test_ple_ends_on_its_own_verdict` drives the REAL `mode_ple` with
`serve_arm`/`measure_arm`/`ctest_has`/`run_ctest`/`need_build` faked (no GPU, no server, no card): the
failed-ctest + matching-A/B scenario - the review's exact false-pass case - ends rc 1 with the mode's own
FAIL line LAST (asserted on the captured output's verdict lines) and the ctest failure naming itself.
The dry output `dry/qfn_t4-ple.out` legitimately changed (the one added combined-verdict line); the
check-6 first-real-run note (a failing ctest must end the mode with a FAIL line) is the manager's.

## Nits (all five fixed; none was declined)

- **N1 - FIXED.** `common.py`'s `run_switch_ab`: `need` is now THE FLAG ITSELF (the review: the old form
  was a human sentence whose FIRST WORD got tested through a one-iteration `any(need.split()[0] in args
  for _ in [0])` - dead weight that would silently test the wrong token for a future caller whose
  sentence starts with a non-flag word).  The explanation moved to a new `need_why` parameter, carried
  into the refusal message and the dry precondition line; the only caller (`drv_qfn_t4.py`'s kvelastic
  mode) passes `need="--kv-resident"` + `need_why="in the config's args: ..."`.  The substring match
  semantics (`need not in args`) are unchanged.  The kvelastic dry output legitimately changed (the
  precondition line now names the flag first).
- **N2 - FIXED.** `common.py`: a new `exe_check` checks `exe_for`'s WHOLE resolution - the flag, the
  `DEV_EXE=`/`INT_EXE=` env, then the config's own exe (a folder gets the config's exe name looked up in
  it) - and refuses early naming the path and the fix.  `run_ab` now checks both resolved exes up front
  (the old check looked only at `a.dev_exe`/`a.int_exe`, so a bad env path skipped it and surfaced later
  as a CardServer start failure - the review's words); `run_switch_ab` checks the int exe up front (it
  had no check at all); `serve_arm` carries a backstop for the modes that serve an arm directly (rdna,
  arms, ds4's load, bl37b's on arm - the review's "switch/rdna/arms modes").  Disclosed scope note: the
  resolved-path check also covers the config's own exe fallback, which the old flags-only check skipped
  entirely - a missing fallback exe now refuses early instead of failing at server start.  RUN.md's
  exe-check bullet updated (it still says "inside the window", per L8 - the timing is unchanged; only the
  coverage grew).
- **N3 - FIXED (all four paths).** The review: uncaught `TimeoutExpired`/`FileNotFoundError` tracebacks
  on slow-box paths instead of the house's FAIL line ("shape, not safety" - the window still restores).
  `drv_qfn_p100.py` mode_kernels (KERNEL_TIMEOUT) and mode_kl (KL_RUN_TIMEOUT): each `subprocess.run`
  wrapped - kernels records the failure and continues to the combined verdict, kl returns the verdict
  immediately naming the arm; `drv_mm3_t4.py` mode_tp (PARK_TIMEOUT): wrapped - FAIL line + `ok = False`,
  the log entry records `rc: null`, the combined verdict follows; `drv_qfn_t4.py`'s missing
  `ple_reader_test`: wrapped inside M-B's SHARD2 block (above).
- **N4 - FIXED (both halves).** The review: the report's claim that `tools/ik2/kl.py` "live[s] on the
  `saguaro/int-135` ref, not dev" is wrong - it is on dev and byte-identical.  Re-verified before
  fixing: `git diff saguaro/int-135 HEAD -- tools/ik2/kl.py` empty; dev's own history touches it
  (`c5debadec`, `fa4a8ba20`); `p100_kl.py`, `minp_sweep.sh`, `k4c_glm_start_batch.sh` are the ref-only
  three (absent from dev, present on the ref - the report's sentence about THEM stands).  The report's
  paragraph is corrected (committed `ac1f8f108`); `drv_ik2_p40.py`'s refusal text repeated the claim and
  is corrected in the driver (untracked): the tool "ships on dev and on the saguaro/int-135 ref,
  byte-identical".  The driver's behaviour is unchanged either way (its `is_file` check passes on dev) -
  only the claim was wrong, and it misinformed the manager about where the tool lives.
- **N5 - FIXED.** Check 14 (docs-sweep-1 / gate-macos-build) has no driver - correct - but neither the
  report nor RUN.md said so.  The report's open question 7 now discloses it (docs-only /
  release-gate-only - no card check; Mac-side `tools/check_non_linux.py` - verified on the
  `saguaro/int-135` ref, NOT in this tree - green on a Mac checkout, and macos.yml green on push; the
  int-135 report's item 14 quoted), closing the 0-17 coverage accounting with item 6 (check 17, the
  tools suite, manager-side): checks 0-13 and 15-16 are the drivers' modes, 14 docs-only, 17
  manager-side.  Committed `6d8e1bf7d`; RUN.md's order section carries the same line (untracked).

## The dry outputs that changed (and why) - the other 28 are byte-identical

- `dry/qfn_t4-ple.out`: one added line - M-B's combined dry verdict ("PASS: dry run - the ple plan
  printed", bl37b's dry shape).
- `dry/qfn_t4-kvelastic.out`: the precondition line - N1 (the flag first, then the explanation).
Both are the fixes' own legitimate output changes; the `dry/` baselines were updated with them and the
re-run diffs clean.  Everything else - including all mortar modes (M-A's path is real-mode only; dry
prints the one generic vram line) and bl37b's by-design refusal - is byte-identical to round 1's.

## Verification (CPU-only; no GPU anything)

- `python -m py_compile` over `common.py` + the nine drivers + the test file: rc=0 (re-run after the
  final code state).
- The 30 dry runs re-run ONE AT A TIME (`scratch/rc135-cardplan/dry-recheck.sh`, the same harness the
  review used): 29 rc=0 ending in their PASS line + `ik2_t4 bl37b` rc=1 BY DESIGN (the loud Pascal-only
  refusal); `diff -rq dry/ dry-recheck/` clean after the two baseline updates above; no `out/` folder
  exists afterwards (dry writes nothing); no test-status files left.
- `scratch/rc135-cardplan/test_review_fixes.py`: ALL OK - now five tests.  Round 1's three re-run
  unchanged (H1's verdict both cases, M1's claim release, M2's main() sweep - all through the real
  functions); two added for this round: `test_rocm_vram_parse_is_by_name` (M-A: the real parse functions
  over all three house shapes, clear + held) and `test_ple_ends_on_its_own_verdict` (M-B: the real
  mode_ple's verdict path, the review's exact false-pass scenario, fakes only for
  serve_arm/measure_arm/ctest_has/run_ctest/need_build).
- `tools/test_repo_tidy.py`: red over EXACTLY the three tracked task files - `FIX-REPORT.md`,
  `REPORT-rc135-cardplan.md`, `REVIEW-RESULT.md` (the last committed at `4b0c43e74` after the review was
  written, which predicted it would "join the same list") - the disclosed house pattern; the merge
  commit drops all THREE and re-runs the tools suite after the drop.
- Ref checks behind the fixes (all read-only, inside the worktree's git): `mortar_pressure.sh:172-181`
  and `elastic_start.py:89-93` (the parse shapes), `saguaro/q1-int-135b:tools/release_gate.py`'s
  `_vram_block` (the awk shape), the int-135 report's item 14 + `check_non_linux.py`'s ref-only state
  (N5), `tools/ik2/kl.py`'s dev presence + empty diff vs the ref + its dev history (N4).

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order - the 30 real modes, each one window: mangonel
(qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by design, mm3
ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile, ik2
compile/bl37b/ab), the P100 host (qfn build/kernels/kl/serve/arms).  The first-real-run checks now in
the manager's hands, from both fix rounds:

- **mortar's first window** - M-A: confirm the rocm-smi CSV shape on the box against the RAW output the
  fixed fail-fast prints (the metric names the parse reads) before trusting the VRAM guard there.
- **check 6 (qfn_t4 ple)** - M-B: a failing ple_reader ctest must now end the mode with a FAIL line, not
  a PASS line (the unit test covers the logic; the real run is the card's first exercise of it).
- **check 2 (qfn_t4 kvelastic)** - H1's gate is real-mode only: a missing borrow line must FAIL the run.
- **check 11 (glm k4c)** - H2's fix: the driver claims nothing, the batch script stops saguaro, proves
  the 58 granules and removes its own line.
- **Paul's modes** - M3's per-arm GPU-1 recheck fires a real query per arm; M1 makes his AWAY (254)
  leave no CLAIM line.

Bottom line: M-A and M-B fixed exactly as the review prescribed (name-based rocm parse + raw output +
first-window confirmation; mode_ple's combined verdict + named sub-check failures), all five nits fixed
(N4/N5's report halves committed at `ac1f8f108`/`6d8e1bf7d`, the driver halves untracked by design), the
two dry outputs that legitimately changed updated, every CPU-only check re-run green (py_compile, the 30
dry runs one at a time, the five-test unit file ALL OK, the tidy red over exactly the three task files),
the GPU list above is the manager's, and the merge drops the three task files.

---

# Round 3 - REVIEW-RESULT.md's third pass (verdict FIX-FIRST: M-1 + four nits - all fixed)

The third review pass cleared rounds 1 AND 2 in full (every finding re-verified at the code sites, the
fix rounds' records called honest, the 30 dry runs and the five unit tests re-run green) and found ONE
NEW MEDIUM on a real-run path the dry runs cannot reach - M-1, Paul's GPU-1 recheck's "stop once more"
being a dry-run no-op - plus four nits (N-1..N-4, "none blocking").  All five are fixed here.  Same
commit structure as rounds 1-2: the nine drivers, `common.py`, `RUN.md`, the fakes and the test file
stay under `scratch/rc135-cardplan/`, untracked BY DESIGN (the plan's "not in git"; `.gitignore:22
scratch/`; `tools/test_repo_tidy.py`'s `^scratch/` rule - force-adding them would break all three, as
this file's round-1 section said), so the driver fixes carry NO commits of their own and every fix of
this round is in those untracked files; the committed record is this file.  The review's own bottom line
prescribes exactly this shape ("Fix that (and the nits at the coder's discretion), re-run the CPU-only
checks above, and this is a MERGE").  No GPU anything in this run either: no CUDA/HIP binary, no engine,
no nvidia-smi, no rocm-smi - the M-1 path is unit-tested with the GPU query and the stop faked, not a
live query.  No attribution lines.

## M-1 - Paul's GPU-1 recheck's "stop once more" never stopped - FIXED

`scratch/rc135-cardplan/common.py`, `paul_gpu1_recheck`: the recovery path called `p40_stop(True)` - and
`p40_stop`'s ONLY parameter IS `dry` - so on Paul's box, when GPU 1 showed over `PAUL_VRAM_MIB` (1024
MiB) at an arm recheck (llama-swap having reloaded production for an in-flight request after the entry
stop), the "stopping it once more" line printed, then `p40_stop(True)` printed "(dry) would stop ONLY
the production Qwen4 server process ..." and killed NOTHING: the recheck re-read GPU 1, the reloaded
production still held its VRAM, and the run ended AWAY (254) with "still shows {used} MiB after one more
stop" - a stop that never happened.  The gate the driver mirrors does the real thing
(`saguaro/q1-int-135b:tools/release_gate.py`'s `_paul_recheck` runs `p40_stop || true` between its two
GPU-1 checks and proceeds when the second is clear); the driver's claim was to mirror that block, and it
contradicted four explicit claims (`drv_qfn_p40.py:16`, `RUN.md`'s Paul line, this file's round-1 M3
entry, `REPORT-rc135-cardplan.md:37-39`) and the driver's own present-tense messages.  It survived three
passes because every check that could catch it read the dry branch's MESSAGE, not the call - and no unit
test touched `paul_gpu1_recheck` at all.

Fix, the review's one word: `p40_stop(dry)` - past the dry branch (which returns before the recheck's
real path), `dry` is False, so this is the REAL stop: the shape `stop_production`'s `p40_stop(self.dry)`
and the gate's `p40_stop || true` use.  The four claims describe the intended behaviour and are true of
the code now; no document needed changing.

Verification, the unit test this path has never had:
`test_review_fixes.py::test_paul_gpu1_recheck_stops_for_real` drives the REAL `paul_gpu1_recheck` with
`paul_gpu1_used`/`p40_stop` faked (no GPU, no server, no card) and asserts on the CALL, not the message
(the review's lesson): over threshold -> the second stop is called with `dry=False` (a REAL stop - the
old `True` fails this assertion) -> GPU 1 cleared -> the recheck PROCEEDS (no exit); still over ->
`SystemExit` with `AWAY_RC` (254); the dry branch stays a plan print (it queries nothing and stops
nothing).  The first-REAL-run check is the manager's (listed at the end): on Paul's box the second stop
must be a real one - a "(dry) would stop" line inside a real window is the bug's signature.

## Nits (all four fixed; none declined)

- **N-1 - FIXED (both modes).** `drv_qfn_t4.py`: `mode_holder` phase B and `mode_repeatable` build the
  `CardServer` DIRECTLY - `serve_arm`'s N2 backstop does not cover them - so a bad `INT_EXE=` surfaced as
  a `wait_ready` RuntimeError traceback, not an early refusal (N2's own rationale verbatim; phase A
  already converts the same failure into a FAIL line).  Each got the review's "one `exe_check` call":
  `C.exe_check(cr, a, cfg, "int-exe", "int-135")` before the `CardServer` build (phase B's sits after
  the dry branch's return, repeatable's after its dry return - both real-mode only, the dry outputs
  untouched).  RUN.md's exe-check bullet updated (the coverage grew; the timing is unchanged, per L8/N2).
- **N-2 - FIXED.** `drv_qfn_p100.py` `mode_kl`: the `p100_kl.py` `is_file` check moved from AFTER the
  three generate runs to BEFORE them (next to the `saguaro-qfn` check, before the `out/` mkdir) - on a dev
  checkout (the tool is int-135-ref-only) the manager used to lose the three 15-25-min runs (RUN.md's own
  figure) before the refusal; the delegated tools check up front (`common.py`'s `delegate`), so this does
  too.  The dry branch returns before both checks - the dry output is unchanged.  The report's "the KL
  mode checks and points" (`REPORT-rc135-cardplan.md:80-81`) was true and stays true; its timing is now
  up front, which is where the sentence reads.
- **N-3 - FIXED (all three parts).** `common.py`:
  (a) `vram_check` now prints the RAW smi output when the guard does NOT fire either - whenever smi
  answered and nothing was called held - so an unencoded shape (or a held card the parse did not
  recognise, M-A's failure mode one shape deeper) is visible at the FIRST window, not only when the
  guard fires; RUN.md's first-mortar-window shape check therefore works even on a clear card.  And when
  NO smi tool answered, the gate's NOTE line prints ("a NOTE, not a verdict" - the docstring's own rule,
  which was previously silent).  Disclosed choice: the raw prints on every real window with a smi answer
  (a superset of the review's "whenever the parse matched nothing"), because distinguishing "parsed, all
  clear" from "matched no shape" would change the parse functions' contract (they return `[]` for both,
  and the M-A unit test pins that API) for a few lines of once-per-window stderr - the superset serves
  the nit's stated purpose ("surface an unencoded shape at the first window either way") with no contract
  churn.
  (b) The wide-shape total column is now the LAST non-Used `/Memory/` column - the gate's awk takes the
  last; the first diverged from it under 3+ Memory columns (identical on the expected two-column shape;
  the M-A unit test's shapes are unchanged and green).
  (c) The metric-names comment block above `ROCM_TOTAL_NAMES` now says "the LAST /Memory/ column is
  total".
- **N-4 - FIXED (all four named paths + the fifth call site they share).** The ask-failure paths
  (`cardrun.ask` raises `RuntimeError` on HTTP, `URLError` - an `OSError` - on connection) used to
  propagate as tracebacks; each now ends in the house's FAIL line ("shape, not safety" - the window
  still restores, the rc was already correct):
  - `measure_arm`'s loops - fixed AT the function, as a wrapper: the body moved to `_measure_arm` and the
    public `measure_arm` catches `(RuntimeError, OSError)` and re-raises `SystemExit("FAIL: the <arm>
    arm's measurement died: ...")` - the house's FAIL line as a clean stop (no traceback, rc 1), the
    window restoring and `main()`'s sweep stopping the arm's server.  This is `two_chat`'s L2 shape (the
    accepted round-1 precedent for a request dying mid-measurement).  The wrapper covers EVERY caller -
    `run_ab`, `run_switch_ab`, AND `drv_ik2_amd.py`'s rdna mode (`drv_ik2_amd.py:149` calls
    `measure_arm` directly - a fifth site the review's list did not name; the list's "measure_arm's
    loops" IS this code).  Disclosed choice: on this path the mode's combined verdict does not print (the
    run stops mid-way, as L2's SystemExit always did); the alternative - catching at each caller,
    continuing to the other arm, ending on the mode's verdict - would touch `run_ab`/`run_switch_ab`'s
    grading logic (H1's gate, the review's most-tested code) for a shape nit.  The H1/M-B unit tests
    replace `measure_arm` wholesale and are unaffected (re-run green).
  - `mode_repeatable` (`drv_qfn_t4.py`): an `except (RuntimeError, OSError)` clause on the existing
    try - FAIL line + `verdict(False)` as the mode's last line (a failed start/wait_ready converts too,
    consistent with holder phase A's RuntimeError catch).
  - `mode_ep` (`drv_ds4_t4.py`): the answer request (`model_id` + `ask_greedy` + `answer_of`) wrapped -
    FAIL line + `ok = False`; the EP line's verdict above stands and the mode's own combined verdict
    stays the LAST line.
  - bl37b's on-arm loop (`drv_ik2_p40.py`): `model_id` + the three-prompt loop wrapped - FAIL line +
    `ok = False`; the KL (the mode's actual gate, its own server) still runs and the combined verdict
    ends the mode.

## The dry outputs: all 30 byte-identical

Every fix of this round sits on a real-mode-only path (M-1 past the recheck's dry branch; N-1/N-2 after
the modes' dry returns; N-3 inside `vram_check`, which dry skips with one line; N-4 around requests that
dry never makes), so the `dry/` baselines are untouched - the re-run diffs clean with no baseline update
(this round, unlike round 2's two legitimate changes).  No `out/` folder exists afterwards (dry writes
nothing); no test-status files left.

## Verification (CPU-only; no GPU anything)

- `python -m py_compile` over `common.py` + the nine drivers + the test file: rc=0.
- `scratch/rc135-cardplan/test_review_fixes.py`: ALL OK - now SIX tests.  Rounds 1-2's five re-run green
  unchanged (H1's verdict both cases, M-A's rocm parse over all three shapes, M-B's ple verdict path,
  M1's claim release, M2's main() sweep); one added for this round: `test_paul_gpu1_recheck_stops_for_real`
  (M-1 above - the real `paul_gpu1_recheck`, the GPU query and the stop faked, asserted on the call).
- The 30 dry runs re-run ONE AT A TIME (`scratch/rc135-cardplan/dry-recheck.sh`, the same harness the
  review used): 29 rc=0 ending in their PASS line + `ik2_t4 bl37b` rc=1 BY DESIGN (the loud Pascal-only
  refusal); `diff -rq dry/ dry-recheck/` clean - byte-identical, no baseline update needed.
- `tools/test_repo_tidy.py`: red over EXACTLY the three tracked task files - `FIX-REPORT.md`,
  `REPORT-rc135-cardplan.md`, `REVIEW-RESULT.md` (its TASK regex) - the disclosed house pattern,
  unchanged by this round; the merge commit drops all THREE and re-runs the tools suite after the drop,
  so the red is not a surprise.

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order - the 30 real modes, each one window: mangonel
(qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by design, mm3
ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile, ik2
compile/bl37b/ab), the P100 host (qfn build/kernels/kl/serve/arms).  The first-real-run checks now in
the manager's hands, from all three rounds:

- **Paul's modes (M-1, this round)** - the recheck's second stop must be a REAL stop: the first window
  where GPU 1 shows >1024 MiB at an arm recheck must print the stop line, kill the production pid, and
  either proceed (cleared) or AWAY (still held).  A "(dry) would stop" line inside a real window is the
  bug's signature.
- **mortar's first window (M-A + N-3)** - confirm the rocm-smi CSV shape on the box against the RAW
  output the fail-fast prints: with N-3 it prints on EVERY real window (guard fired or not, shape
  recognised or not), so the check works even on a clear card; and a NOTE prints when no smi tool
  answers.
- **check 2 (qfn_t4 kvelastic) (H1)** - the grading path's first card run: a missing borrow line must
  FAIL the run (rc 1), not pass.
- **check 11 (glm k4c) (H2)** - the driver claims nothing, the batch script stops saguaro, proves the 58
  granules and removes its own line; watch for the deadlock's absence.
- **check 6 (qfn_t4 ple) (M-B)** - a failing ple_reader ctest must end the mode with a FAIL line, not a
  PASS line.
- **Paul's AWAY (M1)** - his designed exit 254 leaves no CLAIM line (unit-tested; observable only on his
  box).
- **N-4's paths** are real-run-only by nature (a dead request mid-measurement): if one fires on any box,
  its shape is now the FAIL line (the wrapper's or the mode's), never a traceback.

Bottom line: M-1 fixed with the one-word call the review prescribed AND the unit test the path has never
had (asserted on the call, not the message - the blind spot that let it through three passes); all four
nits fixed (N-3's raw-output superset and N-4's wrapper shape disclosed as choices above); every
CPU-only check re-run green (py_compile, the six-test unit file ALL OK, the 30 dry runs byte-identical,
the tidy red over exactly the three task files); the drivers' untracked-by-design state preserved (no
commits of their own - this file is the record, as in rounds 1-2); the GPU list above is the manager's;
the merge drops the three task files and re-runs the tools suite after the drop.

---

# Round 4 - REVIEW-RESULT.md's fourth pass (verdict FIX-FIRST: M-2 + two observations - M-2 fixed, O1 decided and recorded, O2 noted)

The fourth review pass cleared round 3 in full (M-1 + N-1..N-4 re-verified at the code sites, the 30 dry
runs re-executed one at a time byte-identical, the six unit tests re-read against the code they cover) and
found ONE NEW MEDIUM on a real-run path the dry runs cannot reach - M-2, the window's clock unlock being a
dry-run no-op - plus two observations, none blocking (O1 the entry lock's fail-fast, O2 the unit file read
not run).  M-2 is fixed here, O1 is decided and recorded, O2 is noted.  Same commit structure as rounds
1-3: the nine drivers, `common.py`, `RUN.md`, the fakes and the test file stay under
`scratch/rc135-cardplan/`, untracked BY DESIGN (the plan's "not in git"; `.gitignore:22 scratch/`;
`tools/test_repo_tidy.py`'s `^scratch/` rule - force-adding them would break all three, as every round's
section said), so the fix carries NO commit of its own and the committed record is this file - the review's
bottom line prescribes exactly this shape ("Fix that (and O1 at the coder's discretion), re-run the
CPU-only checks above, and this is a MERGE").  No GPU anything in this run either: no CUDA/HIP binary, no
engine, no nvidia-smi, no rocm-smi - the M-2 path is unit-tested with the clock command faked, never a live
`llm-gpu-clocks`.  No attribution lines.

## M-2 - the window's clock unlock never ran - FIXED

`scratch/rc135-cardplan/common.py`, BOTH unlock sites - `Window.__exit__` (`:348`) and `Window.__enter__`'s
failed-entry cleanup (`:334`, M1's fix had copied `__exit__`'s shape "exactly" - carrying the same line
into the second site): `run(shlex.split(cmd) + ["unlock"], True, "unlock the clocks")` passed `True` in
`run`'s DRY position (`run`'s second positional parameter IS `dry`, `common.py:102`).  So with the
manager's documented knob (`RUN.md`'s `LOCK_CLOCKS=1`) EVERY REAL window locked the clocks at entry - the
real call at `:320`, `self.dry` False - and at exit printed "[dry] WOULD RUN (unlock the clocks):
sudo -n llm-gpu-clocks unlock" and ran NOTHING, then set `clock_locked = False` regardless: the clocks
stayed locked on the box after the window (mangonel's llama-swap, mortar's saguaro service and Paul's
pinned Qwen4 all then running on locked clocks), and the next window's entry lock (`check=True`, `:320`)
could fail on the already-locked clocks and abort it at entry.  The bug contradicted four explicit claims -
the Window docstring's "exit ALWAYS restores (the trap's promise - however the run ends, pass, fail or
AWAY)" (`common.py:119-121`), the module header's "the window protocol is win4.sh's" (`:14`), this file's
round-1 M1 entry ("the cleanup mirrors `__exit__` exactly (win4.sh's EXIT-trap promise, d80033229's
precedent)" - the `__exit__` it mirrors did not unlock either), and the code's own "# never fatal" comment
(`check=False`'s meaning - the literal `True` landed in the dry position) - and both house shapes the
module mirrors give the clocks back FOR REAL: win4.sh's EXIT-trap `unlock_clocks()` runs `$cmd unlock` in
its cleanup (only `DRY=1` skips; d80033229:175-180, the trap at `:76`), and p40_sweep.sh "gives the clocks
back with -rgc/-rmc when the sweep ends" (`:153`, `:693`, `unlock_clocks` at `:1046`), per card, whatever
the lock took.  It survived four passes for the same reason M-1 survived three: no dry run ever reaches
the line (`LOCK_CLOCKS` is unset in every dry run - re-verified this round: no dry output mentions clocks -
and even set, a dry window's `clock_locked` stays False (`:321`), so the unlock line is dry-unreachable in
both directions), and no unit test entered `__exit__` with `clock_locked` True.  Bounded: opt-in knob only
(default 0), no false PASS, no measurement corrupted, the leak recoverable by hand.

Fix, the review's two words at BOTH sites: `run(shlex.split(cmd) + ["unlock"], self.dry, "unlock the
clocks", check=False)` - `self.dry`, not `True` (a dry window keeps its print; a real window runs it), and
`check=False` for the comment's own "never fatal" (a failed unlock's rc cannot raise and kill the window's
cleanup).  Both sites now carry the identical line; the round-1 M1 entry's "the cleanup mirrors `__exit__`
exactly" is true of the code again.  The except-path site is defensive (nothing in `__enter__` between
`clock_locked = not self.dry` and `return self` can raise, so it is unreachable via `__enter__` alone
today) - it carries the same fix so a future entry step cannot inherit the bug the way M1's copy did.

Verification, the unit test the clock path has never had:
`test_review_fixes.py::test_window_clock_unlock_runs_for_real` drives the REAL `Window.__exit__` on a
real (dry=False) window with `clock_locked = True` and `WIN_CLOCK_CMD` faked with a recording script under
`scratch/` (no GPU, no card, no sudo, no systemctl) and asserts on the CALL, not the message (the shape
M-1's test established - the review's lesson): the fake command REALLY runs with `unlock` (the old `True`
fails this assertion - the script never executes), `clock_locked` resets to False, `__exit__` returns
False, and no "WOULD RUN" line prints in a real window.  Disclosed like the review's own O2: the test was
VERIFIED BY READING + `py_compile` this round, NOT run - the plan names no test module (its only named
test activity is "Dry-run each driver (--dry-run) only") and this run's constraint permits only the
plan-named test modules; the six prior tests are unchanged.  The first-real-run check is the manager's
(listed at the end).  `RUN.md`'s `LOCK_CLOCKS=1` line now says the window gives the clocks back at exit
(the manager-facing contract; untracked with the drivers).

## Observations (both recorded; one decided, one noted)

- **O1 - KEPT as fail-fast, decided and recorded.** The entry clock lock stays `check=True` (`:320`): a
  failed `sudo -n llm-gpu-clocks lock` raises and the window dies at entry (M1's cleanup releases the
  claim + production - fail-safe), where win4.sh continues unlocked ("the clock lock failed - the run is
  NOT clock-locked", d80033229:172) and p40_sweep.sh likewise ("the sweep runs unlocked", `:1028`).  The
  review called fail-fast defensible and left it to the coder; the decision: `LOCK_CLOCKS=1` is the
  manager's explicit opt-in for clock-stable, comparable measurement - silently continuing unlocked would
  produce numbers nobody asked for and silently poison the comparability the knob exists for - and the
  abort only bites when the knob is set AND sudo fails.  The review's own re-run case (the previous window
  leaving the clocks locked, making the next entry lock fail on them) is M-2's leak: the unlock fix above
  removes its source, which is why the fix is the unlock, not the lock.
- **O2 - noted, applied here too.** The review read the six unit tests rather than running them under the
  plan-named-only constraint; this round's seventh (M-2's) follows the same shape and is disclosed the
  same way above (read + `py_compile`, not run).  If the manager's merge pass runs the file, all seven
  should be green: the six re-read green by the review this round, the seventh's logic re-read at the code
  sites above.

## The dry outputs: all 30 byte-identical

The fix sits on a real-mode-only path: a dry window's `clock_locked` never becomes True (`:321`), and with
`LOCK_CLOCKS` unset - as in every baseline dry run - the knob's block is never entered at all, so neither
the lock nor the unlock line can appear; the `dry/` baselines are untouched, no baseline update (as rounds
3).  Re-verified: an extra dry run with `LOCK_CLOCKS=1` set (`drv_qfn_t4 ab`, `scratch/rc135-cardplan/
lockclocks-dry.out`) exits rc=0 with the lock's WOULD RUN line and no unlock attempted (a dry window's
`clock_locked` stays False) - the knob's dry path is intact after the edit.  No `out/` folder exists
afterwards (dry writes nothing); no test-status files left.

## Verification (CPU-only; no GPU anything)

- `python -m py_compile` over `common.py` + the nine drivers + the test file (eleven files): rc=0.
- The 30 dry runs re-run ONE AT A TIME into `scratch/rc135-cardplan/dry-round5/` (the same harness shape
  as `dry-recheck.sh`): 29 rc=0 each containing its PASS line + `ik2_t4 bl37b` rc=1 BY DESIGN (the loud
  Pascal-only refusal, its message the last line); `diff -rq dry/ dry-round5/` clean - byte-identical, no
  baseline update needed; no dry output mentions clocks (grep rc=1 - the review's verification re-run).
- The extra `LOCK_CLOCKS=1` dry run above.
- `test_review_fixes.py`: NOT run this round - the plan names no test module, and this run's constraint
  permits only the plan-named test modules (the review's O2's constraint, applied here too); the new test
  is `py_compile`d and verified by reading (M-2's entry above), the six prior tests untouched.
- `tools/test_repo_tidy.py`: not run (same constraint); its red is unchanged in substance - the drivers
  stay untracked (the `^scratch/` rule) and the set of tracked task files is unchanged (this file, the
  report, the review's file): the merge commit drops all THREE and re-runs the tools suite after the
  drop, so the red is not a surprise.

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order - the 30 real modes, each one window: mangonel
(qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by design, mm3
ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile, ik2
compile/bl37b/ab), the P100 host (qfn build/kernels/kl/serve/arms).  The first-real-run checks now in the
manager's hands, from all four rounds, M-2's first:

- **M-2's first-real-run check - NEW this round**: the first `LOCK_CLOCKS=1` window on any box must END
  with a REAL clock unlock - win4.sh's "clocks restored" shape, never a "[dry] WOULD RUN (unlock the
  clocks)" line at the exit - and the box's clocks must be unlocked afterwards.  Until this fix, expect
  the clocks to stay locked after EVERY such window, and the next window's entry lock to possibly abort
  on the already-locked clocks (O1's fail-fast).
- **Paul's modes (M-1)** - the recheck's second stop must be a REAL stop: the first window where GPU 1
  shows >1024 MiB at an arm recheck must print the stop line, kill the production pid, and either proceed
  (cleared) or AWAY (still held).  A "(dry) would stop" line inside a real window is the bug's signature.
- **mortar's first window (M-A + N-3)** - confirm the rocm-smi CSV shape on the box against the RAW
  output the fail-fast prints: it prints on EVERY real window (guard fired or not, shape recognised or
  not), so the check works even on a clear card; and a NOTE prints when no smi tool answers.
- **check 2 (qfn_t4 kvelastic) (H1)** - the grading path's first card run: a missing borrow line must
  FAIL the run (rc 1), not pass.
- **check 11 (glm k4c) (H2)** - the driver claims nothing, the batch script stops saguaro, proves the 58
  granules and removes its own line; watch for the deadlock's absence.
- **check 6 (qfn_t4 ple) (M-B)** - a failing ple_reader ctest must end the mode with a FAIL line, not a
  PASS line.
- **Paul's AWAY (M1)** - his designed exit 254 leaves no CLAIM line (unit-tested; observable only on his
  box).
- **N-4's paths** are real-run-only by nature (a dead request mid-measurement): if one fires on any box,
  its shape is the FAIL line (the wrapper's or the mode's), never a traceback.

Bottom line: M-2 fixed with the review's two words at BOTH sites the review named (`self.dry` +
`check=False`) AND the unit test the clock path has never had (a real `Window.__exit__`, the clock command
faked, asserted on the call - the shape M-1's test established; read + `py_compile`, not run, under the
plan-named-only test constraint - disclosed like the review's O2); O1 kept as fail-fast, decided and
recorded with its reason (the manager's opt-in knob; M-2's fix removes the re-run case's source); the 30
dry outputs re-run byte-identical one at a time, the `LOCK_CLOCKS=1` dry path re-checked; the drivers'
untracked-by-design state preserved (no commits of their own - this file is the record, as in rounds
1-3); the GPU list above is the manager's, M-2's check first; the merge drops the three task files and
re-runs the tools suite after the drop.