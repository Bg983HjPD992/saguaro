// src/prefill/i8_dir.cu - the prompt projections (the trunk) as a register-direct int8 WMMA GEMM on the gfx11 /
// gfx12 matrix cores; see include/strata/prefill/i8_dir.hpp.  The port of Strata f2fb0fef8's q4_moe_i8_direct.inc
// (k_i8_dir + dir_decode + the k_split_act_i8 activation split, 9fd631cf9's family) onto QFN's Gemm::native:
// one wave = 32 weight rows x NQ * 16 tokens, no LDS and no barrier; the A fragments come straight from a planar
// int8 copy of the weights and the B fragments straight from the int8 activation slices.
//
// What the port changes against the upstream kernel, and why:
//   - the weights.  Upstream reads a packed s8 copy of its own slab format (build_packed_s8) or decodes the slab's
//     wire per call.  Ours decodes the GGUF tensor per call with the tree's own int8 decode (moe_fused_iq.cu's
//     load_unit / convert, transcribed below): Q8_0's bytes as they are, the K-quants' codes with the affine
//     minimum (w = g * q + c), Q5_1 likewise.  Q6_K and every other type decline (gemm() returns false): their
//     int8 form is not one of the tree's decoded formats, and inventing one here would be a new quantization with
//     no card to verify it on.
//   - the k permutation.  Upstream walks a 64-group's k as k = 32 h + 8 j + i (one WMMA step's 16 k straddle two
//     halves of the group), because its group scale is per 64.  The GGUF formats scale per 32, so every WMMA step
//     here contracts 16 k inside ONE 32-value sub-block: step (s, m) of group g is k 64g + 32s + 16m .. + 15.  The
//     integer sums are the same products regrouped - exact in int32 either way (|cg| <= 32 * 128 * 32385 < 2^31,
//     the doubled slice's intermediate included) - and the fp32 epilogue is one add per (group, sub-block):
//     tot += (g * sc) * cg  (+ c * sum_a for the has-min types), in a fixed order (g, then s, then j, t, i).
//   - the activations.  Upstream's k_split_act_i8 cut the FP32 activation of a 64-group into two int8 slices
//     (x ~ sc * (254 q1 + q2), sc = amax / (127 * 254)); here X arrives FP16 (Gemm::native's), read exactly
//     (fp16 -> fp32 loses nothing), and the quantizer also writes, for the has-min weight types, the sum of the
//     activation codes per 32 (sum_a = sc * (254 sum q1 + sum q2)) - the minimum correction c * sum_a needs it,
//     the same role the expert path's bsum spare bytes play.
//   - the epilogue's scale rows.  Upstream's per-row group scale epr came from its packed copy; here it is the
//     decode's (g, c) float2 per 32-value sub-block, gathered per accumulator element through i8_row_of.
//
// Numerics: a new arm against the FP16 dequantize + BLAS / WMMA product (int8 activations ~15 bits of the group
// maximum, int8 weights exact for the decoded formats), opt-in SAGUARO_PF_I8=1, default off; the golden / KL gate
// is the manager's (scratch/port-hip-int8-prefill/run.sh).  Upstream's own numbers (R9700 gfx1201 Ultra 4K 2202 ->
// 2542, 16K 2194 -> 2562 engine tok/s; golden top-1 0.97587 / KL 0.014301, 4/4; new-vs-old mean KL 0.0034) are
// theirs, on their engine, not measured here.
//
// HIP only (the file is in the HIP builds' strata_mmq); gfx11 / gfx12 wave32 only - the arch lists of
// moe_fused_iq.cu's native expert kernels, and the same __builtin_amdgcn_wmma_i32_16x16x16_iu8 wrappers.
#include "strata/prefill/i8_dir.hpp"

#include "strata/kernels/gfx_arch.hpp"

#include <cuda_fp16.h>
#include <cuda_runtime.h>

#include "ggml.h"

#define GGML_COMMON_DECL_CUDA
#define GGML_COMMON_IMPL_CUDA
#include "ggml-common.h"

#include <algorithm>
#include <atomic>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>

