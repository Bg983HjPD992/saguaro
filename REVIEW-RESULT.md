# REVIEW-RESULT - nc-dense-k-types (NemoChonk's dense weights in Q4_K / Q5_K / Q6_K on the GPU, for the quant menu)

MERGE-WITH-NITS

Read-only review of `git diff 4bff7e0869d02459d29f806aa16be546893b81da..HEAD` (the step 0 merge `c1208b3647`,
step 1 `3ce71294fe`, steps 2+3 `748e406b58`, the report `321c7a1d56`; 16 files, +1755/-553, all
`models/nemochonk/**` plus the report) against PLAN-nc-dense-k-types.md (under the manager's 12-23 READ FIRST
note, which is binding) and REPORT-nc-dense-k-types.md. 14 of the 16 files are new or carry the K-quant
additions; `serve/qfn_engine.py` and everything under `engines/` are untouched (0-line diffs). Every plan item
is done and verified first-hand here; the plan's own checks (the CUDA build, the HIP syntax check) and the
test modules the plan names were re-run at this tip, CPU / build only, no GPU program, no engine, no
`nvidia-smi`. Three nits, none a correctness bug, none a missing or deferred item, so the verdict is
MERGE-WITH-NITS. Nothing here is a manager action, a missing tool or a scope decision the coder cannot fix, so
no BLOCKED.md is owed. Pushing is the manager's job; the branch's commits are the plan's "push" step's
satisfaction (REVIEW-BRIEF 12-20).

## What I re-ran first-hand (CPU / build only)

