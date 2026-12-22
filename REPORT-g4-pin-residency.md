# REPORT - g4-pin-residency (the G4 pause + layer-pause steps pin expert residency)

Base: saguaro/q1-int-14u (712723e10 = v1.4.0-beta.16). Branch saguaro/q1-g4-pin-residency, three commits,
one per numbered plan step. Tools only, CPU only - no GPU was touched here (no engine, no server, no
CUDA/HIP test binaries); the HIP syntax check ran clean (below). Card runs are listed at the end for the
manager.

## What changed

### Step 1 - the pin (commit c624d95ec): `tools/card_tests/cardrun.py`, `tools/card_tests/pause.py`

- `cardrun.py`: `test_config` (and `write_test_config`) grow an opt-in `pin_residency` - the proven set
  from ref/REPORT.md, shipped in full as the plan asks:
  - args `--adapt-every 0 --pcie-frac 0 --prefill 2048` (a flag's value replaced in place, a bare flag
    gets its value - the --kv-streaming lesson - a missing flag appended; new helpers `set_flag` /
    `drop_flag`),
  - env `SAGUARO_ELASTIC_SLOTS_GIVE=0` (the setup's GENERIC_ENV writes it as "1"),
  - NO `--expert-profile-save`: the argument and its value dropped, and the `expert_profile_save` /
    `expert_profile_save_every` keys dropped too - with the key gone, serve/qfn_engine.py's
    `learned_profile_args` has nothing to turn back into the argument (it would otherwise re-add it, and
    swap the `--expert-profile` load to the saved profile on a later start).
  - Default off: the other cardrun tools (save_restore, end_marker, elastic_start, dflash_vs_mtp, ...)
    keep the config's own residency settings and the existing move-everything-under-out surgery,
    unchanged. The batch path is kept - `--repeatable` is NOT used (it would pin the one-slot path, and
    the engine refuses `--adapt-every` beside it even at 0).
- `pause.py`: its test copy is written with `pin_residency=True`; the docstring says so.

On "one pin is enough with a CPU-side argument": not shown, and the plan said ship the proven set anyway.
The residency drift is engine/card behaviour (which expert is computed where changes the logits' last
bits); nothing CPU-side in this tree isolates a single pin - ref/REPORT.md did not isolate it either, and
the adaptive tier is only the prime suspect. The full set ships.

### Step 2 - layer_pause.sh's test copy (commit a4a8a9367): `tools/card_tests/layer_pause.sh`

- The config writer (the heredoc that builds the test copy) now pins residency the same way:
  `--adapt-every 0 --pcie-frac 0 --prefill 2048` (replace / insert-after-bare / append) and
  `SAGUARO_ELASTIC_SLOTS_GIVE=0` in the copy's env.
- The expert profile stays in the run's OWN `--out` folder (item 2, "as pause.py does" - the
  cardrun.test_config behaviour): `--expert-profile-save`'s value, the `expert_profile_save` key and
  `SAGUARO_METAL_EXPERT_PROFILE_SAVE` are rewritten to `<out>/<file name>`. Today's write into the beta
  install's `var/models/Qwen4-35B-A3B/expert-profile.bin` is gone; the copy's `$DIR` is passed to the
  writer as a fifth argument. The `--expert-profile` LOAD stays where the config puts it - it is
  read-only, and both phases must start from the same profile.
- The header comment documents both.

