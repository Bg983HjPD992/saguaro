# ARCH 1.4 — build-flags inventory

Task: `PLAN-arch14-build-flags.md` (inventory only). Every build-time decision that makes the produced
binaries machine- or host-specific, across all engines and builders. No code was changed, nothing was
built, no GPU was touched. Line numbers are on `saguaro/dev` at the time of this inventory.

Engines/keys: **glm** (root `CMakeLists.txt`, `src/`), **ds4**, **mm3**, **hy4**, **ik2**, **ling** (same tree),
**qfn** (`engines/qfn/`, own CMake tree, also built as an ExternalProject of the root), **vision-glm**
(`tools/vision/`), **vision-qfn** (`engines/qfn/tools/vision/`).

Suggested 1.4 handling column uses the arch-1.4 direction: one shared core/platform layer, runtime
capability detection, no machine-specific choices baked into the binary at build time.

## 1. Root `CMakeLists.txt` (glm, ds4, mm3, hy4, ik2, ling)

### 1.1 ISA / CPU flags

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| CMakeLists.txt:26-35 | `MAYA_PORTABLE` option: AVX2 baseline, static MSVC runtime; excludes ggml native detection | all | keep as the *only* CPU build mode; drop native variants |
| CMakeLists.txt:44 | `-ffp-contract=off` on non-x86 non-MSVC (parity with the x86 kernels) | all | keep; move to the shared platform layer once |
| CMakeLists.txt:87-89 | `/fp:precise -mf16c` for MSVC builds | all | keep; single place |
| CMakeLists.txt:1375-1379 | `mm3_lane_test` compiled with `-mavx2 -mfma -mf16c` unconditionally | mm3 | test-only; keep or move to shared test lib |
| CMakeLists.txt:2079-2158 | CPU kernel library `maya_kernels_cpu`: per-SOURCE ISA flags. MSVC: `expert.cpp` `/arch:AVX512`, `q2_avx2.cpp` `/arch:AVX2` (2129-2130). GCC/Clang: `expert.cpp` gets the full `-mavx512f;bw;vl;dq;vnni;vbmi;-mf16c;-mfma` set (2138-2148), VNNI-gated by `check_cxx_source_compiles` (2136-2145) plus `MAYA_CPU_VNNI_EMULATE` fallback (2153-2156, define `MAYA_CPU_DPBUSD_BW=1` at 2156), `q2_avx2.cpp` `-mavx2;-mfma;-mf16c` (2158) | all | **core case for 1.4**: this is exactly the per-file ISA split the runtime-dispatch layer replaces. One shared CPU-kernel lib compiled once at a fixed floor, dispatch at runtime |
| CMakeLists.txt:2168-2199 | ggml CPU config: `GGML_NATIVE` forced ON unless `MAYA_PORTABLE`/ARM; ARM path forces `GGML_NATIVE OFF` + `GGML_CPU_ARM_ARCH` default `armv8.6-a+dotprod+i8mm+fp16` (2182-2186); portable path forces `GGML_NATIVE OFF` + explicit `GGML_AVX/AVX2/FMA/F16C/BMI2` ON (2187-2191) | all | ggml is third-party; 1.4 keeps it out of the engine binary or pins one ggml build in the platform layer |
| CMakeLists.txt:2194-2198 + 2214-2227 | Windows CPU guard: seeds ggml's `FindSIMD` cache from `cmake/win_cpu_features.py` (`maya_win_cpu_guard_seed`), then re-runs ggml's own check programs (`maya_win_cpu_guard_check`, 2214-2215) and warns on mismatch | all (Windows) | goes away with one fixed ggml build; the guard is host-detection at configure time |
| CMakeLists.txt:2228-2264 | IQ/KQ kernel per-source ISA flags: MSVC `/arch:AVX512` (`iq_avx512.cpp`, `kq_avx512.cpp`, `iq_avx512_one.cpp`, `iq2v/iq3v *_z.cpp`, 2229-2246), GCC/Clang `-mavx512...`/`-mavx2` sets with `-ffp-contract=off` (2247-2264); `MAYA_IQV_SPLIT` define (2241, 2245) | all | same as 2079-2158: shared CPU-kernel layer, runtime dispatch |
| CMakeLists.txt:2267 | `SAGUARO_NATIVE_EXPERTS=1` define when native ggml detected | all | delete with native mode |
| CMakeLists.txt:2659-2671 | Intel icx: `/arch:AVX512` rewritten to `/clang:-mavx512vnni` + `/clang:-mavx512vbmi`, `/arch:AVX2` to `/clang:-mavxvnni` | all (icx) | Intel backend is already parked (`INTEL_NO_ENGINE`); revisit only if it returns |

