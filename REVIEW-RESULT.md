# REVIEW-RESULT - rc135-cardplan (local agent review, round 2 - over the fix round)

**Verdict: FIX-FIRST.**

Round 1 (`REVIEW-RESULT.md` as it stood before this round, verdict FIX-FIRST: H1/H2 + M1-M3 + L1-L11) is
fully discharged - every finding is fixed in the drivers and verified below, with the fix round's own
record in `FIX-REPORT.md` and the corrected claims in `REPORT-rc135-cardplan.md`. The diff
(`ec20e9978..HEAD`, now 4 commits) adds `REPORT-rc135-cardplan.md` + `FIX-REPORT.md` and nothing else: no
product code, no tests, no `serve/qfn_engine.py`, so the repo's runtime behaviour is unchanged at the git
level and the feature-OFF-unchanged item is satisfied trivially there. But this round's own pass over the
deliverable - the nine card drivers under `scratch/rc135-cardplan/` (untracked by design) - finds two NEW
MEDIUM items on real-run paths that the dry runs cannot reach, each contradicting an explicit claim the
report/RUN.md make. They are small and CPU-fixable; they must be fixed before the manager's windows, and
this file's two claims about them re-checked after. Everything else is MERGE-grade.

Method: static review + the plan's named activity re-run + the report's named CPU-only test. No GPU
anything: no CUDA/HIP binary, no engine, no nvidia-smi, no rocm-smi. Re-run here (CPU-only, one at a
time): `py_compile` over all ten driver files + the test file (rc=0); the 30 `--dry-run` outputs
re-executed one at a time and diffed against `scratch/rc135-cardplan/dry/` (byte-identical; 29 rc=0 +
`ik2_t4 bl37b` rc=1 by design; no `out/` folder after); `scratch/rc135-cardplan/test_review_fixes.py`
(ALL OK, rc=0); `tools/test_repo_tidy.py` (red over exactly the two tracked task files - the disclosed
house pattern). Every claim below was checked against this worktree and the `saguaro/int-135` /
`saguaro/q1-int-135b` refs.

## Round-1 findings: all verified fixed

- **H1 (the switch A/B gate could not fail)** - FIXED. `scratch/rc135-cardplan/common.py:1028` now reads
  `if on.get("log_line") is False:` (the on arm - the only arm that carries the key, set at
  `common.py:1005-1013`). A switch that never engaged now FAILS the run (rc 1) instead of passing.
  Verified beyond the re-read: `test_review_fixes.py::test_switch_verdict_gates_on_the_on_arm` drives the
  REAL `run_switch_ab` with `serve_arm`/`measure_arm` faked - on-arm log WITH the borrow line -> rc 0 +
  PASS, WITHOUT -> rc 1 + FAIL - re-run here, both cases correct. Check 2 (`drv_qfn_t4.py` kvelastic,
  `log_re=KV_ELASTIC_RE`) is the mode this protects.
- **H2 (k4c deadlocked against its own batch script)** - FIXED. `common.py:1203` builds the window with
  `in_window = a.in_window or a.skip_window or getattr(modes[a.mode], "skip_window", False)`, and
  `in_window` skips all three: the claim (`common.py:143-146`), the VRAM check (`common.py:300-301`), the
  production handling (`common.py:209-211`, `244-245`). `drv_glm_mortar.py:65-67` carries the flag.
  Re-verified against the script the deadlock was named in: `saguaro/int-135:tools/card_tests/k4c_glm_start_batch.sh:255`
  (`while grep -E '^(CLAIM|BUSY|WAIT) ' "$STATUS" ... ; do sleep 20; done` - no timeout, waits for EVERY
  line) - with the fix the driver writes no line, the loop passes at once, and the script stops saguaro
  itself (its step 2). The dry output now says "no claim of my own" (`dry/glm_mortar-k4c.out:1`).