Plan-reading note (the one judgement call): item 1's "no `--expert-profile-save`" and item 2's "keeps
its expert profile in its own `--out` folder" cannot both hold for layer_pause.sh. Shipped: pause.py's
test copy DROPS the save (item 1's proven set - pause.py never restarts between cut and control, so the
save only ever leaks across re-runs), layer_pause.sh KEEPS it under `--out` (item 2, specific to this
step, matching ref/REPORT.md's recommendation 2 "point `--expert-profile-save` ... into its `--out`
folder, as cardrun.test_config already does for pause.py"). With the pin's `--adapt-every 0` there is no
adaptive tier to learn, so what gets saved is the starting ranking. If the manager prefers the stronger
drop for layer-pause too (so phase C can never begin from a profile phase L saved), it is a one-line
change in the writer - say so and it will happen.

### Step 3 - the residency-floor probe (commit 562ec5060): `pause.py`, `layer_pause.sh`

- `pause.py`: on a cut-vs-control mismatch the control is re-run once on the same server. If the two
  controls differ (`control != control`), the verdict is a `NOTE: residency floor ...` carrying both
  control answers (tails, as the tool carries every answer) plus the cut's tail, and the step still
  passes (rc 0 - the gate's convention: a step's exit code is its verdict). Without the re-run's proof
  (control == control2), the mismatch stays the FAIL. On mortar the stock runs showed control1 !=
  control2 on one server, so the same-server re-run is a valid floor probe.
- `layer_pause.sh`: phase C's restart is factored into `fresh_engine` / `ask_control` (same behaviour);
  the verdict block compares L vs C (exit 0 equal / 3 differ). On 3: a phase C2 - another fresh engine,
  empty session dir - re-asks the control. C == C2 -> FAIL as before (the answers differ for real).
  C != C2 -> `NOTE: residency floor ...` printing BOTH control answers in full, exit 0.

## Files changed

- `tools/card_tests/cardrun.py` (step 1)
- `tools/card_tests/pause.py` (steps 1, 3)
- `tools/card_tests/layer_pause.sh` (steps 2, 3)
- `tools/card_tests/test_card_checks.py` (tests: the pin, drop_flag, the floor NOTE verdict)
- `tools/test_card_tools.py` (tests: layer_pause.sh's real config writer and both verdict comparators,
  extracted from the script's own heredocs and run on fixture configs / fabricated responses)

No engine, server or C++ file was touched - serve/qfn_engine.py and engines/qfn/serve/server.py are
unchanged, so no extract step was needed.

## Tests run (CPU only, one module at a time)

The plan names "tools/test_card_tests* / test_gate_g4*" - no file in this tree matches either glob. The
modules that actually cover these tools are used instead (noted as an open question below):

- `tools/card_tests/test_card_checks.py` - 68 tests, OK (cardrun's test_config surgery incl. the pin,
  pause.py's evidence/verdict incl. the floor NOTE, and the other card checks' parsing).
- `tools/test_card_tools.py` - 18 tests, OK (health.sh readiness, `bash -n` on every card_tests script,
  the bash-3.2 lint over the edited layer_pause.sh, and the new writer/verdict tests that run the
  script's real heredocs).
- `tools/gate/test_gate_fold.py` - 43 tests, OK (the G4 gate's step rule - the NOTE's rc 0 rides on it;
  g4.py itself unchanged).
- HIP syntax check (run as instructed, never deferred):
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> "HIP compiles clean for gfx1201" (app 2/2, engines/qfn 264/264, ggml 56/56, models 35/35,
  runtime 14/14, scratch 6/6, src 192/192, tests 75/75, tools 2/2).

## GPU / card tests left to the manager (none run here)

1. `./tools/card_tests/pause.py <CFG> --port 8091 --mode answer --out scratch/pause-a` and
   `--mode read` on a card that does not hold every expert (mortar): the pinned test copy's config
   (`scratch/pause-*/config.json`) must carry the three flags, `SAGUARO_ELASTIC_SLOTS_GIVE: "0"` and no
   `--expert-profile-save`; expect byte-identical cut/control answers (ref: 8/8 with this set), or the
   floor NOTE if the box's own answers are not reproducible.
2. `CFG=<CFG> ./tools/card_tests/layer_pause.sh --out scratch/layer-pause` on mortar (slot-read path,
   the gate's shape): the test copy (`scratch/layer-pause/layer-pause.json`) must carry the pins and
   the profile under the out folder; expect PASS as ref's p1/p2 did, and NOTE-not-FAIL on a floor.
3. The G4 gate over both steps:
   `tools/gate/run.py --gate G4 --host mortar --config <cfg> --g4-only pause,layer-pause`.
4. A mangonel run (every expert in VRAM) as the control-the-control: residency never moves there, so
   the pins change nothing and the steps must pass as before.

## Open questions

1. Item 1 vs item 2 for layer_pause.sh's expert profile - resolved as described above (keep under
   `--out`, per item 2); the stronger drop is a one-line change if the manager wants it.
2. The plan's test-module globs match no existing file; the tests went into the modules that cover the
   changed tools. If the manager wants modules literally named `tools/test_card_tests*.py` /
   `test_gate_g4*.py`, they can be split out.
3. Whether the engine itself (not serve's `learned_profile_args`) begins a start from an existing
   `--expert-profile-save` file: with the argument present, serve does not swap the load, but the
   engine's own behaviour CPU-side is not provable here - ref's p1/p2 (pinned, profile in play) passed,
   and pause.py's pin drops the save outright, so neither shipped path depends on the answer.