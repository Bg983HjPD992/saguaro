// src/ds4/ds4_sm75_mma.hpp - the INT8 tensor-core (mma.sync m8n8k16 s8.s8.s32) expert-decode arithmetic for
// DeepSeek's GGUF low-bit routed experts on sm_75+ (SAGUARO_DS4_EXPERT_MMA), host and device, shared verbatim by the
// CUDA kernel (ds4_iq.cu) and the CPU reference test (tests/ds4_sm75_mma_test.cpp).
//
// WHY.  A decode/verify window routes 8-16 rows per expert group; there the staged dp4a kernels start to bind, and a
// Turing card's INT8 tensor core (~130 TOPS vs dp4a's ~32) has the headroom and the joules (T4, 70 W cap) to spend it.
// The path keeps the weights in their GGUF blocks and the activations q8 (ds4_gguf.cu's q8_quant_block: int8
// q = round(v / sc), sc = max|x| / 127 per 32 values, F32 d - no min, no zero-point), feeds the tensor core the
// 4-code fragments its lane layout wants, and accumulates every 32-value chunk in exact int32 - the float scale step
// then folds the block's fp16 scales the way sub_dot (ds4_iq.cu) does, one type at a time.  Groups below
// SAGUARO_DS4_EXPERT_MMA_MIN entries stay on the staged dp4a kernels (memory-bound there; an m8n8k16 tile wastes 7 of
// its 8 rows), and the switch is opt-in because the float step is NOT bitwise the old one's (below).
//
// THE TILING.  A block owns a run of output rows of one expert group; a warp owns 8 of them (one n8 tile); a wave
// stages 8 entries' q8 activations and walks the row's 32-value chunks, each chunk two m8n8k16 steps (k 0-15, 16-31)
// per (entry tile, row tile).  The mma's lane layout (the PTX ISA's): A = 8 entries x 16 k, a lane holds entry
// lane/4's codes 4*(lane%4)..+3; B = 16 k x 8 rows, a lane holds row lane/4's codes 4*(lane%4)..+3; D: a lane holds
// entry lane/4's rows 2*(lane%4) and 2*(lane%4)+1.  An entry's activation sum sa (the min term's multiplier) is the
// lane's 4 codes plus its quad's, __shfl_xor_sync 1 then 2.
//
// EXACTNESS.  The integer side is exact everywhere and order-free: int8 x int8 products and their 32-value sums fit
// int32 with room (worst |product| 127*127 = 16129, a 16-value half's sum <= 258064, both < 2^24, so every (float)
// conversion below is exact too), and the tensor core's int32 accumulation of the two k halves is the same integer any
// order gives.  The FLOAT side is not the old path's, and that is the switch's whole cost - say exactly where it
// differs, against the canonical row dot (sub_dot's per-32-value-chunk expression, the lane-strided call loop over
// the row's sub-blocks plus lanes_sum's xor butterfly that every staged kernel reproduces bit for bit):
//   * canonical: per 32-value chunk, lo / hi the exact int32 dots of the codes' two 16-value halves, then
//     v = fmul_no_fma(d, (float)(s0 * lo + s1 * hi)), and for a type with a minimum
//     v = fsub_no_fma(v, fadd_no_fma(fmul_no_fma(m0, (float)sl), fmul_no_fma(m1, (float)sh))); the chunk's v is
//     fma_no_contract'd into the row's accumulator, and lanes_sum's butterfly sums the lanes.
//   * here: the same per-chunk v (the step_* functions below are sub_dot's expression tree, the same explicit
//     roundings), but the two k halves' dots arrive from the tensor core's int32 accumulators and the cross-chunk
//     accumulation is per-lane sequential over the row's chunks instead of lane-strided-then-butterfly.  So: same
//     exact integers, same per-chunk float expression, regrouped cross-chunk accumulation - the class
//     SAGUARO_MMQ_DP4A (docs/SETTINGS.md): OPT-IN, never a bitwise claim.  What IS pinned: the expressions and their
//     order, shared verbatim by the kernel and the CPU test here - the value-to-code orders are ds4_iq.cu's decode()
//     (itself pinned against ggml's dequantize_row_* by tests/ds4_iq_host_test.cpp), the fragment words are this
//     header's frag_* builders (the kernel feeds the mma exactly these), and the float steps are the step_* functions
//     below (the test builds with -ffp-contract=off, the device's fmul/fadd/fsub are the __f*_rn forms - no
//     mul+add contracts into a different chain on either side).
//
// The block layouts are ggml-common.h's, as ds4_iq.cu's decode() documents them (IQ2_XXS {d, qs[8], qh[8]} 66 B,
// IQ2_XS {d, qs[8], qh[8], sc[8]} 74 B, IQ2_S {d, qs[32], qh[32], sc[8]} 82 B, IQ3_XXS {d, qs[8], qh[8], aux[8]}
// 98 B, Q2_K {scales[16], qs[64], dm} 84 B, IQ1_S {d, qs[32], qh[8]} 50 B); the 66 / 74 / 82 / 98 / 50 strides are
// not 4-byte aligned, so every weight word here is a byte-built ld2 / ld4 (ds4_iq.cu's) - host and device read the
// same bytes without an alignment assumption.  No CUDA names escape the device branches, so the CPU test includes
// this header directly.
#pragma once

