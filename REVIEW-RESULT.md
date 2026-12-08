# REVIEW-RESULT - rc135-cardplan (local agent review, round 3 - over the round-2 fix round)

**Verdict: FIX-FIRST.**

Round 2 (`REVIEW-RESULT.md` as it stood before this round, verdict FIX-FIRST: M-A + M-B + N1-N5) is fully
discharged - every finding is fixed in the drivers and verified below. The diff (`ec20e9978..HEAD`, now
9 commits) adds `REPORT-rc135-cardplan.md` + `FIX-REPORT.md` + the round-2 `REVIEW-RESULT.md` and nothing
else: no product code, no tests, no `serve/qfn_engine.py`, so the repo's runtime behaviour is unchanged at
the git level and the feature-OFF-unchanged item is satisfied trivially there. But this round's own pass
over the deliverable - the nine card drivers under `scratch/rc135-cardplan/` (untracked by design) - finds
one NEW MEDIUM on a real-run path the dry runs cannot reach: **Paul's GPU-1 recheck's "stop once more" is
a dry-run no-op** (`scratch/rc135-cardplan/common.py:529`), so on his box a production reload costs the
window (AWAY 254) instead of recovering as the gate it mirrors does - contradicting four explicit claims
and the driver's own printed messages. It is a one-word fix. Everything else is MERGE-grade.

Method: static review + the plan's named activity re-run + the report's named CPU-only test. No GPU
anything: no CUDA/HIP binary, no engine, no nvidia-smi, no rocm-smi. Re-run here (CPU-only, one at a
time): `py_compile` over all ten driver files + the test file (rc=0); the 30 `--dry-run` outputs
re-executed one at a time and diffed against `scratch/rc135-cardplan/dry/` (byte-identical; 29 rc=0 +
`ik2_t4 bl37b` rc=1 by design; no `out/` folder after); `scratch/rc135-cardplan/test_review_fixes.py`
(ALL OK, rc=0 - five tests); `tools/test_repo_tidy.py` (red over exactly the three tracked task files -
the disclosed house pattern). Every claim below was checked against this worktree and the
`saguaro/int-135` / `saguaro/q1-int-135b` refs.

## Round-2 findings: all verified fixed

- **M-A (the mortar VRAM fail-fast could not work)** - FIXED. `common.py:360-361` names the rocm metrics
  (`ROCM_TOTAL_NAMES`/`ROCM_USED_NAMES`); `rocm_csv_held` (`common.py:368-401`) parses the wide shape by
  header name (the `/Used/`+`/Memory/` column used, another `/Memory/` column total - the gate's awk in
  python) and the long shape by the metric names in field 2 / values in field 3 - exactly
  `tools/card_tests/mortar_pressure.sh:176-181`'s encoding (`len(f) >= 4`, name in f[2], value in f[3]);
  `rocm_json_held` (`common.py:404-428`) takes `--json` by key - `tools/card_tests/elastic_start.py:89-93`'s
  shape. `vram_held` (`common.py:431-458`) returns `(held, raw)` and `vram_check` prints the raw output
  beside the held lines (`common.py:286-292`) so the box sees the shape the parse read; the compute-apps
  query is wrapped (`common.py:293-299`) - on mortar there is no nvidia-smi to query and the old form would
  have died before the fail-fast message. The nvidia branch is unchanged (`used > total/2`, the gate's
  awk). Unit-tested: `test_review_fixes.py::test_rocm_vram_parse_is_by_name` drives the REAL parse
  functions over all three shapes, clear and held - re-run here, correct. RUN.md:137-141 and the two mortar
  drivers' docstrings carry the first-window confirmation. Residual observability gaps recorded as N-3
  below (none blocking).
