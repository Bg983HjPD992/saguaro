# REPORT-nc-gl-quant-types - the weight types the published low-bit unsloth files need: the MoE library's Q3_K + IQ4_XS and the glimmer linear library's IQ3_S / IQ3_XXS / IQ2_S / IQ2_XXS / BF16

Base: `saguaro/q1-int-14v` at f1664b3052 (LOCAL branch); this branch `saguaro/q1-nc-gl-quant-types`.
Plan: PLAN-nc-gl-quant-types.md (two numbered steps + this report).
All work CPU-only in this worktree; no GPU, no engine, no nvidia-smi, no CUDA/HIP binary built or run.
The HIP syntax check is compile-only (`-fsyntax-only`), never deferred. Relative paths only; scratch/ for
every log; named-path commits, never `git add -A`; no attribution lines; nothing pushed (the manager's).

Two commits, one per numbered step: step 1 `85e9c546bf`, step 2 `82be848744`. No BLOCKED.md - nothing
blocked. The card-side runs (the device parity of every new type, the published files loaded on a card)
are the manager's and are listed in section 5.

## 1. What the two steps landed

**Step 1 - NemoChonk's MoE type library (`85e9c546bf`).** Q3_K (ggml id 11) and IQ4_XS (id 23) join the
MoE type library: the unsloth UD-IQ3_XXS pack's six expert tensors are Q3_K, and UD-IQ2_XXS's two dense
(attn / mixer) tensors are IQ4_XS. The plan asked to check first whether the dense path really refuses
IQ4_XS - it did. `nc_ops_cpu.cpp`'s `mat_supported` reads `mm.hpp`'s `MmWeight` (F32 / BF16 / Q8_0 only)
`|| moe::type_supported(type)`, and IQ4_XS was in neither; with it in `type_supported()` the CPU dense
path (`matmul` -> `moe::dense_mm`) now takes both types. `moe_types.hpp` gains the two ids, the block
constants (110 / 136 B per 256), `type_supported()` and `row_bytes()`; `moe.hpp` gains `quantized()` /
`act_q8_K()` / `kquant_lanes()` membership, `decode_row` for both (transcribed from ggml's
`dequantize_row_q3_K` / `dequantize_row_iq4_xs`), Q3_K's row dot as `kquant_row_dot`'s new branch and
IQ4_XS's as the new `iq4xs_row_dot`; `moe_gpu.cu` mirrors the CPU core operation for operation
(`act_q8_K_d` / `kquant_lanes_d` / `row_bytes_d`, `kquant_row_dot_d`'s Q3_K branch, `iq4xs_row_dot_d`,
`dense_kernel` + `launch_dense` and the expert dispatch admitting both).

**Step 2 - the shared glimmer linear library (`82be848744`).** IQ3_S (21), IQ3_XXS (18), IQ2_S (22),
IQ2_XXS (16) - the UD-IQ2_XXS .. UD-Q3_K_XL files - and BF16 (30, the BF16 files) join
`include/maya/kernels/glimmer_linear.hpp`: `WeightType`, `supported()` (the capability query both
backends gate on), `min_n_in()` (the four super-block formats at 256 alongside Q3_K / IQ4_XS; BF16 an
element type at 32) and `weight_bytes()` (66 / 98 / 110 / 82 B per 256-element block; BF16 two bytes an
element). The decodes live in the shared body (`glimmer_linear_body.inc`) so one source serves the CPU
backend and the CUDA / HIP one: `dequant_iq3_s` / `dequant_iq3_xxs` / `dequant_iq2_s` / `dequant_iq2_xxs`
(transcribed from ggml's `dequantize_row_iq3_s` / `iq3_xxs` / `iq2_s` / `iq2_xxs`, ggml-quants.c at the
pinned 3cf03257) and `dequant_bf16` (the top half of an f32); `block_elems` / `block_bytes` /
`dequant_block` / `dequant_row` dispatch them, BF16 as an element type alongside F32 / F16. The CPU and
CUDA / HIP backends are already generic over the body (they gate on `supported()` + `min_n_in()` then
call `detail::dequant_row`), so no per-backend switch needed a new case.

## 2. What changed (files, vs the base)

Step 1 - 6 files, +298/-38:

| file | what |
|------|------|
| `models/nemochonk/moe/moe_types.hpp` | kTypeQ3_K = 11 / kTypeIQ4_XS = 23, kQK = 256, kBytesPerBlock 110 / 136, `type_supported()`, `row_bytes()` |
| `models/nemochonk/moe/moe.hpp` | `quantized()` / `act_q8_K()` / `kquant_lanes()`; `decode_row` for both; `kquant_row_dot`'s Q3_K branch; the new `iq4xs_row_dot`; `qrow_dot` dispatch |
| `models/nemochonk/moe/moe_gpu.cu` | the device mirrors (`act_q8_K_d` / `kquant_lanes_d` / `row_bytes_d` / `kquant_row_dot_d` / `iq4xs_row_dot_d`), `dense_kernel` + `launch_dense`, the expert dispatch, `moe_gpu_front`'s 256-multiple guard |
| `models/nemochonk/tests/moe_ggml_test.cpp` | Q3_K + IQ4_XS `rows_vs_ggml` (in 768 / 4096), the expert up -> down pairs, the `vec_dot_type` / `row_bytes` checks |
| `models/nemochonk/tests/moe_parity_test.cpp` | block_q3_K / block_iq4_xs row_bytes + type_supported |
| `models/nemochonk/tests/moe_cpu_lane_test.cpp` | Q3_K / IQ4_XS join the UD packs' kq list |

Step 2 - 6 files, +684/-16:

| file | what |
|------|------|
| `include/maya/kernels/glimmer_linear.hpp` | the five ids in `WeightType`, `supported()`, `min_n_in()`, `weight_bytes()`; the WEIGHT TYPES header note |
| `include/maya/kernels/glimmer_linear_body.inc` | `dequant_iq3_s` / `dequant_iq3_xxs` / `dequant_iq2_s` / `dequant_iq2_xxs` / `dequant_bf16`; `block_elems` / `block_bytes` / `dequant_block` / `dequant_row` |
| `include/maya/kernels/glimmer_iq_grids.h` | GENERATED - the six IQ codebook / sign tables as host+device accessors (see section 4) |
| `tools/glimmer/gen_iq_grids.py` | the generator: parses the tables out of `third_party/ggml/ggml-common.h` |
| `include/maya/artifact/dequant.hpp` | the four scalar reference decoders (`dequantize_iq3_s` / `iq3_xxs` / `iq2_s` / `iq2_xxs`), reading the same generated grids |
| `models/glimmer/tests/linear_test.cpp` | the five types through the type table, `ref_block` / `ref_dequant_row` / `ref_weights`, the decode-parity + gemv paths, the BF16 element check |

`include/maya/kernels/glimmer_iq_grids.h` is generated, not hand-written: `tools/glimmer/gen_iq_grids.py`
parses `iq2xxs_grid`, `iq2s_grid`, `iq3xxs_grid`, `iq3s_grid`, `ksigns_iq2xs` and `kmask_iq2xs` out of
`third_party/ggml/ggml-common.h`'s `GGML_TABLE` blocks (llama.cpp MIT, the pinned 3cf03257) and emits each
as a function-local `static const` array behind one `__host__ __device__` accessor. That storage shape is
the one both of nvcc's device pass - which rejects a file-scope `static const` referenced from device code
- and hipcc's accept; it was proven with a scratch compile (`scratch/grid_test.cu`) before committing to
it, so the generated header needs no CMake include-path change and the body's existing
`GLM_LINEAR_DEVICE` decoders can read the grids directly. The generator reproduces the header
byte-for-byte (re-run and diffed clean).

## 3. The checks (all CPU-only, one at a time)

| check | command | result |
|-------|---------|--------|
| step 1 MoE ggml parity | `nemochonk_moe_ggml_test` | 1173 checks, 0 failed - Q3_K + IQ4_XS decode `decode_row` vs ggml's `to_float` bit-exact, activation codes vs `quantize_row_q8_K_ref`, row dots vs `ggml_vec_dot_q3_K_q8_K_generic` / `ggml_vec_dot_iq4_xs_q8_K_generic` bit-exact on x86 and the runtime `vec_dot` at rel ~1e-8; one decode bug (IQ4_XS's `qs` not advancing per sub-block) caught and fixed here |
| step 1 MoE parity | `nemochonk_moe_parity_test` | Passed (ctest) |
| step 1 MoE CPU lane | `nemochonk_moe_cpu_lane_test` | Passed (ctest) - the lane vs the core bit for bit on every tier |
| step 1 full CPU build | `ninja` (all targets) | 501/501 rc 0, no new warnings |
| step 2 glimmer linear | `glimmer_linear_test` | 1268 checks, 0 failed - the five new types through the block decode parity (body vs `maya::dequantize_*`) and the gemv / gemv_q paths; BF16 through the element-type decode check |
| step 2 glimmer move parity | `glimmer_linear_parity` | 151 checks, 0 failed - the shared body still pinned bitwise against the frozen family-local version it moved from; the existing twelve types unchanged |
| step 2 CPU build | `ninja` (all targets) | rc 0, no errors, no new warnings (the targets depending on the changed headers rebuilt; the rest up to date from step 1) |
| HIP syntax check (both steps) | `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0 - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 clean for gfx1201 (646/646); compile-only, no binary built or run. It caught one real bug in step 1 (an unbalanced paren in `moe_gpu_front`'s new guard), fixed before the clean run. `glimmer_linear.cu` includes the changed body, so step 2 is covered by the same 646/646 |

The toolchain paths above appear only as the brief's HIP-syntax-check arguments; nothing outside this
worktree was read, listed or written. No serve/ module was touched or run (`serve/qfn_engine.py` has zero
diff). No CUDA build (the plan names none). The test modules above are the ones the plan names, run one at
a time; the full ctest suite (which carries the GPU tests) was not run.

## 4. How the new decodes are held to ggml

Step 1's two types are held bit-exact against ggml directly: `nemochonk_moe_ggml_test` (linked with the
pinned ggml-base / ggml-cpu) compares `decode_row` against ggml's `to_float` and the row dots against
ggml's generic `vec_dot_*_q8_K` rows, on ggml-quantized data, at in 768 / 4096.

Step 2's five types reuse the tree's own block decoders, as the plan asked. The four IQ decodes are the
same computations nemochonk's MoE library carries - `moe.hpp`'s `decode_row` for IQ2_XXS / IQ2_S /
IQ3_XXS / IQ3_S, which `nemochonk_moe_ggml_test` holds bit-exact against ggml's `to_float` - and were
transcribed from ggml-quants.c at the same pin and cross-checked line for line against both that source
and the MoE library's verified cases. Two details that inspection caught:

- IQ3_XXS's group scale is `d x (0.5 + scale bit) x 0.5`, not the `x 0.25` the IQ2 formats (IQ2_XXS /
  IQ2_S) use - ggml-quants.c's `dequantize_row_iq3_xxs` and `moe.hpp`'s IQ3_XXS case both carry `0.5f`.
  The first transcription had `0.25f`; it was caught against the source and fixed in both the body and
  `dequant.hpp` before the clean run.
- The IQ3_S sign bits are sequential (`ksigns_iq2xs` indexed per value, `kmask_iq2xs` = {1,2,4,8,16,32,
  64,128}), which is what both ggml's `dequantize_row_iq3_s` and the MoE library's `iq3s_sub_codes` do.

BF16 is the top half of an f32 (`maya/kernels/bf16_bits.hpp`), an element type, not a block decode.

`glimmer_linear_test` holds the shared body's decodes against `maya::dequantize_*` (`dequant.hpp`) on
random blocks of every accepted type - the CPU reference the plan names - and `glimmer_linear_parity`
holds the whole body bitwise against the frozen family-local version, so the existing twelve types are
unchanged. The grids themselves are not hand-copied (section 2): they are generated from
`third_party/ggml/ggml-common.h`, so a typo in a codebook byte is not possible.

## 5. GPU / card checks owed (the manager's)

None of these were run here - no card, no engine, no nvidia-smi, no CUDA/HIP binary. The HIP syntax check
is compile-only.

1. **Device parity of the seven new types on a card.** Step 1's Q3_K / IQ4_XS (`moe_gpu.cu`) and step 2's
   IQ3_S / IQ3_XXS / IQ2_S / IQ2_XXS / BF16 (`glimmer_linear.cu`, through the shared body) are verified
   on the CPU and compile-clean for gfx1201, but their on-card parity against the CPU reference (the
   nemochonk device-parity harness for the MoE types; the glimmer linear device path for the rest) is
   owed on a card.
2. **The published unsloth files loaded and run on a card.** UD-IQ2_XXS, UD-IQ3_XXS, UD-Q3_K_XL,
   UD-IQ4_XS and the BF16 files - the files this job's types exist for - loaded end to end on a card,
   against the header numbers in `ref/gguf-headers-nemochonk.md`.
3. **The GPU dense dispatcher does not yet route Q3_K / IQ4_XS (an integration note, not a step-1 gap).**
   Step 1 extended the MoE GPU kernels (`moe_gpu.cu`'s `launch_dense` / expert dispatch). But the
   model-level GPU dense matmul dispatcher, `models/nemochonk/model/nc_ops_gpu.cu`'s `matmul`, gates on
   `mm.hpp`'s `mm_type` only - `MmWeight { F32, BF16, Q8_0 }` - and throws "no device matmul ... (the GPU
   dense path is F32 / BF16 / Q8_0)" for anything else; it does not route Q3_K / IQ4_XS to the MoE GPU
   dense path. The CPU dispatcher does (`nc_ops_cpu.cpp`'s `matmul` falls through to `moe::dense_mm`). So
   UD-IQ2_XXS's IQ4_XS dense (attn / mixer) tensors have a CPU dense path but no GPU dense path yet.
   Wiring `nc_ops_gpu.cu`'s dispatcher to the MoE GPU dense path - or deciding those tensors take another
   GPU route - is integration work outside this plan's two numbered steps; the manager's call.
4. **The glimmer loader needed no change (verified, noted for completeness).** The glimmer loader's type
   gate is `maya::block_geometry` (`include/maya/artifact/gguf_reader.hpp`), which already knows all five
   step-2 types with the byte counts the kernel library now uses - IQ2_XXS 16 -> 256/66, IQ3_XXS 18 ->
   256/98, IQ3_S 21 -> 256/110, IQ2_S 22 -> 256/82, BF16 30 -> 1/2 - so the loader accepts them and step
   2 closed the kernel side (the `supported()` gate and the decodes) that was missing. The nemochonk
   loader / type gate was likewise left as-is; it is out of this plan's scope.

## 6. Open questions

1. Section 5 item 3 - whether UD-IQ2_XXS's IQ4_XS dense tensors are meant to run on the GPU dense path
   (and so `nc_ops_gpu.cu`'s dispatcher should be wired to `moe_gpu.cu`'s `launch_dense`), or stay on a
   different route. Not decided here; the plan's two steps are the MoE / glimmer type libraries, not the
   model-level GPU dense dispatcher.
2. The exact tensor / type layout of the published files (which tensors are Q3_K vs IQ3_S vs IQ4_XS in
   each UD pack) is taken from `ref/gguf-headers-nemochonk.md` and the unsloth naming; a card-side load
   of each file (section 5 item 2) is the confirmation.

Committed with `git add -f` past the shared `info/exclude` that names report papers (the house pattern -
the same one REPORT-int-14v.md and REVIEW-RESULT.md used); the two step commits are named-path, never
`git add -A`. No BLOCKED.md (nothing blocked). CPU only; no card, no engine, no nvidia-smi; the toolchain
paths appear only as the brief's HIP-syntax-check arguments; worktree-contained; scratch/ for every log;
relative paths only; no `cd`, no `git stash`, no `pkill -f` / `pgrep -f`; no sub-agents; no questions
asked; no attribution lines; nothing pushed (the manager's).