#include <cstdint>
#include <cstring>
#if defined(__CUDACC__) && !defined(__HIPCC__)
#include <cuda_fp16.h>   // (the CUDA device pass's __half2float; HIP's device pass takes the bit form below)
#endif

#if defined(__CUDACC__) || defined(__HIPCC__)
#define DS4_MMA_HD __host__ __device__ __forceinline__
#else
#define DS4_MMA_HD inline
#endif
// The device pass of a CUDA / HIP compile (nvcc's host pass defines __CUDACC__ without __CUDA_ARCH__; HIP's device
// pass defines __HIP_DEVICE_COMPILE__).  The intrinsics below (the __f*_rn forms, __half2float, __popc) exist only
// there; the other passes - nvcc's host, a plain C++ compiler (the CPU test) - take the portable forms, which are the
// same values (the test builds with -ffp-contract=off so neither side contracts).
#if (defined(__CUDACC__) && defined(__CUDA_ARCH__)) || (defined(__HIPCC__) && defined(__HIP_DEVICE_COMPILE__))
#define DS4_MMA_DEVICE_PASS 1
#else
#define DS4_MMA_DEVICE_PASS 0
#endif

namespace maya::ds4::gguf::iq::sm75mma {

/// The six expert types this path tiles, by their ds4_iq.cuh ids.
constexpr int kQ2_K = 10, kIQ2_XXS = 16, kIQ2_XS = 17, kIQ3_XXS = 18, kIQ1_S = 19, kIQ2_S = 22;

/// Bytes in one weight block (ds4_iq.cu's Ty<T>::B; the .cu static_asserts each against `sizeof(block_*)`).
DS4_MMA_HD constexpr int block_bytes(int ty) {
    switch (ty) {
        case kIQ2_XXS: return 66;
        case kIQ2_XS:  return 74;
        case kIQ2_S:   return 82;
        case kIQ3_XXS: return 98;
        case kQ2_K:    return 84;
        case kIQ1_S:   return 50;
        default:       return 0;
    }
}

/// The grid table's word count (ds4_iq.cu's Ty<T>::TAB; 0: the type has no grid table).
DS4_MMA_HD constexpr int tab_words(int ty) {
    switch (ty) {
        case kIQ2_XXS: return 512;
        case kIQ2_XS:  return 1024;
        case kIQ2_S:   return 2048;
        case kIQ3_XXS: return 256;
        case kQ2_K:    return 0;
        case kIQ1_S:   return 2048;
        default:       return 0;
    }
}

/// Whether the type's weight carries a minimum (ds4_iq.cu's Ty<T>::MIN; only Q2_K).
DS4_MMA_HD constexpr bool has_min(int ty) { return ty == kQ2_K; }

// ---- the helpers, host and device (ds4_iq.cu's, the same bytes the same way)

DS4_MMA_HD uint32_t ld2(const uint8_t* p) {   // 4 bytes from a 2-byte aligned address
    const uint16_t* q = (const uint16_t*) p;
    return (uint32_t) q[0] | ((uint32_t) q[1] << 16);
}
DS4_MMA_HD uint32_t ld4(const uint8_t* p) { return *(const uint32_t*) p; }

DS4_MMA_HD uint32_t popc(uint32_t v) {
#if DS4_MMA_DEVICE_PASS
    return __popc(v);
#else
    return (uint32_t) __builtin_popcount(v);
#endif
}

/// fp16 -> fp32.  On the device __half2float; on the host the same value by bit (a normal: exp + 112, man << 13; a
/// subnormal: man * 2^-24, exact - man < 2^10 so the product has <= 10 significant bits).
DS4_MMA_HD float h2f16(uint16_t h) {
#if DS4_MMA_DEVICE_PASS && defined(__CUDACC__) && !defined(__HIPCC__)
    return __half2float(__ushort_as_half(h));
#else
    const uint32_t sign = (uint32_t) (h & 0x8000) << 16;
    const uint32_t exp = (h >> 10) & 0x1F;
    const uint32_t man = h & 0x3FF;
    uint32_t out;
    if (exp == 0) {
        if (man == 0) {
            out = sign;
        } else {
            const float r = (float) man * 0x1p-24f;
            uint32_t rb;
            std::memcpy(&rb, &r, 4);
            out = sign | (rb & 0x7FFFFFFFu);
        }
    } else if (exp == 31) {
        out = sign | 0x7F800000u | (man << 13);
    } else {
        out = sign | ((exp + 112) << 23) | (man << 13);
    }
    float r;
    std::memcpy(&r, &out, 4);
    return r;
#endif
}
DS4_MMA_HD float h2f(const uint8_t* p) { return h2f16(*(const uint16_t*) p); }

/// 7 sign bits (bits 0..6 of v) -> the 8 signs, bit 7 their parity (ggml's ksigns_iq2xs; ds4_iq.cu's ksigns8).
DS4_MMA_HD uint32_t ksigns8(uint32_t v) {
    v &= 127u;
    return v | ((popc(v) & 1u) << 7);
}
/// 4 grid bytes with the signs of bits 0..3 of b applied (bit i: byte i negative) - ds4_iq.cu's sgn4.
DS4_MMA_HD int sgn4(uint32_t g, uint32_t b) {
    const uint32_t lo = (((b & 15u) * 0x10204080u) & 0x80808080u) >> 7;
    return (int) ((g ^ (lo * 255u)) + lo);
}
/// The four signed codes of one fragment word summed (a lane's share of its entry's activation sum; the quad's
/// __shfl_xor_sync 1 then 2 completes it).
DS4_MMA_HD int sum4(int w) {
    return (int) (int8_t) (w & 0xFFu) + (int) (int8_t) ((w >> 8) & 0xFFu) +
           (int) (int8_t) ((w >> 16) & 0xFFu) + (int) (int8_t) ((w >> 24) & 0xFFu);
}

/// IQ1's codes (ds4_iq1_codes.hpp): a grid entry's 8 values as nibbles n = g + 1 (g in {-1, 0, 1}), the delta's
/// sign as the code 8 g +- 1.
DS4_MMA_HD uint32_t iq1_bias(uint32_t neg) { return neg ? 0x77777777u : 0x79797979u; }
DS4_MMA_HD int iq1c(uint32_t n8, uint32_t bias) { return (int) (((n8 & 0x78787878u) + bias) ^ 0x80808080u); }

/// The explicit-rounding float ops (ds4_iq.cu's fmul_no_fma / fadd_no_fma / fsub_no_fma; the device's __f*_rn
/// forms, the host's plain ops - the test builds with -ffp-contract=off so neither contracts).
DS4_MMA_HD float fmul_no_fma(float a, float b) {
#if DS4_MMA_DEVICE_PASS
    return __fmul_rn(a, b);
#else
    return a * b;
#endif
}
DS4_MMA_HD float fadd_no_fma(float a, float b) {
#if DS4_MMA_DEVICE_PASS
    return __fadd_rn(a, b);
#else
    return a + b;
#endif
}
DS4_MMA_HD float fsub_no_fma(float a, float b) {
#if DS4_MMA_DEVICE_PASS
    return __fsub_rn(a, b);
#else
    return a - b;
#endif
}

// ---- the weight codes, per value: the reference the fragment builders below must equal (the CPU test pins both,
// against ggml's dequantize_row_* and against the builders' words).  Value v (0..255) of the block; the orders are
// ds4_iq.cu's decode()'s (itself pinned against ggml's dequantize_row_* by tests/ds4_iq_host_test.cpp).
DS4_MMA_HD int code_at(int ty, const uint8_t* blk, const uint32_t* tab, int v) {
    const int ib = v / 32, pos = v % 32, l = pos / 8, sub = pos % 8;
    if (ty == kIQ2_XXS) {
        const uint8_t* q = blk + 2 + 8 * ib;
        const uint32_t a0 = ld2(q), a1 = ld2(q + 4);
        const uint32_t gi = (a0 >> (8 * l)) & 255u;
        const uint32_t sg = ksigns8(a1 >> (7 * l));
        const uint32_t packed = (uint32_t) (sub < 4 ? sgn4(tab[2 * gi], sg) : sgn4(tab[2 * gi + 1], sg >> 4));
        return (int) (int8_t) ((packed >> (8 * (sub % 4))) & 0xFFu);
    }
    if (ty == kIQ2_XS) {
        const uint8_t* q = blk + 2 + 8 * ib;
        const uint32_t vv = *(const uint16_t*) (q + 2 * l);
        const uint32_t gi = vv & 511u;
        const uint32_t sg = ksigns8(vv >> 9);
        const uint32_t packed = (uint32_t) (sub < 4 ? sgn4(tab[2 * gi], sg) : sgn4(tab[2 * gi + 1], sg >> 4));
        return (int) (int8_t) ((packed >> (8 * (sub % 4))) & 0xFFu);
    }
    if (ty == kIQ2_S) {
        const uint8_t* qs = blk + 2;
        const uint32_t i4 = ld2(qs + 4 * ib), sg4 = ld2(qs + 32 + 4 * ib), h = blk[66 + ib];
        const uint32_t gi = ((i4 >> (8 * l)) & 255u) | ((h << (8 - 2 * l)) & 0x300u);
        const uint32_t sg = sg4 >> (8 * l);
        const uint32_t packed = (uint32_t) (sub < 4 ? sgn4(tab[2 * gi], sg) : sgn4(tab[2 * gi + 1], sg >> 4));
        return (int) (int8_t) ((packed >> (8 * (sub % 4))) & 0xFFu);
    }
    if (ty == kIQ3_XXS) {
        const uint8_t* qs = blk + 2;
        const uint32_t w0 = ld2(qs + 8 * ib), w1 = ld2(qs + 8 * ib + 4), aux = ld2(qs + 64 + 4 * ib);
        const uint32_t w = l < 2 ? w0 : w1, sh = 16 * (l & 1);
        const uint32_t sg = ksigns8(aux >> (7 * l));
        const uint32_t gi = (uint32_t) (sub < 4 ? ((w >> sh) & 255u) : ((w >> (sh + 8)) & 255u));
        const uint32_t packed = (uint32_t) sgn4(tab[gi], (uint32_t) (sub < 4 ? sg : (sg >> 4)));
        return (int) (int8_t) ((packed >> (8 * (sub % 4))) & 0xFFu);
    }
    if (ty == kQ2_K) {
        const int n = ib >> 2, j = ib & 3;
        const uint8_t* qs = blk + 16 + 32 * n;
        const uint32_t q = (ld4(qs + 4 * (pos / 4)) >> (2 * j)) & 0x03030303u;
        return (int) (int8_t) ((q >> (8 * (pos % 4))) & 0xFFu);
    }
    // kIQ1_S
    const uint32_t q4 = ld2(blk + 2 + 4 * ib);
    const uint32_t h = *(const uint16_t*) (blk + 34 + 2 * ib);
    const uint32_t bias = iq1_bias(h & 0x8000u);
    const uint32_t gi = ((q4 >> (8 * l)) & 255u) | (((h >> (3 * l)) & 7u) << 8);
    const uint32_t g = tab[gi];
    const uint32_t packed = (uint32_t) (sub < 4 ? iq1c(g << 3, bias) : iq1c(g >> 1, bias));
    return (int) (int8_t) ((packed >> (8 * (sub % 4))) & 0xFFu);
}

// ---- the fragment words: the 4 codes (values u0..u0+3 of the 32-value sub-block ib, u0 a multiple of 4) one mma
// lane feeds, as one .b32.  Each replicates decode()'s extraction for those four values; the CPU test pins every
// builder against code_at's four words.  ib: the sub-block's index in the 256-value block (0..7); u0: 0..28.
DS4_MMA_HD uint32_t frag_iq2xxs(const uint8_t* blk, const uint32_t* tab, int ib, int u0) {
    const uint8_t* q = blk + 2 + 8 * ib;
    const uint32_t a0 = ld2(q), a1 = ld2(q + 4);
    const int l = u0 / 8, half = (u0 / 4) & 1;
    const uint32_t gi = (a0 >> (8 * l)) & 255u;
    const uint32_t sg = ksigns8(a1 >> (7 * l));
    return half ? (uint32_t) sgn4(tab[2 * gi + 1], sg >> 4) : (uint32_t) sgn4(tab[2 * gi], sg);
}
DS4_MMA_HD uint32_t frag_iq2xs(const uint8_t* blk, const uint32_t* tab, int ib, int u0) {
    const uint8_t* q = blk + 2 + 8 * ib;
    const int l = u0 / 8, half = (u0 / 4) & 1;
    const uint32_t vv = *(const uint16_t*) (q + 2 * l);
    const uint32_t gi = vv & 511u;
    const uint32_t sg = ksigns8(vv >> 9);
    return half ? (uint32_t) sgn4(tab[2 * gi + 1], sg >> 4) : (uint32_t) sgn4(tab[2 * gi], sg);
}
DS4_MMA_HD uint32_t frag_iq2s(const uint8_t* blk, const uint32_t* tab, int ib, int u0) {
    const uint8_t* qs = blk + 2;
    const uint32_t i4 = ld2(qs + 4 * ib), sg4 = ld2(qs + 32 + 4 * ib), h = blk[66 + ib];
    const int l = u0 / 8, half = (u0 / 4) & 1;
    const uint32_t gi = ((i4 >> (8 * l)) & 255u) | ((h << (8 - 2 * l)) & 0x300u);
    const uint32_t sg = sg4 >> (8 * l);
    return half ? (uint32_t) sgn4(tab[2 * gi + 1], sg >> 4) : (uint32_t) sgn4(tab[2 * gi], sg);
}
DS4_MMA_HD uint32_t frag_iq3xxs(const uint8_t* blk, const uint32_t* tab, int ib, int u0) {
    const uint8_t* qs = blk + 2;
    const uint32_t w0 = ld2(qs + 8 * ib), w1 = ld2(qs + 8 * ib + 4), aux = ld2(qs + 64 + 4 * ib);
    const int l = u0 / 8, half = (u0 / 4) & 1;
    const uint32_t w = l < 2 ? w0 : w1, sh = 16 * (l & 1);
    const uint32_t sg = ksigns8(aux >> (7 * l));
    const uint32_t gi = half ? ((w >> (sh + 8)) & 255u) : ((w >> sh) & 255u);
    return (uint32_t) sgn4(tab[gi], half ? (sg >> 4) : sg);
}
DS4_MMA_HD uint32_t frag_q2k(const uint8_t* blk, int ib, int u0) {
    const int n = ib >> 2, j = ib & 3;
    const uint8_t* qs = blk + 16 + 32 * n;
    return (ld4(qs + 4 * (u0 / 4)) >> (2 * j)) & 0x03030303u;
}
DS4_MMA_HD uint32_t frag_iq1s(const uint8_t* blk, const uint32_t* tab, int ib, int u0) {
    const uint32_t q4 = ld2(blk + 2 + 4 * ib);
    const uint32_t h = *(const uint16_t*) (blk + 34 + 2 * ib);
    const uint32_t bias = iq1_bias(h & 0x8000u);
    const int l = u0 / 8, half = (u0 / 4) & 1;
    const uint32_t gi = ((q4 >> (8 * l)) & 255u) | (((h >> (3 * l)) & 7u) << 8);
    const uint32_t g = tab[gi];
    return half ? (uint32_t) iq1c(g >> 1, bias) : (uint32_t) iq1c(g << 3, bias);
}

/// The fragment word for `ty` (the kernel feeds the mma exactly this; Q2_K has no grid table).
DS4_MMA_HD uint32_t frag(int ty, const uint8_t* blk, const uint32_t* tab, int ib, int u0) {
    switch (ty) {
        case kIQ2_XXS: return frag_iq2xxs(blk, tab, ib, u0);
        case kIQ2_XS:  return frag_iq2xs(blk, tab, ib, u0);
        case kIQ2_S:   return frag_iq2s(blk, tab, ib, u0);
        case kIQ3_XXS: return frag_iq3xxs(blk, tab, ib, u0);
        case kQ2_K:    return frag_q2k(blk, ib, u0);
        default:       return frag_iq1s(blk, tab, ib, u0);
    }
}

// ---- the scales: a 32-value sub-block's s0 / s1 (the two 16-value halves' integer scales), d (the block's fp16
// scale), m0 / m1 (a type with a minimum's per-half minima).  decode()'s, the same bytes the same way.
struct Sc {
    int s0, s1;
    float d, m0, m1;
};
DS4_MMA_HD void scales(int ty, const uint8_t* blk, int ib, Sc& s) {
    s.m0 = s.m1 = 0.0f;
    if (ty == kIQ2_XXS) {
        const uint32_t a1 = ld2(blk + 2 + 8 * ib + 4);
        s.s0 = s.s1 = 2 * (int) (a1 >> 28) + 1;
        s.d = h2f(blk) * 0.125f;
    } else if (ty == kIQ2_XS) {
        const uint32_t sc = blk[66 + ib];
        s.s0 = 2 * (int) (sc & 15) + 1;
        s.s1 = 2 * (int) (sc >> 4) + 1;
        s.d = h2f(blk) * 0.125f;
    } else if (ty == kIQ2_S) {
        const uint32_t sc = blk[74 + ib];
        s.s0 = 2 * (int) (sc & 15) + 1;
        s.s1 = 2 * (int) (sc >> 4) + 1;
        s.d = h2f(blk) * 0.125f;
    } else if (ty == kIQ3_XXS) {
        const uint32_t aux = ld2(blk + 2 + 64 + 4 * ib);
        s.s0 = s.s1 = 2 * (int) (aux >> 28) + 1;
        s.d = h2f(blk) * 0.25f;
    } else if (ty == kQ2_K) {
        const int n = ib >> 2, j = ib & 3;
        const int c0 = blk[8 * n + 2 * j], c1 = blk[8 * n + 2 * j + 1];
        const float dmin = h2f(blk + 82);
        s.s0 = c0 & 15;
        s.s1 = c1 & 15;
        s.d = h2f(blk + 80);
        s.m0 = dmin * (float) (c0 >> 4);
        s.m1 = dmin * (float) (c1 >> 4);
    } else {   // kIQ1_S
        const uint32_t h = *(const uint16_t*) (blk + 34 + 2 * ib);
        s.s0 = s.s1 = 2 * (int) ((h >> 12) & 7u) + 1;
        s.d = h2f16((uint16_t) *(const uint16_t*) blk) * 0.125f;
    }
}

// ---- the float scale steps: the kernel's and the test's shared expressions (the header comment's EXACTNESS).
// sub_dot's expression tree, the same explicit roundings: lo / hi the two 16-value halves' exact int32 dots of the
// codes against the activations, sl / sh the activations' sums (a type with a minimum's min term's multipliers).
DS4_MMA_HD float step(int ty, const Sc& s, int lo, int hi, int sl, int sh) {
    float v = fmul_no_fma(s.d, (float) (s.s0 * lo + s.s1 * hi));
    if (has_min(ty)) v = fsub_no_fma(v, fadd_no_fma(fmul_no_fma(s.m0, (float) sl), fmul_no_fma(s.m1, (float) sh)));
    return v;
}

}  // namespace maya::ds4::gguf::iq::sm75mma