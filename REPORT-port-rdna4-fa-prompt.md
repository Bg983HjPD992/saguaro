# REPORT - port-rdna4-fa-prompt (Strata #9725 RDNA4 matrix-core prompt FA)

**Verdict: DOES-NOT-APPLY.** The upstream kernel has no target in this tree: q36
(Qwen3.6-35B-A3B, `qwen35moe`) is roadmap-only here - the family is recognised and refused
at load, and no q36 engine code exists in the working tree or at HEAD. The plan's own
"Use" section says the same ("No action now; nothing to port until a q36 engine exists").
Per the task rule ("if it does not apply, report DOES-NOT-APPLY with the evidence and
stop"), no code was changed, no switch added, no tests owed.

Base verified: branch `saguaro/q1-port-rdna4-fa-prompt` at `6741fa171e` "Saguaro 1.3.9",
tag `v1.3.9`, tip of `saguaro/q1-rel-139` - the plan's stated base.

## Evidence (file:line, all in this worktree)

1. **The family is refused, so there is no q36 code path to swap.**
   - `engines/qfn/src/program/generate.cpp:4308-4317` - the `--native` loader refuses a
     recognised-but-unrun family before anything else is judged: comment "a model family
     Strata recognises but has no engine path for yet (Qwen3.6-35B-A3B) is refused here"
     (:4308-4309), refusal `return 2` at :4315. (The plan cites :4306-4310 - the same code,
     ~2 lines of drift.)
   - `engines/qfn/include/strata/artifact/model_family.hpp:18` - `ModelFamily::Qwen35Moe`
     is a recognised family; `:54` - `model_family_runs()` is true only for `Qwen4Exp`;
     `:57-63` - `model_family_not_supported()` produces the refusal text ("...runs on the
     NVIDIA (CUDA) and AMD (HIP) builds of Strata; this build does not run it yet...").
2. **No q36 engine code exists here.**
   - `src/qwen35` does not exist (the roadmap's `src/qwen35/q36_engine.cu` citations point
     at the upstream Strata tree, not this one).
   - `git ls-tree HEAD engines/` lists exactly one engine: `engines/qfn`. The newest q36
     copy in git history is `engines/hy4` @ `7bc1bbb3ee` (upstream Strata `6e38f588a`,
     v0.1.64, per `ref/q36-notes.md:7-11`) - a history commit, not in the HEAD tree.
   - Grep for `q36_engine`/`qwen35` across `engines/` + `src/` finds only family
     recognition and geometry plumbing (`model_family.hpp`, `family_layout.hpp`,
     `geometry_table.hpp`, `gguf_reader.hpp`, `weights.cpp`, tests) - no engine, no
     attention kernel, nothing a flash-attention prompt kernel could replace.
3. **The roadmap is planning-only, as the plan states.**
   - `ROADMAP-q36.md:5` - "Planning only - no engine code was written for this roadmap.";
     `:7` - path B decided ("finish the q36 engine beside Flash-Next's"); phases P0-P7
     (`:131-187`) are all unstarted. The roadmap's "THE FAMILY SWITCH" citation
     (`generate.cpp:2962-2978`, `:68`) is upstream-side: in our tree those lines are
     pool-affinity code, further confirmation the engine is not here.
4. **The plan's Qwen4-precedent claims check out** (context for the "Use" section - our
   Qwen4 prompt attention already ships the same technique and gate shape, so nothing was
   owed on the current-fleet side either):
   - `engines/qfn/src/kernels/cuda/qsa_prompt_attn.cu:2484-2543` - the WMMA prompt-attention
     gate exactly as cited: gfx12 default-on on Linux (`SAGUARO_HIP_WMMA=0` off, Windows
     opt-in), `hip_wmma_mode_env`/`hip_wmma_arch`/`hip_wmma_auto_pick`/`hip_wmma_usable`,
     and the non-bitwise precedent in the comment: teacher-forced KL 0.0003 (28 prompts) /
     0.0014 (8 long documents) on an R9700, launch-failure fallback to the FP32 kernel.
   - `engines/qfn/src/core/arch_defaults.cpp:14` - `gfx_arch_is_gfx12(gcn_arch)` (the twin
     of upstream's `gfx_arch_is_gfx12_wmma`); `:117` - `{"SAGUARO_HIP_WMMA", "1"}`.
   - `engines/qfn/include/strata/core/gfx12_platform_defaults.hpp:13,15` -
     `kGfx12PromptDefaultsOn`, the Linux/Windows split the gate falls back to.
5. **No trace of the upstream item in our reference material.** `ref/q36-notes.md` (the
   roadmap's companion evidence file, 235 lines) and `SWITCH-TABLE.md` contain no #9725,
   flash-attention or `STRATA_Q36_FA` entry - the upstream kernel postdates the roadmap's
   notes, consistent with "design reference only".

## What changed

Nothing in code. This report is the only file added/committed. No switch was added (none
exists to gate: there is no q36 attention path), no tests were written (no change to test).

## Tests run

None. No code changed, so no test module is touched (task rule: run only the tests the
change touches). The CPU-only checks performed during verification were read-only greps and
`git ls-tree`/`git log` inspections listed above.

## Card tests owed

None. There is nothing to measure: no kernel added, no switch added, no behaviour changed.
(The upstream x1.13 -> x3.10 prompt-read curve on the RX 9070 XT is their measurement on
their tree, cited by the plan; it is not reproducible or owed here.)

## Open questions

1. **When this becomes applicable:** ROADMAP-q36 path B P0 (intake of Strata 0.2.24's
   `engine/src/qwen35`, `ROADMAP-q36.md:131-140`) is the first point a q36 engine exists
   here; the FA kernel's layout (online softmax, scores in registers, K/V read once per 8
   prompt rows, V staged transposed in LDS, 8 waves/KV head x 8 rows, 222 VGPRs, occupancy
   6, 42 KB LDS), its gfx12 WMMA-compiled-list gate with a CUDA stub, and its KL-gate
   methodology (11 shapes vs FP64 max rel err 2.7e-4..3.8e-4; teacher-forced KL
   2.2e-4..1.5e-2; switch-unset 10/10 identical) are the ready-made reference for q36
   prompt attention on gfx1201 at that point - mirrored by our Qwen4 precedent already
   shipping at `qsa_prompt_attn.cu:2484-2543`.
2. **Citation drift:** the plan's `generate.cpp:4306-4310` and the roadmap's
   `generate.cpp:2962-2978` do not land on the cited code in this tree (the former is
   ~2 lines off; the latter is upstream-side). Cosmetic; no action.
3. **Upstream retest dependency:** the plan notes the numbers rest on the Dec 13 retest on
   main `68d642db`; if path B is ever built, re-confirm against the Strata build in use at
   intake time (P0's q36_lgcmp KL gate is the place to wire it, `ROADMAP-q36.md:138-140`).