# REPORT-arch14-deps

Task: `PLAN-arch14-deps.md` - inventory the bundled/third-party dependencies per engine for the 1.4 rework
(binaries + one shared core/platform layer + nothing machine-specific at build time). INVENTORY ONLY: no code
changes, no builds, no GPU runs.

## What changed

One new file, committed as `a76b9fdd6` ("arch14-deps: inventory the bundled/third-party dependencies per engine"):

- `docs/design/arch14/dependencies.md` (new, 137 lines) - the inventory. Structure:
  - an engine map (saguaro-glm/ds4/mm3/hy4/ik2/ling/qfn, vision-glm, vision-qfn, the Python side) with each
    engine's CMake targets and where its build lives;
  - §1 llama.cpp: the single build pin `3cf03257` (`setup.py:30`), the setup's zip download
    (`setup.py:773`), the three configure-time `FetchContent`s (top level `CMakeLists.txt:2203`, Metal
    `cmake/metal_backend.cmake:37`, QFN `engines/qfn/CMakeLists.txt:1923`), the two vision builds that compile
    llama.cpp's `mtmd` (and QFN's build-time `clip.cpp` rewrite), the mirrored `moe_mmq_tab.cuh`, the dormant
    `SAGUARO_ORACLE_*` knobs, and the separate CITATION pin `272aad8b9` in `ref/upstream-llama.cpp`;
  - §2 the vendored ggml files: `third_party/ggml/{VERSION.txt,LICENSE,ggml-common.h}` + the three patches
    (`mmq-fused-swiglu`, `metal-sparse-mla`, `metal-allocator-free-blocks`), QFN's duplicate copies, and the
    agentionai-fork trellis files (`ggml-common-tq.h`, `third_party/ggml-tq/*.cuh`) behind the configure-time TQ
    overlay;
  - §3 attribution-only vendored code (exllamav3's EXL3 derivations, beellama.cpp's DFlash2 derivations), the
    only C++ JSON parser (`src/strata_fmt/sf_json.h`, hand-written - no nlohmann/cJSON/rapidjson anywhere), the
    in-repo compat layers, and Catch2 (test-only, `tests/CMakeLists.txt` absent from the published source);
  - §4 Python: `PY_PACKAGES` (`setup.py:33`, pip into `.venv`), the 9 offline TUI wheels (`third_party/wheels`),
    TheRock's ROCm wheels from repo.amd.com on Windows AMD (`saguaro.py:1668`), gguf-py via `sys.path` from the
    llama.cpp checkout (tools only), and the stdlib-only serve layer (+ lazy pillow/numpy for vision);
  - §5 system libraries: CUDA `cudart`+`cublas` (no cuBLASLt), ROCm `hip::host`/`roc::hipblas`/`roc::hipblaslt`
    (+ QFN's Windows delay-load of the ROCm DLLs), optional zstd and oneMKL, pthreads, and the two absences the
    plan asked about: NO libnuma (NUMA read from sysfs) and NO liburing (Linux `O_DIRECT` pread pool instead);
    Windows DLLs loaded at runtime (advapi32/dxgi/dbghelp); Metal via the OS SDK with shaders embedded;
  - §6 the ship/drop list for a binary release, §7 open questions.

Each table row is `file:line | what | which engines | suggested 1.4 handling`, per the plan.

## Files touched

- `docs/design/arch14/dependencies.md` - created (the only change).

Nothing else was modified; no code, no build files, no tests.

## Tests run and their results

None - the plan is inventory-only ("No code changes, no builds, no GPU runs") and names no test modules. All
cited `file:line` references were re-checked against the tree at commit `ec20e9978` while writing (a few line
numbers were corrected during drafting: `.gitignore:34`, `docs/DGX_SPARK_BUILD.md:53/56-65/73-75`,
`engines/qfn/CMakeLists.txt:60-66`, and the EXL3/zstd/strata_fmt engine attributions).

GPU tests left to the manager: **none** - this task produced no code changes, so there is nothing to re-test on
GPUs. (No CUDA/HIP binaries were built or run, no engine was started, no `nvidia-smi` was run.)

## Open questions (also listed in the doc's §7)

1. Two upstream pins coexist - BUILD `3cf03257` (setup.py, VERSION.txt, all three FetchContents) vs CITATION
   `272aad8b9` (`ref/upstream-llama.cpp`). 1.4 should state the rule in one place so they are not conflated.
2. A third fork appears only in QFN: agentionai/llama.cpp @ `073bc9e68` (trellis TQ2_T/TQK6/TQK7 types). If the
   trellis experts leave a binary release, this fork leaves with them.
3. `third_party/ggml/` holds no compiled ggml - only the header, pin, license and three patches - while
   `docs/DGX_SPARK_BUILD.md:61` describes it as "a patched copy of llama.cpp's ggml-cuda sources". The 1.4
   vendored copy should make that sentence honest.
4. The optional DFlash2 drafter MODEL is CC BY-NC-ND 4.0 (non-commercial) - a release checklist item, not a
   code dependency.
5. zstd is optional today (packs are refused without it) and oneMKL optional at build AND run time; 1.4 must
   decide whether a binary release claims pack reading / Intel-GPU product paths and ship those libs or drop
   the features.
6. `data/exl3-exllamav3/*.bin` are committed test fixtures (regenerable via `tools/exl3_exllamav3_fixture.py`,
   which needs an exllamav3 venv) - test-only, drop from releases.