- **M1 (a failed window entry leaked its CLAIM line)** - FIXED. `common.py:309-323`: `__enter__`'s body is
  wrapped in `try/except BaseException` that unlocks the clocks, calls `restore_production()` and
  `release()`, then re-raises - win4.sh's EXIT-trap promise (`d80033229`). Paul's designed AWAY (254) no
  longer leaks. Unit-tested (`test_review_fixes.py::test_failed_entry_releases_the_claim`: a real
  `Window`, status files under `scratch/`, a failing `PROD_STOP_CMD` - `__enter__` raises, no CLAIM line
  left, `w.claimed` False); re-run here, correct. The FIX-REPORT's one accepted edge (a failed Paul entry
  with `PROD_RELOAD_CMD=` set issues that one request) is disclosed at `FIX-REPORT.md:63-66` and accepted.
- **M2 (orphaned test servers)** - FIXED. `common.py:1210-1221`: `main()` stops everything left in
  `ctx["servers"]` in a `finally` (exceptions swallowed per server); holder phase B got phase A's
  `try/finally: srv.stop()` (`drv_qfn_t4.py:163-171`). `CardServer.stop` is a no-op on an already-stopped
  server (`tools/card_tests/cardrun.py:355-356`: `if self.proc is None: return`), so the per-arm finallys
  and the sweep need no coordination - verified. Unit-tested through the real `main()`
  (`test_review_fixes.py::test_main_sweeps_leftover_servers`: the failure propagates, the leftover server
  stopped exactly once); re-run here, correct.
