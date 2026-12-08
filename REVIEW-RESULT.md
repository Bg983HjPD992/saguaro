# REVIEW-RESULT - rc135-cardplan (local agent review, round 4 - over the round-3 fix round)

**Verdict: FIX-FIRST.**

Round 3 (`REVIEW-RESULT.md` as it stood before this round, verdict FIX-FIRST: M-1 + N-1..N-4) is fully
discharged - every finding is fixed in the drivers and verified below, and the round-3 claim "all 30 dry
outputs byte-identical" re-verified by re-running the 30 dry runs one at a time (`diff -rq` clean against
`scratch/rc135-cardplan/dry/`). The diff (`ec20e9978..HEAD`, now 11 commits) adds `REPORT-rc135-cardplan.md`
+ `FIX-REPORT.md` + the round-3 `REVIEW-RESULT.md` and nothing else: no product code, no tests, no
`serve/qfn_engine.py`, so the repo's runtime behaviour is unchanged at the git level and the
feature-OFF-unchanged item is satisfied trivially there. But this round's own pass over the deliverable -
the nine card drivers under `scratch/rc135-cardplan/` (untracked by design) - finds one NEW MEDIUM on a
real-run path the dry runs cannot reach: **the window's clock unlock is a dry-run no-op**
(`scratch/rc135-cardplan/common.py:334` and `:348` - `run(..., True, "unlock the clocks")` passes `True` in
the `dry` position, so with `LOCK_CLOCKS=1` every real window locks the clocks at entry (`common.py:320`,
the real call) and never unlocks them at exit: the clocks stay locked on the box after the window, and the
exit prints a self-contradictory "[dry] WOULD RUN (unlock the clocks)" line on a real box). It contradicts
the Window docstring's "exit ALWAYS restores" promise, the win4.sh and p40_sweep house shapes the module
mirrors (both really unlock), and the code's own "# never fatal" comment - the same class as round 3's M-1
(a claimed real action that is a dry no-op), and it survived four passes for the same reason: no dry run
ever reaches it and no unit test touches the clock path. It is a two-word fix at two sites. Everything else
is MERGE-grade.

Method: static review + the plan's named activity re-run + the report's named CPU-only test read. No GPU
anything: no CUDA/HIP binary, no engine, no nvidia-smi, no rocm-smi. Re-run here (CPU-only, one at a
time): the 30 `--dry-run` outputs re-executed one at a time and diffed against `scratch/rc135-cardplan/dry/`
(byte-identical; 29 rc=0 ending in their PASS line + `ik2_t4 bl37b` rc=1 by design; no `out/` folder after;
no test-status files); `py_compile` over all ten driver files + the test file (rc=0).
`scratch/rc135-cardplan/test_review_fixes.py` was VERIFIED BY READING, NOT RUN, this round: the plan names
no test module (its only named test activity is "Dry-run each driver (--dry-run) only", and this run's
constraint permits only the plan-named test modules) - its six tests were re-read against the code they
cover and each maps to a real fix (see below). Every claim below was checked against this worktree and the
`saguaro/int-135` / `saguaro/q1-int-135b` refs.

## Round-3 findings: all verified fixed

- **M-1 (Paul's GPU-1 recheck's "stop once more" was a dry-run no-op)** - FIXED. `common.py:546` now calls
  `p40_stop(dry)` - and past the recheck's dry branch (`common.py:534-537` returns) `dry` IS False, so the
  second stop is the REAL one: the shape `stop_production`'s `p40_stop(self.dry)` (`common.py:231`) and the
  gate it mirrors use - `saguaro/q1-int-135b:tools/release_gate.py`'s `_paul_recheck` re-verified this
  round: it runs the real `p40_stop || true` between its two GPU-1 checks and proceeds when the second is
  clear, AWAY 254 when still held - exactly the driver's new shape (`common.py:538-551`). The four claims
  it contradicted (`drv_qfn_p40.py:16`, RUN.md's Paul line, FIX-REPORT's M3 entry, REPORT:37-39) are true
  of the code now. The unit test the path has never had is present and correct by reading:
  `test_review_fixes.py::test_paul_gpu1_recheck_stops_for_real` (`test_review_fixes.py:141-182`) drives the
  REAL `paul_gpu1_recheck` with `paul_gpu1_used`/`p40_stop` faked and asserts on the CALL, not the message
  (the round-3 lesson): over threshold -> `calls == [False]` (a REAL stop - the old `p40_stop(True)` fails
  this assertion); cleared -> proceeds; still held -> `SystemExit(AWAY_RC)`; the dry branch queries and
  stops nothing. The first-real-run check is the manager's (listed below).
