// tests/core/df2_fuse_parity.cu - SAGUARO_DF2_FUSE's three fused kernels (kernels/dflash2.hpp's df2_gemm_conv_quant /
// df2_gemm_qkv_norm_rope / df2_gemm_kv_ring - the port of Avalon's dflash2-kernels.cu:2403-2591, after Strata-rdna3's
// q4dfuse) against the unfused pairs they replace, bitwise, on both packs' shapes: Flash-Next's Q8 (32:8 heads,
// hidden 2560) and the Qwen4 pack's Q4 (16:2, 2048).  Synthetic - random tiled weights, random planar activations,
// no model, no pack file.
//
// What each case pins (the hc_router_fuse_test discipline - the mirror is the unfused pair itself, and the wrong
// readings must differ):
//   * the fused launch's outputs are byte-identical to the unfused gemm + epilogue pair's - the gemm rows stored to
//     y (dyn / q / k / v / kc / vc) included, so the GEMM half is pinned too;
//   * the kv ring at the context's row counts (1, 5, 8) and the slot map pos[r] % slots;
//   * the unit counters are zero after every fused launch (the completing block zeroes them) and a second launch -
//     here a captured graph launched twice, the round's actual use - reproduces the first bitwise: graph-replay safe;
//   * the wrong-reading control: refilled (different) GEMM inputs must move the fused outputs - a kernel that read
//     nothing, or the wrong buffer, would still match the unfused pair on one input set and pass vacuously.
// GPU, one card; exits 77 (skip) without one.  Run: ctest -R df2_fuse_parity (or the binary on a card host).
#include "strata/kernels/dflash2.hpp"

#include <cuda_fp16.h>
#include <cuda_runtime.h>

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <vector>

