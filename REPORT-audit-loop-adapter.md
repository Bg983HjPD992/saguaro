# REPORT-audit-loop-adapter (1.3.8, shortlist-138 §3)

**Verdict: does not apply. No code changed. Stopped per the plan's gate.**

Plan: audit #9584 + #8548 (loop-adapter exposure, Strata, open - stale CPU-expert activations on repeated loop
passes under fetch admission + GDN LoRA value-head order), both gated on: does any fleet profile load a loop
adapter (generate.cpp:5805/5806)? "Audit our tree at the cited file:line first; if it does not apply, say so in
the report and stop."

## 1. The cited file:line - verified

`engines/qfn/src/program/generate.cpp:5805-5806` is exactly the loop adapter's load site - the one
`strata::kernels::loop_adapter_load(...)` call in the tree (the only other hit is the definition itself at
`src/kernels/cuda/loop_adapter.cu:952`). The block guarding it (`:5791-5812`) refuses the adapter on anything
but a single compute stage (`--layer-split`, `multi_gpu`, `split_devs`) and on `--batch > 0`. The other
`generate.cpp` (the root/maya engine, `src/program/generate.cpp`) has no loop-adapter code; its :5805/:5806 are
unrelated (image-record parsing). So the citation points at our qfn tree and lands.

## 2. The gate - does any fleet profile load a loop adapter? No.

* **Nothing in the repo writes the flag.** `--loop-adapter` appears outside the engine's own sources in exactly
  one file: `engines/qfn/strata_control/user_args.py:30-36`, which only *preserves* a flag a person set by hand
  in a model's run config (`strata-<model>.json` "user_args"); it never adds one. Setup (`saguaro.py`,
  `setup.py`), serve (`serve/server.py`, `serve/qfn_engine.py`'s `engine_args`), and the control-plane profiles
  (`strata_control/profiles.py`, `presets.py`, `tune_knobs.py`) contain no loop-adapter string. The three
  committed configs (`configs/Hy4-Flash-Maya-S-IQ2_S.json`, `configs/Inkling-2-Mini-UD-Q4_K_XL.json`,
  `...1card.json`) carry no "loop" anywhere. Git history: the only commit that ever added loop flags to a
  profile-like surface is `7c8efa80e4` (the app-side `LOOP_ENGINE_READY` table), and it is **not an ancestor of
  HEAD** - it lives on another branch; this tree has no `app/` and no `qwen4_family.py`.
* **Serve structurally cannot load it.** The server always starts the engine with batch slots: `engine_args` ->
  `parallel_args` (`serve/qfn_engine.py:4188-4211`) passes `--batch 1` when "parallel" is absent/false/1, and
  the engine refuses `--serve` with zero slots at `engines/qfn/src/program/generate.cpp:6880-6884` ("--serve
  needs --batch 1 or more ... the server passes --batch 1 by default", exit 2; `--slots` sets the same `o.batch`,
  `:3591`). With `o.batch >= 1` the adapter block's own refusal (`:5797-5802`: "--loop-adapter needs the main
  context's decode loop, which is gone (PLAN-solo-loop-removal step 4) ... so the adapter runs with a one-shot
  generate, not --serve", exit 2) fires before any load. Even a hand-added `user_args` `--loop-adapter` therefore
  kills the engine at startup under serve. (In the degenerate config that spells `--batch 0` by hand the adapter
  block's own check passes and the load would run, but the serve slot check at `:6880` then exits 2 before any
  request - a served profile still never answers through the adapter.)
* **The only live path is a hand-typed one-shot** `saguaro generate --loop-adapter <ckpt> ...` command line
  (CUDA/HIP builds only - `src/kernels/loop_adapter_stub.cpp` refuses every other backend - single stage, no
  `--batch`). No profile, config, preset, tuning run or smoke test in the tree drives that; `tools/card_tests/`
  and `bench/` never pass the flag.

So the gate's condition fails on both counts: no fleet profile loads a loop adapter, and a served one provably
cannot. #9584 and #8548 are loop-adapter exposures; with the adapter unreachable in any fleet configuration,
neither applies to this tree. Per the plan: said so here, and stopped. Nothing was ported, so no
output-changing switch and no NOTICE credit are owed (the existing port already carries its credit: the loop
adapter arrived byte-identical from upstream Strata in `433126c832`, and NOTICE.md:7/:12-24 credits Strata/Maya
house-wide).

## 3. What changed

Nothing. No source, config, doc or test file edited; `serve/qfn_engine.py` untouched (the generated-file rule
moot). The only file written is this report.

## 4. Tests run and results

None - there is no code change to verify, and the plan names no test module for the stop path. The off-card
suite the plan lists (nvcc/hipcc `-fsyntax-only`, `tools/check_non_linux.py`, `tools/check_hip_compat.py`) is
for ported code; with zero hunks there is nothing to syntax-check. (The ROCm 7.1 syntax toolchain the plan
names sits outside the worktree, so it was not touched either way.)

## 5. Card test the manager should run

None owed - nothing changed, so no card behaviour can have changed. (If a smoke is wanted anyway for the record:
launch the qfn engine under `--serve --batch 1 --loop-adapter <any-file>` and confirm the exit-2 refusal at
generate.cpp:5797-5802 prints and no adapter loads - under 5 minutes, no weights needed past option parsing...
but this is optional; the refusal path is untouched by this run.)

## 6. Open questions

1. **The ported code still carries the latent exposure.** The loop adapter in `engines/qfn` (kernels, loader,
   the verify/prefill wiring at `src/core/verify.cpp`, `src/prefill/prefill.cpp`) is the byte-identical port of
   upstream Strata's (`433126c832`, from Strata c620e729c + 0c63a902c + 1a26f5f85 + 0703867d1 + e3f62bfe9).
   #9584/#8548 are open upstream, so the same code patterns are presumably here - unreviewed and unfixed, but
   unreachable (section 2). If the Loop flags ever ship to this tree (the app-side `LOOP_ENGINE_READY` gate on
   the other branch, `7c8efa80e4`, is the visible trail), re-audit both issues and their fix patterns **before**
   any profile or setup path can write `--loop-adapter`.
2. **Hand-typed one-shot runs are the one live surface.** A person who types `--loop-adapter` into a one-shot
   `saguaro generate` (kept by `user_args.py`'s pass-through for served runs, typed directly for one-shots) runs
   code with the two open upstream bugs. Today that is an expert's experimental door, not a fleet path; if it is
   meant to stay open, the upstream fixes should be back-ported when they land rather than before.
3. The deployed llama-swap profiles live on the fleet machines, outside this repo; the gate answer rests on the
   repo's writers plus the engine's structural serve refusal (which no external profile can bypass - the engine
   exits 2 on `--serve` + `--loop-adapter` whatever the flag's source, either at the adapter block or at the
   serve slot check, and never serves through it). If a fleet box ever runs a one-shot `generate` profile with
   the flag, the answer changes - but that is not a serving profile.