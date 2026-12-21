// models/nemochonk/kernels/mm_launch.cu - the matmul family's launchers (the dsa / mqa split): the one
// place in the family that spells CUDA's / HIP's launch syntax, so kernels/mm.cu - the kernels
// themselves - stays ordinary C++ that a tree with no toolkit can compile and run (tests/device drives
// them one thread at a time).  mm_device.hpp declares the kernels, so a signature that drifts is a
// compile error, not a silent one.  The API's contracts live in mm.hpp.
#include "nemochonk/kernels/mm.hpp"

#include "nemochonk/kernels/mm_device.hpp"

#include <cuda_runtime.h>

#include <cstdio>
#include <cstdlib>

namespace nemochonk::kernels {
namespace {

constexpr int kThreads = 256;

void check(const char* what) {
    const cudaError_t e = cudaGetLastError();
    if (e != cudaSuccess) {
        std::fprintf(stderr, "%s: %s\n", what, cudaGetErrorString(e));
        std::exit(1);
    }
}

void sync(const char* what, void* stream) {
    if (stream == nullptr) {
        const cudaError_t e = cudaDeviceSynchronize();
        if (e != cudaSuccess) {
            std::fprintf(stderr, "%s: %s\n", what, cudaGetErrorString(e));
            std::exit(1);
        }
    }
}

}  // namespace

size_t mm_row_bytes(MmWeight w, size_t in) {
    switch (w) {
    case MmWeight::F32: return in * 4;
    case MmWeight::BF16: return in * 2;
    case MmWeight::Q8_0: return in / 32 * 34;
    }
    return 0;
}

void mm_round_act(const float* x, float* y, size_t rows, size_t in, MmAct act, void* stream) {
    const size_t n = rows * in;
    if (act == MmAct::None) {
        if (x != y && n > 0)
            mm_round_el_kernel<<<(unsigned) ((n + kThreads - 1) / kThreads), kThreads, 0,
                                 (cudaStream_t) stream>>>(x, y, n, 0);
        return;
    }
    if (act == MmAct::BF16) {
        if (n == 0) return;
        mm_round_el_kernel<<<(unsigned) ((n + kThreads - 1) / kThreads), kThreads, 0, (cudaStream_t) stream>>>(
            x, y, n, 1);
        return;
    }
    if (in % 32 != 0) return;   // the contract: Q8_0 needs whole blocks per row
    if (n == 0) return;
    const size_t nblocks = n / 32, warps = kThreads / 32;
    mm_round_q8_kernel<<<(unsigned) ((nblocks + warps - 1) / warps), kThreads, 0, (cudaStream_t) stream>>>(
        x, y, nblocks);
}

void mm(const void* W, MmWeight w, const float* x, float* y, size_t rows, size_t out_dim, size_t in_dim,
        void* stream) {
    if (rows == 0 || out_dim == 0 || in_dim == 0) return;
    const MmAct act = mm_act_of(w);
    if (act == MmAct::Q8_0 && in_dim % 32 != 0) return;   // the contract: whole blocks per row
    const int64_t n = (int64_t) rows * (int64_t) out_dim;
    mm_kernel<<<(unsigned) ((n + kThreads - 1) / kThreads), kThreads, 0, (cudaStream_t) stream>>>(
        (const char*) W, (int) w, x, y, n, (int64_t) out_dim, (int64_t) in_dim,
        (int64_t) mm_row_bytes(w, in_dim), (int) act);
    check("mm");
    sync("mm", stream);
}

void ffn_relu2_clamp(float* x, size_t n, float limit, void* stream) {
    if (n == 0) return;
    ffn_relu2_clamp_kernel<<<(unsigned) ((n + kThreads - 1) / kThreads), kThreads, 0,
                             (cudaStream_t) stream>>>(x, n, limit);
    check("ffn_relu2_clamp");
    sync("ffn_relu2_clamp", stream);
}

void ffn_dense(const void* Wup, MmWeight wup, const void* Wdown, MmWeight wdown, const float* x,
               float* scratch, float* y, size_t rows, size_t E, size_t H, void* stream) {
    mm(Wup, wup, x, scratch, rows, H, E, stream);
    ffn_relu2_clamp(scratch, rows * H, 16.0f, stream);
    mm(Wdown, wdown, scratch, y, rows, E, H, stream);
}

}  // namespace nemochonk::kernels