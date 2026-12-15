// tests/ds4_iq_mma_test.cu - SAGUARO_DS4_EXPERT_MMA's GPU parity test: the INT8 tensor-core expert path (ds4_iq.cu's
// mma_kernel, through iq::gate_up / iq::down under set_sm75_mma) against the staged dp4a kernels and a host double
// reference on a decode window's grouped experts.  A window's 4 groups of 20 / 8 / 4 / 1 entries (33; the window's
// e = t * 8 + i, entry e's input row e >> 3), the groups of >= SAGUARO_DS4_EXPERT_MMA_MIN's default 8 on the mma
// path, the smaller on dp4a - one call serving the whole mix, as the engine's.  The six types at (n_embd, n_ff)
// (512, 256), IQ2_XXS also at (5120, 2304), the DS4 shape.  Four checks: the mma path's launches counted
// (sm75_mma_taken: +2 per on pair, 0 per off pair); the small groups' h / part bits kept exactly (the dp4a kernels
// undisturbed by the mma's presence); and the big groups' gate / up and down sums against a double reference of the
// same real sums - the dequantized weights (value_of, pinned against ggml's dequantize_row_* bit for bit by
// tests/ds4_sm75_mma_test.cpp) times the dequantized q8 activations (ds4_gguf.cu's q8_quant_block's), gate / up
// through the limit-0 SwiGLU's reference, down direct - within the header's non-bitwise float step's bounds (the
// CPU test measured |mma - canon| / T = 8.55e-08; these bounds carry 1e-2 T_g T_u and 1e-3 T).  (Needs a GPU, no
// model; built by name - the manager's card check.  Skips clean without one or below compute capability 7.5.)
#include "../src/ds4/ds4_iq.cuh"
#include "../src/ds4/ds4_sm75_mma.hpp"

// (the grid tables as host arrays - the mode tests/ds4_sm75_mma_test.cpp reads them in; ds4_iq.cu's own TU takes
// ggml-common.h's CUDA mode, the tables static per TU, no clash)
#define GGML_COMMON_DECL_CPP
#define GGML_COMMON_IMPL_SYCL
#include "ggml-common.h"

#include <cuda_runtime.h>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

namespace mma = maya::ds4::gguf::iq::sm75mma;
namespace iq = maya::ds4::gguf::iq;

