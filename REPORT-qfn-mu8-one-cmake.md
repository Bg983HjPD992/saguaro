# REPORT - qfn-mu8-one-cmake (MU-8: one CMake for QFN incl. Metal, SAGUARO_BACKEND=metal; P4 item 5, 1.4.1)

Base: saguaro/q1-int-14u (712723e10 = v1.4.0-beta.16). `saguaro/q1-mu-6a-step-seam` was already merged
("Already up to date" at the start). Branch: `saguaro/q1-qfn-mu8-one-cmake`, 5 commits (below).

## What changed

MU-8 makes engines/qfn's CMake the ONE CMake for QFN on every backend: `SAGUARO_BACKEND=metal` configures
the Metal backend inside the tree, the hand-kept Metal source list and metal/'s own CMake project are gone,
and saguaro.py's Metal set-up configures the one tree. CUDA and HIP compile commands are byte-identical
before/after (the diff below).

1. **One source list** - `engines/qfn/cmake/qfn_host_sources.cmake` (new): every host source of the tree,
   once, with the per-backend seats named apart - `SAGUARO_QFN_SRC_CORE / _ENGINE` (shared), `_ENGINE_CUDA`
   (the .cu companions, step_cuda.cpp, the CUDA-only units), `_ENGINE_METAL` (step_metal.cpp),
   `_PREFILL_HOST / _NGRAM / _SPEC / _TURBO / _SCHED / _SCHED_GPU / _PLATFORM / _OBS / _MODEL / _MEM /
   _SERVE / _CONV / _EXEC / _PROGRAM` (shared units and the strata program), `_METAL_EXTRA` and
   `_PROGRAM_METAL` (the Metal-only seats). The CUDA/HIP targets (strata_core, strata_kernels' ngram seat,
   strata_engine, strata_prefill, strata_mem, strata_serve, strata_conv, strata_exec, strata, strata_spec,
   strata_turbo, strata_sched, strata_platform, strata_obs, strata_model) assemble from it - membership
   unchanged, verified by the compile-command diff.
