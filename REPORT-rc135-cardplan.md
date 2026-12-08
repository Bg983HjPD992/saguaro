# REPORT-rc135-cardplan - the 1.3.5 card drivers, ready for the manager's windows

Task: `PLAN-rc135-cardplan.md` (Ken 12-08). Role: coder. Base: `saguaro/dev` tip `ec20e9978` (1.3.4 merged
back; VERSION 1.3.5-dev). No GPU anything: no CUDA/HIP test binary was run, no engine run, no nvidia-smi;
every check here is a `--dry-run` (30 of them, printed under `scratch/rc135-cardplan/dry/`) plus
CPU-only unit tests of the paths dry runs cannot reach (`test_review_fixes.py`, with the review fixes
below). No attribution lines. The drivers and this report's folder are NOT in git except this report itself (the
plan: the drivers are not in git; the report is force-added past the shared `info/exclude` that names it -
the house way, as int-135 did).

## The plan's two folders, and what was done instead (disclosed)

The plan names two folders outside this worktree, and both are unreadable from it (the run's constraint:
stay inside the worktree):

- `/data/llm/logs/opencode-dev/plans/q1/rc135-cardplan/` - the drivers' target folder. No copy exists in
  git (searched: the branch trees, the pickaxe, `log --all`).
- `/data/llm/logs/opencode-dev/plans/q1/int-134/card/harness/` (sm.py, common.py, r6.py, win3.sh/win4.sh)
  - the harness the plan says to build on. Also no copy in git; `plans/q1/CARD-BATCHES.md` - the plan's
  second source - has none either.

