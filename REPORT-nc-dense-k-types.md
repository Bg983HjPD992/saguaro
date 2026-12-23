# REPORT-nc-dense-k-types - NemoChonk's dense weights in Q4_K / Q5_K / Q6_K on the GPU, for the quant menu

Base `saguaro/q1-int-speed-a` (tip `4bff7e0869`). Branch `saguaro/q1-nc-dense-k-types`. This run executes
`PLAN-nc-dense-k-types.md` under the manager's 12-23 READ FIRST note: most of the work EXISTS in
`saguaro/q1-nc-dense-kquant-gpu` (tip `a00eb7ee9e`, reviewed 12-21, never merged; its bit-exact reading was
accepted), so step 0 merges it and the run does ONLY what is missing - the no-card loader test (plan step
1), the paths the branch did not cover (plan step 3), and speed only where the branch is per-row for prompt
chunks and an MMQ route is a small step (plan step 2's second half). No second set of K-quant kernels was
written. Every step was CPU-only / build-only - no GPU program run, no engine, no `nvidia-smi`; the card
tests are listed for the manager in section 7. VERSION is NOT bumped (still `1.4.0-beta.16`).
`serve/qfn_engine.py` and everything under `engines/` are untouched.

## 1. What changed (four commits)

| Step | Commit | What |
|------|--------|------|
| 0 | `c1208b3647` | `--no-ff` merge of `saguaro/q1-nc-dense-kquant-gpu`: the mm library's K-quant dense matmuls (`mm.hpp`'s MmWeight / MmAct grow Q4_K / Q5_K / Q6_K + the Q8_K rounding, `mm_body.inc` the Q8_K quantizer + ggml-cpu's eight-lane `vec_dot_q{4,5,6}_K_q8_K` rows, `mm_cpu.cpp` the CPU backend, the decode GEMV + prefill GEMM (one block a row) kernels, `nc_ops_gpu.cu`'s mm_type mapping ggml 12/13/14) + the branch's two tests. The one code conflict (`mm.cu`) resolved keeping BOTH sides' arrangement (the branch's kernels-over-`mm_body.inc` / launch split; this base's interleaved MMVQ route in `mm_launch.cu`); the base's `mm()` Q8_0 / MMVQ dispatch preserved byte for byte. The branch's task papers dropped; `REVIEW-RESULT.md` keeps HEAD's record. |
| 1 | `3ce71294fe` | The no-card loader test: `tests/dense_k_types_fixture.hpp` (the six published files' dense tensor name + type lists) + `tests/dense_k_types_test.cpp` + its CMake registration. 284 checks, 0 failed. |
| 2+3 | `748e406b58` | The K-quants' MMQ prompt-chunk route (`nc_ops_gpu.cu`, +11/-9, wholly inside `#if NEMOCHONK_MMQ`) + the dense paths' K-quant coverage verified path by path (section 5). |
| - | this commit | The report. |

The fixture's caveat, disclosed here as in its header: the published headers were not re-fetchable at build
time (Hugging Face answered 504 for all six files), so within a file whose dense tensors mix types the
per-tensor assignment is representative - it carries every type the file's dense part holds (the acceptance
is per-type, not per-name), at the loader's own release names. The plan's own enumeration of each file's
dense types is the source, read against `ref/gguf-headers-nemochonk.md`'s per-type byte figures.

## 2. Which files load now, and the route per type and row count

The fault the plan names: `nc_ops_gpu.cu`'s mm_type / mat_supported took F32 / BF16 / Q8_0 only, so
`nc_model.cpp`'s `mat` lambda threw "has no dense matmul on this backend" for the UD files' K-quant dense
tensors. The dense tensors are accepted by the load path's gates now (sections 5-6; the card load itself is
owed, section 7.1):