namespace strata::prefill::i8_dir {
namespace {

// the arch lists of moe_fused_iq.cu (never a prefix - another gfx11 / gfx12 part gets the trapping body, and
// available()'s device gate refuses it before a launch)
#if defined(__gfx1100__) || defined(__gfx1101__) || defined(__gfx1102__) || defined(__gfx1103__) || defined(__gfx1150__) || defined(__gfx1151__)
#define I8_DIR_W11 1
#else
#define I8_DIR_W11 0
#endif
#if defined(__gfx1200__) || defined(__gfx1201__)
#define I8_DIR_W12 1
#else
#define I8_DIR_W12 0
#endif
#define I8_DIR_WMMA (I8_DIR_W11 || I8_DIR_W12)

// the block layouts this file decodes (the same sizes moe_fused_iq.cu pins)
static_assert(sizeof(block_q4_K) == 144 && sizeof(block_q5_K) == 176 && sizeof(block_q5_1) == 24 &&
                  sizeof(block_q8_0) == 34,
              "the GGUF block layouts the int8 trunk decode reads");

// the byte reads and the fp16 unpack of moe_fused_iq.cu's decode
__device__ __forceinline__ uint32_t ld16(const uint8_t* p) { return *(const uint16_t*) p; }
__device__ __forceinline__ uint32_t ld32(const uint8_t* p) { return ld16(p) | (ld16(p + 2) << 16); }
__device__ __forceinline__ uint32_t ld32a(const uint8_t* p) {
    return ((uintptr_t) p & 3) == 0 ? *(const uint32_t*) p : ld32(p);
}
__device__ __forceinline__ float half_at(uint32_t w) { return __half2float(__ushort_as_half((unsigned short) w)); }

// one A / B fragment: gfx11 16 int8 per lane (uint4), gfx12 8 (uint2) - moe_fused_iq.cu's nw_frag / nw_ab / nw_v
typedef int i8_i4 __attribute__((ext_vector_type(4)));
typedef int i8_i2 __attribute__((ext_vector_type(2)));
typedef int i8_i8 __attribute__((ext_vector_type(8)));
#if I8_DIR_W12
typedef uint2 i8frag;
typedef i8_i2 i8ab;
__device__ __forceinline__ i8ab i8_v(uint2 v) { return i8ab{(int) v.x, (int) v.y}; }
#else
typedef uint4 i8frag;
typedef i8_i4 i8ab;
__device__ __forceinline__ i8ab i8_v(uint4 v) { return i8ab{(int) v.x, (int) v.y, (int) v.z, (int) v.w}; }
#endif
__device__ __forceinline__ i8frag i8_ld(const int8_t* p) {
#if I8_DIR_W12
    return *reinterpret_cast<const uint2*>(p);
#else
    return *reinterpret_cast<const uint4*>(p);
#endif
}
__device__ __forceinline__ i8_i8 i8_wmma(i8ab a, i8ab b, i8_i8 c) {
#if I8_DIR_W11
    return __builtin_amdgcn_wmma_i32_16x16x16_iu8_w32(true, a, true, b, c, false);
#elif I8_DIR_W12
    return __builtin_amdgcn_wmma_i32_16x16x16_iu8_w32_gfx12(true, a, true, b, c, false);
#else
    __builtin_trap();
    return c;
#endif
}
// the weight-row (M) index of accumulator element i (moe_fused_iq.cu's NW_DROW; upstream's dk::wmma_row_of)
__host__ __device__ constexpr int i8_row_of(int i, int hi) {
#if I8_DIR_W12
    return 8 * hi + i;
#else
    return 2 * i + hi;
#endif
}

// x [n_groups * 64] fp16 -> the two int8 slices q1 / q2 [n_groups * 64] and the scale of every 64-group, and
// (SUMS) the sum of the activation codes of every 32-value half (sc * (254 sum q1 + sum q2)): the has-min weight
// types' correction c * sum_a.  One warp per 64-group - Strata's k_split_act_i8 (f2fb0fef8), with the FP16 read
// instead of FP32 and the code sums for the minimum correction.
template <bool SUMS>
__global__ void __launch_bounds__(256) k_split_act_i8(const __half* __restrict__ x, size_t n_groups,
                                                      int8_t* __restrict__ q1, int8_t* __restrict__ q2,
                                                      float* __restrict__ sc_out, float* __restrict__ sum_out) {
    const size_t gi = static_cast<size_t>(blockIdx.x) * (blockDim.x >> 5) + (threadIdx.x >> 5);
    if (gi >= n_groups) return;
    const int lane = threadIdx.x & 31;
    const uint32_t hw = *reinterpret_cast<const uint32_t*>(x + gi * 64 + lane * 2);
    const float2 v = __half22float2(*reinterpret_cast<const __half2*>(&hw));
    float am = fmaxf(fabsf(v.x), fabsf(v.y));
#pragma unroll
    for (int off = 16; off >= 1; off >>= 1) am = fmaxf(am, __shfl_xor_sync(0xffffffffu, am, off));
    const float inv = am > 0.0f ? 127.0f / am : 0.0f;
    const float u0 = v.x * inv, u1 = v.y * inv;
    const float r0 = rintf(u0), r1 = rintf(u1);
    const uint32_t h = (static_cast<uint32_t>(static_cast<int>(r0)) & 0xFFu)
                     | ((static_cast<uint32_t>(static_cast<int>(r1)) & 0xFFu) << 8);
    *reinterpret_cast<uint16_t*>(q1 + gi * 64 + lane * 2) = static_cast<uint16_t>(h);
    const float d0 = rintf((u0 - r0) * 254.0f), d1 = rintf((u1 - r1) * 254.0f);
    const uint32_t l = (static_cast<uint32_t>(static_cast<int>(d0)) & 0xFFu)
                     | ((static_cast<uint32_t>(static_cast<int>(d1)) & 0xFFu) << 8);
    *reinterpret_cast<uint16_t*>(q2 + gi * 64 + lane * 2) = static_cast<uint16_t>(l);
    if (lane == 0) sc_out[gi] = am / (127.0f * 254.0f);
    if constexpr (SUMS) {
        int a1 = static_cast<int>(r0) + static_cast<int>(r1);
        int a2 = static_cast<int>(d0) + static_cast<int>(d1);
#pragma unroll
        for (int off = 8; off >= 1; off >>= 1) {   // within each 16-lane half: values 0..31 and 32..63
            a1 += __shfl_xor_sync(0xffffffffu, a1, off, 16);
            a2 += __shfl_xor_sync(0xffffffffu, a2, off, 16);
        }
        if ((lane & 15) == 0)
            sum_out[gi * 2 + (lane >> 4)] = (am / (127.0f * 254.0f)) * static_cast<float>(254 * a1 + a2);
    }
}

// The planar int8 copy of one GGUF tensor, decoded per call (upstream's dir_decode): one thread = one 32-value
// sub-block.  q [rows][K] int8 (the WMMA A operand, natural order), ge [rows][K/32] float2 (g, c): w = g * q + c.
// The decode is moe_fused_iq.cu's load_unit / convert transcribed for these four types - the tree's own verified
// int8 forms:
//   Q8_0 (T 0):  q the block's int8 bytes, g = d, c = 0;
//   Q4_K (T 1) / Q5_K (T 2):  q the 4 / 5-bit codes (0..15 / 0..31), g = d * sc, c = -(dmin * mn);
//   Q5_1 (T 3):  q the 5-bit codes, g = d, c = m.
template <int T>
__global__ void __launch_bounds__(256) k_i8_decq(const uint8_t* __restrict__ W, int rows, int nsub,
                                                 int8_t* __restrict__ q, float2* __restrict__ ge) {
    const size_t gid = static_cast<size_t>(blockIdx.x) * 256 + threadIdx.x;
    if (gid >= static_cast<size_t>(rows) * nsub) return;
    const int sub = static_cast<int>(gid % static_cast<size_t>(nsub));
    const size_t row = gid / static_cast<size_t>(nsub);
    uint32_t o[8];
    float g = 0.0f, c = 0.0f;
    if constexpr (T == 0) {   // Q8_0: a 34-byte block, d + 32 int8
        const uint8_t* b = W + (row * nsub + sub) * 34;
        g = half_at(ld16(b));
#pragma unroll
        for (int k = 0; k < 8; ++k) o[k] = ld32(b + 2 + 4 * k);
    } else if constexpr (T == 1 || T == 2) {   // Q4_K / Q5_K: the 256-value super-block, ib 0..7
        constexpr int BS = T == 1 ? 144 : 176;
        constexpr int QS = T == 1 ? 16 : 48;
        const int ib = sub & 7;
        const uint8_t* bp = W + (row * static_cast<size_t>(nsub >> 3) + (sub >> 3)) * BS;
        const uint8_t* qq = bp + QS + 32 * (ib >> 1);
        uint32_t w[18];
#pragma unroll
        for (int k = 0; k < 8; ++k) w[k] = ld32a(qq + 4 * k);
        w[8] = ld32a(bp);
        const uint8_t* sc = bp + 4;
        w[9] = ib < 4 ? static_cast<uint32_t>(sc[ib]) | (static_cast<uint32_t>(sc[ib + 4]) << 8)
                      : static_cast<uint32_t>(sc[ib + 4]) | (static_cast<uint32_t>(sc[ib - 4]) << 8)
                            | (static_cast<uint32_t>(sc[ib]) << 16);
        w[9] |= static_cast<uint32_t>(ib) << 24;
        if constexpr (T == 2) {
#pragma unroll
            for (int k = 0; k < 8; ++k) w[10 + k] = ld32a(bp + 16 + 4 * k);   // qh
        }
        const int sh = 4 * (ib & 1);
        uint32_t scv, mn;
        if (ib < 4) {
            scv = w[9] & 63;
            mn = (w[9] >> 8) & 63;
        } else {
            scv = (w[9] & 0xF) | (((w[9] >> 8) & 0xC0) >> 2);   // sc[ib + 4] & 15 | (sc[ib - 4] >> 6) << 4
            mn = ((w[9] >> 4) & 0xF) | (((w[9] >> 16) & 0xC0) >> 2);   // sc[ib + 4] >> 4 | (sc[ib] >> 6) << 4
        }
#pragma unroll
        for (int k = 0; k < 8; ++k) {
            o[k] = (w[k] >> sh) & 0x0F0F0F0Fu;
            if constexpr (T == 2) o[k] |= ((w[10 + k] >> ib) & 0x01010101u) << 4;
        }
        g = half_at(w[8]) * static_cast<float>(scv);
        c = -(half_at(w[8] >> 16) * static_cast<float>(mn));
    } else {   // Q5_1: a 24-byte block, d + m + qh + qs[16]
        const uint8_t* b = W + (row * nsub + sub) * 24;
        uint32_t w[8];
#pragma unroll
        for (int k = 0; k < 4; ++k) w[k] = ld32a(b + 8 + 4 * k);
        w[4] = ld32a(b + 4);
        w[5] = ld32a(b);
#pragma unroll
        for (int k = 0; k < 4; ++k) {
            const uint32_t lo = ((w[4] >> (4 * k)) & 0xF) * 0x00204081u, hi = ((w[4] >> (16 + 4 * k)) & 0xF) * 0x00204081u;
            o[k] = (w[k] & 0x0F0F0F0Fu) | ((lo & 0x01010101u) << 4);
            o[4 + k] = ((w[k] >> 4) & 0x0F0F0F0Fu) | ((hi & 0x01010101u) << 4);
        }
        g = half_at(w[5]);
        c = half_at(w[5] >> 16);
    }
    uint4* qo = reinterpret_cast<uint4*>(q + (row * nsub + sub) * 32);
    qo[0] = make_uint4(o[0], o[1], o[2], o[3]);
    qo[1] = make_uint4(o[4], o[5], o[6], o[7]);
    ge[row * nsub + sub] = make_float2(g, c);
}

// one wave = 32 weight rows x NQ * 16 tokens, no LDS and no barrier (upstream's k_i8_dir's shape).  The 64 k of a
// group are walked sub-block by sub-block (the GGUF scale unit): WMMA step (s, m) contracts k 64g + 32s + 16m ..
// + 15, so every step's 16 k sit inside one 32-value scale sub-block.  Split-K over the 256-value units (grid z)
// when the grid is small, as upstream (the host picks z; k_sum_z reduces the partials).
template <int NQ, bool MIN>
__global__ void __launch_bounds__(128) k_i8_dir(const int8_t* __restrict__ qp, const float2* __restrict__ ge,
                                                int rows, int K, int tokens, const int8_t* __restrict__ x1,
                                                const int8_t* __restrict__ x2, const float* __restrict__ xs,
                                                const float* __restrict__ as, float* __restrict__ out,
                                                int out_stride, size_t zstride) {
#if I8_DIR_WMMA
    const int warp = threadIdx.x >> 5, lane = threadIdx.x & 31;
    const int row0 = (blockIdx.x * 4 + warp) * 32;
    if (row0 >= rows) return;   // whole wave
    const int tok0 = blockIdx.y * (NQ * 16);
    const int ntv = min(NQ, (tokens - tok0 + 15) >> 4);
    const int ngr = K >> 6, nsub = K >> 5;
    const int per = ngr / static_cast<int>(gridDim.z);   // this z slice's 64-value groups (z divides ngr: the host's z only grows when K is a 512 multiple)
    const int g0 = static_cast<int>(blockIdx.z) * per, g1 = g0 + per;
    const int l16 = lane & 15, hi = lane >> 4;
    const int8_t* ap[2];
#pragma unroll
    for (int t = 0; t < 2; ++t) {
        const int r = row0 + 16 * t + l16;
        ap[t] = qp + static_cast<size_t>(r < rows ? r : rows - 1) * K;
    }
    const int8_t* b1p[NQ];
    const int8_t* b2p[NQ];
    const float* xsr[NQ];
    const float* asp[NQ];
#pragma unroll
    for (int j = 0; j < NQ; ++j) {
        int tk = tok0 + 16 * j + l16;
        tk = tk < tokens ? tk : tokens - 1;
        b1p[j] = x1 + static_cast<size_t>(tk) * K;
        b2p[j] = x2 + static_cast<size_t>(tk) * K;
        xsr[j] = xs + static_cast<size_t>(tk) * ngr;
        if constexpr (MIN) asp[j] = as + static_cast<size_t>(tk) * nsub;
        else asp[j] = nullptr;
    }
    const float2* epr[2][8];
#pragma unroll
    for (int t = 0; t < 2; ++t)
#pragma unroll
        for (int i = 0; i < 8; ++i) {
            const int r = row0 + 16 * t + i8_row_of(i, hi);
            epr[t][i] = ge + static_cast<size_t>(r < rows ? r : rows - 1) * nsub;
        }
    float tot[2][NQ][8];
#pragma unroll
    for (int t = 0; t < 2; ++t)
#pragma unroll
        for (int j = 0; j < NQ; ++j)
#pragma unroll
            for (int i = 0; i < 8; ++i) tot[t][j][i] = 0.0f;
#pragma unroll 1
    for (int g = g0; g < g1; ++g) {
        // the lane's A fragment of each (sub s, step m): k 64g + 32s + 16m + 8hi .. + 7 (gfx12: a uint2; gfx11:
        // the whole 16, a uint4, every lane - the hi halves repeat, as on gfx11 elsewhere)
        i8frag va[2][4];
#pragma unroll
        for (int t = 0; t < 2; ++t)
#pragma unroll
            for (int sm = 0; sm < 4; ++sm)
                va[t][sm] = i8_ld(ap[t] + static_cast<size_t>(g) * 64 + (sm >> 1) * 32 + (sm & 1) * 16
                                  + (I8_DIR_W12 ? 8 * hi : 0));
        for (int s = 0; s < 2; ++s) {
            i8_i8 cg[2][NQ];
#pragma unroll
            for (int t = 0; t < 2; ++t)
#pragma unroll
                for (int j = 0; j < NQ; ++j) cg[t][j] = i8_i8{0, 0, 0, 0, 0, 0, 0, 0};
#pragma unroll
            for (int j = 0; j < NQ; ++j) {
                if (j < ntv) {   // wave-uniform: 16-token tiles beyond the batch are skipped
                    i8frag vb1[2], vb2[2];
#pragma unroll
                    for (int m = 0; m < 2; ++m) {
                        const size_t off = static_cast<size_t>(g) * 64 + s * 32 + m * 16 + (I8_DIR_W12 ? 8 * hi : 0);
                        vb1[m] = i8_ld(b1p[j] + off);
                        vb2[m] = i8_ld(b2p[j] + off);
                    }
#pragma unroll
                    for (int t = 0; t < 2; ++t) {
                        // x ~ sc * (254 q1 + q2): slice 1's sum into the accumulator x254, then slice 2's
#pragma unroll
                        for (int m = 0; m < 2; ++m) cg[t][j] = i8_wmma(i8_v(va[t][2 * s + m]), i8_v(vb1[m]), cg[t][j]);
                        cg[t][j] = cg[t][j] * 254;
#pragma unroll
                        for (int m = 0; m < 2; ++m) cg[t][j] = i8_wmma(i8_v(va[t][2 * s + m]), i8_v(vb2[m]), cg[t][j]);
                    }
                }
            }
#pragma unroll
            for (int j = 0; j < NQ; ++j) {
                if (j < ntv) {
                    const float is = xsr[j][g];
#pragma unroll
                    for (int t = 0; t < 2; ++t)
#pragma unroll
                        for (int i = 0; i < 8; ++i) {
                            const float2 gc = epr[t][i][2 * g + s];
                            tot[t][j][i] += (gc.x * is) * static_cast<float>(cg[t][j][i]);
                            if constexpr (MIN) tot[t][j][i] += gc.y * asp[j][2 * g + s];
                        }
                }
            }
        }
    }
    out += static_cast<size_t>(blockIdx.z) * zstride;
#pragma unroll
    for (int j = 0; j < NQ; ++j) {
        const int tk = tok0 + 16 * j + l16;
        if (j < ntv && tk < tokens) {
#pragma unroll
            for (int t = 0; t < 2; ++t)
#pragma unroll
                for (int i = 0; i < 8; ++i) {
                    const int r = row0 + 16 * t + i8_row_of(i, hi);
                    if (r < rows) out[static_cast<size_t>(tk) * out_stride + r] = tot[t][j][i];
                }
        }
    }
#else
    (void) qp; (void) ge; (void) rows; (void) K; (void) tokens; (void) x1; (void) x2; (void) xs; (void) as;
    (void) out; (void) out_stride; (void) zstride;
    __builtin_trap();
#endif
}

// the split-K reduce (Strata's k_sum_z, q4_moe.cu): part[z][t][r] -> out[t][r], summed over z in order
__global__ void k_sum_z(const float* __restrict__ part, int nz, size_t zstride, int N, int rows,
                        float* __restrict__ out, int out_stride) {
    const size_t i = static_cast<size_t>(blockIdx.x) * blockDim.x + threadIdx.x;
    if (i >= static_cast<size_t>(N) * rows) return;
    const size_t t = i / rows, r = i - t * rows;
    float a = part[i];
    for (int z = 1; z < nz; ++z) a += part[static_cast<size_t>(z) * zstride + i];
    out[t * out_stride + r] = a;
}

// the per-stream workspaces (the map's pattern is q4lite's DenseWsH; a Gemm's stream is one at a time)
struct Ws {
    int8_t *qp = nullptr, *x1 = nullptr, *x2 = nullptr;
    float2* ge = nullptr;
    float *xs = nullptr, *as = nullptr, *part = nullptr;
    size_t qp_cap = 0, x1_cap = 0, x2_cap = 0, ge_cap = 0, xs_cap = 0, as_cap = 0, part_cap = 0;
};
std::mutex g_mu;
std::map<cudaStream_t, Ws>& ws_map() {
    static std::map<cudaStream_t, Ws> m;
    return m;
}

bool grow(void** p, size_t& cap, size_t need) {
    if (need <= cap) return true;
    cudaFree(*p);
    *p = nullptr;
    cap = 0;
    if (need == 0) return true;
    if (cudaMalloc(p, need) != cudaSuccess) return false;
    cap = need;
    return true;
}

}  // namespace

bool on() {
    static const bool v = [] {
        const char* e = std::getenv("SAGUARO_PF_I8");
        return e != nullptr && e[0] == '1';
    }();
    return v;
}

bool available() {
    static std::atomic<int> cache[64];   // 0 unknown, 1 yes, 2 no (wmma_gemm.cu's per-device cache)
    int dev = 0;
    if (cudaGetDevice(&dev) != cudaSuccess || dev < 0 || dev >= 64) {
        cudaGetLastError();
        return false;
    }
    int c = cache[dev].load(std::memory_order_acquire);
    if (c == 0) {
        cudaDeviceProp prop{};
        const bool ok = cudaGetDeviceProperties(&prop, dev) == cudaSuccess &&
                        (strata::kernels::gfx_arch_is_gfx11_wmma(prop.gcnArchName) ||
                         strata::kernels::gfx_arch_is_gfx12_wmma(prop.gcnArchName));
        c = ok ? 1 : 2;
        cache[dev].store(c, std::memory_order_release);
    }
    return c == 1;
}

bool gemm(const uint16_t* X, int ggml_type, const void* W, float* Y, int64_t T, int64_t N, int64_t K, int64_t ldy,
          void* stream) {
    if (!on() || !available()) return false;
    if (T < 1 || N < 1 || K < 64 || (K & 63) || T > INT32_MAX / 4 || N > INT32_MAX / 4 || K > INT32_MAX / 4)
        return false;
    int wt = -1;   // the decode kernel's selector
    switch (ggml_type) {
        case GGML_TYPE_Q8_0: wt = 0; break;
        case GGML_TYPE_Q4_K: wt = (K % 256 == 0) ? 1 : -1; break;
        case GGML_TYPE_Q5_K: wt = (K % 256 == 0) ? 2 : -1; break;
        case GGML_TYPE_Q5_1: wt = 3; break;
        default: break;
    }
    if (wt < 0) return false;
    const bool min_w = wt >= 1;   // Q4_K / Q5_K / Q5_1: w = g * q + c with a c generally not 0
    if (ldy <= 0) ldy = N;
    cudaStream_t s = static_cast<cudaStream_t>(stream);
    const size_t nqp = static_cast<size_t>(N) * K, nge = static_cast<size_t>(N) * (K >> 5);
    const size_t nact = static_cast<size_t>(T) * K;
    const int nq = T >= 64 ? 4 : T >= 32 ? 2 : 1;
    const int64_t tblocks = (T + nq * 16 - 1) / (nq * 16);
    const int64_t blocks = ((N + 127) / 128) * tblocks;
    const int nsb8 = static_cast<int>(K >> 8);
    int z = 1;
    while (blocks * z < 192 && z < 8 && nsb8 % (z * 2) == 0 && nsb8 / (z * 2) >= 2) z *= 2;
    const size_t npart = z > 1 ? static_cast<size_t>(z) * T * N : 0;
    // the lock spans the grows and the launches: a concurrent call on the same stream must not grow (and free) a
    // buffer this call's kernels are still queued against
    std::lock_guard<std::mutex> lk(g_mu);
    Ws* w = &ws_map()[s];
    // every grow runs (a failed one frees its old buffer), so one refusal cannot leak the rest
    bool ok = grow(reinterpret_cast<void**>(&w->qp), w->qp_cap, nqp);
    ok = grow(reinterpret_cast<void**>(&w->ge), w->ge_cap, nge * sizeof(float2)) && ok;
    ok = grow(reinterpret_cast<void**>(&w->x1), w->x1_cap, nact) && ok;
    ok = grow(reinterpret_cast<void**>(&w->x2), w->x2_cap, nact) && ok;
    ok = grow(reinterpret_cast<void**>(&w->xs), w->xs_cap, (nact / 64) * sizeof(float)) && ok;
    ok = grow(reinterpret_cast<void**>(&w->as), w->as_cap, min_w ? (nact / 32) * sizeof(float) : 0) && ok;
    ok = grow(reinterpret_cast<void**>(&w->part), w->part_cap, npart * sizeof(float)) && ok;
    if (!ok) return false;
    // the weights: the planar int8 copy, decoded per call
    const uint8_t* Wb = static_cast<const uint8_t*>(W);
    const unsigned dgrid = static_cast<unsigned>((static_cast<size_t>(N) * (K >> 5) + 255) / 256);
    const int nsub = static_cast<int>(K >> 5);
    switch (wt) {
        case 0: k_i8_decq<0><<<dgrid, 256, 0, s>>>(Wb, static_cast<int>(N), nsub, w->qp, w->ge); break;
        case 1: k_i8_decq<1><<<dgrid, 256, 0, s>>>(Wb, static_cast<int>(N), nsub, w->qp, w->ge); break;
        case 2: k_i8_decq<2><<<dgrid, 256, 0, s>>>(Wb, static_cast<int>(N), nsub, w->qp, w->ge); break;
        default: k_i8_decq<3><<<dgrid, 256, 0, s>>>(Wb, static_cast<int>(N), nsub, w->qp, w->ge); break;
    }
    // the activations: the two int8 slices + the 64-group scale (+ the 32-half code sums for the has-min types)
    const size_t n_groups = static_cast<size_t>(T) * (K >> 6);
    const unsigned qgrid = static_cast<unsigned>((n_groups + 7) / 8);
    const __half* Xh = reinterpret_cast<const __half*>(X);
    if (min_w) k_split_act_i8<true><<<qgrid, 256, 0, s>>>(Xh, n_groups, w->x1, w->x2, w->xs, w->as);
    else k_split_act_i8<false><<<qgrid, 256, 0, s>>>(Xh, n_groups, w->x1, w->x2, w->xs, nullptr);
    // the product (split-K over the 256-value units when the grid is small; beta 0 - the caller gates it)
    float* dst = Y;
    int stride = static_cast<int>(ldy);
    size_t zstride = 0;
    if (z > 1) {
        dst = w->part;
        stride = static_cast<int>(N);
        zstride = static_cast<size_t>(T) * N;
    }
    const dim3 grid(static_cast<unsigned>((N + 127) / 128), static_cast<unsigned>(tblocks), static_cast<unsigned>(z));
    if (nq == 4) {
        if (min_w) k_i8_dir<4, true><<<grid, 128, 0, s>>>(w->qp, w->ge, static_cast<int>(N), static_cast<int>(K),
                                                          static_cast<int>(T), w->x1, w->x2, w->xs, w->as, dst, stride, zstride);
        else k_i8_dir<4, false><<<grid, 128, 0, s>>>(w->qp, w->ge, static_cast<int>(N), static_cast<int>(K),
                                                     static_cast<int>(T), w->x1, w->x2, w->xs, w->as, dst, stride, zstride);
    } else if (nq == 2) {
        if (min_w) k_i8_dir<2, true><<<grid, 128, 0, s>>>(w->qp, w->ge, static_cast<int>(N), static_cast<int>(K),
                                                          static_cast<int>(T), w->x1, w->x2, w->xs, w->as, dst, stride, zstride);
        else k_i8_dir<2, false><<<grid, 128, 0, s>>>(w->qp, w->ge, static_cast<int>(N), static_cast<int>(K),
                                                     static_cast<int>(T), w->x1, w->x2, w->xs, w->as, dst, stride, zstride);
    } else {
        if (min_w) k_i8_dir<1, true><<<grid, 128, 0, s>>>(w->qp, w->ge, static_cast<int>(N), static_cast<int>(K),
                                                          static_cast<int>(T), w->x1, w->x2, w->xs, w->as, dst, stride, zstride);
        else k_i8_dir<1, false><<<grid, 128, 0, s>>>(w->qp, w->ge, static_cast<int>(N), static_cast<int>(K),
                                                     static_cast<int>(T), w->x1, w->x2, w->xs, w->as, dst, stride, zstride);
    }
    if (z > 1)
        k_sum_z<<<static_cast<unsigned>((static_cast<size_t>(T) * N + 255) / 256), 256, 0, s>>>(
            w->part, z, zstride, static_cast<int>(T), static_cast<int>(N), Y, static_cast<int>(ldy));
    const cudaError_t le = cudaGetLastError();
    if (le != cudaSuccess) {
        cudaGetLastError();   // clear: a launch refusal leaves Y for the caller's own path (beta 0 rewrites it)
        return false;
    }
    static bool said = false;
    if (!said) {
        said = true;
        std::fprintf(stderr, "prefill gemm: int8 register-direct trunk on (SAGUARO_PF_I8=1)\n");
    }
    return true;
}

}  // namespace strata::prefill::i8_dir