### 1.2 CUDA architecture lists

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| CMakeLists.txt:228-235 | default `CMAKE_CUDA_ARCHITECTURES=native` (cache FORCE) unless user or `$ENV{CUDAARCHS}` set it; set before `enable_language(CUDA)` | all | 1.4: one fixed arch list per release binary, or fatbin covering the supported floor→ceiling range |
| CMakeLists.txt:249-291 | `native` resolution: reads nvcc's per-PC GPU list (`CMAKE_CUDA_ARCHITECTURES_NATIVE`), drops cc<60, drops non-Saguaro display cards, errors naming `-DCMAKE_CUDA_ARCHITECTURES=70` if nothing usable | all | host detection at build time — exactly what 1.4 removes; replace with a fixed list |
| CMakeLists.txt:306-324 | archs message + `_maya_archs` list assembled | all | keep the assembly point, feed it a fixed list |
| CMakeLists.txt:819-827 | `--use_fast_math` / `-ffp-contract` per CUDA source (parity-sensitive files opted out) | all | keep; centralize in the shared CUDA lib |
| CMakeLists.txt:1180-1192 | mm3 CUDA arch filter: keeps sm_70+ only (`_mm3_archs`) | mm3 | per-engine arch filter → one shared list |
| CMakeLists.txt:1411-1418 | `maya-mm3` target gets `CUDA_ARCHITECTURES=_mm3_archs` | mm3 | same |
| CMakeLists.txt:1438-1456 | ik2 arch filter: cc≥60, `90` rewritten `90a` (1455-1456) | ik2 | same |
| CMakeLists.txt:1574-1577 | `saguaro-ik2` target `CUDA_ARCHITECTURES=_ik2_archs` | ik2 | same |
| CMakeLists.txt:1611-1638 | ling arch filter: cc≥61 (`_ling_archs`) | ling | same |
| CMakeLists.txt:1707-1709 | `saguaro-ling` target `CUDA_ARCHITECTURES=_ling_archs` | ling | same |
| CMakeLists.txt:2323-2371 | patched ggml-cuda MMQ sources copied into the build (`.strata-stamp` 2357); `--extended-lambda -use_fast_math` (2382) | all | shared CUDA layer |
| CMakeLists.txt:2554-2623 | `SAGUARO_QFN` ExternalProject: `_qfn_archs` default `75` (2560), pre-Turing arch handling (2563-2570, 2587-2600), passes `-DCMAKE_CUDA_ARCHITECTURES` (2614) | qfn | see §3 |

### 1.3 HIP architecture lists

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| CMakeLists.txt:50-52 | `MAYA_ENABLE_CUDA` / `MAYA_ENABLE_HIP` / `MAYA_PREFILL_MMQ` options | all | keep options, they select backends not machines |
| CMakeLists.txt:65-67 | `include(cmake/hip_backend.cmake)` when HIP enabled | all | see §2 |
| CMakeLists.txt:985, 1028, 1212, 1225, 1541 | `MAYA_HIPBLASLT_AVAILABLE=1` define per target when hipBLASLt found (host toolkit detection at build time) | ds4, mm3, hy4, ik2 | 1.4: link-or-dlopen decision belongs to the platform layer |
| CMakeLists.txt:869-907 | GLM HIP VMM: `check_cxx_source_compiles` probes `hipExtMallocWithFlags`, define `SAGUARO_GLM_HIP_VMM=1` (902) | glm | build-time host probe baked into the binary — 1.4 wants a runtime probe or a fixed assumption |
| CMakeLists.txt:1042-1082 | same probe for ds4 → `SAGUARO_DS4_HIP_VMM=1` (1077) | ds4 | same |
| CMakeLists.txt:1238-1272 | same for hy4 → `SAGUARO_HY4_HIP_VMM=1` (1267) | hy4 | same |
| CMakeLists.txt:1495-1533 | same for ik2 → `SAGUARO_IK2_HIP_VMM=1` (1528) | ik2 | same |
| CMakeLists.txt:1672-1704 | same for ling → `SAGUARO_LING_HIP_VMM=1` (1701) | ling | same |
| CMakeLists.txt:2400-2451 | HIP MMQ prefill: `GGML_USE_HIP=1` (2427), `MAYA_HIP_PREFILL_FUSED=1` (2418), RDNA4 fused kernel source (2414) | all | shared CUDA/HIP layer |

### 1.4 Other machine/host-specific defines and options

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| CMakeLists.txt:15 | `MAYA_VERSION` compile definition | all | keep (version stamp, not machine) |
| CMakeLists.txt:185, 1233, 1489, 1666 | `MAYA_DS4_IQ_ONLY` + `DS4_IQ_MIN_FORMS` defines per engine target (quant-form subset chosen at build time) | ds4, hy4, ik2, ling | 1.4: form set is a runtime/pack decision, not a build one |
| CMakeLists.txt:217-220 | `DS4_CUDA_PEER_AR` option → `DS4_CUDA_PEER_AR=1` define; adds `ds4_peer_calibrate.cu` (1031-1037) | ds4 | per-deployment calibration knob; 1.4: runtime |
| CMakeLists.txt:213-214 | `MAYA_BUILD_TESTS` default (tests/ + bench/micro present), `MAYA_WERROR` | all | keep |
| CMakeLists.txt:221-225 | `MAYA_ENABLE_METAL` → `include(cmake/metal_backend.cmake)` then `return()` | glm | see §2 |
| CMakeLists.txt:47 | `CMAKE_BUILD_TYPE Release` cache FORCE | all | keep |
| CMakeLists.txt:1008-1024 | `MAYA_BUILD_ID` cache + `maya_build_id` custom target writing `generated/maya_build_id.h` (see §2 build_id.cmake); ds4 and ik2 depend on it (1023, 1491-1492) | ds4, ik2 | keep; it is the build-identity header 1.4 already consumes (`ik2_main.cu:59-60`) |
| CMakeLists.txt:830-853 | `MAYA_ORACLE_SOURCE_DIR` / `MAYA_ORACLE_BUILD_DIR` cache (parity-tool locations on the build host) | all | test scaffolding; keep out of release |
| CMakeLists.txt:1273-1287 | `HY4_LANE_KERNELS=k<md5>` define: md5 of the CPU lane sources embedded at build time | hy4 | keep (source fingerprint, not machine) |
| CMakeLists.txt:1430 | `SF_HAVE_ZSTD` define from zstd detection | all | keep; library detection, not machine |
| CMakeLists.txt:1594 | `SAGUARO_LING_WINDOWS` option | ling | keep (OS-specific build) |
| CMakeLists.txt:1650-1653 | `ling_parity` test compiled `/fp:strict` (MSVC) or `-ffp-contract=off` | ling | test-only |
| CMakeLists.txt:1534-1537, 1565 | ik2 HIP `-ffp-contract=on`; `ik2_off_test` `-Xcompiler=-ffp-contract=off` | ik2 | parity flags; centralize |
| CMakeLists.txt:2658 | `include(cmake/glm_dsa.cmake OPTIONAL)` — **file does not exist** (only `cmake/glm_dsa.d/` dir); no-op today | glm | open question, see §8 |