So the drivers were written under `scratch/rc135-cardplan/` instead: gitignored (satisfying the plan's
"not in git" for the drivers), inside the worktree (satisfying the run's constraint), and `tools/test_repo_tidy.py`
stays green (its TASK regex would flag a tracked `scratch/`-style name). The harness conventions were
rebuilt from the repo's own tools - `tools/card_tests/cardrun.py` (the house helper the drivers import),
`p40_sweep.sh` (the engine summary line's regex, copied verbatim), the win4.sh CLAIM protocol (commit
`d80033229` - the house's own precedent of rebuilding a lost card script from its plan's description), and
`release_gate.py`'s per-host production blocks (on the `saguaro/q1-int-135b` ref). The card checks themselves
come from `git show saguaro/int-135:REPORT-int-135.md` (its 18-item list, items 0-17), which IS in git.
What CARD-BATCHES.md would have added (batch grouping, per-batch windows) is the one thing this run cannot
reconstruct; the drivers are per-engine/host with one mode per window, which the plan's own template
covers. If the manager's copy differs, the knobs (below) are where a difference lands.

## What was written (all under `scratch/rc135-cardplan/`, untracked)

- `common.py` - the shared machinery: the window (the win4.sh CLAIM under flock + release_gate's per-host
  production blocks - mangonel's llama-swap + `/tmp/mangonel.hold`, mortar's saguaro service, Paul's
  gate-prod-stop block: GPU 1 ONLY, `CUDA_DEVICE_ORDER=PCI_BUS_ID`, the idle check on his server log, the
  prod Qwen4 stopped by pid, never his llama-swap unload API, never systemctl, the GPU-1 VRAM recheck, no
  forced reload), the VRAM fail-fast (skippable - the holder mode holds a card on purpose), the A/B
  template (`run_ab`: both arms back to back, the same `serve.server`, the engine binary the only
  difference - cardrun's exe lesson; warm-up, solo, 2 chats, the 32K read, the greedy-token match, the
  tok/s table reported never decided), the switch A/B (`run_switch_ab`: the off arm's value EXPLICIT,
  never unset - p40_sweep's rule; the on arm's log must carry the switch's own line - a switch that never
  took effect FAILS, it does not pose as a measured result.  The local review found this verdict checked
  the OFF arm's key and so could not fail - fixed to check the on arm; see Review fixes), the ctest guards (a test that is not in the
  build FAILS loudly - the glm-hc3 review's N1), the holder start/stop (`HOLDER_CMD=` names the rc-vram
  box's CLI - the plan names the path, not the invocation), the Pascal-tier compile check, the KL/acceptance
  helpers, and the driver main (the house's argument shape: mode, config, `--port` 8091-8099, `--out`,
  `--dry-run`, `--repo`, `--dev-exe`/`--int-exe`, `--in-window`, `--skip-window`).
- Nine drivers, one per engine/host (the plan: "one driver per engine/host"):

| driver | engine / host | modes (the card checks they implement) |
|---|---|---|
| `drv_qfn_t4.py` | saguaro-qfn / mangonel 4x T4 | ab (the template), holder (check 1, qfn-prompt-reserve: the rc1 repro under the ~70%/card holder, then production's shape unchanged, then the own_fits / 256-lendable guidance), kvelastic (check 2, `SAGUARO_KV_ELASTIC_VRAM` off/on with the `--kv-resident` precondition + the settle's borrow line), q5_0 (check 4, bs1p1: the parity ctests + tools/qfn/kl.py's three arms - old, old floor twin, new), spec (check 5, bs1p5: acceptance from the answers' `draft_n`/`draft_n_accepted` + the identity gate; refuses a config without a drafter), ple (check 6, bs1p4: the ple_reader ctests + the optional SHARD2 real-table check + the engine A/B on the direct IO path), minp (check 13: delegates to tools/card_tests/minp_sweep.sh), repeatable (check 16: `SAGUARO_REPEATABLE=1` replays bit-identical, the fullwidth-digit case) |
| `drv_qfn_p40.py` | saguaro-qfn / Paul's P40 | ab (the template under Paul's rules), compile (sm_61) |
| `drv_qfn_p100.py` | saguaro-qfn / the P100 host | build (check 15: sm_60, CUDA 12.x - NVCC= required, targets strata/gemm_h16_parity/qsa_select_bench), kernels (the docs' section 2: gemm_h16_parity --bench ends OK; the qsa parity/bench runs), kl (the docs' section 3: three generate runs - off, off2 floor, on - + p100_kl.py's gate), serve (the template, EXACTNESS=report - the sm_60 paths are not bit-exact, the kl is the gate that counts), arms (the arm fix: SAGUARO_QSA_WARP=1\|select each run + answer; the HGEMM/SELECT fallbacks) |
| `drv_ik2_t4.py` | saguaro-ik2 / mangonel 4x T4 | ab, bl37b (REFUSES loudly: the switch is Pascal-only - ik2_pascal.cu - on a T4 it never engages; points at the P40 driver), lane (check 9, bl49: `SAGUARO_IK2_LANE_TUNE` on/off, the answers the same at every size) |
| `drv_ik2_p40.py` | saguaro-ik2 / Paul's P40 | ab, bl37b (check 3, the REAL A/B: ik2_attn_rows_test on card - not CPU-only, the report's checkpoint-1 correction - + the off arm byte-identical vs dev + the 512-token KL via tools/ik2/kl.py, `--gpus 1`), compile (sm_61, target saguaro-ik2) |
| `drv_ik2_amd.py` | saguaro-ik2 / mortar RX 9070 XT | ab, hipcompile (check 0 - the report's "first, the manager's first check": the top project's HIP build of the merged .inc chain, `-DMAYA_ENABLE_HIP=ON -DMAYA_PREFILL_MMQ=ON -DMAYA_BUILD_TESTS=ON`, the engine + the ik2 test chain), rdna (checks 7+8, bl46+bl47: the rdna tests - ik2_rdna_iq_test with IK2_RQ_ALL=1, pf, at, kernels (H1's IQ1_S/IQ2_XXS must pass now) - + the engine A/B with every RDNA switch on vs off, the L-b correction: the off arm names `SAGUARO_IK2_RDNA_IQ=0` explicitly, RDNA_IQ gates rq AND rg) |
| `drv_mm3_t4.py` | saguaro-mm3 / mangonel 4x T4 | ab, tp (check 10, bl5: save_restore.py at TP_SAVE_TOK=20480 on the --tp config - refuses a non-TP config - + park_beside.sh under --tp; the control arm and the 100K exit time are the manager's, guided) |
| `drv_glm_mortar.py` | saguaro-glm / mortar | ab, k4c (check 11: delegates to tools/card_tests/k4c_glm_start_batch.sh - the 58-granule proof; the batch claims the cards itself, the mode carries skip_window - the driver then does no claim, no VRAM check and no production handling around it.  The local review found the old form claimed anyway and deadlocked the batch's claim loop - fixed; see Review fixes) |
| `drv_ds4_t4.py` | saguaro-ds4 / mangonel 4x T4 | ab, ep (check 12, ds4-ep-setup: the setup rule - SETUP_RUN=1 runs saguaro.py --setup, the config must carry SAGUARO_DS4_EP=1 + pairs - + the load's "DS4_EP on: CUDA0 <-> CUDA1 ..." line + an answer; the refused shapes, the speed vs the 12-03 figures, the setup-again path and ERNIE + EP are guided per the report's manager list) |

- `RUN.md` - the order (mangonel -> mortar -> Paul's P40 -> the P100 host), the expected wall time per
  window (the <= 15 min budget; the modes that may run over are named), and what PASS means per mode.
- `fake/` - nine minimal run configs (the shapes the drivers' family checks and paul_guard expect) for the
  dry runs; the manager's box configs replace them.
- `dry/` - the 30 dry-run outputs (one per driver mode), each ending in its PASS line.

## The dry runs (the plan: "Dry-run each driver (--dry-run) only")

All 30 driver/mode pairs dry-run clean against the fake configs: 29 exit 0 with their plan printed; the
30th - `drv_ik2_t4.py bl37b` - exits 1 BY DESIGN (the loud refusal: the switch is Pascal-only, there is
nothing to A/B on a T4). Nothing was written or started: no `out/` folder exists after the runs (the one
early leak - the p100 kl mode mkdiring before its dry check - was found and fixed), no card touched, no
production command issued (the window prints every action as WOULD under --dry-run).

Two house tools the drivers delegate to live on the `saguaro/int-135` ref, not dev (`minp_sweep.sh`,
`k4c_glm_start_batch.sh`): a dev checkout says so and stops (the delegate's refusal names the ref). The
same for `tools/card_tests/p100_kl.py` - the KL mode checks and points.  `tools/ik2/kl.py` is NOT one of
them - the round-2 review's N4 corrected this paragraph: it is on dev and byte-identical to the int-135
version (`git diff saguaro/int-135 HEAD -- tools/ik2/kl.py` is empty; dev's own history touches it:
`c5debadec`, `fa4a8ba20`), so bl37b's KL check passes on either checkout; the driver's refusal text
repeated the wrong claim and is corrected with it.

## Review fixes (REVIEW-RESULT.md - the local review's FIX-FIRST items, all fixed here)

The local review (static, no GPU) found two HIGH items in the drivers' real-run paths that contradicted
this report's own claims, three MEDIUM and eleven nits.  All are fixed in the drivers.  The drivers are
untracked BY DESIGN (the plan's "not in git"; the review verified it), so the driver fixes carry no
commits of their own - this report and FIX-REPORT.md are the committed record.  Verified CPU-only:
`py_compile` over all ten files, the 30 dry runs re-run (the `dry/` outputs are the post-fix ones), and
`test_review_fixes.py` - a CPU-only test of the two paths the dry runs cannot reach (the review's own
note on H1: dry runs exercise the plumbing, not the grading logic).

- **H1 - the switch A/B's "switch took effect" gate could not fail** (`common.py`'s `run_switch_ab`): the
  verdict checked the OFF arm's `log_line` key, which the code only ever sets on the ON arm - so a
  kvelastic run whose borrow line never appeared still printed PASS and exited 0 (check 2).  Fixed to
  check the on arm; the unit test drives both cases (line present -> PASS/rc 0, line absent -> FAIL/rc 1).
- **H2 - the k4c mode deadlocked against its own batch script**: `mode_k4c.skip_window` mapped to
  `skip_prod` only - the window still claimed the cards, while `k4c_glm_start_batch.sh`'s claim loop
  waits for EVERY CLAIM/BUSY/WAIT line to disappear (re-verified against the `saguaro/int-135` ref's
  script): the two waited on each other forever.  The VRAM fail-fast would also refuse the loaded box
  the script exists to clear.  `--skip-window` (CLI or mode-carried) now skips the claim, the VRAM check
  and the production handling - the batch script does all three (the review's fix option one; the mode's
  documented shape stands, and the dry output now says "no claim of my own").
- **M1 - a failed window entry leaked its CLAIM line forever** (`Window.__enter__`): Python never calls
  `__exit__` when `__enter__` raises, so a `sudo -n` failure, the VRAM fail-fast or Paul's designed AWAY
  (exit 254) left the line in the status file permanently - every later window reads it as a stale claim,
  and k4c's claim loop blocks on it.  `__enter__` now undoes the clocks, the production and the claim
  itself on failure - win4.sh's EXIT-trap promise.  Unit-tested (a failing PROD_STOP_CMD leaves no CLAIM).
- **M2 - orphaned test servers**: `main()` now sweeps `ctx["servers"]` in a `finally` (a mode that raised
  mid-arm no longer leaves a server running on the port and the card while the window restores production
  beside it), and holder phase B got phase A's `finally`.  `CardServer.stop` is a no-op on an
  already-stopped server, so the per-arm finallys need no coordination.  Unit-tested through `main()`.
- **M3 - Paul's GPU-1 VRAM recheck ran once at window entry**: the gate re-checks right before EVERY
  model step; `serve_arm` now re-checks per arm on host "paul" - run_ab runs two arms, minutes apart, in
  one window, and a llama-swap reload between them is now caught.  The dry outputs show the recheck per
  arm.
- **Nits fixed (ten of the eleven)**: L1 (the compile modes' FAIL verdict lines were unreachable behind
  `run()`'s SystemExit - `check=False` + the captured output printed, the house's one-line shape),
  L2 (`two_chat` fails cleanly on a dead request instead of a TypeError from unpacking None),
  L3 (`park_beside.sh` gets `--out` as an argument - it assigns OUT= unconditionally and reads no OUT
  env, so the park evidence would have landed in the repo's scratch, not the run's out/), L4
  (`IK2_RQ_ALL=1` no longer leaks to the next ctests in the same process), L5 (the holder dry run prints
  all three phases - RUN.md's "prints the whole plan"), L6 (the spec acceptance sums THIS run's records:
  it read the append-only runs.jsonl, which is written only AFTER the mode returns - so it mixed previous
  runs' records in, and found no file at all on a first run), L7 (`env`'s dead branch gone; the VRAM
  fail-fast now prints the compute-apps query that names the holder; the stale-claim comment matches what
  the code does), L8 (RUN.md's exe-check timing - the check is inside run_ab, after the claim and the
  production stop), L9 (the P100 arms mode logs each arm's own status, not the cumulative one), L10
  (bl37b: the A/B off arm names `SAGUARO_IK2_ATTN_ROWS=0` explicitly - the house's explicit-off rule the
  KL arms already follow - and the on arm names `SAGUARO_IK2_PASCAL_ATTN=1` too, since `attn_rows_on()`
  requires both (`ik2_pascal.cu:891-895`), so a config setting it 0 cannot make the on arm run the off
  path and the KL pass trivially at ~0).
- **Not changed**: L11 (observation - the gate's `/tmp/paul.hold` on mangonel keeps mangonel's agents off
  while IT drives Paul's box over ssh; the driver runs on Paul's own box with no ssh, the idle check
  partially covers it, and this report never claimed otherwise - nothing to change).

### Round 2 (REVIEW-RESULT.md's second pass over the fix round - verdict FIX-FIRST on two MEDIUMs + five nits, all fixed)

The review's second pass found two MEDIUM items on real-run paths the dry runs cannot reach, each
contradicting an explicit claim, plus five nits.  All are fixed; as in round 1 the drivers stay untracked
BY DESIGN, so the driver fixes carry no commits of their own - `FIX-REPORT.md`'s round-2 section is the
record, and the two report-side fixes are committed (N4, N5 below and in open question 7).

- **M-A - mortar's VRAM fail-fast could not work** (`common.py`'s `vram_held`): its rocm-smi branch
  parsed positionally and matched none of the three parses the repo ships for the same invocation
  (`mortar_pressure.sh`'s long CSV - the name in field 2, the value in field 3; `release_gate.py`'s
  header-name awk; `elastic_start.py`'s `--json`).  Under mortar's own sampler's shape the comparison was
  `0 > value/2` for every line - never true, so the guard NEVER fired on the four mortar modes; under a
  wide total-first shape it inverted (`total > used/2`) and refused every mortar mode at entry.  The
  parse now goes by the metric NAME - both CSV shapes and `--json` - `vram_held` returns the raw smi
  output beside the held lines, and the fail-fast message prints it, so the first mortar window confirms
  the shape on the box (RUN.md and the two mortar drivers' docstrings say so; the compute-apps query is
  wrapped - on mortar there is no nvidia-smi to query, and the old form would have died on that before
  the fail-fast message).  The true CSV shape cannot be settled from this worktree (no AMD box) - which
  is why the parse is name-based and the raw output is printed, not guessed.  Unit-tested:
  `test_review_fixes.py`'s rocm parse test drives the real parse functions over all three shapes.
- **M-B - mode_ple could end rc=1 with a PASS line last** (`drv_qfn_t4.py`): the ple_reader ctest and
  SHARD2 failures set `ok = False` without a FAIL line, the A/B below printed its OWN PASS, and the mode
  returned `rc if ok else 1` - a run whose ctest failed but whose A/B tokens matched ended on a PASS line
  with exit code 1, against the house's one-PASS/FAIL-line convention (RUN.md).  Every sub-check failure
  now names itself, and the mode ends with its own combined verdict (bl37b's shape); the dry run prints
  the same combined line.  Unit-tested: the failed-ctest + matching-A/B scenario ends rc 1 with the
  mode's FAIL line last.
- **N1-N5**: the switch A/B's `need` is the flag itself (the explanation moved to `need_why`; the
  one-iteration `any()` over the sentence's first word is gone); the exe existence check now resolves
  through `exe_for`'s WHOLE shape (the flag, the `DEV_EXE=`/`INT_EXE=` env, then the config's own exe) -
  `run_ab` and `run_switch_ab` check up front, `serve_arm` backstops the modes that serve an arm
  directly; the four slow-box subprocess paths (the P100 kernels/KL timeouts, park_beside's timeout, a
  missing `ple_reader_test`) end in the house's FAIL line instead of a traceback; the `tools/ik2/kl.py`
  ref claim is corrected (N4 - it is on dev, byte-identical); check 14's docs-only shape is disclosed
  (N5 - open question 7).

## Left for the manager (the plan: "DO NOT RUN them - the manager runs them")

Every GPU run: the 30 modes' real executions on the four boxes, in RUN.md's order. The knobs that size a
run to a box: `SOLO_TOK`/`CHAT_TOK`/`READ_TOK` (the template), `LOCK_CLOCKS=1`, `DEV_EXE=`/`INT_EXE=`
(the candidates - without them both arms fall back to the config's own exe, printed loudly), `BUILD=`
(the tests-on build dir for the ctest modes), `NVCC=` (the P100's CUDA 12.x), `HOLDER_CMD=` (the rc-vram
box's holder CLI), `SHARD2=` (bs1p4's real-table artifact), `MODEL=`/`PACK=` (the P100 kl), `SETUP_RUN=`/
`DS4_MODEL=`/`DS4_GPUS=` (ds4's setup), `IK2_KL_N`/`IK2_KL_GPUS` (bl37b's KL - defaults 512/1, GPU 1
only on Paul's box), `TP_SAVE_TOK`/`SIZE`/`PARK_TIMEOUT` (bl5), `MINP`-family knobs (the minp delegation),
`EXACTNESS=identity|kl|report` (the template's gate).

## Open questions (recorded, not blocking)

1. `CARD-BATCHES.md` is unreadable from this run and has no git copy - the drivers implement the int-135
   report's 18-item list directly. If the manager's copy groups the checks differently (per-batch windows,
   a different order), RUN.md's order is the one thing to re-cut.
2. The holder's CLI is the rc-vram box's (`/data/llm/saguaro-rc-vram/scratch/holder.py`): `HOLDER_CMD=`
   names the invocation; the default is the plan's path under python3. The holder mode reads the engine
   log either way (the expectation is the log's lines, not the holder's exit).
3. The P100 host has no production protocol in release_gate's blocks: the window's generic branch runs
   (the VRAM fail-fast is the gate); `PROD_STOP_CMD=`/`PROD_RESTORE_CMD=` name one if the box serves.
4. bl37b's KL (`tools/ik2/kl.py`) runs the engine directly per arm (its own protocol - `SAGUARO_IK2_FORCE`
   + logits dumps); the driver passes `--gpus`/`--n` and records the compare's output - the tool's bound is
   the gate, not a threshold invented here.
5. The mm3 tp control arm (the no-restart comparison) and the 100K save's exit time are the manager's -
   the driver prints the recipe (TP_EXIT_TOK=) but does not run a 100K conversation (a long window).
6. Check 17 (the tools suite as the rc gate) is not a driver: the tools suite runs on the manager's side
   per the report's own words ("re-run it on the manager's side if the card batch changes any tool input");
   no driver changes a tool input.
7. Check 14 (docs-sweep-1 / gate-macos-build) has no driver either - correct, and now said so (the
   round-2 review's N5: neither the report nor RUN.md said it, leaving the 0-17 coverage accounting
   open): it is docs-only / release-gate-only - no card check; on the Mac side, `tools/check_non_linux.py`
   (on the `saguaro/int-135` ref, the gate-macos-build tool - not in this tree) green on a Mac checkout
   and macos.yml green on push (the int-135 report's item 14, quoted).  With items 6 and 7 the coverage
   closes: checks 0-13 and 15-16 are the drivers' modes, 14 is docs-only, 17 is the tools suite,
   manager-side.

## Checks run here (CPU-only, repo root, /opt/llm/saguaro/.venv/bin/python)

- `python -m py_compile` over common.py + the nine drivers + test_review_fixes.py: rc=0 (re-run after
  the review fixes; re-run again after the round-2 fixes).
- The 30 dry runs (above) - re-run after the review fixes and again after the round-2 fixes; the `dry/`
  outputs are the post-round-2 ones (29 rc=0 + ik2_t4 bl37b's by-design refusal; the two that
  legitimately changed in round 2 - ple's combined verdict line (M-B), kvelastic's precondition line
  (N1) - are updated, the other 28 byte-identical), and no `out/` folder exists after them.
- `test_review_fixes.py` (CPU-only, added with the fixes; no GPU, no server, no card - the window's
  status files live under scratch/ and are removed after): the switch A/B verdict gates on the ON arm's
  log line, both cases (H1); a failed window entry releases the CLAIM line (M1); `main()` sweeps a
  mode's leftover servers and propagates its failure (M2).  Round 2 added two more, re-run ALL OK: the
  rocm-smi VRAM parse by metric name over all three house shapes (M-A) and mode_ple's verdict path -
  the failed-ctest + matching-A/B scenario ends rc 1 with the mode's own FAIL line last (M-B).
- `tools/test_repo_tidy.py`'s TASK regex: the drivers stay untracked under `scratch/` (gitignored), so
  the module's rules are untouched for them - verified by `git status --porcelain` staying empty after the
  runs.  The module IS red over THIS report, though, tracked as it is on the task branch (the house
  pattern: int-135's own review recorded the same red over its tracked REPORT-int-135.md, "the plan's
  rule-1 drop deferred to the merge").  The merge commit must drop REPORT-rc135-cardplan.md (rule 1) and
  re-run the tools suite after the drop, so the red is not a surprise.
- No engine, no card, no build: the compile modes' real runs are the manager's (RUN.md).