- **M-B (mode_ple could end rc=1 with a PASS line last)** - FIXED. `drv_qfn_t4.py:308-315`: the ple_reader
  ctest failure prints a FAIL line naming itself; `drv_qfn_t4.py:316-336`: the SHARD2 failure does the
  same (and its `C.run` is wrapped for N3 - a missing `ple_reader_test` ends in a FAIL line, not a
  traceback); the mode ends with its own combined verdict (`drv_qfn_t4.py:353-355`, bl37b's shape) whose
  last line always agrees with the exit code; the dry run ends with the same combined line
  (`dry/qfn_t4-ple.out`, last verdict line "PASS: dry run - the ple plan printed"). RUN.md:13-14 states the
  convention precisely (the mode's verdict LAST, sub-check lines before it). Unit-tested:
  `test_review_fixes.py::test_ple_ends_on_its_own_verdict` drives the REAL `mode_ple` with the review's
  exact false-pass scenario (failed ctest + matching A/B) - ends rc 1 with the mode's own FAIL line last -
  re-run here, correct.
- **N1 (`need` was a sentence's first word)** - FIXED. `need` is now THE FLAG ITSELF and `need_why` carries
  the explanation into the refusal and the dry line (`common.py:1085-1104`); the only caller passes
  `need="--kv-resident"` + `need_why=...` (`drv_qfn_t4.py:205-208`). The substring match is unchanged
  (disclosed). The kvelastic dry precondition line names the flag first (`dry/qfn_t4-kvelastic.out`).
- **N2 (the exe check ignored the env paths)** - FIXED. `exe_check` (`common.py:945-956`) checks
  `exe_for`'s WHOLE resolution (flag, `DEV_EXE=`/`INT_EXE=` env, then the config's own exe); `run_ab`
  checks both resolved exes up front (`common.py:1023-1026`), `run_switch_ab` checks the int exe
  (`common.py:1106-1107`), `serve_arm` backstops the modes that serve an arm directly
  (`common.py:964-969`). Residual gap recorded as N-1 below (the two modes that build `CardServer`
  directly).
- **N3 (tracebacks on the slow-box paths)** - FIXED, all four: `drv_qfn_p100.py:93-100` (KERNEL_TIMEOUT),
  `drv_qfn_p100.py:151-155` (KL_RUN_TIMEOUT), `drv_mm3_t4.py:111-117` (PARK_TIMEOUT),
  `drv_qfn_t4.py:322-331` (a missing `ple_reader_test`) - each ends in the house's FAIL line.
- **N4 (the kl.py ref claim)** - FIXED, both halves. The report's paragraph is corrected
  (`REPORT-rc135-cardplan.md:79-85`: `tools/ik2/kl.py` is on dev, byte-identical; only `p100_kl.py`,
  `minp_sweep.sh`, `k4c_glm_start_batch.sh` are int-135-ref-only) - re-verified: `git diff
  saguaro/int-135 HEAD -- tools/ik2/kl.py` empty; the three are absent from dev, present on the ref. The
  driver's refusal text is corrected to match (`drv_ik2_p40.py:91-96`); its `is_file` check passes on dev
  either way.
- **N5 (check 14 undisclosed)** - FIXED. The report's open question 7 discloses it (docs-only /
  release-gate-only, no card check; the Mac-side `tools/check_non_linux.py` on the int-135 ref + macos.yml)
  and closes the 0-17 accounting with item 6 (`REPORT-rc135-cardplan.md:206-212`); RUN.md:37-40 carries the
  same line.

## Round-1 findings: still fixed (re-verified at the code sites this round)

H1 (the switch A/B gate - `common.py:1141-1143` checks the ON arm's `log_line`, set at `common.py:1118-1126`
on the on arm only; unit-tested both cases, re-run), H2 (skip_window - `common.py:1316-1318` builds the
window with `in_window` for CLI or mode-carried `skip_window`, which skips the claim `common.py:143-146`,
the VRAM check `common.py:306-307` and the production handling `common.py:209-211`, `244-245`;
`drv_glm_mortar.py:67-69` carries the flag; re-verified against the ref's
`k4c_glm_start_batch.sh` claim loop - `while grep -E '^(CLAIM|BUSY|WAIT) ' "$STATUS" | grep -qv 'normal
use'; do sleep 20; done`, no timeout, waits for EVERY line - the driver writes no line, the loop passes at
once, and the script stops saguaro and removes its own line itself), M1 (a failed `__enter__` undoes the
clocks, the production and the claim - `common.py:315-329`; unit-tested, re-run), M2 (`main()` sweeps
`ctx["servers"]` in a finally - `common.py:1325-1334`; holder phase B got phase A's finally -
`drv_qfn_t4.py:166-172`; `CardServer.stop` idempotent - `cardrun.py:353-355`; unit-tested, re-run), M3
(Paul's GPU-1 recheck per arm - `common.py:977-982`; the dry outputs show entry + each arm -
`dry/qfn_p40-ab.out:5,10,13`, `dry/ik2_p40-ab.out` likewise), L1-L10 (each re-read in the code; L10's
both-switches requirement verified against the ref's `src/ik2/ik2_pascal.cu`: `attn_rows_on()` requires
`SAGUARO_IK2_ATTN_ROWS` set non-zero AND `env_on("SAGUARO_IK2_PASCAL_ATTN")` - unset = on, 0 = off - and
the driver names `SAGUARO_IK2_PASCAL_ATTN=1` in BOTH the server arm and the KL's on arm,
`drv_ik2_p40.py:100-104,118-120`), L11 recorded as the observation it is (`FIX-REPORT.md:140-145`).

## New finding (this round)

### M-1. Paul's GPU-1 recheck's "stop once more" never stops - it is a dry-run no-op - `scratch/rc135-cardplan/common.py:529`

`paul_gpu1_recheck` (`common.py:518-534`), the per-arm recheck M3 put in `serve_arm`: in real mode, when
GPU 1 shows over `PAUL_VRAM_MIB` (1024 MiB), it prints "production was likely reloaded (an in-flight
request); stopping it once more" (`common.py:527-528`) and calls `p40_stop(True)`
(`common.py:529`). `p40_stop`'s only parameter IS `dry` (`common.py:485`), so `True` prints
"(dry) would stop ONLY the production Qwen4 server process ..." (`common.py:488-490`) and returns - no
`pgrep`, no `kill`, nothing stopped. The recheck then re-reads GPU 1: nothing was stopped, the reloaded
production still holds its VRAM, so the run ends AWAY (254) with "still shows {used} MiB after one more
stop" (`common.py:531-534`) - a stop that never happened. The correct call shape is in the same file:
`stop_production` calls `p40_stop(self.dry)` (`common.py:231`); here `dry` is False (the dry branch
returned at `common.py:521-524`), so the fix is `p40_stop(dry)` - one word.

