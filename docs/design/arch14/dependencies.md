# arch14-deps - bundled / third-party dependencies per engine

INVENTORY ONLY for the 1.4 architecture rework (Ken 12-06: binaries + one shared core/platform layer + nothing
machine-specific at build time). Base: saguaro/dev @ `ec20e9978`. Nothing here is built, run or changed; every
line was read from the tree.

## The engines this covers

| Program (file name) | CMake target(s) | Model(s) | Where |
| --- | --- | --- | --- |
| saguaro-glm | `maya` (+ `maya-metal` on Apple Silicon) | GLM-5.3-Flash | top-level `CMakeLists.txt` |
| saguaro-ds4 | `maya-ds4` | DeepSeek-V4.1-Flash | top-level `CMakeLists.txt` |
| saguaro-mm3 | `maya-mm3` | MiniMax-M3.1-Flash | top-level `CMakeLists.txt` |
| saguaro-hy4 | `maya-hy4` | Hy4-Flash | top-level `CMakeLists.txt` |
| saguaro-ik2 | `maya-ik2` (CUDA/HIP), `saguaro-ik2`, `maya-ik2` SYCL variant | Inkling 2 Mini | top-level `CMakeLists.txt` |
| saguaro-ling | `saguaro-ling` | Ling-3.2-air | top-level `CMakeLists.txt` |
| saguaro-qfn | `strata` (OUTPUT_NAME `saguaro-qfn`) + `strata_kq`, `strata_kq_tab` | Qwen3.8-Flash-Next, Qwen4-35B-A3B | `engines/qfn/` (own CMake project, built by the top level via `ExternalProject`, `CMakeLists.txt:2527-2640`) |
| vision-glm | `maya-vision` | image encoder (llama.cpp's mtmd) | `tools/vision/` |
| vision-qfn | (engines/qfn's vision build) | Qwen3.8-Flash-Next's tower | `engines/qfn/tools/vision/` |
| (Python) serve/ + tools/ + saguaro.py | - | the server, setup, packers, monitor | `serve/`, `tools/`, `saguaro.py`, `setup.py` |

The QFN engine (`engines/qfn`) is a port of Strata carried as its own CMake sub-project (`docs/DIVERGENCE.md:17`);
its target names (`strata`, `strata_core`, ...) shadow the top level's, which is why the top level builds it as an
ExternalProject. The attribution table in `docs/DGX_SPARK_BUILD.md:56-65` covers the same ground for one machine;
this document is the per-engine inventory the 1.4 rework needs.

## 1. llama.cpp (the one big fetched dependency)

llama.cpp is **not in git**: `.gitignore:34` ignores `/third_party/llama.cpp/`, and the setup downloads it at the
pinned commit. One commit pin serves every engine and every tool:

| file:line | what | which engines | suggested 1.4 handling |
| --- | --- | --- | --- |
| `setup.py:30-31` | `LLAMA_CPP_COMMIT = 3cf03257f219...` + the zip URL - THE pin | all (source of ggml, gguf-py, mtmd) | keep one pin, but move it out of `setup.py` into the shared platform layer's config; a binary release must not need it at install time |
| `setup.py:773-810` | `get_llama_cpp()`: downloads the zip to `third_party/llama.cpp` (no git) | all build paths | a binary release ships the built artifacts and drops this download; keep it only for source builds |
| `CMakeLists.txt:2203-2214` | `FetchContent_Declare(maya_llamacpp ...)` at the same commit - ggml built static for the CPU IQ experts (`MAYA_NATIVE_EXPERTS`, `CMakeLists.txt:2168-2226`); overridable with `-DMAYA_GGML_DIR` | saguaro-glm/ds4/mm3/hy4/ik2/ling (CPU lanes) | configure-time network fetch = machine-specific build. 1.4: vendor one pruned ggml copy in-repo (or pre-build it) so no engine fetches at configure time |
| `cmake/metal_backend.cmake:37-45` | the same `FetchContent` for maya-metal's ggml (Metal backend) | maya-metal | same: one shared vendored ggml for every backend |
| `engines/qfn/CMakeLists.txt:1923-1933` | `FetchContent_Declare(strata_llamacpp ...)` at the same commit; overridable with `-DSAGUARO_GGML_DIR` (`:1880`) | saguaro-qfn | same; the QFN sub-project must stop fetching independently - one pin, one copy |
| `CMakeLists.txt:2533` | `SAGUARO_QFN_GGML_DIR` defaults to `third_party/llama.cpp` for the QFN ExternalProject | saguaro-qfn | keep: the top level already points QFN at the one checkout |
| `engines/qfn/CMakeLists.txt:759-762` | `SAGUARO_ORACLE_SOURCE_DIR` / `SAGUARO_ORACLE_BUILD_DIR`: a pinned llama.cpp build for independent CUDA parity tests (dormant: the targets that used it were pruned, `:763-764`) | saguaro-qfn tests | drop in 1.4 (dead knobs) |
| `engines/qfn/src/prefill/moe_mmq_tab.cuh:1-12` | a mirror of llama.cpp's `ggml-cuda/mmq.cuh` at the pin (SAGUARO_MMQ_DIRECT's pointer-table MMQ); verified against the fetched tree at configure time (`engines/qfn/CMakeLists.txt:105-111`) | saguaro-qfn (CUDA prompt path) | 1.4: this is a vendored fragment of llama.cpp - keep it beside the shared ggml copy, and keep the configure-time identity check |
| `tools/vision/CMakeLists.txt:13,96` | `LLAMA_DIR` = `third_party/llama.cpp`; links `mtmd` + `llama` (only the towers listed in `MAYA_VISION_TOWERS`, `:66-67`) | vision-glm | the binary release ships `vision-glm` prebuilt; the source build keeps this |
| `engines/qfn/tools/vision/CMakeLists.txt:19,96-119` | the same, plus a build-time rewrite of a copy of mtmd's `clip.cpp` (the pin's padding breaks Qwen4's rows) | vision-qfn | 1.4: the patched file belongs in the vendored copy, not a configure-time patch of a download |
| `ref/upstream-llama.cpp/README.md:1-20` | read-only citation snapshot instructions: upstream master @ `272aad8b9` (a DIFFERENT, newer commit than the build pin), fetched on demand, never compiled | docs / `ref/glm.py` parity specs | keep out of any release; note the two pins (build `3cf03257`, citations `272aad8b9`) so nobody conflates them |

## 2. ggml and the ggml-derived vendored files

| file:line | what | which engines | suggested 1.4 handling |
| --- | --- | --- | --- |
| `third_party/ggml/VERSION.txt:1` | the pin `3cf03257f219...` (same commit as `setup.py:30`) | all | one source of truth for the pin |
| `third_party/ggml/LICENSE` | MIT, ggml authors | all | ship with any binary release (attribution) |
| `third_party/ggml/ggml-common.h` | llama.cpp's block structs + i-quant codebook grids; included by the CPU IQ kernels (`src/kernels/cpu/iq_avx512.cpp:18` and friends) and `src/kernels/cuda/iq_kernels.cu:5` (include dir wired at `CMakeLists.txt:811`) | saguaro-glm/ds4/mm3/hy4/ik2/ling | deduplicate with the QFN copy (below) - one shared `ggml-common.h` in the platform layer |
| `third_party/ggml/mmq-fused-swiglu.patch` | applied at configure time to the FETCHED ggml-cuda copy in the build tree (fused expert SwiGLU for the MMQ prompt path; `CMakeLists.txt:2323-2359`) | the HIP MMQ prefill paths (glm/ds4/mm3/hy4/ik2/ling on AMD) | build-time patching of a download is exactly what 1.4 removes: pre-apply into the vendored ggml copy, or upstream |
| `third_party/ggml/metal-sparse-mla.patch`, `third_party/ggml/metal-allocator-free-blocks.patch` | applied to a build-tree COPY of the fetched ggml for maya-metal (`cmake/metal_backend.cmake:47-91`; the copy is re-made when the checkout or patch changes) | maya-metal | same: pre-applied vendored copy for the Metal backend |
| `engines/qfn/third_party/ggml/ggml-common.h` | the QFN engine's own copy (same content as the top level's) | saguaro-qfn | merge with `third_party/ggml/ggml-common.h` |
| `engines/qfn/third_party/ggml/ggml-common-tq.h:1-8` | the trellis (APR) formats' block structs + 2048-point codebook, copied unchanged from the **agentionai/llama.cpp fork** @ `073bc9e68` (MIT); configured into the TQ overlay dir (`engines/qfn/CMakeLists.txt:2071`) | saguaro-qfn (TQ2_T/TQK6/TQK7 experts) | 1.4: a second upstream fork in the dependency graph - either vendor the fork's trellis files fully into one place or drop the trellis types from the release |
| `engines/qfn/third_party/ggml-tq/tq.cuh`, `tq-mmq-tiles.cuh`, `iq1m-mmq-tiles.cuh` | MMQ tile loaders for the trellis types, derived from the agentionai fork's `ggml-cuda/tq.cuh` (MIT); fed into the configure-time overlay (`engines/qfn/cmake/strata_ggml_tq_overlay.cmake:1-16`) | saguaro-qfn (CUDA MMQ, `SAGUARO_MMQ_TQ_OVERLAY`, on by default `engines/qfn/CMakeLists.txt:94`) | the overlay rewrites pinned upstream headers at configure time and switches itself off when an anchor is missing - safe, but machine-of-the-build specific. 1.4: fold into the vendored ggml-cuda copy or make the trellis path opt-in for releases |
| `engines/qfn/third_party/ggml/VERSION.txt`, `LICENSE` | the same pin and MIT notice, duplicated for the sub-project | saguaro-qfn | one copy in 1.4 |