namespace {

using namespace strata::kernels;

constexpr int kRows = kDf2Rows;   // 8: the block's rows and the most context rows one update takes
constexpr float kEps = 1e-6f;
constexpr int kSlots = 100;       // the kv ring's slot count (the drafter's is 2064; the test's own is smaller)

std::mt19937 g_rng(20261215u);
int g_fail = 0;

struct Shape {
    const char* name;
    int n, nh, nkv;
    bool q4;
};

#define CK(call)                                                                                                    \
    do {                                                                                                            \
        cudaError_t e_ = (call);                                                                                    \
        if (e_ != cudaSuccess) {                                                                                    \
            std::fprintf(stderr, "%s: %s\n", #call, cudaGetErrorString(e_));                                        \
            return false;                                                                                           \
        }                                                                                                           \
    } while (0)

// ---- device buffer
struct Dev {
    void* p = nullptr;
    size_t bytes = 0;
    bool alloc(size_t n) {
        bytes = n;
        return cudaMalloc(&p, n) == cudaSuccess;
    }
    ~Dev() {
        if (p) cudaFree(p);
    }
    Dev() = default;
    Dev(const Dev&) = delete;
    Dev& operator=(const Dev&) = delete;
};

void h2d(void* d, const void* h, size_t bytes) {
    cudaMemcpy(d, h, bytes, cudaMemcpyHostToDevice);
}

// ---- the comparisons
bool same(const char* what, const void* a, const void* b, size_t bytes) {
    std::vector<uint8_t> va(bytes), vb(bytes);
    if (cudaMemcpy(va.data(), a, bytes, cudaMemcpyDeviceToHost) != cudaSuccess ||
        cudaMemcpy(vb.data(), b, bytes, cudaMemcpyDeviceToHost) != cudaSuccess) {
        std::fprintf(stderr, "%s: the copy back failed\n", what);
        ++g_fail;
        return false;
    }
    if (memcmp(va.data(), vb.data(), bytes) == 0) return true;
    size_t i = 0;
    while (i < bytes && va[i] == vb[i]) ++i;
    std::fprintf(stderr, "%s: MISMATCH at byte %zu of %zu: %02x (unfused) vs %02x (fused)\n", what, i, bytes, va[i], vb[i]);
    ++g_fail;
    return false;
}

bool differs(const char* what, const void* a, const void* b, size_t bytes) {
    std::vector<uint8_t> va(bytes), vb(bytes);
    if (cudaMemcpy(va.data(), a, bytes, cudaMemcpyDeviceToHost) != cudaSuccess ||
        cudaMemcpy(vb.data(), b, bytes, cudaMemcpyDeviceToHost) != cudaSuccess) {
        std::fprintf(stderr, "%s: the copy back failed\n", what);
        ++g_fail;
        return false;
    }
    if (memcmp(va.data(), vb.data(), bytes) != 0) return true;
    std::fprintf(stderr, "%s: the fused output did not move on refilled inputs - it reads nothing (or the wrong buffer)\n", what);
    ++g_fail;
    return false;
}

bool counters_zero(const char* what, const Dev& cnt, int n) {
    std::vector<uint32_t> v((size_t) n);
    if (cudaMemcpy(v.data(), cnt.p, (size_t) n * 4, cudaMemcpyDeviceToHost) != cudaSuccess) {
        std::fprintf(stderr, "%s: the counter copy back failed\n", what);
        ++g_fail;
        return false;
    }
    for (int i = 0; i < n; ++i)
        if (v[i] != 0u) {
            std::fprintf(stderr, "%s: counter %d is %u after the launch - it did not self-zero\n", what, i, v[i]);
            ++g_fail;
            return false;
        }
    return true;
}

// ---- random inputs
std::vector<uint8_t> rand_i8(size_t n) {
    std::vector<uint8_t> v(n);
    for (auto& x : v) x = (uint8_t) (g_rng() & 0xFFu);
    return v;
}

std::vector<float> rand_f32(size_t n, float lo, float hi) {
    std::uniform_real_distribution<float> ud(lo, hi);
    std::vector<float> v(n);
    for (auto& x : v) x = ud(g_rng);
    return v;
}

std::vector<__half> rand_halves(size_t n, float lo, float hi) {
    std::uniform_real_distribution<float> ud(lo, hi);
    std::vector<__half> v(n);
    for (auto& x : v) x = __float2half(ud(g_rng));
    return v;
}

// the planar activations a GEMM reads: xq [rows][n] int8, xd [rows][n / 32] float
struct Planar {
    Dev xq, xd;
    int rows = 0, n = 0;
    const void* xqp() const { return xq.p; }
    const float* xdp() const { return static_cast<const float*>(xd.p); }
    bool make(int rows_, int n_) {
        rows = rows_, n = n_;
        const std::vector<uint8_t> q = rand_i8((size_t) rows * n);
        const std::vector<float> d = rand_f32((size_t) rows * (n / 32), 0.001f, 0.1f);
        if (!xq.alloc((size_t) rows * n) || !xd.alloc((size_t) rows * (n / 32) * 4)) return false;
        h2d(xq.p, q.data(), q.size());
        h2d(xd.p, d.data(), d.size() * 4);
        return true;
    }
    void refill() {   // the wrong-reading control's different inputs
        const std::vector<uint8_t> q = rand_i8((size_t) rows * n);
        const std::vector<float> d = rand_f32((size_t) rows * (n / 32), 0.001f, 0.1f);
        h2d(xq.p, q.data(), q.size());
        h2d(xd.p, d.data(), d.size() * 4);
    }
};

// a tiled weight matrix (the GEMM's layout: dflash2.cu's note): the int8 / nibble plane then the fp16 scale plane
struct Weights {
    Dev q, d;
    int n_out = 0, n_in = 0;
    bool make(int n_out_, int n_in_, bool q4) {
        n_out = n_out_, n_in = n_in_;
        const size_t qbytes = (size_t) n_out * n_in / (q4 ? 2 : 1);
        const std::vector<uint8_t> qbuf = rand_i8(qbytes);
        const std::vector<__half> dpl = rand_halves((size_t) n_out * (n_in / 32), -0.5f, 0.5f);
        if (!q.alloc(qbytes) || !d.alloc(dpl.size() * 2)) return false;
        h2d(q.p, qbuf.data(), qbytes);
        h2d(d.p, dpl.data(), dpl.size() * 2);
        return true;
    }
};

// the rope table's [rows][2][64] cos / sin entries (any finite values do - the epilogue reads what it is given)
std::vector<float> make_table(int rows) {
    std::vector<float> t((size_t) rows * 2 * 64);
    for (int r = 0; r < rows; ++r)
        for (int i = 0; i < 64; ++i) {
            const float a = 0.3f * r + 0.07f * i;
            t[((size_t) r * 2 + 0) * 64 + i] = cosf(a);
            t[((size_t) r * 2 + 1) * 64 + i] = sinf(a);
        }
    return t;
}

// ---- case 1: the prepare convolution's dynamic projection + conv_quant, one launch
bool run_conv(const Shape& s) {
    const int n = s.n, H = s.n, group = 16, n_out = 4 * (H / group);
    Weights w;
    Planar in;
    if (!w.make(n_out, n, s.q4) || !in.make(kRows, n)) return false;
    const std::vector<float> x = rand_f32((size_t) kRows * H, -1.0f, 1.0f);
    const std::vector<float> base = rand_f32((size_t) 2 * H, -0.5f, 0.5f);
    Dev dx, db;
    if (!dx.alloc(x.size() * 4) || !db.alloc(base.size() * 4)) return false;
    h2d(dx.p, x.data(), x.size() * 4);
    h2d(db.p, base.data(), base.size() * 4);
    Dev dyn_a, dyn_b, xq_a, xq_b, xd_a, xd_b, xq_c;
    if (!dyn_a.alloc((size_t) kRows * n_out * 4) || !dyn_b.alloc((size_t) kRows * n_out * 4) || !xq_a.alloc((size_t) kRows * H) ||
        !xq_b.alloc((size_t) kRows * H) || !xq_c.alloc((size_t) kRows * H) || !xd_a.alloc((size_t) kRows * (H / 32) * 4) ||
        !xd_b.alloc((size_t) kRows * (H / 32) * 4))
        return false;
    // the unfused pair: the gemm, then conv_quant on its dyn
    Df2Mat ma{w.q.p, (float*) dyn_a.p, n_out, s.q4};
    df2_gemm(&ma, 1, in.xqp(), in.xdp(), n, kRows, nullptr);
    df2_conv_quant((const float*) dx.p, (const float*) dyn_a.p, 4 * (H / group), (const float*) db.p, kRows, H, group, xq_a.p, (float*) xd_a.p, nullptr);
    // the fused launch (its own dyn, so the two gemm outputs compare)
    Df2Mat mb{w.q.p, (float*) dyn_b.p, n_out, s.q4};
    df2_gemm_conv_quant(mb, in.xqp(), in.xdp(), n, (const float*) dx.p, (const float*) db.p, H, group, xq_b.p, (float*) xd_b.p, nullptr);
    CK(cudaDeviceSynchronize());
    bool ok = same("conv dyn", dyn_a.p, dyn_b.p, (size_t) kRows * n_out * 4);
    ok = same("conv xq", xq_a.p, xq_b.p, (size_t) kRows * H) && ok;
    ok = same("conv xd", xd_a.p, xd_b.p, (size_t) kRows * (H / 32) * 4) && ok;
    // the wrong-reading control: refilled GEMM inputs must move the fused output
    in.refill();
    df2_gemm_conv_quant(mb, in.xqp(), in.xdp(), n, (const float*) dx.p, (const float*) db.p, H, group, xq_c.p, (float*) xd_b.p, nullptr);
    CK(cudaDeviceSynchronize());
    ok = differs("conv xq (refilled)", xq_b.p, xq_c.p, (size_t) kRows * H) && ok;
    std::printf("  conv: %s\n", ok ? "bitwise the unfused pair, counters none, wrong-input control differs" : "FAILED");
    return ok;
}

// ---- case 2: q / k / v + norm_rope_qk, one launch (and the graph-replay counter check)
bool run_qkv(const Shape& s) {
    const int n = s.n, rows = kRows, q_out = s.nh * kDf2Hd, kv_out = s.nkv * kDf2Hd;
    Weights wq, wk, wv;
    Planar in;
    if (!wq.make(q_out, n, s.q4) || !wk.make(kv_out, n, s.q4) || !wv.make(kv_out, n, s.q4) || !in.make(rows, n)) return false;
    const std::vector<float> gq = rand_f32(kDf2Hd, 0.5f, 1.5f), gk = rand_f32(kDf2Hd, 0.5f, 1.5f);
    const std::vector<float> table = make_table(rows);
    Dev dgq, dgk, dtable;
    if (!dgq.alloc(gq.size() * 4) || !dgk.alloc(gk.size() * 4) || !dtable.alloc(table.size() * 4)) return false;
    h2d(dgq.p, gq.data(), gq.size() * 4);
    h2d(dgk.p, gk.data(), gk.size() * 4);
    h2d(dtable.p, table.data(), table.size() * 4);
    Dev q_a, k_a, v_a, q_b, k_b, v_b, qn_a, kn_a, qn_b, kn_b, qn_c, kn_c, qn_g, kn_g;
    const size_t qn_bytes = (size_t) rows * q_out * 4, kn_bytes = (size_t) rows * kv_out * 4;
    if (!q_a.alloc(qn_bytes) || !k_a.alloc(kn_bytes) || !v_a.alloc(kn_bytes) || !q_b.alloc(qn_bytes) || !k_b.alloc(kn_bytes) || !v_b.alloc(kn_bytes) ||
        !qn_a.alloc(qn_bytes) || !kn_a.alloc(kn_bytes) || !qn_b.alloc(qn_bytes) || !kn_b.alloc(kn_bytes) || !qn_c.alloc(qn_bytes) || !kn_c.alloc(kn_bytes) ||
        !qn_g.alloc(qn_bytes) || !kn_g.alloc(kn_bytes))
        return false;
    Dev cnt;
    if (!cnt.alloc(((size_t) s.nh + s.nkv) * 4)) return false;
    cudaMemset(cnt.p, 0, ((size_t) s.nh + s.nkv) * 4);
    // the unfused pair: the gemm (q, k, v in one launch), then norm_rope_qk
    Df2Mat mats[3] = {{wq.q.p, (float*) q_a.p, q_out, s.q4}, {wk.q.p, (float*) k_a.p, kv_out, s.q4}, {wv.q.p, (float*) v_a.p, kv_out, s.q4}};
    df2_gemm(mats, 3, in.xqp(), in.xdp(), n, rows, nullptr);
    df2_norm_rope_qk((const float*) q_a.p, (const float*) k_a.p, (const float*) dgq.p, (const float*) dgk.p, (const float*) dtable.p, (float*) qn_a.p, (float*) kn_a.p, rows,
                     s.nh, s.nkv, kEps, nullptr);
    // the fused launch
    Df2Mat fb[3] = {{wq.q.p, (float*) q_b.p, q_out, s.q4}, {wk.q.p, (float*) k_b.p, kv_out, s.q4}, {wv.q.p, (float*) v_b.p, kv_out, s.q4}};
    df2_gemm_qkv_norm_rope(fb[0], fb[1], fb[2], in.xqp(), in.xdp(), n, rows, (const float*) dgq.p, (const float*) dgk.p, (const float*) dtable.p, (float*) qn_b.p,
                           (float*) kn_b.p, kEps, (uint32_t*) cnt.p, nullptr);
    CK(cudaDeviceSynchronize());
    bool ok = same("qkv q", q_a.p, q_b.p, qn_bytes);
    ok = same("qkv k", k_a.p, k_b.p, kn_bytes) && ok;
    ok = same("qkv v", v_a.p, v_b.p, kn_bytes) && ok;
    ok = same("qkv qn", qn_a.p, qn_b.p, qn_bytes) && ok;
    ok = same("qkv kn", kn_a.p, kn_b.p, kn_bytes) && ok;
    ok = counters_zero("qkv", cnt, s.nh + s.nkv) && ok;
    // the graph replay: capture the fused launch, instantiate, launch twice - the round's actual use
    cudaStream_t st;
    cudaGraph_t graph = nullptr;
    cudaGraphExec_t ge = nullptr;
    if (cudaStreamCreate(&st) != cudaSuccess) return false;
    do {
        if (cudaStreamBeginCapture(st, cudaStreamCaptureModeThreadLocal) != cudaSuccess) break;
        df2_gemm_qkv_norm_rope(fb[0], fb[1], fb[2], in.xqp(), in.xdp(), n, rows, (const float*) dgq.p, (const float*) dgk.p, (const float*) dtable.p, (float*) qn_g.p,
                               (float*) kn_g.p, kEps, (uint32_t*) cnt.p, st);
        if (cudaStreamEndCapture(st, &graph) != cudaSuccess) break;
        if (cudaGraphInstantiate(&ge, graph, 0) != cudaSuccess) break;
        for (int launch = 0; launch < 2 && ge; ++launch) {
            if (cudaGraphLaunch(ge, st) != cudaSuccess) break;
            if (cudaStreamSynchronize(st) != cudaSuccess) break;
            ok = same("qkv graph qn (replay)", qn_b.p, qn_g.p, qn_bytes) && ok;
            ok = same("qkv graph kn (replay)", kn_b.p, kn_g.p, kn_bytes) && ok;
            ok = counters_zero("qkv (replay)", cnt, s.nh + s.nkv) && ok;
        }
    } while (false);
    if (graph) cudaGraphDestroy(graph);
    if (ge) cudaGraphExecDestroy(ge);
    cudaStreamDestroy(st);
    // the wrong-reading control: refilled GEMM inputs must move the fused output
    in.refill();
    cudaMemset(cnt.p, 0, ((size_t) s.nh + s.nkv) * 4);
    df2_gemm_qkv_norm_rope(fb[0], fb[1], fb[2], in.xqp(), in.xdp(), n, rows, (const float*) dgq.p, (const float*) dgk.p, (const float*) dtable.p, (float*) qn_c.p,
                           (float*) kn_c.p, kEps, (uint32_t*) cnt.p, nullptr);
    CK(cudaDeviceSynchronize());
    ok = differs("qkv qn (refilled)", qn_b.p, qn_c.p, qn_bytes) && ok;
    std::printf("  qkv: %s\n", ok ? "bitwise the unfused pair, graph replays identical, counters self-zeroed, wrong-input control differs" : "FAILED");
    return ok;
}

// ---- case 3: the context's k / v + kv_ring, one launch, at the context's row counts
bool run_kv(const Shape& s) {
    const int n = s.n, kv_out = s.nkv * kDf2Hd, heads = s.nkv;
    const int32_t pos[8] = {5, 3, 67, 2, 101, 7, 112, 9};   // two past the slot count: the pos[r] % slots map
    Weights wk, wv;
    Planar in;
    if (!wk.make(kv_out, n, s.q4) || !wv.make(kv_out, n, s.q4) || !in.make(kRows, n)) return false;
    const std::vector<float> gk = rand_f32(kDf2Hd, 0.5f, 1.5f);
    const std::vector<float> table = make_table(kRows);
    Dev dgk, dtable, dpos;
    if (!dgk.alloc(gk.size() * 4) || !dtable.alloc(table.size() * 4) || !dpos.alloc(sizeof(pos))) return false;
    h2d(dgk.p, gk.data(), gk.size() * 4);
    h2d(dtable.p, table.data(), table.size() * 4);
    h2d(dpos.p, pos, sizeof(pos));
    const size_t ring_bytes = (size_t) heads * kSlots * kDf2Hd * 4;
    Dev kc_a, vc_a, kc_b, vc_b, kr_a, vr_a, kr_b, vr_b, kr_c, vr_c;
    if (!kc_a.alloc((size_t) kRows * kv_out * 4) || !vc_a.alloc((size_t) kRows * kv_out * 4) || !kc_b.alloc((size_t) kRows * kv_out * 4) ||
        !vc_b.alloc((size_t) kRows * kv_out * 4) || !kr_a.alloc(ring_bytes) || !vr_a.alloc(ring_bytes) || !kr_b.alloc(ring_bytes) ||
        !vr_b.alloc(ring_bytes) || !kr_c.alloc(ring_bytes) || !vr_c.alloc(ring_bytes))
        return false;
    Dev cnt;
    if (!cnt.alloc((size_t) heads * 4)) return false;
    cudaMemset(cnt.p, 0, (size_t) heads * 4);
    // the rings' untouched slots must read the same on both sides: zero them (cudaMalloc's contents are not)
    for (Dev* d : {&kr_a, &vr_a, &kr_b, &vr_b, &kr_c, &vr_c}) cudaMemset(d->p, 0, ring_bytes);
    bool ok = true;
    for (const int rows : {1, 5, 8}) {
        cudaMemset(cnt.p, 0, (size_t) heads * 4);
        // the unfused pair
        Df2Mat mats[2] = {{wk.q.p, (float*) kc_a.p, kv_out, s.q4}, {wv.q.p, (float*) vc_a.p, kv_out, s.q4}};
        df2_gemm(mats, 2, in.xqp(), in.xdp(), n, rows, nullptr);
        df2_kv_ring((const float*) kc_a.p, (const float*) vc_a.p, (const float*) dgk.p, (const int32_t*) dpos.p, (const float*) dtable.p, (float*) kr_a.p, (float*) vr_a.p,
                    kSlots, rows, heads, kEps, nullptr);
        // the fused launch
        Df2Mat fb[2] = {{wk.q.p, (float*) kc_b.p, kv_out, s.q4}, {wv.q.p, (float*) vc_b.p, kv_out, s.q4}};
        df2_gemm_kv_ring(fb[0], fb[1], in.xqp(), in.xdp(), n, rows, (const float*) dgk.p, (const int32_t*) dpos.p, (const float*) dtable.p, (float*) kr_b.p, (float*) vr_b.p,
                         kSlots, kEps, (uint32_t*) cnt.p, nullptr);
        CK(cudaDeviceSynchronize());
        ok = same("kv kc", kc_a.p, kc_b.p, (size_t) rows * kv_out * 4) && ok;   // the gemm writes `rows` columns
        ok = same("kv vc", vc_a.p, vc_b.p, (size_t) rows * kv_out * 4) && ok;
        ok = same("kv kring", kr_a.p, kr_b.p, ring_bytes) && ok;
        ok = same("kv vring", vr_a.p, vr_b.p, ring_bytes) && ok;
        ok = counters_zero("kv", cnt, heads) && ok;
    }
    // the wrong-reading control: refilled GEMM inputs must move the fused ring
    in.refill();
    cudaMemset(cnt.p, 0, (size_t) heads * 4);
    Df2Mat fb[2] = {{wk.q.p, (float*) kc_b.p, kv_out, s.q4}, {wv.q.p, (float*) vc_b.p, kv_out, s.q4}};
    df2_gemm_kv_ring(fb[0], fb[1], in.xqp(), in.xdp(), n, 8, (const float*) dgk.p, (const int32_t*) dpos.p, (const float*) dtable.p, (float*) kr_c.p, (float*) vr_c.p, kSlots,
                     kEps, (uint32_t*) cnt.p, nullptr);
    CK(cudaDeviceSynchronize());
    ok = differs("kv kring (refilled)", kr_b.p, kr_c.p, ring_bytes) && ok;
    ok = differs("kv vring (refilled)", vr_b.p, vr_c.p, ring_bytes) && ok;
    std::printf("  kv: %s\n", ok ? "bitwise the unfused pair at 1/5/8 rows, counters self-zeroed, wrong-input control differs" : "FAILED");
    return ok;
}

}  // namespace

int main() {
    int dev_count = 0;
    if (cudaGetDeviceCount(&dev_count) != cudaSuccess || dev_count == 0) {
        std::printf("df2_fuse_parity: no card - skipped\n");
        return 77;
    }
    const Shape shapes[] = {
        {"flash-next Q8 (32:8 heads, hidden 2560)", 2560, 32, 8, false},
        {"qwen4 Q4 (16:2 heads, hidden 2048)", 2048, 16, 2, true},
    };
    for (const Shape& s : shapes) {
        std::printf("shape %s:\n", s.name);
        if (!run_conv(s)) return 1;
        if (!run_qkv(s)) return 1;
        if (!run_kv(s)) return 1;
    }
    if (g_fail != 0) {
        std::fprintf(stderr, "df2_fuse_parity: %d failure(s)\n", g_fail);
        return 1;
    }
    std::printf("PASS: df2_fuse_parity - the three fused kernels bitwise their unfused pairs on both packs' shapes, "
                "graph replays identical, counters self-zeroed, wrong-input controls differ\n");
    return 0;
}