- **N-1 (the exe check missed the two modes that build `CardServer` directly)** - FIXED.
  `drv_qfn_t4.py:167`: holder phase B now `C.exe_check(cr, a, ctx["cfg"], "int-exe", "int-135")` before the
  `CardServer` build (`:168`), after the dry branch's return; `drv_qfn_t4.py:397`: the same call in
  `mode_repeatable` before its `CardServer` (`:398`), after its dry return (`:391`). Both real-mode only -
  the dry outputs are untouched (re-verified byte-identical). RUN.md:144-149 carries the grown coverage.
- **N-2 (the P100 KL tool check ran after the three generate runs)** - FIXED. `drv_qfn_p100.py:141-147`:
  the `p100_kl.py` `is_file` check now sits next to the `saguaro-qfn` check (`:139`), BEFORE the `out/`
  mkdir (`:148`) and the runs loop (`:151`) - on a dev checkout the refusal costs seconds, not the three
  15-25-min runs. The dry branch returns at `:135-138` before both checks (the dry output unchanged -
  re-verified byte-identical), matching FIX-REPORT's "the dry branch returns before both checks".
- **N-3 (the raw rocm-smi output printed only when the guard fired; the wide total column; the silent
  no-smi case)** - FIXED, all three parts. (a) `common.py:304-307`: `vram_check` prints the RAW smi output
  when the guard does NOT fire either (whenever smi answered), so an unencoded shape is visible at the
  FIRST window even on a clear card; `common.py:308-310`: when no smi tool answers, the gate's NOTE prints
  ("a NOTE, not a verdict" - the docstring's own rule, no longer silent). The superset choice (raw prints
  on every real window, not only when the parse matched nothing) is disclosed at FIX-REPORT:455-460 with
  the reason (the parse functions' contract, which the M-A unit test pins, is untouched). (b)
  `common.py:390-391`: the wide-shape total column is now the LAST non-Used `/Memory/` column
  (`mem[-1]`) - the gate's awk's shape (identical on the expected two-column shape; the M-A unit test's
  shapes unchanged and consistent with it). (c) the metric-names comment (`common.py:361-365`) says "the
  LAST /Memory/ column is total".
- **N-4 (the ask-failure paths ended as tracebacks)** - FIXED, all four named paths + the fifth site. The
  `measure_arm` wrapper (`common.py:761-771`): the body moved to `_measure_arm`, the public function catches
  `(RuntimeError, OSError)` and re-raises `SystemExit("FAIL: the <arm> arm's measurement died: ...")` -
  two_chat's L2 shape, and it covers EVERY caller: `run_ab` (`common.py:1067`), `run_switch_ab`
  (`common.py:1146`) AND `drv_ik2_amd.py:149`'s rdna direct call (the fifth site FIX-REPORT:474-477
  discloses). `mode_repeatable` (`drv_qfn_t4.py:410-414`): `except (RuntimeError, OSError)` -> FAIL line +
  `verdict(False)` as the mode's last line. `mode_ep` (`drv_ds4_t4.py:139-142`): the answer request wrapped
  -> FAIL line + `ok = False`, the mode's combined verdict stays last (`drv_ds4_t4.py:151-152`). bl37b's
  on-arm loop (`drv_ik2_p40.py:115-118`): wrapped -> FAIL line + `ok = False`, the KL (the mode's actual
  gate) still runs and the combined verdict ends the mode (`drv_ik2_p40.py:130-132`). The disclosed choice
  (the wrapper's path stops the run without the mode's combined verdict - L2's standing shape) is honest
  and the H1/M-B unit tests replace `measure_arm` wholesale, unaffected.

## New finding (this round)

### M-2. The window's clock unlock never runs - it is a dry-run no-op - `scratch/rc135-cardplan/common.py:334` and `:348`

`Window`'s clock handling, the `LOCK_CLOCKS=1` knob RUN.md:10-11 documents for the manager ("`LOCK_CLOCKS=1`
locks clocks"):

- The ENTRY lock is real: `common.py:318-321` - `run(shlex.split(cmd) + ["lock"], self.dry, "lock the
  clocks (LOCK_CLOCKS=1)")` with `self.dry` False in a real window, and `self.clock_locked = not self.dry`.
- The EXIT unlock is NOT: `common.py:346-349` (`__exit__`) and `common.py:332-335` (`__enter__`'s failure
  path - M1's cleanup "mirrors `__exit__` exactly", FIX-REPORT:62, and copied the same line) both call
  `run(shlex.split(cmd) + ["unlock"], True, "unlock the clocks")   # never fatal`. `run`'s second positional
  parameter IS `dry` (`common.py:102`), so `True` makes the call a dry print: in a REAL window the exit
  prints "[dry] WOULD RUN (unlock the clocks): sudo -n llm-gpu-clocks unlock" and returns without running
  anything, then sets `self.clock_locked = False` regardless. The clocks stay locked.

The intended shape is visible in the comment itself - "# never fatal" is `check=False`'s meaning ("run it,
never die on failure"), but the literal `True` landed in the `dry` position. The house's own two
clock-locking tools both give the clocks back FOR REAL, and the module claims to mirror them:

- win4.sh (`d80033229`, the protocol this Window rebuilds): `unlock_clocks()` runs `$cmd unlock && echo
  "clocks restored"` in the EXIT-trap cleanup - only `DRY=1` skips (`win4.sh:175-180`, the trap at `:76`,
  the lock at `:167-173`).
- p40_sweep.sh (the house sweep, same knob's shape): "gives the clocks back with -rgc/-rmc when the sweep
  ends" (`p40_sweep.sh:153`), "the sweep gives them back itself if it locked" (`:693`), `unlock_clocks()`
  at `:1046` - per card, whatever the lock took.

What it contradicts, explicitly: the Window docstring - "Enter claims the cards and clears production;
exit ALWAYS restores (the trap's promise - however the run ends, pass, fail or AWAY)" (`common.py:119-121`);
the module header's "the window protocol is win4.sh's" (`common.py:14`); FIX-REPORT:62's "The cleanup
mirrors `__exit__` exactly (win4.sh's EXIT-trap promise, d80033229's precedent)" - the cleanup mirrors a
`__exit__` that itself does not unlock; and the code's own "# never fatal" intent.

Behaviour on the box: with `LOCK_CLOCKS=1` (the manager's documented knob for clock-stable measurement),
EVERY real window on ANY host locks the clocks at entry and leaves them locked at exit - a persistent
state change on a production box (mangonel's llama-swap, mortar's saguaro service and Paul's pinned Qwen4
all then run on locked clocks) that nothing in the driver gives back, visible only as a self-
contradictory "[dry] WOULD RUN (unlock the clocks)" line at the end of every real window. The next window's
entry lock may also fail on the already-locked clocks - and the lock's `run` is `check=True`
(`common.py:320`), so that failure aborts the window at entry (fail-safe: M1's cleanup releases the claim -
see O1 below). Bounded: opt-in knob only (default 0 - `knob("LOCK_CLOCKS", 0)`, `common.py:318`), no false
PASS, no measurement corrupted, the leak recoverable by hand (`sudo -n llm-gpu-clocks unlock`). Severity
MEDIUM, consistent with rounds 2-3's M-A/M-B/M-1 (real-run path, dry runs cannot reach, contradicts
explicit claims).

Why it survived four passes: the dry runs cannot show it - `LOCK_CLOCKS` is unset in every dry run (verified:
no dry output mentions clocks at all), and even set, a dry window's lock is a print and `clock_locked`
stays False (`common.py:321`), so the unlock line is dry-unreachable in both directions; no unit test
touches the clock path (the six tests cover the switch verdict, the rocm parse, mode_ple's verdict,
`paul_gpu1_recheck`, the failed entry's CLAIM release and main()'s sweep - none enters `__exit__` with
`clock_locked` True); and M1's fix copied `__exit__`'s shape into `__enter__`'s except path, carrying the
bug into the second site without anyone re-reading the line. Fix: at BOTH sites
(`common.py:334`, `common.py:348`) `run(shlex.split(cmd) + ["unlock"], self.dry, "unlock the clocks",
check=False)` - `self.dry`, not `True` (a dry window keeps its print; a real window runs it), `check=False`
for the comment's own "never fatal" (the rc can be printed, not raised); plus a unit test of the unlock
path (a real `Window.__exit__` with the lock/unlock command faked and `clock_locked` True - asserting the
unlock command REALLY runs, the call-not-message shape M-1's test established); plus the first-real-run
check below.

## Observations (this round, none blocking)

- **O1: the entry clock lock aborts the window on failure, where the house shapes continue unlocked.**
  `common.py:320`'s lock `run` is `check=True`, so a failed `sudo -n llm-gpu-clocks lock` raises
  `SystemExit` and the window dies at entry (M1's cleanup releases the claim - safe, but the window is
  lost). win4.sh continues: "the clock lock failed - the run is NOT clock-locked" and runs anyway
  (`d80033229:172`); p40_sweep.sh likewise: "the sweep runs unlocked and its table marks the pairs"
  (`p40_sweep.sh:1028`). Fail-fast is defensible for a knob the manager set for comparability, and the
  abort only bites when `LOCK_CLOCKS=1` AND sudo fails - recorded for consistency, the coder's discretion.
  (With M-2 present the "already locked" case makes this more likely to bite on a re-run - one more reason
  M-2's fix is the unlock, not the lock.)
- **O2: `test_review_fixes.py` read, not run, this round** - disclosed in the method above: the plan names
  no test module, and this run's constraint permits only the plan-named test modules (the dry runs). The
  six tests were re-read against the code: H1's verdict both cases (the real `run_switch_ab`, faked
  serve/measure), M-A's rocm parse over all three house shapes (the real parse functions), M-B's ple
  verdict path (the real `mode_ple`), M-1's recheck (the real `paul_gpu1_recheck`, asserted on the call),
  M1's claim release (the real `Window`), M2's main() sweep (the real `main`). Each exercises the real
  function with fakes only for I/O - they really do cover the grading logic the dry runs cannot reach.
  `py_compile` (a syntax check, not a test module) was re-run: rc=0 over all ten files.

## Verified correct this round (the checklist, item by item)

- **Diff scope**: `git diff ec20e9978..HEAD` = `REPORT-rc135-cardplan.md` + `FIX-REPORT.md` +
  `REVIEW-RESULT.md` (round 3), 11 commits, 1122 insertions / 0 deletions (all three files new in range);
  all Ken Sanislo; no Co-Authored-By / Claude-Session / Assisted-by trailers or text in any message
  (grepped: 0); working tree clean (`git status --porcelain` empty; this review's re-run artifacts stay
  under `scratch/rc135-cardplan/dry-round4/`, gitignored). The drivers/RUN.md/fakes/test stay untracked by
  design (`.gitignore:22 scratch/` - `git check-ignore -v` confirms for the drivers; the plan's "not in
  git" holds, and `test_repo_tidy`'s TASK regex is untouched for them). The house convention for the three
  tracked task files re-verified: `git check-ignore -v --no-index` shows the shared exclude names all three
  (`REVIEW-RESULT.md` at its line 42, `FIX-REPORT.md` at 43, `REPORT-rc135-cardplan.md` at 867) - they were
  force-added past it, the house way, as the report itself says. NOTE for the merge: the merge commit must
  drop all THREE task files and re-run the tools suite after the drop, so `test_repo_tidy`'s red (its TASK
  regex, `tools/test_repo_tidy.py:12`, matches exactly these three) is not a surprise.
- **The fix rounds' records are honest**: `FIX-REPORT.md`'s round-3 section maps M-1 + N-1..N-4 to what
  changed (each mapping re-verified above and at the code sites); the disclosures it makes (N-3's raw-output
  superset, N-4's wrapper shape and the fifth site, the dry outputs untouched) match the code and the
  re-run; the report's claims corrected in earlier rounds (H1/H2 disclosures, N4's kl.py paragraph, N5's
  check-14 disclosure) stand and match the code.
- **The 30 dry runs**: re-executed ONE AT A TIME this round - 29 rc=0, each ending in its PASS line (the
  last verdict line checked per file), `ik2_t4 bl37b` rc=1 BY DESIGN (the loud Pascal-only refusal,
  `drv_ik2_t4.py:49-56`, its message the last line); every re-run output BYTE-IDENTICAL to
  `scratch/rc135-cardplan/dry/` (`diff -rq` clean) - the round-3 "all 30 byte-identical" claim holds and
  the dry path is deterministic; no `out/` folder exists after (dry writes nothing: `common.py:644-645`,
  `1272`, `1336-1337`); no test-status files left.
- **`py_compile`**: rc=0 over `common.py` + the nine drivers + `test_review_fixes.py`.
- **Locks**: the flock is acquired ONCE per window (`common.py:153-163`, `LOCK_EX|LOCK_NB` retry loop on a
  dedicated fd), held for the window, released on EVERY path including a failed `__enter__`
  (`common.py:325-339` -> `release()` at `:184-205`, which also unlocks the fd); no nested acquire of a
  non-reentrant lock anywhere in the drivers or `cardrun` (grepped: `fcntl` appears only in `Window.claim`/
  `Window.release`); `two_chat`'s `Barrier` is not a lock and its threads take none; the k4c batch script
  takes no flock of its own (re-verified against the ref's script - its protocol is the line-wait at
  `k4c_glm_start_batch.sh:255`, `while grep -E '^(CLAIM|BUSY|WAIT) ' "$STATUS" | grep -qv 'normal use'`),
  and the driver writes no line around it (H2's fix - the dry output's "no claim of my own" re-verified),
  so the two protocols cannot meet.
- **Threads / stdout interleaving**: `two_chat`'s two threads print nothing (`common.py:737-745`; they
  write disjoint list slots and `errors.append` - GIL-atomic); every driver `print` is main-thread with
  `flush=True` (`common.py:98-99`); server/engine output goes to the log files, not stdout
  (`cardrun.py:320-323` - stdout AND stderr to serve.log; the engine log is the engine's own); delegated
  batch scripts run single-threaded with their output passed through. No interleave hazard.
- **Generated file**: `serve/qfn_engine.py` untouched (0-byte diff in range - re-verified); no driver
  references it (grepped: only the reports' disclosures mention it); the file self-declares "This file is
  the source: edit it directly" (`serve/qfn_engine.py:3`) in this tree - the generator rule is not engaged
  and nothing touches it.
- **Feature-OFF unchanged**: at the git level nothing runs differently (no product code in the diff). In
  the drivers: the off arms name their off values EXPLICITLY (`common.py:1138` - the switch A/B's arms
  tuple, "off_value" never unset; `drv_ik2_amd.py:53-54` RDNA_OFF names all six `=0`, the L-b rule;
  `drv_ik2_p40.py:71` bl37b's off arm `SAGUARO_IK2_ATTN_ROWS=0` named, `:100-104` the on arm naming
  `SAGUARO_IK2_PASCAL_ATTN=1` too - `attn_rows_on()` re-verified against the ref's `ik2_pascal.cu:891-896`:
  it requires BOTH the rows switch set non-zero AND `env_on("SAGUARO_IK2_PASCAL_ATTN")`), the template's
  identity gate requires the int binary's defaults to match dev token-for-token (`common.py:1084-1091`),
  holder phase B checks production's shape is unchanged on a free card (`drv_qfn_t4.py:177-185` - a
  "reserving" line on the free-card run is a FAIL), and a test run never touches the install's files
  (deep-copied config, its own log/session folders, `api_key` dropped - `cardrun.py:91-95`, the pop at
  `:95`).
- **Tests really exercise the change**: the unit tests cover the grading logic the dry runs cannot reach
  (read, not run - O2's disclosure; each maps to a real fix above); the 30 dry runs cover the plumbing
  (re-run, byte-identical); the ctest modes fail loudly on a test the build does not carry
  (`common.py:868-876`, the glm-hc3 N1 shape). The ctest names the modes reference exist where the
  manager's build will have them (re-verified this round): `native_expert_parity_q5_0_offset` on the
  int-135 ref (`engines/qfn/CMakeLists.txt:2513` - absent from dev, correct, it is bs1p1's test, and a
  wrong build gets the loud refusal), the `q4_K_q5_0`/`q5_0_q8_0` synthetic pairs on dev
  (`engines/qfn/CMakeLists.txt` - the driver's regex `native_expert_parity_(q4_K_q5_0|q5_0_q8_0)` matches
  the generated names), `ple_reader_selftest` / `ple_reader_stress` on dev
  (`engines/qfn/CMakeLists.txt:1607`/`:1614`), `ik2_attn_rows_test` / `ik2_rdna_iq_test` /
  `ik2_rdna_pf_test` / `ik2_rdna_at_test` on the ref (top-level `CMakeLists.txt:1609`/`:1568`/`:1574`/
  `:1580`), `ik2_kernels_test` on both (ref `:178`, dev `:178`).
- **The log lines the modes grep for exist on the int-135 ref** (the build the manager's INT_EXE names;
  re-verified this round): "KV elastic VRAM" (`engines/qfn/src/program/generate.cpp:16048`), "reserving the
  prompt path's own" (`:8111`), "refusing to start - the prompt path cannot run on this card" (`:8095`),
  the rc1 death "device buffers ... do not fit" (`engines/qfn/src/prefill/prefill.cpp:1803` - the driver's
  regex `device buffers.*do not fit` matches the message's shape), "DS4_EP on:"
  (`src/ds4/ds4_model.cu:17591`). The SUMMARY regex is verbatim from `tools/card_tests/p40_sweep.sh:1221-
  1222` (re-diffed this round) and its group indices are right against the ref's format string
  (`generate.cpp:26604-26609`: g[2] read tokens, g[3] read ms, g[4] read tok/s, g[5] generated count,
  g[7] decode tok/s - checked against every use in `measure_arm` / `gen_count`); the regex's optional
  `(?: of \d+)?` covers the cancelled form.
- **The delegated tools' CLIs and homes match** (re-verified this round): `p100_kl.py`, `minp_sweep.sh`,
  `k4c_glm_start_batch.sh` are absent from this (dev) checkout and present on the `saguaro/int-135` ref -
  the drivers' delegate refusal names the ref (`common.py:906-912`); `tools/ik2/kl.py` is on dev and
  byte-identical to the ref's (`git diff saguaro/int-135 HEAD -- tools/ik2/kl.py` empty - re-run; dev's own
  history touches it at `c5debadec`, `fa4a8ba20`), and the driver's refusal text says so
  (`drv_ik2_p40.py:91-96`); `tools/qfn/kl.py build/run/compare` and `tools/ik2/kl.py --gpus --n --arm` are
  on dev; `park_beside.sh --out` as an ARGUMENT (L3's fix - `drv_mm3_t4.py:112` passes it; the dry output
  shows it); `save_restore.py CONFIG --port --tokens --out` (`drv_mm3_t4.py:94-96`); `saguaro.py --setup
  --model --gpus` (`drv_ds4_t4.py:98`). The P100 KL recipe matches the ref's `docs/P100-TESTING.md` section
  3 (Random(7)'s 8192 ids from `randrange(1000, 200000)`, `--max-new 1 --logits-stride 64 --max-context
  16384 --greedy --spec 3 --prefill 2048 --dump-logits`, the off/off2/on arms with
  `SAGUARO_HGEMM_SM60=0 SAGUARO_SELECT_SM60=0`, `p100_kl.py --ref off --test on --floor off2`, the 1.5x-
  floor / 1e-3-nats PASS) - verified in round 3, the driver's lines unchanged since (`drv_qfn_p100.py:126-
  134,154-168`).
- **Paul's block mirrors the gate** - M-1's fix aside (now fixed too): the same `P40_LOG`/`P40_CFG`
  constants; the idle check's `find -mmin -5` loop, 40x15 s then AWAY 254 (`common.py:476-495`); the prod
  stop is pgrep on the config name, the beta install excluded by `/proc/<pid>/cmdline`, SIGTERM -> 45x2 s
  wait -> -9 (`common.py:498-528`) - re-verified this round: NO systemctl on host "paul" (the systemctl
  calls are only in the mangonel/mortar branches, `common.py:220-256`) and no llama-swap unload API
  anywhere (grepped - the only "unload" hits are the docstrings' "never" claims); `paul_guard` refuses any
  config that does not name GPU 1 exactly (`common.py:564-574`); `CUDA_DEVICE_ORDER=PCI_BUS_ID` is set per
  arm on host "paul" (`common.py:1002-1003`). No self-kill path: the driver's test servers run as `python
  -m serve.server --config <out>/config.json` - a different spelling from p40_stop's pattern
  `serve/server.py.*<cfg>` (the pattern needs the literal slash form AND the P40 config name; the test
  config is `config.json` under `out/`) - and every recheck runs before an arm's server starts and after
  the previous arm's is stopped (`common.py:1007-1012` vs the arm loops' finallys). The plan's four P40
  items (GPU 1 only, `CUDA_DEVICE_ORDER=PCI_BUS_ID`, the idle check on his server log, never the unload
  API) are all in the window.
- **The window protocol** mirrors win4.sh's (`d80033229`, re-checked this round): the CLAIM check+write one
  step under flock held for the whole window (`common.py:142-174`), `--dry-run` performs no
  flock/write/systemctl/clock/sudo call at all (the dry outputs show every action as WOULD), cleanup kills
  only this run's servers (`cardrun.stop`'s port-owner sweep, `cardrun.py:351-376`). The stale-claim
  reasoning is sound: holding the flock means no live window can be mid-claim, so a line found after
  acquisition is by definition stale (`common.py:164-170`). The default `--out` passes `out_guard` on a
  checkout (no `saguaro-*.json` at the repo root - re-verified by listing; the guard walks the ancestors,
  `common.py:607-618`).
- **`cardrun`'s API surface is complete** for every call the drivers make (re-verified against
  `tools/card_tests/cardrun.py` this round: `family_of` `:64`, `test_config` `:91` with the `api_key` pop
  `:95`, `raise_context` `:152`, `kv_streaming_guard` `:142`, `ask` `:219`, `answer_of` `:232`, `model_id`
  `:263`, `tokenize_count` `:268`, `CardServer` `:296` with `start` `:310` / `read_engine_log` `:332` /
  `wait_ready` `:336` / `stop` `:351`, `verdict` `:426`); `CardServer.start` runs `python -m serve.server`
  with `cwd=ROOT` = the checkout the drivers resolved (`cardrun.py:46`, `:320-323`) - both arms share this
  checkout's server, the engine binary the only difference, as claimed; `wait_ready` returns at once when
  already ready (mode_ep's second call is harmless); `read_engine_log` reads from the run's mark, so a
  re-run over the same `--out` cannot pass on a previous run's lines (`cardrun.py:305-308`, `:330-334`);
  `CardServer.stop` is safe on a never-started server (`proc is None` -> return, `:356-357`) and safe to
  call twice (the port-owner sweep re-runs harmlessly) - the M2 sweep's no-coordination claim holds; the
  `sys.path` insert of `tools/card_tests` shadows no stdlib module (checked in round 3, unchanged); the
  fake configs' families read correctly through `family_of` (saguaro-mm3 -> minimax, saguaro-ds4 ->
  deepseek, saguaro-qfn -> qfn, saguaro-ik2 -> ik2, saguaro-glm -> glm via the fallback - re-read).
- **No paths outside the repo, no secrets**: the code reads only its config, `--out` and `--repo`; the
  absolute paths the drivers name are the card-box protocol files (`/tmp/gpu-status{,.lock}`,
  `/tmp/mangonel.hold`, Paul's log `/opt/llm/saguaro/...log`, the `/proc/<pid>` reads) or the plan's own
  `/data/llm/saguaro-rc-vram/scratch/holder.py` as HOLDER_CMD's default (`common.py:929` - the plan names
  the path, the rc-vram box its CLI) - all overridable knobs, all re-grepped this round; the committed
  reports mention out-of-repo paths only as disclosure. No keys or tokens anywhere (the only `api_key` hits
  are the code that drops it - `cardrun.py:95`; the fakes carry none; the reports and drivers grepped).
- **The 18-item list** (`saguaro/int-135:REPORT-int-135.md`, items 0-17 - the local copy at
  `scratch/rc135-cardplan/REPORT-int-135-ref.md` re-read): checks 0-13 and 15-16 are implemented by the
  nine drivers (the report's table and RUN.md's order match the modes; the driver table's nine
  engine/host pairs - qfn on mangonel/P40/P100, ik2 on mangonel/P40/mortar, mm3 on mangonel, glm on mortar,
  ds4 on mangonel - are the plan's "one driver per engine/host"); check 14 is docs-only (disclosed,
  `REPORT-rc135-cardplan.md:206-212` + RUN.md:37-40); check 17 is the tools suite, manager-side (disclosed,
  `REPORT-rc135-cardplan.md:203-205`). RUN.md carries the plan's three required sections: the order
  (mangonel -> mortar -> Paul's P40 -> the P100 host), the expected wall time per window (the <= 15 min
  budget, the modes that may run over named), and what PASS means per mode.
- **The plan's own requirements, item by item**: "dev vs int-135 binaries, solo + 2 chats tok/s, a 32K
  read, greedy-token match where a branch claims exactness" - the `run_ab` template (`common.py:1030-1112`:
  both arms back to back, the same `serve.server`, the engine binary the only difference; warm-up, solo with
  the three fixed greedy prompts, the 2 chats, the 32K read, the hash match, the tok/s table reported never
  decided); "the VRAM-holder check for qfn-prompt-reserve" - the holder mode's three phases
  (`drv_qfn_t4.py:77-193`); "the P40 items" - Paul's block (above); "windows via win3.sh/win4.sh with
  CLAIM + production stop + restore, <= 15 min each" - the Window (`WINDOW_BUDGET_S` default 900,
  `common.py:66`, the over-budget warning at `:353-357`); "DO NOT RUN them - the manager runs them" -
  honoured: no mode was run in real mode anywhere in this task's rounds (no `out/` folder, no card touched,
  no production command issued - the dry outputs print every action as WOULD); "Dry-run each driver
  (--dry-run) only" - done, 30/30, re-verified byte-identical this round; "Also a RUN.md" - present with
  the order, the wall times and the PASS meanings.

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order once M-2 is fixed: 30 real modes, each one window -
mangonel (qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by
design, mm3 ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile,
ik2 compile/bl37b/ab), the P100 host (build/kernels/kl/serve/arms). Plus, from this and the fix rounds,
the first-real-run checks:

- **M-2, the clock unlock - NEW this round**: the first `LOCK_CLOCKS=1` window on any box must END with a
  real clock unlock - the house's "clocks restored" shape, never a "[dry] WOULD RUN (unlock the clocks)"
  line at the exit; until the fix, expect the clocks to stay locked on the box after EVERY such window
  (and the next window's entry lock may fail on the already-locked clocks - O1's abort).
- **Paul's modes (M-1)** - the recheck's second stop must be a REAL stop: the first window where GPU 1
  shows >1024 MiB at an arm recheck must print the stop line, kill the production pid, and either proceed
  (cleared) or AWAY (still held). A "(dry) would stop" line inside a real window is the bug's signature.
- **mortar's first window (M-A + N-3)** - confirm the rocm-smi CSV shape on the box against the RAW output
  the fail-fast prints: with N-3 it prints on EVERY real window (guard fired or not, shape recognised or
  not), so the check works even on a clear card; and a NOTE prints when no smi tool answers.
- **check 2 (qfn_t4 kvelastic) (H1)** - the grading path's first card run: a missing borrow line must now
  FAIL the run (rc 1), not pass.
- **check 11 (glm k4c) (H2)** - the driver claims nothing, the batch script stops saguaro, proves the 58
  granules and removes its own line; watch for the deadlock's absence.
- **check 6 (qfn_t4 ple) (M-B)** - a failing ple_reader ctest must end the mode with a FAIL line, not a
  PASS line.
- **Paul's AWAY (M1)** - his designed exit 254 leaves no CLAIM line (unit-tested; observable only on his
  box).
- **N-4's paths** are real-run-only by nature (a dead request mid-measurement): if one fires on any box,
  its shape is now the FAIL line (the wrapper's or the mode's), never a traceback.

## Bottom line

The round-3 fix round is real: M-1 is fixed with the one-word call the review prescribed AND the unit test
the path has never had (asserted on the call, not the message - re-read this round, correct), N-1..N-4 are
all fixed at the named sites, every round-3 claim re-verified against the code and the refs, the 30 dry
runs re-run byte-identical one at a time. But the same blind spot that let M-1 through - real-run paths the
dry runs cannot reach, no test at the site - still holds one more item: the window's clock unlock is a
dry-run no-op (`common.py:334`, `:348` - `run(..., True, ...)` with `True` in the `dry` position), so with
`LOCK_CLOCKS=1` every real window locks the clocks and never gives them back, contradicting the Window
docstring's "exit ALWAYS restores", the win4.sh and p40_sweep shapes the module mirrors, and the code's own
"# never fatal" comment. Two words at two sites fix it (`self.dry` + `check=False`); it should carry the
unit test the clock path has never had (the call-not-message shape M-1's test established) and the
first-real-run check above. Fix that (and O1 at the coder's discretion), re-run the CPU-only checks above,
and this is a MERGE. The merge commit must drop the three task files (`REPORT-rc135-cardplan.md`,
`FIX-REPORT.md`, this `REVIEW-RESULT.md`) and re-run the tools suite after the drop, so `test_repo_tidy`'s
red is not a surprise.