## 2. `cmake/` helper modules (root build)

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| cmake/hip_backend.cmake:5 | `CMAKE_HIP_ARCHITECTURES` default `gfx1100` (cache) | all HIP | 1.4: fixed arch list per release |
| cmake/hip_backend.cmake:14-22 | validated / community / unvalidated gfx lists + wave64 list (`gfx908 gfx906 gfx942 gfx950`) | all HIP | keep as data; move to the shared platform table |
| cmake/hip_backend.cmake:33-48 | arch validation loop, FATAL on unknown arch | all HIP | keep |
| cmake/hip_backend.cmake:52-58 | `MAYA_HIP_WAVE64` when any arch is wave64 | all HIP | keep |
| cmake/hip_backend.cmake:61-71 | `-ffp-contract=on` for gfx942/gfx950 | all HIP | keep; parity per arch family |
| cmake/hip_backend.cmake:75 | `MAYA_HIP_ARCHS` comma-joined string define (runtime device check in `src/core/device.cu:28-29` errors if undefined) | all HIP | **build-time list baked into the binary**; 1.4 wants runtime `hipGetDeviceProperties` instead |
| cmake/hip_backend.cmake:80-90 | WMMA detection per gfx11xx/gfx12xx → `MAYA_HAS_WMMA=1/0` | all HIP | host/toolkit probe; 1.4: runtime or fixed |
| cmake/hip_backend.cmake:92-99 | `CMAKE_HIP_FLAGS_RELEASE` empty-fix (`-O3 -DNDEBUG`) | all HIP | keep |
| cmake/hip_backend.cmake:120-128 | `maya_hip_runtime` INTERFACE defs: `MAYA_USE_HIP`, `MAYA_HAS_WMMA`, `MAYA_HIP_ARCHS`, `MAYA_HIP_WAVE64` | all HIP | single choke point — good place for 1.4 to converge |
| cmake/hip_backend.cmake:129-135 | `-include cuda_runtime.h` compat shim for HIP | all HIP | keep |
| cmake/build_id.cmake (whole, 45 lines) | writes `generated/maya_build_id.h`: `MAYA_BUILD_ID` from `-DMAYA_BUILD_ID` → `BUILD_ID` file → `git rev-parse --short=12` (+`-dirty`) → `unknown`; `MAYA_RELEASE` from project version | ds4, ik2 (via target deps) | keep; it is the build-identity header 1.4 already consumes (`ik2_main.cu:59-60`) |
| cmake/win_cpu_guard.cmake:11 | `MAYA_WIN_CPU_FEATURES` cache string | all (Windows) | host detection; dies with native mode |
| cmake/win_cpu_guard.cmake:13-38 | `maya_win_cpu_guard_seed()`: runs `cmake/win_cpu_features.py`, seeds ggml FindSIMD cache vars | all (Windows) | same |
| cmake/win_cpu_guard.cmake:40-80 | `maya_win_cpu_guard_check()`: re-runs ggml check programs, warns on mismatch | all (Windows) | same |
| cmake/win_cpu_features.py:10 | calls `setup.win_simd_features()` — **function no longer exists in setup.py** (dropped in a merge; last seen in f8639370a). Probe prints nothing → guard falls back to ggml's own checks | all (Windows) | **stale reference — open question, do not fix here** (inventory only) |
| cmake/metal_backend.cmake:8, 15 | `MAYA_METAL_PORTABLE` option | glm (Metal) | keep |
| cmake/metal_backend.cmake:27-31 | `GGML_NATIVE` ON/OFF per portable flag | glm (Metal) | same as ggml rows above |
| cmake/metal_backend.cmake:37-49 | FetchContent pin of llama.cpp `3cf03257f219afbe7334045ff7c6a06ac68c627d` | glm (Metal) | keep pin; shared with setup.py:30-31 |
| cmake/metal_backend.cmake:51-89 | patched ggml copy (`.maya-stamp`) | glm (Metal) | keep |
| cmake/maya_old_names.cmake (31 lines) | `STRATA_*` → `MAYA_*` cache-alias shim | all | keep until names fully migrated |

## 3. `engines/qfn/` (own CMake tree; also ExternalProject of root)

### 3.1 ISA / CPU flags

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| engines/qfn/CMakeLists.txt:38 | `SAGUARO_PORTABLE` option (AVX2 baseline + static MSVC runtime); mirrors root `MAYA_PORTABLE` | qfn | keep as the only CPU mode |
| engines/qfn/CMakeLists.txt:43-53 | `SAGUARO_ISA_FLOOR` cache: `""` (AVX2 floor) / `avx` / `none` (SSE4.2); mutually exclusive with PORTABLE (48-49); forwarded to ggml at 1901-1916 (forces `GGML_NATIVE OFF`, one ggml-cpu for the floor) and to kernel TUs via `SAGUARO_ISA_FLOOR_AVX/_NONE` defines (1981-1985) | qfn | **the oldest-CPU escape hatch**; 1.4 replaces floors with runtime dispatch |
| engines/qfn/CMakeLists.txt:1830-1843 | `strata_kernels_cpu` per-source flags: MSVC `expert.cpp` `/arch:AVX512`, `q2_avx2.cpp` `/arch:AVX2` (1836-1837); GCC/Clang `-mavx512f;bw;vl;dq;vnni;vbmi;-mf16c;-mfma` (1841) and `-mavx2;-mfma;-mf16c` (1842) | qfn | same as root §1.1: shared CPU-kernel layer |
| engines/qfn/CMakeLists.txt:1844-1871 | AVX-VNNI intrinsic check via `check_cxx_source_compiles` + `target("avxvnni")` attribute path; define `SAGUARO_AVXVNNI=1/0` on `q2_avx2.cpp` (1871) and `iq_avx2.cpp` (1980) | qfn | same |
| engines/qfn/CMakeLists.txt:1936-1985 | IQ/KQ/NVFP4/TQ kernel per-source ISA flags (MSVC 1942-1956 incl. `/fp:strict`; GCC/Clang 1957-1979 incl. `-msse4.2;-mavx;-mno-avx2` for the avx1 floor files 1968-1978) | qfn | same |
| engines/qfn/CMakeLists.txt:1896-1900 | `SAGUARO_PORTABLE` → `GGML_NATIVE OFF` + `GGML_AVX/AVX2/FMA/F16C/BMI2` ON | qfn | same as root |
| engines/qfn/CMakeLists.txt:1917-1918 | else `GGML_NATIVE ON` (host-native ggml) | qfn | 1.4: no native ggml |
| engines/qfn/CMakeLists.txt:1987 | `SAGUARO_NATIVE_EXPERTS=1` define | qfn | delete with native mode |
| engines/qfn/CMakeLists.txt:2041-2047 | `q8k_quant_parity` test runs with env `SAGUARO_FORCE_ISA=avx` (build-time test forcing the ISA path) | qfn | test-only |

