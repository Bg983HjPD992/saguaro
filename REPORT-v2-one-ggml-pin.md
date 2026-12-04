# V2 report - one llama.cpp/ggml pin for every engine: 3cf03257f -> 59b716523

Base: the v1 branch (saguaro/q1-v1-vendor-ggml at 4f69741d5, ggml vendored in-tree). No GPU touched (GPU code only
compiled), temp files under `scratch/`, no path outside the worktree read or written.

## 1. Inventory - what each engine takes from ggml / llama.cpp

The shared pin this branch builds with is `setup.py:29` `LLAMA_CPP_COMMIT = 3cf03257f...`, and the vendored folder
`third_party/ggml/VERSION.txt` (ggml core + CPU backend + GGUF + the CUDA MMQ sources, 391 files). The Mac's Qwen4
Metal engine is the other pin: `saguaro.py:9962` (branch saguaro/qwen4-next) `QWEN4_METAL_LLAMA =
"59b716523f1ba73be12a9f0f51eb4c072b7fa523"`.

1. **CUDA engine "maya" (GLM/DS4/MiniMax/Hy4/Ling/Inkling/ik2, top-level `CMakeLists.txt`)** - ggml only, no libllama.
   - ggml from the vendored folder: `CMakeLists.txt:1985` (`-DMAYA_GGML_DIR` override), `:2016-2019` (`_maya_gg` =
     `third_party/ggml/ggml` by default), `:2021` `add_subdirectory`; the 31 kernel/test targets read `ggml-common.h`
     from `third_party/ggml/ggml/src` (e.g. `:172`, `:695`, `:887`).
   - CPU backend: `maya_kernels_cpu` links `ggml-cpu ggml-base` (`CMakeLists.txt:2074`); the prompt MMQ `maya_mmq`
     links `ggml-base` (`:2189` CUDA, `:2226` HIP). ggml's GGUF reader (`ggml/src/gguf.cpp`, part of ggml-base) is
     compiled and linked with it.
   - CUDA MMQ prompt path: a build-tree copy of the vendored ggml-cuda with `third_party/ggml/mmq-fused-swiglu.patch`
     applied: `CMakeLists.txt:2126-2162`.
   - GGUF parsing of model files is OUR reader (`include/maya/artifact/gguf_reader.hpp`); no `llama.h` include exists
     anywhere on this branch (verified by grep over `src/`, `engines/qfn/`).
   - HIP engine: the same vendored ggml; `saguaro.py:3069/3073` pass `-DMAYA_GGML_DIR=` / `-DSAGUARO_QFN_GGML_DIR=`;
     `tools/check_hip_compat.py` scans the engines' own sources against `include/maya/hip_compat/` (main() at
     `tools/check_hip_compat.py:256`).
2. **QFN engine (q36/qwen35, `engines/qfn/CMakeLists.txt`)** - ggml only, no libllama.
   - Vendored ggml default: `:19` (`SAGUARO_REPO_GGML`), `:1909-1913` (`_strata_gg`, `add_subdirectory`,
     `SAGUARO_GGML_DIR` overrides); `strata_kernels_cpu` links `ggml-cpu ggml-base` (`:1966`); `strata_mmq_w4a4`
     `:2103`, `strata_mmq` `:2157`, `strata_kq` `:2187` link `ggml-base`.
   - Trellis tq overlay (the agentionai TQ2_T/TQK6/TQK7 MMQ types on upstream sources):
     `engines/qfn/CMakeLists.txt:2026-2039` -> `engines/qfn/cmake/strata_ggml_tq_overlay.cmake`; a configure-time
     overlay of the pinned `ggml.h`, `mmq.cuh`, `mmq-load-tiles.cuh`, `common.cuh` + `mmq-config-*.cuh` edited at
     text anchors - "Every edit is anchored on pinned text; if an anchor is missing (another llama.cpp), ... the
     trellis MMQ stays off" (`strata_ggml_tq_overlay.cmake:12-14`); `ggml/src/ggml-common-tq.h` (the fork header,
     agentionai 073bc9e68) is configured from the vendored folder (`engines/qfn/CMakeLists.txt:2036`).
   - MMQ pointer-table fingerprint: `engines/qfn/CMakeLists.txt:2112` `_strata_mmq_tab_known 36e4dc71...` = SHA-256
     of `mmq.cuh`'s mirrored region; the mirror itself is `engines/qfn/src/prefill/moe_mmq_tab.cuh` ("Mirrored from
     llama.cpp 3cf03257f..." `:6`; signature `static_assert`s `:58-63`).
   - Its GGUF parsing is also OUR reader (`engines/qfn/include/strata/artifact/gguf_reader.hpp`, 855 lines); the many
     "Adapted from llama.cpp 3cf03257f" kernel headers (`engines/qfn/src/kernels/cuda/native_*.cu` etc.) are ports
     with provenance comments - they compile independently of the pin.
