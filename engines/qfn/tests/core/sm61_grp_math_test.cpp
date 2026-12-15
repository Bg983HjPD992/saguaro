// tests/core/sm61_grp_math_test.cpp - SAGUARO_SM61_EXPERT_GRP's grouped dp4a kernel math
// (src/kernels/cuda/sm61_expert_grp.cuh, sm61_grp_kernel) against the per-entry kernel math it replaces
// (iq_kernels.cu: native_gu_kernel / native_down_kernel -> row_dot -> Fmt<T>::dot = vec_dot_q4_K_q8_1 /
// vec_dot_q5_K_q8_1 / vec_dot_q6_K_q8_1 / vec_dot_q8_0_q8_1), run side by side on the CPU on the same real-shaped
// inputs: Qwen4's expert shape (n_embd 2048, n_ff 512), Q4_K / Q5_K / Q6_K / Q8_0, gate/up rows and down rows.
// A third number per type is an exact float64 reference: the weights dequantized by the layout the vec_dot
// extraction implies (the nibble / scale / min / qh pairings below), the activations the q8_1 quantizer stores
// (the kernel's own q8_1_store arithmetic), the dot in double.  No GPU, no model.
//
// Why: the P40 KL comparison (ref/kl-compare.txt: base vs GRP mean KL 0.0515, top-1 94.63 %) is far larger than
// a pure FP32 re-ordering of the same terms should give (~1e-6, ~99.9 % top-1), and the GPU parity test's bound
// (relative L1 3e-2, sm61_expert_grp_parity.cpp) is too loose to localise WHICH type's math differs.  Both
// kernels' per-row math is transcribed here line for line (the anchors name the source), so a type whose
// grp-vs-default error stands out above the re-ordering noise is where the two paths compute differently.
//
// The transcriptions keep the device code's float32 operation order (the 32-lane row_dot and the W-lane GRP
// reduction are simulated with the same xor trees), so the noise floor is the re-ordering itself, not a
// transcription choice; compile with -ffp-contract=off so the host's FMA does not move that floor.
//
//     g++ -std=c++17 -O2 -ffp-contract=off -I include -I third_party/ggml
//         tests/core/sm61_grp_math_test.cpp -o sm61_grp_math_test && ./sm61_grp_math_test
//
// Exit 0 when every type's grp-vs-default and both kernels'-vs-exact relative L1 are inside the bounds below,
// 1 otherwise.  The bounds: re-ordering noise on 2048 / 512-term float32 dots is ~1e-6..1e-5 relative L1; a
// wrong pairing or a skipped term is O(0.1..1).  3e-3 sits three orders above the noise and four below a bug.

#define GGML_COMMON_DECL_CPP
#include "ggml-common.h"   // the block structs, the QR*/QI* constants: the kernel's own headers

#include "strata/kernels/f16_bits.hpp"   // f16_from_f32 / f32_from_f16: host copies of the kernel's conversions

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <vector>

using strata::kernels::f16_from_f32;
using strata::kernels::f32_from_f16;