### 3.2 CUDA / HIP architecture lists

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| engines/qfn/CMakeLists.txt:269-270 | `CMAKE_CUDA_ARCHITECTURES` default `120` (cache FORCE) | qfn | 1.4: fixed list |
| engines/qfn/CMakeLists.txt:273-283 | `_strata_pre75` detection from arch list (pre-sm_75 = flag-free legacy path) | qfn | keep as data |
| engines/qfn/CMakeLists.txt:295-310 | arch validation (cc<60 FATAL), sm_120 + CUDA<13 warning | qfn | keep |
| engines/qfn/CMakeLists.txt:317 | `SAGUARO_PRE75_BUILD=1` define when pre-sm_75 archs present | qfn | build-time host choice; 1.4: one fatbin |
| engines/qfn/CMakeLists.txt:2136-2141 | w4a4 arch rewrite `12x` → `12xa` in the arch list | qfn | keep |
| engines/qfn/CMakeLists.txt:248-267 | `SAGUARO_HIP_GFX906`: forces `CMAKE_HIP_ARCHITECTURES=gfx906` (250, FORCE), `SAGUARO_ENABLE_CUDA ON` (256), defines `SAGUARO_HIP_GFX906=1` (257, 263), hip_compat include dir first (258, 261-262) | qfn | gfx906 compat layer is a *build-time* machine choice; 1.4: runtime dispatch or separate release binary |
| engines/qfn/CMakeLists.txt:2690-2720 | gfx906: all `.cu` re-globbed `LANGUAGE HIP` (2691-2693, 2720), `GGML_USE_HIP` define (2697) | qfn | same |
| engines/qfn/CMakeLists.txt:2335-2420 | HIP MMQ prefill: `GGML_USE_HIP=1` (2388), dense-MMQ and RDNA-fused kernel sets | qfn | shared layer |
| engines/qfn/cmake/hip_backend.cmake:5 | `CMAKE_HIP_ARCHITECTURES` default `gfx1100` | qfn HIP | fixed list |
| engines/qfn/cmake/hip_backend.cmake:13-16 | validated/community/unvalidated lists (includes gfx1151/gfx1152 — root list does not) | qfn HIP | unify with root's table |
| engines/qfn/cmake/hip_backend.cmake:43 | `SAGUARO_HIP_ARCHS` comma string define | qfn HIP | same as root: runtime check instead |
| engines/qfn/cmake/hip_backend.cmake:46-58 | `CMAKE_HIP_FLAGS_<CONFIG>` empty-cache repair | qfn HIP | keep |
| engines/qfn/cmake/hip_backend.cmake:95-102 | `SAGUARO_HIP_COMPAT_DIR` cache (shared `include/maya/hip_compat`) | qfn HIP | keep |
| engines/qfn/cmake/hip_backend.cmake:103-106 | `strata_hip_runtime` INTERFACE: `SAGUARO_USE_HIP=1`, `SAGUARO_HIP_ARCHS="..."` (106) | qfn HIP | choke point |
| engines/qfn/cmake/hip_backend.cmake:107-111 | `SAGUARO_GFX1012_PORTABLE_DOT` option → define (per-arch dot-product workaround) | qfn HIP | 1.4: runtime |
| engines/qfn/cmake/hip_backend.cmake:112-115 | gfx11 → `SAGUARO_WMMA_GFX11=1` define (host pass lacks `__gfx11xx__`) | qfn HIP | keep; compiler limitation workaround |
| engines/qfn/cmake/hip_backend.cmake:117-133 | force-included headers: `hip_qfn_pre.h`, `hip_compat/cuda_runtime.h`, `hip_qfn_post.h` | qfn HIP | keep |

