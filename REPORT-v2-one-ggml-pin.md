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

## 2. The diff 3cf03257f..59b716523 - what moved under the engines

Both trees were fetched with `git fetch --depth 1` from github.com into `scratch/lc3c` and `scratch/lc59` (the plan's
read-only checkout `/data/llm/llama.cpp-qwen4` is outside this run's permitted area; the commit URLs are the ones
`setup.py:30` itself uses). HEADs verified: `3cf03257f...` (Sun Sep 20 16:08:11 2026 +0800 - matches VERSION.txt to
the second) and `59b716523f1ba73be12a9f0f51eb4c072b7fa523` (Thu Dec 3 13:43:35 2026 -0800). ggml goes 0.24.0 -> 1.1.1.

### 2.1 Public API (ggml.h: 401 code-diff lines; ggml-cpu.h / ggml-cuda.h / ggml-cpp.h byte-identical)

- **Removed** (deprecated in 3cf, gone in 59b): `ggml_type_sizef`, `ggml_add1`(+inplace), `ggml_mul_mat_set_prec`,
  `ggml_flash_attn_ext_set_prec`, `ggml_rope_custom`(+inplace), `ggml_upscale_ext`, `ggml_diag_mask_inf/zero`
  (+inplace), `ggml_flash_attn_ext_add_sinks`. Our only user: `src/metal/glm_metal_dflash.cpp:307`
  (`ggml_flash_attn_ext_set_prec`) -> becomes `ggml_prec_set_acc(a, GGML_PREC_F32)` (exists at 59b ggml.h:1282).
  Everything else: grep-clean (the tree-wide grep for the removed names hits only that line and comments).
- **Deprecated but kept**: `ggml_gated_delta_net` (59b ggml.h:2502-2511, "use ggml_gated_delta_net_ext instead") -
  `src/metal/glm_metal.cpp:202` keeps compiling with a warning.
- **Added**: `GGML_TYPE_F8_E4M3` (type count 43 -> 44), `GGML_FTYPE_MOSTLY_F8_E4M3 = 29`, ops `GGML_OP_TOP_K_MASK`,
  `GGML_OP_SLEEP`, `GGML_OP_SIGMOID_BACK`, `ggml_prec_get_acc/src`, `ggml_prec_set_src`, `ggml_mul_mat_ext`,
  `ggml_mul_mat_id_ext` (MUL_MAT gains src[2+i] scale slots - ggml-impl.h `ggml_get_src_scale`), `ggml_rope_set_truncate`
  (`ggml_rope_yarn_corr_dims` gains a `truncate` param - llama.cpp-internal; our only mention is a comment in
  `engines/qfn/include/strata/kernels/rope_scaling.hpp:94`), `ggml_sigmoid_back`, `ggml_flash_attn_ext_rows`
  (per-slice K/V rows - the QSA/sparse-attention op), `ggml_needs_scale`, `ggml_glu_op` enum + `ggml_glu_op_name`
  (REGLU/GEGLU/SWIGLU/SWIGLU_OAI/GEGLU_ERF/GEGLU_QUICK/SWIGLU_CLAMP), `ggml-hrx.h` (new header; GGML_HRX is OFF and
  the only includer guards it - ggml-backend-reg.cpp:41-43), `ggml_tensor_t`.
- **Struct layouts**: no diff hunk touches the `struct ggml_tensor` definition; `ggml_cuda_mmq_config` is unchanged in
  shape (`occupancy` existed in 3cf too). The CUDA-internal `mmq_args` is restructured - 2.4 below.
- **gguf.h**: one comment line added ("Keys and tensor names must not contain null bytes...") - no API change.
- **ggml-alloc.h**: 8 diff lines. **ggml-backend.h**: 82 - removes the `ggml_backend_buft_*` vtable helpers,
  `ggml_backend_tensor_copy`, one `GGML_BACKEND_SPLIT_AXIS` value; every API `src/metal` uses is intact
  (`ggml_backend_sched_*`, `ggml_backend_dev_buffer_from_host_ptr` verified present at 59b ggml-backend.h:197,368,375,389).

### 2.2 GGUF reader (gguf.cpp: 189 diff lines) - hardening only

NUL bytes in keys/tensor names are now rejected, duplicate KV keys / tensor names are caught with an `unordered_set`
(faster and stricter than the old linear scan), the `read(enum)` helpers were inlined to int32 reads. No behaviour
change for valid files; no API change. Users: the GLM Metal loader (`src/metal/glm_metal_load.cpp`) and the qfn vision
tools - the only C-API consumers; our Python tools are independent.

