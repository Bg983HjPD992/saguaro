# REVIEW-RESULT - nc-speed-mmvq (NemoChonk GEMVs on per-arch row tables)

VERDICT: MERGE-WITH-NITS

Diff reviewed: `git diff b1de39fc1343775008c0fddb4dd4ee47e7cb216b..HEAD` (6 commits: 50cd5b905, 356ff9ce4,
50d32fe0b, d0906c37d, 6850f6b78, b85e46c12, plus the report commit 5a32a792b). Against PLAN-nc-speed-mmvq.md and
REPORT-nc-speed-mmvq.md.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree; the change touches no
rule this review could cite)

## What was re-run first-hand (CPU + build only, no GPU work)

- **CUDA build** (scratch/build-cuda, nvcc 13.1, `-DCMAKE_CUDA_ARCHITECTURES=75`, `MAYA_BUILD_TESTS=ON`,
  `MAYA_NATIVE_EXPERTS=OFF`): `nemochonk_mm_il_table_test`, `nemochonk_mm_gemv_parity_device_test`,
  `nemochonk_kernels`, `nemochonk_moe`, `nemochonk_model` all up to date at HEAD, rc 0, no warnings; the device
  test binary postdates every source change.
- **HIP syntax check**: `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` rc 0 - "models/ 34 of 34 ... HIP compiles clean for
  gfx1201" (scratch/hip-check-review.log).
- **`nemochonk_mm_il_table_test`** (CPU build): rc 0 - default 51, off 39, envrow 7, envbad 3 checks, matching the
  report exactly.
- **Env gates**: `tools/check_env_ban.py` rc 0 (3138 reads, all in the allowlist); `tools/gen_env_switch_table.py
  --check` rc 0.
- **Full-tree CUDA build's one failure proven pre-existing**: `maya_engine`'s `src/core/glm_model.cu` ->
  `glm_fast_state.hpp:15` includes `ggml.h`, which this worktree's `third_party/ggml` does not vendor (it carries
  `ggml-common.h` only); the file's last change 0bcf1d9a3 (2026-12-10) predates the branch and the branch does not
  touch it or `third_party/`. The report's claim stands.
- The sm_61 (P40) build is not compilable here (CUDA 13 dropped sm_6x) - owed to the manager's CUDA 12.x host, as
  the report says.

## Correctness review

- **Feature OFF is unchanged**: `NEMOCHONK_MMVQ_IL=0` -> `gemv_rows` returns 0 (mm_il_table.hpp:191) -> both
  launchers fall to the old choices: mm.cu:457/532's `rows == 1 ? 1 : rows <= 4 ? 4 : kGvRows` is the old
  per-row-count choice verbatim, and moe_gpu.cu's `launch_gemv` skips both new branches to `launch_stage` + the old
  R-by-T dispatch (:1196-1201). Same kernels, same grids, same bits.
- **Feature ON defaults move no bits**: the shipped cells equal the old dispatch's choice on every published shape
  (the off-card test pins it, mm_il_table_test.cpp:112-120; the dense 1/4/8 cells are the old choice, and the
  MXFP4 up 4096-out/4 and down 768-out/2 cells agree with `launch_stage`'s in-keyed rule on the published shapes -
  verified against moe_gpu.cu:1148-1152). The one geometry that does change at the default (moe's dense Q8_0 at
  T=2, old R=2 -> table R=4) is bit-identical by the kernel's `if (r >= rows) break` (mm.cu:269, moe_gpu.cu:1042)
  - the family's "only speed" rule (docs/MMVQ_IL_TABLE.md:6-8, verified present).
