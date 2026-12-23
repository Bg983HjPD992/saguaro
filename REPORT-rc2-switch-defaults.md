# REPORT-rc2-switch-defaults - the four unmeasured speed switches ship OFF (D-066, Ken 12-23)

The plan (PLAN-rc2-switch-defaults.md, base saguaro/q1-rc2) carried out step by step: the four NemoChonk /
Glimmer speed paths ref/REPORT-rc2-fresh-review.md's finding F4 lists now default to what v1.4.0-rc1 did,
"1" / the named value still turns each on, the tests pin both sides, the CHANGELOG's rc2 section carries the
one line, and every check the plan names ran here (CPU build, the two ctest labels, the HIP syntax check, the
CUDA compile of the touched files). No GPU was used: no GPU test binary, no engine, no nvidia-smi load - the
HIP check and the CUDA build are compile-only, and the card work is listed below for the manager.

## 1. What changed - the four defaults, each read against v1.4.0-rc1 first

Each switch's rc1 path was read in the rc1 tree (`git show v1.4.0-rc1:<file>`) before flipping; all four
rc1 paths still exist in the tree (nothing to STOP on, no old code revived):

| switch | rc1 did | was | now |
|---|---|---|---|
| `SAGUARO_GLM_MMVQ` (src/kernels/cuda/glimmer_linear.cu:291 `mmvq_switch`) | the rc1 file (450 lines) carries no MMVQ route at all - every decode GEMV took the per-row kernel | unset or any value but `0` routes | unset keeps the per-row kernel (the rc1 path); `=1` routes |
| `NEMOCHONK_MMVQ_IL` (models/nemochonk/kernels/mm_il_table.hpp:154 `il_on`) | the rc1 tree has no mm_il_table.hpp - the old fixed-geometry kernels always ran | unset or any value but `0` takes the table | unset keeps the old dispatch everywhere (tables, env rows and tune hook all decline); `=1` takes the table path |
| `NcOptions::gdp_fused` + `NEMOCHONK_GDP_FUSED` (nc_model.hpp:70, nc_model.cpp:1114 `gdp_fused_env_on/off`, gate :1209) | the rc1 nc_model.cpp has no fused chain - the plain chain always ran | option default `true`, env off only at `=0` | option default `false` (the plain chain); `NEMOCHONK_GDP_FUSED=1` or the option turns the fused chain on, `=0` keeps it off (the veto, as before) |
| `NcOptions::gdp_replay` + `NEMOCHONK_GDP_ROLLBACK` (nc_model.hpp:85, nc_model.cpp:2092 `replay_on`) | the rc1 nc_model.cpp has no replay arm - the rollback always took per-position D2D snapshots | option default `true`, env `=snapshot` forced the old path | option default `false` (the snapshot path); `NEMOCHONK_GDP_ROLLBACK=replay` or the option runs the replay arm, `=snapshot` (or unset) keeps the old path everywhere (the A/B's arm); the geometry's fit gate is unchanged |

Why the two GDP env arms became turn-ons instead of vetoes: the options now default to the rc1 side and the
serving path takes the factory's defaults (`options_of`, nc_model.cpp:2389), so a veto-only env arm could
never turn the path on in serving - the plan's "'1' / the named value still turns it on" forces the env to
carry the turn-on by itself. The gates are `(option || env-on) && !env-veto`: the named value still turns the
path on with nothing else set, and `=0` / `=snapshot` still force the rc1 paths everywhere (the old contract,
and tools/card_tests/rc2_window/switches.json's off side, keep their meaning). Both paths stay bit-identical
(gdp_fused_test / gdp_replay_test / the route test's contracts), so nothing changes in how a model answers -
only which code path runs until the card window measures.

Comments updated to the new defaults in the same commit: include/maya/kernels/glm_mmvq.hpp's route docs
(the kOldKernel bullet and route()'s `on` parameter), mm_il_table.hpp's switch block, moe_gpu.cu's launch_gemv
decline note (:1238), nc_model.hpp's NcOptions and nc_model.cpp's gdp_layer / replay_on blocks.

### The same-kind switches added since rc1 (the plan's list item), checked and left as they are

- `SAGUARO_GLM_TP_FUSE` (models/glimmer/glm_model.cpp:231 `fused_tp_switch`, added 09d434397c): off already -
  `=1` only, unset or anything else keeps today's all-reduce. Unchanged.
- `NEMOCHONK_SYNC` (models/nemochonk/kernels/gdp.cu:31, gdp_chunk.cu:56, hc.cu:31; added since rc1): a
  debugging aid, `=1` puts a host sync after each launch; off by default. Unchanged.
- `NEMOCHONK_MMVQ_IL_ROWS` (mm_il_table.hpp:103): the no-rebuild rows-a-warp table override for tests /
  benchmarks (the tune hook's env shape); unset by default. Unchanged.
- `NEMOCHONK_EP_SHARE` (nc_experts.cpp:202, added d280427690 with nc-speed-ep part 3): the EP pool's share
  lever, 0.05 .. 0.95, default 0.5 - not an on/off speed path. Unchanged.
- `NEMOCHONK_EP`: NOT added since rc1 - it exists in the rc1 tree (rc1's nc_model.cpp:1517-1518), unchanged
  here. The plan's "off already" holds for the default single-card placement (the gate at nc_model.cpp:880
  needs `tpw == 2`, a two-member group); under a TP2 placement it is on by default unless `=0`. Flagged in
  Open questions in case the manager meant a full flip.
- `NEMOCHONK_MMQ` - what its default changes for a Q8_0 / MXFP4 file, as the plan asks. The plan says it came
  with the K-quant job; as found, the switch and the Q8_0 route predate rc1 (the rc1 tree's nc_ops_gpu.cu
  already carries `mmq_on` and `kMmqMinRows = 9`), and the K-quant job (748e406b58, nc-dense-k-types step 2)
  extended the SAME switch to Q4_K / Q5_K / Q6_K ("the same switch Q8_0 uses", its report). It is
  compile-time CUDA-only: `NEMOCHONK_MMQ=1` is defined on nemochonk_model only when `maya_mmq` links
  (models/nemochonk/CMakeLists.txt:110, `MAYA_ENABLE_CUDA` required; HIP never defines it - HIP takes
  `k::mm` everywhere). At runtime it is on unless `NEMOCHONK_MMQ=0` (nc_ops_gpu.cu:150). What the default
  changes:
  - **Q8_0 files**: the prompt's dense matmuls (ops::matmul, nc_ops_gpu.cu:207) with 9+ rows
    (`kMmqMinRows`), 256-multiple widths and a `mmq::supported` type take llama.cpp's MMQ route - q8_1 DS-layout
    activations, int8 tensor cores, f32 out (src/prefill/moe_mmq.cu) - instead of the family's own Q8_0 GEMM.
    Decode GEMVs (rows < 9) and small / ragged prompt products are untouched. The Q8_0 route itself is what
    rc1 did, byte for byte (the K-quant job's report pins Q8_0 / F32 / BF16 identity: Q8_0's quantize type and
    Product.type see the same value).
  - **MXFP4 files**: nothing - MXFP4 (ggml 39) is no MMQ type (`mmq::supported`, src/prefill/moe_mmq.cu:97,
    lists Q2_0 / IQ2_* / IQ3_* / IQ4_* / IQ1_S / Q8_0 / Q2_K / Q3_K / Q4_K / Q5_K / Q6_K, not MXFP4). The
    MXFP4 tensors are the MoE experts; their GEMVs run the MoE library's kernels (gemv_kernel /
    gemv_mx_rows_kernel through moe_gpu.cu's launch_gemv), whose geometry switch is `NEMOCHONK_MMVQ_IL` -
    flipped above. The MXFP4 file's dense part is Q8_0 / BF16 (the dense_k_types fixture's reading of the two
    ggml-org files), so its Q8_0 dense tensors change exactly as a Q8_0 file's do.
  - Left at its default (the plan says "say what", not flip). The K-quant route's own open question
    (nc-dense-k-types REPORT Q3: MMQ on by default for K-quant prompts) stays the manager's.

## 2. Files changed

Code (commit 606b1f0ae1, plan step 1):
- src/kernels/cuda/glimmer_linear.cu - `mmvq_switch`: off unless `=1`
- include/maya/kernels/glm_mmvq.hpp - route docs' switch wording
- models/nemochonk/kernels/mm_il_table.hpp - `il_on`: off unless `=1`
- models/nemochonk/moe/moe_gpu.cu - launch_gemv's decline comment
- models/nemochonk/model/nc_model.hpp - `gdp_fused` / `gdp_replay` default false + the option docs
- models/nemochonk/model/nc_model.cpp - `gdp_fused_env_on/off` (:1114), the fused gate (:1209), `replay_on`
  (:2092) + the switch comments

Tests (commits b71aa4e449 + 5e1aaf3f95, plan step 2):
- models/nemochonk/tests/mm_il_table_test.cpp - a new `unset` scenario pins the rc2 default (nothing set:
  `il_on` off, `gemv_rows` declines to the old dispatch on every keyed card and row count, the tune hook
  cannot force a kernel past the switch, `rows_for` still answers); the old `default` scenario becomes `on`
  (`=1`, the table path); `envrow` / `envbad` set the switch on (their `gemv_rows` checks are the
  dispatcher's gate)
- models/nemochonk/tests/gdp_replay_test.cpp - the three replay-arm models set `NcOptions::gdp_replay = true`
  explicitly (model_identity, mode_refusal, save_restore - the last one the first ctest run caught relying on
  the old default: 368 checks, 1 failed, fixed in 5e1aaf3f95)
- models/nemochonk/tests/gdp_replay_tp_test.cpp - the replay model's option set explicitly
- models/nemochonk/tests/mm_gemv_parity_device_test.cpp - sets `NEMOCHONK_MMVQ_IL=1` at the first line of
  main, before the read-once statics (its every comparison is the table path's; built not run - a card test)
- models/glimmer/tests/glm_mmvq_route_test.cpp - the switch bullet's comment notes the unset default (the
  `route()` calls pin the pure decision with explicit on / off - unchanged)

CHANGELOG (commit 788aeebc0e, plan step 3):
- CHANGELOG.md - one line in "1.4.0-rc2 - fixed since rc1": "New speed paths for NemoChonk and Glimmer are
  in, off until measured on a card: `SAGUARO_GLM_MMVQ=1` ..., `NEMOCHONK_MMVQ_IL=1` ...,
  `NEMOCHONK_GDP_FUSED=1` ... and `NEMOCHONK_GDP_ROLLBACK=replay` ... With nothing set the 1.4.0-rc1 paths
  run; each path answers the same bits as the other." It replaces the per-switch "how to turn it off" lines
  q1-rc2-windows-nc-gl's brief asked for (they never landed in the file - nothing to remove).

Untouched, verified: tools/card_tests/rc2_window/switches.json (both sides explicit already - off `=0` /
`=snapshot`, on `=1` / `=replay`; the off side now equals the shipped default, the on side the measured path),
serve/env_switches.py (the `SAGUARO_GLM_MMVQ` name is still read; `tools/gen_env_switch_table.py --check`
rc 0), serve/qfn_engine.py and engines/ (no diff path there; the switch lives in src/kernels/cuda/),
config/env_reads_allow.txt (the glimmer_linear.cu entry stays valid).

## 3. Tests run and results (CPU / build only, one at a time, no GPU)

- CPU build: `cmake -S . -B scratch/build-cpu -DMAYA_GGML_DIR=<the pinned llama.cpp 3cf03257 toolchain
  checkout> -DMAYA_BUILD_TESTS=ON`, `cmake --build -j 40` -> rc 0 (scratch/build-cpu.log; the two warnings
  are the pre-existing engine_server.cpp unused-function and a system header's -Wfree-nonheap-object, both
  outside the diff). Note: the tree's tests default OFF without tests/CMakeLists.txt (the family's tests
  register under models/), so -DMAYA_BUILD_TESTS=ON is explicit.
- `ctest -L nemochonk`: first run 36/37 - nemochonk_gdp_replay_test's save_restore failed at the
  gdp_replay_active pin (it ran under the replay arm by relying on the old default; fixed in 5e1aaf3f95);
  re-run whole: **37/37 passed** (scratch/ctest-nemochonk.out, scratch/ctest-gdp_replay.out,
  scratch/ctest-nemochonk2.out). The mm_il_table test's five scenarios: unset 39 checks, on 51, off 39,
  envrow 7, envbad 3 - all OK.
- `ctest -L glimmer`: **33/33 passed** (scratch/ctest-glimmer.out).
- HIP syntax check (never deferred), the brief's exact command:
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> **rc 0**: app 2/2, engines/qfn 264/264, ggml 56/56, models/ 36/36, runtime/ 14/14, scratch 6/6,
  src/ 192/192, tests/ 75/75, tools/ 2/2 - HIP compiles clean for gfx1201 (scratch/hip_syntax_check.out).
- CUDA compile of the touched files (-j 6, as the plan names): fresh dir
  `scratch/build-cuda`, `-DMAYA_ENABLE_CUDA=ON -DMAYA_BUILD_TESTS=ON -DMAYA_GGML_DIR=<the pinned checkout>
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75` (the first configure
  refused `native` - no GPU of this PC's was detected, as expected on this box; 75 is the family's T4
  architecture and the house convention). Targets: maya_kernels (glimmer_linear.cu), nemochonk_kernels
  (mm_launch.cu, the header's dense launcher), nemochonk_moe (moe_gpu.cu), nemochonk_model (nc_model.cpp,
  nc_ops_gpu.cu), nemochonk_gdp_test, nemochonk_gdp_fused_test, nemochonk_gdp_replay_test,
  nemochonk_mm_il_table_test, nemochonk_mm_gemv_parity_device_test, glm_mmvq_device_test,
  glm_mmvq_route_test, glimmer_model -> **rc 0**; every touched source force-recompiled
  (scratch/build-cuda2.log): **rc 0, zero warnings, zero errors**. Built, not run. (nemochonk_gdp_replay_tp_test
  is a fake-backend target - not in the CUDA build; the CPU build ran it: passed.)
- `python3 tools/gen_env_switch_table.py --check` -> rc 0 (scratch/env_switch_check.out).

## 4. GPU work owed to the manager (never run here - the cards serve other work)

1. `nemochonk_mm_gemv_parity_device_test` (label nemochonk-device; built in scratch/build-cuda, sm_75) -
   now sets `NEMOCHONK_MMVQ_IL=1` itself at main's first line; run once per card.
2. `glm_mmvq_device_test` (label glimmer-device; built in scratch/build-cuda, not run).
3. The rest of the nemochonk-device / glimmer-device labels under the GPU build (dsa / mqa / mm / ep_merge /
   dsa_topk_launch device tests, the glimmer device tests) - unchanged by this diff, part of the same card
   batch; the rc2 fresh review's device list (ref/REPORT-rc2-fresh-review.md:180) still stands.
4. The rc2 card window itself (tools/card_tests/rc2_window's five steps, under the clocks lock and a
   card_hold): switches.json needs no change - its off side now equals the shipped default, its on side the
   measured path; a path the window measures faster (and bit-identical) ships ON by the manager flipping its
   one-line default afterwards.
5. The P40 (sm_61) and RX 9070 XT (gfx1201) rows-a-warp table sweeps (mm_il_table's design-default tables
   until read off card - unchanged from nc-speed-mmvq), and the +5-10 % decode A/B against the
   210 / 130 GB/s baselines.
6. The MMQ A/B (`NEMOCHONK_MMQ=1` vs `=0`, logits within the tensor-core bar + the prompt tok/s) for the
   K-quant files - unchanged from nc-dense-k-types, still owed.
7. The CUDA sm_61 (P40) build on the manager's CUDA 12.x host - CUDA 13.1 here cannot target sm_61.

## 5. Open questions

1. `NEMOCHONK_EP`: the plan's "off already" holds for the single-card default, but under a TP2 placement it
   is on by default unless `=0` (and it predates rc1, so it is not one of the four). Left as it is - flip or
   keep is the manager's call.
2. `NEMOCHONK_MMQ` on by default for the K-quant prompt route (nc-dense-k-types REPORT Q3): stated in §1 as
   the plan asks ("say what its default changes"); not flipped - if the K-quant route should also wait for
   the card window, the exact arm is one env var and the flip is a one-line gate change.
3. The two GDP switches' env arms are turn-ons (`=1` / `=replay`) ANDed with the programmatic option and the
   old vetoes - forced by "the named value still turns it on" meeting the factory's off defaults (§1). If the
   manager wants the env to veto only, serving could never enable the paths; noted, not re-litigated.
4. The fused+replay combined window path (REPORT-int-speed-a's open question, unchanged): with both switches
   off by default it runs only when both are on, and the window's switches step measures one switch at a
   time (switches.json's arms are independent) - the combined path stays unmeasured until someone sets both.
5. The plan's "NEMOCHONK_MMQ came with the K-quant job" is not quite the tree's history: the switch and the
   Q8_0 route predate rc1; the K-quant job extended the same switch to Q4_K / Q5_K / Q6_K (§1). Reported as
   found.

## 6. Plan conformance

| plan item | status | evidence |
|---|---|---|
| 1. Each switch's default becomes what v1.4.0-rc1 did; "1" / the named value still turns it on; STOP if an rc1 path is gone | done - all four flipped, all four rc1 paths read in the rc1 tree and all four still present (no STOP) | §1's table with the rc1 reads; commit 606b1f0ae1 |
| 1 (list item). Others of the same kind added since rc1, listed; TP_FUSE / EP off already; NEMOCHONK_MMQ's default stated for Q8_0 / MXFP4 | done - TP_FUSE off (=1 only); NEMOCHONK_EP predates rc1, off under the single-card default, on under TP2 unless =0 (open question 1); NEMOCHONK_SYNC / _MMVQ_IL_ROWS / _EP_SHARE listed; NEMOCHONK_MMQ stated (§1's last block), left at its default | §1; commit 606b1f0ae1's message |
| 2. Tests: with nothing set the rc1 path is taken; with the switch the new one; switches.json still names both sides explicitly | done - mm_il_table_test's unset / on scenarios, the gdp_replay tests' explicit arms, the device test's self-set =1; switches.json unchanged (both sides explicit already) | §2, §3; commits b71aa4e449 + 5e1aaf3f95 |
| 3. CHANGELOG rc2: the one line, replacing the brief's per-switch "how to turn it off" lines | done - one line in "1.4.0-rc2 - fixed since rc1"; the per-switch lines never landed, nothing to remove | §2; commit 788aeebc0e |
| CPU build + nemochonk / glimmer ctests | done - rc 0; 37/37 and 33/33 (one caught-and-fixed failure on the way) | §3; scratch/build-cpu.log, scratch/ctest-nemochonk2.out, scratch/ctest-glimmer.out |
| HIP syntax check (never deferred) | done - rc 0, every source clean for gfx1201 | §3; scratch/hip_syntax_check.out |
| CUDA compile of the touched files (-j 6) | done - rc 0, forced recompile of every touched source: zero warnings, zero errors; built not run | §3; scratch/build-cuda2.log |
| No GPU use | done - no GPU test binary, no engine, no nvidia-smi load; the card work listed for the manager | §4 |

## 7. Commits (the manager pushes; nothing pushed here)

- 606b1f0ae1 - step 1: the four defaults flipped to the rc1 paths (+ the same-kind list in the message)
- b71aa4e449 - step 2: the tests pin both sides
- 788aeebc0e - step 3: the CHANGELOG's rc2 line
- 5e1aaf3f95 - step 2 fix: gdp_replay_test's save_restore sets the replay option explicitly
- (this report) - REPORT-rc2-switch-defaults.md, tracked with `git add -f` past the shared exclude as the
  house record does; PLAN-rc2-switch-defaults.md left untracked as found

Rules checked: no GPU test binary, no engine, no nvidia-smi / rocm-smi load (the HIP check and the CUDA build
are compile-only); no card held, none needed; worktree-contained - every log and both build dirs under
scratch/ (gitignored), the toolchain paths appear only as the harness's HIP arguments and the pinned ggml
checkout the builds name; relative paths only; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents;
no questions asked; no Co-Authored-By / Claude-Session / Assisted-by lines; no `git add -A` (named paths
only); serve/qfn_engine.py and engines/ untouched (the prescribed edit path never needed - no engines/ file
changed); nothing pushed.