### 2.3 ggml.c (84 hunks) and ggml-cpu - the number-moving parts

- ggml.c: deprecated ops removed (ADD1/DIAG_MASK_*/type_sizef), Windows/Apple timer rework, new op implementations,
  DEPRECATED type_name entries. The CUDA/HIP engines run no ggml graphs; only the Metal engines do.
- **ggml-cpu - what could change numbers (the plan's question):**
  - **New `tiled/` K-quant matmul** (tiled.cpp/tiled-kernel.cpp, added to the ggml-cpu sources): a tiled MUL_MAT /
    MUL_MAT_ID path, `GGML_CPU_TILED_MM` **on by default** (tiled.cpp:572-581; env kill-switch), eligibility-gated
    (type gate + batch floor) with fall-through to the stock path. Accumulation order may differ from the stock
    vec_dot path -> CPU matmul results may shift slightly. `GGML_CPU_TILED_MM=0` restores the old path.
  - **softplus rounding** (ggml-impl.h): `logf(1 + expf(x))` -> `log1pf(expf(x))` - the one rounding change in the
    core header (more accurate for small x).
  - ops.cpp: 116 hunks (new ops, F8_E4M3, K-quant touches); quants.c: 3; vec.cpp: 10; repack.cpp, simd-mappings.h
    (F8_E4M3 tables, RISC-V `__riscv_v` fix, AVX2/F16C codegen note, NEON fp16-conversion move); ggml-cpu.c: ~8 small
    hunks (threading/timers); `iqp.cpp`/`iqp.h` removed (an internal helper only ggml-cpu.c referenced); amx/hbm/
    spacemit/kleidiai/llamafile changed (non-x86 / AMX paths we do not build).
  - The engines' own CPU expert kernels (engines/qfn/src/kernels/cpu/*, src/kernels/cpu) are provenance-commented
    ports that compile independently of the pin; ggml-cpu is linked for the oracle/parity paths and CPU lanes.
- Net for the manager's matrix: CPU-path numbers may move (tiled matmul default-on + softplus + ops churn) - identity
  where exact, KL vs the old pin otherwise, with `GGML_CPU_TILED_MM=0` as the pin-the-old-path switch.

### 2.4 ggml-cuda (186 files differ; mmq.cuh alone: 1417 diff lines) - the deep part

- **`mmq_args` restructured** (59b mmq.cuh:1464-1473): `expert_bounds` gone -> `tile_spec` (per-tile
  `{expert, col_low, col_high}`, 16 B, mmid.cuh:3-10); `ncols_max`/`ncols_opt` gone -> `ntj` + `J_best` (host-chosen);
  new `fusion` (`ggml_cuda_mm_fusion_args_device`, common.cuh:1556-1566: gate/glu_op/glu_limit/x_scale/gate_scale -
  upstream merged the fused gate/up+GLU idea our `mmq-fused-swiglu.patch` implemented).
- **`mul_mat_q_case` gains a `prec_src1` template parameter with no default** (mmq.cuh:1676-1685; Q8 and Q4 instance
  macros :1687-1692); `launch_mul_mat_q`, `mul_mat_q_switch_J` (now switches on `args.J_best`), `switch_fusion`,
  `process_tile`, the load_tiles/vec_dot/write_back typedefs all gain `prec_src1` (+`has_fusion`/`force_tiling`).
  The kernel's MoE branch reads `tile_spec[jt]` per tile (zt from the spec), `ids_dst[col_low + j]` at absolute
  positions, `offset_y += col_low * block-size` (mmq.cuh:1099-1145) - a strict generalisation of the old
  per-expert `expert_bounds[zt]` geometry (3c mmq.cuh:1013-1040): the engine's per-expert spans become dense J-wide
  tiles `{e, bounds[e]+k*J, min(bounds[e]+(k+1)*J, bounds[e+1])}`, `ntj` = their count, `J_best` by the old
  switch_J rule (identical to 59b's `ggml_cuda_mmq_get_J_best`, mmq.cu:141-167: minimise ceil(ncols_opt/J) over
  J = 8..128 step 8 with config-exists + shared-mem fit; the engine passes ncols_opt = max_rows as before), and
  `nchannels_y`: p.n -> 1 (upstream's MoE convention, mmq.cu:392-394 - zt comes from tile_spec and the z grid is 1;
  keeping p.n would launch n redundant z-slices).
- **`quantize_mmq_q8_1_cuda` / `quantize_scatter_mmq_q8_1_cuda`**: `x` -> `const void*` and a new `type_src1`
  parameter (quantize.cuh:21-24, 102-106) - the engine's quantize() calls gain `(x, GGML_TYPE_F32, ...)`.
- **New**: mmid.cu/mmid.cuh (the ids -> tile_spec helper the engine does not need - it builds from its own bounds),
  the fusion machinery, `ggml_cuda_mmq_fusion_supported` (mmq.cuh:439), F8_E4M3 FA quants (only matters if the
  ggml-cuda backend is built - it is not: GGML_CUDA OFF, CMakeLists.txt:1993), template-instance renames for the
  fattn families (the `mmq-instance-*.cu` names the engines compile are unchanged - all 16 of our types still there),
  `turing_mma_available` (common.cuh:392, same name).
- **Stream-k**: the block-count formula was reworked (`multi_block_cu`: GCN/CDNA now `nsm * occupancy`, NVIDIA keeps
  `min(nsm, nwork)` / `ntiles_dst` on a perfect fit - mmq.cuh:1537-1575); the fixup allocation shape is unchanged
  (`block_nums_stream_k.x * J * I`). The engine's `kMmqSlab` bound (src/core/glm_prefill.cu:1755-1762) holds on
  NVIDIA (the perfect-fit case allocates nothing, as the comment argues); on AMD GCN/CDNA the fixup buffer can now be
  `occupancy`x the old `nsm` bound -> the slab can overflow -> the pool's overflow path fails the request loudly
  (src/prefill/ggml_cuda_host.cu:154-158), not silently. A HIP risk item for the manager's AMD rows.
- **`mmq-fused-swiglu.patch`: does not apply** (verified: `git apply --ignore-whitespace` over a copy of 59b's
  ggml-cuda fails at mmq-load-tiles.cuh:4 and mmq.cuh:10 - upstream restructured the very text the patch edits, and
  upstream's own fusion supersedes it). The CMake gate degrades gracefully (CMakeLists.txt:2148-2166: WARNING + build
  unpatched + `MAYA_MMQ_GLU` undefined -> `glu_supported()` false -> the prompt path keeps the separate SwiGLU
  kernel; tests/glm_mmq_glu_test.cu self-skips where glu_supported is false). **Decision: retire the patch and the
  copy/patch mechanism** (otherwise every build warns forever); the fused path becomes a named follow-up - re-point
  `run_glu` at upstream's fusion args or re-make the patch against 59b's mmq.cuh, with the bit-for-bit
  glm_mmq_glu_test as the gate. Note it is not a drop-in: upstream's `SWIGLU_CLAMP` clamps only `up`
  (unary.cuh:118-123) where our patch clamped the gate too (patch:776-780), and our patch used IEEE ops + libdevice
  expf under `-use_fast_math` (patch:773-786).
- **SAGUARO_MMQ_TAB fingerprint**: the mirrored region's SHA-256 changed (`36e4dc71...` -> `1d00d9d3...`, length
  27745 -> 33983 - the region was re-measured from both trees' mmq.cuh between the same two anchors the gate uses) ->
  the gate (engines/qfn/CMakeLists.txt:2112-2128) turns the pointer-table MMQ off with a STATUS message. `strata_kq_tab`
  and the per-type mirror TUs live inside the tab-on branch (engines/qfn/CMakeLists.txt:2192-2213) -> the stale
  692-line mirror (moe_mmq_tab.cuh, whose static_asserts :58-66 pin the old signatures) is not compiled and cannot
  break the build. Re-mirroring the pointer-table scheduler onto the new tile_spec/prec_src1 world = follow-up
  (GPU-verified; the DSO's ABI check - `sizeof(mmq_args)` through strata_kq_abi, mmq_kq_lib.cu:33 - stays consistent
  because both sides compile from the same mmq.cuh).
- **Trellis tq overlay**: the overlay's own signature guard fires on the new mmq.cuh (strata_ggml_tq_overlay.cmake:102
  - "the MMQ helper signatures of this ggml-cuda are not the ones the overlay knows (ggml_cuda_mmq_get_nthreads)";
  the signature gained `prec_src1`) -> `SAGUARO_TQ_OVERLAY_OK=OFF` + message -> no `SAGUARO_MMQ_TQ` -> TQ2_T/TQK6/TQK7
  unsupported -> trellis prompts read through the FP16 path "as before" (the overlay's documented degradation,
  strata_ggml_tq_overlay.cmake:12). The partial overlay writes on failure are harmless (strata_mmq takes the overlay
  include path only when OK, engines/qfn/CMakeLists.txt:2082-2088). The `third_party/ggml-tq` kernels
  (engines/qfn/third_party/ggml-tq/tq.cuh, tq-mmq-tiles.cuh) are written against the old load_tiles/vec_dot/
  write_back signatures -> re-anchoring + a kernel port = follow-up.
