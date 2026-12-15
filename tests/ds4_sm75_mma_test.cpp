// tests/ds4_sm75_mma_test.cpp - the INT8 tensor-core (mma.sync m8n8k16 s8.s8.s32) expert-decode arithmetic for
// DeepSeek's GGUF low-bit routed experts, pinned on CPU (no GPU, no model): src/ds4/ds4_sm75_mma.hpp is what the
// CUDA kernel (ds4_iq.cu's sm75 mma path) feeds the mma and what the float step runs.  Four independent checks over
// random blocks, random q8 activation rows (ds4_gguf.cu's q8_quant_block: int8 q = round(v / (max|x|/127)) per 32,
// F32 d, no min, no zero-point) and full rows at the two geometries' widths:
//
//   1. STRUCTURE: code_at's value-to-code orders + the scale expressions reproduce ggml's dequantize_row_* floats
//      EXACTLY (memcmp) - ggml is the dequantizer the model's blocks were written with, so agreeing with it block
//      for block IS agreeing with the GGUF (the Qwen4 sm75_mma_test's check 1, against dequant.hpp; here against
//      ggml's own, the oracle tests/ds4_iq_host_test.cpp already pins decode() with).
//   2. FRAGMENTS: the m8n8k16 fragment words the kernel feeds (frag_iq2xxs / frag_iq2xs / frag_iq2s / frag_iq3xxs /
//      frag_q2k / frag_iq1s) equal the four code_at values packed little-endian, every sub-block, every k position -
//      the kernel's extraction pinned against the per-value reference (the mma's int32 is then the same integer the
//      element-wise dots below compute: exact, order-free).
//   3. EXACTNESS: the header's float step converts (float)(s0 * lo + s1 * hi), (float) sl, (float) sh - every one
//      exact under the bounds this check asserts over random data (worst |s0 * lo + s1 * hi| < 2^24, so each
//      (float) conversion is exact and the integer side never overflows int32).
//   4. TOLERANCE: the mma path's row sum (the kernel's partition - 32-value chunks, the two 16-value k halves' exact
//      int32 dots, the header's step verbatim, per-lane sequential accumulation; mma_row models the INTENDED
//      per-chunk lifecycle - fresh dots per chunk, the step consuming only that chunk's - while the kernel's own
//      accumulator handling, its chunk loop, is pinned only by tests/ds4_iq_mma_test.cu's card check) against the
//      canonical walk
//      (sub_dot's per-chunk expression, the lane-strided call loop + lanes_sum's xor butterfly every staged kernel
//      reproduces bit for bit), and both against a double reference of the same real sum.  The float step REGROUPS
//      against the dp4a path (the header comment's EXACTNESS: per-lane sequential chunks vs lane-strided calls +
//      butterfly), so this is a bound, not a memcmp - the SAGUARO_MMQ_DP4A class, judged on the card, never a
//      bitwise claim.  The bound: both walks round O(chunks) times, each <= 1 ulp of a partial <= the row's sum T of
//      |dequantized weight| x |dequantized activation|: 1e-3 T between them, 3e-4 T to the reference (a mis-scaled
//      or mis-grouped term is O(T/8) - three orders above).
#include "../src/ds4/ds4_sm75_mma.hpp"

// (the GPU builds' tables - iq1s_grid_gpu, the device kernels' grid; ggml's C / C++ branch has the CPU's iq1s_grid
// instead, and its SYCL branch declares the GPU ones as plain arrays - as tests/ds4_iq_host_test.cpp does)
#define GGML_COMMON_DECL_CPP
#define GGML_COMMON_IMPL_SYCL
#include "ggml-common.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

namespace mma = maya::ds4::gguf::iq::sm75mma;