## 3. Other C++ code taken from elsewhere (attribution-only or small)

| file:line | what | which engines | suggested 1.4 handling |
| --- | --- | --- | --- |
| `third_party/exllamav3/LICENSE` | MIT (turboderp): the EXL3 format's codebooks, the CPU expert kernel and tile decode are derived - `src/kernels/cuda/exl3.cu:1-3`, `:112`, `:174-177` | saguaro-glm/ds4/mm3/hy4 (EXL3 experts; the kernels live in `maya_kernels`, which every GPU engine links) | ship the notice with every binary release; no code to bundle |
| `third_party/beellama.cpp/LICENSE` | MIT (Anbeeld): the DFlash2 drafter's forward follows beellama's `llama_model_dflash` - `src/core/glm_dflash.cu:3`, `include/maya/core/glm_dflash.hpp:3,10` | saguaro-glm (DFlash2 drafting), maya-metal (`src/metal/glm_metal_dflash.cpp`) | same. Note the OPTIONAL DFlash2 *model* is CC BY-NC-ND 4.0 (`docs/DGX_SPARK_BUILD.md:73-75`) - non-commercial; a binary release must not bundle or auto-offer it |
| `src/strata_fmt/sf_json.h:1-2` | a minimal hand-written JSON parser for `.strata` pack manifests (from Strata's `ink_json.h`, MIT) - the ONLY JSON parser in C++ | `strata_fmt` (saguaro-ik2's `.strata` pack reader, `src/ik2/ik2_main.cu:173-183`) | keep: no external JSON lib exists or is needed. Python side is stdlib `json` throughout |
| `include/maya/sycl_compat/` (e.g. `cublas_v2.h`), `engines/qfn/include/strata/hip_compat/` | in-repo compat layers (cuBLAS-named headers over SYCL / HIP) - not third-party code, but they pin the *shape* of the vendor APIs | saguaro-ik2 (Intel), the HIP builds | keep in the shared platform layer |
| `tests/CMakeLists.txt` (absent from the published source; `CMakeLists.txt:208-212, 2521-2524`) | Catch2 via FetchContent for the C++ test suite (`CMakeLists.txt:342`, `engines/qfn/CMakeLists.txt:330,1648`) | tests only | test-only dependency; a binary release drops it entirely |