- **Engine call sites that must move for a green build** (all mechanical except the tile_spec build, specified above):
  `src/prefill/moe_mmq.cu` (dispatch :136-158 +16 cases, `Context::run` args :162-172, `run_glu` :188-210 goes
  dormant, quantize :120-125), `engines/qfn/src/prefill/moe_mmq.cu` (dispatch :585-627, args :555-563,
  `fits`/`overread_bytes`/`whole_tiles` get_config 5-arg :443/:658/:675-677, quantize/quantize_scatter :517-546),
  `mmq_kq_lib.cu` (dispatch :53-56; the tab-side `mmq_kq_tab_lib.cu` compiles only under the tab gate),
  `mmq_nvfp4_w4a8.cu` / `mmq_nvfp4_w4a4.cu` (renamed macros + the prec argument - w4a4 is `GGML_PREC_Q4`, w4a8
  `GGML_PREC_Q8`; both compile unconditionally, engines/qfn/CMakeLists.txt:2096), `tools/vision/lean.cmake:80-99`
  (the generated instance declaration/definition gains the prec argument). `src/core/glm_prefill.cu` talks to MMQ only
  through `maya/prefill/moe_mmq.hpp` (glu_supported :3471, run_glu :3557) - no change beyond the dormant stubs.

### 2.5 ggml-metal (54 files differ) and the Mac engines