namespace {

constexpr int NK = 6;
const int kTy[NK] = {mma::kIQ2_XXS, mma::kIQ2_XS, mma::kIQ2_S, mma::kIQ3_XXS, mma::kQ2_K, mma::kIQ1_S};
const char* kName[NK] = {"IQ2_XXS", "IQ2_XS", "IQ2_S", "IQ3_XXS", "Q2_K", "IQ1_S"};

int g_fail = 0;
// per-kind accumulators, reported once at the end (the checks run over thousands of blocks / rows)
size_t g_struct_bad[NK] = {0}, g_struct_n[NK] = {0}, g_frag_bad[NK] = {0}, g_frag_n[NK] = {0},
       g_exact_bad[NK] = {0}, g_exact_n[NK] = {0};
void report(const char* what, size_t bad, size_t n) {
    if (bad) ++g_fail;
    std::printf("%-64s %s  %zu of %zu differ\n", what, bad ? "FAIL" : "ok  ", bad, n);
}

uint16_t rd16(const uint8_t* p) {
    uint16_t v;
    std::memcpy(&v, p, 2);
    return v;
}
float f16(uint16_t h) { return mma::h2f16(h); }   // the header's host fp16 decode (verified exact)

// ggml's dequantizers (the pinned fork's ggml-quants.c, linked from libggml-base.a) - the independent oracle
extern "C" {
void dequantize_row_iq2_xxs(const block_iq2_xxs*, float*, int64_t);
void dequantize_row_iq2_xs(const block_iq2_xs*, float*, int64_t);
void dequantize_row_iq2_s(const block_iq2_s*, float*, int64_t);
void dequantize_row_iq3_xxs(const block_iq3_xxs*, float*, int64_t);
void dequantize_row_q2_K(const block_q2_K*, float*, int64_t);
void dequantize_row_iq1_s(const block_iq1_s*, float*, int64_t);
}

// the grid table as the device kernels load it into shared memory (u32 words; the .cu's load_tab)
std::vector<uint32_t> make_tab(int ty) {
    const int nw = mma::tab_words(ty);
    if (nw == 0) return {};
    const uint32_t* src = ty == mma::kIQ2_XXS ? (const uint32_t*) iq2xxs_grid
                        : ty == mma::kIQ2_XS  ? (const uint32_t*) iq2xs_grid
                        : ty == mma::kIQ2_S   ? (const uint32_t*) iq2s_grid
                        : ty == mma::kIQ3_XXS ? (const uint32_t*) iq3xxs_grid
                                              : (const uint32_t*) iq1s_grid_gpu;
    return std::vector<uint32_t>(src, src + nw);
}

uint16_t rnd_h(std::mt19937& rng) {   // a finite, normal fp16 (no inf/NaN/subnormal weight scales)
    std::uniform_int_distribution<int> exp_(1, 30), man(0, 1023), sgn(0, 1);
    return (uint16_t) (sgn(rng) << 15 | exp_(rng) << 10 | man(rng));
}

void random_block(uint8_t* blk, int ty, std::mt19937& rng) {
    std::uniform_int_distribution<int> byte_(0, 255);
    const int nb = mma::block_bytes(ty);
    for (int i = 0; i < nb; ++i) blk[i] = (uint8_t) byte_(rng);
    const uint16_t d = rnd_h(rng);
    if (ty == mma::kQ2_K) {   // {scales[16], qs[64], d, dmin}: d at 80, dmin at 82
        const uint16_t dm = rnd_h(rng);
        blk[80] = (uint8_t) (d & 0xFF);
        blk[81] = (uint8_t) (d >> 8);
        blk[82] = (uint8_t) (dm & 0xFF);
        blk[83] = (uint8_t) (dm >> 8);
    } else {
        blk[0] = (uint8_t) (d & 0xFF);
        blk[1] = (uint8_t) (d >> 8);
    }
}

// a q8 activation row: nblocks 32-value blocks of int8 codes + their F32 scales, q8_quant_block's rules
struct ActRow {
    std::vector<int8_t> q;   // nblocks * 32
    std::vector<float> d;    // nblocks
};
ActRow random_row(std::mt19937& rng, int nblocks) {
    ActRow r;
    r.q.assign((size_t) nblocks * 32, 0);
    r.d.assign(nblocks, 0.0f);
    std::uniform_real_distribution<float> u(-3.0f, 3.0f);
    for (int b = 0; b < nblocks; ++b) {
        float x[32], am = 0.0f;
        for (int i = 0; i < 32; ++i) {
            x[i] = u(rng);
            am = std::fmax(am, std::fabs(x[i]));
        }
        const float sc = am / 127.0f;
        r.d[b] = sc;
        for (int i = 0; i < 32; ++i) r.q[(size_t) b * 32 + i] = (int8_t) (am > 0.0f ? std::lrint(x[i] / sc) : 0);
    }
    return r;
}

// ---- (1) STRUCTURE: code_at + the scale expressions, against ggml's dequantize_row_* ----

/// The value's float in ggml's own float expressions with code_at's code (the Qwen4 test's value_of, over ggml's
/// dequantize_row_* as the oracle).  Value v (0..255) of the block.
float value_of(int ty, const uint8_t* blk, const uint32_t* tab, int v) {
    const int code = mma::code_at(ty, blk, tab, v);
    const int ib = v / 32, pos = v % 32;
    if (ty == mma::kIQ2_XXS) {
        const float d = f16(rd16(blk));
        const uint32_t a1 = mma::ld2(blk + 2 + 8 * ib + 4);
        const float db = d * (0.5f + (float) (a1 >> 28)) * 0.25f;
        return db * (float) code;
    }
    if (ty == mma::kIQ2_XS || ty == mma::kIQ2_S) {
        const float d = f16(rd16(blk));
        const uint32_t sc = blk[(ty == mma::kIQ2_XS ? 66 : 74) + ib];
        const float db = d * (0.5f + (float) ((pos < 16) ? (sc & 0xf) : (sc >> 4))) * 0.25f;
        return db * (float) code;
    }
    if (ty == mma::kIQ3_XXS) {
        const float d = f16(rd16(blk));
        const uint32_t aux = mma::ld2(blk + 2 + 64 + 4 * ib);
        const float db = d * (0.5f + (float) (aux >> 28)) * 0.5f;
        return db * (float) code;
    }
    if (ty == mma::kQ2_K) {
        mma::Sc s;
        mma::scales(ty, blk, ib, s);
        const float dl = s.d * (float) ((pos < 16) ? s.s0 : s.s1);
        const float ml = (pos < 16) ? s.m0 : s.m1;
        return dl * (float) code - ml;
    }
    // kIQ1_S: ggml's dl * (grid + delta); code_at's code is 8 g +- 1, so code * 0.125 == g + delta exactly
    const float d = f16(rd16(blk));
    const uint32_t h = rd16(blk + 34 + 2 * ib);
    const float dl = d * (float) (2 * (int) ((h >> 12) & 7u) + 1);
    return dl * ((float) code * 0.125f);
}

void dequant_ggml(int ty, const uint8_t* blk, float* out) {
    switch (ty) {
        case mma::kIQ2_XXS: dequantize_row_iq2_xxs((const block_iq2_xxs*) blk, out, 256); break;
        case mma::kIQ2_XS:  dequantize_row_iq2_xs((const block_iq2_xs*) blk, out, 256); break;
        case mma::kIQ2_S:   dequantize_row_iq2_s((const block_iq2_s*) blk, out, 256); break;
        case mma::kIQ3_XXS: dequantize_row_iq3_xxs((const block_iq3_xxs*) blk, out, 256); break;
        case mma::kQ2_K:    dequantize_row_q2_K((const block_q2_K*) blk, out, 256); break;
        default:            dequantize_row_iq1_s((const block_iq1_s*) blk, out, 256); break;
    }
}

void check_structure(int ki, int ty, const uint8_t* blk, const uint32_t* tab) {
    alignas(16) uint8_t ab[256];
    std::memcpy(ab, blk, (size_t) mma::block_bytes(ty));
    float wref[256];
    dequant_ggml(ty, ab, wref);
    for (int v = 0; v < 256; ++v) {
        const float e = value_of(ty, blk, tab, v);
        if (std::memcmp(&wref[v], &e, sizeof(float)) != 0) {
            if (g_struct_bad[ki] < 3)
                std::fprintf(stderr, "  %s v %d: ggml %.9g vs code_at %.9g\n", kName[ki], v, wref[v], e);
            ++g_struct_bad[ki];
        }
        ++g_struct_n[ki];
    }
}

// ---- (2) FRAGMENTS: the kernel's mma words against code_at ----

uint32_t pack4(int ty, const uint8_t* blk, const uint32_t* tab, int v0) {   // values v0..v0+3, byte j = value v0+j
    uint32_t w = 0;
    for (int j = 0; j < 4; ++j) w |= (uint32_t) (uint8_t) mma::code_at(ty, blk, tab, v0 + j) << (8 * j);
    return w;
}

void check_frags(int ki, int ty, const uint8_t* blk, const uint32_t* tab) {
    for (int ib = 0; ib < 8; ++ib)
        for (int u0 = 0; u0 < 32; u0 += 4) {
            if (mma::frag(ty, blk, tab, ib, u0) != pack4(ty, blk, tab, 32 * ib + u0)) {
                if (g_frag_bad[ki] < 3)
                    std::fprintf(stderr, "  %s ib %d u0 %d: frag %08x vs code_at %08x\n", kName[ki], ib, u0,
                                 mma::frag(ty, blk, tab, ib, u0), pack4(ty, blk, tab, 32 * ib + u0));
                ++g_frag_bad[ki];
            }
            ++g_frag_n[ki];
        }
}

// ---- (3) EXACTNESS: the integer bounds the header's (float) conversions need ----

void check_exactness(int ki, int ty, const uint8_t* blk, const uint32_t* tab, const ActRow& a, int nblocks) {
    const int NB = nblocks / 8;   // whole 256-value blocks
    for (int b = 0; b < NB; ++b) {
        const uint8_t* wb = blk + (size_t) b * mma::block_bytes(ty);
        for (int ib = 0; ib < 8; ++ib) {
            mma::Sc s;
            mma::scales(ty, wb, ib, s);
            const int8_t* q = a.q.data() + (size_t) (b * 8 + ib) * 32;
            int lo = 0, hi = 0, sl = 0, sh = 0;
            for (int t = 0; t < 16; ++t) {
                lo += mma::code_at(ty, wb, tab, 32 * ib + t) * (int) q[t];
                sl += q[t];
            }
            for (int t = 16; t < 32; ++t) {
                hi += mma::code_at(ty, wb, tab, 32 * ib + t) * (int) q[t];
                sh += q[t];
            }
            const long long combo = (long long) s.s0 * lo + (long long) s.s1 * hi;
            if (std::llabs(combo) >= (1 << 24)) ++g_exact_bad[ki];
            if (std::llabs(lo) >= (1 << 24) || std::llabs(hi) >= (1 << 24)) ++g_exact_bad[ki];
            if (mma::has_min(ty) && (std::llabs(sl) >= (1 << 24) || std::llabs(sh) >= (1 << 24))) ++g_exact_bad[ki];
            ++g_exact_n[ki];
        }
    }
}

// ---- (4) TOLERANCE: the mma path's row sum against the canonical walk and a double reference ----

/// The mma path's row sum: the kernel's partition (32-value chunks, the two 16-value k halves' exact int32 dots)
/// with the header's float step verbatim; per-lane sequential accumulation over the row's chunks.  This models the
/// INTENDED per-chunk lifecycle - lo / hi / sl / sh fresh per chunk, the step consuming only that chunk's dots -
/// not the kernel's accumulator storage: mma_kernel keeps the mma's int32 D in registers across chunks and must
/// reset them after each chunk's step (ds4_iq.cu), and that reset - the kernel's chunk loop itself - is exercised
/// off-card by nothing here; tests/ds4_iq_mma_test.cu's card check is what pins it (a persistent-dd regression
/// reads ~0.04 T off the reference at n_embd 5120, the card test's 1e-3 T down bound's business).
float mma_row(int ty, const uint8_t* blk_row, const uint32_t* tab, const ActRow& a, int nblocks) {
    float row = 0.0f;
    for (int kb = 0; kb < nblocks; ++kb) {
        const uint8_t* wb = blk_row + (size_t) (kb >> 3) * mma::block_bytes(ty);
        const int ib = kb & 7;
        mma::Sc s;
        mma::scales(ty, wb, ib, s);
        const int8_t* q = a.q.data() + (size_t) kb * 32;
        int lo = 0, hi = 0, sl = 0, sh = 0;
        for (int t = 0; t < 16; ++t) {
            lo += mma::code_at(ty, wb, tab, 32 * ib + t) * (int) q[t];
            sl += q[t];
        }
        for (int t = 16; t < 32; ++t) {
            hi += mma::code_at(ty, wb, tab, 32 * ib + t) * (int) q[t];
            sh += q[t];
        }
        const float v = mma::step(ty, s, lo, hi, sl, sh);
        row = mma::fadd_no_fma(row, mma::fmul_no_fma(a.d[kb], v));
    }
    return row;
}

/// sub_dot's per-chunk expression (ds4_iq.cu's), then the canonical lane-strided call loop + lanes_sum's xor
/// butterfly: 32 lanes, each summing its sub-blocks' dx * sub_dot in ascending k, then the 16/8/4/2/1 butterfly.
float canon_row(int ty, const uint8_t* blk_row, const uint32_t* tab, const ActRow& a, int nblocks) {
    float v[32];
    for (int lane = 0; lane < 32; ++lane) {
        float s = 0.0f;
        for (int kb = lane; kb < nblocks; kb += 32) {
            const uint8_t* wb = blk_row + (size_t) (kb >> 3) * mma::block_bytes(ty);
            const int ib = kb & 7;
            mma::Sc sc;
            mma::scales(ty, wb, ib, sc);
            const int8_t* q = a.q.data() + (size_t) kb * 32;
            int lo = 0, hi = 0, sl = 0, sh = 0;
            for (int t = 0; t < 16; ++t) {
                lo += mma::code_at(ty, wb, tab, 32 * ib + t) * (int) q[t];
                sl += q[t];
            }
            for (int t = 16; t < 32; ++t) {
                hi += mma::code_at(ty, wb, tab, 32 * ib + t) * (int) q[t];
                sh += q[t];
            }
            const float dot = mma::step(ty, sc, lo, hi, sl, sh);
            s = mma::fadd_no_fma(s, mma::fmul_no_fma(a.d[kb], dot));
        }
        v[lane] = s;
    }
    for (int o = 16; o > 0; o >>= 1) {
        float w[32];
        for (int lane = 0; lane < 32; ++lane) w[lane] = mma::fadd_no_fma(v[lane], v[lane ^ o]);
        std::memcpy(v, w, sizeof(v));
    }
    return v[0];
}

/// The row's real sum S and the rounding bound T: the dequantized weights (ggml's dequantize_row_*) against the
/// dequantized activations (d x code), in double.
void row_sums(int ty, const uint8_t* blk_row, const ActRow& a, int nblocks, double& S, double& T) {
    const int NB = nblocks / 8;
    float wv[256];
    S = 0.0;
    T = 0.0;
    for (int b = 0; b < NB; ++b) {
        alignas(16) uint8_t ab[256];
        std::memcpy(ab, blk_row + (size_t) b * mma::block_bytes(ty), (size_t) mma::block_bytes(ty));
        dequant_ggml(ty, ab, wv);
        for (int v = 0; v < 256; ++v) {
            const int vv = b * 256 + v;
            const float d8 = a.d[vv / 32];
            const float av = d8 * (float) (int8_t) a.q[vv];
            const double pr = (double) av * (double) wv[v];
            S += pr;
            T += std::fabs(pr);
        }
    }
}

}  // namespace

