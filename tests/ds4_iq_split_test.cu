// tests/ds4_iq_split_test.cu - SAGUARO_DS4_KQ_SPLIT's GPU parity test (PLAN-ds4-decode-once-experts item 3, the
// iq_multi_parity KQL arm's shape): the decode experts' family's decode-once dispatch (iq::gate_up / iq::down under
// set_kq_split(-1) / (1), the window's NE = 4 / 8 / 16 entries a pass, each weight sub-block decoded once for the
// group) against the per-entry baseline the switch's =0 pins (gate_up_kernel<T, 1> / down_kernel<T, 1>, the same
// instantiations the T = 1 token path runs), on a decode window's grouped experts.  A window of 8 tokens x 4 picks
// = 32 entries in 4 groups of 12 / 9 / 7 / 4 (the window's e = t * 8 + i with k = 4's picks on slots 0..3, entry
// e's input row e >> 3 - 8 token rows; the group sizes a window's router spreads over 4 experts, straddling the
// NE steps), one expert a group, the 1214 UD-IQ2_XXS pack's four gated types (IQ2_XXS, IQ2_XS, Q2_K, IQ3_XXS) at
// (n_embd, n_ff) (512, 256), IQ2_XXS also at (5120, 2304), the DS4 shape.  Three checks: the pin's launches
// counted (kq_split_taken: +2 per pinned pair - gate_up + down - 0 per shipped pair); the shipped dispatch's h /
// part bit for bit against a host double reference of the same real sums (the weights decoded through the kernels'
// own decode_values - ggml's dequantize_row_* values, pinned bit for bit by ds4_iq_host_test - times the
// dequantized q8 activations, gate / up through the limit-0 SwiGLU's reference, down direct; the bound 1e-2 T_g T_u
// + 1e-6 (|S_h| + 1) gate / up, 1e-3 T down); and the pinned arm's h / part bit for bit against the shipped arm's
// - the switch changes the launches, never the bits (every entry's accumulator chain is independent of NE; the
// tree's WinArgs contract, ds4_model.cu:18015-18017).  (Needs a GPU, no model; built by name - the manager's card
// check.  Skips clean without one.)
#include "../src/ds4/ds4_iq.cuh"

// (the low-bit types' reference values: ggml's own dequantize_row_* - the header ds4_gguf_test reads them through;
// the ggml library comes from maya_kernels_cpu's PUBLIC ggml link)
#include "ggml.h"

#include <cuda_runtime.h>
#include <cuda_fp16.h>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

namespace iq = maya::ds4::gguf::iq;

