# REPORT-g4-pressure-cleanup

The gate's memory-pressure steps delete their own saved conversations when they finish, and a full disk refuses
with the numbers before a saving step starts instead of failing it mid-run.

**Base:** `saguaro/q1-int-14u` @ `712723e10` (v1.4.0-beta.16).  **Scope:** tools only - no engine, no GPU work.
**Branch:** `saguaro/q1-g4-pressure-cleanup` - five commits (one per plan step) plus this report.

## The problem the plan names

On mortar the G4 `mortar-pressure` step left **124 GB** of session saves in
`~/.cache/saguaro-p3-exit/g4/mortar-pressure/sessions` (12-22), and the release gate's `cb2-pressure` run left
**86 GB** in `<install>/scratch/cb2-pressure/sessions` (12-18).  A full disk then failed the next run's
`g4-saves` check with a misleading `auto session cap 0 MiB` - the session saves refusing mid-run on a full disk,
read as a gate failure rather than a full disk.

What the investigation established, and how it shaped the fix:

- **`cb2-pressure` is not a step in the tree.**  It appears nowhere in `tools/` or the history as a step - only
  as `ref/cb2-pressure.tgz`, mentioned in `REPORT-rocm-pressure-swap.md`.  It was a manual run of
  `tools/card_tests/mortar_pressure.sh --out scratch/cb2-pressure`.  Both incidents are runs of the same script,
  so the fix at the script level covers both.
- **The release gate's qwen4 step tools already clean up.**  `served_smoke.py`, `vision_smoke.py`,
  `long_answer_check.py` and `long_ctx_check.py` delete their own work folders (the session saves with them) via
  `tools/qwen4/gate_work.py` / `workdir.py`, and already carry `--keep-work` through `RG._keep_work_arg(a)`.
  Nothing to change there.
- **The real gap was `p3_exit.py`.**  Its `_wrap` does not include `_save_room_block` (only `_prod_wrap` adds
  one, and only for steps named in `STEP_SAVE_MIB`).  So p3_exit's `gm` / `g4-saves` / `g4-smoke` checks - which
  run those saving steps - had **no disk-space pre-check at all**.  That is the source of the misleading
  `g4-saves` FAIL.

## What changed

Every step that points an engine at its own sessions dir now deletes that dir when the step ends - PASS or FAIL
- keeping the logs, the prompts and the JSON; `--keep-work` keeps everything, as for the other work dirs.  And
the steps that write large saves carry a disk-space pre-check that refuses with the numbers before anything is
written, loaded, claimed or stopped.

### Step 1 - `c2392c5ec` - the pressure step's cleanup and its pre-check

`tools/card_tests/health.sh` (the helper the card tests share) gains two functions:

- `step_sessions_clean <folder> [keep]` - removes the step's `sessions/` (the saved conversations), says so, and
  is quiet when there is none or when `keep` is set.  Always returns 0 (a cleanup never fails a step).
- `step_room_check <folder> <expect_mib> <margin_gib>` - the filesystem holding the step's folder must hold the
  step's expected session saves plus a margin; it `mkdir -p`s the folder so `df` can read a path that is not
  there yet, and `REFUSED:` with the free / expected / margin / need numbers and exits 1 under the need.

`tools/card_tests/mortar_pressure.sh` rides both: a `--keep-work` flag, `EXPECT_MIB` (default 131072 = 128 GiB,
a conservative planning figure rounded up from the 124 GB the 12-22 run left) and `MARGIN_GIB` (20), the
pre-check placed **before** the out folder is reset (so a refusing run leaves a previous folder alone), and a
`cleanup()` that deletes the saves after the server is down (kill, then a bounded wait, then the saves go).

`tools/test_card_tools.py` pins the helpers on temp dirs (`StepSessionsAndRoom`, 6 tests): the saves deleted and
the logs/prompts/JSON kept, `--keep-work` keeping them, quiet without a sessions folder, the pre-check passing
with room and saying the figures, refusing under the need with the numbers, and reading the filesystem through a
folder it makes.

### Step 2 - `5afa6215f` - layer-pause and park-beside

`tools/card_tests/layer_pause.sh` and `tools/card_tests/park_beside.sh` get the same `--keep-work` flag and ride
`step_sessions_clean` in their EXIT traps: layer_pause deletes `$DIR/sessions` once the server is down;
park_beside deletes each arm's `$WORK/<arm>/sessions` (the kill first, so the engine child is not still holding
them).  `layer_pause.sh` now sources `health.sh` up front, so an early `fail`'s cleanup has the helpers (its
config-write fail ran before the old source point).  Everything stays bash-3.2 clean (the lint in
`test_card_tools.py` covers `layer_pause.sh`).

