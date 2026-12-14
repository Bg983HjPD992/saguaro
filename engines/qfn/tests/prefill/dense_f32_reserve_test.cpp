// dense_f32_reserve_test.cpp - issue #14 (Pascal, SAGUARO_DENSE_F32): the dense F32 route's conversion-buffer
// reserve, sized from the loaded model's largest eligible matrix (strata/prefill/dense_f32.hpp, the same eligibility
// test the route reads).  Prefill::init's stall-132 block scans the stage's weights with dense_f32_min_t and takes
// the largest weight copy (dense_f32_w_elems) and the largest activation-slice bound (dense_f32_x_elems); Gemm::
// reserve_bf16 grows the buffers to them only when the route is on.  The reserve missed them once - Qwen4's
// 8192 x 2048 weight copy grew the 8 MiB buffer to 64 MiB beside running verify windows - so the sizes are pinned
// here for Qwen4-35B-A3B's and Flash-Next's shapes (the sets gemm_f32_parity runs), and the slice bound is checked
// against the route's own slicing arithmetic over a sweep of chunk sizes (no GPU, no model, no card).
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "strata/prefill/dense_f32.hpp"

using strata::prefill::dense_f32_min_t;
using strata::prefill::dense_f32_w_elems;
using strata::prefill::dense_f32_x_elems;
using strata::prefill::kXSliceElems;

static int failed = 0;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); ++failed; } } while (0)
// the buffer's sizes are in 2-byte elements: mib MiB is mib * 2^20 bytes, i.e. mib * 2^19 elements
#define CHECK_MIB(elems, mib) CHECK((elems) * 2 == (int64_t) (mib) * (1ll << 20))

namespace {

struct Shape { const char* what; int64_t N, K; bool qwen4; };

// The shapes the route takes and its first T for each - gemm_f32_parity's two sets (gemm.cu, dense_f32_min_t)
const Shape kShapes[] = {
    // Flash-Next's
    {"gdn qkv", 10240, 2560, false}, {"qsa query", 12288, 2560, false},
    {"gdn gate", 6144, 2560, false}, {"gdn out", 2560, 6144, false},
    {"qsa out", 2560, 4096, false},
    // Qwen4-35B-A3B's like shapes (qkv and query share 8192 x 2048)
    {"qwen4 qkv", 8192, 2048, true}, {"qwen4 gate", 4096, 2048, true},
    {"qwen4 out", 2048, 4096, true},
};

// The reserve Prefill::init computes for one model's stage: the same scan (every block weight of the stage, the
// route's eligibility test, the max over the matrices) over the shapes of one geo
void reserve_for(bool qwen4, int64_t& f32_w, int64_t& f32_x) {
    f32_w = 0;
    f32_x = 0;
    for (const Shape& s : kShapes) {
        if (s.qwen4 != qwen4) continue;
        if (dense_f32_min_t(s.N, s.K) <= 0) continue;
        f32_w = std::max(f32_w, dense_f32_w_elems(s.N, s.K));
        f32_x = std::max(f32_x, dense_f32_x_elems(s.K));
    }
}

}  // namespace

