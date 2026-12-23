# FIX-REPORT - qfn-mu8-one-cmake: the REVIEW-RESULT.md findings, fixed

Branch `saguaro/q1-qfn-mu8-one-cmake`, on top of the review commit 61043fe28. Five findings (F1 + N1-N4),
five commits, one per finding - nothing in the review left unfixed, nothing deferred. Every check below was
run CPU-only / compile-only in this worktree: no GPU test binary, no engine run, no nvidia-smi/NVML load;
the two toolchain paths only as arguments to the plan-named tools; logs and captures under scratch/ (fix-*).

## F1 (blocking) - Mac --compare's git-ref flow could not build a pre-MU-8 baseline - FIXED

**What the review found:** MU-8 moved the Mac engine's cache home to engines/qfn (saguaro.py:3661-3662), and
`other_root` takes the baseline's source folder from THAT cache's home - so a pre-MU-8 baseline (1.4.0-beta.16
and older, whose Mac engine is engines/qfn/metal's own project) got configured from its engines/qfn, where
`-DSAGUARO_BACKEND=metal` is no option and `strata` sits behind the CUDA/HIP gate a Mac configure leaves off -
"ninja: unknown target 'strata'" on the G3 git-ref baseline build. The docstring claimed the cache's home was
the baseline's folder either way (false), and the compare test covered only the pre-MU-8 layout.

**What changed (commit 7256a5b79):**

- `tools/maya_bench.py` `other_root`: inside the engines/qfn family branch, a fallback - when the source folder
  is exactly engines/qfn, THIS build's cache carries `SAGUARO_BACKEND=<type>=metal`, the baseline checkout has
  no `engines/qfn/cmake/backend_metal.cmake` (the one CMake's hook, new in MU-8) but DOES have
  `engines/qfn/metal/CMakeLists.txt` (the pre-MU-8 shape), the baseline is configured from
  `engines/qfn/metal` instead. `cmake_target_for_program` then reads the target from that project's own
  CMakeLists (strata in every 1.2.x-1.4), and the copied options (METAL_CPP_DIR, SAGUARO_GGML_DIR,
  CMAKE_BUILD_TYPE) are the old project's own; `-DSAGUARO_BACKEND=metal` rides along as the harmless unknown
  cache entry the review named. Post-MU-8 baselines are untouched (they carry the hook - the copied
  SAGUARO_BACKEND=metal is honoured by it), and the Saguaro-folder early return is untouched.
- One scoping decision beyond the review's sketch: the sketch's condition (rel is engines/qfn + the checkout's
  shape) alone would also fire on a LINUX compare against a pre-MU-8 baseline - those checkouts carry
  metal/CMakeLists.txt too - and would misroute the Linux flow into the old Metal project, breaking a flow
  that works today. The fallback therefore also requires this build's cache to carry SAGUARO_BACKEND=metal:
  only a Mac Metal build's cache has it (the hook refuses metal off macOS, so no Linux cache can carry a
  working one), and a Linux compare's pre-MU-8 baseline still configures engines/qfn under the copied
  SAGUARO_ENABLE_* switches, as ever. The added guard test below pins exactly this.
- The docstring (:1474-1483) now says what the code does: the baseline's source folder is read from THIS
  build's cache (its home is engines/qfn on this tree's Mac builds), never the baseline's own, and the
  pre-MU-8 shape falls back to engines/qfn/metal. The false "(the cache's home is that folder either way)"
  is gone.