### 3.3 Generated sources, ggml sourcing, options

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| engines/qfn/CMakeLists.txt:94-105 | options `SAGUARO_MMQ_TQ_OVERLAY` (ON), `SAGUARO_MMQ_KQUANTS` (ON), `SAGUARO_Q6K_EXPERTS` (ON), `SAGUARO_ORCA_Q4KS_MMQ` | qfn | keep (feature flags) |
| engines/qfn/CMakeLists.txt:112-120 | `SAGUARO_MMQ_TAB` + `SAGUARO_MMQ_TAB_TYPES` / `SAGUARO_MMQ_TAB_KQ_TYPES` caches | qfn | keep |
| engines/qfn/CMakeLists.txt:2048-2052 | MMQ type list + `SAGUARO_MMQ_IQ1S=1` when no overlay | qfn | keep |
| engines/qfn/CMakeLists.txt:2055-2081 | TQ overlay wired via `cmake/strata_ggml_tq_overlay.cmake` | qfn | keep |
| engines/qfn/CMakeLists.txt:2149-2193 | `SAGUARO_MMQ_TAB` fingerprint of `mmq.cuh` → `configure_file(src/prefill/mmq_tab_instance.cu.in ...)` → `mmq-tab-<type>.cu` (2187); defines `SAGUARO_MMQ_TAB_HAS_<T>=1` (2189), `SAGUARO_MMQ_TAB=1` (2191) | qfn | **generated source at build time**; 1.4: keep the mechanism, it is not machine-specific |
| engines/qfn/CMakeLists.txt:2205-2268 | `SAGUARO_MMQ_KQUANTS` → `SAGUARO_KQ_DSO=1` (2212), `strata_kq` shared lib, KQ tab generation `mmq-tab_kq-<type>.cu` (2244-2267), `SAGUARO_KQ_TAB_HAS_<T>` (2252) | qfn | same |
| engines/qfn/CMakeLists.txt:1879-1933 | `SAGUARO_GGML_DIR` cache: ggml from a local checkout, else FetchContent pinned commit (1920-1933); `BUILD_SHARED_LIBS`/`GGML_STATIC` handling | qfn | keep pin; share with root/setup.py |
| engines/qfn/CMakeLists.txt:18 | `SAGUARO_ENABLE_SYCL` option → `add_subdirectory(sycl)` — **`engines/qfn/sycl/` does not exist** | qfn | **dead option — open question, §8** |
| engines/qfn/CMakeLists.txt:629-640 | `SAGUARO_PARITY_GFX1100_QSA_SCORES` option (parity data for one GPU model) | qfn | test/parity scaffolding |
| engines/qfn/CMakeLists.txt:738-756 | `-ffp-contract=off` per CUDA/HIP source (parity) | qfn | centralize |
| engines/qfn/cmake/strata_ggml_tq_overlay.cmake:64-198 | writes the whole ggml-cuda overlay at configure time: `ggml.h` (83), `mmq.cuh` (141), `mmq-load-tiles.cuh` (146, 154), `iq1m-mmq-tiles.cuh` (152), `tq.cuh` copy (156), `tq-mmq-tiles.cuh` (162), template instances (188, 198), `file(WRITE)`/`configure_file` copies (64, 66, 73); sets `SAGUARO_TQ_OVERLAY_OK` | qfn | keep; configure-time codegen, not machine-specific |
| engines/qfn/cmake/saguaro_old_names.cmake | refuses old `STRATA_*` `-D` names (kept-list at line 8) | qfn | keep until migration done |
| engines/qfn/metal/CMakeLists.txt:74-90 | `SAGUARO_METAL_ENGINE`, `SAGUARO_GGML_DIR`; ggml options forced OFF (`GGML_METAL OFF` — kernels are runtime-compiled MSL) | qfn (Metal) | keep |
| engines/qfn/metal/CMakeLists.txt:113-116 | host lib defines incl. hardcoded `STRATA_VERSION="0.1.48-metal"` | qfn (Metal) | **version string frozen at 0.1.48-metal — open question, §8** |

## 4. Vision builders

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| tools/vision/CMakeLists.txt:14-15 | `LLAMA_DIR` cache, `MAYA_VISION_CUDA` option, `MAYA_PORTABLE` option | vision-glm | keep |
| tools/vision/CMakeLists.txt:29-46 | x86: `MAYA_PORTABLE` → `GGML_NATIVE OFF` + explicit `GGML_AVX/AVX2/FMA/F16C/BMI2`; else `GGML_NATIVE ON`; ARM: `GGML_NATIVE OFF` + `GGML_CPU_ARM_ARCH` default `armv8.6-a+dotprod+i8mm+fp16` (41-44) | vision-glm | same ggml story |
| tools/vision/CMakeLists.txt:48-55 | `MAYA_VISION_HIP` option; `MAYA_VISION_HIP_TARGETS` cache → `AMDGPU_TARGETS` | vision-glm | fixed list |
| tools/vision/CMakeLists.txt:66-71 | `MAYA_VISION_FULL`, `MAYA_VISION_TOWERS`, `GGML_CUDA_FA_QUANTS f16-f16` | vision-glm | keep |
| tools/vision/CMakeLists.txt:85 | `MAYA_VISION_F32_SUMS` define on ggml-cuda/ggml-hip (patched precision) | vision-glm | keep; see patch scripts below |
| tools/vision/lean.cmake:6-12, 39-55, 92 | generates stub `.cpp` files for the excluded towers at configure time (`maya_vision_left_out`) | vision-glm | keep; codegen |
| tools/vision/glm5next_patch.py, inkling2v_patch.py | patch the pinned llama.cpp checkout **in place, at build time** (idempotent); `ggml_vision_precision.py` patches ggml-cuda/ggml-hip for `MAYA_VISION_F32_SUMS` | vision-glm | 1.4: vendored/forked tree instead of mutating a checkout |
| engines/qfn/tools/vision/CMakeLists.txt:20-23 | `SAGUARO_VISION_CUDA/HIP/SYCL` options, `SAGUARO_VISION_HIP_ARCHS` cache | vision-qfn | fixed list |
| engines/qfn/tools/vision/CMakeLists.txt:34-37 | `SAGUARO_PORTABLE` here defaults **ON** (differs from root/qfn default OFF) | vision-qfn | unify defaults |
| engines/qfn/tools/vision/CMakeLists.txt:45-68 | portable → `GGML_NATIVE OFF` + AVX2 baseline, nothing above AVX2 (50-60); else `GGML_NATIVE ON` + `GGML_OPENMP ON` (63-67) | vision-qfn | same |
| engines/qfn/tools/vision/CMakeLists.txt:79-81 | APPLE → `GGML_METAL` + `EMBED_LIBRARY` (no `-march`; M1 default target) | vision-qfn (Metal) | keep |
| engines/qfn/tools/vision/CMakeLists.txt:84 | `GGML_SYCL_TARGET INTEL` | vision-qfn (SYCL) | dead with §3.3 SYCL |
| engines/qfn/tools/vision/CMakeLists.txt:86-93 | HIP: `AMDGPU_TARGETS`/`GPU_TARGETS`/`CMAKE_HIP_ARCHITECTURES` from `SAGUARO_VISION_HIP_ARCHS`, PIC | vision-qfn | fixed list |
| engines/qfn/tools/vision/CMakeLists.txt:100-123 | generated `clip.cpp` copy with `getenv("SAGUARO_VISION_QWENVL_NO_PAD")` injected at configure time (~105-125) | vision-qfn | keep; codegen (runtime env knob already) |
| engines/qfn/tools/vision/CMakeLists.txt:135-141 | HIP output `vision-qfn-hip`; define `SAGUARO_VISION_HIP_ARCHS="gfx..."` (141) — read at runtime by `gpu_arch.h` | vision-qfn | **arch list baked as a define**; 1.4: runtime probe |
| engines/qfn/tools/vision/gpu_arch.h | runtime header checking the built-in arch define against the actual device | vision-qfn | this is the pattern 1.4 wants everywhere |

