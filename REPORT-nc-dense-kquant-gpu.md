# REPORT-nc-dense-kquant-gpu - NemoChonk: dense K-quant matmuls on the card (UD-Q4_K_XL's dense tensors)

Job: `PLAN-nc-dense-kquant-gpu.md`. Role: coder. Base: `saguaro/q1-nc-n1-1-model` (`ee9447029`). Branch:
`saguaro/q1-nc-dense-kquant-gpu`, local (the manager pushes).

On a card the Model's dense matmuls took F32 / BF16 / Q8_0 only, so unsloth UD-Q4_K_XL's Q4_K / Q5_K /
Q6_K dense tensors were refused at bind (`nc_ops_gpu.cu`'s `mat_supported`, reached from `nc_model`'s
`mat` lambda). This job adds the device GEMV (decode) + GEMM (prefill) for the K-quant dense rows: the
mm library gains the three K-quant weight types and the Q8_K activation rounding, the CUDA / HIP half
gains the two matmul kernels and the Q8_K round kernel, and the GPU dispatch opens. The arithmetic is
ggml's - bit-exact against ggml-cpu's generic `vec_dot_q{4,5,6}_K_q8_K` rows (the plan's test) and
against the MoE library's expert-side rows on the same weights - and the off-card device test drives
the new kernels one thread at a time against the CPU backend bit for bit. CPU tests; CUDA sm_75 build;
HIP syntax; no card (the manager runs the device parity).

## What changed (13 files, +800 / -122; three commits + this report)

| commit | what |
|--------|------|
| `c6da2b3ec` | the mm library takes the dsa / mqa split - pure move |
| `9f3b69188` | the K-quant dense matmuls - the feature |
| `a7f1c0eb9` | `nc_ops_gpu`'s dense dispatch takes the K-quants |

1. **`c6da2b3ec` - the split** (in preparation for the off-card test): `kernels/mm.cu` keeps the
   kernels only (the four moved out of the anonymous namespace); the new `kernels/mm_launch.cu` is the
   one file that spells the launch syntax (`kThreads` / `check` / `sync` and the five API definitions
   move there verbatim); the new `kernels/mm_device.hpp` declares the kernels, so `mm_launch.cu` and
   the family's off-card device test call the same definitions and a signature that drifts is a compile
   error. `CMakeLists.txt`: `mm_launch.cu` joins `NEMOCHONK_KERNELS_GPU_SRC`. The dsa / mqa precedent
   (N0.5 / N0.6): the kernels stay ordinary C++ a tree with no toolkit can compile and run.
2. **`9f3b69188` - the K-quant library**:
   - `kernels/mm.hpp`: `MmWeight` += Q4_K / Q5_K / Q6_K (144 / 176 / 210 bytes per 256, the block
     layouts documented at their offsets); `MmAct` += Q8_K; `mm_act_of` total (the K-quants take Q8_K);
     the `in_dim % 256` contract documented on `mm()` / `mm_round_act()`; the idempotence claim scoped
     (below).
   - `kernels/mm_body.inc` - the one body both backends run: `nc_nearest_int` (ggml-quants.c's magic
     add), `nc_kq_scale_min` (get_scale_min_k4), `nc_f16_at`, `nc_q8_K_block` / `nc_q8_K_quant_row`
     (ggml's `quantize_row_q8_K_ref`: the first largest |x| gives max, `iscale = -127/max`,
     `code = min(127, nearest_int(iscale * x))`, `d = 1/iscale`; the all-zero block gets d 0 and zeroed
     codes), `nc_q8_K_round_block`, and `mm_kquant_row_dot` - ggml-cpu's generic eight-lane
     `vec_dot_q{4,5,6}_K_q8_K` row, transcribed op for op from the MoE library's `moe.hpp`
     (`q8_K_quant` / `kquant_row_dot`, which `moe_ggml_test` pins bit-exact against ggml itself).
     `mm_act_at` gains the Q8_K arm (the enum stays total; `mm()` routes K-quant weights to
     `mm_kquant_row_dot` and never calls it per element).
   - `kernels/mm_cpu.cpp`: the CPU backend's exact-int path (per-row Q8_K codes + scales, then the
     row dot); the Q8_K arm of `mm_round_act`; the row-byte cases.
   - `kernels/mm.cu`: `mm_round_q8k_kernel` (grid-strided over 256-blocks), `mm_kquant_gemv_kernel`
     (the decode shape) and `mm_kquant_gemm_kernel` (one block a row) - both staging the Q8_K
     activations into `extern __shared__` with one thread per 256-block (serial, shuffle-free - the
     off-card test's shape), then the row's eight-lane dot strided over outputs.
   - `kernels/mm_launch.cu`: the Q8_K launches; the K-quant dispatch in `mm()` (shared staging
     `in_dim + in_dim / 256 * 4` bytes; `rows == 1` -> GEMV with `grid = ceil(out_dim / kThreads)`,
     else GEMM with `grid = rows`; then `check` + `sync` as the family's mm does).
   - `kernels/mm_device.hpp`: the three declarations.
   - `tests/device/cuda_runtime.h`: the `__shfl_xor_sync` identity macro (the pre-existing Q8_0
     rounding kernel's shuffle; a block of one is the only shape the stub runs) + the header note.
   - `tests/mm_kquant_test.cpp` (new) and `tests/device/mm_device_test.cpp` (new), with their two
     CMake targets (the CPU one beside `dense_test`, `if(TARGET ggml-cpu)`; the device one in
     `tests/device`, `if(TARGET ggml-base)`).
3. **`a7f1c0eb9` - the dispatch**: `nc_ops_gpu.cu`'s `mm_type` maps ggml's Q4_K / Q5_K / Q6_K (12 /
   13 / 14) to the new `MmWeight` arms; `matmul`'s refusal names the full GPU dense path; the header
   comment and `nc_ops.hpp`'s `mat_supported` comment record the spread. With this the UD-Q4_K_XL
   file's dense tensors pass `nc_model`'s `mat` lambda gate on GPU builds and upload at
   `moe::row_bytes`' K-quant sizes. The CPU side is untouched: its `matmul` already reached the
   K-quants through `moe::dense_mm`, and `mm_kquant_test` pins that bit-identical to `k::mm`'s new
   exact-int path.

## The reading - QFN structure, ggml arithmetic

The plan's two demands cannot both be met literally: "port the existing QFN engine's K-quant kernels
(engines/qfn, the MMQ/MMVQ paths)" and "bit-exact vs ggml-cpu generic rows". QFN's MMQ/MMVQ paths are
Q8_1-based and their own header documents them as not bit-identical
(`engines/qfn/include/strata/kernels/dp4a_mmq.hpp:12`'s EXACTNESS note: "A new int8 product is not
bit-identical to the FP16 path (different quantization, different summation)"). Porting that
arithmetic would fail the plan's own bit-exact test.

Resolved: **QFN governs the kernel structure** - the GEMV (decode) / GEMM (prefill) shapes, the
shared-memory staging, the exact-int dot, the kernels / launchers split - and **the arithmetic is
ggml's**: Q8_K activations (`quantize_row_q8_K_ref`) + ggml-cpu's generic eight-lane
`vec_dot_q{4,5,6}_K_q8_K` rows. The plan itself names the precedent: "the expert-side K-quant rows in
moe_gpu.cu (041fc1620) are the same block formats" - the MoE library's `kquant_row_dot` transcribes
exactly those rows and is pinned bit-exact against ggml-cpu by `moe_ggml_test`; this job transcribes
the same functions into the mm library's shared body, op for op, so the dense path is bit-exact with
ggml-cpu's generic rows and with the expert path on the same weights (the test checks both).

Consequences on the record: the new kernels carry no dp4a / MMA (ggml's rows are scalar int8/float
ops); the Q8_1-based QFN paths stay QFN's - nothing in the mm library imports them; the tuning pass
(dp4a / tensor-core candidates, the amax hoist, the code caching) is the family's N0.11-equivalent,
listed under the owed card / tuning work.

## The other calls

1. **Q8_K idempotence scoped.** `mm_round_act`'s doc claimed the roundings idempotent. Q8_K's f32
   scale leaves its idempotence unpinned (the first-largest element always codes to exactly -127, but
   `d'' = fl(fl(127*d)/127)` may differ by an ulp, so a second pass can move a code); the claim is
   now scoped to None / BF16 / Q8_0 (the Q8_0 f16 scale makes the re-quantised amax exact). Nothing
   pre-rounds with Q8_K - the K-quant matmul quantises its input internally - so no caller relied on
   the dropped claim.
2. **No warp shuffle in the new kernels.** The Q8_K staging is one thread per 256-block, serial
   (`nc_q8_K_block`'s order), so the off-card device test drives the kernels one thread at a time -
   the family's tests/device pattern - and the staged values are the same at every block width. The
   pre-existing Q8_0 rounding kernel keeps its shuffle; the stub gains the `__shfl_xor_sync` identity
   macro for it.
3. **Launch shapes are correctness-first** (the N0 rule): the GEMV strides its outputs over the whole
   grid (every block stages the activation row); the GEMM runs one block a row. Every block re-stages;
   the caching / tiling is the tuning pass.
4. **The device test carries its own CPU backend.** Under a GPU build the archive's `mm()` is the
   launcher, which syncs the device - a card the off-card box has none of - while the dsa / mqa
   device tests' host references (`dsa.cpp`, `mqa.cpp`) are in the archive on every build and the mm
   library's (`mm_cpu.cpp`) is not. `nemochonk_mm_device_test` therefore compiles `kernels/mm_cpu.cpp`
   into the target (the `moe_fake_test` precedent): it runs on any build, no card, and still compares
   the kernels against the real CPU backend source bit for bit.
5. **The `in_dim % 256` contract stays silent**, as the family's Q8_0 `% 32` contract is: `mm()` /
   `mm_round_act()` no-op on a partial row; no bind-time dimension check was added (open question 2).

## The plan's checks (all CPU-only; logs and build dirs under scratch/, gitignored)

Host: 40-core; loadavg 150-172 from the other tenants' builds throughout; the NVIDIA cards present but
never touched - no GPU test binary run, the cards hidden via CUDA_VISIBLE_DEVICES= /
HIP_VISIBLE_DEVICES= / ROCR_VISIBLE_DEVICES= in every test run; the three sanctioned toolchain paths as
arguments only.

1. **CPU build + ctest** - `scratch/build-cpu` (Release, `-DMAYA_BUILD_TESTS=ON`, ggml at
   `/data/llm/toolchains/llama.cpp-3cf03257`): full build rc 0 (353 steps), 0 warnings.
   `ctest -L nemochonk`: **25/25 passed** (217.12 s\*proc), cards hidden - the 23 pre-existing plus
   `nemochonk_mm_kquant_test` and `nemochonk_mm_device_test`.
2. **The two new tests** - `nemochonk_mm_kquant_test` **101 checks, 0 failed**: `mm()` bit-exact
   (memcmp) vs ggml-cpu's generic `vec_dot_q{4,5,6}_K_q8_K` rows and vs the MoE library's `dense_mm`
   on ggml-quantized weights - Q4_K / Q5_K / Q6_K x in {512, 768, 3072} x 3 trials (a negative-max
   row, a tiny-scale row included); the Q8_K round trip vs `moe::round_q8_K` + the zero block; the
   no-op contracts (`in = 511` for both `mm()` and `mm_round_act()`); `mm_row_bytes` vs
   `ggml_row_size` and the MoE library's; `mm_act_of`; the `ffn_dense` K-quant composition.
   `nemochonk_mm_device_test` **28 checks, 0 failed**: the GEMV / GEMM / Q8_K-round kernels one
   thread at a time vs the CPU backend bit for bit, in {512, 768, 3072}, the zero block included.
   `nemochonk_dense_test` 345 checks 0 failed (the pre-existing mm family unregressed).
3. **CUDA sm_75** - `/usr/local/cuda-13.1/bin/nvcc` 13.1, `-DCMAKE_CUDA_ARCHITECTURES=75`
   (`scratch/build-cuda`): the scoped build of every NemoChonk target (the libraries,
   `nemochonk_model_run`, `nemochonk_describe`, all 27 test binaries including the two new) with
   `-k 0`, **rc 0**, 0 warnings in any `models/nemochonk` file (the log's warning lines are every one
   pre-existing in `src/core`, `src/kernels`, hy4, ik2 - files this job never touches). The full-repo
   build (742 steps) was started, then replaced by the scoped one: the machine's loadavg sat at 150+
   from the other tenants' builds the whole run (the full build reached 24 of its remaining 447 steps
   in 20 minutes); every target the diff touches is in the scoped set, and the untouched components
   (strata/qfn, ik2, mm3, ds4, hy4) are other trees' business. `nc_ops_gpu.cu`'s object additionally
   rebuilt alone rc 0 at the step-3 commit; the step-2 commit verified the two new test targets plus
   `nemochonk_kernels` + `nemochonk_dense_test` rc 0.
4. **HIP syntax check** - the brief's exact command, the full sweep (no file arguments): rc 0 -
   "src/ 103 of 103, engines/qfn 82 of 82 HIP compiles clean for gfx1201", 0 FAIL. The sweep carries
   the family's 12 `.cu` files (mm.cu, mm_launch.cu, nc_ops_gpu.cu among them; the arm split per
   REPORT-int-nc0's nit fold: the kernels with `NEMOCHONK_BACKEND_HIP=1`, moe_gpu.cu with
   `NEMOCHONK_MOE_GPU=1`). Per-commit checks along the way: mm.cu + mm_launch.cu 2/2 at commits 1-2,
   nc_ops_gpu.cu 1/1 at commit 3.

No card time was taken: no GPU test binary run, no nvidia-smi or NVML load, the cards hidden in every
test run. The nvcc / ROCm-clang activity is build and -fsyntax-only only.

## GPU work owed to the manager (none run here)

1. **The device parity on a card** (the plan: "No card (the manager runs the device parity)"):
   `mm_kquant_gemv_kernel` / `mm_kquant_gemm_kernel` / `mm_round_q8k_kernel` against the CPU backend
   at blockDim > 1 - the off-card test drives one thread at a time, so the launch configuration (the
   GEMV's grid-stride over the whole grid, the GEMM's one block a row, the shared staging's
   `in_dim + in_dim / 256 * 4` bytes) has never executed anywhere. Behind the family's
   device-memory harness first (the tests pass host `std::vector` pointers - the same obligation
   REPORT-int-nc0's item 3 lists for every family library).
2. **The real-file bind on a card**: unsloth UD-Q4_K_XL's dense tensors through `nc_model`'s `mat`
   lambda (the refusal site this job opens) - bind, the upload sizes (`moe::row_bytes`' 144 / 176 /
   210 per 256), and the logits / BAR parity against llama.cpp at the NC bars.
3. **The tuning pass** (the family's N0.11-equivalent for the new kernels): the GEMV's per-block
   re-staging (every block stages the whole activation row), the dp4a / int8-MMA candidate rows (QFN's
   sm_75 dp4a / tensor-core tables are the structure reference), the amax hoist, the Q8_K code caching
   across a GEMM's blocks, and the per-arch shape tables.
4. **The Q8_K idempotence observation**: a fused read that pre-rounds with Q8_K would rely on a
   property this job deliberately did not claim; pin the double-rounding behaviour or extend the
   claim before adding such a caller.

## Open questions (for the manager)

1. **The QFN reading** (above): the plan's "port the existing QFN engine's K-quant kernels" met the
   plan's "bit-exact vs ggml-cpu generic rows" and QFN's own non-exactness note; resolved to QFN
   structure + ggml arithmetic (the MoE library's transcribed rows, which the plan itself names as the
   same block formats). The manager confirms the reading or reopens the port.
2. **The silent `in_dim % 256` contract at bind**: a dense tensor whose `in_dim` is not a whole number
   of 256-blocks would no-op at `mm()` (untouched output) rather than be refused at bind - the
   family's Q8_0 `% 32` contract behaves the same, so no bind-time dimension check was added here; if
   the manager wants the refusal, it is a few lines in `nc_model`'s `mat` lambda (and the Q8_0 arm
   would want the same).
3. **The full-repo CUDA build under saturation**: the scoped build covers every target the diff
   touches; the full-repo sm_75 build (742 steps) is available to the manager's card job or can be
   re-run here when the machine's load drops.

## Rules compliance

CPU only throughout: no GPU test binary run, no nvidia-smi or NVML load, the cards hidden in every
test run; stayed inside the worktree, relative paths only, the three sanctioned toolchain paths
(`/data/llm/toolchains/llama.cpp-3cf03257`, `/data/llm/toolchains/rocm-7.1-syntax`,
`/usr/local/cuda-13.1/bin/nvcc`) as arguments to the plan's own commands, nothing read or listed
outside them. Logs and build dirs under `scratch/` (gitignored). No `cd`, no `git stash`; the one
pattern-search was a read-only `pgrep -f` listing to locate this job's own orphaned build after a tool
interruption - the stop itself was an explicit-PID process-group kill of this job's own `setsid`
session, never a pattern-kill of another tenant's processes. No sub-agents; no questions asked;
named-path adds only (never `git add -A`; this report via `git add -f`, the house pattern per
REPORT-int-nc0's open question 3); no Co-Authored-By / Claude-Session / Assisted-by lines; no push.