int main() {
    std::mt19937 rng(20261215u);
    int nblk = 0, nrow = 0;
    double worst = 0.0;
    size_t tol_bad = 0, tol_n = 0;

    // (1) structure + (2) fragments over random blocks, every kind
    for (int t = 0; t < 2000; ++t) {
        for (int ki = 0; ki < NK; ++ki) {
            alignas(16) uint8_t blk[256];
            random_block(blk, kTy[ki], rng);
            const std::vector<uint32_t> tab = make_tab(kTy[ki]);
            check_structure(ki, kTy[ki], blk, tab.data());
            check_frags(ki, kTy[ki], blk, tab.data());
            ++nblk;
        }
    }
    for (int ki = 0; ki < NK; ++ki) {
        char buf[80];
        std::snprintf(buf, sizeof(buf), "structure %s (code_at x scales == ggml dequant)", kName[ki]);
        report(buf, g_struct_bad[ki], g_struct_n[ki]);
        std::snprintf(buf, sizeof(buf), "fragments %s (frag == four code_at packed)", kName[ki]);
        report(buf, g_frag_bad[ki], g_frag_n[ki]);
    }

    // (3) exactness + (4) tolerance over full rows: the gate/up width (n_embd 5120) and the down width (n_ff 2304)
    const int kRw[6][2] = {{5120, 2304}, {5120, 2304}, {5120, 2304}, {5120, 2304}, {5120, 2304}, {5120, 2304}};
    for (int ki = 0; ki < NK; ++ki) {
        const int ty = kTy[ki];
        const std::vector<uint32_t> tab = make_tab(ty);
        for (int r = 0; r < 2; ++r) {
            const int rw = kRw[ki][r];
            const int nblocks = rw / 32;
            const int NB = rw / 256;
            for (int t = 0; t < 40; ++t) {
                std::vector<uint8_t> blk_row((size_t) NB * mma::block_bytes(ty));
                for (int b = 0; b < NB; ++b) random_block(blk_row.data() + (size_t) b * mma::block_bytes(ty), ty, rng);
                const ActRow a = random_row(rng, nblocks);
                check_exactness(ki, ty, blk_row.data(), tab.data(), a, nblocks);
                const float m = mma_row(ty, blk_row.data(), tab.data(), a, nblocks);
                const float c = canon_row(ty, blk_row.data(), tab.data(), a, nblocks);
                double S, T;
                row_sums(ty, blk_row.data(), a, nblocks, S, T);
                if (std::getenv("SM75_DBG"))
                    std::fprintf(stderr, "DBG %s rw %d iter %d: mma %.9g canon %.9g ref %.9g T %.9g\n", kName[ki], rw,
                                 t, m, c, S, T);
                ++tol_n;
                const double bound = 1e-3 * T + 1e-9;
                const double rbound = 3e-4 * T + 1e-9;
                if (std::fabs((double) m - (double) c) > bound || std::fabs((double) m - S) > rbound ||
                    std::fabs((double) c - S) > rbound) {
                    if (tol_bad < 3)
                        std::fprintf(stderr, "%s rw %d iter %d: mma %.9g canon %.9g ref %.9g (T %.9g)\n", kName[ki], rw,
                                     t, m, c, S, T);
                    ++tol_bad;
                }
                if (T > 0) worst = std::fmax(worst, std::fabs((double) m - (double) c) / T);
                ++nrow;
            }
        }
        char buf[80];
        std::snprintf(buf, sizeof(buf), "exactness %s (|s0*lo+s1*hi|,|lo|,|hi|,|sl|,|sh| < 2^24)", kName[ki]);
        report(buf, g_exact_bad[ki], g_exact_n[ki]);
    }
    report("tolerance (mma vs canonical vs double reference)", tol_bad, tol_n);

    if (g_fail) {
        std::printf("ds4_sm75_mma_test: FAIL (%d checks failed)\n", g_fail);
        return 1;
    }
    std::printf("ds4_sm75_mma_test: OK (%d random blocks x %d kinds: structure + fragments, %d full rows x 2 widths: "
                "exactness + the mma/canonical/reference bounds; worst |mma - canon| / T = %.3g)\n",
                nblk, NK, nrow, worst);
    return 0;
}