## 5. Setup-time detection (what the host contributes)

### `setup.py`

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| setup.py:30-31 | `LLAMA_CPP_COMMIT` pin `3cf03257f219...` (must match cmake/metal_backend.cmake:37-49, qfn FetchContent) | all | keep; single source of the pin |
| setup.py:125-127 | `SAGUARO_BUILD_OUTPUT` env → build dir | all | keep |
| setup.py:330-346 | `arm_cpu_arch()`: reads HWCAP → `armv8.6-a+dotprod+i8mm+fp16` string for `GGML_CPU_ARM_ARCH` | all (ARM) | host detection; 1.4: fixed ARM baseline |
| setup.py:407-441 | `cpu_info()`: avx2/avx512 from /proc/cpuinfo, `IsProcessorFeaturePresent`, CPUID stubs | all | host detection |
| setup.py:444-539 | `cpu_avx1()` (AVX + OSXSAVE/XCR0), `_cpuid_avx512_full` (VNNI/VBMI leaf 7), `_run_stub` (machine code), `_cpuid_avx2` | all | host detection; feeds `qfn_isa_floor` (saguaro.py:3095-3111) |
| setup.py:538-580 | `gpus()`: nvidia-smi `compute_cap` → CUDA arch per card | all (NVIDIA) | host detection; feeds arch lists |
| setup.py:601-648 | `nvcc_version()`, `nvcc_takes_vs2026()`, `find_vcvars()` (vswhere, ProgramFiles(x86)) | all (Windows CUDA) | toolchain detection |
| setup.py:773-810 | `get_llama_cpp()`: downloads the pinned zip | all | keep |
| setup.py:834-838 | `AMD_DEVICE_ARCHS`: PCI id → gfx map; `AMD_NAME_ARCHS` | all (AMD) | host detection |
| setup.py:905-960 | `amd_gpus()` (sysfs / hipinfo / registry), `amd_pci_name()`, `amd_arch_of()` | all (AMD) | host detection |
| setup.py:990-1006 | `ENGINE_SOURCES` + `source_hash()`: rebuild fingerprint of engine sources | all | keep (not machine-specific) |
| setup.py:1086-1217 | `intel_gpus()`, `parse_intel_adapters()`, `find_oneapi()` (`ONEAPI_ROOT`), `oneapi_env()` (setvars) | all (Intel) | parked backend |