namespace {

int g_fail = 0;

// ---------------------------------------------------------------- the device intrinsics, on the host
// __dp4a / strata_dp4a (dp4a.hpp): the operands as SIGNED bytes, accumulated in int32.
int dp4a(int a, int b, int c) {
    int r = c;
    for (int j = 0; j < 4; ++j)
        r += (int) (int8_t) ((uint32_t) a >> (8 * j)) * (int) (int8_t) ((uint32_t) b >> (8 * j));
    return r;
}
// __vsubss4 (iq_kernels.cu's Q6_K): per signed byte, subtract with saturation to [-128, 127].
int vsubss4(int a, int b) {
    uint32_t r = 0;
    for (int j = 0; j < 4; ++j) {
        int x = (int) (int8_t) ((uint32_t) a >> (8 * j)) - (int) (int8_t) ((uint32_t) b >> (8 * j));
        x = x < -128 ? -128 : (x > 127 ? 127 : x);
        r |= (uint32_t) (uint8_t) x << (8 * j);
    }
    return (int) r;
}
// __low2float(x->ds) / __half2float: the stored fp16 as f32 (little-endian: the low half is the first).
float h2f(uint32_t ds) { return f32_from_f16((uint16_t) (ds & 0xFFFFu)); }
float h2f(uint16_t h) { return f32_from_f16(h); }
// ggml-common.h's C++ declarations name the leading {d, s} / {d, dmin} union `data`; the CUDA declarations the
// kernel source is written under leave it anonymous, so the kernel writes bq->ds / b->dm.  The pair is the
// block's first 4 bytes under either (the .cuh's static_asserts pin offsetof(qs) == 4 and the block sizes);
// these read it as the kernel names it.
uint32_t ds32(const void* blk) {
    uint32_t v;
    std::memcpy(&v, blk, 4);
    return v;
}
// __half22float2(x->dm): {low, high}.
void h22f2(uint32_t ds, float& lo, float& hi) {
    lo = f32_from_f16((uint16_t) (ds & 0xFFFFu));
    hi = f32_from_f16((uint16_t) (ds >> 16));
}
// get_int_b2 / get_int_b4 (iq_kernels.cu:50-54): the 4 bytes at word index i, as the device reads them.
int get_int_b2(const void* x, int i) {
    int v;
    std::memcpy(&v, (const uint8_t*) x + 4 * i, 4);
    return v;
}
int get_int_b4(const void* x, int i) { return get_int_b2(x, i); }

// k_scale_min (iq_kernels.cu:394-405), verbatim: the 6-bit scales and mins of the 32-value group pair.
void k_scale_min(const uint8_t* scales8, int bq8_offset, uint16_t aux[2]) {
    const uint16_t* scales = (const uint16_t*) scales8;
    const int j = bq8_offset / 2;
    const int jm = j & 1;
    const uint32_t s0 = scales[jm + 0];
    const uint32_t s2 = scales[jm + 2];
    const uint32_t s4 = scales[jm + 4];
    const uint32_t hi = (uint32_t) -(int32_t) (j >= 2);
    aux[0] = (uint16_t) (((s0 & 0x3f3f) & ~hi) | ((((s4 >> 0) & 0x0f0f) | ((s0 & 0xc0c0) >> 2)) & hi));
    aux[1] = (uint16_t) (((s2 & 0x3f3f) & ~hi) | ((((s4 >> 4) & 0x0f0f) | ((s2 & 0xc0c0) >> 2)) & hi));
}

// ---------------------------------------------------------------- the constants (ggml-common.h + iq_kernels.cu:348)
constexpr int QR4_K = 2, QR5_K = 2, QR6_K = 2, QR8_0 = 1;
constexpr int QI8_1 = QK8_1 / (4 * 1);            // 8
constexpr int QI4_K = QK_K / (4 * QR4_K);         // 32
constexpr int QI5_K = QK_K / (4 * QR5_K);         // 32
constexpr int QI6_K = QK_K / (4 * QR6_K);         // 32
constexpr int QI8_0 = QK8_0 / (4 * QR8_0);        // 8
constexpr int VDR_Q4_K = 2, VDR_Q5_K = 2, VDR_Q6_K = 1, VDR_Q8_0 = 2;
// Fmt<T> (iq_kernels.cu:769-783): qk = values per block, ipb = dot calls per block, step = the iqs stride.
template<int T> struct FmtT;
template<> struct FmtT<12> { static constexpr int qk = 256, ipb = QI4_K / VDR_Q4_K, step = VDR_Q4_K; };
template<> struct FmtT<13> { static constexpr int qk = 256, ipb = QI5_K / VDR_Q5_K, step = VDR_Q5_K; };
template<> struct FmtT<14> { static constexpr int qk = 256, ipb = QI6_K / VDR_Q6_K, step = VDR_Q6_K; };
template<> struct FmtT<8>  { static constexpr int qk = 32,  ipb = QI8_0 / VDR_Q8_0, step = VDR_Q8_0; };
// kSm61GrpBlk (sm61_expert_grp.cuh:32): bytes per 256 weights.
template<int T> constexpr int kSm61GrpBlk = T == 8 ? 8 * 34 : T == 14 ? 210 : T == 12 ? 144 : 176;

// ---------------------------------------------------------------- the default path: vec_dot_*_q8_1 (iq_kernels.cu)
// vec_dot_q4_K_q8_1_impl_vmmq (:352-368)
float impl_vmmq_q4k(const int* v, const int* u, const uint8_t* sc, const uint8_t* m, uint32_t dm4, const float* d8) {
    float sumf_d = 0.0f, sumf_m = 0.0f;
    for (int i = 0; i < QR4_K; ++i) {
        const int v0i = (v[0] >> (4 * i)) & 0x0F0F0F0F;
        const int v1i = (v[1] >> (4 * i)) & 0x0F0F0F0F;
        const int dot1 = dp4a(v1i, u[2 * i + 1], dp4a(v0i, u[2 * i + 0], 0));
        const int dot2 = dp4a(0x01010101, u[2 * i + 1], dp4a(0x01010101, u[2 * i + 0], 0));
        sumf_d += d8[i] * (float) (dot1 * (int) sc[i]);
        sumf_m += d8[i] * (float) (dot2 * (int) m[i]);
    }
    float dm_x, dm_y;
    h22f2(dm4, dm_x, dm_y);
    return dm_x * sumf_d - dm_y * sumf_m;
}
// vec_dot_q5_K_q8_1_impl_vmmq (:369-393)
float impl_vmmq_q5k(const int* vl, const int* vh, const int* u, const uint8_t* sc, const uint8_t* m, uint32_t dm5,
                    const float* d8) {
    float sumf_d = 0.0f, sumf_m = 0.0f;
    for (int i = 0; i < QR5_K; ++i) {
        const int vl0i = (vl[0] >> (4 * i)) & 0x0F0F0F0F;
        const int vl1i = (vl[1] >> (4 * i)) & 0x0F0F0F0F;
        const int vh0i = ((vh[0] >> i) << 4) & 0x10101010;
        const int vh1i = ((vh[1] >> i) << 4) & 0x10101010;
        const int v0i = vl0i | vh0i;
        const int v1i = vl1i | vh1i;
        const int dot1 = dp4a(v0i, u[2 * i + 0], dp4a(v1i, u[2 * i + 1], 0));
        const int dot2 = dp4a(0x01010101, u[2 * i + 0], dp4a(0x01010101, u[2 * i + 1], 0));
        sumf_d += d8[i] * (float) (dot1 * (int) sc[i]);
        sumf_m += d8[i] * (float) (dot2 * (int) m[i]);
    }
    float dm_x, dm_y;
    h22f2(dm5, dm_x, dm_y);
    return dm_x * sumf_d - dm_y * sumf_m;
}
// vec_dot_q4_K_q8_1 (:403-426)
float vec_dot_q4_K_q8_1(const uint8_t* vbq, const block_q8_1* bq8_1, int kbx, int iqs) {
    const block_q4_K* bq4_K = (const block_q4_K*) vbq + kbx;
    int v[2], u[2 * QR4_K];
    float d8[QR4_K];
    const int bq8_offset = QR4_K * ((iqs / 2) / (QI8_1 / 2));
    const int* q4 = (const int*) (bq4_K->qs + 16 * bq8_offset + 4 * ((iqs / 2) % 4));
    v[0] = q4[0];
    v[1] = q4[4];
    uint16_t aux[2];
    k_scale_min(bq4_K->scales, bq8_offset, aux);
    const uint8_t* sc = (const uint8_t*) aux;
    const uint8_t* m = sc + 2;
    for (int i = 0; i < QR4_K; ++i) {
        const block_q8_1* bq8i = bq8_1 + bq8_offset + i;
        d8[i] = h2f(ds32(bq8i));
        const int* q8 = (const int*) bq8i->qs + ((iqs / 2) % 4);
        u[2 * i + 0] = q8[0];
        u[2 * i + 1] = q8[4];
    }
    return impl_vmmq_q4k(v, u, sc, m, ds32(bq4_K), d8);
}
// vec_dot_q5_K_q8_1 (:427-454)
float vec_dot_q5_K_q8_1(const uint8_t* vbq, const block_q8_1* bq8_1, int kbx, int iqs) {
    const block_q5_K* bq5_K = (const block_q5_K*) vbq + kbx;
    int vl[2], vh[2], u[2 * QR5_K];
    float d8[QR5_K];
    const int bq8_offset = QR5_K * ((iqs / 2) / (QI8_1 / 2));
    const int* ql = (const int*) (bq5_K->qs + 16 * bq8_offset + 4 * ((iqs / 2) % 4));
    const int* qh = (const int*) (bq5_K->qh + 4 * ((iqs / 2) % 4));
    vl[0] = ql[0];
    vl[1] = ql[4];
    vh[0] = qh[0] >> bq8_offset;
    vh[1] = qh[4] >> bq8_offset;
    uint16_t aux[2];
    k_scale_min(bq5_K->scales, bq8_offset, aux);
    const uint8_t* sc = (const uint8_t*) aux;
    const uint8_t* m = sc + 2;
    for (int i = 0; i < QR5_K; ++i) {
        const block_q8_1* bq8i = bq8_1 + bq8_offset + i;
        d8[i] = h2f(ds32(bq8i));
        const int* q8 = (const int*) bq8i->qs + ((iqs / 2) % 4);
        u[2 * i + 0] = q8[0];
        u[2 * i + 1] = q8[4];
    }
    return impl_vmmq_q5k(vl, vh, u, sc, m, ds32(bq5_K), d8);
}
// vec_dot_q6_K_q8_1_impl_mmvq (:563-576) + vec_dot_q6_K_q8_1 (:577-594)
float vec_dot_q6_K_q8_1(const uint8_t* vbq, const block_q8_1* bq8_1, int kbx, int iqs) {
    const block_q6_K* bq6_K = (const block_q6_K*) vbq + kbx;
    const int bq8_offset = 2 * QR6_K * (iqs / (QI6_K / 2)) + (iqs % (QI6_K / 2)) / (QI6_K / 4);
    const int scale_offset = (QI6_K / 4) * (iqs / (QI6_K / 2)) + (iqs % (QI6_K / 2)) / (QI6_K / 8);
    const int vh_shift = 2 * ((iqs % (QI6_K / 2)) / (QI6_K / 4));
    const int vl = get_int_b2(bq6_K->ql, iqs);
    const int vh = get_int_b2(bq6_K->qh, (QI6_K / 4) * (iqs / (QI6_K / 2)) + iqs % (QI6_K / 4)) >> vh_shift;
    const int8_t* scales = bq6_K->scales + scale_offset;
    int u[QR6_K];
    float d8[QR6_K];
    float sumf = 0.0f;
    for (int i = 0; i < QR6_K; ++i) {
        u[i] = get_int_b4(bq8_1[bq8_offset + 2 * i].qs, iqs % QI8_1);
        d8[i] = h2f(ds32(&bq8_1[bq8_offset + 2 * i]));
        const int sc = scales[4 * i];
        const int vil = (vl >> (4 * i)) & 0x0F0F0F0F;
        const int vih = ((vh >> (4 * i)) << 4) & 0x30303030;
        const int vi = vsubss4(vil | vih, 0x20202020);   // vi = (vil | vih) - 32
        sumf += d8[i] * (float) (dp4a(vi, u[i], 0) * sc);
    }
    return h2f((uint16_t) bq6_K->d) * sumf;
}
// vec_dot_q8_0_q8_1 (:595-604)
float vec_dot_q8_0_q8_1(const uint8_t* vbq, const block_q8_1* bq8_1, int kbx, int iqs) {
    const block_q8_0* bq8_0 = (const block_q8_0*) vbq + kbx;
    int sumi = 0;
    for (int i = 0; i < VDR_Q8_0; ++i)
        sumi = dp4a(get_int_b2(bq8_0->qs, iqs + i), get_int_b4(bq8_1->qs, iqs + i), sumi);
    const float d8_0 = h2f((uint16_t) bq8_0->d), d8_1 = h2f(ds32(bq8_1));
    return d8_0 * d8_1 * (float) sumi;
}
template<int T> float fmt_dot(const uint8_t* v, const block_q8_1* y, int kbx, int iqs) {
    if constexpr (T == 12) return vec_dot_q4_K_q8_1(v, y, kbx, iqs);
    else if constexpr (T == 13) return vec_dot_q5_K_q8_1(v, y, kbx, iqs);
    else if constexpr (T == 14) return vec_dot_q6_K_q8_1(v, y, kbx, iqs);
    else return vec_dot_q8_0_q8_1(v, y, kbx, iqs);
}

// row_dot (iq_kernels.cu:846-855) with the 32-lane warp and its warp_sum (:838-844) simulated.
template<int T>
float row_dot(const uint8_t* row, const block_q8_1* x, int nb) {
    constexpr int QK = FmtT<T>::qk, IPB = FmtT<T>::ipb, STEP = FmtT<T>::step;
    float lane[32];
    for (int l = 0; l < 32; ++l) {
        float s = 0.0f;
        for (int k = l; k < nb * IPB; k += 32) {
            const int kbx = k / IPB, iqs = STEP * (k % IPB);
            s += fmt_dot<T>(row, x + kbx * (QK / 32), kbx, iqs);
        }
        lane[l] = s;
    }
    for (int o = 16; o > 0; o >>= 1) {
        float snap[32];
        std::memcpy(snap, lane, sizeof(snap));
        for (int l = 0; l < 32; ++l) lane[l] = snap[l] + snap[l ^ o];
    }
    return lane[0];
}

// ---------------------------------------------------------------- the GRP path: sm61_grp_kernel's per-row math
// sm61_expert_grp.cuh:35-177.  One row (sub = 0; every ROW for these types and shapes is a 16-byte multiple, so
// the alignment `odd` sees is the same for every sub), one token, the kernel's own staging and k loop.
template<int T, bool GU>
float sm61_grp_row(const uint8_t* row_bytes, const block_q8_1* xrow) {
    constexpr int NIN = GU ? 2048 : 512;
    constexpr int NB = NIN / 256, BB = kSm61GrpBlk<T>, ROW = NB * BB;
    constexpr int W = GU ? 16 : 8, NH = NIN / 16;
    static_assert(ROW % 4 == 0, "the row stride is word aligned, as the kernel's copies assume");
    float s_d[NH];
    int s_q[NH][4];
    int s_b[NH];
    std::memset(s_d, 0, sizeof(s_d));
    std::memset(s_q, 0, sizeof(s_q));
    std::memset(s_b, 0, sizeof(s_b));
    // the staging loop (:63-70): tid < NH copies one token's q8_1 row to s_d / s_q / s_b
    for (int tid = 0; tid < NH; ++tid) {
        const block_q8_1* xb = xrow + (tid >> 1);
        const int* p = reinterpret_cast<const int*>(xb->qs) + 4 * (tid & 1);
        s_q[tid][0] = p[0];
        s_q[tid][1] = p[1];
        s_q[tid][2] = p[2];
        s_q[tid][3] = p[3];
        s_d[tid] = h2f(ds32(xb));
        if constexpr (T != 8)
            s_b[tid] = dp4a(p[0], 0x01010101, dp4a(p[1], 0x01010101, dp4a(p[2], 0x01010101, dp4a(p[3], 0x01010101, 0))));
    }
    (void) ROW;
    float lane[W];
    for (int t = 0; t < W; ++t) {
        float s = 0.0f;
        for (int k = t; k < NB * 8; k += W) {
            const int kb = k >> 3, bo = kb * BB;   // sub = 0
            const uint8_t* bb = row_bytes + bo;
            if constexpr (T == 14) {
                const int h = (k >> 2) & 1, c = (k >> 1) & 1, q = k & 1, odd = (bo & 2) << 3;
                const uint32_t* base = reinterpret_cast<const uint32_t*>(row_bytes) + (bo >> 2);
                const uint32_t *lp = base + 16 * h + 8 * c + 4 * q, *hp = base + 32 + 8 * h + 4 * q;
                const int h0 = (kb * 8 + 4 * h + c) * 2 + q, h1 = h0 + 4;
                const int u0[4] = { s_q[h0][0], s_q[h0][1], s_q[h0][2], s_q[h0][3] };
                const int u1[4] = { s_q[h1][0], s_q[h1][1], s_q[h1][2], s_q[h1][3] };
                uint32_t l = lp[0], m = hp[0];
                int a0 = 0, a1 = 0;
                for (int j = 0; j < 4; ++j) {
                    const uint32_t l1 = lp[j + 1], m1 = hp[j + 1];
                    const uint32_t vl = (uint32_t) ((((unsigned long long) l1 << 32) | l) >> odd);
                    const uint32_t vh = (uint32_t) ((((unsigned long long) m1 << 32) | m) >> odd) >> (2 * c);
                    l = l1;
                    m = m1;
                    a0 = dp4a((int) ((vl & 0x0F0F0F0Fu) | ((vh << 4) & 0x30303030u)), u0[j], a0);
                    a1 = dp4a((int) (((vl >> 4) & 0x0F0F0F0Fu) | (vh & 0x30303030u)), u1[j], a1);
                }
                a0 -= s_b[h0] << 5;
                a1 -= s_b[h1] << 5;
                const int8_t* sc = reinterpret_cast<const int8_t*>(bb) + 192 + 8 * h + 2 * c + q;
                s += h2f((uint16_t) *(const uint16_t*) (bb + 208)) *
                     (s_d[h0] * ((float) a0 * (float) sc[0]) + s_d[h1] * ((float) a1 * (float) sc[4]));
            } else if constexpr (T == 8) {
                const int o = bo + 34 * (k & 7), odd = ((o + 2) & 2) << 3;
                const uint32_t* lp = reinterpret_cast<const uint32_t*>(row_bytes) + ((o + 2) >> 2);
                const int u[8] = { s_q[2 * k][0], s_q[2 * k][1], s_q[2 * k][2], s_q[2 * k][3],
                                   s_q[2 * k + 1][0], s_q[2 * k + 1][1], s_q[2 * k + 1][2], s_q[2 * k + 1][3] };
                uint32_t l = lp[0];
                int a = 0;
                for (int j = 0; j < 8; ++j) {
                    const uint32_t l1 = j == 7 && !odd ? 0u : lp[j + 1];
                    const uint32_t vw = (uint32_t) ((((unsigned long long) l1 << 32) | l) >> odd);
                    a = dp4a((int) vw, u[j], a);
                    l = l1;
                }
                s += h2f((uint16_t) *(const uint16_t*) (row_bytes + o)) * s_d[2 * k] * (float) a;
            } else if constexpr (T == 12) {
                const block_q4_K* b = reinterpret_cast<const block_q4_K*>(bb);
                const int p = (k >> 1) & 3, q = k & 1;
                const uint32_t* lw = reinterpret_cast<const uint32_t*>(b->qs) + 4 * (2 * p + q);
                const uint32_t lv[4] = { lw[0], lw[1], lw[2], lw[3] };
                const int h0 = (kb * 8 + 2 * p) * 2 + q, h1 = h0 + 2;
                const int u0[4] = { s_q[h0][0], s_q[h0][1], s_q[h0][2], s_q[h0][3] };
                const int u1[4] = { s_q[h1][0], s_q[h1][1], s_q[h1][2], s_q[h1][3] };
                int a0 = 0, a1 = 0;
                for (int j = 0; j < 4; ++j) {
                    a0 = dp4a((int) (lv[j] & 0x0F0F0F0Fu), u0[j], a0);
                    a1 = dp4a((int) ((lv[j] >> 4) & 0x0F0F0F0Fu), u1[j], a1);
                }
                uint16_t aux[2];
                k_scale_min(b->scales, 2 * p, aux);
                float dm_x, dm_y;
                h22f2(ds32(b), dm_x, dm_y);
                const float d0 = s_d[h0], d1 = s_d[h1];
                s += dm_x * (d0 * ((float) a0 * (float) (aux[0] & 255)) + d1 * ((float) a1 * (float) (aux[0] >> 8))) -
                     dm_y * (d0 * ((float) s_b[h0] * (float) (aux[1] & 255)) + d1 * ((float) s_b[h1] * (float) (aux[1] >> 8)));
            } else {
                static_assert(T == 13, "the Q5_K branch");
                const block_q5_K* b = reinterpret_cast<const block_q5_K*>(bb);
                const int p = (k >> 1) & 3, q = k & 1;
                const uint32_t* lw = reinterpret_cast<const uint32_t*>(b->qs) + 4 * (2 * p + q);
                const uint32_t* hw = reinterpret_cast<const uint32_t*>(b->qh) + 4 * q;
                const uint32_t lv[4] = { lw[0], lw[1], lw[2], lw[3] };
                const uint32_t mv[4] = { hw[0], hw[1], hw[2], hw[3] };
                const int h0 = (kb * 8 + 2 * p) * 2 + q, h1 = h0 + 2;
                const int u0[4] = { s_q[h0][0], s_q[h0][1], s_q[h0][2], s_q[h0][3] };
                const int u1[4] = { s_q[h1][0], s_q[h1][1], s_q[h1][2], s_q[h1][3] };
                int a0 = 0, a1 = 0;
                for (int j = 0; j < 4; ++j) {
                    const uint32_t vh = mv[j] >> (2 * p);
                    a0 = dp4a((int) ((lv[j] & 0x0F0F0F0Fu) | ((vh << 4) & 0x10101010u)), u0[j], a0);
                    a1 = dp4a((int) (((lv[j] >> 4) & 0x0F0F0F0Fu) | ((vh << 3) & 0x10101010u)), u1[j], a1);
                }
                uint16_t aux[2];
                k_scale_min(b->scales, 2 * p, aux);
                float dm_x, dm_y;
                h22f2(ds32(b), dm_x, dm_y);
                const float d0 = s_d[h0], d1 = s_d[h1];
                s += dm_x * (d0 * ((float) a0 * (float) (aux[0] & 255)) + d1 * ((float) a1 * (float) (aux[0] >> 8))) -
                     dm_y * (d0 * ((float) s_b[h0] * (float) (aux[1] & 255)) + d1 * ((float) s_b[h1] * (float) (aux[1] >> 8)));
            }
        }
        lane[t] = s;
    }
    for (int o = W / 2; o > 0; o >>= 1) {   // the kernel's reduction (:169-170), within the W-lane group
        float snap[W];
        std::memcpy(snap, lane, sizeof(snap));
        for (int l = 0; l < W; ++l) lane[l] = snap[l] + snap[l ^ o];
    }
    return lane[0];
}

// ---------------------------------------------------------------- the activation quantizer (iq_kernels.cu:2907-2929
// + q8_1_finite.hpp): the same q8_1 blocks both kernels consume.
void quantize_q8_1_row(const float* x, int64_t n, block_q8_1* y) {
    for (int64_t ib = 0; ib * 32 < n; ++ib) {
        const float* xb = x + ib * 32;
        const int cnt = (int) std::min<int64_t>(32, n - ib * 32);
        float amax = 0.0f, sum = 0.0f;
        for (int i = 0; i < cnt; ++i) {
            amax = std::fmax(amax, std::fabs(xb[i]));
            sum += xb[i];
        }
        float d = amax / 127.0f;
        if (std::fabs(d) > 65504.0f) d = std::copysign(65504.0f, d);   // q8_1_finite
        block_q8_1& b = y[ib];
        for (int i = 0; i < 32; ++i) {
            if (i < cnt && amax != 0.0f) {
                float q = std::round(xb[i] / d);   // roundf: half away from zero
                q = q > 127.0f ? 127.0f : (q < -127.0f ? -127.0f : q);
                b.qs[i] = (int8_t) q;
            } else {
                b.qs[i] = 0;
            }
        }
        float df = d;
        if (std::fabs(df) > 65504.0f) df = std::copysign(65504.0f, df);
        float sf = sum;
        if (std::fabs(sf) > 65504.0f) sf = std::copysign(65504.0f, sf);
        b.data.ds = (ggml_half2) ((uint32_t) f16_from_f32(df) | ((uint32_t) f16_from_f32(sf) << 16));
    }
}

// ---------------------------------------------------------------- the exact float64 reference
// The weights dequantized by the layout the vec_dot extraction implies (the derivations are in the test's commit
// message and REPORT): for a 256-value block, value v (0..255):
//   Q4_K / Q5_K: m = v/64, r = v%64; qs byte 32m + (r%32), the low nibble for r < 32 else the high; the sub-block
//     scale / min of v/32 from k_scale_min(scales, 2*(s/2))'s byte s%2; Q5_K's fifth bit from qh word
//     ((r/16)%2)*4 + (r%16)/4, bit 8*(r%4) + 2*m + (r/32).
//   Q6_K: g = v/128, r = v%128; e = (r%64)/32, f = (r%32)/4, jj = r%4, hi = r/64; ql word 16g+8e+f byte jj
//     (low nibble, or the high for hi), qh word 8g+f byte jj bits 2e + 4*hi; w = d * scales[v/16] * (code - 32).
//   Q8_0: w = d(block v/32) * qs8(v).
// The activations: the stored fp16 d times the int8 code.  The dot in double.
double exact_dot(int T, const uint8_t* row, const block_q8_1* xrow, int n) {
    double acc = 0.0;
    auto xq = [&](int v) { return (double) h2f(ds32(&xrow[v / 32])) * (double) xrow[v / 32].qs[v % 32]; };
    if (T == 8) {
        for (int kb = 0; kb * 32 < n; ++kb) {
            const block_q8_0* b = (const block_q8_0*) (row + (size_t) kb * 34);
            const double d = h2f((uint16_t) b->d);
            for (int i = 0; i < 32; ++i) acc += d * (double) b->qs[i] * xq(kb * 32 + i);
        }
        return acc;
    }
    for (int kb = 0; kb * 256 < n; ++kb) {
        if (T == 14) {
            const block_q6_K* b = (const block_q6_K*) (row + (size_t) kb * 210);
            const double d = h2f((uint16_t) b->d);
            const uint32_t* ql = (const uint32_t*) b->ql;
            const uint32_t* qh = (const uint32_t*) b->qh;
            for (int v = 0; v < 256; ++v) {
                const int g = v / 128, r = v % 128, e = (r % 64) / 32, f = (r % 32) / 4, jj = r % 4, hi = r / 64;
                const int lw = 16 * g + 8 * e + f;
                const int nib = hi ? ((ql[lw] >> (8 * jj + 4)) & 0xF) : ((ql[lw] >> (8 * jj)) & 0xF);
                const int bits2 = (qh[8 * g + f] >> (8 * jj + 2 * e + (hi ? 4 : 0))) & 3;
                const int code = nib | (bits2 << 4);
                acc += d * (double) b->scales[v / 16] * (double) (code - 32) * xq(kb * 256 + v);
            }
        } else {
            const bool q5 = T == 13;
            const uint8_t* scales = q5 ? ((const block_q5_K*) (row + (size_t) kb * 176))->scales
                                       : ((const block_q4_K*) (row + (size_t) kb * 144))->scales;
            const uint32_t dm = q5 ? ds32((const block_q5_K*) (row + (size_t) kb * 176))
                                   : ds32((const block_q4_K*) (row + (size_t) kb * 144));
            const uint8_t* qs = q5 ? ((const block_q5_K*) (row + (size_t) kb * 176))->qs
                                   : ((const block_q4_K*) (row + (size_t) kb * 144))->qs;
            const uint32_t* qh = q5 ? (const uint32_t*) ((const block_q5_K*) (row + (size_t) kb * 176))->qh : nullptr;
            float dm_x, dm_y;
            h22f2(dm, dm_x, dm_y);
            for (int v = 0; v < 256; ++v) {
                const int m = v / 64, r = v % 64;
                const int byte = 32 * m + (r % 32);
                const int nib = r < 32 ? (qs[byte] & 0xF) : (qs[byte] >> 4);
                int code = nib;
                if (q5) {
                    const int qw = ((r / 16) % 2) * 4 + (r % 16) / 4;
                    code |= (((qh[qw] >> (8 * (r % 4) + 2 * m + (r / 32))) & 1u) << 4);
                }
                const int s = v / 32;
                uint16_t aux[2];
                k_scale_min(scales, 2 * (s / 2), aux);
                const double sc = (double) ((aux[0] >> (8 * (s & 1))) & 255);
                const double mn = (double) ((aux[1] >> (8 * (s & 1))) & 255);
                acc += (dm_x * sc * (double) code - dm_y * mn) * xq(kb * 256 + v);
            }
        }
    }
    return acc;
}

// ---------------------------------------------------------------- the harness
const char* name_of(int t) {
    switch (t) {
        case 12: return "Q4_K";
        case 13: return "Q5_K";
        case 14: return "Q6_K";
        case 8:  return "Q8_0";
        default: return "?";
    }
}
int block_values(int t) { return t == 8 ? 32 : 256; }
int row_bytes_of(int t, int n) { return (n / block_values(t)) * (t == 8 ? 34 : t == 14 ? 210 : t == 12 ? 144 : 176); }

// a random weight row, as sm61_expert_grp_parity.cpp's random_rows: random bytes, a finite fp16 scale in every
// block (Q6_K's the last two bytes, the Q4_K / Q5_K ones the first two plus dmin, Q8_0's the first two).
std::vector<uint8_t> random_row(int t, int n, std::mt19937& rng) {
    const size_t rb = (size_t) row_bytes_of(t, n), bs = (size_t) row_bytes_of(t, block_values(t));
    std::vector<uint8_t> w(rb);
    std::uniform_int_distribution<int> byte(0, 255), ex(2, 10), man(0, 1023), sgn(0, 1);
    for (auto& b : w) b = (uint8_t) byte(rng);
    for (size_t o = 0; o < w.size(); o += bs) {
        const int e = t == 12 || t == 13 ? 1 + ex(rng) % 6 : ex(rng);
        const uint16_t h = (uint16_t) ((sgn(rng) ? 0x8000 : 0) | (e << 10) | man(rng));
        std::memcpy(t == 14 ? &w[o + 208] : &w[o], &h, 2);
        if (t == 12 || t == 13) {
            const int em = 1 + ex(rng) % 6;
            const uint16_t m = (uint16_t) ((sgn(rng) ? 0x8000 : 0) | (em << 10) | man(rng));
            std::memcpy(&w[o + 2], &m, 2);
        }
    }
    return w;
}

struct Acc {
    double l1_pair = 0, l1_def = 0, l1_grp = 0;   // sum |grp-default|, |default-exact|, |grp-exact| (over |.|s)
    double den_pair = 0, den_def = 0, den_grp = 0;
    double max_pair = 0, max_def = 0, max_grp = 0;   // |d| / signal RMS
    double rms2 = 0;
    int n = 0;
};

template<int T, bool GU>
void run_type(int n, int rows, int toks, unsigned seed) {
    std::mt19937 rng(seed);
    std::normal_distribution<float> nd(0.f, 1.f);
    Acc a;
    const int nb = n / FmtT<T>::qk;   // row_dot's blocks: 256-value for the K-quants, 32-value for Q8_0
    for (int r = 0; r < rows; ++r) {
        const std::vector<uint8_t> w = random_row(T, n, rng);
        for (int tk = 0; tk < toks; ++tk) {
            std::vector<float> x((size_t) n);
            for (auto& v : x) v = nd(rng);
            std::vector<block_q8_1> xq((size_t) n / 32);
            quantize_q8_1_row(x.data(), n, xq.data());
            const float def = row_dot<T>(w.data(), xq.data(), nb);
            const float grp = sm61_grp_row<T, GU>(w.data(), xq.data());
            const double ex = exact_dot(T, w.data(), xq.data(), n);
            const double rms = std::sqrt(a.rms2 / (a.n ? a.n : 1));
            a.l1_pair += std::fabs((double) grp - def);
            a.den_pair += std::fabs((double) def);
            a.l1_def += std::fabs((double) def - ex);
            a.den_def += std::fabs(ex);
            a.l1_grp += std::fabs((double) grp - ex);
            a.den_grp += std::fabs(ex);
            const double scale = rms > 0 ? rms : 1.0;
            a.max_pair = std::fmax(a.max_pair, std::fabs((double) grp - def) / scale);
            a.max_def = std::fmax(a.max_def, std::fabs((double) def - ex) / scale);
            a.max_grp = std::fmax(a.max_grp, std::fabs((double) grp - ex) / scale);
            a.rms2 += ex * ex;
            ++a.n;
        }
    }
    const double rp = a.l1_pair / (a.den_pair + 1e-30), rd = a.l1_def / (a.den_def + 1e-30),
                 rg = a.l1_grp / (a.den_grp + 1e-30);
    std::printf("%-6s %-4s n=%4d  relL1 grp-vs-def %.3e  def-vs-exact %.3e  grp-vs-exact %.3e   max/rms pair %.3e def %.3e grp %.3e  %s\n",
                name_of(T), GU ? "GU" : "down", a.n, rp, rd, rg, a.max_pair, a.max_def, a.max_grp,
                (rp < 3e-3 && rd < 3e-3 && rg < 3e-3) ? "ok" : "FAIL");
    if (!(rp < 3e-3 && rd < 3e-3 && rg < 3e-3)) ++g_fail;
}

}  // namespace

int main() {
    // Qwen4's expert shape (sm61_expert_grp.cuh's guard): n_embd 2048, n_ff 512.  GU rows are 2048 wide,
    // down rows 512; the four types the kernel covers, both directions.
    std::printf("sm61_grp_math_test: the grouped dp4a kernel's math vs the per-entry kernels' on Qwen4's shape "
                "(bounds: relative L1 3e-3)\n");
    for (int T : {12, 13, 14, 8}) {
        if (T == 12) { run_type<12, true>(2048, 12, 3, 1012); run_type<12, false>(512, 12, 3, 2012); }
        if (T == 13) { run_type<13, true>(2048, 12, 3, 1013); run_type<13, false>(512, 12, 3, 2013); }
        if (T == 14) { run_type<14, true>(2048, 12, 3, 1014); run_type<14, false>(512, 12, 3, 2014); }
        if (T == 8)  { run_type<8, true>(2048, 12, 3, 1008);  run_type<8, false>(512, 12, 3, 2008); }
    }
    std::printf("sm61_grp_math_test: %d failures\n", g_fail);
    return g_fail ? 1 : 0;
}