| Published file (Nano 95B-A7B) | Dense composition (the plan's enumeration) | Before | After this run |
|---|---|---|---|
| `unsloth/...-UD-Q2_K_XL` | attn_q/k/v/output/gate, ffn_up/down, output.weight, token_embd in Q5_K / Q6_K | refuses at bind | dense accepted; loads |
| `unsloth/...-UD-Q3_K_XL` | attn_* / ffn_* in Q6_K, output Q5_K, token_embd Q6_K | refuses at bind | dense accepted; loads |
| `unsloth/...-UD-IQ3_XXS` | the dense part in Q5_K / Q6_K | refuses at bind | dense accepted; loads |
| `unsloth/...-UD-IQ2_XXS` | Q4_K / Q5_K / Q6_K, indexer.attn_q_b Q6_K, ONE layer's ffn_up / ffn_down in IQ4_XS | refuses at bind | dense accepted; the IQ4_XS layer refuses by name - the seam (section 3) |
| `ggml-org/...-Q2_K` | Q8_0 with a BF16 handful | loads | unchanged (byte-identical route) |
| `ggml-org/...-MXFP4` | Q8_0 with a BF16 handful | loads | unchanged (byte-identical route) |

The route per type and row count (CUDA; the gate is `matmul` in `nc_ops_gpu.cu`, `rows` = the batch's rows,
`in` = the matrix's input dim):

| ggml type | decode (rows == 1) | prompt chunk (rows >= 9, in % 256 == 0) | ragged (in % 256 != 0) or `NEMOCHONK_MMQ=0` |
|---|---|---|---|
| F32 / BF16 | `k::mm` | `k::mm` (MMQ's `supported()` is false for them) | `k::mm` |
| Q8_0 | `k::mm`'s GEMV / the MMVQ table route | MMQ (int8 tensor cores) | `k::mm` Q8_0 |
| Q4_K / Q5_K / Q6_K | `k::mm`'s Q8_K GEMV (step 0) | **MMQ Q4_K / Q5_K / Q6_K - NEW this run** (section 4) | `k::mm`'s Q8_K GEMM, one block a row (step 0) |
| IQ4_XS (ggml 23) | refused by name | refused by name | refused by name |

Every Q8_0 / F32 / BF16 cell above is the route it was before this run, byte for byte: Q8_0's MMQ call sees
the same quantize type and the same `Product.type` value (8) it always did, `supported()` is false for
F32 / BF16, and the base's `mm()` Q8_0 / MMVQ dispatch came through the step 0 merge unchanged.

HIP (gfx1201): `NEMOCHONK_MMQ` is CUDA-only (CMakeLists ties `maya_mmq` to `MAYA_ENABLE_CUDA`), so on a HIP
card every K-quant row count takes step 0's `k::mm` GEMV / GEMM - those kernels compile clean for gfx1201
(section 6.3), and this run's diff is inside `#if NEMOCHONK_MMQ`, invisible to the HIP compile.

## 3. The IQ4_XS seam (step 2's "if the types job has it, else leave the seam")

The types job this plan merges does not carry IQ4_XS: the MoE library has no `kTypeIQ4_XS`, the mm library
no MmWeight for it, and MMQ's `supported()` does not take it. So UD-IQ2_XXS's one IQ4_XS layer's
ffn_up / ffn_down still refuse at bind, by name ("ggml type 23 has no dense matmul on this backend") - the
file does not fully load on a card until a types job carries IQ4_XS (an MmWeight + mm_type + MoE kType +
kernels each; that is a future job, and this run wrote no kernels of any kind). `dense_k_types_test` pins
the refusal on every test (mat_supported false, type_supported false, row_bytes 0), so the seam cannot widen
or narrow silently. Open question Q1.

## 4. The MMQ route (the speed item - it was a small step, so it is in)

The manager's note conditions the speed work on two things, both true: the branch's prompt-chunk K-quant
path is per-row (`mm_kquant_gemm_kernel`, one block a row), and an MMQ route was a small step. The MMQ
library (`maya::prefill::mmq`, llama.cpp's mmq.cuh) already carries the K-quants - `supported()` takes
Q4_K / Q5_K / Q6_K and `mul_mat_q_case` instantiates them - and DS4's dense use
(`src/ds4/ds4_iq.cu`'s mmq_up, the quantize / `p.type` pairs at its lines 2430-2433 and 2485-2488) is the
working pattern: the weight's ggml type goes to BOTH `quantize()` (the q8_1 activations are laid out - DS -
for it) and `Product.type`. `nc_ops_gpu.cu`'s MMQ route was the Q8_0-only exception. The port (+11/-9):

- `mmq_prepare` takes the weight's type and quantizes with it (the hardcoded `kGgmlQ8_0` is gone);
- `mmq_run` sets `Product.type = (int) m.type`;
- `matmul`'s gate is `maya::prefill::mmq::supported((int) m.type)` - Q8_0 and the K-quants;
- `matmul_multi`'s shared-quantization fast path stays Q8_0-only (its `same` gate also feeds the
  Q8_0-specific `mm_q8_multi`); a K-quant group's outputs take the per-output `matmul`, each through the
  MMQ route - correct, the activations re-quantized per output, the quantizer cheap beside the product
  (open question Q2).

It stays behind `NEMOCHONK_MMQ`, the same switch Q8_0 uses (on by default as Q8_0's is; `=0` and
`mmq_prepare` returns null and step 0's exact GEMV / GEMM runs - the A/B arm). The row gates are unchanged
(`rows >= kMmqMinRows` = 9, `in % 256 == 0`), so the K-quants' decode GEMV and any ragged-cols product keep
step 0's exact route. The plan's "Q8_0, BF16 and F32 stay byte-identical" holds (section 2).

One consequence the manager should see before the card window: with the switch at its default (on), a
K-quant UD file's PROMPT products now run on int8 tensor cores instead of the branch's exact integer GEMM -
the same treatment Q8_0's prompt already takes on every card today, and the exact arm remains one env var
away. The on-card A/B + the logits bar are owed (section 7.2); if the measurement argues for exact-by-default
on K-quants, flipping it is a one-line gate change (open question Q3).

## 5. The paths (step 3) - each read against nc_model.cpp; no gap found beyond section 4

- **Solo decode + prompt chunks**: the `mat` lambda's `ops::mat_supported` gate (`nc_model.cpp:353`) to
  `matmul` - the routing table above.
- **The head**: the same `mat` lambda, or `head_split_on`'s split (`nc_model.cpp:428`); `head_split_on`
  (`nc_model.cpp:1648`) is `dev::on_device() && mat_supported(type) && !getenv("NEMOCHONK_HEAD_ONE")` - its
  type part is `mat_supported`'s, the other conjuncts are device / env, not type tests. Its per-stage rows
  are indexed by `moe::row_bytes` (type-agnostic; the K-quants' 256-value blocks land on row boundaries -
  the stride is pinned `mm_row_bytes == moe::row_bytes == ggml_row_size` by `mm_kquant_test`).
- **The MTP drafter**: the block's tensors resolve through the same `mat` / `mat_rows` / `shape_only`
  (`nc_model.cpp:511`); an MTP block takes `fs = -1` (no pair partner), so it never pair-splits.
- **The token embedding rows**: host-side `moe::decode_row` (`nc_model.cpp:674`) behind the
  `type_supported || F16` gate (`nc_model.cpp:420`) - the MoE library carries the K-quants, and
  `dense_k_types_test` pins the gate + a zero-block decode per type.
- **The tensor-parallel split**: the grouped GEMV takes Q8_0 rows only (`nc_model.cpp:386`'s
  `info(n).type != moe::kTypeQ8_0 -> nullptr`), so the K-quants refuse the split and run the stage's card
  alone through `mat` - `mat_or`'s false arm builds the whole-matrix `mat` (`nc_model.cpp:527,557,558`) and
  the forward's else arm (`nc_model.cpp:808-812`) runs `matmul_multi` over them. That is the plan's "a split
  must land on them or refuse the split, not the file" - the refuse arm, the same single-card arm BF16 / F32
  dense always took. `shape_only` (`nc_model.cpp:400`) is a shape descriptor with no type gate.
- `lane_rows` (`nc_model.cpp:1238`) is the MoE experts' lane (`L.t_gate` / `t_lat` / `t_sh`), not a dense
  mat's path - out of this plan's scope (the experts were never the fault).
- **CUDA and HIP both**: CUDA carries both routes (MMQ for the prompt chunks, `k::mm` for the rest); HIP
  carries `k::mm` (the MMQ block is CUDA-only), the K-quant GEMV / GEMM having compiled for gfx1201 since
  the step 0 merge and re-verified by this run's HIP check (section 6.3).

## 6. Checks run and their results (CPU / build only - no GPU, no engine)

### 6.1 CPU tests (`scratch/build-merge-cpu/`, the pinned llama.cpp `3cf03257f219` via FetchContent)

| Test | Result | What it pins |
|------|--------|--------------|
| `nemochonk_dense_k_types_test` (new, step 1) | **284 checks, 0 failed** | every type test the load path uses takes each fixture type: the six dense types everywhere, IQ4_XS nowhere (the seam); the mm library's K-quant act rounding + block sizes |
| `nemochonk_mm_kquant_test` | **101 / 0** | the K-quant GEMV / GEMM bit-exact vs ggml-cpu's own rows and `moe::dense_mm`; `mm_row_bytes == moe::row_bytes == ggml_row_size` - the row-stride / block arithmetic the split's `mat_rows` offsets and the `mat` upload sizes index by (the plan's step-4 split-arithmetic CPU tests) |
| `nemochonk_mm_device_test` | **28 / 0** | step 0's K-quant device kernels vs the CPU backend, bit for bit, one thread at a time (the off-card half of the card rule) |
| `nemochonk_dense_test` | **345 / 0**, worst rel 4.95e-08 | the dense ops around them |

### 6.2 CUDA sm_75 build (`scratch/build-cuda/`, a NEW dir, git-ignored)

`cmake -S . -B scratch/build-cuda -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc
-DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=ON -DMAYA_GGML_DIR=<the CPU build's FetchContent
checkout> -DMAYA_BUILD_TESTS=OFF` -> configure rc 0. (`MAYA_NATIVE_EXPERTS=ON` because `MAYA_PREFILL_MMQ`'s
GGML sources require it - CMakeLists:2976 - and `maya_mmq` is what `NEMOCHONK_MMQ` keys on; unlike the
int-speed-a build, this one really carries the MMQ library.) Build of `nemochonk_model_run` (pulling in
`nemochonk_model`, `nemochonk_kernels`, `nemochonk_moe`, `nemochonk_mtp`, `maya_mmq`, the ggml-cuda MMQ
sources): **rc 0, zero errors, zero warnings**. Verified in the build tree:

- `flags.make` carries `-DNEMOCHONK_MMQ=1` on `nc_ops_gpu.cu`'s compile - the MMQ block compiled, it was
  not skipped (a targeted `nvcc 13.1 -std=c++20 -arch=sm_75 -DNEMOCHONK_MMQ=1 -c` of the same file agreed:
  rc 0, zero warnings, `scratch/nvcc-ops.log`);
- `libmaya_mmq.a` carries the K-quant MMQ kernels - `mmq-instance-q4_k.cu`, `mmq-instance-q5_k.cu`,
  `mmq-instance-q6_k.cu` compiled (87 K-quant symbols) - so the route exists at runtime, not only at link;
- the linked `nemochonk_model_run` resolves the new gate's one new symbol: `maya::prefill::mmq::supported(int)`
  (`nm`: `T _ZN4maya7prefill3mmq9supportedEi`).

Logs: `scratch/cfg-cuda.log`, `scratch/build-cuda.log`.

### 6.3 HIP syntax check (the brief's exact command, never deferred)

`python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
/data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -> **rc 0**: app 2/2, engines/qfn 264/264,
ggml 56/56, models/ 36/36, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 - identical
to the step 0 merge's baseline, as it must be: this run's only GPU-source diff (`nc_ops_gpu.cu`) is wholly
inside `#if NEMOCHONK_MMQ`, which the HIP build does not define. Log: `scratch/hip-check-step2.log`. (The
two toolchain paths appear only as the brief's HIP arguments.)

## 7. GPU / card tests left to the manager (none run here)

Builds on the card host follow section 6.2 (CUDA 13.1 sm_75; the P40 sm_61 needs the manager's CUDA 12.x
host; a HIP gfx1201 build takes step 0's `k::mm` route for the K-quants - section 2).

1. **Load + logits on the K-quant UD files** (the headline - previously these refused at bind): for each of
   `unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF`'s `UD-Q2_K_XL`, `UD-Q3_K_XL`, `UD-IQ3_XXS`:
   `nemochonk_model_run --pack <file.gguf> --tokens <prompt> --logits <out.f32> --decode 32`
   must bind and produce finite logits; compare against the same command under the CPU build (the CPU
   backend has taken these types all along) at the family's logits bar.
2. **The MMQ A/B on prompt chunks** (the new route; a prompt long enough for rows >= 9 and in % 256 == 0):
   `NEMOCHONK_MMQ=1 nemochonk_model_run --pack <UD-Q2_K_XL.gguf> --tokens <long-prompt> --logits mmq.f32`
   vs `NEMOCHONK_MMQ=0 ... --logits exact.f32` - the arms' logits agree within the tensor-core bar (the bar
   Q8_0's MMQ prompt already lives under), and the prompt tok/s is the speed measurement the route was added
   for. Repeat per UD file if the menu ships more than one.
3. **The seam's refusal**: `nemochonk_model_run --pack <UD-IQ2_XXS.gguf> ...` must still refuse by name at
   the IQ4_XS layer's ffn_up / ffn_down ("ggml type 23 ...") - the seam exactly where `dense_k_types_test`
   pins it.
4. **Q8_0's byte-identity arm**: a ggml-org Q8_0 file (Q2_K or MXFP4) on a card, MMQ on vs off - the logits
   must be bit-identical between the arms (the port gives Q8_0 the same quantize type and `Product.type`
   value it always saw; section 2).
5. **Device parity on the card**: `nemochonk_mm_gemv_parity_device_test` (label `nemochonk-device`) on each
   card - unchanged by this run, but it guards the dense GEMV dispatch the new MMQ gate sits above - and
   `ctest -L nemochonk` under the GPU build (the device tests built-not-run rule; the off-card halves are
   section 6.1's).

## 8. Open questions (the manager's)

- **Q1 - carry IQ4_XS or leave the seam.** UD-IQ2_XXS's dense part does not fully load on a card until a
  types job carries IQ4_XS (an MmWeight + mm_type mapping + a `kTypeIQ4_XS` + the kernels each, in the mm
  library's shape). This plan leaves the seam per its own wording and pins the refusal (section 3); whether
  the quant menu ships UD-IQ2_XXS without its one IQ4_XS layer loading is the manager's call.
- **Q2 - matmul_multi's K-quant groups.** Per-output MMQ re-quantizes the activations per output (an
  attn_q/k/v group: three quantize passes where a Q8_0 group pays one). Correct, and the quantizer is cheap
  beside the product, but if the card measurement shows it mattering, extending the shared-quantization
  fast path to same-type K-quant groups is a contained follow-up (the `same` gate also feeds the Q8_0-specific
  `mm_q8_multi`, so the two gates would separate).
- **Q3 - MMQ default for K-quant prompts.** The route is on by default - the same switch, the same default
  as Q8_0's, per the plan's "behind the same switch Q8_0 uses" - which makes a K-quant file's prompt
  products tensor-core by default with the exact GEMM one env var away (section 4). If the manager prefers
  the branch's exact-by-default until section 7.2's A/B lands, the flip is a one-line gate change.
- **Q4 - the Flash 422B menu.** `tools/nemochonk/models.json` also carries Flash files; this plan's scope was
  the Nano quant menu. Flash's dense tensors take the same gates, so any Flash UD file with K-quant dense
  loads the same way - noted, not tested (no Flash file is in this plan's enumeration).

## 9. Conformance / rules notes

- CPU / build only throughout: no GPU program run, no engine, no `nvidia-smi`. The only `/data` paths are
  the brief's HIP-check arguments (section 6.3) and `/usr/local/cuda-13.1/bin/nvcc`; every build and log is
  under `scratch/` (`cfg-step1.log`, `build-step1.log`, `nvcc-ops.log`, `cfg-cuda.log`, `build-cuda.log`,
  `hip-check-step2.log`, beside step 0's `hip-check-merge.log`).
- No second set of K-quant kernels: the MMQ route reuses the `maya_mmq` library's existing K-quant kernels
  (llama.cpp's mmq.cuh - DS4 and QFN already run them); the exact route is the step 0 merge's, untouched.
- Task-paper rule: the merged branch's PLAN / REPORT / BLOCKED left the tree at step 0; `PLAN-nc-dense-k-types.md`
  stays untracked as found (the shared exclude names it); this report is committed with `git add -f` past the
  shared exclude, as the house record does (`REPORT-int-speed-a.md`'s commit).
- Commits per step: `c1208b3647` (step 0), `3ce71294fe` (step 1), `748e406b58` (steps 2+3 - step 3 found no
  code gap beyond step 2's route, so its verification rides that commit), this report (step 4's record).