### `saguaro.py` (the configure-line generator)

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| saguaro.py:127-142 | build/stamp paths; `MIN_CC=60`, `VALIDATED_CC=70`, `DS4_MIN_CC=61` (610), `DS4_GGUF_MIN_CC` (674), `MM3_MIN_CC=70/80` + `SAGUARO_MM3_MIN_CC` env (706-715), `HIP_ARCHS`/`HIP_ARCHS_UNVALIDATED`/`HIP_ARCHS_WAVE64` (137-142) | all | per-engine CC floors → one supported range in 1.4 |
| saguaro.py:1404-1417 | `select_build_backend()`: build / build-hip / build-metal / build-sycl dirs | all | keep |
| saguaro.py:1513-1698 | HIP toolchain: `hip_clang`, `rocm_sdk` (`ROCM_VENV`), `windows_rocm()` (`ROCM_PATH`/`HIP_PATH`/ProgramFiles), `rocm_pip`/`install_rocm` (per-arch `rocm[device-gfxNNNN]` wheels) | all HIP | toolchain detection; keep but centralize |
| saguaro.py:1733-1867 | `check_hip_pc()`: `pc["archs"]` from AMD GPU archs; `SAGUARO_HIP_ALLOW_ROCM6` (1801-1817) | all HIP | host detection |
| saguaro.py:1988-2060 | `compile_engine_intel()`: oneAPI env, `MKLROOT`; currently unreachable (`INTEL_NO_ENGINE`) | all (Intel) | parked |
| saguaro.py:2106-2154 | `nvcc_range()` (CUDA 12.8 for Blackwell; CUDA 13 drops Pascal/Volta), `nvcc_candidates()` (`CUDA_PATH`), `pick_nvcc` | all CUDA | toolchain detection |
| saguaro.py:2157-2169 | `cuda_arch_refusal()` | all CUDA | keep |
| saguaro.py:2327-2476 | `check_pc()`: per-family min cc, `--cuda-arch`, archs from cards | all | host detection |
| saguaro.py:3068-3086 | `cached_generator()` / `fresh_qfn_build()` (stale-cache guard) | qfn | keep |
| saguaro.py:3088-3092 | `arch_setting()`: never `native` for qfn | qfn | keep |
| saguaro.py:3095-3111 | `qfn_isa_floor()`: CPU probe → `-DSAGUARO_ISA_FLOOR=avx/none` | qfn | host detection → 1.4: fixed floor |
| saguaro.py:3114-3137 | `toolkit_root_defs()` (`CUDAToolkit_ROOT`), `host_compiler_defs()` (`CMAKE_CUDA_HOST_COMPILER`, C/CXX) | all | keep |
| saguaro.py:3140-3203 | `compile_engine()`: `-DCMAKE_CUDA_ARCHITECTURES` (3174), env `CUDA_DEVICE_ORDER` + `CUDA_VISIBLE_DEVICES` at build (3186) | all CUDA | fixed list |
| saguaro.py:3244-3295 | `cmake_steps()`: Windows `.bat` + `vcvars64.bat` | all | keep |
| saguaro.py:3298-3404 | `PROBE_CU`, `gpp_versions`, `host_order`, `toolchain_for()` (probe-compiles the host compiler) | all | keep |
| saguaro.py:3407-3432 | `hip_toolchain()`: `HIP_PLATFORM`/`HIP_COMPILER`/`HIP_RUNTIME`/`CCACHE_DIR`/`HIP_DEVICE_LIB_PATH` | all HIP | keep |
| saguaro.py:3447-3504 | `compile_engine_hip()`: `-DCMAKE_HIP_ARCHITECTURES` (3469) | all HIP | fixed list |
| saguaro.py:3532-3630 | `compile_engine_metal_qfn()` / `compile_engine_metal()`: `METAL_CPP_DIR`, `SAGUARO_GGML_DIR`, `MAYA_ENABLE_METAL`, `MAYA_METAL_TESTS=OFF` | glm, qfn (Metal) | keep |
| saguaro.py:5024-5091 | `compile_vision()`: runs `glm5next_patch.py`/`inkling2v_patch.py` first (5030-5031); `MAYA_VISION_HIP/TARGETS/AMDGPU_TARGETS/CMAKE_HIP_ARCHITECTURES` (5045-5048); CUDA archs (5061-5062); retry with `MAYA_VISION_FULL=ON` (5083-5084) | vision-glm | see §4 |
| saguaro.py:10104-10156 | `compile_vision_qfn()`: `-DSAGUARO_PORTABLE=OFF` (10122), `SAGUARO_VISION_HIP_ARCHS` (10125), `-DSAGUARO_VISION_CUDA=ON` + `CMAKE_CUDA_ARCHITECTURES` (10137) | vision-qfn | see §4 |

## 6. Build scripts and env vars read at build time

| file:line | what | engines | 1.4 handling |
|---|---|---|---|
| tools/build.py:41, 66-113, 134-221 | single entry point: `--backend`, `--arch` (default cuda `75`, hip `gfx1201`), `--isa-floor`, `--nvcc`, `--host-compiler`, `--rocm`, `--llama-dir`, `--gpu`, `--vision`, `--print`; `build_dir_of()` keeps its own dirs; `run_hip` passes `ROCM_PATH` | all | keep as the one builder |
| tools/qfn/build.sh | thin wrapper over `tools/build.py`; env `VISION`, `QFN_GGML_DIR`; `--cuda`, `--arch` | qfn | keep |
| tools/qfn/build_hip.sh:15-17 | `HIP_ARCHS` default `gfx1201`; env `ROCM`/`ROCM_PATH`, `QFN_GGML_DIR`, `TESTS`; `-DSAGUARO_ENABLE_HIP/PREFILL_MMQ/GGML_DIR`, `-DCMAKE_HIP_ARCHITECTURES` | qfn HIP | keep |
| tools/hip/build_maya_windows.bat:10-16, 29-35 | env `ROCM_VENV`, `BUILD_DIR`, `MAYA_HIP_ARCHS` (default `gfx1100`); cmake line `-DMAYA_PORTABLE=ON`, `-DCMAKE_HIP_ARCHITECTURES`, ROCm clang compilers, `--rocm-device-lib-path` | all (Windows HIP) | keep |
| tools/ds4/build_ernie_rx.sh | `HIP_ARCH` default `gfx1031`; env `HIPCC`, `ROCM_PATH`, `FORCE`, `EXTRA_SRC`; `hipcc -x hip --offload-arch=...`, `-DMAYA_USE_HIP=1`, `-DMAYA_DS4_IQ_ONLY` | ds4 | per-board script → 1.4: one build, runtime arch |
| tools/ci/check.sh:16, 44-45, 55-58 | env `SAGUARO_CI`, `SAGUARO_CI_PYTHON`; **per-host CMake options file** `$SAGUARO_CI/cmake.args`; flock build/GPU lanes | all | this is the sanctioned per-host override channel today |
| tools/hip_syntax_check.py:12, 118 | env `SAGUARO_HIP_SYNTAX_ROCM` (or `ROCM_PATH`, default `/opt/rocm`) — build gate, not a builder | all HIP | keep |
| tools/check_pre75.py | pre-sm_75 build gate | qfn | keep |
| saguaro.sh (whole) | wrapper only: raises `ulimit -l` (memlock), bootstraps `.venv`/`.python`; no build flags | all | n/a |
| tools/release_gate.py:74, 120-135 | checks build logs (`build-engine.log`, `build-vision.log`) for error lines per host (`paul` = P40 sm_61) | all | keep |

### Environment variables read at build time (consolidated)