2. **The Metal backend** - `engines/qfn/cmake/backend_metal.cmake` (new) + the `SAGUARO_BACKEND` hook in
   engines/qfn/CMakeLists.txt (after the stamp block, before the GPU sections; a bogus value is refused by
   name). It carries metal/CMakeLists.txt's two parts as they were - the kernel tree (mtl_rt, mtl_artifact,
   the tests/*.cpp programs) and the engine (strata_gpu_metal over metal-cpp, strata_metal_host,
   strata_metal_kernels, the strata target -> saguaro-qfn, the ctest entries) - but the engine's host
   sources and program come from the one list. **Deleted:** `engines/qfn/metal/CMakeLists.txt` and its
   `SAGUARO_BUILD_STAMP` plumbing (the one tree's stamp block above the hook covers the Metal build - the
   top project's when the tree joins it).
3. **saguaro.py's Metal set-up on it** - `compile_engine_metal_qfn` configures
   `-S engines/qfn -DSAGUARO_BACKEND=metal` into build-metal/qfn (the folder, the target `strata` ->
   saguaro-qfn, the stamp, the metal-cpp download and the bench/baseline folder logic are unchanged: the
   exe's folder still holds the cache of the project that built it). `tools/test_build_py.py`'s MetalLines
   pins the new line.
4. **The followers** - `.github/workflows/macos.yml`'s qfn-metal job configures the one tree with
   `-DSAGUARO_BACKEND=metal`; `tools/check_non_linux.py` reads the Mac build's host set from
   qfn_host_sources.cmake's sets instead of the deleted SAGUARO_METAL_HOST_SOURCES (phase 1's platform/+core
   filter and phase 2's whole-set semantics unchanged; the set now also carries binding_selftest.cpp, which
   the Mac build compiles and the old `${S}/`-token parse missed); its fixtures/tests follow. Stale comments
   in tools/build.py, tools/maya_bench.py, tools/test_bench.py, engines/qfn/metal/tests/gyro_parity.sh and
   src/ik2/metal/CMakeLists.txt name the new entry.

### Files

- new: `engines/qfn/cmake/qfn_host_sources.cmake`, `engines/qfn/cmake/backend_metal.cmake`
- deleted: `engines/qfn/metal/CMakeLists.txt`
- changed: `engines/qfn/CMakeLists.txt`, `saguaro.py`, `tools/test_build_py.py`,
  `.github/workflows/macos.yml`, `tools/check_non_linux.py`, `tools/test_check_non_linux.py`,
  `tools/build.py`, `tools/maya_bench.py`, `tools/test_bench.py`,
  `engines/qfn/metal/tests/gyro_parity.sh`, `src/ik2/metal/CMakeLists.txt`

### Commits

1. `c1e1b6ceb` MU-8 step 1: the one source list + the CUDA/HIP targets rewired + the SAGUARO_BACKEND hook
2. `4423de159` MU-8 step 2: backend_metal.cmake; metal/CMakeLists.txt + its stamp plumbing deleted
3. `9809f057b` MU-8 step 3: saguaro.py's Metal set-up on the one CMake (+ test_build_py)
4. `4e119c315` MU-8 step 4: the qfn-metal CI job and check_non_linux follow the one CMake
5. `9c8e29e58` MU-8 step 5: the two stale metal/CMakeLists.txt comments

## The CUDA + HIP compile-command diff (the plan's requirement)

Both configure lines are the builds' own (CUDA: saguaro.py's compile_engine line for the QFN target,
sm_75, CUDA 13.1 at /usr/local/cuda-13.1; HIP: tools/hip_syntax_check.py's configure_args - MAYA_ENABLE_HIP
+ SAGUARO_QFN, gfx1201, the syntax toolchain's stand-ins), captured before the change and after it, with
only the build-folder path normalized (the generated overlay sources' paths carry it):

```
CUDA configure compile commands: before 917 entries, after 917 entries -> BYTE-IDENTICAL
HIP  configure compile commands: before 646 entries, after 646 entries -> BYTE-IDENTICAL
```

(scratch/cuda-before-db.json, scratch/cuda-after/compile_commands.json, scratch/hip-before-db.json,
scratch/hip-after-db.json; the comparison's output is scratch/flags-diff-result.txt.) Zero flags, includes,
defines or sources changed on either backend.

## Tests run here (all CPU-only; no GPU touched)

- `python3 tools/test_build_py.py` - 19/19 OK (the Metal configure line's new shape).
- `python3 tools/test_check_non_linux.py` - 24/24 OK (the host-set parse's new source).
- `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` - clean:
  "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6,
  src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201".
- Linux configure + build checks:
  - CPU: top project (`cmake -S . -B scratch/cpu`, no backend) and engines/qfn standalone
    (`scratch/qfn-cpu`) configure; `strata-gguf` + `strata-plan` build (rc 0).
  - CUDA: `scratch/cuda-before` / `scratch/cuda-after` configure (rc 0, commands identical above);
    `strata-plan`, `strata-gguf`, `strata_core` (device.cu / pinned.cu through nvcc sm_75) build (rc 0).
    The full engine build (strata_kernels et al.) is card-host territory and was not run here.
  - HIP: the configure above (the syntax check's own) + the full syntax sweep - a HIP *build* needs ROCm's
    device libraries, which this box's syntax toolchain does not carry (the check's docstring says so).
- The Metal branch, as far as it runs on Linux:
  - `cmake -S engines/qfn -DSAGUARO_BACKEND=metal` on Linux refuses cleanly ("builds on macOS only");
    `-DSAGUARO_BACKEND=cuda` is refused by name.
  - A full configure of the branch runs with a stand-in toolchain (the HIP syntax check's stand-in shape:
    scratch/metal-parse - a Darwin system name, g++/gcc for C/CXX, a fake OBJCXX "compiler" and
    install_name_tool stand-ins): every target lands (mtl_rt, mtl_artifact, strata_gpu_metal,
    strata_core_metal, strata_metal_host, strata_metal_kernels, strata -> saguaro-qfn, the kernel-tree
    test programs); strata_metal_host's 62 objects are exactly metal/CMakeLists.txt's old host set (checked
    entry by entry against `git show HEAD~...:engines/qfn/metal/CMakeLists.txt` before the deletion, and
    against the generated build.ninja after); step_cuda.cpp / conv_chunks.cpp / nv_defaults.cpp / dflash2.cpp
    are not in it and step_metal.cpp is; ctest lists runtime_hello, host_sampler_test, slot_logit_bias_test.
  - A real macOS compile/link was NOT run here (no macOS on this box) - that is the manager's round.

## Left to the manager (the GPU / Mac card rounds - nothing GPU was run here)

1. **The Mac card round (the plan's):** the stock `./saguaro.sh --update` on the Mac builds saguaro-qfn
   through the new configure (build-metal/qfn, target strata), the GS stamp is written, then **G1**
   (greedy-identical on the Mac's fixed set: short, 32K, 120K, picture) and **G3**. Note for the round: the
   Mac engine's `STRATA_VERSION` is now the tree's version (0.1.49.x) where metal/'s project hardcoded
   "0.1.48-metal" - the load line's version string changes; that is the one flag that changes on Metal
   (the plan says flags change on this step, as P1 item 3).
2. **macOS ctest** of the Metal branch (`runtime_hello` needs a Metal device; `host_sampler_test`,
   `slot_logit_bias_test` are CPU) and the parity herd (metal/tests/*) on a real Mac - the qfn-metal CI job
   now exercises the configure on GitHub's runners.
3. **CUDA / HIP card gates** (G0/G1/G3 on the T4 box / the R9700) if the manager wants a card confirmation
   on top of the byte-identical compile commands - the compiled code cannot have changed.
4. The full CUDA/HIP *builds* on the card hosts (this box ran configure + a representative subset only).

## Open questions

1. **The top-level CMakeLists.txt does not get SAGUARO_BACKEND in this step.** DESIGN-metal-unify section 5
   puts `SAGUARO_BACKEND = cuda|hip|metal` on the TOP project and removes `MAYA_ENABLE_METAL` + its
   `return()` - but that removal takes maya-metal (GLM) with it, and GLM's move to `add_saguaro_engine` is
   P7 (DESIGN: "The two side projects are then deleted" at their P7 ports). This step wires the switch where
   the plan scopes it (engines/qfn's one CMake) and saguaro.py configures engines/qfn directly - which also
   keeps the Mac's build folder layout (the exe's folder holds the cache of the project that built it) and
   the bench/baseline folder logic untouched. If the manager wants the top-level entry now (with the exe
   moving to <build>/qfn/qfn or the sub-binary-dir reshaped), say so and it is a follow-up.
2. **macOS ctest of the whole L0/L1 suite** (DESIGN section 5: "the whole L0/L1 suite ... builds and runs on
   macOS unchanged", today's 99 ctest targets incl. gpu::fake) is not wired by this step: the top project's
   test suite still configures through MAYA_BUILD_TESTS under a MAYA_ENABLE_* backend, and the metal branch
   returns before it. The Metal branch's own ctest entries (the three above) carry over; the suite-on-macOS
   item belongs with the CI merge (D-048) at the top-level integration (open question 1).
3. `tools/check_non_linux.py`'s phase-2 host set now includes binding_selftest.cpp (the old parse missed
   it - it is a raw path in the old add_library, not a `${S}/` token). It compiles in the non-Linux world
   like the rest of the set; if the release gate ever flags it, the fix is one line in
   qfn_host_sources.cmake's comments, not a behavior change.
4. The old metal project's `option(SAGUARO_METAL_ENGINE)` and the `METAL_CPP_DIR`-absent early return
   (kernel tree only) carry over unchanged; a hand `cmake -S engines/qfn -DSAGUARO_BACKEND=metal` without
   METAL_CPP_DIR still builds just the kernel tree, as before.