- `tools/test_maya_bench_compare.py`: the module docstring follows; `_cmakes` grows a `metal_hook` parameter
  (a baseline checkout carrying engines/qfn/cmake/backend_metal.cmake); three cases added -
  1. `test_mac_metal_a_pre_mu8_baseline_is_built_through_its_metal_project` - the review's case: current
     cache home=engines/qfn + SAGUARO_BACKEND=metal, baseline carrying only metal/CMakeLists.txt ->
     -S wt/engines/qfn/metal, -B wt/build-metal/qfn, --target strata, and the copied options ride;
  2. `test_mac_metal_a_post_mu8_baseline_configures_engines_qfn` - a baseline carrying the hook is
     configured from engines/qfn (no fallback);
  3. `test_a_non_metal_build_keeps_its_pre_mu8_baselines_engines_qfn` - the Linux guard: no
     SAGUARO_BACKEND=metal in the cache, baseline carrying metal/CMakeLists.txt anyway -> engines/qfn.
  The two pre-MU-8-layout Mac tests keep passing unchanged (their cache home is engines/qfn/metal, which the
  fallback's `rel == engines/qfn` test leaves alone).

## N1 (nit) - tools/gate/run.py's mac HOSTS "ci" string - FIXED

Commit 4db46b968: the qfn-metal job now "builds and links engines/qfn with -DSAGUARO_BACKEND=metal"
(.github/workflows/macos.yml:165's configure line), not "engines/qfn/metal" (deleted with MU-8). Data-table
text only, no behaviour; no test pins the string (checked).

## N2 (nit) - docs/RELEASE-CHECKS.md:17 - FIXED

Commit f698ccf3e: check_non_linux's phase-1 set is now "the `platform/` and `core/` sources of the Metal host
sets in `engines/qfn/cmake/qfn_host_sources.cmake`" - matching tools/check_non_linux.py:10-11 and
:164-166 (the one source list since MU-8). Wording only; the kernel-library half of the line
(metal/src/engine/*.cpp) is still where the tool reads it and stays.

## N3 (nit) - tools/build.py:20 usage line - FIXED

Commit 422724fc5: the --backend metal example now reads "engines/qfn with -DSAGUARO_BACKEND=metal (MU-8:
metal/'s own project went with it; the setup's Metal path)", matching the module docstring above it (:9-10).
Usage text only; tools/test_build_py.py (the module that pins build.py's configure lines) re-run after: 19/19.

## N4 (nit) - backend_metal.cmake dropped the old project's Release default - FIXED

Commit 40bd99c6d: `if(NOT CMAKE_BUILD_TYPE) set(CMAKE_BUILD_TYPE Release) endif()` back in
engines/qfn/cmake/backend_metal.cmake, exactly the old metal/CMakeLists.txt's block (712723e10:36-38) and in
the same position (after the CXX/OBJCXX standards, before the -O2 Release flags). A hand
`cmake -S engines/qfn -DSAGUARO_BACKEND=metal` with no -DCMAKE_BUILD_TYPE gets Release again, where metal/
alone used to default to it. Verified on the Linux stand-in (the coder's scratch/metal-parse toolchain, the
review's own configure line, configure-only - no GPU, no compile of Metal code):

- no -DCMAKE_BUILD_TYPE (scratch/fix-metal-nodbt, rc 0): every translation unit carries an optimization flag -
  the 20 Metal CXX/OBJCXX entries at -O2 (the backend's Release flags), ggml's 6 C entries at the toolchain's
  default -O3; none unoptimized. Before the fix this configure had CMAKE_BUILD_TYPE empty and no -O flags on
  the Metal seats (the review's "unoptimized Metal flags").
- -DCMAKE_BUILD_TYPE=Debug (scratch/fix-metal-debug, rc 0): the cache keeps Debug and no entry carries an -O
  flag - the default does not override an explicit type, as the old project's block never did.
- The documented paths (saguaro.py:3662, macos.yml:165, gyro_parity.sh:7) all pass Release explicitly and are
  unchanged by the block; the CUDA/HIP configures never include backend_metal.cmake (the hook includes it
  only under SAGUARO_BACKEND=metal, then returns), so the plan's byte-identical CUDA/HIP compile commands are
  untouched by every fix in this report (F1/N1-N3 are Python tooling and text; N4 is metal-only CMake).

## Checks run here (all CPU-only / compile-only; no GPU touched)

- `tools.test_maya_bench_compare`: 42/42 OK (39 before + the 3 new F1 cases) - venv python; the system
  python3 lacks jinja2 (a pre-existing environment gap in serve.frontend's import chain, unrelated to these
  fixes - the three bench-plan tests error there identically with or without them).
- `tools.test_build_py`: 19/19 OK. `tools.test_check_non_linux`: 24/24 OK (the two modules the review
  re-ran for the plan's conformance).
- The Metal stand-in configure, both ways (above, N4).
- The HIP syntax check (the harness command, gfx1201, -j 16): rc 0, run twice here -
  "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6,
  src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" (scratch/fix-hip-check.log
  and scratch/fix-hip-check2.log, both byte-identical to the review's verified rc-0 log; the tool prints that
  line only with zero failures and returns 0 only then). A host event cut the first run's wrapper right after
  the tool finished (its log complete, the rc uncaptured); the second run is this report's own rc record.
- Not re-run, and not needed: the CUDA/HIP compile-command diffs (the review verified 917/917 and 646/646
  byte-identical; no fix here touches a CUDA/HIP configure path or a compiled source - see N4 above), the
  CUDA subset build, the CPU/HIP configures (untouched code paths).

## Left to the manager (the GPU / Mac card rounds - nothing GPU was run here)

1. **The Mac card round (the plan's):** the stock `./saguaro.sh --update` through the new configure
   (build-metal/qfn, target strata -> saguaro-qfn), the GS stamp, then G1 (greedy-identical on the Mac's
   fixed set: short, 32K, 120K, picture) and **G3 - the git-ref arm now works against a pre-MU-8 baseline**
   (F1's fix; read the finding and commit 7256a5b79 before a git-ref G3 arm against 1.4.0-beta.16 or older).
   The STRATA_VERSION note from the branch report stands (the load line's version string changes on Metal).
2. **macOS ctest** of the Metal branch (runtime_hello needs a Metal device; host_sampler_test,
   slot_logit_bias_test are CPU) and the parity herd (metal/tests/*) on a real Mac; the qfn-metal CI job
   exercises the configure on GitHub's runners.
3. **The CUDA / HIP card gates** (G0/G1/G3 on the T4 box / the R9700) and the full CUDA/HIP engine builds on
   the card hosts - confirmation, not discovery: no fix in this report changes a compiled source or a
   CUDA/HIP configure path.