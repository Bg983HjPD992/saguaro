VERDICT: FIX-FIRST

# REVIEW-RESULT - nc-dense-kquant-gpu (NemoChonk: dense K-quant matmuls on the card), at a00eb7ee9

Read-only review of `git diff ee9447029a128f6f9f5acbea49f060f9ca440049..HEAD` (the base `saguaro/q1-nc-n1-1-model`
plus three content commits and the report: `c6da2b3ec` the mm kernels / launchers split, `9f3b69188` the K-quant
library + the two tests, `a7f1c0eb9` the `nc_ops_gpu` dense dispatch, `a00eb7ee9` the report) against
PLAN-nc-dense-kquant-gpu.md and REPORT-nc-dense-kquant-gpu.md. 14 files, +1003/-122, all under
models/nemochonk/** plus the report. Nothing under serve/, engines/, src/ or include/ moves, so serve/qfn_engine.py
(generated) is untouched and the engine surface is untouched. No card time was taken by me or, per the report, by
the coder. Every check the plan names that is runnable here was re-run by this review first-hand (CPU-only: nvcc
build, ROCm-clang -fsyntax-only, ctest); nothing that touches a GPU was run.

The verdict rests on one ground - the plan's "port the QFN engine's K-quant kernels ... rather than writing new
ones" clause, which the plan's own bit-exactness bar makes unsatisfiable and which the coder routed to the manager
(report open question 1). It is a scope decision the coder cannot fix alone, so ./BLOCKED.md is written alongside
this file. Everything else the plan requires is done and verified; the branch is otherwise merge-ready, and the
coder's work is high quality - the deviation is disclosed with evidence, not buried. The manager resolves this in
one call: confirm the reading (the branch then merges) or reopen the port (which then collides with the plan's own
test, exposing the plan's inconsistency).

## The FIX-FIRST ground - the plan's QFN-port clause vs the plan's bit-exact bar

PLAN-nc-dense-kquant-gpu.md:4 requires: "Add device GEMV (decode) + GEMM (prefill) for Q4_K/Q5_K/Q6_K dense rows -
port the existing QFN engine's K-quant kernels (engines/qfn, the MMQ/MMVQ paths; sm_75 dp4a / int8 tensor cores,
sm_61 dp4a, HIP) rather than writing new ones". The coder did not port QFN's kernels; the new device kernels
(models/nemochonk/kernels/mm.cu:68 `mm_kquant_gemv_kernel`, :83 `mm_kquant_gemm_kernel`, :48
`mm_round_q8k_kernel`; the arithmetic in models/nemochonk/kernels/mm_body.inc:144 `mm_kquant_row_dot`) carry no
dp4a / MMA and run ggml's scalar int8/float arithmetic instead.

The plan's two demands cannot both be met, and the coder showed why (report "The reading"), which I verified:

- QFN's K-quant paths are Q8_1-based, not Q8_K-based, and their own header documents them as NOT bit-exact:
  engines/qfn/include/strata/kernels/dp4a_mmq.hpp:12-13 ("EXACTNESS. A new int8 product is not bit-identical to the
  FP16 path (different quantization, different summation) and not to llama.cpp's MMQ either"). The K-quant library
  loader engines/qfn/src/prefill/mmq_kq_lib.cu loads llama.cpp's own MMQ kernels, whose vec_dot "sums mma fragments
  in its own order" (dp4a_mmq.hpp:13). Neither can produce ggml-cpu's generic Q8_K rows bit-for-bit.
- The plan's test bar (PLAN-nc-dense-kquant-gpu.md:6) is "bit-exact vs ggml-cpu generic rows". A literal port of
  QFN's Q8_1 / MMQ paths would fail the plan's own test.
- The plan itself names the alternative source: "the expert-side K-quant rows in moe_gpu.cu (041fc1620) are the
  same block formats". The coder transcribed the MoE library's `kquant_row_dot` / `q8_K_quant` (models/nemochonk/
  moe/moe.hpp:689, :155) - which `moe_ggml_test` pins bit-exact against ggml-cpu - into mm_body.inc op for op. I
  diffed both transcriptions against moe.hpp line for line: `mm_kquant_row_dot` (mm_body.inc:144) and
  `nc_q8_K_block` (mm_body.inc:68) are identical to moe.hpp's `kquant_row_dot` / `q8_K_quant` (same int lanes, same
  f32 order, same Q6_K -32 offset, same Q4_K/Q5_K fifth-bit and min-term handling). The delivered path is therefore
  bit-exact with ggml-cpu's generic rows and with the expert path on the same weights, which the test confirms
  (below).

So the coder resolved a self-contradictory plan by keeping the test bar and the feature's goal, took QFN's
structure (the GEMV / GEMM shapes, the shared staging, the kernels / launchers split), and disclosed the reading as
report open question 1 ("The manager confirms the reading or reopens the port"). Under REVIEW-BRIEF's binding rule
("Any required item missing or 'deferred' by the coder is FIX-FIRST ... whatever the reason given"), the unmet
"rather than writing new ones" clause is FIX-FIRST; and because the ground is a scope decision only the manager can
make, ./BLOCKED.md names it. This is not a criticism of the coder's judgement - the resolution is the only one that
satisfies the plan's test - but a reviewer may not pass a skipped plan item, so the decision is surfaced.

## Findings, by severity

No correctness bug found. The K-quant arithmetic, the Q8_K quantizer, the shared-memory staging and the launch
shapes are sound (details under "Verified" below); no weakened assertion, no test turned from answered to refused
(the diff adds two new test files and touches no existing assertion); no lock, thread or stdout hazard (the diff
adds no threading or locking); no path outside the repo and no secret in the code (the report's three toolchain
paths are the plan's own, arguments to its commands); commit hygiene clean (three content commits, named paths, no
attribution trailers, no push). The items below are the FIX-FIRST ground (above) and confirmations / observations
the coder's report already raises - they are the manager's calls or notes for the card job, not defects:

- **F1 (FIX-FIRST, above)** the plan's QFN-port clause is not met as worded; a scope decision (BLOCKED.md).
- **O1 (observation, for the card / tuning pass)** the K-quant launchers size the dynamic shared memory at
  `in_dim + in_dim / 256 * 4` bytes (models/nemochonk/kernels/mm_launch.cu:89) and never call
  `cudaFuncSetAttribute(cudaFuncAttributeMaxDynamicSharedMemorySize)`. An `in_dim` past the default per-block
  dynamic shared-memory cap (48 KB on sm_75, i.e. `in_dim` above roughly 48,000) would fail at launch. UD-Q4_K_XL's
  dense dims are far below this, and the coder already lists the shared staging's byte count as owed card-parity
  work (report owed item 1); the bound is noted so the card job exercises it explicitly.
- **O2 (confirmation)** the Q8_K idempotence claim is scoped to None / BF16 / Q8_0 (models/nemochonk/kernels/mm.hpp,
  the `mm_round_act` doc), correctly: Q8_K's f32 scale leaves double-rounding unpinned, and nothing pre-rounds with
  Q8_K (the K-quant matmul quantises its input internally). The report's owed item 4 (pin the double-rounding
  behaviour before any fused pre-round caller) is the right follow-up.
- **O3 (confirmation)** the silent `in_dim % 256` contract - `mm()` / `mm_round_act()` no-op on a partial row rather
  than refusing at bind - matches the family's existing Q8_0 `% 32` behaviour (mm_launch.cu:84-85, mm_cpu.cpp). The
  report routes a bind-time refusal as open question 2; the manager's call, consistent with the family.
- **O4 (confirmation, mechanism)** the plan's "device path vs host on gpu::fake" is delivered through the family's
  off-card `tests/device` pattern (tests/device/mm_device_test.cpp), not through gpu::fake itself. gpu::fake
  (src/gpu/fake) is a memory fake that does not execute CUDA kernels, so it cannot run kernel arithmetic; `tests/
  device` - compiling kernels/mm.cu as C++ against tests/device/cuda_runtime.h and driving the kernels one thread at
  a time against the CPU backend - is the family's established off-card kernel-test mechanism (dsa N0.5, mqa N0.6)
  and the only one that runs the kernels. The substance (device kernels vs host, bit for bit, off-card) is met; the
  report discloses the CPU-backend-carried-into-the-target detail (report "other calls" item 4). Not a missing
  item.
- **O5 (confirmation)** the Q8_0 rounding kernel's `__shfl_xor_sync` gains an identity macro in the tests/device
  stub (tests/device/cuda_runtime.h:36) so mm.cu compiles as C++ in the new device-test target; the stub runs only
  the one-thread-a-block shape, where the identity is correct, and the new K-quant kernels take no shuffle at all
  (their staging is one thread a 256-block by design). The dsa / mqa device tests are unaffected (the macro is
  additive).

## Verified first-hand (the plan's runnable checks; logs under scratch/review-*)

Host was loaded by other tenants throughout; everything below ran to completion, -j 16, cards hidden
(CUDA_VISIBLE_DEVICES= / HIP_VISIBLE_DEVICES= / ROCR_VISIBLE_DEVICES=), no GPU program run.

1. **CPU build + the plan's test modules** - fresh configure + build into scratch/review-build-cpu (Release,
   Ninja, -DMAYA_BUILD_TESTS=ON, ggml at /data/llm/toolchains/llama.cpp-3cf03257): rc 0, 0 warnings. The three
   modules the plan's tests name, run direct, cards hidden:
   - `nemochonk_mm_kquant_test` **101 checks, 0 failed** - `mm()` bit-exact (memcmp) vs ggml-cpu's generic
     `ggml_vec_dot_q{4,5,6}_K_q8_K_generic` rows and vs the MoE library's `dense_mm` on ggml-quantized weights,
     Q4_K / Q5_K / Q6_K x in {512, 768, 3072} x 3 trials (a negative-max row, a tiny-scale row, the zero block),
     the Q8_K round trip vs `moe::round_q8_K`, the no-op contracts, `mm_row_bytes` vs `ggml_row_size`, the
     `ffn_dense` K-quant composition. This is the plan's "bit-exact vs ggml-cpu generic rows" test, and it really
     exercises the change (it calls `mm()` with the new K-quant weights and compares bit for bit).
   - `nemochonk_mm_device_test` **28 checks, 0 failed** - the GEMV / GEMM / Q8_K-round kernels one thread at a time
     vs the CPU backend bit for bit, in {512, 768, 3072}, the zero block included. This is the plan's "device path
     vs host" test (O4's mechanism), and it drives the three new kernels against the real CPU backend source.
   - `nemochonk_dense_test` **345 checks, 0 failed** (worst rel 4.95e-08) - the pre-existing mm family unregressed.
2. **CUDA sm_75** - fresh configure + build into scratch/review-build-cuda
   (-DMAYA_ENABLE_CUDA=ON, -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc, -DCMAKE_CUDA_ARCHITECTURES=75),
   nvcc 13.1 V13.1.115: every NemoChonk target the diff touches - the five libraries and all 25 test / tool
   binaries, including the two new ones - rc 0, **0 `warning:` lines**. All 12 CUDA objects built, including the
   three the diff moves (kernels/mm.cu, kernels/mm_launch.cu, model/nc_ops_gpu.cu). (The scoped build covers every
   target the diff touches; the report's note that the full-repo build was replaced under load stands as their
   record - the untouched components are other trees' business.)
3. **HIP syntax check** - the brief's exact command (python3 tools/hip_syntax_check.py --rocm
   /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16):
   rc 0, "src/ 103 of 103, engines/qfn 82 of 82 HIP compiles clean for gfx1201", 0 FAIL (the tool's file list
   covers the src/ + models/ trees, so the family's .cu files are in the sweep). The three diff-touched .cu files
   re-run by name: 3 of 3 clean for gfx1201.

No card time was taken: no GPU test binary run, no engine run, no nvidia-smi or NVML load; the nvcc / ROCm-clang
activity is build and -fsyntax-only only.

## Verified by reading (the brief's other checks)

- **Behaviour with the feature OFF is unchanged.** The F32 / BF16 / Q8_0 paths are byte-identical: commit
  `c6da2b3ec` is a pure move - I diffed the five API definitions (`mm_row_bytes`, `mm_round_act`, `mm`,
  `ffn_relu2_clamp`, `ffn_dense`) and `check` / `sync` from the base kernels/mm.cu against the new
  kernels/mm_launch.cu and all seven are identical, and the four kernels that left the anonymous namespace
  (`mm_round_el_kernel`, `mm_round_q8_kernel`, `mm_kernel`, `ffn_relu2_clamp_kernel`) are identical between the
  base and `c6da2b3ec`'s kernels/mm.cu. The new `MmWeight` / `MmAct` arms are appended (F32 / BF16 / Q8_0 keep
  their values), `mm_act_of` is unchanged for the old types, and the Q8_K branches in `mm()` / `mm_round_act()`
  return before the old paths, so a non-K-quant call runs the prior line for line.
- **The dispatch opens exactly at the plan's refusal site.** `nc_model.cpp:189`'s `mat` lambda gates on
  `ops::mat_supported`; on a GPU build that is `nc_ops_gpu.cu:83` (`mm_type`), which `a7f1c0eb9` extends with
  Q4_K / Q5_K / Q6_K (ggml type ids 12 / 13 / 14, matching moe_types.hpp:23-25 and pinned by the test), so
  UD-Q4_K_XL's dense tensors now pass and upload at `moe::row_bytes`' K-quant sizes. The CPU side is untouched:
  `nc_ops_cpu.cpp:24`'s `mm_type` still maps only F32 / BF16 / Q8_0, `mat_supported` falls back to
  `moe::type_supported`, and `matmul` routes the K-quants to `moe::dense_mm` - which `mm_kquant_test` pins
  bit-identical to `k::mm`'s new exact-int path, so the two backends agree. `hc_read_norm`'s production callers all
  pass `MmAct::None` (nc_model.cpp:684-720), so the new Q8_K activation never reaches the head-concat read.
- **The generated file is untouched.** serve/qfn_engine.py is not in the diff; no source+generator path moves.
- **The tests really exercise the change** (above, items 1). No existing test was edited or weakened; the diff adds
  tests/mm_kquant_test.cpp and tests/device/mm_device_test.cpp, adds the two CMake targets
  (models/nemochonk/CMakeLists.txt:135-143, tests/device/CMakeLists.txt:27-36) and the stub's shuffle macro.
- **No paths outside the repo, no secrets** in any changed file.

## Plan conformance

| # | PLAN-nc-dense-kquant-gpu.md requirement | status |
|---|---|---|
| 1 | Base: saguaro/q1-nc-n1-1-model (ee9447029) (:2) | done - the diff starts at ee9447029a |
| 2 | Add device GEMV (decode) + GEMM (prefill) for Q4_K / Q5_K / Q6_K dense rows (:3-4) | done - mm_kquant_gemv_kernel (mm.cu:68) / mm_kquant_gemm_kernel (mm.cu:83) over mm_kquant_row_dot (mm_body.inc:144); the dense dispatch opens (nc_ops_gpu.cu:71-78, a7f1c0eb9); bit-exact vs ggml-cpu (mm_kquant_test 101/0) |
| 3 | Port the existing QFN engine's K-quant kernels (MMQ/MMVQ; sm_75 dp4a / int8 tensor cores, sm_61 dp4a, HIP) rather than writing new ones (:4) | missing as worded - new kernels with ggml arithmetic, no dp4a / MMA; QFN's K-quant paths are Q8_1-based and documented non-exact (dp4a_mmq.hpp:12-13), so a literal port fails the plan's own bit-exact bar; disclosed as report open question 1. FIX-FIRST ground; a scope decision (BLOCKED.md) |
| 4 | The expert-side K-quant rows in moe_gpu.cu (041fc1620) are the same block formats (:5) | done (as the reference) - moe.hpp's kquant_row_dot / q8_K_quant transcribed op for op into mm_body.inc (verified identical), the source the plan points at |
| 5 | Tests: bit-exact vs ggml-cpu generic rows on CPU fixtures (:6) | done - mm_kquant_test memcmp bit-exact vs ggml_vec_dot_q{4,5,6}_K_q8_K_generic and moe::dense_mm; re-run 101/0 |
| 6 | Tests: device path vs host on gpu::fake (:6) | done (family mechanism) - tests/device/mm_device_test.cpp drives the three new kernels vs the CPU backend bit for bit, re-run 28/0; gpu::fake is a memory fake that cannot execute kernels, so tests/device (the dsa / mqa precedent) is the off-card mechanism; disclosed (O4) |
| 7 | CUDA sm_75 build (:6) | done - re-run first-hand: every NemoChonk target the diff touches, rc 0, 0 warnings, all 12 CUDA objects incl. the three touched |
| 8 | HIP syntax (:6) | done - re-run first-hand with the brief's exact command: rc 0, src/ 103 of 103 + engines/qfn 82 of 82 clean for gfx1201, 0 FAIL; the three touched .cu files 3 of 3 |
| 9 | No card (the manager runs the device parity) (:6) | done - no GPU test binary run, no engine, no nvidia-smi / NVML load by the coder or by this review; the device parity is owed to the manager (below) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this worktree; the diff adds no
runtime / engine / spec surface - family kernels, tests, CMake - and the plan's own checks were re-run directly by
this review).

## GPU / card work owed to the manager (none run here)

REPORT-nc-dense-kquant-gpu.md's owed list stands, re-read and confirmed against the code at this HEAD: (1) the
device parity on a card - mm_kquant_gemv_kernel / mm_kquant_gemm_kernel / mm_round_q8k_kernel against the CPU
backend at blockDim > 1 behind the family's device-memory harness (the off-card test drives one thread at a time, so
the launch configuration - the GEMV's grid-stride, the GEMM's one block a row, the shared staging's
`in_dim + in_dim / 256 * 4` bytes, O1's bound - has never executed anywhere); (2) the real-file bind on a card -
UD-Q4_K_XL's dense tensors through nc_model's `mat` lambda, the upload sizes (144 / 176 / 210 per 256) and the
logits / BAR parity against llama.cpp; (3) the tuning pass - the GEMV's per-block re-staging, the dp4a / int8-MMA
candidate rows (QFN's sm_75 tables are the structure reference), the amax hoist, the Q8_K code caching, the per-arch
shape tables; (4) the Q8_K idempotence observation (O2).

## Run discipline

CPU only throughout: no GPU test binary run, no engine run, no nvidia-smi as a command, no NVML load. Stayed inside
the worktree; relative paths only, the plan's own toolchain paths (/data/llm/toolchains/llama.cpp-3cf03257,
/data/llm/toolchains/rocm-7.1-syntax, /usr/local/cuda-13.1/bin/nvcc) as arguments to its commands, nothing read or
listed outside them. Temp files and logs under scratch/ (scratch/review-*: the two build dirs, the
configure / build / ctest / hip logs, the diff extracts). No cd, no git stash, no pkill -f / pgrep -f; no
sub-agents; no questions asked; named-path adds only (never git add -A); no Co-Authored-By / Claude-Session /
Assisted-by lines; no push. REVIEW-RESULT.md and BLOCKED.md the only files written (REVIEW-RESULT.md overwrites the
prior review's tracked file, the house pattern), committed force-added past the shared clone's info/exclude; no code
edited; tools/review_lint.py run on this file.