- **The piece-3 fix is real and pinned**: an expert-mode call (mode != 0) with a Q8_0 cell of 4/8 declines to the
  old dispatch (moe_gpu.cu:1184's `(a.mode == 0 || r == 1)` gate), where `gemv_kernel`'s R > 1 would read
  activation rows past the item's (:1043-1047) and write slots past it (:1061-1065) - the citations were
  re-checked against HEAD and are correct. The device test drives exactly this (mm_gemv_parity_device_test.cpp:258-259).
- **The MXFP4 rows kernel predates the branch** (base b1de39fc's moe_gpu.cu:1042 `gemv_mx_rows_kernel`) - the plan's
  "add an MXFP4 IL variant if the family lacks one" is satisfied by the family already carrying it; the table now
  names its RPW per card. Its alignment gate (moe_gpu.cu:1178) matches `launch_stage`'s (:1148-1150), and the
  unaligned fall-through lands on the old dispatch bit for bit.
- **`rows_valid`'s Q8_0 cover guard** (mm_il_table.hpp:177-182) matches the kernel's row drop; a tune or cell that
  does not cover the rows falls to the old dispatch (pinned, mm_il_table_test.cpp:124-148, and the device test's
  "a tune that does not cover the rows must fall back bit for bit", mm_gemv_parity_device_test.cpp:143-145).
- **QFN citation shape**: the port mirrors QFN call for call (`GvRows`/`IlRows`, `kGvArch`/`kIlArch`, the env-rows
  parser, the tune hook, the decline-to-0 shape); the cited QFN lines were spot-checked at HEAD
  (mmvq_il_table.hpp:33, :74-79, :196-205, :206-236, :239-274, :281-297; native_mmvq.cu:3447-3567) and are correct.
- **Locks / threads / stdout**: `env_rows()` and `il_on()` are function-local statics (thread-safe init); `il_cc()`'s
  unlocked per-ordinal cache is a benign race (idempotent query), documented and as QFN's is; `tune_slot` is a plain
  static as QFN's `g_tune_rows` is (tests/benches drive it single-threaded). No nested lock acquisition anywhere.
  The tests print within one process; the fork/exec scenarios re-exec the same binary (no interleaving).
- **Generated file**: `serve/qfn_engine.py` is not in the diff - untouched, as required.
- **No paths outside the repo, no secrets**: the new code reads only env vars; the tests use `/proc/self/exe`
  (their own binary) and synthetic LCG data - no fixtures, no files.
- **No test weakened**: the diff only adds the two new tests; no existing test changed.
- **Step/launch structure untouched** (the plan's note): the diffs change only the geometry a launch picks; the
  grids, blocks and kernel bodies are as they were.

## Findings (nits only - nothing blocks)

1. **NIT - `il_cc()` re-queries `cudaGetDeviceProperties` on every launch for a non-gfx1201 HIP card, even with the
   switch off** (mm.cu:46-66, moe_gpu.cu:940-960). On HIP the key is cached only when it is 1201; any other AMD
   card leaves `cc[dev] == 0`, so the `if (cc[dev] == 0)` gate never latches and every GEMV launch pays the
   properties query - and `il_cc()` is evaluated as an argument before `gemv_rows`'s `il_on()` gate, so this also
   happens with `NEMOCHONK_MMVQ_IL=0`. All three family cards are keyed (75 / 61 / 1201), so the impact is confined
   to non-target HIP cards, and QFN's `il_cc` uses the lighter `cudaDeviceGetAttribute` pair (native_mmvq.cu:3457-3461).
   Suggested (manager's call, not required by the plan): latch a "queried, not gfx1201" value (-1) instead of 0.
2. **NIT - `NEMOCHONK_GV_STAGE`'s meaning is narrowed on keyed cards** (moe_gpu.cu:1139-1141): with the table on by
   default (the shipped state), `NEMOCHONK_GV_STAGE=0` no longer forces the per-row kernel for MXFP4 experts - a
   table cell wins. Documented in REPORT section 2, and nothing in-tree sets the var (grep finds only the env read),
   but an external bench that A/Bs with `NEMOCHONK_GV_STAGE=0` would silently take the rows kernel; the correct arm
   is now `NEMOCHONK_MMVQ_IL=0` (the report says so). Worth one line in the manager's bench notes.
3. **NIT - `il_cc()` is duplicated verbatim in two TUs** (mm.cu:46, moe_gpu.cu:940). Both are in anonymous
   namespaces, so no ODR problem, and `mm_il_table.hpp` staying pure (no CUDA) is why the key query lives in the
   .cu files - but ~25 identical lines could ride a shared `mm_il_table_key.hpp`-style header if a third caller ever
   appears.
4. **NIT - comment line citations drifted past the change**: mm_il_table.hpp:45 and :176 and mm_il_table_test.cpp:142
   cite "mm.cu:237" for the kernel's row-drop guard, which is mm.cu:269 at HEAD (the comment predates the +30 lines
   above it); the report's "311 lines" / "198 lines" for the device test / table header are 299 / 197 at HEAD.
   Comment and report text only.

## Plan conformance

| # | PLAN item | Status |
|---|---|---|
| 1 | Port QFN's call shape + per-arch row tables (sm_75, sm_61, gfx1201), name the QFN file:line | done (50cd5b905; citations re-checked at HEAD) |
| 2 | Cover Q8_0 dense (mm / mm_q8_multi) | done (356ff9ce4) |
| 3 | Cover MXFP4 experts; add an MXFP4 IL variant if the family lacks one | done (the family already carries `gemv_mx_rows_kernel` at base; the table names its RPW per card: 50d32fe0b, expert-mode decline fix d0906c37d, comment fix b85e46c12) |
| 4 | One switch to force the old kernels (env table) | done (`NEMOCHONK_MMVQ_IL`, mm_il_table.hpp:153-159; pinned by the off scenario, mm_il_table_test.cpp:151-168) |
| 5 | Parity tests (fake backend + a nemochonk-device test built, not run) | done (off-card `nemochonk_mm_il_table_test` - the fake's / cardless 0 declines included, green in 4 scenarios; `nemochonk_mm_gemv_parity_device_test` built under CUDA 13.1, label nemochonk-device, never run here) |
| 6 | Do NOT touch the step/launch structure (nc-speed-graphs' job) | done (only the geometry a launch picks changed; grids / blocks / kernel bodies as they were) |
| 7 | Checks as usual; REPORT | done (REPORT-nc-speed-mmvq.md tracked in 5a32a792b; every check re-run first-hand by this review: CPU build + test rc 0, CUDA build rc 0, HIP check rc 0, env gates rc 0, the full-tree build's one failure proven pre-existing) |

No item missing or deferred; no test changed from "answered" to "refused/fails"; no weakened assertion. Pushing is
the manager's job - the branch `saguaro/q1-nc-speed-mmvq` carries all commits locally.

## GPU work owed to the manager (listed, not run here)

1. `nemochonk_mm_gemv_parity_device_test` on each card (T4, 9070 XT; P40 via the CUDA 12.x host), twice: default
   and with `NEMOCHONK_MMVQ_IL=0` - the switch's on-card arm.
2. The family's usual card set: `nemochonk_ep_merge_device_test`, `nemochonk_dsa_topk_launch_test`, and the
   nemochonk-labelled suite under a GPU build.
3. The per-card table sweeps (9070 XT first, then the P40) by QFN's retune procedure (docs/MMVQ_IL_TABLE.md:54-59),
   with `NEMOCHONK_MMVQ_IL_ROWS` for the off-card retune.
4. The +5-10 % decode A/B (the plan's header): default vs `NEMOCHONK_MMVQ_IL=0` against the 210 / 130 GB/s
   baselines (ref/NEXT-nc-speed.md).
5. The sm_61 (P40) CUDA build on the manager's CUDA 12.x host (CUDA 13 dropped sm_6x, docs/SETUP.md).