## 4. Python dependencies (.venv)

| file:line | what | which engines | suggested 1.4 handling |
| --- | --- | --- | --- |
| `setup.py:33` | `PY_PACKAGES = numpy, jinja2, regex, pyyaml, tqdm, requests, cmake, ninja, pillow, psutil, jsonschema>=4.18,<5` - pip-installed into `.venv` (`setup.py:812-824`) | every engine's setup + serve + tools | jinja2 (chat templates), pillow+numpy (vision, lazy: `serve/ds4_vision.py:102-105`, `serve/hy4_vision.py:66-69`), psutil, jsonschema, regex, pyyaml, tqdm, requests are the runtime set; cmake/ninja are build-only. 1.4: ship wheels for all of them (as `third_party/wheels` already does for the TUI) so a binary install never touches PyPI |
| `third_party/wheels/*.whl` (9 wheels: textual 8.2.8, rich 15.0.0, markdown-it-py, mdit-py-plugins, mdurl, pygments, platformdirs, typing-extensions, linkify-it-py) | the setup screen + monitor TUI (Textual, MIT), installed offline with `--no-index --find-links` (`saguaro.py:7503-7530`, `:14057-14060`) | setup TUI, monitor | already vendored and offline - the model for the rest of the Python deps |
| `saguaro.py:1668-1694` | TheRock's ROCm SDK pip wheels (`rocm-sdk-device-<arch>` etc.) from `repo.amd.com`, installed into `.venv` on Windows AMD (asked first) | AMD HIP builds/runs (Windows) | machine-specific by nature (per-GPU-arch device wheels). 1.4: the binary release either bundles the ROCm runtime DLLs it needs or refuses to build on the PC; see §5 |
| `tools/_paths.py:15-28`, `engines/qfn/tools/_paths.py:47-50` | `gguf-py` (llama.cpp's Python GGUF library) put on `sys.path` from the llama.cpp checkout - not pip | tools (packers, `tools/canonical_xcheck.py:590`), `ref/load.py` | tools-only. 1.4: vendor `gguf-py` beside the shared ggml copy (it ships with the same pin) instead of sys.path surgery |
| `serve/*.py` | stdlib only (`http.server`, `json`, `urllib`, ...) + jinja2; no web framework | the server for every engine | keep stdlib-only - a binary release's Python surface stays small |
| `engines/qfn/strata_control/` | in-repo Python package (gpu_fit, drafting, engine_component...) used by serve | saguaro-qfn's server side | moves into the shared platform layer in 1.4 |

## 5. System libraries linked or loaded

| file:line | what | which engines | suggested 1.4 handling |
| --- | --- | --- | --- |
| `CMakeLists.txt:328-333` | `CUDA::cudart` / `CUDA::cudart_static` (Windows) + `CUDA::cublas` - no cuBLASLt anywhere | all NVIDIA builds (glm/ds4/mm3/hy4/ik2/ling/qfn) | a binary release ships `cudart`/`cublas` beside the engine (as today's packages do) or links them statically; the NVIDIA *driver* stays a run-time requirement |
| `cmake/hip_backend.cmake:102-126` | `hip::host`, `roc::hipblas`, `roc::hipblaslt` (find_package); wired at `CMakeLists.txt:336-338` and per engine (`:989, 1029, 1213, 1226, 1542, 1712`) | all AMD HIP builds | the ROCm runtime libraries are the AMD-side equivalent of cudart/cublas; on Windows the setup fetches them as TheRock wheels (§4) - a binary release must bundle the matching `amdhip64`/`rocblas`/`hipblas`/`hipblaslt` DLLs per GPU arch |
| `engines/qfn/CMakeLists.txt:966-971` | Windows: `hipblas.dll`, `libhipblaslt.dll`, `rocblas.dll` DELAYLOADed into `strata.exe` (found in `<package>\rocm\bin` at first use) | saguaro-qfn on Windows AMD | keep the delay-load pattern; the DLLs ship in the release's `rocm\bin` |
| `CMakeLists.txt:1421-1433` | **zstd, optional**: `find_path/find_library(zstd)`; `SF_HAVE_ZSTD` when found, a pack is refused with a message when not (`:1421-1422`, `:1433`) | `strata_fmt` - saguaro-ik2's `.strata` pack reading (linked `CMakeLists.txt:1488`) | 1.4: make it required-and-vendored (one small static lib) or drop pack reading from the release |
| `CMakeLists.txt:99-159`, `src/platform/sycl_onemkl_shim.cpp` | **oneMKL, optional**: the Intel GPU product path when installed; Linux builds a `libmaya-onemkl.so` shim loaded with `dlopen` (`CMAKE_DL_LIBS`, `:135`), Windows delay-loads `mkl_sycl_blas.*.dll` (`:141-155`) | saguaro-ik2 on Intel GPUs | optional at build AND run time by design - keep; the release ships the engine without it and the shim finds oneMKL if present |
| everywhere (`find_package(Threads)`, e.g. `CMakeLists.txt:400`) | pthreads | all C++ | OS-provided; nothing to ship |
| `engines/qfn/src/platform/numa.cpp:25,55`, `src/ds4/ds4_reader_pin.hpp:10` | **no libnuma**: NUMA topology read from sysfs (`/sys/devices/system/node/online`, `/sys/bus/pci/devices/*/numa_node`), no-op off Linux | qfn (park/prefetch placement), ds4 (reader pinning) | keep the sysfs approach - one less system lib; it degrades to "nothing pinned" off Linux |
| `src/platform/direct_file.cpp:263,308` | **no liburing**: Linux `O_DIRECT` pread pool for the SSD expert tier | ds4/mm3/hy4/ik2 SSD tiers | keep; POSIX-only path, guarded |
| `include/maya/platform/commit.hpp:36`, `include/maya/platform/dedicated.hpp:28`, `src/program/generate.cpp` (dbghelp) | Windows DLLs loaded at RUNTIME with `LoadLibraryA`: `advapi32.dll`, `dxgi.dll`, `dbghelp.dll` | Windows builds | OS DLLs - nothing to ship; keep the load-at-runtime pattern (no link-time dependency) |
| `cmake/metal_backend.cmake:20-21` | Metal: ggml's Metal backend with `GGML_METAL_EMBED_LIBRARY=ON` (shaders inside the binary); Metal/Foundation come from the OS SDK; QFN's Metal build uses metal-cpp (`engines/qfn/metal/CMakeLists.txt:9-11`, `METAL_CPP_DIR`) | maya-metal, saguaro-qfn Metal | nothing machine-specific to ship; the embedded-shader choice is already release-friendly |
| `engines/qfn/CMakeLists.txt:60-66` (`strata_utf8_manifest`), `engines/qfn/cmake/strata-utf8.manifest` | a Windows manifest (UTF-8 ANSI code page) embedded per target | Windows builds of every engine | keep; it is build output, not a dependency |

## 6. What a binary release would have to SHIP or DROP

**Ship (per platform):**
- the engine binaries themselves (`saguaro-glm/ds4/mm3/hy4/ik2/ling/qfn`, `vision-glm`, `vision-qfn`), plus
  `libstrata_kq.so`/`libstrata_kq_tab.so` (QFN's optional K-quant MMQ libraries, `CMakeLists.txt:2531-2532,2620`);
- `cudart` + `cublas` (NVIDIA) and the ROCm runtime DLLs `amdhip64`/`rocblas`/`hipblas`/`hipblaslt` per GPU arch
  (AMD, Windows today via TheRock wheels);
- the `.venv` Python: the `PY_PACKAGES` set as wheels (offline, like `third_party/wheels` already is) - jinja2,
  numpy, pillow, psutil, jsonschema, regex, pyyaml, tqdm, requests;
- attribution: `third_party/ggml/LICENSE`, `third_party/exllamav3/LICENSE`, `third_party/beellama.cpp/LICENSE`,
  the Textual wheels' licenses, and Strata's MIT notice (`docs/DGX_SPARK_BUILD.md:53`).

**Drop (a binary release does not need them):**
- the llama.cpp source download (`setup.py:773`) and every `FetchContent` (`CMakeLists.txt:2203`,
  `cmake/metal_backend.cmake:37`, `engines/qfn/CMakeLists.txt:1923`) - the ggml objects they build are shipped
  inside the binaries;
- the configure-time patching of fetched sources (`mmq-fused-swiglu.patch`, the two Metal patches, the TQ overlay,
  vision-qfn's `clip.cpp` rewrite) - pre-applied in the shared vendored copy at build-farm time;
- Catch2 / `tests/` (`CMakeLists.txt:208-212`), `SAGUARO_ORACLE_*` (dormant), the micro-benchmarks;
- `gguf-py` on `sys.path` (tools-only; the release's tools that need it ship it beside them);
- the optional oneMKL shim unless the release claims Intel-GPU product paths.

**Keep machine-specific (unavoidable, but isolated):** the CUDA arch list baked at build time
(`CMAKE_CUDA_ARCHITECTURES`, `CMakeLists.txt:227-334`), the HIP target list, and the per-arch ROCm device wheels -
1.4's "nothing machine-specific at build time" means the *release* binaries are built once for a matrix of archs,
not that a user's PC picks its own at install.

## 7. Notes / open questions for the rework

- Two different upstream pins coexist: the BUILD pin `3cf03257` (`setup.py:30`, `third_party/ggml/VERSION.txt`, all
  three FetchContents) and the CITATION pin `272aad8b9` (`ref/upstream-llama.cpp/README.md`). They must not drift
  into each other; 1.4 should say so in one place.
- A THIRD fork appears only in QFN: agentionai/llama.cpp @ `073bc9e68` for the trellis types
  (`engines/qfn/third_party/ggml/ggml-common-tq.h:2`). If the trellis experts leave the release, this fork leaves
  with them.
- `third_party/ggml/` today holds no compiled ggml - only the header, the pin, the license and three patches; the
  DGX_SPARK_BUILD.md description ("a patched copy of llama.cpp's ggml-cuda sources") overstates it. 1.4's vendored
  copy should be the honest version of that sentence.
- The DFlash2 drafter MODEL (not code) is CC BY-NC-ND 4.0 - flag it in any release checklist.
- `data/exl3-exllamav3/*.bin` are committed test fixtures (regenerable with an exllamav3 venv via
  `tools/exl3_exllamav3_fixture.py`); test-only, drop from a release.