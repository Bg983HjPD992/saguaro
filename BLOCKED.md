The review's only FIX-FIRST ground is a scope decision only the manager can make: PLAN-nc-dense-kquant-gpu.md
requires porting the QFN engine's K-quant kernels "rather than writing new ones", but the plan's own bit-exactness
test bar makes that impossible, and the coder resolved the contradiction by writing new ggml-arithmetic kernels -
which the manager must now confirm or reopen.

## Why this is blocked on the manager

PLAN-nc-dense-kquant-gpu.md:4 says: "Add device GEMV (decode) + GEMM (prefill) for Q4_K/Q5_K/Q6_K dense rows -
port the existing QFN engine's K-quant kernels (engines/qfn, the MMQ/MMVQ paths; sm_75 dp4a / int8 tensor cores,
sm_61 dp4a, HIP) rather than writing new ones". The same plan, :6, sets the test bar: "bit-exact vs ggml-cpu
generic rows".

The two cannot both be met. QFN's K-quant paths are Q8_1-based, not Q8_K-based, and their own header documents them
as not bit-exact: engines/qfn/include/strata/kernels/dp4a_mmq.hpp:12-13 ("EXACTNESS. A new int8 product is not
bit-identical to the FP16 path (different quantization, different summation) and not to llama.cpp's MMQ either (its
vec_dot sums mma fragments in its own order)"). The K-quant loader engines/qfn/src/prefill/mmq_kq_lib.cu loads
llama.cpp's MMQ kernels, whose summation order differs from ggml-cpu's generic rows. Porting any of them would fail
the plan's own bit-exact test. There is no bit-exact QFN K-quant device path to port.

The coder found this, resolved it by keeping the test bar (ggml's Q8_K activations + ggml-cpu's generic eight-lane
rows, transcribed op for op from the MoE library's moe.hpp - the source the plan itself points at as "the same block
formats"), took QFN's kernel structure, and disclosed the reading as REPORT-nc-dense-kquant-gpu.md open question 1:
"The manager confirms the reading or reopens the port." The coder did not - and could not - resolve a
self-contradictory plan unilaterally; that is a manager call.

## What I tried (to confirm the coder cannot fix this alone)

- Verified QFN's K-quant paths are Q8_1-based and non-exact (dp4a_mmq.hpp:12-13; mmq_kq_lib.cu loads llama.cpp's
  MMQ), so a literal port cannot satisfy the plan's bit-exact bar.
- Verified the delivered path is bit-exact: mm_body.inc's mm_kquant_row_dot (:144) and nc_q8_K_block (:68) are
  identical to moe.hpp's kquant_row_dot (:689) / q8_K_quant (:155), and nemochonk_mm_kquant_test (re-run, 101
  checks 0 failed) compares mm() bit for bit against ggml-cpu's own ggml_vec_dot_q{4,5,6}_K_q8_K_generic rows and
  the MoE library's dense_mm.
- Confirmed there is no reading under which the coder could both "port QFN's kernels rather than writing new ones"
  and pass the plan's bit-exact test - the two demands are mutually exclusive given QFN's documented non-exactness.

So the coder has done everything the plan's goal and test require; the remaining step is not code, it is a ruling.

## What would unblock it

The manager's one-line decision on REPORT-nc-dense-kquant-gpu.md open question 1:

- Confirm the reading (QFN structure + ggml arithmetic, dp4a / MMA deferred to the tuning pass) - the branch then
  merges; every other plan item is done and verified (see REVIEW-RESULT.md's conformance table), and the work is
  high quality with strong bit-exact tests.
- Or reopen the port - which would require the coder to port QFN's Q8_1 / MMQ kernels, after which the plan's own
  bit-exact test cannot pass, exposing the plan's inconsistency for amendment.

Either way this review is otherwise complete: no correctness bug, the feature OFF is byte-identical, the dispatch
opens at the plan's refusal site, the generated file is untouched, and the CUDA sm_75 build, the HIP syntax check
and the plan's test modules were all re-run first-hand and pass (REVIEW-RESULT.md).