namespace {

constexpr int NK = 6;
const int kTy[NK] = {iq::kIQ2_XXS, iq::kIQ2_XS, iq::kIQ2_S, iq::kIQ3_XXS, iq::kQ2_K, iq::kIQ1_S};
const char* kName[NK] = {"IQ2_XXS", "IQ2_XS", "IQ2_S", "IQ3_XXS", "Q2_K", "IQ1_S"};

int g_fail = 0;

#define CU(call)                                                               \
    do {                                                                       \
        const cudaError_t e_ = (call);                                         \
        if (e_ != cudaSuccess) {                                               \
            std::fprintf(stderr, "CUDA error %s at line %d: %s\n", #call,      \
                         __LINE__, cudaGetErrorString(e_));                    \
            std::exit(1);                                                      \
        }                                                                      \
    } while (0)

uint16_t rd16(const uint8_t* p) {
    uint16_t v;
    std::memcpy(&v, p, 2);
    return v;
}
float f16(uint16_t h) { return mma::h2f16(h); }   // the header's host fp16 decode (verified exact)

// the grid table as the kernels load it into shared memory (u32 words; the .cu's load_tab)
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

uint16_t rnd_h(std::mt19937& rng) {   // a finite, normal fp16 of a moderate scale (d ~ 2^-7..2^2: the sums stay far
                                      // from float's range, no inf/NaN/subnormal weight scales)
    std::uniform_int_distribution<int> exp_(8, 17), man(0, 1023), sgn(0, 1);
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

/// The value's float (the CPU test's value_of: code_at's code with the header's scale expressions - pinned against
/// ggml's dequantize_row_* bit for bit by tests/ds4_sm75_mma_test.cpp's structure check).  Value v (0..255) of the
/// block.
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

// q8_quant_block's rules over an F32 row (the down's input h, as win_experts rounds it)
void quant_row(const float* h, int n, std::vector<int8_t>& q, std::vector<float>& d) {
    const int nb = n / 32;
    q.assign((size_t) nb * 32, 0);
    d.assign(nb, 0.0f);
    for (int b = 0; b < nb; ++b) {
        const float* x = h + (size_t) b * 32;
        float am = 0.0f;
        for (int i = 0; i < 32; ++i) am = std::fmax(am, std::fabs(x[i]));
        const float sc = am / 127.0f;
        d[b] = sc;
        for (int i = 0; i < 32; ++i) q[(size_t) b * 32 + i] = (int8_t) (am > 0.0f ? std::lrint(x[i] / sc) : 0);
    }
}

double silu_ref(double g) { return g / (1.0 + std::exp(-g)); }   // the limit-0 SwiGLU's gate factor

// one (type, geometry) case: the window's 4 groups of 20 / 8 / 4 / 1 entries, the mma path off then on
void run_case(int ki, int ty, int n_embd, int n_ff) {
    const char* nm = kName[ki];
    std::mt19937 rng(20261215u + 7919u * (unsigned) (ki + 1) + 104729u * (unsigned) n_embd);
    const int bb = mma::block_bytes(ty);
    const size_t rb_g = (size_t) (n_embd / 256) * bb;   // a gate / up row
    const size_t rb_d = (size_t) (n_ff / 256) * bb;     // a down row
    const size_t tr_u = (size_t) n_ff * rb_g, tr_d = 2 * tr_u;
    const size_t blob_sz = tr_d + (size_t) n_embd * rb_d;

    // the window: 4 groups (one expert each), a window's grp_start / grp_ent, 33 entries, entry e's input row
    // e >> 3 (5 rows); the sizes straddle SAGUARO_DS4_EXPERT_MMA_MIN's default 8 - groups 0 and 1 on the mma,
    // groups 2 and 3 on dp4a
    const int grp_start[5] = {0, 20, 28, 32, 33};
    int grp_ent[33];
    for (int i = 0; i < 33; ++i) grp_ent[i] = i;
    const int ng = 4, ne_max = 20, entries = 33;

    // the blobs: every group's own expert (gate / up n_ff rows, down n_embd rows), random blocks
    std::vector<std::vector<uint8_t>> blobs(ng);
    for (int g = 0; g < ng; ++g) {
        blobs[g].assign(blob_sz, 0);
        for (size_t role = 0; role < 3; ++role) {
            const int rows = role == 2 ? n_embd : n_ff;
            const size_t rb = role == 2 ? rb_d : rb_g;
            const size_t tr = role == 0 ? 0 : (role == 1 ? tr_u : tr_d);
            for (int r = 0; r < rows; ++r)
                for (int b = 0; b < (int) (rb / bb); ++b)
                    random_block(blobs[g].data() + tr + (size_t) r * rb + (size_t) b * bb, ty, rng);
        }
    }

    // the entries' input rows (x): 5 q8 rows of n_embd
    std::vector<ActRow> xrow(5);
    for (int i = 0; i < 5; ++i) xrow[i] = random_row(rng, n_embd / 32);

    // the device: the blobs (one buffer, grp_ptr per group), the groups' metadata, the activations, the outputs
    unsigned char* d_blobs = nullptr;
    unsigned long long* d_grp_ptr = nullptr;
    int *d_grp_start = nullptr, *d_grp_ent = nullptr, *d_ng = nullptr;
    int8_t *d_xq = nullptr;
    float* d_xd = nullptr;
    float *d_h0 = nullptr, *d_h1 = nullptr, *d_part0 = nullptr, *d_part1 = nullptr;
    int8_t* d_hq = nullptr;
    float* d_hd = nullptr;
    auto cleanup = [&] {
        cudaFree(d_blobs);
        cudaFree(d_grp_ptr);
        cudaFree(d_grp_start);
        cudaFree(d_grp_ent);
        cudaFree(d_ng);
        cudaFree(d_xq);
        cudaFree(d_xd);
        cudaFree(d_h0);
        cudaFree(d_h1);
        cudaFree(d_part0);
        cudaFree(d_part1);
        cudaFree(d_hq);
        cudaFree(d_hd);
    };
    CU(cudaMalloc(&d_blobs, (size_t) ng * blob_sz));
    for (int g = 0; g < ng; ++g)
        CU(cudaMemcpy(d_blobs + (size_t) g * blob_sz, blobs[g].data(), blob_sz, cudaMemcpyHostToDevice));
    std::vector<unsigned long long> grp_ptr(ng);
    for (int g = 0; g < ng; ++g) grp_ptr[g] = (unsigned long long) (uintptr_t) (d_blobs + (size_t) g * blob_sz);
    CU(cudaMalloc(&d_grp_ptr, (size_t) ng * sizeof(unsigned long long)));
    CU(cudaMemcpy(d_grp_ptr, grp_ptr.data(), (size_t) ng * sizeof(unsigned long long), cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_grp_start, 5 * sizeof(int)));
    CU(cudaMemcpy(d_grp_start, grp_start, 5 * sizeof(int), cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_grp_ent, (size_t) entries * sizeof(int)));
    CU(cudaMemcpy(d_grp_ent, grp_ent, (size_t) entries * sizeof(int), cudaMemcpyHostToDevice));
    const int ng_h = ng;
    CU(cudaMalloc(&d_ng, sizeof(int)));
    CU(cudaMemcpy(d_ng, &ng_h, sizeof(int), cudaMemcpyHostToDevice));
    std::vector<int8_t> xqh((size_t) 5 * n_embd);
    std::vector<float> xdh((size_t) 5 * (n_embd / 32));
    for (int i = 0; i < 5; ++i) {
        std::memcpy(xqh.data() + (size_t) i * n_embd, xrow[i].q.data(), (size_t) n_embd);
        std::memcpy(xdh.data() + (size_t) i * (n_embd / 32), xrow[i].d.data(), (size_t) (n_embd / 32) * sizeof(float));
    }
    CU(cudaMalloc(&d_xq, (size_t) 5 * n_embd));
    CU(cudaMemcpy(d_xq, xqh.data(), (size_t) 5 * n_embd, cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_xd, (size_t) 5 * (n_embd / 32) * sizeof(float)));
    CU(cudaMemcpy(d_xd, xdh.data(), (size_t) 5 * (n_embd / 32) * sizeof(float), cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_h0, (size_t) entries * n_ff * sizeof(float)));
    CU(cudaMalloc(&d_h1, (size_t) entries * n_ff * sizeof(float)));
    CU(cudaMalloc(&d_part0, (size_t) entries * n_embd * sizeof(float)));
    CU(cudaMalloc(&d_part1, (size_t) entries * n_embd * sizeof(float)));
    CU(cudaMalloc(&d_hq, (size_t) entries * n_ff));
    CU(cudaMalloc(&d_hd, (size_t) entries * (n_ff / 32) * sizeof(float)));

    iq::Args a{};
    a.grp_ptr = d_grp_ptr;
    a.grp_start = d_grp_start;
    a.grp_ent = d_grp_ent;
    a.n_groups = d_ng;
    a.tr[0] = 0;
    a.tr[1] = tr_u;
    a.tr[2] = tr_d;
    a.n_embd = n_embd;
    a.n_ff = n_ff;
    a.limit = 0.0f;   // (the limit-0 SwiGLU: silu(g) u, the reference unambiguous)
    a.xq = d_xq;
    a.xd = d_xd;
    a.tg = ty;
    a.td = ty;
    a.act = iq::kActSwiglu;
    a.tu = 0;
    a.pexp = 0;
    a.mma_min = 0;

    // the dp4a path first (the switch off): h0, then its q8 quantization - the down's input on both arms
    iq::set_sm75_mma(0);
    a.h = d_h0;
    a.part = d_part0;
    if (!iq::gate_up(a, ng, ne_max, 0)) {
        std::fprintf(stderr, "%s (%d, %d): gate_up refused\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    std::vector<float> h0h((size_t) entries * n_ff);
    CU(cudaMemcpy(h0h.data(), d_h0, (size_t) entries * n_ff * sizeof(float), cudaMemcpyDeviceToHost));
    std::vector<int8_t> hqh((size_t) entries * n_ff);
    std::vector<float> hdh((size_t) entries * (n_ff / 32));
    {
        std::vector<int8_t> q;
        std::vector<float> d;
        for (int e = 0; e < entries; ++e) {
            quant_row(h0h.data() + (size_t) e * n_ff, n_ff, q, d);
            std::memcpy(hqh.data() + (size_t) e * n_ff, q.data(), (size_t) n_ff);
            std::memcpy(hdh.data() + (size_t) e * (n_ff / 32), d.data(), (size_t) (n_ff / 32) * sizeof(float));
        }
    }
    CU(cudaMemcpy(d_hq, hqh.data(), (size_t) entries * n_ff, cudaMemcpyHostToDevice));
    CU(cudaMemcpy(d_hd, hdh.data(), (size_t) entries * (n_ff / 32) * sizeof(float), cudaMemcpyHostToDevice));
    a.hq = d_hq;
    a.hd = d_hd;
    if (!iq::down(a, ng, ne_max, 0)) {
        std::fprintf(stderr, "%s (%d, %d): down refused\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    std::vector<float> part0h((size_t) entries * n_embd);
    CU(cudaMemcpy(part0h.data(), d_part0, (size_t) entries * n_embd * sizeof(float), cudaMemcpyDeviceToHost));

    // the mma path (the switch on): the same calls, the counter proving the launches took it
    const unsigned long long t0 = iq::sm75_mma_taken();
    iq::set_sm75_mma(1);
    a.h = d_h1;
    if (!iq::gate_up(a, ng, ne_max, 0)) {
        std::fprintf(stderr, "%s (%d, %d): gate_up refused (on)\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    a.part = d_part1;
    if (!iq::down(a, ng, ne_max, 0)) {
        std::fprintf(stderr, "%s (%d, %d): down refused (on)\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    const unsigned long long t1 = iq::sm75_mma_taken();
    std::vector<float> h1h((size_t) entries * n_ff);
    CU(cudaMemcpy(h1h.data(), d_h1, (size_t) entries * n_ff * sizeof(float), cudaMemcpyDeviceToHost));
    std::vector<float> part1h((size_t) entries * n_embd);
    CU(cudaMemcpy(part1h.data(), d_part1, (size_t) entries * n_embd * sizeof(float), cudaMemcpyDeviceToHost));

    // (1) the launches: the on pair took the mma path twice (gate_up + down)
    bool bad = t1 - t0 != 2;
    if (bad) std::fprintf(stderr, "%s (%d, %d): sm75_mma_taken +%llu, want 2\n", nm, n_embd, n_ff, t1 - t0);

    // (2) the small groups' bits: entries 28..32 (the groups of 4 and 1) - the dp4a kernels undisturbed
    size_t small_bad = 0, small_n = 0;
    for (int e = 28; e < entries; ++e)
        for (int r = 0; r < n_ff; ++r) {
            ++small_n;
            if (std::memcmp(&h1h[(size_t) e * n_ff + r], &h0h[(size_t) e * n_ff + r], sizeof(float)) != 0) ++small_bad;
        }
    for (int e = 28; e < entries; ++e)
        for (int r = 0; r < n_embd; ++r) {
            ++small_n;
            if (std::memcmp(&part1h[(size_t) e * n_embd + r], &part0h[(size_t) e * n_embd + r], sizeof(float)) != 0)
                ++small_bad;
        }
    if (small_bad) {
        std::fprintf(stderr, "%s (%d, %d): %zu of %zu small-group values differ\n", nm, n_embd, n_ff, small_bad,
                     small_n);
        bad = true;
    }

    // (3) the big groups' sums against the double reference: entries 0..27 (groups 0 and 1, on the mma), three rows
    // each of h and part; gate / up through the limit-0 SwiGLU's reference, down direct; each of the arm's value,
    // the other arm's and the reference's within the bound
    const std::vector<uint32_t> tab = make_tab(ty);
    const int rows_h[3] = {0, n_ff / 2, n_ff - 1};
    const int rows_p[3] = {0, n_embd / 2, n_embd - 1};
    double worst_gu = 0.0, worst_dn = 0.0;
    size_t ref_bad = 0, ref_n = 0;
    for (int e = 0; e < 28; ++e) {
        const int g = e < 20 ? 0 : 1;
        const uint8_t* blob = blobs[g].data();
        const ActRow& xr = xrow[e >> 3];
        for (int ri = 0; ri < 3; ++ri) {
            const int r = rows_h[ri];
            double Sg = 0.0, Tg = 0.0, Su = 0.0, Tu = 0.0;
            for (int v = 0; v < n_embd; ++v) {
                const float wg = value_of(ty, blob + (size_t) r * rb_g + (size_t) (v / 256) * bb, tab.data(),
                                          v % 256);
                const float wu = value_of(ty, blob + tr_u + (size_t) r * rb_g + (size_t) (v / 256) * bb, tab.data(),
                                          v % 256);
                const double av = (double) xr.d[v / 32] * (double) (int8_t) xr.q[v];
                Sg += (double) wg * av;
                Tg += std::fabs((double) wg * av);
                Su += (double) wu * av;
                Tu += std::fabs((double) wu * av);
            }
            const double Sh = silu_ref(Sg) * Su;
            const double bound = 1e-2 * Tg * Tu + 1e-6 * (std::fabs(Sh) + 1.0);
            const float h0v = h0h[(size_t) e * n_ff + r], h1v = h1h[(size_t) e * n_ff + r];
            const double errs[3] = {std::fabs((double) h1v - (double) h0v), std::fabs((double) h1v - Sh),
                                    std::fabs((double) h0v - Sh)};
            for (int i = 0; i < 3; ++i) {
                ++ref_n;
                worst_gu = std::fmax(worst_gu, errs[i] / bound);
                if (errs[i] > bound) {
                    ++ref_bad;
                    bad = true;
                    if (ref_bad <= 3)
                        std::fprintf(stderr, "%s (%d, %d) e %d r %d: h %.9g vs %.9g / ref %.9g (bound %.9g)\n", nm,
                                     n_embd, n_ff, e, r, h1v, h0v, Sh, bound);
                }
            }
        }
        for (int ri = 0; ri < 3; ++ri) {
            const int r = rows_p[ri];
            double Sp = 0.0, Tp = 0.0;
            for (int v = 0; v < n_ff; ++v) {
                const float w = value_of(ty, blob + tr_d + (size_t) r * rb_d + (size_t) (v / 256) * bb, tab.data(),
                                         v % 256);
                const double av = (double) hdh[(size_t) e * (n_ff / 32) + v / 32] * (double) (int8_t) hqh[(size_t) e * n_ff + v];
                Sp += (double) w * av;
                Tp += std::fabs((double) w * av);
            }
            const double bound = 1e-3 * Tp + 1e-9;
            const float p0v = part0h[(size_t) e * n_embd + r], p1v = part1h[(size_t) e * n_embd + r];
            const double errs[3] = {std::fabs((double) p1v - (double) p0v), std::fabs((double) p1v - Sp),
                                    std::fabs((double) p0v - Sp)};
            for (int i = 0; i < 3; ++i) {
                ++ref_n;
                worst_dn = std::fmax(worst_dn, errs[i] / bound);
                if (errs[i] > bound) {
                    ++ref_bad;
                    bad = true;
                    if (ref_bad <= 3)
                        std::fprintf(stderr, "%s (%d, %d) e %d r %d: part %.9g vs %.9g / ref %.9g (bound %.9g)\n", nm,
                                     n_embd, n_ff, e, r, p1v, p0v, Sp, bound);
                }
            }
        }
    }

    cleanup();
    if (bad) ++g_fail;
    std::printf("%-8s (%5d, %5d): %s  taken +%llu  small bits %zu of %zu differ  ref %zu of %zu exceed  "
                "worst |.|/bound: gu %.3g dn %.3g\n",
                nm, n_embd, n_ff, bad ? "FAIL" : "ok  ", t1 - t0, small_bad, small_n, ref_bad, ref_n, worst_gu,
                worst_dn);
}

}  // namespace

int main() {
    int ndev = 0;
    if (cudaGetDeviceCount(&ndev) != cudaSuccess || ndev == 0) {
        std::printf("ds4_iq_mma_test: no CUDA device - skipping\n");
        return 0;
    }
    int major = 0, minor = 0;
    (void) cudaDeviceGetAttribute(&major, cudaDevAttrComputeCapabilityMajor, 0);
    (void) cudaDeviceGetAttribute(&minor, cudaDevAttrComputeCapabilityMinor, 0);
    if (major < 7 || (major == 7 && minor < 5)) {
        std::printf("ds4_iq_mma_test: CUDA0 (compute capability %d.%d) below sm_75 - skipping\n", major, minor);
        return 0;
    }
    setenv("SAGUARO_DS4_EXPERT_MMA_MIN", "8", 1);   // (the group mix of 20 / 8 / 4 / 1 assumes the default 8)
    for (int ki = 0; ki < NK; ++ki) run_case(ki, kTy[ki], 512, 256);
    run_case(0, kTy[0], 5120, 2304);   // IQ2_XXS at the DS4 shape
    if (g_fail) {
        std::printf("ds4_iq_mma_test: FAIL (%d cases failed)\n", g_fail);
        return 1;
    }
    std::printf("ds4_iq_mma_test: OK (%d cases - the six types at (512, 256), IQ2_XXS also at (5120, 2304): the "
                "mma path's launches counted, the small groups' bits kept, the big groups' sums within the bounds)\n",
                NK + 1);
    return 0;
}