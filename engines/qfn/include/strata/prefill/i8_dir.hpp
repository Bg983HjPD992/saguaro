// include/strata/prefill/i8_dir.hpp - the prompt projections (the trunk) as a register-direct int8 WMMA GEMM on the
// gfx11 / gfx12 matrix cores: the port of Strata f2fb0fef8's k_i8_dir (q4_moe_i8_direct.inc) onto QFN's Gemm::native,
// with the 9fd631cf9 family's int8 activation split (two slices, x ~ sc * (254 q1 + q2) per 64-group) and the tree's
// own int8 weight decode (moe_fused_iq.cu's load_unit / convert formulas) in place of the slab's.  Opt-in
// SAGUARO_PF_I8=1, default off: a new numerics arm (int8 activations and int8 weights against the FP16 dequantize +
// BLAS / WMMA product), so the golden / KL gate is the manager's before it joins anything default.
#pragma once

#include <cstdint>

namespace strata::prefill::i8_dir {

/// SAGUARO_PF_I8=1: Gemm::native's HIP path offers the trunk projections to this kernel (before the FP16 WMMA /
/// BLAS products and before dense MMQ when both are on).  Read once per process.
bool on();

/// The CURRENT device runs the kernels: exactly the gfx11 / gfx12 targets they are compiled for (the arch lists of
/// moe_fused_iq.cu's native expert kernels).  Cached per device.
bool available();

/// Y[t][n] = sum_k X[t][k] * W[n][k] (beta 0 only - the caller gates it), X FP16 at stride K, W the GGUF tensor of
/// `ggml_type` (N rows of K, block layout), Y FP32 at stride ldy (<= 0: N).  False - nothing launched, the caller
/// keeps its own path - for any shape or type this kernel does not cover: the types Q8_0 / Q4_K / Q5_K / Q5_1 (the
/// tree's decoded int8 forms; Q6_K and every other type decline), K a multiple of 64 (Q4_K / Q5_K: of 256), T and
/// N at least 1.  The weights are decoded to a planar int8 copy per call (no packed copy exists for the trunk
/// tensors); the activations are quantized per call.
bool gemm(const uint16_t* X, int ggml_type, const void* W, float* Y, int64_t T, int64_t N, int64_t K, int64_t ldy,
          void* stream);

}  // namespace strata::prefill::i8_dir

#if !defined(__HIPCC__)
// i8_dir.cu is part of the HIP builds' strata_mmq only (gemm.cu's hook is HIP-gated too): another build has no
// such kernels.
namespace strata::prefill::i8_dir {
inline bool on() { return false; }
inline bool available() { return false; }
inline bool gemm(const uint16_t*, int, const void*, float*, int64_t, int64_t, int64_t, int64_t, void*) { return false; }
}  // namespace strata::prefill::i8_dir
#endif