namespace {

constexpr int NK = 4;
const int kTy[NK] = {iq::kIQ2_XXS, iq::kIQ2_XS, iq::kQ2_K, iq::kIQ3_XXS};
const char* kName[NK] = {"IQ2_XXS", "IQ2_XS", "Q2_K", "IQ3_XXS"};

// the window: 8 tokens x 4 picks, the groups of 12 / 9 / 7 / 4 (entry e = t * 8 + i, i < 4; input row e >> 3)
constexpr int kTok = 8, kPicks = 4, kEnt = kTok * kPicks, kNg = 4;
const int kGrpStart[kNg + 1] = {0, 12, 21, 28, 32};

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

// random blocks of a type: random bytes, the block scales small normal values (ds4_gguf_test's q_rand's shape)
std::vector<uint8_t> q_rand(int type, int n, int k, std::mt19937& rng) {
    const size_t rb = iq::row_bytes(type, k), bb = (size_t) iq::block_bytes(type);
    std::vector<uint8_t> w(rb * n);
    std::uniform_int_distribution<int> byte_(0, 255);
    for (auto& v : w) v = (uint8_t) byte_(rng);
    std::uniform_real_distribution<float> u(0.001f, 0.003f);
    auto put = [&](size_t at, float f) {
        __half h = __float2half(f);
        std::memcpy(&w[at], &h, 2);
    };
    for (size_t o = 0; o < w.size(); o += bb) {
        const float d = u(rng);
        switch (type) {
            case iq::kQ2_K:
                put(o + 80, d), put(o + 82, 0.5f * d);
                break;
            default:
                put(o, d);
                break;
        }
    }
    return w;
}

// a q8 activation row: 32-value blocks of int8 codes + their F32 scales, q8_quant_block's rules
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

// one (type, geometry) case: the window's 4 groups, the shipped dispatch then the pinned one
void run_case(int ki, int ty, int n_embd, int n_ff) {
    const char* nm = kName[ki];
    std::mt19937 rng(20261215u + 7919u * (unsigned) (ki + 1) + 104729u * (unsigned) n_embd);
    const size_t rb = iq::row_bytes(ty, n_embd);   // a gate / up row (k = n_embd)
    const size_t rb_d = iq::row_bytes(ty, n_ff);   // a down row (k = n_ff)
    const size_t tr_u = (size_t) n_ff * rb, tr_d = 2 * tr_u;
    const size_t blob_sz = tr_d + (size_t) n_embd * rb_d;

    // the blobs: every group's own expert (gate / up n_ff rows, down n_embd rows), random blocks
    std::vector<std::vector<uint8_t>> blobs(kNg);
    for (int g = 0; g < kNg; ++g) {
        blobs[g].assign(blob_sz, 0);
        for (size_t role = 0; role < 3; ++role) {
            const int rows = role == 2 ? n_embd : n_ff;
            const size_t rbo = role == 2 ? rb_d : rb;
            const size_t tr = role == 0 ? 0 : (role == 1 ? tr_u : tr_d);
            const std::vector<uint8_t> w = q_rand(ty, rows, role == 2 ? n_ff : n_embd, rng);
            for (int r = 0; r < rows; ++r)
                std::memcpy(blobs[g].data() + tr + (size_t) r * rbo, w.data() + (size_t) r * rbo, rbo);
        }
    }

    // the entries: group g's are the window's entries [kGrpStart[g], kGrpStart[g + 1])
    std::vector<int> grp_ent(kEnt);
    for (int i = 0; i < kEnt; ++i) grp_ent[i] = i;

    // the entries' input rows (x): kTok q8 rows of n_embd (the window's tokens)
    std::vector<ActRow> xrow(kTok);
    for (int i = 0; i < kTok; ++i) xrow[i] = random_row(rng, n_embd / 32);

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
    CU(cudaMalloc(&d_blobs, (size_t) kNg * blob_sz));
    for (int g = 0; g < kNg; ++g)
        CU(cudaMemcpy(d_blobs + (size_t) g * blob_sz, blobs[g].data(), blob_sz, cudaMemcpyHostToDevice));
    std::vector<unsigned long long> grp_ptr(kNg);
    for (int g = 0; g < kNg; ++g) grp_ptr[g] = (unsigned long long) (uintptr_t) (d_blobs + (size_t) g * blob_sz);
    CU(cudaMalloc(&d_grp_ptr, (size_t) kNg * sizeof(unsigned long long)));
    CU(cudaMemcpy(d_grp_ptr, grp_ptr.data(), (size_t) kNg * sizeof(unsigned long long), cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_grp_start, (kNg + 1) * sizeof(int)));
    CU(cudaMemcpy(d_grp_start, kGrpStart, (kNg + 1) * sizeof(int), cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_grp_ent, (size_t) kEnt * sizeof(int)));
    CU(cudaMemcpy(d_grp_ent, grp_ent.data(), (size_t) kEnt * sizeof(int), cudaMemcpyHostToDevice));
    const int ng_h = kNg;
    CU(cudaMalloc(&d_ng, sizeof(int)));
    CU(cudaMemcpy(d_ng, &ng_h, sizeof(int), cudaMemcpyHostToDevice));
    std::vector<int8_t> xqh((size_t) kTok * n_embd);
    std::vector<float> xdh((size_t) kTok * (n_embd / 32));
    for (int i = 0; i < kTok; ++i) {
        std::memcpy(xqh.data() + (size_t) i * n_embd, xrow[i].q.data(), (size_t) n_embd);
        std::memcpy(xdh.data() + (size_t) i * (n_embd / 32), xrow[i].d.data(), (size_t) (n_embd / 32) * sizeof(float));
    }
    CU(cudaMalloc(&d_xq, (size_t) kTok * n_embd));
    CU(cudaMemcpy(d_xq, xqh.data(), (size_t) kTok * n_embd, cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_xd, (size_t) kTok * (n_embd / 32) * sizeof(float)));
    CU(cudaMemcpy(d_xd, xdh.data(), (size_t) kTok * (n_embd / 32) * sizeof(float), cudaMemcpyHostToDevice));
    CU(cudaMalloc(&d_h0, (size_t) kEnt * n_ff * sizeof(float)));
    CU(cudaMalloc(&d_h1, (size_t) kEnt * n_ff * sizeof(float)));
    CU(cudaMalloc(&d_part0, (size_t) kEnt * n_embd * sizeof(float)));
    CU(cudaMalloc(&d_part1, (size_t) kEnt * n_embd * sizeof(float)));
    CU(cudaMalloc(&d_hq, (size_t) kEnt * n_ff));
    CU(cudaMalloc(&d_hd, (size_t) kEnt * (n_ff / 32) * sizeof(float)));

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

    // the shipped dispatch first (the switch's environment's: unset or 1 - the decode-once side): h0, then its q8
    // quantization - the down's input on both arms
    iq::set_kq_split(-1);
    a.h = d_h0;
    a.part = d_part0;
    if (!iq::gate_up(a, kNg, kTok, 0)) {
        std::fprintf(stderr, "%s (%d, %d): gate_up refused\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    std::vector<float> h0h((size_t) kEnt * n_ff);
    CU(cudaMemcpy(h0h.data(), d_h0, (size_t) kEnt * n_ff * sizeof(float), cudaMemcpyDeviceToHost));
    std::vector<int8_t> hqh((size_t) kEnt * n_ff);
    std::vector<float> hdh((size_t) kEnt * (n_ff / 32));
    {
        std::vector<int8_t> q;
        std::vector<float> d;
        for (int e = 0; e < kEnt; ++e) {
            quant_row(h0h.data() + (size_t) e * n_ff, n_ff, q, d);
            std::memcpy(hqh.data() + (size_t) e * n_ff, q.data(), (size_t) n_ff);
            std::memcpy(hdh.data() + (size_t) e * (n_ff / 32), d.data(), (size_t) (n_ff / 32) * sizeof(float));
        }
    }
    CU(cudaMemcpy(d_hq, hqh.data(), (size_t) kEnt * n_ff, cudaMemcpyHostToDevice));
    CU(cudaMemcpy(d_hd, hdh.data(), (size_t) kEnt * (n_ff / 32) * sizeof(float), cudaMemcpyHostToDevice));
    a.hq = d_hq;
    a.hd = d_hd;
    if (!iq::down(a, kNg, kTok, 0)) {
        std::fprintf(stderr, "%s (%d, %d): down refused\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    std::vector<float> part0h((size_t) kEnt * n_embd);
    CU(cudaMemcpy(part0h.data(), d_part0, (size_t) kEnt * n_embd * sizeof(float), cudaMemcpyDeviceToHost));

    // the pinned arm (the switch's =0): the same calls, the counter proving the launches took the per-entry kernels
    const unsigned long long t0 = iq::kq_split_taken();
    iq::set_kq_split(0);
    a.h = d_h1;
    if (!iq::gate_up(a, kNg, kTok, 0)) {
        std::fprintf(stderr, "%s (%d, %d): gate_up refused (pinned)\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    a.part = d_part1;
    if (!iq::down(a, kNg, kTok, 0)) {
        std::fprintf(stderr, "%s (%d, %d): down refused (pinned)\n", nm, n_embd, n_ff);
        cleanup();
        ++g_fail;
        return;
    }
    CU(cudaDeviceSynchronize());
    const unsigned long long t1 = iq::kq_split_taken();
    std::vector<float> h1h((size_t) kEnt * n_ff);
    CU(cudaMemcpy(h1h.data(), d_h1, (size_t) kEnt * n_ff * sizeof(float), cudaMemcpyDeviceToHost));
    std::vector<float> part1h((size_t) kEnt * n_embd);
    CU(cudaMemcpy(part1h.data(), d_part1, (size_t) kEnt * n_embd * sizeof(float), cudaMemcpyDeviceToHost));

    // (1) the launches: the pinned pair took the per-entry kernels twice (gate_up + down); the shipped pair took
    //     neither (the decode-once dispatch is the default)
    bool bad = t1 - t0 != 2;
    if (bad) std::fprintf(stderr, "%s (%d, %d): kq_split_taken +%llu, want 2\n", nm, n_embd, n_ff, t1 - t0);

    // (2) the bits: the pinned arm's h / part equal the shipped arm's, every value (the switch changes the
    //     launches, never the answers)
    size_t bits_bad = 0, bits_n = 0;
    for (int e = 0; e < kEnt; ++e)
        for (int r = 0; r < n_ff; ++r) {
            ++bits_n;
            if (std::memcmp(&h1h[(size_t) e * n_ff + r], &h0h[(size_t) e * n_ff + r], sizeof(float)) != 0) ++bits_bad;
        }
    for (int e = 0; e < kEnt; ++e)
        for (int r = 0; r < n_embd; ++r) {
            ++bits_n;
            if (std::memcmp(&part1h[(size_t) e * n_embd + r], &part0h[(size_t) e * n_embd + r], sizeof(float)) != 0)
                ++bits_bad;
        }
    if (bits_bad) {
        std::fprintf(stderr, "%s (%d, %d): %zu of %zu values differ between the arms\n", nm, n_embd, n_ff, bits_bad,
                     bits_n);
        bad = true;
    }

    // (3) the shipped dispatch's sums against the double reference: every entry, three rows each of h and part;
    //     the weights decoded through the kernels' own decode_values (ggml's dequantize_row_* values), times the
    //     dequantized q8 activations, gate / up through the limit-0 SwiGLU's reference, down direct
    std::vector<float> wg((size_t) kNg * n_ff * n_embd), wu(wg.size()), wd((size_t) kNg * n_embd * n_ff);
    {
        uint8_t* d_w = nullptr;
        float* d_sub = nullptr;
        float* d_dummy = nullptr;
        CU(cudaMalloc(&d_dummy, (size_t) n_ff * n_embd * sizeof(float)));
        for (int g = 0; g < kNg; ++g) {
            // (the gate / up rows: one decode_values call - sub's first half the gate's, the second the up's)
            CU(cudaMalloc(&d_w, 2 * (size_t) n_ff * rb));
            CU(cudaMalloc(&d_sub, 2 * (size_t) n_ff * n_embd * sizeof(float)));
            for (int r = 0; r < n_ff; ++r) {
                CU(cudaMemcpy(d_w + (size_t) r * rb, blobs[g].data() + (size_t) r * rb, rb, cudaMemcpyHostToDevice));
                CU(cudaMemcpy(d_w + (size_t) (n_ff + r) * rb, blobs[g].data() + tr_u + (size_t) r * rb, rb,
                              cudaMemcpyHostToDevice));
            }
            if (!iq::decode_values(ty, d_w, n_embd, n_ff, d_sub, d_dummy, 0)) {
                std::fprintf(stderr, "%s (%d, %d): decode_values (group %d) refused\n", nm, n_embd, n_ff, g);
                cleanup();
                ++g_fail;
                return;
            }
            CU(cudaDeviceSynchronize());
            CU(cudaMemcpy(wg.data() + (size_t) g * n_ff * n_embd, d_sub, (size_t) n_ff * n_embd * sizeof(float),
                          cudaMemcpyDeviceToHost));
            CU(cudaMemcpy(wu.data() + (size_t) g * n_ff * n_embd, d_sub + (size_t) n_ff * n_embd,
                          (size_t) n_ff * n_embd * sizeof(float), cudaMemcpyDeviceToHost));
            cudaFree(d_w);
            cudaFree(d_sub);
            // (the down rows: one call, the values the down's dots take)
            CU(cudaMalloc(&d_w, (size_t) n_embd * rb_d));
            CU(cudaMalloc(&d_sub, (size_t) n_embd * n_ff * sizeof(float)));
            for (int r = 0; r < n_embd; ++r)
                CU(cudaMemcpy(d_w + (size_t) r * rb_d, blobs[g].data() + tr_d + (size_t) r * rb_d, rb_d,
                              cudaMemcpyHostToDevice));
            if (!iq::decode_values(ty, d_w, n_ff, n_embd, d_sub, d_dummy, 0)) {
                std::fprintf(stderr, "%s (%d, %d): decode_values down (group %d) refused\n", nm, n_embd, n_ff, g);
                cleanup();
                ++g_fail;
                return;
            }
            CU(cudaDeviceSynchronize());
            CU(cudaMemcpy(wd.data() + (size_t) g * n_embd * n_ff, d_sub, (size_t) n_embd * n_ff * sizeof(float),
                          cudaMemcpyDeviceToHost));
            cudaFree(d_w);
            cudaFree(d_sub);
        }
        cudaFree(d_dummy);
    }

    const int rows_h[3] = {0, n_ff / 2, n_ff - 1};
    const int rows_p[3] = {0, n_embd / 2, n_embd - 1};
    double worst_gu = 0.0, worst_dn = 0.0;
    size_t ref_bad = 0, ref_n = 0;
    for (int e = 0; e < kEnt; ++e) {
        int g = 0;
        while (kGrpStart[g + 1] <= e) ++g;
        const ActRow& xr = xrow[e >> 3];
        for (int ri = 0; ri < 3; ++ri) {
            const int r = rows_h[ri];
            double Sg = 0.0, Tg = 0.0, Su = 0.0, Tu = 0.0;
            for (int v = 0; v < n_embd; ++v) {
                const double av = (double) xr.d[v / 32] * (double) (int8_t) xr.q[v];
                const double pg = (double) wg[((size_t) g * n_ff + r) * n_embd + v] * av;
                const double pu = (double) wu[((size_t) g * n_ff + r) * n_embd + v] * av;
                Sg += pg;
                Tg += std::fabs(pg);
                Su += pu;
                Tu += std::fabs(pu);
            }
            const double Sh = silu_ref(Sg) * Su;
            const double bound = 1e-2 * Tg * Tu + 1e-6 * (std::fabs(Sh) + 1.0);
            const float h0v = h0h[(size_t) e * n_ff + r];
            const double err = std::fabs((double) h0v - Sh);
            ++ref_n;
            worst_gu = std::fmax(worst_gu, err / bound);
            if (err > bound) {
                ++ref_bad;
                bad = true;
                if (ref_bad <= 3)
                    std::fprintf(stderr, "%s (%d, %d) e %d r %d: h %.9g vs ref %.9g (bound %.9g)\n", nm, n_embd, n_ff,
                                 e, r, h0v, Sh, bound);
            }
        }
        for (int ri = 0; ri < 3; ++ri) {
            const int r = rows_p[ri];
            double Sp = 0.0, Tp = 0.0;
            for (int v = 0; v < n_ff; ++v) {
                const double av =
                    (double) hdh[(size_t) e * (n_ff / 32) + v / 32] * (double) (int8_t) hqh[(size_t) e * n_ff + v];
                const double pp = (double) wd[((size_t) g * n_embd + r) * n_ff + v] * av;
                Sp += pp;
                Tp += std::fabs(pp);
            }
            const double bound = 1e-3 * Tp + 1e-9;
            const float p0v = part0h[(size_t) e * n_embd + r];
            const double err = std::fabs((double) p0v - Sp);
            ++ref_n;
            worst_dn = std::fmax(worst_dn, err / bound);
            if (err > bound) {
                ++ref_bad;
                bad = true;
                if (ref_bad <= 3)
                    std::fprintf(stderr, "%s (%d, %d) e %d r %d: part %.9g vs ref %.9g (bound %.9g)\n", nm, n_embd,
                                 n_ff, e, r, p0v, Sp, bound);
            }
        }
    }

    cleanup();
    if (bad) ++g_fail;
    std::printf("%-8s (%5d, %5d): %s  taken +%llu  bits %zu of %zu differ  ref %zu of %zu exceed  worst |.|/bound: "
                "gu %.3g dn %.3g\n",
                nm, n_embd, n_ff, bad ? "FAIL" : "ok  ", t1 - t0, bits_bad, bits_n, ref_bad, ref_n, worst_gu,
                worst_dn);
}

}  // namespace

int main() {
    int ndev = 0;
    if (cudaGetDeviceCount(&ndev) != cudaSuccess || ndev == 0) {
        std::printf("ds4_iq_split_test: no CUDA device - skipping\n");
        return 0;
    }
    for (int ki = 0; ki < NK; ++ki) run_case(ki, kTy[ki], 512, 256);
    run_case(0, kTy[0], 5120, 2304);   // IQ2_XXS at the DS4 shape
    if (g_fail) {
        std::printf("ds4_iq_split_test: FAIL (%d cases failed)\n", g_fail);
        return 1;
    }
    std::printf("ds4_iq_split_test: OK (%d cases - the four gated types at (512, 256), IQ2_XXS also at (5120, "
                "2304): the pin's launches counted, the arms' bits equal, the shipped dispatch's sums within the "
                "bounds)\n",
                NK + 1);
    return 0;
}