### Step 3 - `1e47cf3d9` - the G4 gate sweeps and `--keep-work`

`tools/gate/g4.py` grows a `--keep-work` flag (run.py's shared parser carries it to every gate's `inputs`; only
G4 reads it) and `clean_step_sessions(step_out)`: every `sessions/` dir under a step's out folder is removed
after the step - `rglob` catches park-beside's per-arm folders too - and the logs, prompts and JSON stay.
`run()` sweeps **after every step, whatever its rc** (the 12-22 shape: PASS or FAIL alike) and records
`sessions_removed` per step.  The shell steps already delete theirs in their traps, so the sweep is their no-op
backstop; the cardrun steps (`pause`, `save-restore`, `end-marker`, `elastic-start` - no trap of their own) get
their deletion from it.  `--keep-work` rides through to the shell steps' command (they keep their saves) and
stands the sweep down; the cardrun shape takes no `--keep-work` (the sweep is the gate's to stand down).
`plan()` shows the flag in the dry-run.

`tools/gate/test_gate_fold.py` pins it on temp dirs with a fake runner (5 tests): `clean_step_sessions` removes
the saves and keeps the rest (and a missing folder), finds the arms' nested folders, `--keep-work` reaches
`inputs` (and defaults False with no attribute), the flag rides to the shell steps and not the cardrun ones, and
`run()` sweeps after every step (sessions gone, prompts stay, `sessions_removed` recorded) while `--keep-work`
leaves them.

### Step 4 - `dac7b2b77` - the plan's disk-space pre-check as a generator

`tools/release_gate.py` grows `SAVE_CHECK_MARGIN_GB = 20` - the plan's margin, distinct from `KEEP_FREE_GB` (16,
the engine's own session-folder floor, `session_dir.hpp`'s `kDirKeepFree`); the two answer different questions
(will the engine take these saves / is there room to run the step at all without filling the disk) - and
`save_room_precheck(save_mib, beta, what)`: the filesystem holding the step's session saves (`beta`, the gated
install whose `var/gate-work/` holds the step tools' saves) must hold the step's expected saves plus the 20 GiB
margin.  It `df -Pk`s through `beta` (quoted inside), and `REFUSED:` with the free / expected / margin / need
numbers and exits 1 - the clear refusal **before** anything is claimed, stopped or loaded, instead of a
misleading FAIL mid-run.  The arithmetic is `room_for_saves`' with the plan's margin.

`tools/test_release_gate.py`'s `SaveRoomPrecheck` pins it (5 tests): the margin is 20, the block's `GATE_NEED_KB`
equals `room_for_saves(save, 20)`'s need (evaluated under bash), the block reads the install's filesystem and
names the check (`beta` quoted - a path with a space), and under real bash a save bigger than any disk refuses
with the numbers and runs nothing after, while a roomy filesystem passes.

### Step 5 - `68bad0b86` - p3_exit wired

`tools/p3_exit.py` grows `--keep-work` (`main`), and:

- The three checks that run a saving step through `_wrap` - `gm` (long-ctx, 4096 MiB), `g4-saves` (restart-saves,
  1024), `g4-smoke` (served-smoke, 512) - now **prepend** `RG.save_room_precheck` **before** the wrap, so a
  filesystem that cannot hold the step's saves plus the margin REFUSES with the numbers before anything is
  claimed, stopped or loaded.  This fills the `_wrap`-has-no-`_save_room_block` gap.
- `--keep-work` propagates: `_gate_script` appends it to every `tools/gate/run.py` call (the G4 gate's steps keep
  their saves), and the step generators' `_keep_work_arg(a)` already rides it to the qwen4 step tools (their
  `gate_work` keeps the folders).
- `mu1-reconcile`'s scenario deletes its run's own session saves in its EXIT trap (`@CLEANSESS@`:
  `rm -rf "$RUN/sessions"` after the server is down, unless `--keep-work`) - the engine log, the steps, the gap
  samples, the profile save and the `cfg.json` stay - and its trailing NOTE says so.

`tools/test_p3_exit.py`'s `PressureCleanup` pins it (4 tests): the pre-check is in the three saving checks and
before their CLAIM line and in no other check, `--keep-work` rides to the g4 run.py call and the three step tools
and is absent by default, mu1's trap deletes the sessions unless `--keep-work`, and the CLI carries the flag.
The `bash -n` sweep now also runs a `keep_work=True` variant.

## The cleanup and pre-check map

