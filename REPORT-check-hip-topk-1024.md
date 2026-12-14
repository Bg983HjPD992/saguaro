# REPORT-check-hip-topk-1024 — I7, the HIP top-k ncols > 1024 crash audit (ik_llama #3124, 391409655e4f)

Base: saguaro/q1-rel-139 (= v1.3.9), HEAD 29b4387f77. Static audit only, per the plan; no code changed, no GPU touched.

## 1. Verdict: DOES-NOT-APPLY

The upstream bug is in ik_llama.cpp's OWN ggml-cuda top-k op: their `k_topk_select` select kernel was disabled on HIP, and the path HIP fell back to crashed above 1024 columns (fixed by enabling `k_topk_select` on HIP, #3124). Our tree compiles no ggml-cuda top-k into any build, and every top-k kernel our HIP build DOES compile handles columns without a 1024 limit — the >1024 regime is not a boundary we approach, it is the regime the deep-context kernels were explicitly written for. No fix, no off-card test (nothing to fail-then-pass), no owed card test (the plan's mortar smoke is conditional on finding a limit; none found — an optional confirmation is listed in §6).

## 2. Evidence

### 2.1 The upstream bug's code does not exist here

- Zero hits for `k_topk_select` / `ggml_cuda_op_top_k` anywhere in the tree (grep over all `*.cu*`/`*.cpp`). The only `ggml_top_k` mention is a semantics comment: `engines/qfn/src/kernels/cuda/qsa.cu:6` ("the selection has to reproduce `ggml_top_k`") — bit-compatibility documentation, not a code dependency.
- The vendored ggml (`engines/qfn/third_party/ggml`, headers + VERSION.txt only) is built as **ggml-cpu only** for the native-expert CPU dot products (`engines/qfn/CMakeLists.txt:2143-2146`, `:2187-2198`); no ggml-cuda backend is compiled.
- The one upstream ggml-cuda source we do compile is the TQ MMQ overlay (`SAGUARO_MMQ_TQ_OVERLAY`, `engines/qfn/CMakeLists.txt:100`, CUDA/HIP-gated at `:2335`) — trellis MMQ GEMM instances only; `engines/qfn/cmake/strata_ggml_tq_overlay.cmake` contains zero top-k references.

### 2.2 Every top-k kernel in the HIP build is column-unbounded

The HIP build is `engines/qfn` via `engines/qfn/cmake/hip_backend.cmake` (all supported targets gfx10xx/gfx11xx/gfx12xx, wave32 only, `:5-15` — so every `0xffffffff`/width-32 shuffle and `warp = t >> 5` in these kernels is consistent). Per kernel:

