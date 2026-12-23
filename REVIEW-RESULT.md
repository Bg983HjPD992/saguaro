VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - g4-pressure-cleanup

Reviewed `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (six commits: five plan steps plus the report)
against PLAN-g4-pressure-cleanup.md and REPORT-g4-pressure-cleanup.md.  The report is accurate: every claim I
checked held - the commit contents, the test counts, the helper behaviour and the HIP figures below.

## What I ran here (CPU only - no card, no model, no server, nothing GPU)

The plan's unit tests, one at a time, all passing (the report's table is exact):

| module | tests | result |
|---|---|---|
| tools/test_card_tools.py | 18 | OK (health.sh helpers on temp dirs; the bash -n gate over all card scripts; the layer_pause 3.2 lint) |
| tools/gate/test_gate_fold.py | 48 | OK (the G4 sweep + --keep-work on temp dirs, fake runner) |
| tools/test_release_gate.py | 196 | OK (save_room_precheck: the margin, the arithmetic == room_for_saves, real-bash refuse/pass) |
| tools/test_p3_exit.py | 73 | OK (the pre-check before the CLAIM, --keep-work propagation, the mu1 trap; the bash -n sweep incl. keep_work=True) |

335 total, all passing.

The HIP syntax check, run myself as the brief requires (never deferred):

    python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax \
        --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16

    app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
    scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201

646 compiles, all clean - matching the report.  The CUDA build: the plan names none (it is tools-only - "Tools
only.", no engine code touched; serve/qfn_engine.py is untouched in the diff, so no generator run was needed),
and nothing engine-side changed to build.

## Findings

No correctness bugs found.  What I checked, and how:

- **The cleanup covers every step that points an engine at its own sessions dir.**  mortar_pressure.sh
  (`$DIR/sessions`, trap at tools/card_tests/mortar_pressure.sh:151), layer_pause.sh (`$DIR/sessions`,
  tools/card_tests/layer_pause.sh:110), park_beside.sh (`$WORK/<arm>/sessions` per arm,
  tools/card_tests/park_beside.sh:114 - the arms' folders are what start_copy makes,
  tools/card_tests/park_beside.sh:139), the G4 cardrun steps (cardrun.py points the engine at
  `<out>/sessions`, tools/card_tests/cardrun.py:266 - deleted by g4.py's sweep, tools/gate/g4.py:207-212, after
  every step whatever the rc), mu1-reconcile (`$RUN/sessions`, the EXIT trap tools/p3_exit.py:419 - the server is
  down first, then the saves go, then gate_restore).  The qwen4 step tools already cleaned via
  tools/qwen4/gate_work.py's run_main (verified present, untouched).  cardrun.py also resets a stale
  `<out>/sessions` at start (tools/card_tests/cardrun.py:572-575), so a gate killed mid-step leaves no stale
  saves for the next run's step to read back.
- **The traps fire in the right order** (kill the server, bounded wait, then the saves) and `fail()`-before-trap
  paths have the helpers: layer_pause.sh sources health.sh up front (tools/card_tests/layer_pause.sh:86) so its
  config-write fail's cleanup has step_sessions_clean; mortar_pressure.sh's fail() calls cleanup
  (tools/card_tests/mortar_pressure.sh:107-108).  A refusing pre-check exits before any trap is set, leaving a
  previous folder alone (tools/card_tests/mortar_pressure.sh:116 precedes the rm -rf and the trap at :151).
- **The pre-checks read the filesystem that actually holds the saves.**  p3_exit's gm/g4-saves/g4-smoke run the
  qwen4 tools, whose saves land in `<beta>/var/gate-work/` (tools/qwen4/gate_work.py:45) - save_room_precheck
  df's through beta (tools/release_gate.py:776-800, prepended before the wrap at tools/p3_exit.py:571,596,599,
  so the refusal precedes the CLAIM/stop/load).  mortar_pressure's saves land under --out (the gate's
  ~/.cache/saguaro-p3-exit/g4/mortar-pressure) - step_room_check df's through $DIR (the folder it mkdir -ps to
  read a not-yet-there path, tools/card_tests/health.sh:75-90).  df failing reads as 0 free -> refuse, the safe
  direction.
- **--keep-work OFF leaves unrelated paths byte-identical.**  p3_exit's other checks (gs, g1, g3, g3-metrics,
  g4, step-overhead) carry no new code (pinned: tools/test_p3_exit.py's PressureCleanup asserts none contains
  the plan's mark); _gate_script's keep string is empty by default (tools/p3_exit.py:230); the mu1 trap is the
  old trap under --keep-work (tools/p3_exit.py:548).  The changed defaults (saves deleted, pre-check present)
  are the plan's ask, not a flag-gated feature.  The new "sessions_removed" field in g4's step records is
  additive.
- **--keep-work rides the whole chain**: p3_exit's flag -> every run.py call (accepted by run.py's shared
  parser - g4.add_args registers --keep-work there, tools/gate/g4.py:82-84; only G4's inputs reads it,
  tools/gate/g4.py:112-113) -> the shell steps' commands and the sweep's stand-down (tools/gate/g4.py:130-133,
  204-206) -> the qwen4 tools via _keep_work_arg (tools/release_gate.py:524-528).  run.py needs no edit - the
  flag reaches it through g4's add_args, as the report says.
- **No locks, threads or interleaving changes.**  No new threads or locks anywhere in the diff; the helpers'
  NOTE/REFUSED lines are the scripts' existing stdout pattern.  clean_step_sessions sorts rglob's hits, so the
  recorded order is deterministic.
- **No secrets, no paths outside the repo.**  The diff's only absolute paths are runtime host paths the
  scripts already used ($GATE_OUT, <beta>/var/gate-work) and one fake string in a generator test
  ("/opt/my install", tools/test_release_gate.py - tested for quoting, never accessed).  The mu1 cfg.json
  api_key-at-rest note is pre-existing and documented (report open question 3).
- **The tests exercise the change**: the helpers run under real bash on temp dirs, the pre-check blocks run
  under real bash (refuse and pass paths), g4.run() runs with a fake runner that leaves saves behind, and the
  generated scripts are bash -n'd in every knob combination including keep_work=True.  No existing assertion
  was weakened - the only removed lines are docstrings and one knobs tuple extended.

Nits (non-blocking):

1. tools/gate/g4.py:149 - clean_step_sessions removes with ignore_errors=True and is silent when a sessions/
   dir cannot be removed: the step's record then shows sessions_removed: [], the same as under --keep-work.
   The shell counterpart says so (tools/card_tests/health.sh:65, "remove it by hand").  Best-effort removal is
   right; a note in the record on a failed removal would make it visible in the gate log.
2. tools/card_tests/mortar_pressure.sh:78-79 - EXPECT_MIB/MARGIN_GIB are env-overridable; a non-numeric value
   dies in step_room_check's arithmetic (tools/card_tests/health.sh:83) with a raw bash error instead of a
   clear message.  The defaults are numeric and a wrong figure is loud, per the report - a numeric guard would
   make it kind.  Edge case only.

The report's four open questions are real and correctly flagged for the manager: the 128 GiB EXPECT_MIB
planning figure (overridable, refusal is loud), the 20 GB plan margin coexisting with the gate's existing
16 GB keep-free (different questions - the plan's check was added where none existed; the gate's own
_save_room_block is untouched), mu1-reconcile's cfg.json api_key at rest (pre-existing), and mu1's missing
pre-check (its saves are not a STEP_SAVE_MIB figure; it runs on the Mac's disk).

## Plan conformance

| # | PLAN item | status |
|---|---|---|
| 1 | every step that points an engine at its own sessions dir deletes that dir when the step ends (PASS or FAIL), keeping the logs/prompts/JSON | done - c2392c5 (mortar_pressure.sh), 5afa621 (layer_pause.sh, park_beside.sh), 1e47cf3 (g4.py's sweep: the cardrun steps' deletion, the shell steps' no-op backstop), 68bad0b (mu1-reconcile's trap); the qwen4 step tools already cleaned via gate_work.py (verified, untouched) |
| 2 | --keep-work keeps everything, as for the other work dirs | done - the flag on the three shell steps, g4.py and p3_exit.py, riding to run.py's call, the shell steps' commands and the qwen4 step tools; the sweep stands down; pinned in all four test modules |
| 3 | a disk-space pre-check before steps that write saves: refuse with a clear message under (expected + 20 GB) free instead of a misleading FAIL | done - mortar_pressure.sh:116 (step_room_check: EXPECT_MIB 128 GiB + the plan's 20 GiB, before anything is written) and p3_exit's gm/g4-saves/g4-smoke (save_room_precheck, tools/release_gate.py:776, prepended before the card protocol).  The gate's own saving steps keep their pre-existing 16 GB _save_room_block (report open question 2 - the plan's check went where none existed); the small-save steps carry none and the report's map says so (their saves are small and item 1 deletes them each step) |
| 4 | unit tests with a temp dir | done - 4 modules, 335 tests, all run here and passing (above) |
| 5 | commit; REPORT-g4-pressure-cleanup.md | done - six commits (one per step plus the report), the report present, accurate and complete |

On the plan's "cb2-pressure": the report's investigation (it is a manual run of
tools/card_tests/mortar_pressure.sh --out scratch/cb2-pressure, appearing nowhere in the tree as a step of its
own) is consistent with what I see; the script-level fix covers both incidents.  Pushing is the manager's job:
the branch carries the six commits locally; nothing here waits on a remote.

Rules checked: none touched (a tools-only change - gate tools, card-test scripts and the p3_exit/release_gate
generators; no SPEC rule governs them.  plans/arch-next/SPEC-saguaro.md is not present in this worktree, so no
rule ids could be named against it.)

## GPU tests left to the manager (none run here - the cards serve other work)

- mortar_pressure.sh on mortar: the pre-check refuses a full disk with the numbers; the saves are deleted on
  exit (the logs kept); --keep-work keeps them.
- layer_pause.sh / park_beside.sh on a card host: the same (park-beside per arm).
- the G4 gate on mortar (--g4-only mortar-pressure, or the full gate): sessions_removed recorded per step; the
  sweep deletes the cardrun steps' sessions.
- p3_exit's gm / g4-saves / g4-smoke / mu1-reconcile on real hosts: the pre-check refuses before the card
  protocol; mu1's trap deletes $RUN/sessions.
- --keep-work end to end through p3_exit -> tools/gate/run.py -> the G4 steps and the qwen4 tools.