- **M3 (Paul's GPU-1 recheck ran once at entry)** - FIXED. `common.py:869-874`: `serve_arm` runs
  `paul_gpu1_recheck` per arm on host "paul" (after `paul_guard`, before the model load), matching the
  gate's "right before the step" rule (`saguaro/q1-int-135b:tools/release_gate.py:45-47`). The entry-time
  recheck inside `stop_production` stays. The dry outputs show it per arm (`dry/qfn_p40-ab.out:5,10,13` -
  entry + each arm; `dry/ik2_p40-ab.out` likewise).
- **L1-L10** - all FIXED, each re-read in the code: L1 (`common.py:1102-1113` + `drv_ik2_amd.py:86-96`:
  `check=False` + the captured output printed, the FAIL verdict lines reachable); L2
  (`common.py:628-652`: `two_chat` records a thread's failure and raises one clean `SystemExit` naming the
  chat - no more `TypeError` from unpacking None; the Barrier's missing timeout is argued sound at
  `FIX-REPORT.md:101-103` and accepted: no thread can die before it, `ask`'s 1800 s cap bounds the wait);
  L3 (`drv_mm3_t4.py:104-112`: `park_beside.sh` gets `--out` as an ARGUMENT - verified against
  `tools/card_tests/park_beside.sh:55-60`, which assigns `OUT=` unconditionally and reads no OUT env); L4
  (`drv_ik2_amd.py:121-133`: the per-test env saved/restored in a `finally`, unset when it was unset); L5
  (`drv_qfn_t4.py:101-106`: no early return - the dry prints phases A/B/C, visible in
  `dry/qfn_t4-holder.out:6-9`); L6 (`common.py:1056-1071` + `drv_qfn_t4.py:288`: acceptance sums THIS
  run's `ctx["log"]`, not the append-only `runs.jsonl`); L7 (`common.py:83-84` the dead branch gone,
  `290-293` the compute-apps query printed to stderr, `166-170` the stale-claim comment now matches the
  code); L8 (`RUN.md:133-136`: the exe-check timing stated as it is - inside `run_ab`, after the claim and
  the production stop); L9 (`drv_qfn_p100.py:208-209`: each per-arm log entry records the arm's own
  `arm_ok`); L10 (`drv_ik2_p40.py:71-74` the off arm names `SAGUARO_IK2_ATTN_ROWS=0` explicitly,
  `97-101` + `116-117` the on arm names `SAGUARO_IK2_PASCAL_ATTN=1` in BOTH the server arm and the KL -
  verified against `saguaro/int-135:src/ik2/ik2_pascal.cu:891-895`: `attn_rows_on()` requires the rows
  switch set non-zero AND `env_on("SAGUARO_IK2_PASCAL_ATTN")` (`ik2_pascal.cu:29-32`: unset = on, 0 =
  off), so a config setting it 0 can no longer make the on arm run the off path).
- **L11** - recorded as the observation it is (`FIX-REPORT.md:140-145`); agreed, nothing to change.

## New findings (this round)

### M-A. The VRAM fail-fast cannot work on mortar: the rocm-smi parse matches no house parse - `scratch/rc135-cardplan/common.py:358-370`

`vram_held()`'s rocm-smi branch parses positionally: it skips the first field, takes the first two
numeric columns and tests `nums[0] > nums[1] / 2` (`common.py:363-367`), docstring "the gate's awk shape,
in python" (`common.py:361`). It is not that shape, and it matches neither rocm-smi parse the repo already
ships for the same invocation:

- `tools/card_tests/mortar_pressure.sh:172-181` - mortar's OWN sampler, same
  `rocm-smi --showmeminfo vram --csv`: requires `len(f) >= 4`, reads the metric NAME from field 2
  ("VRAM Total Memory (B)" / "Total Memory (B)" / "VRAM Total Used Memory (B)" / "Total Used Memory (B)")
  and the value from field 3 - a long format, one metric per line.
- `saguaro/q1-int-135b:tools/release_gate.py:289-291` - the gate: header-name based (the column whose
  header matches /Used/ && /Memory/ is used; the other /Memory/ column is total).
- (`tools/card_tests/elastic_start.py:89-93` takes the third route: `--json` with the
  "VRAM Total Used Memory (B)" key.)

Under the format mortar_pressure.sh encodes, the driver's comparison is `0 > value/2` (its `nums[0]` is
the line's index column) for every line - never true - so mortar's VRAM fail-fast NEVER FIRES: the four
mortar modes (`drv_ik2_amd.py` ab/hipcompile/rdna, `drv_glm_mortar.py` ab; k4c skips it by design) run
past a card another process holds. Under a wide format with total in the first numeric column (the order
mortar_pressure's field positions imply), it inverts: `total > used/2` is true for any usage, so EVERY
mortar mode is refused at window entry with "the cards are not clear". Either way the claimed behaviour is
wrong, and the claims are explicit: `RUN.md:131` ("The VRAM fail-fast refuses a card another process
holds mostly"), `drv_ik2_amd.py:25-26` and `drv_glm_mortar.py:15-16` ("the VRAM fail-fast (rocm-smi
answers)"). The nvidia-smi branch (`common.py:347-355`) is correct - `used > total/2`, the gate's awk -
so mangonel/P40/P100 are unaffected; this is mortar-only. The dry runs cannot show it (dry prints one
generic line, `common.py:283-285`). The true CSV shape cannot be settled from this worktree (no AMD box,
and this review runs no GPU tooling) - which is exactly why the parse must not be a positional guess.
Severity MEDIUM, not HIGH: both failure modes are bounded - a dead guard is caught downstream by
`wait_ready`'s load-failure stop (`cardrun.py:344-345`), an inverted one refuses loudly at entry - and
neither produces a silent false PASS. Fix: parse by metric name (mortar_pressure.sh's shape) or take
`--json` (elastic_start.py's shape), print the RAW rocm-smi output in the fail-fast message so the shape
is visible on the box, and make the first mortar window confirm it (added to the manager's list below).

### M-B. `mode_ple` can end rc=1 with a PASS line last - `scratch/rc135-cardplan/drv_qfn_t4.py:303-330`

The ple_reader ctest failure (`drv_qfn_t4.py:306-307`) and the SHARD2 real-table failure
(`drv_qfn_t4.py:314-317`) set `ok = False` WITHOUT printing a FAIL verdict line; the mode then runs the
engine A/B, which prints its OWN verdict (`common.py:968-975`: "PASS: the greedy tokens match dev vs
int-135 ..." when the tokens match), and the mode returns `rc if ok else 1` (`drv_qfn_t4.py:330`). So a
run whose ple_reader ctest failed but whose A/B tokens matched ends with `PASS: ...` as the last line
printed and exit code 1 - a false-pass signal on the interface the house reads (the one PASS/FAIL line,
`cardrun.py:426-429`'s shape; `RUN.md:13`: "Every mode ends with one PASS/FAIL line"). Every other
composite mode ends with a combined verdict instead (q5_0 `drv_qfn_t4.py:267-269`, rdna
`drv_ik2_amd.py:179-180`, bl37b `drv_ik2_p40.py:122-124`, holder `drv_qfn_t4.py:188`, ep
`drv_ds4_t4.py:144-145`, arms `drv_qfn_p100.py:217`, tp `drv_mm3_t4.py:116-117`, kernels
`drv_qfn_p100.py:104`) - ple is the only exception. The exit code is still correct, so automation is
safe; the human-visible verdict is not. Fix: end the mode with a combined `C.verdict(ok and rc == 0, ...)`
line (and print a FAIL line for the ctest/SHARD2 failures, as the other modes do).

### Nits (none blocking)

- **N1.** `common.py:990-993`: `run_switch_ab`'s `need` precondition is a human sentence whose FIRST WORD
  is tested (`need.split()[0] in args`), wrapped in a one-iteration `any(... for _ in [0])` - dead weight.
  It works for the only caller (kvelastic: "--kv-resident ...") but a future caller whose sentence starts
  with a non-flag word silently tests the wrong token. Make `need` the flag itself, keep the explanation
  in the message.
- **N2.** `common.py:915-919`: `run_ab`'s binary-existence check inspects only the CLI flags
  (`a.dev_exe`/`a.int_exe`), while `exe_for` (`common.py:848`) also honours `DEV_EXE=`/`INT_EXE=` - a bad
  env path skips the early check and surfaces later as a CardServer start failure. `run_switch_ab` and the
  switch/rdna/arms modes have no existence check at all.
- **N3.** Uncaught `subprocess.TimeoutExpired` / `FileNotFoundError` tracebacks on slow-box paths instead
  of the house's FAIL line: `drv_qfn_p100.py:93-94` (KERNEL_TIMEOUT), `drv_qfn_p100.py:145-146`
  (KL_RUN_TIMEOUT), `drv_mm3_t4.py:111-112` (PARK_TIMEOUT), `drv_qfn_t4.py:314` (a missing
  `ple_reader_test`). The window still restores (the `with` unwinds), so this is shape, not safety.
- **N4.** `REPORT-rc135-cardplan.md:79-81` claims `tools/ik2/kl.py` "live[s] on the `saguaro/int-135`
  ref, not dev" - it is on dev and byte-identical to the int-135 version (`git diff saguaro/int-135 HEAD
  -- tools/ik2/kl.py` empty; dev's own history touches it: `c5debadec`, `fa4a8ba20`). Only
  `p100_kl.py`, `minp_sweep.sh` and `k4c_glm_start_batch.sh` are int-135-ref-only (verified absent from
  dev). The driver behaves correctly either way (`drv_ik2_p40.py:91-93`'s `is_file` check passes on dev);
  the claim misinforms the manager about where the tool lives. `drv_ik2_p40.py:92`'s refusal text repeats
  it.
- **N5.** Check 14 (`saguaro/int-135:REPORT-int-135.md` item 14: docs-sweep-1 / gate-macos-build -
  docs-only, no card check, Mac-side `tools/check_non_linux.py` + macos.yml) has no driver - correct -
  but neither the report nor RUN.md says so; the open questions cover check 17 (`REPORT-rc135-cardplan.md:163-165`)
  and skip 14. One line would close the 0-17 coverage accounting.

## Verified correct this round (the checklist, item by item)

- **Diff scope**: `git diff ec20e9978..HEAD` = `REPORT-rc135-cardplan.md` + `FIX-REPORT.md`, 4 commits,
  all Ken Sanislo; no Co-Authored-By / Claude-Session / Assisted-by lines in any message (grepped);
  working tree clean (`git status --porcelain` empty; this review's re-run artifacts stay under
  `scratch/`, gitignored). The drivers/RUN.md/fakes/test stay untracked by design (`.gitignore:22
  scratch/`; `git ls-files` shows only the two reports) - the plan's "not in git" holds, and
  `test_repo_tidy`'s TASK regex is untouched for them.
- **The fix round's record is honest**: `FIX-REPORT.md` maps every round-1 finding to what changed (each
  mapping re-verified above); the report's two round-1 claims are corrected in place
  (`REPORT-rc135-cardplan.md:43-46` the H1 disclosure, `:60-63` the H2 disclosure) and the Review-fixes
  section (`:83-135`) matches FIX-REPORT.
- **The 30 dry runs**: re-executed one at a time - 29 rc=0, `ik2_t4 bl37b` rc=1 BY DESIGN (the loud
  Pascal-only refusal, `drv_ik2_t4.py:49-56`); every re-run output byte-identical to
  `scratch/rc135-cardplan/dry/` (`diff -rq` clean) - the "post-fix" claim holds and the dry path is
  deterministic; no `out/` folder exists after (dry writes nothing: `common.py:539-540`, `1193-1194`,
  `1223`).
- **`test_review_fixes.py`**: re-run, ALL OK rc=0 - H1's verdict both cases, M1's claim release, M2's
  sweep; it exercises the real functions (only `serve_arm`/`measure_arm` faked), writes its status files
  under `scratch/` and removes them after (verified gone).
- **`py_compile`**: rc=0 over `common.py` + the nine drivers + the test file.
- **`tools/test_repo_tidy.py`**: red over EXACTLY `FIX-REPORT.md` + `REPORT-rc135-cardplan.md` (its TASK
  regex, `tools/test_repo_tidy.py:12`) - the disclosed house pattern (`REPORT-rc135-cardplan.md:177-182`);
  the precedent is real: `saguaro/int-135`'s own review records the same red over its tracked task files
  with the merge-time drop. NOTE for the merge: this `REVIEW-RESULT.md`, once committed (force-added past
  the shared `info/exclude` line 42 that names it - the house way, as the report itself was), joins the
  same list: the merge commit must drop all THREE task files and re-run the tools suite after the drop.
- **Locks**: the flock is acquired once per window (`common.py:153-163`, `LOCK_EX|LOCK_NB` retry loop on
  a dedicated fd), held for the window, released on EVERY path including a failed `__enter__`
  (`common.py:315-323` -> `release()`); no nested acquire of a non-reentrant lock anywhere in the drivers
  or `cardrun`; `two_chat`'s `Barrier` is not a lock and its threads take none.
- **Threads / stdout interleaving**: `two_chat`'s two threads print nothing (`common.py:632-640`; they
  write disjoint list slots and `errors.append` - GIL-atomic); every driver `print` is main-thread with
  `flush=True` (`common.py:98-99`); server/engine output goes to the log files, not stdout
  (`cardrun.py:320-323`); delegated batch scripts run single-threaded with their stdout passed through.
  No interleave hazard.
- **Generated file**: `serve/qfn_engine.py` untouched (0-byte diff in range); no driver references it
  (grepped); the file self-declares "This file is the source: edit it directly" (`serve/qfn_engine.py:3`)
  in this tree - the rule is not engaged and nothing touches it.
- **Feature-OFF unchanged**: at the git level nothing runs differently (no product code). In the drivers:
  the off arms name their off values EXPLICITLY (`common.py:995` - the switch A/B's arms tuple;
  `drv_ik2_amd.py:51-52` RDNA_OFF names all six `=0`, the L-b rule; `drv_ik2_p40.py:71` bl37b's off arm
  `=0`), the template's identity gate requires the int binary's defaults to match dev token-for-token
  (`common.py:947-954`), holder phase B checks production's shape is unchanged on a free card
  (`drv_qfn_t4.py:172-178`), and a test run never touches the install's files (deep-copied config, its
  own log/session folders, `api_key` dropped - `cardrun.py:91-113`).
- **Tests really exercise the change**: the unit test covers the grading logic the dry runs cannot reach
  (H1/M1/M2, re-run here); the 30 dry runs cover the plumbing (re-run, byte-identical); the ctest modes
  fail loudly on a test the build does not carry (`common.py:750-758`, the glm-hc3 N1 shape). The ctest
  names the modes reference all exist on the int-135 ref: `native_expert_parity_q5_0_offset`
  (`engines/qfn/CMakeLists.txt:2513`), the `q4_K_q5_0`/`q5_0_q8_0` synthetic pairs (`:2499` + `:2508`),
  `ple_reader_selftest` (`:1617`), `ple_reader_stress` (`:1624`), `ik2_attn_rows_test`
  (`CMakeLists.txt:1609`), `ik2_rdna_iq_test` (`:1562`), `ik2_rdna_pf_test` (`:1574`),
  `ik2_rdna_at_test` (`:1580`), `ik2_kernels_test` (`:178`).
- **The log lines the modes grep for exist on the int-135 ref** (the build the manager's INT_EXE names):
  "KV elastic VRAM" (`engines/qfn/src/program/generate.cpp:16048`), "reserving the prompt path's own"
  (`:8111`), "refusing to start - the prompt path cannot run on this card" (`:8095`), the rc1 death
  "device buffers ... do not fit" (`engines/qfn/src/prefill/prefill.cpp:1803`), "DS4_EP on: CUDA0 <->
  CUDA1 ..." (`src/ds4/ds4_model.cu:17591`, the pairs string built at `:17567-17571`). The summary regex
  is verbatim from `tools/card_tests/p40_sweep.sh:1221-1222` and its group indices are right against the
  engine's format string (`generate.cpp:26604-26609`: g[4] read tok/s, g[7] generated tok/s, g[5]
  generated tokens, g[2] read tokens - checked against every use in `measure_arm`/`gen_count`).
- **The delegated tools' CLIs match**: `tools/qfn/kl.py build/run/compare` (`kl.py:481-499`);
  `int-135:tools/ik2/kl.py --gpus --n --arm NAME:K=V` (`kl.py:60-72`); `int-135:tools/card_tests/p100_kl.py
  --ref --test --floor` (`:42-45`, `--bar-ratio` default 1.5 = the dry text's "1.5x the floor");
  `tools/card_tests/save_restore.py CONFIG --port --tokens --out`; `park_beside.sh --out` as an argument
  (`:58`); `saguaro.py --setup` (`:14085`) + `--env KEY=VALUE` (`:14220`) - the ds4 refused-shapes
  recipe is a valid command. The P100 KL recipe matches `saguaro/int-135:docs/P100-TESTING.md` section 3
  exactly (Random(7)'s 8192 ids from randrange(1000, 200000), `--max-new 1 --logits-stride 64
  --max-context 16384 --greedy --spec 3 --prefill 2048 --dump-logits`, the off/off2/on arms with the two
  FP32 switches, the build targets `strata gemm_h16_parity qsa_select_bench`).
- **Paul's block mirrors the gate** (`saguaro/q1-int-135b:tools/release_gate.py`): the same
  `P40_LOG`/`P40_CFG` constants (`:102-103` vs `common.py:61-62`); the idle check's `find -mmin -5`
  loop, 40x15 s = the gate's "up to 10 min" then AWAY 254 (`:217` vs `common.py:384-393`); the prod stop
  is pgrep on the config name, the beta install excluded by `/proc/<pid>/cmdline`, SIGTERM -> wait -> -9
  (`:228-243` vs `common.py:404-427`) - never llama-swap's unload API, never systemctl (no such call in
  any driver); the GPU-1 recheck -> stop once more -> AWAY 254 (`:262-267` vs `common.py:430-446`);
  `paul_guard` refuses any config that does not name GPU 1 exactly (`common.py:459-469`), and
  `CUDA_DEVICE_ORDER=PCI_BUS_ID` is set per arm on host "paul" (`common.py:864-865`). The plan's four P40
  items are all in the window.
- **The window protocol** mirrors win4.sh's (`d80033229`): CLAIM check+write one step under flock held
  for the whole window, the status/lock files and the `GPU_STATUS_FILE`/`GPU_STATUS_LOCK`/`WIN_WAIT_SECS`
  env names shared with win4.sh (so a driver and the manager's window interoperate), cleanup kills only
  this run's servers (`cardrun.stop`), `--dry-run` performs no flock/write/systemctl/clock/sudo call at
  all. The stale-claim reasoning is sound: holding the flock means no live window can be mid-claim, so a
  line found after acquisition is by definition stale (`common.py:164-170`).
- **`cardrun`'s API surface is complete** for every call the drivers make (`family_of`, `test_config`,
  `raise_context`, `kv_streaming_guard`, `ask`, `answer_of` 3-tuple, `model_id`, `tokenize_count`,
  `CardServer` with `engine_log`/`cfg_path`/`read_engine_log`/`stop`, `verdict`); `CardServer.start` runs
  `python -m serve.server` with `cwd=ROOT` = the checkout the drivers resolved (`cardrun.py:46`, `321-323`)
  - both arms share this checkout's server, the engine binary the only difference, as claimed. The
  `sys.path` insert of `tools/card_tests` shadows no stdlib module (checked the directory's file names);
  `cardrun` imports clean here.
- **No paths outside the repo, no secrets**: the code reads only its config, `--out` and `--repo`; the
  host paths it names (`/tmp/gpu-status{,.lock}`, `/tmp/mangonel.hold`, Paul's log, the plan's own
  `/data/llm/saguaro-rc-vram/scratch/holder.py` as HOLDER_CMD's default) are the card-box protocol files
  or the plan's own words, all overridable knobs; the committed reports mention out-of-repo paths only as
  disclosure. No keys or tokens anywhere (the only `api_key` hits are comments saying the test copy
  drops it - `cardrun.py:95` does).
- **The 18-item list** (`saguaro/int-135:REPORT-int-135.md`, items 0-17): checks 0-13 and 15-16 are
  implemented by the nine drivers (the report's table matches the modes); check 14 is docs-only (no card
  check - see N5); check 17 is the tools suite, manager-side, disclosed (`REPORT-rc135-cardplan.md:163-165`).

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order once M-A/M-B are fixed: 30 real modes, each one
window - mangonel (qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses
there by design, mm3 ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn
ab/compile, ik2 compile/bl37b/ab), the P100 host (build/kernels/kl/serve/arms). Plus, from this and the
fix round, the first-real-run checks:

- **check 2 (qfn_t4 kvelastic)** - H1's gate is real-mode only: the first card run of the grading path;
  a missing borrow line must now FAIL the run (rc 1), not pass.
- **check 11 (glm k4c)** - H2's fix: the driver claims nothing, the batch script stops saguaro, proves
  the 58 granules and removes its own line; watch for the deadlock's absence.
- **Paul's modes** - M3's per-arm GPU-1 recheck fires a real query per arm; M1 makes his AWAY (254) leave
  no CLAIM line.
- **mortar's first window** - M-A: confirm the rocm-smi CSV shape on the box (the fixed parse's metric
  names, or the raw output the fix prints) before trusting the VRAM fail-fast there.
- **check 6 (qfn_t4 ple)** - M-B: after the fix, a failing ple_reader ctest must end the mode with a FAIL
  line, not a PASS line.

## Bottom line

The fix round is real: H1/H2/M1-M3 and L1-L10 are fixed in the code (each verified above, the three
grading paths unit-tested and re-run), L11 is recorded, the report's claims are corrected, and the
drivers remain untracked exactly as the plan wants. The deliverable is a faithful, well-sourced rebuild of
the lost harness - win4.sh's window, release_gate's per-host prod blocks, cardrun's lessons, p40_sweep's
regex - covering the full card list. But two new items sit on the real-run paths the dry runs cannot
reach: mortar's VRAM fail-fast parses rocm-smi in a way no house parse encodes and so cannot work there
(M-A), and mode_ple can print PASS as its last line while exiting 1 (M-B). Both contradict explicit
claims in RUN.md/the report and are one-function fixes. Fix those two (and the nits at the coder's
discretion), re-run the CPU-only checks above, and this is a MERGE. The merge commit must drop the three
task files (`REPORT-rc135-cardplan.md`, `FIX-REPORT.md`, this `REVIEW-RESULT.md`) and re-run the tools
suite after the drop, so `test_repo_tidy`'s red is not a surprise.