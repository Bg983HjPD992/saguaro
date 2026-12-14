// include/strata/prefill/dense_f32.hpp - the dense F32 route's (SAGUARO_DENSE_F32, gemm.cu) eligibility test and the
// sizing of the conversion buffers it reuses, in one place the route, the prompt path's reserve (Prefill::init's
// stall-132 block) and the off-card reserve test all read.  Dependency-free on purpose (compiled_geo.hpp only): CPU,
// CUDA and HIP sources include it; the route itself is a pre-sm_75 CUDA build's (gemm.cu, SAGUARO_PRE75_BUILD).
#pragma once

#include <cstdint>

#include "strata/core/compiled_geo.hpp"

namespace strata::prefill {

/// The conversion buffers' activation slice: at most this many FP16 values per slice (32 MiB; 64 MiB as FP32).
constexpr int64_t kXSliceElems = 16ll << 20;

// The smallest T taken for a weight of N rows and K columns (0: never): the measured shapes only - the 2560-column
// qkv (10240 rows), query (12288) and gate (6144) projections and the 2560-row output projections (6144 and 4096
// columns), each from a T where the FP32 route (its conversions included) is the faster one or within ~7% of the FP16
// call (the gate projection below ~1300 tokens, the 4096-column output projection near 4096) and well above the T
// where the two stop agreeing bitwise.  Every other shape (a row slice of a weight too) keeps the FP16 call.
inline int64_t dense_f32_min_t(int64_t N, int64_t K) {
    if (strata::geo::kQwen4) {
        // Qwen4's like shapes (qkv / query 8192 x 2048, gate 4096 x 2048, out 2048 x 4096): the same thresholds, not yet
        // measured on a P40 - run gemm_f32_parity before turning SAGUARO_DENSE_F32 on
        if (K == 2048 && N == 8192) return 256;
        if (K == 2048 && N == 4096) return 512;
        if (N == 2048 && K == 4096) return 4096;
        return 0;
    }
    if (K == 2560 && (N == 10240 || N == 12288)) return 256;
    if (K == 2560 && N == 6144) return 512;
    if (N == 2560 && (K == 6144 || K == 4096)) return 4096;
    return 0;
}

/// The route's weight buffer for a matrix of N rows and K columns, in the conversion buffer's 2-byte elements: the
/// FP16 weight widened to FP32 (f16_to_f32, gemm.cu), 2 elements per value.  The reserve Prefill::init takes is the
/// largest eligible matrix's (issue #14: it was missed, and the route's 8192 x 2048 copy - 64 MiB on Qwen4 - grew
/// past the reserve beside running verify windows).
inline int64_t dense_f32_w_elems(int64_t N, int64_t K) {
    if (N <= 0 || K <= 0) return 0;
    return 2 * N * K;
}

/// The route's activation buffer at its largest over every chunk size T, in the conversion buffer's 2-byte elements:
/// the route slices X into ceil-based slices of kXSliceElems values as FP32 (gemm.cu, Gemm::f16), so a slice holds at
/// most ceil(kXSliceElems / K) rows - 2 elements each.  (The BF16 path's own reserve, floor-sliced, never exceeds
/// kXSliceElems * 2 elements; this is the route's slightly larger ceiling.)
inline int64_t dense_f32_x_elems(int64_t K) {
    if (K <= 0) return 0;
    return 2 * K * ((kXSliceElems + K - 1) / K);
}

}  // namespace strata::prefill