int main() {
    // The eligibility test reads the geo: each model's own shapes are eligible under its geo, and the other model's
    // are not (a shape the route never takes adds nothing to the reserve)
    strata::geo::select(true);
    CHECK(dense_f32_min_t(8192, 2048) == 256);    // qkv / query
    CHECK(dense_f32_min_t(4096, 2048) == 512);    // gate
    CHECK(dense_f32_min_t(2048, 4096) == 4096);   // out
    CHECK(dense_f32_min_t(10240, 2560) == 0);     // Flash-Next's shapes: never on Qwen4
    CHECK(dense_f32_min_t(12288, 2560) == 0);
    CHECK(dense_f32_min_t(2560, 6144) == 0);
    CHECK(dense_f32_min_t(2560, 4096) == 0);
    CHECK(dense_f32_min_t(6144, 2560) == 0);
    // Qwen4's reserve: the 8192 x 2048 weight copy is the largest (64 MiB - the matrix that grew past the old
    // reserve, issue #14); both eligible column counts slice to exactly the slice's own 64 MiB
    {
        int64_t f32_w = 0, f32_x = 0;
        reserve_for(true, f32_w, f32_x);
        CHECK_MIB(f32_w, 64);
        CHECK_MIB(f32_x, 64);
        CHECK(f32_w == dense_f32_w_elems(8192, 2048));
        CHECK(f32_x == dense_f32_x_elems(2048));
        CHECK(dense_f32_x_elems(2048) == dense_f32_x_elems(4096));   // both divide the slice evenly
    }

    strata::geo::select(false);
    CHECK(dense_f32_min_t(10240, 2560) == 256);   // gdn qkv
    CHECK(dense_f32_min_t(12288, 2560) == 256);   // qsa query
    CHECK(dense_f32_min_t(6144, 2560) == 512);    // gdn gate
    CHECK(dense_f32_min_t(2560, 6144) == 4096);   // gdn out
    CHECK(dense_f32_min_t(2560, 4096) == 4096);   // qsa out
    CHECK(dense_f32_min_t(8192, 2048) == 0);      // Qwen4's shapes: never on Flash-Next
    CHECK(dense_f32_min_t(4096, 2048) == 0);
    CHECK(dense_f32_min_t(2048, 4096) == 0);
    // Flash-Next's reserve: the 12288 x 2560 weight copy is the largest (120 MiB); the slice bound is the
    // 6144-column one's (the 2560 columns do not divide the slice evenly: a ceil-based slice overshoots by a row)
    {
        int64_t f32_w = 0, f32_x = 0;
        reserve_for(false, f32_w, f32_x);
        CHECK_MIB(f32_w, 120);
        CHECK(f32_w == dense_f32_w_elems(12288, 2560));
        CHECK(f32_x == dense_f32_x_elems(6144));
        CHECK(f32_x > dense_f32_x_elems(2560));
        CHECK(f32_x > dense_f32_x_elems(4096));
        CHECK(f32_x * 2 > (int64_t) 64 * (1ll << 20));   // past the slice's own 64 MiB, as the bound says
    }

    // The weight copy: 2 elements per value (the FP16 weight widened to FP32), 0 for a shape that is not a matrix
    CHECK(dense_f32_w_elems(8192, 2048) == 2 * 8192 * 2048);
    CHECK(dense_f32_w_elems(0, 2048) == 0);
    CHECK(dense_f32_w_elems(8192, 0) == 0);

    // The slice bound covers the route's own slicing at every chunk size: Gemm::f16 cuts X into ceil-based slices
    // of kXSliceElems values (n_sl = ceil(T * K / S), x_rows = ceil(T / n_sl), 2 elements per value as FP32) -
    // the bound 2 * K * ceil(S / K) must hold for all of them, or the reserve would miss a grow beside a window
    for (const int64_t K : {(int64_t) 2048, (int64_t) 2560, (int64_t) 4096, (int64_t) 6144}) {
        const int64_t bound = dense_f32_x_elems(K);
        CHECK(bound == 2 * K * ((kXSliceElems + K - 1) / K));
        CHECK(bound >= 2 * kXSliceElems);                    // never below the slice's own FP32 size
        CHECK(bound < 2 * kXSliceElems + 2 * K);             // and never a whole row past it
        std::vector<int64_t> ts;
        for (int64_t t = 1; t <= 140000; t += 13) ts.push_back(t);
        for (int64_t t = 65000; t <= 66100; ++t) ts.push_back(t);   // around the K 2560 / 6144 splits
        for (int64_t p = 1; p <= (int64_t) 131072; p *= 2)
            for (int64_t d = -3; d <= 3; ++d) if (p + d > 0) ts.push_back(p + d);
        for (const int64_t T : ts) {
            const int64_t n_sl = (T * K + kXSliceElems - 1) / kXSliceElems;   // the route's own two lines
            const int64_t x_rows = (T + n_sl - 1) / n_sl;
            if (2 * x_rows * K > bound) {
                std::fprintf(stderr, "FAIL slice bound: K %lld, T %lld wants %lld elems, the reserve holds %lld\n",
                             (long long) K, (long long) T, (long long) (2 * x_rows * K), (long long) bound);
                ++failed;
                break;
            }
        }
        // and the bound is met exactly at the chunk sizes that make a full ceil-based slice (T = k * S / K's row)
        const int64_t rows = (kXSliceElems + K - 1) / K;
        if (kXSliceElems % K == 0) {
            const int64_t T = rows;   // one slice of exactly S values: the demand is the bound's own
            CHECK(2 * ((T + (T * K + kXSliceElems - 1) / kXSliceElems - 1) / ((T * K + kXSliceElems - 1) / kXSliceElems)) * K == bound);
        }
    }

    strata::geo::select(false);
    if (failed == 0) std::printf("dense_f32_reserve_test: ok\n");
    return failed ? 1 : 0;
}