The gate the driver mirrors does the real thing: `saguaro/q1-int-135b:tools/release_gate.py`'s
`_paul_recheck` runs `p40_stop || true` - the same function the entry block defines and calls - between
its two GPU-1 checks, and proceeds when the second check is clear. The driver's claim is to mirror that
block (its docstring `common.py:519-520`: "Over 1 GiB: stop once more; still over: AWAY"; the report and
RUN.md say the same), and round 1's review recorded it as verified ("the GPU-1 recheck -> stop once more
-> AWAY 254 ... verified").

What it contradicts, explicitly: `drv_qfn_p40.py:16` ("the GPU-1 VRAM recheck (>1024 MiB still held ->
stop once more -> else AWAY 254)"); `RUN.md:134-136` (Paul's production line, "the GPU-1 VRAM recheck");
`FIX-REPORT.md:88-89` ("if production will not stay off, the run is AWAY (254) with the reason" - i.e. if
it stays off AFTER the second stop, the run proceeds; that can no longer happen);
`REPORT-rc135-cardplan.md:37-39` (Paul's block: "the GPU-1 VRAM recheck"). The driver's own messages
(`common.py:527-528,532-533`) claim the stop in the present tense.

Behaviour on the box: Paul's modes only, and only on the recovery path - the exact scenario the recheck
exists for (llama-swap reloading production for an in-flight request after the entry stop). The gate
recovers and proceeds; the driver always goes AWAY (254) and the window is lost - the manager must stop
production by hand and re-run - and a "(dry)" line is printed mid-window on a production box. Fail-safe:
no false PASS, no measurement on a dirty card, the window restores and releases its CLAIM (M1's fix
covers this path). Severity MEDIUM, consistent with round 2's M-A/M-B (real-run path, dry runs cannot
reach, contradicts explicit claims, bounded and fail-safe).

