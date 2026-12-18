# REPORT-pin-free-inventory - the llama.cpp pin's full usage inventory, the per-piece gap analysis, and the replacement order (sizing for Ken's 12-18 D-NEW, ref/DECISIONS-ken-metal-unify.md Q6)

## Summary

- **Base:** `saguaro/q1-pin-free-inventory` at `16db01c3af` (int-p3d review head). **The pin:**
  `3cf03257f219afbe7334045ff7c6a06ac68c627d` (ggml-org/llama.cpp; `third_party/ggml/VERSION.txt:1` and
  `engines/qfn/third_party/ggml/VERSION.txt:1` both record it, dated Sun Sep 20 16:08:11 2026 +0800).
- **This job is inventory and sizing only - no code, no card** (PLAN-pin-free-inventory.md line 1). Nothing in
  the tree changed except this report and `QUESTIONS-pin-free-inventory.md`, which are the plan's two named
  deliverables and the only files committed (the plan's last line: "Commit those two files only"). Steps 1-3
  of the plan are analysis; their working record is `scratch/pin-inventory-notes.md` (scratch/ is gitignored,
  .gitignore:22), so there were no per-step commits to make - the plan's own commit clause governs.
- **The pin enters the build at 7 sites** (3 FetchContent + 1 required-checkout + 2 vision add_subdirectory +
  setup.py's install-time zip), is checked out at the pin in **6 CI jobs across 3 workflow files** (5 checkout
  actions + the Windows tarball), and is
  **modified in 7 ways** (3 build-time patches, 1 configure-time header overlay, 1 fingerprint-gated scheduler
  copy, the 2 setup-time mtmd tower patches as one mechanism, 1 build-time mtmd clip.cpp copy). **12 build
  targets link the pin's
  libraries**; **113 files include a ggml header** (the plan said 106; exact recount below) and **5 include
  the pin's gguf.h**.
- **The tree already covers a large share natively:** bit-exact AVX1/AVX2/AVX-512 CPU row kernels for every
  GLM/UD-Q4_K_XL/Q2_0/NVFP4/trellis/EXL3/DS4 type in use, the QFN prompt MMQ stack's int8/dp4a/WMMA/NVFP4
  natives, the sm75 INT8 mma decode experts, the RDNA3/4 WMMA GEMMs, four native vision towers (DS4/MM3/HY4/Ling),
  five native GGUF readers, and transcribed dequantizers. **The gaps are:** the ggml-cpu fallback lane (NEON on
  aarch64, non-exact types, the quantizer, the probe API, the type-traits/to_float API the engine cores call),
  the ggml-cuda MMQ instances + config tables for the K-quants and the remainder on CUDA, the whole of GLM-on-Metal
  (ggml's graph + Metal backend + 2 patches), the mtmd encoders for glm5next/qwen2vl/qwen3vl/inkling2v, and the
  llama-lib/gguf-py edges (vision tools' meta reading, the fixture tooling).
- **Replacement order** (self-contained first, MMQ last, per the plan and Ken's Q6): **0.** the 1.4 kernel-registry
  seam (what 1.4 must do now vs later, section 3.0); **1.** type traits/dequant/layout unification; **2.** the
  CPU-lane dots (NEON + fallback closure); **3.** mtmd (native towers); **4.** ggml-metal (native GLM Metal);
  **5.** ggml-cuda MMQ (last, largest). Each step's parity method (bitwise vs KL), speed bar and card checks are
  per piece below. **Sizing (agent-hours, calibrated - see 3.6): ~210-420 h total**, of which the only 1.4-critical
  part is step 0 (~8-16 h, inside PLAN-migration P6's existing scope).
- **No tests were run** - the plan names no test modules and forbids code and card work; the CPU-only/no-GPU
  constraint held trivially (nothing was built or executed). The GPU/card checks each replacement step will owe
  the manager are listed in section 3.5 and per piece.

## 1. Every use of the pin (file:line)

### 1.1 Fetch / checkout sites

| # | site | what it fetches | override |
|---|------|-----------------|----------|
| 1 | `CMakeLists.txt:2541-2547` | `FetchContent maya_llamacpp` (root build: CUDA/HIP/CPU) | `MAYA_GGML_DIR` (`CMakeLists.txt:2537-2538`) |
| 2 | `cmake/metal_backend.cmake:37-45` | `FetchContent maya_llamacpp` (the maya-metal build) | `MAYA_GGML_DIR` (`cmake/metal_backend.cmake:33`) |
| 3 | `engines/qfn/CMakeLists.txt:2529-2535` | `FetchContent strata_llamacpp` (the QFN build) | `SAGUARO_GGML_DIR` (`engines/qfn/CMakeLists.txt:2525-2526`) |
| 4 | `engines/qfn/metal/CMakeLists.txt:90-108` | **required** `SAGUARO_GGML_DIR` checkout (no fetch; FATAL_ERROR at :97-99 if absent) - ggml for the native expert formats' type traits and ggml-cpu rows (`GGML_METAL OFF`) | n/a (must be given) |
| 5 | `setup.py:30-31, 773-796` | `LLAMA_CPP_COMMIT` + `get_llama_cpp()`: the install-time zip - "ggml for the build, gguf-py for the tools, mtmd for images" | n/a |
| 6 | `tools/vision/CMakeLists.txt:13, 88` | `LLAMA_DIR` = `third_party/llama.cpp`, `add_subdirectory` (the whole llama for mtmd + llama) | `LLAMA_DIR` |
| 7 | `engines/qfn/tools/vision/CMakeLists.txt:19, 110` | same, for strata-vision | `LLAMA_DIR` |

CI checkouts at the pin: `.github/workflows/tests.yml:24` (python job - sparse `gguf-py` + `tools/mtmd` for the
picture reader's patch tests), `:136` (cpu-ctest - sparse `ggml`, "only its ggml/ subdir is read"), `:172`
(qfn-hip-compile - full checkout, the gfx1201 HIP compile); `.github/workflows/macos.yml:27` (metal job),
`:137` (qfn-metal job - "its ggml is what CMakeLists wants for SAGUARO_GGML_DIR");
`.github/workflows/windows.yml:58-72` (the tarball cache keyed on the full sha).

Vendored in-tree copies of the pin's headers (already here, pinned by VERSION.txt, fetched by nothing):
`third_party/ggml/ggml-common.h` + `LICENSE` + `VERSION.txt`; `engines/qfn/third_party/ggml/ggml-common.h` +
`ggml-common-tq.h` + `ggml-tq/tq.cuh` (+ LICENSE/VERSION.txt). These serve the 34 `ggml-common.h` includes and
the trellis type definitions with no network and no build of the pin.

### 1.2 Patches and overlays applied to the pin

| what | where it lands | how |
|------|----------------|-----|
| `third_party/ggml/mmq-fused-swiglu.patch` (1247 lines) | a build-tree copy of the pin's `ggml/src/ggml-cuda` for `maya_mmq`, `MAYA_MMQ_GLU=1` | `CMakeLists.txt:2708-2749`; git-apply at configure time, fail-SOFT (no git or drift -> the separate SwiGLU kernel, `:2738-2742`) |
| `third_party/ggml/metal-sparse-mla.patch` (393 lines) | a build-tree copy of the pin's ggml for `maya_metal` (the DSA sparse attention as one Metal kernel) | `cmake/metal_backend.cmake:49-100`; fail-SOFT (drift -> the gather + mul_mm attention) |
| `third_party/ggml/metal-allocator-free-blocks.patch` (13 lines) | the same ggml copy (the allocator's 256-free-range fragmentation fix, ~92K-token prefill aborts) | `cmake/metal_backend.cmake:76-86`; fail-CLOSED (FATAL_ERROR at :85) |
| `engines/qfn/cmake/strata_ggml_tq_overlay.cmake` (220 lines) | an overlay of the pin's `ggml.h`, `mmq.cuh`, `mmq-load-tiles.cuh`, `common.cuh` + `third_party/ggml-tq/tq.cuh`, adding the Gyro trellis types (TQ2_T/TQK6/TQK7) the way IQ2_XS is handled, for `strata_mmq` only | `engines/qfn/CMakeLists.txt:2677-2697` (option `SAGUARO_MMQ_TQ_OVERLAY` ON, :156); every edit anchored on pinned text; anchors missing -> the overlay turns itself off and trellis prompts read through the FP16 path |
| `engines/qfn/src/prefill/moe_mmq_tab.cuh` | a Strata-side COPY of the pin's mmq.cuh scheduler (`mul_mat_q_process_tile` .. `mul_mat_q_case`, `struct mmq_args` included) for the pointer-table MMQ | `engines/qfn/CMakeLists.txt:2776-2800`: SHA256 fingerprint of that text region, known hash `36e4dc71...` = 3cf03257's; a tree with another scheduler turns `SAGUARO_MMQ_TAB` off at configure time |
| `tools/vision/glm5next_patch.py` + `tools/vision/inkling2v_patch.py` | mtmd inside `third_party/llama.cpp` - GLM-5.3-Flash's and Inkling-2's vision towers, anchored on the pinned source, idempotent | run by setup at `saguaro.py:6165-6170`; an anchor that is missing stops the setup |
| `engines/qfn/tools/vision/CMakeLists.txt:113-141` | mtmd's `clip.cpp` replaced by a no-pad copy at configure time (Qwen4 VL rows; the pin pads to multiples of 32 and moves the rows - cosine 0.18 on some cells, :113-118) | `SAGUARO_VISION_QWENVL_NO_PAD`; the copy is rewritten when the pin's tree changes |

### 1.3 Targets that link the pin's libraries

| target | links | pin sources compiled into it | seat |
|--------|-------|------------------------------|------|
| `maya_kernels_cpu` | `ggml-cpu ggml-base` | - | `CMakeLists.txt:2600` (the CPU expert pool: native AVX rows + ggml-cpu's dots as reference/fallback) |
| `maya_mmq` (CUDA) | `ggml-base` + CUDA runtime | `quantize.cu`, `convert.cu`, `template-instances/mmq-instance-{q2_0 iq2_xxs iq2_xs iq2_s iq3_xxs iq3_s iq4_nl iq4_xs q8_0 iq1_s q2_k q3_k q4_k q5_k q6_k q5_0}.cu` (16), over the GLU-patched copy | `CMakeLists.txt:2752-2765`; `maya_prefill`/`maya_engine` link it (`:2766-2770`) - the GLM prompt path multiplies its experts with MMQ |
| `maya_mmq` (HIP) | `ggml-base hip::host roc::hipblas` | the same set minus q5_0, plus `src/prefill/moe_fused_rdna4.cu` | `CMakeLists.txt:2790-2807` |
| `maya_metal` | `ggml ggml-base ggml-cpu ggml-metal` | the patched ggml copy (sparse-mla + allocator patches) | `cmake/metal_backend.cmake:111` - the WHOLE GLM-5.3-Flash engine on ggml's graph API |
| `strata_kernels_cpu` | `ggml-cpu ggml-base` | - | `engines/qfn/CMakeLists.txt:2592` |
| `strata_mmq` | `ggml-base` (+ `CUDA::cuda_driver`) | `quantize.cu` (the overlay's copy when TQ is on), `mmq-instance-{q2_0 iq2_xxs iq2_xs iq2_s iq3_xxs iq3_s iq4_nl iq4_xs q8_0}.cu` (the 9 native-pack types), + the TQ overlay instances `{tq2_t tqk6 tqk7 iq1_m iq1_s}.cu` | `engines/qfn/CMakeLists.txt:2726-2759`; the natives beside it (`dp4a_mmq.cu`, `moe_fused.cu`, `moe_fused_iq.cu`, `mmq_nvfp4_w4a8.cu`) are in-tree |
| `strata_mmq_w4a4` | `ggml-base` | `mmq_nvfp4_w4a4.cu` (in-tree file, built against the pin's include path, 12x->12xa archs) | `engines/qfn/CMakeLists.txt:2756-2771` |
| `saguaro_kq` (DSO) / `saguaro_kq_tab` | `ggml-base` | `mmq-instance-{q4_k q5_k q5_1 q6_k}.cu` (+ `q8_0` in the tab lib) - Unsloth's UD-Q4/Q5/Q6_K_XL experts, loaded only for a model that asks | `engines/qfn/CMakeLists.txt:2858-2872, 2916` |
| `strata_mmq` (HIP wave32) | `ggml-base hip::host roc::hipblas` | the K-quants stay in-library on gfx906/wave32 | `engines/qfn/CMakeLists.txt:3118` |
| `strata_metal_host` | `ggml-cpu ggml-base` | - (from the required `SAGUARO_GGML_DIR`) | `engines/qfn/metal/CMakeLists.txt:140` - the QFN Metal engine's CPU rows + type traits |
| `maya-vision` | `mtmd llama` | the whole llama.cpp subdirectory (towers per `MAYA_VISION_TOWERS` = `glm5next;inkling2v;qwen2vl;qwen3vl`, `tools/vision/CMakeLists.txt:67`; `MAYA_VISION_FULL` off -> only what Maya runs, :58-66) | `tools/vision/CMakeLists.txt:88, 110` |
| `strata-vision` (+ `strata-vision-gguf-test`) | `mtmd llama` | same + the no-pad clip.cpp copy | `engines/qfn/tools/vision/CMakeLists.txt:110, 150, 191` |

Dev tools linking the llama lib directly: `tools/llm_logits_dump.cpp:76` and
`engines/qfn/tools/qwen4_dmtp/dump_dmtp_taps.cpp:58, 157` (`llama_model_load_from_file`). Python:
`tools/_paths.py:15-16` (`gguf_py()` -> `third_party/llama.cpp/gguf-py`) for `engines/qfn/tools/iq_fixture.py:38-40`
and `iq_pack.py:116, 123` (the fixture/packer tooling).

### 1.4 Header and layout consumers (which need the library vs only layouts)

- **113 files** across `src engines include tools serve tests bench` include a `ggml*` header (the plan's "106
  files include ggml/gguf headers" is close; the exact recount: **99** in `src`+`engines` alone, 113 with
  tests/tools/bench). By header: `ggml.h` 71, `ggml-common.h` 34, `ggml-cpu.h` 27, `ggml-alloc.h` 4,
  `ggml-backend.h` 4, `ggml-common-tq.h` 4 (files overlap).
- **Layout-only (the vendored copies serve them, no library):** the 34 `ggml-common.h` includes - the block
  structs and codebook grids of the native kernels (`src/kernels/cpu/iq_*.cpp`, `src/kernels/cuda/iq_kernels.cu`,
  `src/ds4/*`, `src/mm3/*`, `engines/qfn/src/kernels/cpu/*`, `engines/qfn/metal/kernels`, `src/prefill/*`).
  `third_party/ggml/ggml-common.h` and `engines/qfn/third_party/ggml/ggml-common.h` are already in-tree; Ken's
  Q6 says "ggml-common.h layouts may stay".
- **Need the library (or a native equivalent) today:**
  - `ggml.h` type traits / `to_float` / `ggml_row_size` / `ggml_type_size` / `ggml_blck_size` / `ggml_type_name`
    and the fp16 conversions, called from the engine cores: `src/core/glm_model.cu:492-493, 1832, 2444-2452,
    3266-3286`, `src/core/glm_prefill.cu:4351-4356, 4964-4971`, `src/core/glm_fast_path.cu:4038-4039, 5064-5065,
    8916-8921, 9059-9064` (embedding/head/verify dequant), `engines/qfn/src/core/mtp.cpp:263-297`,
    `engines/qfn/src/core/mtp_gguf.cpp:81-89` (`--mtp-q4`'s requantize), `engines/qfn/src/core/layer.cpp`,
    `verify.cpp`, `generate.cpp`.
  - `ggml-cpu.h`: `ggml_get_type_traits_cpu` / `ggml_cpu_init` / `ggml_cpu_has_avx2|avx512|avx` -
    `src/kernels/cpu/native_expert.cpp:27, 31` and the parity/bench files beside it, `src/ds4/ds4_iq_cpu.cpp`,
    `src/hy4/ds4/ds4_iq_cpu.cpp`, `src/ling/ling_parity.cpp`, `src/metal/expert_pool.cpp`, the 27-file list
    above (the CPU expert lane and its tests).
  - `ggml_quantize_chunk` / `ggml_quantize_init` (the activation quantizer): `src/ds4/ds4_iq_cpu.cpp`,
    `src/hy4/ds4/ds4_iq_cpu.cpp`, `engines/qfn/src/core/mtp*.cpp`, and the parity/bench tests.
  - `ggml-alloc.h` / `ggml-backend.h` / the full graph API: `src/metal/*` (5 files) and the two vision tools.
  - The pin's `gguf.h` (5 files): `src/metal/glm_metal_impl.hpp`, `engines/qfn/tools/vision/gguf_meta.h:168-177`
    (wraps `llama_model_load_from_file`), `strata_vision.cpp:254`, `tools/vision/maya_vision.cpp:111, 132`,
    `tests/ds4_gguf_expert_bench.cpp`.
- **NOT the pin** (in-tree hand-rolled, excluded from the counts): `gguf_lite.h` (`engines/qfn/metal/src`),
  `gguf_fixture.hpp` / `gguf_synth.hpp` / `gguf_ik2.hpp` (tests), `engines/qfn/tools/qfn_gguf_reader.py`
  ("Minimal GGUF v3 header reader - no ggml, no gguf-py", :1-8).

### 1.5 The GGUF readers

- **Native already (no pin):** `engines/qfn/src/artifact/gguf_reader.cpp` (the `strata-gguf` tool,
  `engines/qfn/CMakeLists.txt:523-526`; the reference implementation of ARCH §15's "GGUF v3 reader (mmap, no ggml
  dependency)"), `src/mm3/mm3_gguf.cu` + `mm3_gguf_host.hpp:1-3` (dequant transcriptions of ggml-quants.c's loops
  for Q4_K/Q5_K/Q6_K/Q8_0), `src/ds4/ds4_gguf.cu` + `ds4_gguf_cpu.cpp`, `engines/qfn/metal/src/gguf_lite.cpp`,
  `engines/qfn/tools/qfn_gguf_reader.py` (header-only), `src/strata_fmt/strata_inkling.cpp` (permutations only),
  `include/maya/artifact/dequant.hpp` + `engines/qfn/include/strata/artifact/dequant.hpp` (the transcribed
  `dequantize_row_*` for Q2_0/IQ4_NL/Q5_K/Q3_K/IQ4_XS, cited to the pin in comments).
- **On the pin:** the 5 `gguf.h` files above (the GLM Metal load path reads through `gguf_init_from_file`,
  `src/metal/glm_metal_load.cpp:125`, `glm_metal_dflash.cpp:103`; the vision tools read meta/vocab through the
  llama lib).
- **gguf-py (Python):** the fixture/packer tooling only (1.3).

## 2. Per piece: what we use, what native code already covers, the gap

### 2.A Type metadata, dequant, layout (the header edge)

- **Used:** the `ggml_type` enum and its constants, the type traits (`ggml_type_traits`, `->to_float`,
  `vec_dot_type`), `ggml_row_size`/`ggml_type_size`/`ggml_blck_size`/`ggml_type_name`, the fp16<->fp32 inline
  conversions, and the block structs/codebooks of `ggml-common.h` (34 includes, vendored).
- **Native coverage:** the dequant transcriptions exist twice already (`include/maya/artifact/dequant.hpp`,
  `engines/qfn/include/strata/artifact/dequant.hpp`, `src/mm3/mm3_gguf_host.hpp`), each cited to the pin and
  pinned by tests; the layouts are vendored. The `native_*` CUDA kernels (`src/kernels/cuda/native_*.cu`,
  `engines/qfn/src/kernels/cuda/native_*.cu` - mmvq/bf16/moe/router/rope/flash_attn, "Adapted from llama.cpp
  3cf03257", e.g. `src/kernels/cuda/native_mmvq.cu:1-3`, `include/maya/kernels/native_mmvq.hpp:9`) and
  `engines/qfn/src/kernels/cuda/iq_kernels.cu:1-6` ("transcribed from llama.cpp ... the block structs and
  codebook grids come from its ggml-common.h, included unchanged") are in-tree code that no longer calls the pin.
- **Gap:** one native type-traits header (enum + sizes + `to_float` for the types in use + the fp16 conversions)
  replacing the `ggml.h`/`ggml-cpu.h` includes in the engine cores and the CPU lane; the CPU feature probe
  (`ggml_cpu_has_*` -> cpuid); the vendored `ggml-common.h` stays (Ken's Q6).

### 2.B ggml-cpu - the CPU-lane dots

- **Used:** the reference and fallback for every CPU expert dot. The native rows must be BIT-EXACT against
  ggml-cpu's dots - `rows_match_ggml` (`src/kernels/cpu/native_expert.cpp:42-101`, 306 synthetic results per
  type) checks at first use and ggml's dots run with a stderr line when a native form does not match
  (`:135-137`); `native_expert.cpp:1-3`: "the activation quantizers and the row dot products are ggml-cpu's, so
  an IQ expert computes what llama.cpp's CPU backend computes for it". The prebuilt release (`MAYA_PORTABLE`/
  `SAGUARO_PORTABLE`, `CMakeLists.txt:59-66`, `engines/qfn/CMakeLists.txt:96-99`) is "ggml's CPU backend for any
  AVX2 CPU" - the pin IS the portable release's CPU lane.
- **Types/ISAs in use:** AVX-512 (VNNI+VBMI) rows for {Q4_K Q5_K IQ2_XXS IQ2_XS IQ3_XXS IQ3_S IQ2_S IQ4_XS}
  (`src/kernels/cpu/iq_avx512.cpp:404`), +IQ1_M on AVX2 (`iq_avx2.cpp:817`), the AVX1 128-bit rows
  (`iq_avx1.cpp`, Q2_K excluded, `native_expert.cpp:173`), the UD-Q4_K_XL rows {Q4_K Q6_K Q5_1 Q8_0}
  (`engines/qfn/src/kernels/cpu/kq_avx2.cpp:1-12`, bit-exact by construction), Q2_0 rows + the scalar quantizer
  (`q2_avx1.cpp`/`q2_avx2.cpp`, issue #1699), NVFP4 (`nvfp4_avx2/avx512.cpp`), the trellis rows TQ2_T/TQK6/TQK7
  (`tq_cpu/tq_avx2/tq_avx512.cpp` - measured ~2.3x FASTER than the fork's ggml-cpu AVX2 dot, `tq_avx2.cpp:10-12`),
  EXL3 (`exl3_cpu.cpp`), DS4's IQ rows (`iq2v_rows.cpp`, `iq3v_rows.cpp`, `ds4_iq512_kern.inc`), the Hadamard
  rotation. ISAs: AVX-512 / AVX2+FMA+F16C / AVX1 / the experimental SSE4.2 floor (`SAGUARO_ISA_FLOOR`,
  `engines/qfn/CMakeLists.txt:100-110`) / NEON on aarch64.
- **Native coverage:** all of the x86 rows above are in-tree, bit-exact-pinned, and chosen at run time behind
  `cpu_avx512_ok()`/`cpu_avx2_ok()`/`cpu_avx1_ok()` (the selection: `pick_rows`/`exact_rows`/`pick_rows1`,
  `src/kernels/cpu/native_expert.cpp:106-196`).
- **Gap:** (a) **the NEON lane** - aarch64 (DGX Spark / Grace) "take[s] the portable fallbacks and ggml-cpu's own
  NEON dot products for the native packs" (`CMakeLists.txt:74-75`; `GGML_CPU_ARM_ARCH armv8.6-a+dotprod+i8mm+fp16`,
  `:2522`) - no native ARM rows exist; (b) the fallback types/ISAs where `rows_match_ggml` fails (the MSVC
  Q5_K-contraction case, `native_expert.cpp:132`); (c) `ggml_quantize_chunk`/`ggml_quantize_init` (DS4 CPU,
  mtp-q4, tests); (d) the probe API (`ggml_cpu_init`, `ggml_cpu_has_*`); (e) the type-traits/to_float/row_size
  calls of 2.A. The fp16 conversions are `ggml.h` inlines - trivially vendorable.

### 2.C ggml-cuda MMQ - the prompt experts (the big piece, last by the plan)

- **Used:** the prompt path's routed-expert matmuls - `maya_engine`/`maya_prefill` (GLM, `CMakeLists.txt:2766-2770`)
  and `strata_prefill` (QFN) - plus the HIP dense GGUF projections (`SAGUARO_DENSE_MMQ`). From the pin: the MMQ
  instances, the scheduler (`mmq.cuh`), the per-(type, J, fallback, cc) tile-config tables
  (`ggml_cuda_mmq_get_config`, called at `engines/qfn/src/prefill/moe_mmq.cu:467-473, 737-759`), the device info
  (`ggml_cuda_info()`, `smpbo`), the q8_1 activation quantizer (`quantize.cu`), `convert.cu`, and the host
  symbols of ggml-cuda.cu in `src/prefill/ggml_cuda_host.cu` (232 lines maya / 148 lines QFN:
  `ggml_cuda_error`, `ggml_cuda_get_device`, the pool slab on the maya side); `turing_mma_available` is a
  pinned-ggml-cuda symbol `src/prefill/moe_mmq.cu:180` calls).
- **Types:** maya 16 - `q2_0 iq2_xxs iq2_xs iq2_s iq3_xxs iq3_s iq4_nl iq4_xs q8_0 iq1_s q2_k q3_k q4_k q5_k q6_k`
  (+`q5_0` for OrcaRouter Q4_K_S, `engines/qfn/CMakeLists.txt:2705-2707`); QFN the 9 native-pack types
  (`SAGUARO_MMQ_TAB_TYPES`, :196-197) + the K-quants {q4_k q5_k q5_1 q6_k} (Unsloth's UD-Q4/Q5/Q6_K_XL,
  `SAGUARO_MMQ_KQUANTS`, the `saguaro_kq` DSO, :2730-2745) + the TQ overlay {tq2_t tqk6 tqk7} + iq1_m/iq1_s;
  NVFP4 is native already (`mmq_nvfp4_w4a8.cu` default, `mmq_nvfp4_w4a4.cu` for RTX 50's FP4 MMA, :2756-2771).
- **Backends in use:** sm_6x (the P40 read path), sm_75 (the Turing mma gate for the GLU fusion), sm_80+, sm_90,
  sm_120/121 (RTX 50; the `native` default = the build PC's cards, below sm_60 refused, `CMakeLists.txt:120-207`);
  HIP gfx906 (MI50 wave64, the compat layer at `include/maya/hip_compat`), gfx1100/1101-03/1150/1151 (RDNA3 WMMA),
  gfx1200/1201 (RDNA4 WMMA `_gfx12`, `engines/qfn/include/strata/kernels/gfx_arch.hpp:28-30`); the vision tools
  additionally build ggml-cuda/ggml-hip/ggml-sycl/ggml-metal for GPU picture reading
  (`tools/vision/CMakeLists.txt:14, 48`; `engines/qfn/tools/vision/CMakeLists.txt:20-33`).
- **Native coverage already (the "QFN prompt MMQ stack" of the plan):** `dp4a_mmq.cu` - the Pascal int8 dp4a
  expert tiles for {Q4_K Q5_K Q6_K Q5_1 Q8_0} (`engines/qfn/include/strata/kernels/dp4a_mmq.hpp:343-348`,
  `SAGUARO_MMQ_DP4A=1`, CUDA-only, all-cards-6.x rule); `moe_fused.cu` - the Q2_0 pack's prompt experts on
  Strata's own int8 tensor-core kernels (`SAGUARO_PF_FUSED=1`, sm_80+; the exact int32->float trick,
  `moe_fused.cu:1-12`); `moe_fused_iq.cu` - the native packs' prompt experts on the same fused int8 kernels
  (IQ2_XXS/IQ2_XS/IQ2_S/IQ3_XXS/IQ3_S/IQ4_XS/IQ4_NL/Q2_0 codes, :1-14); `moe_fused_rdna4.cu` - the HIP GLM prompt
  experts on RDNA4 WMMA (IQ2_S/IQ3_XXS down at 256-value blocks); `wmma_gemm.cu` - the RDNA3/4 WMMA FP16/BF16 GEMM
  (gfx1100 + gfx1201); `moe_mmq_tab.cuh` - the pointer-table MMQ (a Strata-side copy of the scheduler,
  fingerprint-gated, `SAGUARO_MMQ_DIRECT`/`SAGUARO_MMQ_TAB`); the sm75 INT8 mma decode experts
  (`include/strata/kernels/sm75_mma.hpp` + `iq_kernels.cu`'s `sm75_mma_kernel`, `SAGUARO_SM75_EXPERT_MMA` -
  decode, not prompt, but the same int8-exactness method, pinned on CPU at `sm75_mma_test.cpp:1-25`).
- **Gap:** on CUDA the K-quants (the `saguaro_kq` DSO), `q2_k q3_k q6_k iq1_s q5_0` and the TQ types are still
  the pin's instances; the tile-config tables, the device info and the activation quantizer are the pin's; the
  GLU fusion is a patch on the pin's mmq.cuh; the tab copy dies with the pin unless its copy is owned and its
  fingerprint gate rebased. A native replacement must cover every (type, arch) pair the dispatch can reach, or
  keep the FP16 dequant fallback for the rest (as today: "Without the file the engine runs them on the FP16 prompt
  path", `engines/qfn/CMakeLists.txt:2852`).

### 2.D ggml-metal - the GLM Metal stopgap

- **Used:** `maya_metal` (`cmake/metal_backend.cmake:107-111`) runs the WHOLE GLM-5.3-Flash engine on ggml's graph
  API - `ggml_init`/`new_tensor_*`/`build_forward_expand`/`graph_compute`, `ggml-alloc`, `ggml-backend`,
  `ggml-cpu` for the CPU-side ops, `ggml-metal` for the shaders - with the two patches of 1.2 (the sparse-MLA
  kernel; the allocator free-blocks fix) and the pin's `gguf.h` for loading. The Apple build is "maya-metal ...
  and nothing else" (`CMakeLists.txt:108, 113-116`); CI's metal + qfn-metal jobs build it
  (`.github/workflows/macos.yml:18, 127`).
- **Native coverage:** `engines/qfn/metal` is the native-Metal precedent - own MSL kernels compiled at run time
  (`kernels/*.metal`), the metal-cpp device runtime, `gguf_lite`, `ref_quant`, the metal_compat shim - and it
  uses the pin ONLY for type traits + ggml-cpu rows (`GGML_METAL OFF`, `engines/qfn/metal/CMakeLists.txt:90-108`).
  No native GLM Metal engine exists.
- **Gap:** everything GLM-on-Metal. Replacing it means a native GLM engine in the QFN-Metal style (DSA attention
  including the sparse kernel, the expert pool, the dflash path, an allocator without the pin's fragmentation
  bug) - or folding GLM into the QFN Metal engine. Ken's Q6 keeps the stopgap in 1.4.

### 2.E mtmd - the vision encoders

- **Used:** the picture readers. `maya-vision` (GLM's vision-glm through the `glm5next` tower, Inkling-2 through
  `inkling2v`, plus `qwen2vl`/`qwen3vl`; `MAYA_VISION_TOWERS`, `tools/vision/CMakeLists.txt:67`) and
  `strata-vision` (Qwen4/Q3.6 VL; the no-pad clip.cpp copy, :113-141). The server spawns them as processes
  (`serve/server.py`'s vision config; `engines/qfn/src/program/generate.cpp:1291, 17204` reads the `SVE1`
  embedding records - the process ABI is the contract, not the library). The towers themselves are patched INTO
  the pin's mtmd at setup (1.2), and `MAYA_VISION_FULL` off keeps only what Maya runs (:58-66).
- **Native coverage:** four native towers already exist - DS4 (`src/ds4/ds4_vision.cu`, `CMakeLists.txt:1106`),
  MM3 (`src/mm3/mm3_vision.cu`), HY4 (`src/hy4/hy4_vision.cu`, :1362), Ling (`src/ling/ling_vision.cu`, :1849) -
  plain CUDA/cublas + the runtime, no mtmd, no ggml; the server only resizes (`serve/ds4_vision.py`,
  `serve/mm3_vision.py`, `serve/hy4_vision.py`; `serve/server.py:20-22`). DS4's engine refuses pictures without
  its own tower (`src/ds4/ds4_main.cpp:1902`).
- **Gap:** native encoders + preprocessors (resize/pad/positions/merge) for `glm5next`, `qwen2vl`, `qwen3vl`,
  `inkling2v`; mmproj reading through the native reader; the image-parity method (the precision script
  `tools/vision/ggml_vision_precision.py`, the image check of `docs/AMD_SAGUARO.md:159` as the bar). The llama-lib
  edge goes with it: the tools' meta/vocab reading (`gguf_meta.h:168-177`) moves to the native reader.

### 2.F The llama lib and gguf-py edges

- **Used:** `llama_model_load_from_file` for the vision tools' meta/vocab and the two dev tools (1.3); gguf-py for
  `iq_fixture.py`/`iq_pack.py` (1.3). The QFN engine itself never links llama - only ggml (2.B/2.C) - and the
  engines DS4/MM3/HY4/Ling link neither.
- **Gap:** small - the dev tools are diagnostics (rewrite against the native reader or drop); the fixture tooling
  can freeze its fixtures (data) instead of carrying gguf-py.

## 3. The replacement order, parity, speed, cards, sizing

### 3.0 Step 0 - what the 1.4 kernel registry must do now vs later

Ken's Q6 (ref/DECISIONS-ken-metal-unify.md:29): "In 1.4: the kernel registry treats every ggml kernel as a
replaceable entry (no baked-in calls)." The registry's design already exists - `ref/ARCH-saguaro.md:398-425`
(4.1): variants registered `{op, needs: Capabilities, exactness, quant, targets}`, `pick(op, quant, device)` takes
the best variant the device's own class declares; `ref/PLAN-migration.md:253` (P6 item 3, 1.4.3) seats it, and
P6 item 6 turns today's arch tables (`arch_defaults.cpp`, `nv_defaults.cpp`) into rows.

**What 1.4 must do now (the seam, inside P6's existing scope):**
1. The registry schema carries a `provider` field (and the generated-file rule of `ref/ARCH-saguaro.md:1015`
   covers it): a ggml kernel is registered as an entry like any other - one entry per (op, quant, ISA-group),
   `provider: ggml`, pointing at the ggml function/instance - so dispatch never names ggml directly.
2. The call sites that reach ggml today become registry dispatch: the CPU expert lane's dot selection
   (`pick_rows`/`exact_rows`, `src/kernels/cpu/native_expert.cpp:106-196`), the MMQ type list
   (`SAGUARO_MMQ_TAB_TYPES`' pattern, `engines/qfn/CMakeLists.txt:196-199` - already data, seat it in the
   registry), the Metal engine's op set (later), the vision towers (later).
3. Each entry carries its `exactness` class (bitwise vs KL) as DATA, so a replacement's gate is a registry
   property, not a convention - the parity method of 3.2 hangs off it.
4. The arch tables become rows (P6 item 6) - the MMQ config tables and the IL tables
   (`mmvq_il_table.hpp`) are rows' natural first tenants.

**What 1.4 must NOT do:** write any native variant, remove the pin, or restructure call sites beyond the seam.
The pin stays until the last piece lands (Ken: "after 1.4, piece by piece").

**Later (post-1.4):** each replacement registers a native variant under the same {op, quant} with its own
provider; `pick()` prefers it once its parity+speed gate passes; the ggml entry is deleted per piece; the pin
(leaves 1-7 of section 1.1) is removed when the last ggml entry is gone. The registry never needs a second
redesign - that is the whole point of doing the seam in 1.4.

### 3.1 The order (self-contained first, MMQ last)

| step | piece | why here |
|------|-------|----------|
| 0 | the 1.4 registry seam (3.0) | the prerequisite; inside P6, no pin removal |
| 1 | type traits / dequant / layout (2.A) | the most self-contained: the transcriptions exist, the layouts are vendored, the consumers are a known list; everything later reuses its native traits |
| 2 | the CPU-lane dots (2.B) | Ken's Q6's first piece; the x86 rows exist - only NEON + the fallback closure + the quantizer/probe remain; CPU-only parity, no card |
| 3 | mtmd (2.E) | Ken's Q6's second piece; the native-tower precedent (DS4/MM3/HY4/Ling) is in-tree; the process ABI keeps the server untouched |
| 4 | ggml-metal (2.D) | Ken's Q6's third piece; the largest single rewrite after MMQ; Mac-only cards; the stopgap lives until it lands (1.4 keeps it) |
| 5 | ggml-cuda MMQ (2.C) | LAST by the plan and Ken's Q6 ("+ our mmq-fused-swiglu.patch last"); the most types x the most archs; the natives cover a shrinking remainder |

### 3.2 Parity method per step (bitwise vs KL)

- **Step 1:** BITWISE - `memcmp` against the pin's `dequantize_row_*` (the method the existing transcriptions
  and `sm75_mma_test.cpp`'s check 1 already use); the oracle is a frozen pinned-ggml build (see QUESTIONS Q2).
- **Step 2:** BITWISE - the `rows_match_ggml` method IS the gate (`native_expert.cpp:42-101`, `native_expert_parity`);
  NEON rows must reproduce ggml-cpu's NEON dots bit for bit or the lane keeps ggml's (the fallback stays honest).
- **Step 3:** embeddings BITWISE where the arithmetic order is kept (the native towers' matmuls are cublas/TC -
  order differs from mtmd's, so: cosine on the embeddings per `ggml_vision_precision.py`, then the ANSWER-level
  image check (`docs/AMD_SAGUARO.md:159`'s method) and, for the text answer after a picture, KL
  (`tools/qfn/kl.py`'s method) - the rounding-changing class.
- **Step 4:** the GLM Metal answers BITWISE against the CUDA GLM reference where the kernels' order allows
  (`metal_model_test` runs the CUDA engine's GLM gates on maya-metal - the precedent), else KL on the Mac;
  the allocator patch's regression (`metal_allocator_free_blocks_test`) stays as-is.
- **Step 5:** BITWISE where the order matches - the `prefill_mmq_tab_test` method (memcmp vs the gathered MMQ,
  NaN-guarded) and `prefill_fused_iq/fused_moe/scatter/kquant_test`; KL (`tools/qfn/kl.py`, the frozen
  `kl-set.json`) for the rounding-changing class (the sm75_mma precedent: "judged on the card with tools/qfn/kl.py",
  `sm75_mma_test.cpp:19-25`; the `SAGUARO_Q8_SM60` precedent, `docs/SETTINGS.md:2525`).

### 3.3 Speed bars (vs the pinned ggml as the reference - Ken's Q6)

- Step 2: `glm_cpu_bench` (`src/core/glm_cpu_bench.cpp`) - the native rows must not regress against ggml-cpu's
  dots on the same box (the trellis rows already beat the fork's by ~2.3x, `tq_avx2.cpp:10-12`); the portable
  release's AVX2 lane must not slow down (it IS ggml-cpu today).
- Step 3: the encoder's wall time per picture (the vision tools' own timing) against the pinned mtmd on the same
  card; the GPU vision path against ggml-cuda's.
- Step 4: `metal_model_test`'s timings + `tools/qfn/speed.py`'s decode/prompt-read on the Mac against maya-metal.
- Step 5: `mmq_expert_bench`, `glm_mmq_glu_test --bench` (Maya-L's shape), `tools/qfn/speed.py` (prompt-read
  tok/s) per card against the pinned MMQ instances.

### 3.4 Card checks (the GPU work - listed for the manager, never run here)

Per piece, the checks that need a card (all exist as tooling): step 3 - one CUDA card for the GPU vision path
(`MAYA_VISION_CUDA`/`SAGUARO_VISION_CUDA`) + the image check; step 4 - a Mac (`ctest -L gpu-metal`, Ken's Q5's
gate round; `metal_model_test`, `metal_sampler_test`, `metal_serve_test`, `metal_allocator_free_blocks`); step 5 -
the full card matrix the MMQ dispatch reaches: P40 (sm_61, the dp4a tiles), T4 (sm_75), an sm_80+ card, an
sm_120 card (RTX 50, the w4a4 instance), MI50 (gfx906), RX 7900 XTX (gfx1100), R9700/9070 XT (gfx1201) -
`prefill_mmq_*_test` + `glm_mmq_glu_test` + `mmq_qwen4_parity` + `mmq_nvfp4_parity` + `mmq_expert_bench` per arch,
then `tools/qfn/kl.py` + `tools/qfn/speed.py` per replaced type, and `tools/qfn/build_hip.sh` for the HIP compile.

### 3.5 Sizing (agent-hours)

Calibration note: the run brief says past estimates ran ~10x high; the numbers below are sized with that in
mind - they are the low side, and the two biggest steps carry the widest ranges because their uncertainty is
real (step 4's shape depends on QUESTIONS Q5's answer; step 5's on Q6's).

| step | piece | agent-hours | notes |
|------|-------|------------:|-------|
| 0 | the 1.4 registry seam | 8-16 | inside P6's existing 55-94 h (PLAN-migration P6); the schema's provider field + seating the four call-site families |
| 1 | type traits/dequant/layout | 10-20 | the transcriptions exist; unify + rewire the known include list + the memcmp parity |
| 2 | CPU-lane dots | 20-40 | NEON rows are the bulk (aarch64 = DGX Spark/Grace); the fallback closure + quantizer + probe are small; CPU-only |
| 3 | mtmd native towers | 30-60 | 4 towers + preprocessors + mmproj reading; the ds4/mm3 precedent halves the design work; the process ABI keeps serve/ untouched |
| 4 | GLM Metal native | 60-120 | the largest rewrite after MMQ; Mac-only cards; may shrink to "fold GLM into the QFN Metal engine" (QUESTIONS Q5) |
| 5 | ggml-cuda MMQ native | 80-160 | the most types x archs; the tab/fused/dp4a natives shrink the remainder; the config tables + quantizer + GLU patch are the long tail |
| | **total** | **210-420** | the 1.4-critical part is step 0 only |

### 3.6 What gets removed when the last piece lands

The 7 fetch sites of 1.1, the 5 CI checkouts + the windows tarball, setup.py's `get_llama_cpp()` (its ggml and
mtmd halves; the gguf-py half goes with QUESTIONS Q9's answer), the 3 patches + the overlay + the fingerprint
gate (rebased or owned per step 5), the vendored `ggml-common.h` MAY stay (Ken's Q6). `serve/qfn_engine.py` is
untouched by any of this: in this tree it is a hand-written driver ("This file is the source: edit it directly",
`serve/qfn_engine.py:1-4`), and the process ABIs the engine and the server share (BGEN/BDONE/BSTOP, the SVE1
vision records) are the contract every step keeps - no serve/ change in any step.

## 4. What changed, files, tests

- **What changed:** nothing in the tree but the two deliverables. No code, no build, no card (the plan's own
  constraint, line 1: "NO code, no card").
- **Files:** `REPORT-pin-free-inventory.md` (this file) + `QUESTIONS-pin-free-inventory.md` - the plan's last
  line: "Commit those two files only." Both committed in one commit (steps 1-3 produced no tracked-file changes;
  their working record is the gitignored `scratch/pin-inventory-notes.md`).
- **Tests run: none.** The plan names no test modules ("Run ONLY the test modules the plan names" - it names
  none), and the job forbids code and card work, so nothing was built or executed. The CPU-only/no-GPU rule held
  trivially: no CUDA/HIP binaries, no engine, no nvidia-smi.
- **Open questions:** `QUESTIONS-pin-free-inventory.md` (10, each with a recommendation).
- **GPU work owed to the manager (none now; per-piece when the steps run):** section 3.4's list - step 3's vision
  card check, step 4's Mac gate round, step 5's card matrix. Nothing in this job owes a card.

## 5. Plan conformance and rules

- PLAN-pin-free-inventory.md items 1-3 done in order (the inventory with file:line, the per-piece analysis, the
  order + parity + speed + cards + sizing + the registry's now-vs-later); the two named files written; those two
  files only committed. The plan's "106 files include ggml/gguf headers" recount: 99 in src+engines, 113 with
  tests/tools/bench (section 1.4).
- No GPU, no engine, no nvidia-smi; no CUDA/HIP test binaries; every shell command used relative paths and every
  file-tool path stayed inside the worktree (nothing outside it was read, listed or written); scratch/ for the
  working notes; no sub-agents; no questions asked mid-run; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`;
  no `git add -A` (the two files by name); no Co-Authored-By / Claude-Session / Assisted-by lines.