| step / check | sessions dir | deleted by | --keep-work | disk pre-check |
|---|---|---|---|---|
| G4 mortar-pressure (`mortar_pressure.sh`) | `<out>/sessions` | EXIT trap (`step_sessions_clean`) | flag | `step_room_check`: `EXPECT_MIB` (128 GiB) + 20 |
| G4 layer-pause (`layer_pause.sh`) | `<out>/sessions` | EXIT trap | flag | - |
| G4 park-beside (`park_beside.sh`) | `<out>/<arm>/sessions` | EXIT trap (per arm) | flag | - |
| G4 pause / save-restore / end-marker / elastic-start (cardrun) | `<out>/sessions` | g4.py `run()` sweep | flag stands the sweep down | - |
| release gate served-smoke / restart-saves / long-answer / long-ctx | install's `var/gate-work/` | `gate_work.py` (existing) | `_keep_work_arg` | `_save_room_block` (16 GB, existing, untouched) |
| p3_exit gm / g4-saves / g4-smoke | (run the qwen4 steps above) | `gate_work.py` (existing) | propagates | `save_room_precheck` (20 GB) before the card protocol |
| p3_exit mu1-reconcile (Mac) | `~/.cache/.../run-mu1-reconcile-*/sessions` | EXIT trap (`@CLEANSESS@`) | propagates | - (not a `STEP_SAVE_MIB` step) |

## Tests

CPU only, temp dirs, no card / model / server - every new test runs here:

| module | tests | result |
|---|---|---|
| `tools/test_card_tools.py` | 18 | OK (health.sh helpers on temp dirs; `bash -n` gate over all card scripts; the layer_pause 3.2 lint) |
| `tools/gate/test_gate_fold.py` | 48 | OK (the G4 sweep + `--keep-work` on temp dirs, fake runner) |
| `tools/test_release_gate.py` | 196 | OK (`save_room_precheck`: margin, arithmetic == `room_for_saves`, real-bash refuse/pass) |
| `tools/test_p3_exit.py` | 73 | OK (pre-check before the CLAIM, `--keep-work` propagation, the mu1 trap; `bash -n` sweep incl. `keep_work=True`) |

335 tests, all passing.

## HIP syntax check

Run here (CPU only, ROCm's clang `-fsyntax-only`, gfx1201), as the brief requires - never deferred:

```
app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201
```

646 HIP compiles, all clean, no error / fail / traceback.  (This plan is tools-only, so the check confirms the
tree's HIP build is healthy rather than covering new engine code.)

## GPU tests left to the manager

This plan ran no GPU work - no card, no model, no server.  On the real hosts the manager should verify:

- `mortar_pressure.sh` on mortar: the pre-check refuses a full disk with the numbers; the saves are deleted on
  exit (the logs kept); `--keep-work` keeps them.
- `layer_pause.sh` / `park_beside.sh` on a card host: the same (park-beside per arm).
- the G4 gate on mortar (`--g4-only mortar-pressure`, or the full gate): `sessions_removed` recorded per step;
  the sweep deletes the cardrun steps' sessions.
- p3_exit's `gm` / `g4-saves` / `g4-smoke` / `mu1-reconcile` on real hosts: the pre-check refuses before the card
  protocol; mu1's trap deletes `$RUN/sessions`.
- `--keep-work` end to end through p3_exit -> `tools/gate/run.py` -> the G4 steps and the qwen4 tools.

## Open questions

1. **`EXPECT_MIB` is a planning figure.**  `mortar_pressure.sh` defaults to 131072 MiB (128 GiB), rounded up from
   the 124 GB the 12-22 run left.  A box whose pressure run expects more (or less) should set `EXPECT_MIB` (env)
   to match; the pre-check refuses with the numbers rather than guessing, so a wrong figure is loud, not silent.
2. **Two disk margins coexist by design.**  The plan's 20 GB (`SAVE_CHECK_MARGIN_GB`, `save_room_precheck`, and
   `mortar_pressure.sh`'s `step_room_check`) and the release gate's existing 16 GB engine keep-free
   (`KEEP_FREE_GB` / `_save_room_block`, `session_dir.hpp`'s `kDirKeepFree`).  They answer different questions
   and the plan left the gate's own check untouched; noted here as the tension it is.
3. **mu1-reconcile's `cfg.json` still carries the api_key at rest.**  The scenario's run folder
   (`~/.cache/saguaro-p3-exit/run-mu1-reconcile-*/cfg.json`) is a copy of the install's config, api_key and all,
   under the user's cache.  Pre-existing, and noted in the scenario's NOTE (the key never leaves the box and is
   never printed).  This plan is about the session saves, not the config copy, so it is left as it was - flagged
   for the manager.
4. **mu1-reconcile gets the cleanup but not a pre-check.**  Its ~100K-token conversations' save size is not a
   `STEP_SAVE_MIB` figure, and it runs on the Mac (local; the manager's disk).  Flagged in case a pre-check is
   wanted there too.