Why it survived three passes: every check that could catch it reads text, not the call. The dry branch's
message (`common.py:522-523`, printed three times in `dry/qfn_p40-ab.out:5,10,13`) says "stop once more"
and the dry run never exercises the real path; round 1's verification read the message and the structure;
and `test_review_fixes.py` has no test for `paul_gpu1_recheck` (no test touches Paul's real path - the
GPU-1 query is real-mode only). Fix: `p40_stop(dry)` at `common.py:529`; a unit test driving
`paul_gpu1_recheck` with `paul_gpu1_used`/`p40_stop` faked (over threshold -> the stop is REALLY called ->
cleared -> proceeds; still over -> AWAY 254) - the path this function has never had; and the
first-real-run check below.

## Nits (this round, none blocking)

- **N-1 (N2's residual): the exe check misses the two modes that build `CardServer` directly.**
  `mode_holder` phase B (`drv_qfn_t4.py:164`) and `mode_repeatable` (`drv_qfn_t4.py:391`) call
  `C.exe_for(...)` -> `build_test_config` -> `CardServer` without `serve_arm`, so N2's up-front check and
  backstop both miss them: a bad `INT_EXE=` surfaces as a `wait_ready` RuntimeError traceback, not an
  early refusal - N2's own rationale ("a bad env path skips the early check and surfaces later as a
  CardServer start failure") applies verbatim. Phase A converts the same failure into a FAIL line
  (`drv_qfn_t4.py:120-129,147-148`), so it is only B and repeatable. One `exe_check` call each.
- **N-2: the P100 KL tool check runs after the three generate runs.** `drv_qfn_p100.py:159-162` checks
  `p100_kl.py` only after the off/off2/on runs (`drv_qfn_p100.py:144-158`) - on a dev checkout (the tool
  is int-135-ref-only) the manager loses the three generate runs (15-25 min per RUN.md:57) before the
  refusal, and the realistic sequence reaches it: the build mode works on dev (engines/qfn is on dev),
  then the kl mode runs, then refuses. The delegated tools check up front (`common.py:879-882`); move the
  `is_file` check before the runs loop. `REPORT-rc135-cardplan.md:80-81` ("the KL mode checks and
  points") is true but silent on the timing.
- **N-3 (M-A's residual, observability): the raw rocm-smi output is printed only when the guard fires.**
  `common.py:290-292` prints it inside the `if held:` block, so RUN.md:140-141's "At the FIRST mortar
  window: confirm the parsed shape against that raw output" is observable only when a card is held AND the
  shape parses; a third unknown shape + a held card leaves the guard silent with no evidence (the
  M-A failure mode, one shape deeper). Two smaller edges: the wide-shape total column is the FIRST
  non-Used `/Memory/` column (`common.py:378`) where the gate's awk takes the LAST (identical on the
  expected two-column shape, divergent with 3+ Memory columns); and `vram_check`'s docstring says "no smi
  tool is a NOTE, not a verdict" (`common.py:279-281`) but nothing is printed when no smi tool answers -
  the gate prints a NOTE line. None blocking: the three parsed shapes are what the repo's own tools
  encode for this exact invocation, and the long shape is what mortar's own sampler runs on that box
  (`mortar_pressure.sh:176-181`) - but printing the raw output whenever the parse matched nothing (not
  only on fail) would surface an unencoded shape at the first window either way.
- **N-4 (shape, N3's class): the ask-failure paths still end as tracebacks.** A dead request
  (`cardrun.ask` raises RuntimeError on HTTP, URLError on connection) propagates as a traceback instead
  of the house's FAIL line in `measure_arm`'s loops (`common.py:766-812`), `mode_repeatable`
  (`drv_qfn_t4.py:398-402`), `mode_ep`'s answer (`drv_ds4_t4.py:135-138`) and bl37b's on-arm loop
  (`drv_ik2_p40.py:108-111`). The window still restores and the rc is still correct - N3's own
  "shape, not safety" standard - and round 2's N3 list was the four subprocess paths; recorded for
  consistency, the coder's discretion.

## Verified correct this round (the checklist, item by item)

- **Diff scope**: `git diff ec20e9978..HEAD` = `REPORT-rc135-cardplan.md` + `FIX-REPORT.md` +
  `REVIEW-RESULT.md` (round 2), 9 commits, 912 insertions / 0 deletions (all three new in range); all Ken
  Sanislo; no Co-Authored-By / Claude-Session / Assisted-by lines in any message (grepped); working tree
  clean (`git status --porcelain` empty; this review's re-run artifacts stay under `scratch/`,
  gitignored). The drivers/RUN.md/fakes/test stay untracked by design (`.gitignore:22 scratch/`;
  `git ls-files` shows only the three reports) - the plan's "not in git" holds, and `test_repo_tidy`'s
  TASK regex is untouched for them.
- **The fix rounds' records are honest**: `FIX-REPORT.md` maps every finding to what changed (each
  mapping re-verified above and in round 2); the report's claims are corrected in place
  (`REPORT-rc135-cardplan.md:43-46` the H1 disclosure, `:60-63` the H2 disclosure, `:79-85` N4, `:206-212`
  N5) and match the code.
- **The 30 dry runs**: re-executed one at a time - 29 rc=0, `ik2_t4 bl37b` rc=1 BY DESIGN (the loud
  Pascal-only refusal, `drv_ik2_t4.py:49-56`); every re-run output byte-identical to
  `scratch/rc135-cardplan/dry/` (`diff -rq` clean) - the "post-fix" claim holds and the dry path is
  deterministic; no `out/` folder exists after (dry writes nothing: `common.py:627-628`, `1306-1307`,
  `1336`); no test-status files left.
- **`test_review_fixes.py`**: re-run, ALL OK rc=0 - five tests: H1's verdict both cases, M-A's rocm parse
  over all three shapes (clear + held), M-B's ple verdict path, M1's claim release, M2's main() sweep; it
  exercises the real functions (only `serve_arm`/`measure_arm`/`ctest_has`/`run_ctest`/`need_build` faked,
  and only for the ple test), writes its status files under `scratch/` and removes them after (verified
  gone). NOTE: no test covers `paul_gpu1_recheck` - the M-1 path is untested on both sides (the dry runs
  print the plan text, the unit file never calls it); that is why the fix should carry a test.
- **`py_compile`**: rc=0 over `common.py` + the nine drivers + the test file.
- **`tools/test_repo_tidy.py`**: red over EXACTLY `FIX-REPORT.md` + `REPORT-rc135-cardplan.md` +
  `REVIEW-RESULT.md` (its TASK regex, `tools/test_repo_tidy.py:12`) - the disclosed house pattern
  (`REPORT-rc135-cardplan.md:228-233`); the precedent is real (int-135's own review recorded the same red
  over its tracked task files with the merge-time drop). NOTE for the merge: the merge commit must drop
  all THREE task files and re-run the tools suite after the drop, so the red is not a surprise.
- **Locks**: the flock is acquired once per window (`common.py:153-163`, `LOCK_EX|LOCK_NB` retry loop on
  a dedicated fd), held for the window, released on EVERY path including a failed `__enter__`
  (`common.py:315-329` -> `release()`); no nested acquire of a non-reentrant lock anywhere in the drivers
  or `cardrun`; `two_chat`'s `Barrier` is not a lock and its threads take none; the k4c batch script takes
  no flock of its own (verified against the ref's script - its protocol is the line-wait), and the driver
  writes no line around it (H2's fix), so the two protocols cannot meet.
- **Threads / stdout interleaving**: `two_chat`'s two threads print nothing (`common.py:720-728`; they
  write disjoint list slots and `errors.append` - GIL-atomic); every driver `print` is main-thread with
  `flush=True` (`common.py:98-99`); server/engine output goes to the log files, not stdout
  (`cardrun.py:320-323` - stdout AND stderr to serve.log; the engine log is the engine's own); delegated
  batch scripts run single-threaded with their stdout passed through. No interleave hazard.
- **Generated file**: `serve/qfn_engine.py` untouched (0-byte diff in range); no driver references it
  (grepped); the file self-declares "This file is the source: edit it directly" (`serve/qfn_engine.py:3`)
  in this tree - the generator rule is not engaged and nothing touches it.
- **Feature-OFF unchanged**: at the git level nothing runs differently (no product code in the diff). In
  the drivers: the off arms name their off values EXPLICITLY (`common.py:1108` - the switch A/B's arms
  tuple; `drv_ik2_amd.py:53-54` RDNA_OFF names all six `=0`, the L-b rule; `drv_ik2_p40.py:71` bl37b's
  off arm `=0`), the template's identity gate requires the int binary's defaults to match dev
  token-for-token (`common.py:1054-1061`), holder phase B checks production's shape is unchanged on a
  free card (`drv_qfn_t4.py:173-179`), and a test run never touches the install's files (deep-copied
  config, its own log/session folders, `api_key` dropped - `cardrun.py:91-113`, the pop at `:95`).
- **Tests really exercise the change**: the unit tests cover the grading logic the dry runs cannot reach
  (re-run here); the 30 dry runs cover the plumbing (re-run, byte-identical); the ctest modes fail loudly
  on a test the build does not carry (`common.py:838-846`, the glm-hc3 N1 shape). The ctest names the
  modes reference exist where the manager's build will have them: `native_expert_parity_q5_0_offset` on
  the int-135 ref (`engines/qfn/CMakeLists.txt:2513`; absent from dev - correct, it is bs1p1's test, and
  a wrong build gets the loud refusal), the `q4_K_q5_0`/`q5_0_q8_0` synthetic pairs generated from the
  pair list on dev (`engines/qfn/CMakeLists.txt:2489-2499` - the driver's regex
  `native_expert_parity_(q4_K_q5_0|q5_0_q8_0)` matches the generated names), `ple_reader_selftest` /
  `ple_reader_stress` on dev (`engines/qfn/CMakeLists.txt:1607`/`:1614`), `ik2_attn_rows_test` /
  `ik2_rdna_iq_test` / `ik2_rdna_pf_test` / `ik2_rdna_at_test` on the ref (top-level
  `CMakeLists.txt:1609`/`:1568`/`:1574`/`:1580`), `ik2_kernels_test` on both (ref `:178`, dev `:178`).
- **The log lines the modes grep for exist on the int-135 ref** (the build the manager's INT_EXE names):
  "KV elastic VRAM" (`engines/qfn/src/program/generate.cpp:16048`), "reserving the prompt path's own"
  (`:8111`), "refusing to start - the prompt path cannot run on this card" (`:8095`), the rc1 death
  "device buffers ... do not fit" (`engines/qfn/src/prefill/prefill.cpp:1803` - the driver's regex
  `device buffers.*do not fit` matches the message's shape), "DS4_EP on:" (`src/ds4/ds4_model.cu:17591`).
  The SUMMARY regex is verbatim from `tools/card_tests/p40_sweep.sh:1221-1222` and its group indices are
  right against the ref's format string (`generate.cpp:26604-26609`: g[2] read tokens, g[3] read ms, g[4]
  read tok/s, g[5] generated count, g[7] decode tok/s - checked against every use in `measure_arm` /
  `gen_count`); the regex's optional `(?: of \d+)?` covers the cancelled form's "%lld of %lld".
- **The delegated tools' CLIs match**: `tools/qfn/kl.py build/run/compare` (dev, `kl.py:481-499`);
  `tools/ik2/kl.py --gpus --n --arm NAME:K=V` (dev, `kl.py:60-70`; the driver names `--gpus 1` - Paul's
  GPU-1 only, and `--arm on:SAGUARO_IK2_ATTN_ROWS=1,SAGUARO_IK2_PASCAL_ATTN=1` per L10);
  ref-only `p100_kl.py --ref --test --floor`; `save_restore.py CONFIG --port --tokens --out`
  (`cardrun.parse_common`'s shape + `--tokens`, `save_restore.py:106-113`); `park_beside.sh --out` as an
  ARGUMENT (`park_beside.sh:56-60` assigns `OUT=` unconditionally and reads no OUT env - L3's fix
  verified); `saguaro.py --setup --model --gpus` (the ds4 recipe). The P100 KL recipe matches
  `saguaro/int-135:docs/P100-TESTING.md` section 3 verbatim (Random(7)'s 8192 ids from
  randrange(1000, 200000), `--max-new 1 --logits-stride 64 --max-context 16384 --greedy --spec 3
  --prefill 2048 --dump-logits`, the off/off2/on arms with `SAGUARO_HGEMM_SM60=0 SAGUARO_SELECT_SM60=0`,
  `p100_kl.py --ref off --test on --floor off2`, the 1.5x-floor / 1e-3-nats PASS). The doc lives on the
  ref, not dev (like the ref-only tools - disclosed the same way); the driver embeds the recipe, so a dev
  checkout still carries the check.
- **Paul's block mirrors the gate** - with the one exception of M-1: the same `P40_LOG`/`P40_CFG`
  constants (`common.py:61-62` vs the gate's); the idle check's `find -mmin -5` loop, 40x15 s then AWAY
  254 (`common.py:472-481` vs the gate's `seq 1 40`/`sleep 15` - and the driver's rc!=0-or-empty -> quiet
  matches the gate's `[ ! -f ] || [ -z ]` shape, a missing log meaning no production activity); the prod
  stop is pgrep on the config name, the beta install excluded by `/proc/<pid>/cmdline`, SIGTERM -> 45x2 s
  wait -> -9 (`common.py:492-515` vs the gate's `p40_stop`) - never llama-swap's unload API, never
  systemctl (no such call on host "paul" in any driver, grepped); `paul_guard` refuses any config that
  does not name GPU 1 exactly (`common.py:547-557`); `CUDA_DEVICE_ORDER=PCI_BUS_ID` is set per arm on
  host "paul" (`common.py:972-973`). No self-kill path: the driver's test servers run as
  `python -m serve.server --config <out>/config.json` - a different spelling from p40_stop's pattern
  `serve/server.py.*<cfg>` - their config lives under `out/`, never named `P40_CFG`, and every recheck
  runs before an arm's server starts and after the previous arm's is stopped (`common.py:977-982` vs
  `1032-1041`). The plan's four P40 items are all in the window.
- **The window protocol** mirrors win4.sh's (`d80033229`, in history - `tools/card_tests/harness/win4.sh`
  no longer in HEAD but the commit and its env names are: `GPU_STATUS_FILE`/`GPU_STATUS_LOCK`/
  `WIN_WAIT_SECS` shared, `win4.sh:50-53` vs `common.py:53-54,163`): CLAIM check+write one step under
  flock held for the whole window, `--dry-run` performs no flock/write/systemctl/clock/sudo call at all,
  cleanup kills only this run's servers (`cardrun.stop`'s port-owner sweep). The stale-claim reasoning is
  sound: holding the flock means no live window can be mid-claim, so a line found after acquisition is by
  definition stale (`common.py:164-170`). The default `--out` passes `out_guard` on a checkout (no
  `saguaro-*.json` at the repo root - verified by walking the ancestors).
- **`cardrun`'s API surface is complete** for every call the drivers make (`family_of`, `test_config`,
  `raise_context`, `kv_streaming_guard`, `ask`, `answer_of` 3-tuple, `model_id`, `tokenize_count`,
  `CardServer` with `engine_log`/`cfg_path`/`read_engine_log`/`stop`, `verdict`); `CardServer.start` runs
  `python -m serve.server` with `cwd=ROOT` = the checkout the drivers resolved (`cardrun.py:46`,
  `320-323`) - both arms share this checkout's server, the engine binary the only difference, as claimed;
  `wait_ready` returns at once when already ready (mode_ep's second call is harmless); `read_engine_log`
  reads from the run's mark, so a re-run over the same `--out` cannot pass on a previous run's lines
  (`cardrun.py:332-334` + the marks at `:310-325`); the `sys.path` insert of `tools/card_tests` shadows
  no stdlib module (checked the directory's file names); `cardrun` imports clean here.
- **No paths outside the repo, no secrets**: the code reads only its config, `--out` and `--repo`; the
  host paths it names (`/tmp/gpu-status{,.lock}`, `/tmp/mangonel.hold`, Paul's log, the plan's own
  `/data/llm/saguaro-rc-vram/scratch/holder.py` as HOLDER_CMD's default) are the card-box protocol files
  or the plan's own words, all overridable knobs; the committed reports mention out-of-repo paths only as
  disclosure. No keys or tokens anywhere (the only `api_key` hits are the code that drops it -
  `cardrun.py:95`; the fakes carry none; grepped the reports and the drivers).
- **The 18-item list** (`saguaro/int-135:REPORT-int-135.md`, items 0-17): checks 0-13 and 15-16 are
  implemented by the nine drivers (the report's table and RUN.md's order match the modes); check 14 is
  docs-only (disclosed - N5's fix); check 17 is the tools suite, manager-side (disclosed,
  `REPORT-rc135-cardplan.md:203-205`).

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order once M-1 is fixed: 30 real modes, each one window -
mangonel (qfn ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by
design, mm3 ab/tp, ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile,
ik2 compile/bl37b/ab), the P100 host (build/kernels/kl/serve/arms). Plus, from this and the fix rounds,
the first-real-run checks:

- **Paul's modes (M-1)** - the recheck's second stop must be a REAL stop: the first window where GPU 1
  shows >1024 MiB at an arm recheck must print the stop line, kill the production pid, and either proceed
  (cleared) or AWAY (still held). A "(dry) would stop" line inside a real window is the bug's signature;
  until the fix, expect every production reload on his box to cost the window.
- **mortar's first window (M-A)** - confirm the rocm-smi CSV shape on the box against the RAW output the
  fixed fail-fast prints (the metric names the parse reads) before trusting the VRAM guard there (N-3:
  the raw prints only when the guard fires).
- **check 2 (qfn_t4 kvelastic) (H1)** - the grading path's first card run: a missing borrow line must now
  FAIL the run (rc 1), not pass.
- **check 11 (glm k4c) (H2)** - the driver claims nothing, the batch script stops saguaro, proves the 58
  granules and removes its own line; watch for the deadlock's absence.
- **check 6 (qfn_t4 ple) (M-B)** - a failing ple_reader ctest must end the mode with a FAIL line, not a
  PASS line.
- **Paul's AWAY (M1)** - his designed exit 254 leaves no CLAIM line (unit-tested; observable only on his
  box).

## Bottom line

The round-2 fix round is real: M-A and M-B are fixed exactly as prescribed (the name-based rocm parse over
all three house shapes + the raw output + the first-window note; mode_ple's named sub-check failures +
combined verdict), N1-N5 are all fixed, every round-2 claim re-verified against the code and the refs, the
five unit tests re-run green, the 30 dry runs re-run byte-identical. But the same blind spot that let
M-A/M-B through - real-run paths the dry runs cannot reach - still holds one more item: Paul's recheck's
"stop once more" is a dry-run no-op (`common.py:529`), so on his box a production reload costs the window
instead of recovering, contradicting four documents and the driver's own messages, and it survived three
passes because every check that could catch it reads the dry branch's message instead of the call. One
word fixes it (`p40_stop(dry)`); it should carry the unit test this path has never had, and the
first-real-run check above. Fix that (and the nits at the coder's discretion), re-run the CPU-only checks
above, and this is a MERGE. The merge commit must drop the three task files (`REPORT-rc135-cardplan.md`,
`FIX-REPORT.md`, this `REVIEW-RESULT.md`) and re-run the tools suite after the drop, so
`test_repo_tidy`'s red is not a surprise.