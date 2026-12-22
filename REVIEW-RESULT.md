VERDICT: MERGE-WITH-NITS

# REVIEW - gl-speed-mmvq: Glimmer decode GEMVs on the native MMVQ/IL family

Reviewed `git diff c3c2b0799..HEAD` (commits d9cf89ab7, 8d10417de, a703a84ef) against
PLAN-gl-speed-mmvq.md and REPORT-gl-speed-mmvq.md. Read-only review; this file is the only thing written.

The route is real and faithfully ported: the decision is a pure header (`include/maya/kernels/glm_mmvq.hpp`)
the backend and the CPU test share; the IL kernels (`src/kernels/cuda/native_mmvq.cu:1143-1908`) are a faithful
transcription of QFN's family (verified cell-by-cell against `engines/qfn/include/strata/kernels/mmvq_il_table.hpp`
and QFN's IL section / `q8_1_il.cuh`); the wiring (`src/kernels/cuda/glimmer_linear.cu:385-408`) passes the right
shapes and keeps the old kernel as the fallback. No correctness bug found; no plan item outstanding. The nits
below are non-blocking.

## Verification I ran myself (this box, CPU + build only; no GPU work)

- **CUDA sm_75 build** (`scratch/build-sm75`, Release, `-DMAYA_NATIVE_EXPERTS=OFF`, nvcc 13.1): `maya_kernels`
  links; `glm_mmvq_route_test` and `glm_mmvq_device_test` both compile and link. Re-ran the build (EXIT=0); the
  objects carry the new symbols (`native_mmvq_il_kernel<IlQ3K,...>`, `native_q8_1_interleave_kernel`,
  `mmvq_switch` / `device_cc` / `il_scratch` / `routed_stream`, `kIlRows_61/75`), so the build is current.
- **HIP syntax check** (`tools/hip_syntax_check.py --rocm .../rocm-7.1-syntax --ggml .../llama.cpp-3cf03257
  --arch gfx1201 -j 16`): EXIT=0 - `src/ 110 of 110, engines/qfn 82 of 82`, clean. The IL section's HIP stubs
  (`native_mmvq.cu:1911-1921`) and the route compile under ROCm.
- **CPU ctest** (`ctest -L glimmer` in `scratch/build-cpu`): 32/32 passed, incl. `glm_mmvq_route_test`
  (ran it directly: 526 checks, 0 failed). `glm_mmvq_device_test` is correctly absent from the CPU build and
  from the `glimmer` label (it is `glimmer-device`, built not run).
- **check_non_linux**: EXIT=0 (642 entry points defined in every backend). The skipped TUs (native_expert.cpp,
  generate.cpp, ...) are the Mac-SDK / llama.cpp-dependent ones this box lacks; none is a file this lane touched.
- **check_env_ban**: EXIT=0 - 3128 reads, all allowlisted; the new `SAGUARO_GLM_MMVQ` read is registered.
- **gen_env_switch_table / gen_kernel_registry / gen_region_map / gen_settings_doc / gen_tuning_table** `--check`:
  all EXIT=0 (so `serve/env_switches.py` matches the scan - it is a generated file and was changed correctly).
- **check_win_macros**: the tool is NOT in HEAD (added by 74747b48c, not an ancestor - confirmed). I retrieved the
  latest history version (620a668f7) and ran it: 224 offenders tree-wide, **none in any file this lane touched**
  (all pre-existing in `src/ik2/*`, `src/metal/*`, `src/kernels/sampler_parity.cpp`, `models/nemochonk/tests/*`,
  etc.). The report ran the older 74747b48c version (173 offenders) to the same conclusion. The tool's absence
  from HEAD is a pre-existing tree state, not this lane's defect.

GPU tests left to the manager (listed, not run here): `glm_mmvq_device_test` (label `glimmer-device`, returns 77
with no card) on a T4 and a P40; and the card A/B the report's section 6 specifies (decode tok/s at 1 and 2 chats
on 4x T4 / one 9070 XT / a free P40, KL vs the old kernel).

## Findings

### Blocking (FIX-FIRST)

None. Every plan item is done and committed; no test was weakened or flipped; no required step was skipped.

### Nits / observations (non-blocking)

1. **The OFF path issues one extra `cudaGetDevice()` per `gemv_q` (CUDA builds).** `src/kernels/cuda/glimmer_linear.cu:388`
   evaluates `device_cc()` (which calls `cudaGetDevice`, `:302-318`) as an argument to `route()` *before*
   `route()` short-circuits on the switch (`glm_mmvq.hpp:154`). With `SAGUARO_GLM_MMVQ=0` the result is still
   byte-identical - `route()` returns `kOldKernel` and the per-row kernel runs unchanged - but the call is not
   strictly the base's instruction sequence. Trivial (a cheap host-side query, no output change); guarding on
   `mmvq_switch()` before evaluating `device_cc()` would remove it. Noted against the brief's "feature OFF =
   byte-identical path" check; it does not change any result.

