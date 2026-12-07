# REPORT — arch14-gpuless-ci

Task: read PLAN-arch14-gpuless-ci.md (and ref/) and carry it out. The plan is INVENTORY ONLY for the 1.4
architecture rework: every test suite (tools/, serve/, ctest, engines/qfn tests, src/*/_test), whether it
can run without a GPU today, what a GPU-less CI (Linux/Windows/macOS) could run as is, and the smallest
changes that would open more of it — written to docs/design/arch14/<name>.md and committed. No code
changes, no builds, no GPU runs.

## What changed

- Added `docs/design/arch14/gpuless-ci.md` (256 lines) — the inventory, committed as `600b0fe00`
  ("arch14: the gpuless-ci test-suite inventory"). Base: saguaro/dev @ `ec20e9978`, branch
  `saguaro/q1-arch14-gpuless-ci`.
- No other file touched. No code changes, no builds, no test runs, nothing GPU (per the plan's terms;
  the plan names no test module to run, and forbids builds and GPU runs).

## What the inventory found (summary — details and file:line in the doc)

- Today's GPU-less CI (`.github/workflows/tests.yml`, `windows.yml`, `macos.yml`) runs: the serve/ suite
  (95 files), the tools/ suite (~127 files incl. subpackages), five standalone doc/compat checkers, ten
  hand-compiled C++ CPU steps, the QFN HIP compile-only job (manual), the Windows engine builds + tools
  suite (continue-on-error), and the macOS Metal CPU tests + `arena_budget_test`. One test is
  GPU-conditional and skips cleanly without a card: `tools/test_alloc_recovery.py:114-115`.
- No workflow runs ctest for the top-level project or engines/qfn: `MAYA_BUILD_TESTS` /
  `SAGUARO_BUILD_TESTS` default OFF because `tests/CMakeLists.txt` (top-level and qfn) was never
  committed (`CMakeLists.txt:210-213`, `engines/qfn/CMakeLists.txt:132-135`), and the
  `add_subdirectory(tests)` Catch2 path is dead.
- GPU-free ctest ready today, once a job passes `-DMAYA_BUILD_TESTS=ON`: 78 registrations in
  `CMakeLists.txt` (76 runnable on Linux — minus the WIN32-only `ds4_copy_cache_windows_test` and the
  data-blocked `expert_parity`, which hard-requires the absent `pack/full/experts.bin`), plus ~119 CPU
  registrations in `engines/qfn` (Linux-only suite by design, `CMakeLists.txt:2574-2577`).
- ~24 host-only tests (30 registrations) are trapped inside the `MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP`
  gate (`CMakeLists.txt:690-2075`; qfn's `:519-1653` likewise) — they would run GPU-free but cannot
  build without a toolkit. Moving them out is the biggest single widening and is exactly 1.4's
  "nothing machine-specific at build time" point.
- Smallest changes to open more (doc section 4, in order): add the ctest CPU job (no code); guard
  `expert_parity` on `EXISTS pack/full/experts.bin` (pattern at `engines/qfn/CMakeLists.txt:551-557`);
  un-gate the trapped host-only tests; fix the suite defaults; gate the Windows tools suite once green;
  fold tests.yml's hand-compiled steps into the job; platform-shim qfn's Linux-only tests for Windows.
- Dead/orphan findings: `engines/qfn/tests/sycl/test_setup_intel_prefill.py` imports a missing module;
  18 unregistered test programs under `tests/` (GPU-era manual benches); `glm_pack_test` and
  `dequant_bf16_test` are built but never registered.

## Files

- `docs/design/arch14/gpuless-ci.md` — new, committed.
- `scratch/map_tests.py`, `scratch/addtests_map.txt` — working aids (an add_test→if()-gate mapper and
  its output), under scratch/ per the run rules; not committed (scratch/ is ignored).
- `ref/` was read (glm.py, ling.py, load.py headers) for the 1.4 context; nothing there is a test suite.

## Tests run and their results

None — the plan is inventory only ("No code changes, no builds, no GPU runs") and names no test module
to run. Every claim in the doc comes from reading the sources at `ec20e9978` (CMakeLists gate mapping,
workflow files, test-file headers); the doc's open question 3 flags that the trapped-tests classification
should be confirmed by the first CPU-only ctest job.

GPU tests left to the manager (never run here, listed for the record — full list in the doc's section 5):
the top-level ctest GPU block (`CMakeLists.txt:690-2075`, 88 registrations: all `*_parity`,
`glm_model_test`, device selftests, the HIP suite, `glm_model_big_*`, mm3/hy4/ling GPU tests, oracle
parity), engines/qfn's GPU block (`:519-1653`, 131) + CUDA/HIP prefill (`:2278-2325`, `:2408-2425`) +
`native_expert_parity_*` (`:2458-2513`), the Metal GPU tests (`cmake/metal_backend.cmake:130-156`
beyond the two CPU ones, `engines/qfn/metal/tests/` parity herd, `src/ik2/metal` both tests),
`dequant_bf16_test` (needs the 38 GB shards), `tools/ci/` T1, `tools/card_tests/` checks,
`tools/accuracy/` card half, nightly GPU runs, and the 18 orphan `tests/` programs. Runbooks:
`CONTRIBUTING.md:58-61` (V100s before merge), `tools/qfn/build_hip.sh:7-8` (ctest on the HIP card).

## Open questions

The doc's section 6, repeated here for Ken:

1. `tests/CMakeLists.txt` (the Catch2 suite behind `MAYA_CUDA_TESTS`) was never committed on any branch
   — dead reference or missing file? 1.4 should wire or delete it.
2. `expert_parity`'s `pack/full/experts.bin`: fetch/generate in CI, or `EXISTS`-guard both copies?
3. The trapped host-only tests' classification rests on their comments/link lines (no build was run);
   the first CPU-only CI job verifies it.
4. The 18 orphan `tests/` programs: delete in 1.4 or fold under a card-tests umbrella?
5. `tools/accuracy/test_vs_llamacpp.py` has no `__init__.py` — confirm whether 3.12's unittest
   discovery picks it up, and name it explicitly if the lane should own it.
6. `engines/qfn/tests/sycl/test_setup_intel_prefill.py` is dead (imports a missing
   `engines/qfn/sycl/setup_intel.py`) — delete with the SYCL remnants or restore the module?