- **CPU build** (`scratch/build-merge-cpu/`, up to date with HEAD, `ninja` rc 0): the plan's test modules, one
  at a time - `nemochonk_dense_k_types_test` **284 checks, 0 failed**; `nemochonk_mm_kquant_test` **101 / 0**
  (the K-quant matmuls bit-exact vs ggml-cpu's own generic rows and the MoE library's `dense_mm`, and
  `mm_row_bytes == moe::row_bytes == ggml_row_size` - the row-stride arithmetic the split's offsets index by);
  `nemochonk_mm_device_test` **28 / 0** (the device kernels' logic vs the CPU backend, one thread at a time);
  `nemochonk_dense_test` **345 / 0**, worst rel 4.95e-08; `nemochonk_mm_il_table_test` OK (the base's Q8_0
  MMVQ table guard, unchanged). All match the report's section 6.1.
- **The step 1 test's GPU-build arm** - the one the coder's CUDA build did not exercise (theirs was
  `MAYA_BUILD_TESTS=OFF`, REPORT section 6.2). I reconfigured `scratch/build-cuda` with
  `-DMAYA_BUILD_TESTS=ON`, built `nemochonk_dense_k_types_test` against `nc_ops_gpu.cu` (the CUDA build's
  `nemochonk_model` compiles `nc_ops_gpu.cu`, not `nc_ops_cpu.cpp` - CMakeLists.txt:90-94), and ran it with
  `CUDA_VISIBLE_DEVICES=""`: **284 checks, 0 failed**. So the GPU build's own `mat_supported` (mm_type) is
  verified off-card to take the six dense types and refuse IQ4_XS - the seam pinned on the card build's side
  too. Logs: `scratch/review-cfg-cuda-tests.log`, `scratch/review-build-cuda-test.log`; I then restored
  `MAYA_BUILD_TESTS=OFF` to the documented state.
- **CUDA sm_75 build** (`scratch/build-cuda/`, nvcc 13.1, `MAYA_NATIVE_EXPERTS=ON` so `maya_mmq` really
  builds): I deleted and rebuilt the three CUDA objects the diff touches - `mm.cu.o`, `mm_launch.cu.o`,
  `nc_ops_gpu.cu.o` - rc 0, **zero warnings, zero errors** (`scratch/review-build-cuda2.log`), and the
  relinked `nemochonk_model_run` resolves the new gate's symbol `maya::prefill::mmq::supported(int)` and
  carries `mul_mat_q_case<(ggml_type)12/13/14>` (Q4_K / Q5_K / Q6_K) plus the `mmq-instance-q4_k / q5_k /
  q6_k.cu` objects - the MMQ route exists at runtime, not only at link. `flags.make` carries
  `-DNEMOCHONK_MMQ=1` on `nc_ops_gpu.cu`'s compile, so the MMQ block compiled, it was not skipped.
- **HIP syntax check** (the brief's exact command, `--rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`): **rc 0** - app 2/2, engines/qfn 264/264,
  ggml 56/56, models/ 36/36, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for
  gfx1201 (`scratch/review-hip-check.log`), identical to the report's section 6.3. The two toolchain paths
  appear only as the brief's HIP arguments.

## The merge (step 0) - both sides kept, the base's paths byte-identical

The one code conflict, `models/nemochonk/kernels/mm.cu`, is resolved keeping both sides, as the plan's READ
FIRST requires. I diffed the merged functions against the base (`4bff7e0869`) directly:

- The base's `mm()` Q8_0 / MMVQ dispatch is preserved byte for byte: the merged `mm()`
  (`kernels/mm_launch.cu:415`) differs from the base's only by the branch's K-quant branch inserted at the
  top (`mm_launch.cu:420-436`); every other line is the base's.
- `mm_q8_multi`, `ffn_dense`, `ffn_relu2_clamp`, the five base kernels (`mm_round_el_kernel`,
  `mm_round_q8_kernel`, `mm_kernel`, `ffn_relu2_clamp_kernel`) and `mm_dp4a` are **byte-identical** to the
  base (each diffed clean). The base's MMVQ kernels (`mm_tiled_kernel`, `mm_q8_codes_kernel`,
  `mm_q8_tiled_kernel`, `mm_q8_gemv_kernel`, `mm_q8_multi_kernel`) moved to `mm_launch.cu` unchanged.
- The branch's K-quant kernels (`mm_kquant_gemv_kernel`, `mm_kquant_gemm_kernel`, `mm_round_q8k_kernel`) and
  the Q8_K quantizer + the eight-lane `vec_dot_q{4,5,6}_K_q8_K` rows live in `mm.cu` / `mm_body.inc` over the
  shared `mm_body.inc`, the dsa / mqa split shape. `mm_body.inc`'s `mm_kquant_row_dot` / `nc_q8_K_block` are
  the MoE library's `kquant_row_dot` / `q8_K_quant` (`moe/moe.hpp:155,695`) transcribed op for op - I spot-
  checked both against the library and they match; the branch's prior review (34a2162134) verified the whole
  transcription and the manager's 12-23 note accepted that reading.
- The branch's task papers are dropped: `git ls-tree c1208b3647` carries no `PLAN-nc-dense-kquant*` /
  `REPORT-nc-dense-kquant*` / `BLOCKED` (the branch tip `a00eb7ee9e` carried its REPORT; it left the tree at
  the merge). `REVIEW-RESULT.md` keeps the base's record net (the diff is net-zero on it; the branch's
  FIX-FIRST review stays in history at 34a2162134).

## Feature OFF / byte-identity (the brief's first check)

The new MMQ gate is equivalent to the old one for every type that loaded before this run, so the Q8_0 / F32 /
BF16 paths are byte-identical:

- `matmul`'s gate went from `m.type == moe::kTypeQ8_0` to `maya::prefill::mmq::supported((int) m.type)`
  (`nc_ops_gpu.cu:210`). `supported()` (src/prefill/moe_mmq.cu:97) is true for Q8_0 (8) - the same type the
  old hardcoded `kGgmlQ8_0 = 8` quantized with - and false for F32 (0) and BF16 (30), which therefore skip the
  MMQ block and take `k::mm` exactly as before. `mmq_prepare` now passes the weight's type to `quantize()` and
  `mmq_run` sets `Product.type = m.type` (`nc_ops_gpu.cu:174,180`); for Q8_0 both see 8, the value they always
  saw. This is the DS4 dense pattern verbatim (`src/ds4/ds4_iq.cu`'s `mmq_gate_up` / `mmq_down` quantize with
  the weight's type and set `p.type` to it).
- `matmul_multi`'s shared-quantization fast path stays Q8_0-only (its `same` gate, `nc_ops_gpu.cu:240`,
  requires every output Q8_0), so its `mmq_prepare` call sees type 8 as before; a K-quant group's outputs take
  the per-output `matmul`, each through the MMQ route (the report's open question Q2 - correct, the
  activations re-quantized per output).
- The K-quant activation layout is type-correct: `quantize()`'s type reaches `mmq_get_q8_1_ds_layout`
  (pinned mmq.cuh:84), which gives Q4_K / Q5_K the DS4 layout and Q6_K the D4 layout - llama.cpp's own pairing
  with `mul_mat_q_case<Q4_K / Q5_K / Q6_K>`, all of which `Context::run`'s dispatch carries
  (src/prefill/moe_mmq.cu:150-152). The `q8_bytes` activation buffer is sized in `block_q8_1_mmq` blocks, a
  union whose DS-layout variants are all the same size, so the buffer is type-independent and never overrun.
- The MMQ row gate is unchanged (`rows >= 9`, `in % 256 == 0`, `nc_ops_gpu.cu:161`), so K-quant decode (rows
  == 1) and any ragged-cols product keep step 0's exact GEMV / GEMM; `in % 256 == 0` also makes
  `Context::run`'s `bpr = w_cols / 256` exact for the K-quants.
- With the switch off (`NEMOCHONK_MMQ=0` at runtime, or the CUDA-only compile switch undefined on HIP),
  `mmq_prepare` returns null and step 0's exact GEMV / GEMM runs - the A/B arm, one env var away.

## The paths (step 3) - each read against nc_model.cpp, no gap found

I verified the report's section 5 path-by-path against the code:

- **Solo decode + prompt chunks**: the `mat` lambda's `ops::mat_supported` gate (`nc_model.cpp:353`) to
  `matmul` - the routing table the report's section 2 gives.
- **The head**: the same `mat` lambda, or `head_split_on`'s split; `head_split_on`
  (`nc_model.cpp:1648`) is `dev::on_device() && ops::mat_supported(type) && !getenv("NEMOCHONK_HEAD_ONE")` -
  its type part is `mat_supported`'s. The split's per-stage rows are indexed by `moe::row_bytes`
  (`nc_model.cpp:428-440`), a row (vocab) split that lands each part's rows on whole 256-value blocks; each
  part runs `ops::matmul` (`nc_model.cpp:1657,1682,1688`), so a K-quant head takes the new route.
- **The MTP drafter**: the block's `nextn.eh_proj` resolves through the same `mat` lambda
  (`nc_model.cpp:498`); an MTP block takes `fs = -1` (`nc_model.cpp:509`'s `b.mtp ? -1 : ...`), so it never
  pair-splits.
- **The token embedding rows**: host-side `moe::decode_row` (`nc_model.cpp:674`) behind the
  `type_supported || F16` gate (`nc_model.cpp:420`); the MoE library carries the K-quants
  (`moe_types.hpp:45`), and `dense_k_types_test` pins the gate + a zero-block decode per type.
- **The tensor-parallel split**: the grouped GEMV takes Q8_0 rows only (`nc_model.cpp:386`'s
  `info(n).type != moe::kTypeQ8_0 -> nullptr`), so the K-quants refuse the split and run the stage's card alone
  through `mat` (`mat_or`'s false arm, `nc_model.cpp:524-527`, and the forward's else arm `matmul_multi`,
  `nc_model.cpp:808-812`). That is the plan's "a split must land on them or refuse the split, not the file" -
  the refuse arm, the same single-card arm BF16 / F32 dense always took. No split in the tree cuts the `in`
  dimension (the split and the head split both cut rows), so the 256-value-block alignment the plan names is
  never at risk; `shape_only` (`nc_model.cpp:400`) is a shape descriptor with no type gate.
- **CUDA and HIP both**: CUDA carries both routes (MMQ for the prompt chunks, `k::mm` for the rest); HIP
  carries `k::mm` everywhere - `NEMOCHONK_MMQ` is CUDA-only (CMakeLists.txt:108 ties it to `MAYA_ENABLE_CUDA`),
  so on a HIP card every K-quant row count takes step 0's GEMV / GEMM, which the HIP check compiles clean for
  gfx1201 (the step 2+3 diff is wholly inside `#if NEMOCHONK_MMQ`, invisible to the HIP compile).

The K-quant shared-memory staging the launchers size (`in_dim + in_dim / 256 * 4` bytes,
`mm_launch.cu:424`) never opts in past the 48 KB default - the prior review's O1 - but for NemoChonk Nano it is
moot: E = 6144 (V = 131072 x E = 6144 = 805,306,368 = the head/embd Q8_0 byte figure at
ref/gguf-headers-nemochonk.md:17), so the dense `in_dim` is at most 6144 and the staging is ~6.2 KB, far under
48 KB. Not a defect for this family.

## Findings

### FIX-FIRST

None. Every numbered plan item is done (the table below); no test changed from "answered" to "refused/fails";
no assertion is weakened (every test in the diff is new, and `tests/device/cuda_runtime.h`'s added
`__shfl_xor_sync` stub is purely additive for the new device test - it does not touch the dsa / mqa device
tests' behaviour); no correctness bug found.

### Nits

- **N1 - REPORT section 3's third seam reason is factually wrong, and it matters for the manager's Q1.**
  REPORT:65 says the types job "does not carry IQ4_XS: the MoE library has no `kTypeIQ4_XS`, the mm library no
  MmWeight for it, **and MMQ's `supported()` does not take it**." The first two are true; the third is not.
  `maya::prefill::mmq::supported()` - the very gate section 4 names - **does** take IQ4_XS
  (src/prefill/moe_mmq.cu:100, `case GGML_TYPE_IQ4_XS:`), its dispatch carries `mul_mat_q_case<IQ4_XS>`
  (src/prefill/moe_mmq.cu:145), and `mmq_get_q8_1_ds_layout` gives IQ4_XS the D4 activation layout
  (pinned mmq.cuh:94-96). The seam holds - but via the mm library's `mat_supported` gate: `mm_type`
  (`nc_ops_gpu.cu:115-124`) has no IQ4_XS arm, so the `mat` lambda throws at bind
  (`nc_model.cpp:353-355`, "ggml type 23 has no dense matmul on this backend") before any MMQ call, and
  `dense_k_types_test` pins that refusal on every test. The behaviour is correct and pinned either way; the
  inaccuracy is in the report's account of why. For the manager's Q1 (carry IQ4_XS or leave the seam) the
  accurate picture is cheaper than section 3 implies: an IQ4_XS carry would need the mm library's exact route
  (an `MmWeight` arm + `mm_type` + a `kquant_row_dot` case + the MoE `kType`), but the MMQ prompt route would
  come for free - the library already carries IQ4_XS end to end. The coder cannot fix this alone (it is a
  report-accuracy correction plus the manager's Q1 scope call), so it is a nit here, not a FIX-FIRST ground;
  the manager should read it before deciding Q1.
- **N2 - the step 1 test's contract carries F32 but no fixture tensor exercises it.**
  `dense_k_types_test.cpp:71-74`'s `dense_taken()` includes `moe::kTypeF32`, but no entry in
  `dense_k_types_fixture.hpp` is F32, so `CHECK(ops::mat_supported(d.type) == want)` never runs with F32 - a
  regression that dropped F32 from `mm_type` would not turn this test red. F32 is a pre-existing accepted type
  (the base's `mm_type` maps it, unchanged by this run) and is covered by `nemochonk_dense_test`, so this is a
  fixture-coverage gap, not a behaviour gap. One F32 fixture entry would close it, but the coder cannot know
  which file's `mat` tensor is F32 without the published headers (see I1 / I2), so it is left as a nit.
- **N3 - `kernels/mm_device.hpp` has no trailing newline at EOF** (`mm_device.hpp:31`). Cosmetic.

### INFO (no action asked)

- **I1 - the fixture's per-tensor assignment is representative, disclosed, and sourced from the plan's own
  enumeration.** `dense_k_types_fixture.hpp:8-14` discloses that Hugging Face answered 504 for all six files,
  so within a mixed-type file the per-tensor assignment is representative - it carries every type the file's
  dense part holds, which is what the per-type acceptance turns on. The source is PLAN-nc-dense-k-types's own
  enumeration (the binding source); note that three of the four UD files (UD-Q2_K_XL, UD-Q3_K_XL, UD-IQ3_XXS)
  are not in `ref/gguf-headers-nemochonk.md` at all (its unsloth section carries only UD-Q4_K_XL, UD-IQ2_XXS,
  UD-Q8_K_XL), so for those three the fixture is purely the plan's enumeration. The acceptance logic is
  per-type, and the manager's card bind (REPORT section 7.1, the real files) is the definitive check.
- **I2 - the ref header shows F32 and Q8_0 in UD-IQ2_XXS's dense bucket that the fixture does not enumerate.**
  `ref/gguf-headers-nemochonk.md:24` gives UD-IQ2_XXS `attn/mixer/dense F32 186,403,388` and
  `attn/mixer/dense Q8_0 163,774,464`; the fixture's `kUnlothIq2Xxs` carries neither (the ggml-org files show
  the same ~186 MB F32 in their dense bucket, and their fixture entries carry Q8_0 + BF16 only). The fixture's
  stated scope is the `mat` lambda's tensors (`dense_k_types_fixture.hpp:4-6`), and the plan's enumeration -
  the binding source - lists neither F32 nor Q8_0 for these files, so the fixture follows its source. Both
  types are pre-existing accepted (unchanged by this run), so the acceptance conclusion does not move either
  way. If those F32 / Q8_0 tensors are in fact `mat` tensors, the fixture is incomplete for those files - the
  manager's card bind (REPORT section 7.1) settles it on the real files. Noted, not a defect.
- **I3 - "failing test first" (plan step 1) is subsumed by the manager's reordering.** The READ FIRST note
  makes the merge step 0, before the loader test (step 1), so the test could not be committed failing against
  the merged code. On the CPU build the test passes even against the pre-merge base (`nc_ops_cpu.cpp`'s
  `mat_supported` reaches the K-quants through `moe::type_supported`, `moe_types.hpp:45`, which already carried
  them); it fails only against the pre-merge GPU build, where `mm_type` refused them. The test pins the
  contract and the IQ4_XS seam and turns red on any regression that drops K-quant support
  (`dense_k_types_test.cpp:36`), which is its stated purpose. The reordering is the manager's, so this is not
  a coder gap.
- **I4 - the GPU-build arm of the step 1 test was owed and I ran it** (see "What I re-ran" above): the GPU's
  `mat_supported` is verified off-card to take the six dense types and refuse IQ4_XS, 284/0 with cards hidden.
  The coder's CUDA build (`MAYA_BUILD_TESTS=OFF`) did not exercise it; the manager's card-host
  `ctest -L nemochonk` (REPORT section 7.5) would, and needs no card for this test (it is all pure predicates).
- **I5 - the MMQ route is tensor-core by default for K-quant prompts** (REPORT Q3): the plan's "behind the
  same switch Q8_0 uses" puts the route on by default, so a K-quant UD file's prompt products run on int8
  tensor cores with the exact GEMM one env var away (`NEMOCHONK_MMQ=0`). The on-card A/B + the logits bar are
  owed (REPORT section 7.2); if the measurement argues for exact-by-default on K-quants, flipping it is a
  one-line gate change (`nc_ops_gpu.cu:210`). The manager's call, routed as the report's open question.
- **I6 - step 3's verification is documentation-only and rides `748e406b58`.** Step 3 found no code gap beyond
  step 2's route, so its commit carries only the `nc_ops_gpu.cu` change (+11/-9, verified wholly inside
  `#if NEMOCHONK_MMQ`); the path verification is the report's section 5, which I re-read against
  `nc_model.cpp` (above). The plan's "commit per step" applies to steps that produce a change; step 3 produced
  none. Disclosed in the report's section 9.
- **I7 - the IQ4_XS seam is the plan's own conditional, satisfied.** Plan step 2: "IQ4_XS if the types job has
  it, else leave the seam." The merged types job carries no IQ4_XS in the mm library (no `MmWeight`, no
  `mm_type` arm), so the coder left the seam and pinned the refusal on every test - exactly the plan's
  wording. UD-IQ2_XXS's dense part does not fully load on a card until a future types job carries IQ4_XS; the
  refusal is by name at bind, the seam where the test pins it. Whether the quant menu ships UD-IQ2_XXS without
  that one layer loading is the manager's Q1 (see N1 for the accurate cost).
- **I8 - no second set of K-quant kernels was written**, as the plan's READ FIRST forbids: the MMQ route
  reuses the `maya_mmq` library's existing K-quant kernels (llama.cpp's mmq.cuh, which DS4 and QFN already run);
  the exact route is the step 0 merge's, untouched. The transcription in `mm_body.inc` is of the MoE library's
  own pinned `kquant_row_dot` / `q8_K_quant`, which `moe_ggml_test` pins against ggml itself.

## Plan conformance

| # | Plan item (PLAN-nc-dense-k-types.md, under the manager's 12-23 READ FIRST) | Status |
|---|---|---|
| 0 | Merge `saguaro/q1-nc-dense-kquant-gpu`; resolve the one `mm.cu` conflict keeping both sides; drop its task papers | done (`c1208b3647`) - both sides kept, the base's Q8_0 / MMVQ dispatch byte-identical (diffed), task papers absent from the tree |
| 1 | A no-card loader-level test over the six files' dense name + type lists, asking every type test the GPU build uses (`mat_supported`, `type_supported`, the embedding reader, split()/shape_only, the MTP layer, the head), runs without a card | done (`3ce71294fe`) - `dense_k_types_fixture.hpp` + `dense_k_types_test.cpp` + CMake; 284/0 on the CPU build and (my run) on the GPU build with cards hidden; the split()/shape_only/MTP/head paths reduce to the predicates asked (verified against `nc_model.cpp`, INFO I3) |
| 2 | GPU matmul for Q4_K / Q5_K / Q6_K (IQ4_XS if the types job has it, else leave the seam); port, do not invent; simplest correct route for all row counts first, then the MMQ route behind the same switch Q8_0 uses; Q8_0 / BF16 / F32 byte-identical | done (`c1208b3647` the exact GEMV / GEMM for all row counts; `748e406b58` the MMQ route behind `NEMOCHONK_MMQ`; the IQ4_XS seam left + pinned, the plan's conditional; byte-identity verified above and N1's accurate seam account noted) |
| 3 | Every path a mat takes: solo decode, prompt chunks, tensor-parallel split (refuse the split, not the file), the MTP drafter, the head, the token embedding rows; CUDA and HIP both | done (`748e406b58` + the report's section 5, re-read against `nc_model.cpp` above; no gap found; HIP takes `k::mm`, syntax check clean) |
| 4 | Parity tests GPU vs CPU per type (device tests, built here, NOT run - the manager runs them on a card) and CPU tests for the split arithmetic; CUDA build of the nemochonk targets + the HIP syntax check | done - `mm_device_test` built + run off-card 28/0, the card parity owed (REPORT section 7.5); `mm_kquant_test` 101/0 pins the row-stride arithmetic; the CUDA build and the HIP check re-run here rc 0 (above) |
| - | Commit per step; REPORT-nc-dense-k-types.md: which files load now, the route per type and row count, the card tests owed with their commands | done (`c1208b3647`, `3ce71294fe`, `748e406b58`, `321c7a1d56`; the report's section 2 table and section 7 commands; step 3's verification rides `748e406b58`, INFO I6) |
| RM | Manager READ FIRST: merge first, then do only what the branch did not already cover (the no-card loader test, the paths it did not cover, speed only where the branch is per-row for prompt chunks and an MMQ route is a small step); do not write a second set of K-quant kernels | done - the branch's prompt-chunk path is per-row (`mm_kquant_gemm_kernel`, one block a row) and the MMQ route was a small step (+11/-9), so the speed work is in; no second set of kernels (INFO I8) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent - the whole `plans/` tree is not in this
worktree; no runtime / engine / spec surface in the diff).

## Conformance / compliance notes

- CPU / build only throughout this review: no GPU program run, no engine, no `nvidia-smi` / NVML; the only
  `/data` paths are the brief's HIP-check arguments and `/usr/local/cuda-13.1/bin/nvcc`; every log is under
  `scratch/` (`review-build-cuda.log`, `review-build-cuda2.log`, `review-build-cuda-test.log`,
  `review-cfg-cuda-tests.log`, `review-cfg-cuda-tests-off.log`, `review-hip-check.log`).
- Stayed inside the worktree, relative paths only; no `cd`, no `git stash`, no `pkill -f` / `pgrep -f`; no
  sub-agents; no questions asked - every step carried through. The plan's test modules were run one at a time.
- `serve/qfn_engine.py` and `engines/` untouched (0-line diffs); no generated file changed. No secrets; the
  only absolute paths in the diff are the brief's HIP arguments in the report.
- No locks, threads or library stdout added by the diff; the K-quant kernels use block-level `__syncthreads()`
  only; the per-device `mmq_dev_[16]` table is the base's existing pattern.
- `REVIEW-RESULT.md` (this file, overwriting the prior review's tracked file, the house pattern) is the only
  file written; no code edited; committed with a named-path add (never `git add -A`), no Co-Authored-By /
  Claude-Session / Assisted-by lines; no push (the manager's job). `tools/review_lint.py` run on this file:
  see the commit's check - the verdict line, the Plan conformance table (no row says missing or deferred) and
  the rules-checked line are all present.