2. **The `gemv_q` routing glue is not exercised end-to-end by a test that runs here.** `glm_mmvq_route_test`
   pins the pure decision (`route`/`rows_for`/`mmvq_type_covered`); `glm_mmvq_device_test` pins the kernels
   bitwise on a card. The branch in `glimmer_linear.cu:385-408` (switch read, cc read, scratch alloc, interleave
   + `native_mmvq_il`, the null-stream `routed_stream`/`sync` handling) is thin glue over those two tested halves,
   and the plan scopes end-to-end device quality to the manager's card A/B - so this is within plan scope, not a
   gap to fix here. Flagged so the manager knows the glue's first live exercise is the A/B.

3. **`il_scratch()` (`glimmer_linear.cu:327-345`) uses unlocked per-device statics and leaks the old buffer on
   growth.** The leak is deliberate and documented (freeing a buffer a still-in-flight kernel may read is unsafe;
   the decode walk device-syncs each entry, and the sizes settle after a couple of growths). The unlocked
   `buf[dev]`/`have[dev]` statics match the tree's existing `device_cc` / QFN `il_cc` pattern and assume a
   serialized decode path per device. No action owed; noted for the record.

4. **On HIP (gfx1201) the route lands on `native_mmvq`'s HIP kernels, which this lane's device test does not
   validate for Glimmer.** `device_cc()` returns 0 under `__HIPCC__` (`glimmer_linear.cu:304`), so `rows_for`
   reads 0 and the route answers `kMmvq` (`native_mmvq.cu:1911-1921` stubs: `native_mmvq_il` declines to
   `native_mmvq`). `native_mmvq`'s HIP path is the established QFN family (the same call QFN's HIP build runs),
   but `glm_mmvq_device_test` on a HIP card only exercises the decline (every cell declines, so it compares
   `native_mmvq` against itself). The 9070 XT's routed-decode quality is therefore measured by the manager's card
   A/B (KL vs the old kernel), exactly as the report's section 6 states - within plan scope, flagged so the A/B is
   read as the HIP path's verification.

None of these blocks the merge. (1) is a one-line cleanup if the manager wants the OFF path literal; (2)-(4) are
records of what is verified where, consistent with the plan deferring card work to the manager.

## Plan conformance

| # | PLAN item (binding) | Status |
|---|---|---|
| 1 | Route decode GEMVs (1-4 rows; list which types fall back) through native_mmvq/IL | done (d9cf89ab7) - `glm_mmvq.hpp:62` window `kRouteMaxRows=4`; `:67-74` covered types {2,6,8,11,12,13,14,20,23,42}; fallbacks listed in report sec.3 (F32/F16, rows outside 1-4, non-int-fittable, non-block-aligned, switch off, unaccepted) |
| 1 | Per-arch row tables: sm_75, sm_61, gfx1201 | done (d9cf89ab7) - `glm_mmvq.hpp:87-116` `kIlRows_75` / `kIlRows_61` + `kIl1Rows_61` (transcribed verbatim from QFN, verified); gfx1201 has no IL row (IL kernels are CUDA-only) so it reads 0 -> `kMmvq`, the report's stated gfx1201 answer |
| 1 | Keep old kernel as fallback; one switch `SAGUARO_GLM_MMVQ=0`, registered in the env table | done (d9cf89ab7) - `glimmer_linear.cu:291-298` switch, `:389` fallback; registered `serve/env_switches.py:677` + `config/env_reads_allow.txt:2127` (gen_env_switch_table --check EXIT=0) |
| 2 | Parity: device vs CPU per the family's rule - a fake/CPU-backend test + a card test labelled glimmer-device, built not run | done (8d10417de) - `glm_mmvq_route_test.cpp` (CPU, `glimmer` label, 526 checks pass); `glm_mmvq_device_test.cpp` (label `glimmer-device`, `SKIP_RETURN_CODE 77`, `models/glimmer/CMakeLists.txt:219-226`, built not run) |
| 2 | State the expected bit relationship (exact or documented ulp bar) | done (8d10417de / a703a84ef) - report sec.4: IL is bitwise `native_mmvq` (exact); `native_mmvq` vs the CPU double-accumulating core is the q8_1 format's bar (0.1 rel q8_1 path, 1e-5 f32 goldens, 4.5e-2 real slice), not bitwise - stated in `glm_mmvq_device_test.cpp:9-20` and the report |
| 3 | CUDA sm_75 build + HIP syntax check + CPU ctest glimmer + check_non_linux/env_ban/gen_*/check_win_macros | done (a703a84ef) - all re-run by me this box, all green (see Verification above); check_win_macros run from history (not in HEAD), lane's files clean |
| 3 | REPORT with what the card A/B should measure (decode tok/s 1 and 2 chats, 4x T4 and one 9070 XT; KL vs old kernel) | done (a703a84ef) - report sec.6: arms `SAGUARO_GLM_MMVQ=0` vs unset; decode tok/s at 1 and 2 chats on 4x T4 (sm_75), one 9070 XT (gfx1201), a free P40 (sm_61); KL vs the old kernel as the quality gate; `glm_mmvq_device_test` on T4/P40 |

No item is outstanding and none was left for the coder to do later. The push step (the manager's) is satisfied by
the three commits on the local branch.

Rules checked: none touched - `plans/arch-next/SPEC-saguaro.md` is not in this tree and the plan cites no SPEC
rule; the family's bitwise-IL / q8_1-tolerance rules (`docs/MMVQ_IL_TABLE.md`, which the report is held to) were
checked against the code and the report, and the findings above are where they land.