- **block_topk_kernel** (`engines/qfn/src/kernels/cuda/qsa_select.cu:162`) — 256 threads (`TOPK_T`, `:37`); each thread owns a contiguous run `[b0, b1)` of the query's blocks split by `per = (nb + TOPK_T - 1) / TOPK_T` (`:179`), all loops strided. No column-count constant anywhere; shared memory is `hist[256]` + two `TOPK_T` scans, fixed and tiny.
- **block_topk_reg_kernel** (`:1148`) — the register kernel, dispatched ONLY within its reach (caller-checked, `:1165`). Its one architecture-sensitive constant is already HIP-adapted: `TK_PER_MAX = 66` on HIP vs 33 on CUDA (`:1108-1116`), with the comment stating the reason — a 1,024-thread block may use 192 VGPRs/lane on AMD, holding 66 blocks/thread (contexts to 270,336 cells, covering the 262,144 `--max-context`). Worst case if that budget were wrong is compiler spill (slower), not a crash.
- **block_topk_wide_kernel** (`:1266`) — the >register-reach kernel, grid-stride `for (b = t; b < nb; b += TK_T)` (`:1292`) and a second strided emit walk (`:1349`); unbounded by construction. Its header comment (`:1255-1262`) states it exists for "a query with more blocks than the register kernel holds" and that campaign3 made it compile on HIP too, replacing the old AMD fall-off to the ref radix at deep contexts.
- **Dispatch** `qsa_block_topk` (`:3145-3235`) — HIP excludes the cluster path (`:2617` `#if !defined(__HIPCC__)`), the split kernels (`:3161`) and the sample path (`:3222`). On HIP (`:3174`, `:3188-3197`): deep contexts past `fit = TK_T * (counted ? 66 : 33)` blocks go to the wide kernel (`:3220`, `:3227`); within reach the register kernel takes `TK_PER` or `TK_PER_MAX` (`:3229-3232`). Concretely for our long-context decode: 256K context = 65,536 blocks > `TK_T*TK_PER` = 33,792 → wide kernel; 1M context = 262,144 blocks → wide kernel. The >1024-columns-per-thread regime the plan worries about is exactly the wide kernel's designed input, on HIP included.
- **route_topk<256,8>** (`engines/qfn/src/kernels/cuda/native_router.cu:260`, launched `:434`) — ncols is a compile-time 256 (one warp per token, `V = NE/32 = 8` registers/lane); the 512×10 path is `router_top10.cu`'s fixed-shape kernels. Both are far below 1024 and shape-fixed; context length does not enter.
- **Sampler vocab top-k** (`engines/qfn/src/kernels/cuda/sampler.cu`) — the default split path cuts the 248,320-logit row into 4,096-logit blocks (`kSplitBlockSpan`, `:639-643`): 61 blocks ≤ `kSplitMaxBlocks` 64, and a wider vocabulary falls back cleanly. The fallback `sampler_one_block_kernel` (`:561`) is 1,024 threads over a strided walk of `n_vocab` — unbounded. No kernel ever holds more than 1,024 columns (one warp's register span, `:640`) and none assumes a row fits in 1024.
- **DFlash2 df2_topk** (`engines/qfn/src/kernels/cuda/dflash2.cu:970-989`) — 64 partial blocks (`kDf2TopBlocks`, `engines/qfn/include/strata/kernels/dflash2.hpp:21`) × ≤ 4,096 shared-memory chunk (`TK_CHUNK_MAX`, `:623`) = 262,144 max, with a THROW guard at `:971`/`:983` (clean error, not a crash) and a load-time check in `engines/qfn/src/core/dmtp.cpp:562`. Draft vocab is ~106K (chunk 1,661), far inside.
- **GLM DSA select_top_pools** (`src/kernels/cuda/dsa_topk.cuh:27`, the Maya engine's HIP build) — the column count `n_vis` (pools, grows with context) is strided (`:45`, `:68`); the 1024 constant bounds the WINNERS (`s_win[NT]`, `:32`), whose contract is `top <= 1024` and whose default is 512 (`idx_top_k/idx_kpool` = 2048/4, `include/maya/core/glm_model.hpp:78`/`:91`). Observation only, not I7: the loader validates `idx_kpool > 1` and divisibility (`src/core/glm_model.cu:593`) but not `top_pools <= 1024`; a hypothetical config above that would overflow the shared winners buffer. No shipped config approaches it; noted for the record, no action taken (out of this item's scope).
- **Flash-Next topk_512** (`engines/qfn/src/kernels/cuda/qsa.cu:328`, launched `:662`) — one 256-thread block, per-thread contiguous chunks over `n_kv` (`:334-337`); unbounded.

### 2.3 The anchors cited by the plan all check out

`qsa_select.cu:162` / `:1148` are `block_topk_kernel` / `block_topk_reg_kernel` (radix-threshold, ties to lowest index — both carry that rule and the "identical ids" comments); `native_router.cu:434` is the `route_topk<256, 8>` launch. The HIP build compiles the same kernels (the `__HIPCC__` branches inside `qsa_select.cu` are adaptations, not exclusions; only the cluster/split/sample CUDA-only paths are excluded, each with a working fallback above).

## 3. What changed

Nothing. No engine, source, test, serve, NOTICE.md or CHANGELOG file touched — the audit found no bug, and the plan's fix clause is conditional on finding one. The only files written are this report and the gitignored `scratch/` working files (the recovered `scratch/REPORT-up-forks-1213.md` from git history `0a22a7d0aa`, read-only reference; the sibling worktree path the plan named is off-limits under this run's brief, and the report's full content is in this repo's history, so nothing was lost).

## 4. Tests run

None. The plan names no test module (its Action line is "S static audit"; the off-card-test clause is conditional on a fix, and there is none), and this run's brief allows running only plan-named modules. Every claim above was verified by reading the cited file:line at HEAD instead. `tools/check_hip_compat.py` was not run (not plan-named); no kernel or launch-site change was made that it would police.

## 5. Files changed

None (this report aside).

## 6. Card tests owed

None owed — no limit found, so the plan's conditional "mortar smoke at 256K context if a limit is found" does not fire. Optional confirmation for the manager's §9 list (from the up-forks report's I7 row): a mortar (gfx1201) long-context decode smoke at 256K-1M `--kv-resident` would empirically confirm the static verdict — shape: greedy long-prompt decode past 33,792 blocks (the reg→wide dispatch line) and past 67,584 (the counted reach), bar: no crash, ids equal to a CUDA-host run at the same context (the kernels are bit-identical by the tree's own parity comments, `qsa_select.cu:1105-1107`/`:1255-1263`; `qsa_topk_active_parity` is the existing test if the manager wants it run on the card).

## 7. Open questions

1. Whether the manager wants the optional mortar smoke anyway (the static verdict is firm; the smoke would only convert "no limit by construction" into "no limit observed").
2. The GLM observation in §2.2 (no load-time `top_pools <= 1024` validation in `glm_model.cu:593`): pre-existing, out of I7's scope, default config is 512 — flagged for whoever owns the GLM loader, not actioned here.