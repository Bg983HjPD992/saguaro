// models/nemochonk/kernels/mm.cu - the matmul family's kernels, ONE source for CUDA (nvcc) and HIP
// (hipcc): plain FP32/FP64 math and wave32-safe shuffles through the hip_compat layer, no WMMA and no
// arch-specific feature - the same per-element body as the CPU backend (mm_body.inc), one thread per
// output element, the Q8_0 activation rounding one warp per 32-block.  The launch shapes are the
// correctness-first ones (N0): every thread reads its W row and the activation row straight from
// global (the activation row is small and shared by the row's outputs, so the loads hit cache);
// tensor-core tiles, dp4a and the amax hoist are the tuning passes (N0.11 and the family's N1).
//
// The kernels and nothing else: kernels/mm_launch.cu is the one file that spells the launch syntax (the
// dsa / mqa split), so this file stays ordinary C++ that a tree with no toolkit can compile and run -
// tests/device drives the kernels one thread at a time - and mm_device.hpp declares them, so a
// signature that drifts is a compile error, not a silent one.
//
// Pointer space: device pointers (the API copies nothing itself; the host-side tests that run under
// a GPU build need a device-memory harness first - REPORT's card checks).
#include "nemochonk/kernels/mm_device.hpp"

#include "mm_body.inc"

namespace nemochonk::kernels {

__global__ void mm_round_el_kernel(const float* x, float* y, size_t n, int bf16) {
    size_t i = (size_t) blockIdx.x * blockDim.x + threadIdx.x;
    const size_t stride = (size_t) blockDim.x * gridDim.x;
    for (; i < n; i += stride) y[i] = bf16 ? nc_round_bf16(x[i]) : x[i];
}

/// One warp per 32-element block: the amax by a shuffle tree (the same value on every lane), then
/// the SIMD rounding (id = 127/amax, ties to even) - nc_q8_0_block's order, one block per warp.
__global__ void mm_round_q8_kernel(const float* x, float* y, size_t nblocks) {
    const size_t b = (size_t) blockIdx.x * (blockDim.x / 32) + threadIdx.x / 32;
    const int lane = threadIdx.x & 31;
    if (b >= nblocks) return;
    const float v = x[b * 32 + lane];
    float amax = fabsf(v);
    for (int off = 16; off > 0; off >>= 1) amax = fmaxf(amax, __shfl_xor_sync(0xFFFFFFFFu, amax, off));
    const float dh = nc_f16_to_f32(nc_f32_to_f16(amax / 127.0f));
    const float id = amax != 0.0f ? 127.0f / amax : 0.0f;
    y[b * 32 + lane] = dh != 0.0f ? std::nearbyint(v * id) * dh : 0.0f;
}

/// One thread per (row, output): the dot with the activation rounding fused (mm_act_at), the W row
/// read at its stored width.
__global__ void mm_kernel(const char* W, int wtype, const float* x, float* y, int64_t n, int64_t out_dim,
                          int64_t in_dim, int64_t rb, int act) {
    const int64_t gid = (int64_t) blockIdx.x * blockDim.x + threadIdx.x;
    if (gid >= n) return;
    const int64_t r = gid / out_dim, o = gid % out_dim;
    y[gid] = mm_dot(W + o * rb, (MmWeight) wtype, x + r * in_dim, (size_t) in_dim, (MmAct) act);
}

__global__ void ffn_relu2_clamp_kernel(float* x, size_t n, float limit) {
    size_t i = (size_t) blockIdx.x * blockDim.x + threadIdx.x;
    const size_t stride = (size_t) blockDim.x * gridDim.x;
    for (; i < n; i += stride) x[i] = mm_relu2_clamp_f(x[i], limit);
}

}  // namespace nemochonk::kernels