3. **GLM Metal engine (`src/metal`, `cmake/metal_backend.cmake`)** - ggml + ggml-metal, no libllama, and a full
   checkout is REQUIRED (ggml-metal is not vendored): `cmake/metal_backend.cmake:15`; the no-checkout FATAL_ERROR
   names the pin at `:34-39` (`_maya_pin` at `:35` - a second hard-coded pin text). ggml is built from a build-tree
   copy with `third_party/ggml/metal-sparse-mla.patch` + `metal-allocator-free-blocks.patch` applied (`:42-48`);
   links `ggml ggml-base ggml-cpu ggml-metal` (`:106`). Uses ggml's GGUF C API (`src/metal/glm_metal_impl.hpp:10`
   includes `gguf.h`; loader `src/metal/glm_metal_load.cpp`). Installer side: `saguaro.py:3179` passes
   `-DMAYA_GGML_DIR=<checkout>`.
4. **QFN Metal window (`engines/qfn/metal`)** - ggml only, vendored by default: `CMakeLists.txt:77-97`
   (`SAGUARO_GGML_DIR` empty -> `third_party/ggml/ggml`, `add_subdirectory`), `GGML_COMMON` from the folder (`:33`),
   links `ggml-cpu ggml-base` (`:124`) plus its own metal-cpp runtime (`:59-64`) and MSL kernels - no libllama and
   no upstream ggml-metal. `tools/gen_tq_lut.py:16` reads `third_party/ggml/ggml/src/ggml-common-tq.h` for the LUT.
   Installer side: `saguaro.py:3145`.
5. **Mac Qwen4 Metal engine (`src/metal/qwen4`, target `saguaro-qwen4-metal`)** - THE OTHER PIN; the engine lives on
   the unmerged branches saguaro/mac-qwen4-metal / saguaro/qwen4-next (not in this branch's tree; inventoried from
   git objects). **libllama + ggml + ggml-metal at 59b716523**: `src/metal/qwen4/CMakeLists.txt` (qwen4-next)
   requires `LLAMA_DIR/include/llama.h` (`:13-14`) and links `llama ggml ggml-base ggml-cpu` from `LLAMA_BUILD/bin`
   (`:19`); `saguaro.py:9976-10014` (qwen4-next) `qwen4_metal_build_step()` downloads the 59b716523 zip via
   `setup.get_llama_cpp_at` (`:9998`) into `third_party/llama.cpp-59b716523`, builds the `llama` target with
   `-DGGML_METAL=ON` (`:10002`) and stamps `{"llama": 59b7165...}` (`:10013`). Its own ggml-metal patches (commit
   0b2eb6a5e: `src/metal/qwen4/patches/0001-metal-fa-sparse-gqa.patch` "made for llama.cpp 59b716523"; commit
   0df7327c2: `0002-metal-lightning-indexer-few-heads.patch`) - branches carrying them: saguaro/mac-qwen4-prefill,
   saguaro/fix-1211, saguaro/mac-ik2-metal, saguaro/opus-qwen4-split-pipe.
6. **The pinned checkout's non-compile consumers** (setup.py's pin, downloaded, not built): gguf-py (pack steps),
   mtmd (vision), and the Metal checkouts - `setup.py:29-30` (pin/zip), `get_llama_cpp()` `:706`, the source digest
   `:933`. `tools/qfn/build.sh:11` names the pin in a comment; `engines/qfn/metal` and the docs
   (`README.md:104`, `docs/SETUP.md:171`, `docs/DIVERGENCE.md:750`) reference the vendored folder.

Pin texts a bump must move: `setup.py:29`, `third_party/ggml/VERSION.txt:2` (via `tools/vendor_ggml.py`),
`cmake/metal_backend.cmake:35`, `tools/qfn/build.sh:11` (comment), and - content, not text -
`engines/qfn/CMakeLists.txt:2112` + `engines/qfn/src/prefill/moe_mmq_tab.cuh` if the new `mmq.cuh` moved the
mirrored region, the three `third_party/ggml/*.patch` if their targets moved, and the tq overlay's anchors.