| env var | read at | file:line |
|---|---|---|
| `CUDAARCHS` | cmake configure | CMakeLists.txt:234 |
| `CUDA_PATH` | nvcc discovery | saguaro.py:2113-2139 |
| `CUDA_DEVICE_ORDER`, `CUDA_VISIBLE_DEVICES` | build env | saguaro.py:3186 |
| `ROCM_PATH`, `HIP_PATH` | cmake + scripts | saguaro.py:1582-1640; tools/qfn/build_hip.sh; tools/ds4/build_ernie_rx.sh |
| `ROCM_VENV` | HIP toolchain | saguaro.py:1530-1537; tools/hip/build_maya_windows.bat:10 |
| `HIP_PLATFORM`, `HIP_COMPILER`, `HIP_RUNTIME`, `HIP_DEVICE_LIB_PATH`, `CCACHE_DIR` | HIP configure env | saguaro.py:3407-3432 |
| `MKLROOT` | oneMKL detection | CMakeLists.txt:101; saguaro.py:1898-1937 |
| `ONEAPI_ROOT` | Intel toolchain | setup.py:1179-1199 |
| `SAGUARO_BUILD_OUTPUT` | build dir | setup.py:125-127; saguaro.py:127-132 |
| `SAGUARO_MM3_MIN_CC` | mm3 CC floor override | saguaro.py:706-715 |
| `SAGUARO_HIP_ALLOW_ROCM6` | ROCm 6 acceptance | saguaro.py:1801-1817 |
| `SAGUARO_HIP_SYNTAX_ROCM` | HIP syntax gate | tools/hip_syntax_check.py:118 |
| `SAGUARO_CI`, `SAGUARO_CI_PYTHON` | CI host options + python | tools/ci/check.sh:16, 44-45 |
| `QFN_GGML_DIR`, `VISION` | qfn build wrapper | tools/qfn/build.sh |
| `SAGUARO_FORCE_ISA` | parity test run (build-time test) | engines/qfn/CMakeLists.txt:2041-2047 |

## 7. Generated headers / sources (consolidated)

| generated artifact | written by | consumed by |
|---|---|---|
| `generated/maya_build_id.h` (`MAYA_BUILD_ID`, `MAYA_RELEASE`) | cmake/build_id.cmake via `maya_build_id` target (CMakeLists.txt:1017-1023) | ds4, ik2 (`ik2_main.cu:59-60` uses `__has_include`) |
| `mmq-tab-<type>.cu`, `mmq-tab_kq-<type>.cu` | engines/qfn/CMakeLists.txt:2187, 2250 from `src/prefill/mmq_tab_instance.cu.in` | qfn MMQ libs |
| ggml-cuda TQ overlay headers (`ggml.h`, `mmq.cuh`, `tq*.cuh`, instances) | engines/qfn/cmake/strata_ggml_tq_overlay.cmake | qfn prefill |
| `clip.cpp` (with `SAGUARO_VISION_QWENVL_NO_PAD` getenv) | engines/qfn/tools/vision/CMakeLists.txt:100-123 | vision-qfn |
| lean stub `.cpp` files | tools/vision/lean.cmake | vision-glm |
| patched llama.cpp checkout (in place) | tools/vision/glm5next_patch.py, inkling2v_patch.py, ggml_vision_precision.py (run by saguaro.py:5030-5031) | vision-glm |
| patched ggml-cuda MMQ copy (`.strata-stamp`) | CMakeLists.txt:2323-2371 | root CUDA MMQ |
| patched ggml Metal copy (`.maya-stamp`) | cmake/metal_backend.cmake:51-89 | root Metal |

## 8. Open questions (found during inventory; NOT fixed — inventory only)

1. **`cmake/win_cpu_features.py:10` calls `setup.win_simd_features()`, which no longer exists in `setup.py`**
   (present in f8639370a, dropped by a later merge). The Windows CPU guard therefore seeds nothing and falls
   back to ggml's own check programs. Decide: restore the function or delete the seeder.
2. **`engines/qfn/CMakeLists.txt:18` `SAGUARO_ENABLE_SYCL` → `add_subdirectory(sycl)`, but `engines/qfn/sycl/`
   does not exist.** Enabling the option fails at configure. Decide: remove the option or restore the directory.
3. **Root `CMakeLists.txt:2658` `include(cmake/glm_dsa.cmake OPTIONAL)`** — the file does not exist (only the
   `cmake/glm_dsa.d/` directory, which nothing includes). Dead line; remove or restore.
4. **`engines/qfn/metal/CMakeLists.txt:116` hardcodes `STRATA_VERSION="0.1.48-metal"`** while the project version
   moves; the Metal engine reports a stale version. Decide: derive from the project version.
5. **Arch-list divergence**: `engines/qfn/cmake/hip_backend.cmake:13-16` knows gfx1151/gfx1152; the root
   `cmake/hip_backend.cmake:14-22` does not. Unify into one table.

## 9. Summary for arch 1.4

Machine-specific decisions live in five places, in decreasing order of how much they must move:

1. **Per-source ISA flags** (root 2079-2264, qfn 1830-1985) — the biggest block. 1.4 replaces them with one
   shared CPU-kernel library at a fixed floor plus runtime dispatch (the `SAGUARO_FORCE_ISA` / CPUID-probe
   machinery already exists in `src/kernels/cpu/`).
2. **Per-engine GPU arch filters and `native` resolution** (root 228-324, 1180-1192, 1438-1456, 1611-1638;
   qfn 269-319) — collapse to one supported arch range per release binary.
3. **Build-time host probes baked into defines** (`MAYA_HIP_ARCHS`, `SAGUARO_HIP_ARCHS`,
   `SAGUARO_VISION_HIP_ARCHS`, the five `*_HIP_VMM` probes, `MAYA_HAS_WMMA`, `SAGUARO_NATIVE_EXPERTS`) —
   `gpu_arch.h` (vision-qfn) and `arch_defaults.cpp` (qfn core) already show the runtime-probe pattern.
4. **Setup-detected values feeding CMake** (setup.py CPU/GPU/PCI detection → `qfn_isa_floor`, arch lists,
   `GGML_CPU_ARM_ARCH`) — keep detection for *selection of a release*, remove it from *what the binary contains*.
5. **Per-host override channels** (`$SAGUARO_CI/cmake.args`, the env vars above) — these stay; they are the
   escape hatch, not the default path.