Not vendored; the GLM Metal build uses the checkout's ggml-metal. **Both our patches fail against 59b** (verified on
a full ggml tree copy: metal-sparse-mla fails at include/ggml.h:585, src/ggml-backend-meta.cpp:1037,
src/ggml-cpu/ggml-cpu.cpp:440; the allocator patch likewise). On a Mac: WARNING + build as-is + `_maya_mla OFF`
(cmake/metal_backend.cmake:84-90) - the FATAL_ERROR allocator path (:76-83) is only reached when sparse-mla applied,
so it is unreachable here. GLM Metal therefore loses `ggml_sparse_mla` (DSA keeps gather + mul_mm) and the allocator
free-blocks fix (the ~92K-token fragmentation abort returns) until the patches are re-made against 59b - a Mac-verified
follow-up. The qwen4 branch's own patches (0001-metal-fa-sparse-gqa, 0002-metal-lightning-indexer-few-heads) say
"made for llama.cpp 59b716523" in their commit messages -> they apply to that branch's 59b download unchanged.

### 2.6 The Mac Qwen4 engine: libllama from the vendored tree - not possible; what is missing

The vendored subset holds neither llama.cpp's `src/` (libllama: `llama.h`, the models, vocab, graph - ~100 files) nor
`ggml/src/ggml-metal/**` (Obj-C++/.metal - the folder's first non-C/C++ content, v1 report open question 2), and
`saguaro-qwen4-metal` links `llama` and builds ggml with `GGML_METAL=ON` (src/metal/qwen4/CMakeLists.txt:13-19 on
qwen4-next). To build it from the vendored tree would need: (1) the Files: list extended to llama.cpp's src/** +
include/llama*.h + a top-level CMake (or a second subproject), (2) ggml-metal including its .metal shaders, (3) Mac
build wiring - and the GLM Metal engine needs a checkout for ggml-metal anyway (cmake/metal_backend.cmake:15), so
"no second download" means rewiring both Mac engines. **Disposition:** the engine stays on the qwen4 branch's own
59b716523 download; after this bump the shared pin IS 59b716523 = `QWEN4_METAL_LLAMA`, so there is one pin and one
commit - the qwen4 branch's follow-up (there) is to drop its constant and use `setup.get_llama_cpp()`.

### 2.7 Vendoring-list coverage and the setup.py consumers

The new tree's compiled set is covered by the existing VERSION.txt patterns: `ggml/src/ggml-cpu/tiled/**` is inside
`ggml/src/ggml-cpu/**`, `mmid.cu`/`mmid.cuh` and every new CUDA file inside `ggml/src/ggml-cuda/**`, the iqp removal
leaves no dead pattern (`ggml-cpu/**` still matches), `ggml-hrx/` is not compiled (GGML_HRX OFF, guarded include), and
the top-level `ggml/src` file set is unchanged (18 files; ggml-hrx is a directory). The `ggml/CMakeLists.txt` +
`ggml/src/CMakeLists.txt` diffs are options, the OpenMP fetch version/SHA (GGML_OPENMP is OFF in our builds), s390x/
FreeBSD POSIX and an icx fp-model fix - nothing our configure sets. `GGML_CUDA_CCCL_VERSION` defaults empty (the
toolkit's CCCL, no fetch). Bumping `setup.py:29` to 59b716523 moves the gguf-py / mtmd / Metal-checkout downloads to
the same commit - one pin everywhere; the zip URL form is unchanged (setup.py:30).

## 3. What changed - the re-vendor and the build fixes (commit c1bfbf0c9, 235 files)

**The folder.** `tools/vendor_ggml.py scratch/lc59` (the git-fetched 59b tree, HEAD verified) re-copied VERSION.txt's
list: 421 files, the folder now 463, `--check` green, `tools/test_vendor_ggml.py` 10 OK (folder vs list vs
`setup.py:29`'s pin - all 59b716523). No new list pattern was needed: `ggml-cpu/tiled/**` sits inside
`ggml/src/ggml-cpu/**`, `mmid.cu/.cuh`, `fusion.cu`, `fp8.cu`, `batch-copy.*`, `conv3d.*` inside
`ggml/src/ggml-cuda/**`, `ggml-hrx/` is not compiled (GGML_HRX OFF, its one includer guarded), and the iqp removal
left no dead pattern. `ggml/src/ggml-common.h` is byte-identical across the pins - the engines' quant structs did not
move. The fork's `ggml-common-tq.h` did not move (the tool never touches it). `mmq-fused-swiglu.patch` is deleted
(the two ggml-metal patches stay; `*.patch` still matches them).

**The pin texts.** `setup.py:29` (the gguf-py / mtmd / Metal-checkout download - now the very commit the Mac Qwen4
engine uses: one pin, not two), `cmake/metal_backend.cmake:35`'s message, `tools/qfn/build.sh:11`'s comment.

**The MMQ re-port (the semantic part, §2.4's contract).** Both engines' `Context::run` fill `mmq_args` by field:
`expert_bounds` became a per-tile `tile_spec` built by a small kernel (`build_tile_spec_kernel`) from the device
bounds - expert e's span becomes dense J-wide tiles `{e, col_low, col_high}` at absolute positions, which lands the
new kernel's `ids_dst[col_low + j]` / `offset_y += col_low*bs` reads exactly where the old kernel's
`ids_dst[col_low + jt*J + j]` / `(col_low + jt*J)*bs` were; `ntj` is the host-computable bound
`ceil(total_rows/J) + n` with zeroed padding tiles the kernel skips (`col_low == col_high`); `J_best` by the old
`switch_J`'s exact rule (minimise `ceil(max_rows/J)` over config-exists + shared-mem fit - identical to 59b's
static `ggml_cuda_mmq_get_J_best`, so the same J comes out for the same problem); `nchannels_y = 1` as upstream's
own MoE fill has it (zt comes from the spec, the z grid is one slice). `mul_mat_q_case` calls carry
`GGML_PREC_Q8` (maya's 16 dispatches, qfn's 16 + the KQ DSO's 4; the w4a4 unit's `<NVFP4, GGML_PREC_Q4>` +
`DECL_MMQ_CASE_W4A4`), the quantizers carry `GGML_TYPE_F32`, and the w4a4 TU renames 59b's new
`quantize_mmq_few_*` family (a multiple definition at the link otherwise).

**The host shims** (`src/prefill/ggml_cuda_host.cu`, `engines/qfn/src/prefill/ggml_cuda_host.cu`) grew what 59b
moved out of line: the context constructor (upstream's body, ggml-cuda.cu:870-874, with graph.cuh's stream
context), `new_pool_for_device`'s new ctx parameter, `ggml_cuda_kernel_can_use_pdl` (ggml-cuda.cu:924-987 verbatim -
PDL is CUDA-only by construction and false on sm_75/61 anyway), and the device_info's new `type` field.

**The retired fused path.** `mmq-fused-swiglu.patch` + its whole CMake copy/patch mechanism are gone; `maya_mmq`
compiles straight from the vendored (or `-DMAYA_GGML_DIR`) ggml-cuda. `run_glu`/`glu_supported` stay as dormant
`#if defined(MAYA_MMQ_GLU)` stubs (the define is never set; the comment in moe_mmq.cu records why and what the
follow-up must mind), `glm_mmq_glu_test` self-skips where `glu_supported` is false, and the prompt path keeps the
separate SwiGLU kernel. The qfn ExternalProject now builds `--target strata` alone (the DSOs ride in as
`strata_mmq`'s dependencies), so the fingerprint gate turning the pointer table off no longer fails the build on a
target that does not exist; `tools/qfn/build.sh`'s default follows. The trellis overlay turns itself off by its own
signature guard (`ggml_cuda_mmq_get_nthreads` gained `prec_src1`) - trellis prompts read through the FP16 path, as
the overlay documents. The stale 692-line mirror got a STALE header note.

**The Metal windows.** `src/metal/glm_metal_dflash.cpp:307`: the removed `ggml_flash_attn_ext_set_prec` became
`ggml_prec_set_acc`. `ggml_gated_delta_net` stays deprecated-but-called (the `_ext` is not a drop-in - 12 args with
replay semantics - and `MAYA_WERROR` is OFF by default, so the warning cannot break the Mac build). The two
ggml-metal patches no longer apply to 59b (verified on a full tree copy): a Mac builds as-is with the WARNING path
(`_maya_mla OFF`; the FATAL allocator path is unreachable), so GLM Metal loses `ggml_sparse_mla` and the
allocator free-blocks fix until they are re-made. The qfn Metal window needed no change (GGML_METAL OFF, its own
metal-cpp kernels, the vendored ggml default, `gen_tq_lut.py --check` green).

**`tools/vision/lean.cmake`**: the generated stub's template and instance lines carry the prec parameter.
**`include/maya/hip_compat/cuda_runtime.h`**: `cudaFuncAttributes`/`cudaFuncGetAttributes` mapped (the PDL shim's
names; dead under HIP, mapped per the tool's rule). **Words**: CHANGELOG's 1.2.9 draft (the vendoring line's pin +
a new bullet), `docs/SETTINGS.md`'s `SAGUARO_GLM_MMQ_GLU` row retired, `docs/GLM_MMQ_CORRECTNESS.md`'s patch
paragraph (the Windows risk named), `docs/DGX_SPARK_BUILD.md`'s two rows.

## 4. Tests run, one at a time, and results (venv python 3.13, CPU only, no GPU touched)

Builds (new dirs only, no network, no `MAYA_GGML_DIR`/`SAGUARO_GGML_DIR`):

1. `scratch/b-cpu2`: configures (ggml 1.1.1), `--target ggml ggml-base ggml-cpu` **rc=0**.
2. `scratch/b-cuda2` (`-DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DCMAKE_CUDA_COMPILER=cuda-13.1/bin/nvcc
   -DSAGUARO_QFN=ON`, Release): `--target maya` **rc=0** (saguaro-glm links; the two host-shim breaks found and
   fixed: `new_pool_for_device`'s ctx parameter, then `ggml_cuda_kernel_can_use_pdl` undefined at the link);
   `--target saguaro-qfn` **rc=0** (saguaro-qfn + libstrata_kq.so; strata_kq_tab correctly absent - the fingerprint
   gate's message names the new hash 1d00d9d3...; the trellis overlay's off-message names the missing anchor).
   **sm_61 cannot compile with CUDA 13.1** (`nvcc fatal: Unsupported gpu architecture 'compute_61'` - Pascal is
   dropped), so the pre-75 guarantee stays `check_pre75`'s, as v1 had it; a real P40 compile needs a CUDA 12.x box.
3. Test-target compiles against the re-ported APIs: qfn's `prefill_fused_moe_test`, `prefill_fused_iq_test`,
   `prefill_mmq_scatter_test`, `prefill_mmq_kquant_test` and maya's `glm_mmq_glu_test` (MAYA_BUILD_TESTS=ON
   reconfigure) all **rc=0**.
4. `g++ -fsyntax-only -std=c++17` on `src/metal/`: glm_metal.cpp, expert_pool.cpp, spec.cpp, sampler.cpp, main.cpp
   **clean** (glm_metal.cpp carries the expected `ggml_gated_delta_net` deprecation warning); glm_metal_dflash.cpp
   **clean** (the `ggml_prec_set_acc` fix); glm_metal_load.cpp needs macOS `mach/mach.h` - not checkable here.

Checks and suites (each on its own):

5. `tools/test_vendor_ggml`: **Ran 10, OK**.
6. `tools/vendor_ggml.py --check`: **463 files, all on VERSION.txt's list (pin 59b716523f)**, rc=0.
7. `tools/check_pre75.py`: **167 CUDA source(s), unchanged** from the baseline, rc=0.
8. `tools/check_hip_compat.py`: **rc=0** after the two mappings (its one stderr note - a SyntaxWarning from
   `_eval_if` on `__has_include` in ds4_main.cpp:52 - is pre-existing tool noise, caught conservatively).
9. `tools/saguaro/rename_upstream.py --check`: **rc=0** ("nothing to rename"; one comment rephrased first - the
   tool maps `strata_mmq`->`maya_mmq` and the comment meant QFN's target).
10. `engines/qfn/metal/tools/gen_tq_lut.py --check`: **rc=0**.
11. `discover -s tools -p "test_*.py"` with `CUDA_VISIBLE_DEVICES=""`: **Ran 1859** (= v1's count),
    `FAILED (failures=2, skipped=92)` - exactly the two known ones: `test_maya_metal.test_server_environment_for_metal`
    (this session's ambient `CUDA_VISIBLE_DEVICES=''`; **OK with `env -u CUDA_VISIBLE_DEVICES`**) and
    `test_repo_tidy.test_no_task_files_tracked` (the force-added `FIX-REPORT.md`, `REPORT-v1-vendor-ggml.md`,
    `REPORT-v2-one-ggml-pin.md` - the house merge convention's artifact, v1's fix-report recorded the same "tidy"
    failure; the reports drop at the merge). v1's second flake (the p40 ctrl-c trap) did not recur.
12. `discover -s serve -p "test_*.py" -t .` with `CUDA_VISIBLE_DEVICES=""`: **Ran 1400, OK (skipped=16)** - v1's
    four signal flakes did not recur; nothing in serve touches ggml.

## 5. GPU tests - left to the manager (per the plan: identity where the CPU path is exact - same tokens as the
## 3cf03257f build - KL vs the old pin otherwise)

1. **QFN (q36/qwen35) - T4 (sm_75) + P40 (sm_61, a CUDA 12.x box) + HIP (gfx906/gfx1100/gfx1201):** the MMQ prompt
   path is re-ported (§3) - the token rows first; the K-quant DSO (`libstrata_kq.so`) row; the NVFP4 rows
   (W4A8 default, W4A4 on sm_12x - the `<NVFP4, GGML_PREC_Q4>` instance). Two functional rows degrade at this pin
   and must be measured as such, not as failures: the pointer-table MMQ (`SAGUARO_MMQ_DIRECT`) is **off** (the
   fingerprint gate) until the mirror is re-made, and trellis (TQ2_T/TQK6/TQK7) prompts read through the **FP16
   path** (the overlay's own guard) until it is re-anchored.
2. **GLM (maya) - T4/P40/V100/...:** the prompt MMQ rows (re-ported); the fused SwiGLU is **off** (patch retired) -
   prompt-speed rows measure the separate-kernel path until `run_glu` is re-pointed; `glm_mmq_glu_test` self-skips.
   **Windows CUDA 13.2:** the `GLM_MMQ_CORRECTNESS.md` miscompile risk is live again (59b's iq1_s loader still
   carries the local-int aliasing) - run that doc's rows before trusting a Windows build.
3. **DS4 / MiniMax / Hy4 / Ling / Inkling (maya engines) - CUDA + HIP:** the same maya MMQ path + the CPU lanes:
   CPU numbers can move at this pin (the new default-on `GGML_CPU_TILED_MM` tiled matmul, softplus's `log1pf`,
   ops.cpp churn) - identity where exact, KL otherwise; `GGML_CPU_TILED_MM=0` pins the old CPU matmul path where
   identity is required. **HIP AMD:** the stream-k rework's `multi_block_cu` (GCN/CDNA: `nsm * occupancy` blocks)
   can overflow the engine's `kMmqSlab` on long prompts - the pool's overflow path fails the request loudly
   (ggml_cuda_host.cu's "wanted ... MB of scratch"); watch for it on the AMD rows.
4. **Qwen4 (Mac Metal, the qwen4 branch):** not in this tree - its engine builds against its own 59b716523 download,
   now the very shared pin; its patches (0001-fa-sparse-gqa, 0002-lightning-indexer) are made for 59b. The branch's
   rows run as they did; the branch's follow-up is dropping `QWEN4_METAL_LLAMA` for `setup.get_llama_cpp()` (§6.7).
5. **GLM Metal (Mac):** ggml-metal at 59b from the checkout; both our patches fail against it - the engine runs
   without `ggml_sparse_mla` (gather + mul_mm attention) and without the allocator free-blocks fix (the ~92K-token
   fragmentation abort returns) until they are re-made; the `ggml_prec_set_acc` fix is syntax-checked here, the
   `gated_delta_net` deprecation warning is expected (MAYA_WERROR off).
6. **QFN Metal (Mac):** the metal window builds off the vendored ggml (GGML_METAL OFF, its own metal-cpp kernels);
   `gen_tq_lut.py --check` is green here - run the build + the window's rows on a Mac.
7. **Fresh-install walk (`./saguaro.sh` on a clean box):** step 3 asks no llama.cpp question; step 4 compiles from
   the folder; the first pack's gguf-py and the vision mtmd now come from 59b716523; an old stamp naming a removed
   checkout still refreshes (v1's `llama_in_stamp` path); the stamp reads `"llama": "vendored"`.
8. **Windows CI (`.github/workflows/windows.yml`):** engines/qfn standalone with the setup's options - compile-only
   there; this run proved the same CMake project through the ExternalProject, the box's own compile is the CI's job.
9. **Intel/SYCL configure** (`compile_engine_intel` with the conditional flags): unchanged by this bump, still
   unrun here (v1 left it open too).

## 6. Open questions

1. **Re-point `run_glu` at upstream's fusion** (the prompt-speed follow-up): `ggml_cuda_mm_fusion_args_device` +
   `ggml_glu_op` exist and the fused loader takes `x_gate` like the old patch - but upstream's `SWIGLU_CLAMP`
   clamps only `up` where the patch clamped the gate too, and the patch used IEEE ops + libdevice expf under
   `-use_fast_math`; `glm_mmq_glu_test` (bit-for-bit) is the gate.
2. **Re-make the byte-extraction fix** (IQ1_S/IQ2_S/IQ3_S) against 59b's `mmq-load-tiles.cuh` - the Windows NVCC
   13.2 miscompile risk is live again until then (§5.2); device code that cannot be verified here was deliberately
   not re-made blind.
3. **Re-mirror `moe_mmq_tab.cuh`** onto 59b's scheduler (the pointer-table MMQ / `SAGUARO_MMQ_DIRECT` row) and add
   the new region hash to `_strata_mmq_tab_known` - GPU-verified work; the stale mirror carries a STALE note.
4. **Re-anchor the trellis tq overlay** (`strata_ggml_tq_overlay.cmake`'s anchors moved with the new mmq.cuh) and
   port `third_party/ggml-tq`'s kernels (tq.cuh, tq-mmq-tiles.cuh) to the new load_tiles/vec_dot/write_back
   signatures (`prec_src1`/`has_fusion`/`x_gate`) - GPU-verified work; until then trellis prompts take the FP16 path.
5. **Re-make the two ggml-metal patches** (metal-sparse-mla, metal-allocator-free-blocks) against 59b - Mac-verified
   work; the allocator fix's absence returns the ~92K-token fragmentation abort on GLM Metal.
6. **sm_61**: CUDA 13.1 drops Pascal, so the P40 compile+run needs a CUDA 12.x box (`check_pre75` was this run's
   pre-75 gate, as v1's was).
7. **The qwen4 branch** drops `QWEN4_METAL_LLAMA` (now identical to the shared pin) in favour of
   `setup.get_llama_cpp()` - done there, not here (the engine is not in this tree).
8. **libllama/ggml-metal from the vendored tree**: not possible at this scope (§2.6 names what is missing); both Mac
   engines still need the checkout/download. If "no second download" becomes a hard requirement, the folder must
   grow llama.cpp's `src/` + `ggml-metal` (incl. the .metal shaders) and both Mac build wirings - a plan of its own.
9. **`GGML_CPU_TILED_MM` default-on** moves CPU matmul numbers where its eligibility gate opens - measure the KL,
   or set it to 0 for identity on the CPU lanes.
10. The serve suite's 1400 is still not named in `docs/RELEASE-CHECKS.md` (v1's open question 5, unchanged); the
    tools count stays 1859 (no tests added here - the re-port's verification is the card rows above).
