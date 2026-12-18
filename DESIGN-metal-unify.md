# DESIGN-metal-unify - the Metal engines in the same design and build as CUDA/HIP (1.4)

Brief: PLAN-metal-unify-design.md. Ken 12-18 (ref/DECISIONS-ken-p3.md, last section): one engine, one host path, one
build; Metal differs only in the backend layer (gpu::, mem::) and its MSL kernels. Base: int-p3d 16db01c3af. Design
only: nothing here was built or run; no Mac was used. Line numbers are int-p3d's. G = engines/qfn/src/program/generate.cpp
(32,419 lines), QM = engines/qfn/metal, W = QM/src/engine/window.cpp.

## 0. Verdict

Viable for everything above the model's forward pass, and not for the forward pass itself:

- **Policy can be shared, and today it is duplicated.** The Mac's memory policy, slot and K/V growth, give-way,
  regrow, macOS pressure response, checkpoints, admission and refusal live inside the Metal code (W:3308-3624,
  W:1796-1934, W:3625-3900). Its arena-regrow bug lives there too. All of it maps onto the 1.4 libraries that already
  exist: runtime/mem's Ledger, Broker, Evictable, PressureMonitor and Planner, conv/claims, and the store. That is
  about **4.5K of the 9.7K Metal host lines (category b): deleted**.
- **The forward pass stays two implementations.** QFN's forward on Metal is a separate host program: W's chain
  encodes a whole window as one command buffer with an expert-stream handshake at each layer cut. CUDA instead
  builds layer graphs from ~300 kernel entry points, and the Metal build stubs every one of those
  (QM/src/engine/stubs*.cpp: 308 `missing(...)` entry points). Making Metal run CUDA's layer code means writing
  those 300 entry points in MSL with no speed evidence. I do not recommend it for 1.4 (QUESTIONS Q1).
  - So the honest target is one Model interface (ARCH 3) with two QFN step implementations, CudaStep and MetalStep.
  - This is the same split CUDA and HIP already have at the kernel level, one level higher.
- **What remains Metal-only after the fold:**

  | Part | Size |
  |---|---|
  | `gpu::Metal` backend (one runtime instead of today's two) | ~1.2K |
  | QFN MetalStep (W's encode/run/prompt/MTP + prompt_chain.inc) | ~3.1K |
  | the arena's unified-memory mechanism | ~0.4K |
  | macOS platform readers | ~0.1K |
  | **total host code** | **~4.8K** |
  | MSL kernels (unchanged) | 6.3K |

  The ~4.8K host lines (category a+c) are ~50 % of today's QFN Metal host code. GLM and IK2 Metal (10.6K together)
  fold the same way in their P7 ports, so P10 disappears.
- **Biggest risks:**
  - K/V growth on Metal: a buffer is wired whole while a command buffer runs (W:394-395), so growth copies today.
    Chunked K/V would avoid the copy at an unmeasured kernel cost.
  - The Mac is a scarce gate host.
  - phys_footprint semantics for mapped weights.

  Section 8 lists what only a Mac can tell, as exact measurements.

## 1. What the code is today (facts, with evidence)

There are three separate Metal CMake projects:
- `engines/qfn/metal/CMakeLists.txt` (QFN, macOS only, "never part of the CUDA / HIP / SYCL builds", :1-2);
- `src/ik2/metal/CMakeLists.txt` (its own project, reuses QM's mtl_rt, :1-3);
- the top `CMakeLists.txt` with `MAYA_ENABLE_METAL`, which includes cmake/metal_backend.cmake and then `return()`s
  (:113-117), so nothing else builds there.

QFN-on-Metal compiles the shared host sources through metal_compat (QM/CMakeLists.txt:117-136, the hand-kept list
`SAGUARO_METAL_HOST_SOURCES`). But **the model forward is replaced**, through a 28-function C seam in
`strata::metal_engine`:

| Shared call site | Metal function |
|---|---|
| verify.cpp:863-866, :3668, :4197, :4260, :4378, :4942-4943, :5094 | window_create/init/run/copy_logits/commit/init_slots/run_rows/commit_rows |
| prefill.cpp:1664-1670, :7086 | window_ensure, prompt_chunk_planned, prompt_run |
| mtp.cpp:362-363, :2256, :2656 | mtp_kv_register/load/prefill/draft |
| conversation_state.cpp:194-256, :588 | window_checkpoint_* |
| conversation_snapshot.cpp:131-151 | window_kv_pools/reserve (park/restore reads the window's K/V) |
| session.cpp:483 | window_reset |
| G:550, :3479-3488, :5079, :8898, :26478, :30851 | vram_parts, arena_keep, set_model_shard, ple_auto_window_bytes, window_kv_room, stream_exit |

Consequences visible in the code:
- **Two Metal runtimes in one process.**
  - `strata::gpu`, the target of metal_compat (QM/src/gpu/runtime.cpp, metal-cpp, one MTLResidencySet :92-124).
  - `mtl::Context` (QM/src/mtl_rt.mm, ObjC++, its own `MTLCreateSystemDefaultDevice` :52). The window allocates
    from this one (W:715, `cx_->alloc_lazy` W:3406).
  - **The Ledger cannot see the window's K/V, arena, dense weights or prompt buffers.** The mem:: Metal backend
    (runtime/mem/src/backend_cuda.cpp through metal_compat) only sees `strata::gpu`. G reports the window's parts
    through a hook instead (G:543-560 `metal_vram_parts`).
  - ARCH 17.1's "every P2-P4 change to QFN reaches the Mac in the same commit" holds for the program layer, NOT for
    memory.
- **The shared host allocates for nothing on Metal and then works around it** (~52 `SAGUARO_GPU_METAL` sites in G;
  ~160 across 31 shared files):
  - slot carves become untouched mmaps (G:7463-7468, :7812-7818);
  - the expert cache is capped at 1500 slots because the window ignores it (G:9602-9610);
  - the host's device weight copies are uploaded and then purged (W:1549-1553, `purge_device_allocations`);
  - the prompt loan is disabled (G:12670-12677, :30922-30923).
- **Duplicated memory policy inside the window:**
  - `Window::kv_room` (W:3520-3622): its own give-way loop, waiting up to 2 s for macOS to count unmapped pages
    (W:3572-3577);
  - `kv_fit` / `kv_resize` (W:3402-3465): its own elastic K/V, realloc + copy;
  - `arena_regrow` (W:3467-3478), called only from kv_room when a request fits and from kv_fit after a trim;
  - `pressure_tick` (W:3352-3380): its own macOS warn/critical response;
  - per-slot K/V that an idle slot keeps at its high-water cap. W:3604-3606 records "an idle batch slot still
    holding the earlier 204K-token conversation's 262144".
- **This is the live bug.** Nothing regrows the arena when K/V is freed (a conversation ends, parks, or its slot goes
  idle). Only the pressure path and the next request that fits do (logs/OVERNIGHT-20261218.md:91-96).
- **A refusal path survives on the Mac:** G:26473-26490 refuses a request whose prompt does not fit `window_kv_room`.
  1.4 forbids refusing (CTX-1), and P3 item 13 deletes the refusal texts.

The Mac agent's reference fix branch `saguaro/q1-mac-arena-fill` is **not in this repository**. `git branch -a` shows
neither it nor a remote copy; the related branches present are mac-growback 8479f809e7, q1-mac-kv-giveway b74405b7d8
and q1-mac-arena-pressure d93fb1afe0. Section 4 is therefore designed from its stated rules
(logs/opencode-dev/plans/later/after-14-engine-tuning/PLAN.md:25-29):
- the arena grows back when K/V is freed;
- give-way and regrow are judged by the engine's footprint cap, not macOS's keep;
- the pressure path still answers warn/critical.

The branch must be fetched when MU-2 (section 6) starts.

## 2. Target design

```
 shared (one source, every backend)                                     per backend
 ----------------------------------------------------------------------------------------------------------
 serve/ sched/ conv/ (store, claims, park/restore) spec/ (controller)    -
 sample/ (one sampler; host path for unified logits)                     sampler kernel (CUDA/HIP), host (Metal)
 mem/ Ledger Planner Broker Evictables PressureMonitor Loans             mem::Backend: cuda|hip (one src) | metal
 experts/ Residency POLICY (LRU, profile fill, prefetch, counters,       binding: VRAM slots + staging (CUDA/HIP)
          give/offer sizing, file tier I/O pool)                                  | unified arena + smap (Metal)
 models/qfn: ModelSpec (shapes, state parts), describe(), bind() rules   Step: CudaStep (layer graphs) | MetalStep
 platform/: NUMA, direct I/O, lock, host memory readers                   macOS readers (memorystatus, footprint)
 gpu::Backend interface + kernel registry                                gpu::Cuda/Hip | gpu::Metal (+ MSL ops)
```

Rules:
1. **One host path down to `Model::decode/prefill/drafter`** (ARCH 3).
   - models/qfn/step_metal.cpp = W's encode/run/run_rows/prompt/MTP, and prompt_chain.inc.
   - It implements the same Model virtuals over runtime-owned `SeqView`/`KvView`.
   - The 28-function seam and its `#if SAGUARO_GPU_METAL` call sites in verify.cpp, prefill.cpp, mtp.cpp, session.cpp
     and conversation_*.cpp disappear: the shared code calls the Model.
2. **State is declared, not owned by the window.** MetalStep's ModelSpec::state declares its parts:
   - `kv_q8` (K and V int8, 512+512 B/cell per QSA layer);
   - `kv_scale` (16+16);
   - `pooled` (128/4 cells);
   - `gdn` (fixed);
   - `conv_hist` (fixed);
   - `ple_hist` (fixed);
   - `indexer_tail` (fixed);
   - `mtp_kv` (same as kv, one set per drafting conversation).

   The figures come from W:3392-3399 `kv_cell_bytes` and W:1796-1934. The store saves and restores parts through
   `mem` copies (ARCH 3: "the model never writes sessions"). `window_checkpoint_*` and `kv_pools` are deleted.
   Saved conversations stay backend-specific, as they are today (the layouts differ; D-013 accepts drops).
3. **One Metal runtime** (`src/gpu/metal/`, metal-cpp).
   - It merges runtime.cpp's streams/events/graphs/residency set with mtl_rt's compile/pipeline/dispatch/wrap.
   - One device and one residency set. Every MTLBuffer goes through `mem::Backend` (Metal) and so through the Ledger
     with an owner tag (MEM-1, MEM-2).
   - `wrap` (no-copy over the mmapped GGUF) is a Ledger `reserve` of kind `mapped` (see section 4, the
     phys_footprint question).
4. **The arena is the Metal binding of experts::Residency**, not a second residency:
   - LRU/victim, profile fill and save, read-ahead from the predicted router, the I/O threads and give/grow sizing
     are the shared policy;
   - the slot-size classes, `smap` page codes, chunks within maxBufferLength, and the per-layer shared-event
     handshake (`at_layer`, mtl_rt `run_graph_seg`) are the Metal mechanism.
5. **Kernel registry.** MSL functions register like CUDA/HIP variants: `{op, needs, backend=metal, source, function,
   constants}`.
   - The needs are capabilities `simdgroup_mm`, and `coop_k4` for the M5's matrix-unit right-input layout
     (prompt_chain.inc:8-11).
   - Apple GPU families classify into ArchClass rows (apple7 M1, apple8 M2, apple9 M3/M4, apple10 M5).
   - MetalStep picks its kernels through the registry. In 1.4.x the registry is a lookup MetalStep calls; the
     window's own encode order stays.
6. **Logits.** The LogitsWindow (ARCH 3.1) on Metal is a shared-storage buffer (`where = unified`). The sampler's host
   path reads it in place, which deletes `copy_logits` (W:2801-2848).
7. **PERF-9.** `at_layer` host turns are the model's own work inside `decode` (excluded from the runtime budget, like
   CUDA's CPU lane). Its I/O threads become the `residency` thread's file-tier workers (ARCH 2.1).

## 3. Inventory and disposition (deliverable 1)

Categories:
- **(a)** becomes the Metal backend of a shared interface;
- **(b)** duplicate of shared logic: deleted in favour of the shared code;
- **(c)** genuinely Metal/macOS-only.

### 3.1 engines/qfn/metal host code (9,719 lines C/C++/ObjC++ outside tests/)

| File (lines) | What it does | Shared equivalent (evidence) | Cat. | Where it goes / when |
|---|---|---|---|---|
| src/engine/window.cpp: decode encode, layer, gr/gemv/had, PLE CPU block, run, run_rows/commit_rows/commit, finish/fold, MTP load/encode/draft, prompt GEMM chunks (W:1-597 structs/class, :698-893 init's kernel set-up, :894-1511, :1640-1795, :1935-2800, :2849-3307; ~2,720) | QFN's forward on Metal | CUDA: verify.cpp/layer.cpp/prefill.cpp/mtp.cpp graph code + src/kernels/cuda | a | models/qfn/step_metal.cpp (MetalStep), P4 |
| window.cpp: elastic K/V, kv_room give-way loop, arena_regrow, pressure_tick, kv_mem, footprint_parts (W:3308-3624, ~317) | memory policy | broker.hpp:107 grow, :179 external_pressure, :188 regrow; claims.hpp; pressure.hpp:246; G:11674 kvg_ensure / :11801 kvg_trim | b | deleted, P3 (MU-2/MU-3) |
| window.cpp: slots, add_slots, checkpoint save/restore/check/sizes, reset, flush_fold (W:1796-1934 + slot decls ~150; ~290) | per-slot state ownership + saves | conv store + StatePart (ARCH 3, 5.5); conversation_state.cpp | b | deleted, P4 (MU-6) |
| window.cpp: hook entry points (W:3625-3900, 276) | the C seam | Model interface (ARCH 3) | b | deleted, P4 |
| window.cpp: stream_arena sizing (W:1543-1639, 97) | the arena's budget at load | planner.hpp:77 MetalFacts, :270-295; Broker | b | P3: planner + arena target |
| window.cpp: copy_logits (W:2801-2848, 48) | host logits copy | LogitsWindow (ARCH 3.1) | b | P5 / P6 |
| window.cpp: repack-lock check + Qwen4 merged views (W:596-690, ~95) | artifact rules | WeightTable::add_merged_views (W:619 says so); setup's lock | b | artifact::Source, P8 |
| window.cpp: ProcMem, mac_avail_now, mem_pressure (W:1521-1533, :3311-3340, ~60) | macOS readers | mac_memory.hpp:14-60 (same readers, shared already) | c | platform/mac (one copy), P3 |
| src/engine/prompt_chain.inc (430) | the prompt chain on matrix units | prefill.cpp's CUDA prompt path | a | MetalStep::prefill, P4 |
| src/engine/stream.cpp + stream.h (1,153): LRU, victim, profile fill/save, read-ahead, I/O threads, give/grow selection, stats (~760) | expert residency policy | expert_cache.hpp:100 ExpertCache, :41 profile; expert_source.cpp:773-837 file tier (O_DIRECT; F_NOCACHE is the macOS spelling, direct_file.cpp) ; qfn_prefetch | b | experts::Residency, P3 (as Evictable) then P5 |
| stream.cpp: slot classes, smap page codes, chunks <= maxBufferLength, at_layer handshake, region in arena slots, mincore residency (~390) | unified-arena mechanism | none (CUDA's is VRAM slots + staging) | c | experts/binding_metal.cpp, P3-P4 |
| src/engine/arena_budget.h (213) | keep-free, footprint cap, pressure_step hysteresis, fill plan | planner's MetalFacts (G:3474-3488 already reads arena_keep); pressure.hpp's Config | a | runtime/mem/platform/mac_facts.hpp (pure, Linux-tested), P3 |
| src/engine/iq_host.cpp, mmvq_host.cpp, setup_host.cpp (329) | host halves of .cu files, "copied ... keep in step" (iq_host.cpp:3, setup_host.cpp:5) | iq_kernels.cu, native_mmvq.cu, gr.cu, rope.cu ... | b | split the host halves out of the .cu into backend-neutral .cpp once; delete the copies, P4 |
| src/engine/stubs*.cpp (10 files, 804) + missing.cpp (80) + tools/gen_stubs.py | 308 CUDA entry points that stop the engine on Metal | none needed once CudaStep is not linked into the Metal build | b | deleted, P6 (kernel registry) / with MU-6 |
| src/gpu/runtime.cpp (670) + include/strata/gpu/runtime.hpp (135) + metal.hpp (44) | strata::gpu on metal-cpp: streams, events, graphs (record + re-encode), residency set | gpu::Backend (ARCH 14) | a | src/gpu/metal/, P4 (MU-9) |
| src/mtl_rt.mm + mtl_rt.h (604) | the second Metal face: compile at run time, pipelines, dispatch, wrap, alloc_lazy | the same backend (duplicate device/buffer code ~300) | a (~300) / b (~300) | merged into src/gpu/metal/, P4 |
| include/metal_compat/cuda_runtime.h (173) | cudaX names -> strata::gpu | hip_compat (one per non-CUDA backend) | a | stays while shared code calls cudaX names; shrinks as P4/P6 move to gpu:: |
| include/metal_compat/cpuid.h, immintrin.h, linux/mman.h (23) | arm64/macOS portability | - | c (platform) | platform/ portability headers, P4 |
| src/resource_path.h (56) | where MSL sources are found at run time (installed beside the exe) | - | c | gpu/metal registry loader, P6 |
| src/gguf_lite.cpp/.h (154) | minimal GGUF reader | engines/qfn/src/artifact/gguf_reader.cpp | b | artifact reader, P8 |
| src/ref_quant.cpp/.h (520) | CPU dequant references for parity tests | include/strata/artifact/dequant.hpp (ref_quant.cpp:2-3 says transcribed from it) | b | tests use the shared dequant, P6 |
| probe/ (406: mtl_probe, mtl_doorbell, mkfile.c), tools/gguf_list.cpp (25) | dev probes | - | b | delete (or bench/metal/), P1-style deletion batch |

Totals for QFN Metal host code (estimates inside window.cpp/stream.cpp from the section boundaries above):

| | Lines |
|---|---:|
| **(a)** Metal backend of a shared interface | **~4,700** |
| - MetalStep | ~3,150 |
| - gpu::Metal | ~1,150 |
| - mac facts / pressure config | ~210 |
| - compat shim | ~170 |
| **(b)** deleted for shared code | **~4,500** |
| **(c)** Metal/macOS-only mechanism | **~530** |
| - arena mechanism | ~390 |
| - platform readers | ~60 |
| - portability headers | ~25 |
| - resource paths | ~56 |
| **total host** | 9,719 |
| Kernels (27 .metal, 6,320) | kept, registered (P6) |

tests/ (5,710 lines):
- the 20 parity programs (gemv, gr, gdn, qsa, moe_mm, prompt, token_chain, prompt_chain, ...) become **L3 numerics
  tests** (ARCH 15: "kernel parity vs host reference per variant"), ctest label `gpu-metal`;
- the benches (alu, mm, rt, gridbar ~550) go to bench/metal/;
- arena_budget_test.cpp (159) moves with the policy to runtime/mem/tests, where it runs on Linux CI.

### 3.2 src/metal - GLM on Metal through ggml-metal (5,042 lines)

| File (lines) | What | Shared equivalent | Cat. | Destination |
|---|---|---|---|---|
| glm_metal.cpp (1,092), glm_metal.hpp (179), glm_metal_impl.hpp (154) | the forward as ggml graphs cut at each MoE router | GLM CUDA model (src/core/glm_*.cu) | a | models/glm/step_metal (ggml-metal stays its kernel source, Q6), P7 GLM port |
| glm_metal_dflash.cpp (381) | DFlash2 drafter forward | src/core/glm_dflash.cu | a | the Metal step's drafter(), P7 |
| glm_metal_load.cpp (583) | shards, geometry, weights, pool, state | GLM loader + mem::Plan / bind | a ~330 / b ~250 | bind() + artifact::Source, P7/P8 |
| expert_pool.cpp/.hpp (612) | SSD -> slot pool, LRU, ensure between graphs | experts::Residency | b ~400 / c ~210 (ggml tensors over unified memory) | Residency + the arena binding QFN uses, P7 |
| serve.cpp (624), main.cpp (202) | own line protocol + CLI ("so serve/server.py drives maya-metal exactly as it drives maya", serve.cpp:2) | EngineServer / shared serve loop | b | deleted, P7 (LegacyDriver until then, P5) |
| sampler.cpp/.hpp (142) + metal_sampler_test.cpp (174) | host copy of sampler.cu's chain | src/kernels/cuda/sampler.cu (sampler.hpp:1-3) | b | sample:: host path (P8 one sampler) |
| spec.cpp/.hpp (213) | MTP draft/verify loop | spec::Controller + Verify; src/core/glm_mtp.cu | b (loop) | spec/; the NextN forward is part of the step, P7 |
| slot_index.hpp, slot_state.hpp, slot_metal.hpp, glm_prefix_snapshot.hpp (239) | SSD snapshots, prefix match | conv store + PrefixIndex | b | deleted, P7 |
| metal_model_test.cpp (447) | gates vs GLM oracles | glm_model_test.cpp | a (test) | L3, ctest gpu-metal |

| GLM on Metal | Lines |
|---|---:|
| (a) | ~2,600 |
| (b) | ~2,200 |
| (c) | ~210 |

### 3.3 src/ik2/metal - Inkling-2 on Metal (5,518 lines incl. 1,561 MSL)

| File (lines) | What | Shared equivalent | Cat. | Destination |
|---|---|---|---|---|
| ik2_metal_engine.hpp (1,044) | config, weights, per-token forward over an Ops face | ik2_main.cu fast_token_launches (engine.hpp:5-6) | a ~700 / b ~340 (config, weights, state) | models/ik2/step_metal, P7 IK2 port |
| mtl_ops.hpp (441) | Ops on mtl_rt (buffers found by CPU address) | - | a | onto gpu::Metal, P7 |
| ik2_metal_ref.hpp (587) | CPU reference of every op | ik2_kernels.cu arithmetic | a (test reference) | tests/ (L3), already builds on Linux |
| ik2_metal_draft.hpp (275) | DSpark drafter forward | src/ik2/ik2_draft.hpp | a | step's drafter(), P7 |
| ik2_metal_spec.hpp (258) | drafting controller, verify, rollback | spec::Controller + Verify | b | deleted, P7 |
| ik2_metal_main.cpp (474) | CLI + `--serve` line protocol | EngineServer | b | deleted, P7 |
| gguf_ik2.hpp (229) | GGUF reader incl. arrays | artifact reader (gguf_reader.cpp) | b | P8 |
| kernels/ik2.metal (1,561) | MSL | - | kernels | registered, P6/P7 |
| tests (601) | kernel + draft parity | - | a (test) | L3, gpu-metal |

| IK2 on Metal | Lines |
|---|---:|
| (a) excl. MSL | ~2,600 (incl. ~1,190 test/reference) |
| (b) | ~1,300 |

## 4. The Mac's arena give-way and regrow in the 1.4 design (deliverable 2)

All of this is shared mem:: code on a `Where::unified` pool (types.hpp:20). Nothing below is Metal code except the
`release`/`offer` mechanism of the arena binding.

**Capacity and free bytes.**
- `capacity(unified)` is the planner's (planner.hpp:18, :270-295): min(pool - OS allowance, recommendedMaxWorkingSet,
  raised wired limit). The OS allowance is arena_budget.h's `arena_keep`, already the one source (G:3474-3488).
- The Broker's `FreeBytesFn(unified, 0)` = capacity - Ledger total on the pool. That is **the engine's own footprint
  cap rule**, not macOS's available-now.
  - This is the reference fix's "judge by the engine's cap, not macOS's 7.5 GB keep".
  - It deletes kv_room's measure-and-wait loop (W:3562-3584).
- Other programs' use is not subtracted here. It is the pressure thread's business (below), exactly as on mortar.

**Owners on the pool (Ledger tags).**

| Owner | Contents |
|---|---|
| `weights` | dense resident buffer, or the mapped GGUF (kind `mapped`, see 8.4) |
| `experts` | the arena |
| `kv` / conv | each conversation's state parts |
| `scratch.read` | the prompt buffers; a Loan from the arena (lender experts, borrower scratch.read, reclaimed at the read's end), which replaces `hold_region` (stream.h) |
| `ple` | PLE row cache |
| `conv_cache` | RAM copies of saved conversations |
| named overheads | as on the other backends |

**Evictables on unified (MEM-7 table, Q2).**

| Rank | On the Mac |
|---|---|
| 1 saved_ram_copies | the host conversation cache: same as everywhere |
| 2 page_cache | no file cache in streaming mode (F_NOCACHE). In resident mode the mapped GGUF's clean pages are macOS's to drop: the evictable reports 0 releasable |
| 3 / 6 idle conversations | "VRAM to RAM" frees nothing on one pool, so on unified the release is **park to disk**: save if not `clean` (LIFE-11), then free the parts. This is what fixes "an idle slot keeps 262144 cells" |
| 4 ple_rows | the PLE row cache |
| 5 expert_ram_tier | empty on the Mac (no separate tier) |
| 7 expert_vram_cache | **the arena**, coldest first, down to its least layout (`min_slots` per class, stream.h:48). `release` = the arena binding's give_way at the decode set's step end (QuietPoint::decode_step_end; today "only between windows", stream.h:75) |
| 8 / 9 | pauses, shared |

**Growth (the K/V side).**
- A conversation's claim grows in `answer_reserve` steps (D-001). The `mem` thread pre-grows the backing ahead of
  need (ARCH 2.2) through `Broker::grow(conv, unified, 0, bytes)`: free bytes first, then ranks 1-7, then pause.
  Never a refusal: G:26473-26490 is deleted with P3 item 13.
- The backing mechanism on Metal is the open K/V question (Q7):
  - today realloc + copy (W:3402-3447), required because Metal wires a whole buffer (W:394-395);
  - the 1.4 target is chunked state parts plus a pointer table (ARCH 5.5's pointer-table binding), if the Mac
    measures it at <= 0.5 % (D-025).
  - P3 keeps copy-into-slot as the declared `copy` binding (Ken 12-16 Q11) and the window's realloc growth moves
    onto `mem` (off the step path).

**Regrow, which fixes the live bug.**
- `Broker::regrow()` (broker.hpp:188) runs on every event that returns bytes to the pool. Today none of these regrow
  the arena:
  - a claim released at IDLE (`completions` in the step loop);
  - a park or drop by the store;
  - a K/V trim (today's `shrink_to`, W:3449-3465);
  - a loan reclaim;
  - the pressure thread's CLEAR.
- It offers K/V first (pending pre-grows), then experts (D-008).
- The arena binding's `offer(room)` revives given slots (stream.h:79 grow_back) up to the arena's target. Each revive
  step is bounded (e.g. 256 MiB, a tuning value) so a step-end quiet point stays short.
- The **target** is "fill to the cap" in shared mode (Ken 12-17, logs/OVERNIGHT-20261218.md:121 context):
  - capacity - must - claims in force - pre-grow headroom (one `answer_reserve` per active conversation);
  - `SAGUARO_METAL_ARENA_GB` becomes a ceiling, not a fixed size (Q3).
- The fill uses the shared profile order (stream.cpp make_arena's ranking; arena_budget.h:199 `arena_fill_plan`).

**macOS pressure** (foreign pressure, MEM-9).
- PressureMonitor (pressure.hpp:246) gets the Mac samplers (one copy in platform/mac, today duplicated in
  W:3323-3340 and mac_memory.hpp):
  - `kern.memorystatus_vm_pressure_level` (warn/critical);
  - `kern.memorystatus_level`;
  - `phys_footprint` (reconcile.hpp:58);
  - `vm.swapusage`.
- warn gives 1.5 GB and critical gives half, through `Broker::external_pressure(unified, 0, want)`. That is the same
  table, so idle conversations park before the arena shrinks (Q2).
- CLEAR comes after 10 s normal, with the 1.3.4 hysteresis: grow back only while macOS's available share stays
  1.5 GB above where it last said warn. That is `pressure_step` / `pressure_regrow_fits` (arena_budget.h:166-190),
  which become the Mac sampler's config. CLEAR leads to `regrow()`.
- The measured reason the hysteresis exists (M2 Max: timer-only grow-back produced warn storms, W:3347-3351) stays in
  the config's comment.
- Shared mode only. Dedicated mode on the Mac = the wired-limit check (ARCH 5.7, 17.1).

**L1 tests (Linux CI, gpu::fake with a unified device).** Each case is the bug's shape:
1. two conversations; one grows to 100K and ends: the arena is back at its target after one regrow, with the bytes
   checked in the fake Ledger;
2. an idle conversation's 262K K/V parks before the arena gives;
3. a warn, then critical, then 10 s normal: give 1.5 GB, give half, regrow only above the floor;
4. a forced over-allocated config on a 32 GB fake Mac: grows past the cap and logs (Ken 12-16 change), with no
   refusal.

## 5. The build (deliverable 3)

- **One CMake project.** The top CMakeLists.txt gets `SAGUARO_BACKEND` = `cuda | hip | metal` (the old
  `MAYA_ENABLE_METAL` and `return()` at :113-117 removed).
- `metal` does `add_subdirectory(engines/qfn)` as the CUDA/HIP branches do (:3045, :3066). Inside, engines/qfn's
  CMakeLists includes `cmake/backend_metal.cmake`, which replaces QM/CMakeLists.txt:
  - the hand-kept `SAGUARO_METAL_HOST_SOURCES` list (QM/CMakeLists.txt:117-132, broken once already: the "B2" comment
    at :133-136) is replaced by engines/qfn's own source list with per-backend sets;
  - metal_compat goes first on the include path only for the shared host targets;
  - `src/gpu/metal/` becomes `saguaro_rt_metal`;
  - MSL sources are installed as resources (resource_path.h layout).
- GLM (cmake/metal_backend.cmake) and IK2 (src/ik2/metal/CMakeLists.txt) become `add_saguaro_engine(<family> ...)`
  entries with a metal source set at their P7 ports. The two side projects are then deleted.
- **Kernels.** Compiled at run time (`newLibraryWithSource`; the Command Line Tools have no offline `metal`,
  mtl_rt.h:3-5). An optional build-time `.metallib` is used when `xcrun -f metal` exists, behind the same registry
  entries; measure load time (8.9).
- **Tests.**
  - The whole L0/L1 suite (today 99 ctest targets, including gpu::fake, broker, claims, pause_path, mem_worker) builds
    and runs on macOS unchanged. Those tests are CPU-only, and gpu::fake has its own compat shim
    (src/gpu/fake/compat).
  - The Metal parity programs become ctest entries labelled `gpu-metal`. They are skipped unless an Apple7+ device is
    present.
  - `tests/perf/step_overhead` runs on macOS too: the budget is per backend-independent host work (ARCH 2.4).
- **CI.** The macos.yml jobs merge into one job that configures `-DSAGUARO_BACKEND=metal`, builds every Metal engine,
  and runs the CPU suites.
  - The hosted runner's GPU has no Apple7 family (macos.yml:56-57: "a virtual Mac's GPU does not"), so the
    `gpu-metal` label cannot run there.
  - Either a self-hosted runner or the Mac gate round runs it (Q5). "CI on apple7+" is therefore build + CPU tests
    in hosted CI, and GPU parity per gate round.
- **saguaro.py.** The Metal set-up (saguaro.py:3878-3926, the build-metal/qfn sub-build) calls the top configure with
  `-DSAGUARO_BACKEND=metal`.
  - `METAL_CPP_DIR` stays a setup download (:3851).
  - The tree stamp covers the one tree; QM's own `SAGUARO_BUILD_STAMP` plumbing (QM/CMakeLists.txt:20-29) goes.

## 6. Migration plan (deliverable 4; PLAN-migration format, P3-P7, no P10)

Units: S 1-2 h, M 3-5.5 h, L 8-9 h. Rework x1.3 on the high end. Mac card time is extra: 3-5 h per gate round
(PLAN-migration's figure).

### P3 (1.4.0) - the Mac on the Ledger, the broker and the pressure path; the regrow fix ships here - 21-36 h

| # | Job | Deps | Size | Card check on the Mac | Deleted |
|---|---|---|---|---|---|
| MU-1 | metal-ledger-route: every mtl::Context allocation (dense weights, arena chunks, K/V, prompt buffers, wraps) is recorded in the Ledger with its owner (a thin route in mtl_rt, before the P4 merge); `metal_vram_parts` reads the Ledger | P2 ledger (in tree) | M | GM reconcile: Ledger vs phys_footprint within 256 MiB at load, after a 100K conversation, after a give-way, after a drop | the window_vram_parts hook (G:543-560) |
| MU-4 | gpu::fake unified device (one pool, MetalFacts capacity) so L1 runs "as a Mac" | P1 fake (in tree) | M | - | - |
| MU-5 | arena_budget.h -> runtime/mem/platform/mac_facts.hpp (pure); Mac samplers deduplicated with mac_memory.hpp | - | S | - | W:3311-3340 copies |
| MU-2 | metal-arena-evictable: the arena as `experts` Evictable rank 7 on unified (release = give_way at decode_step_end, offer = grow_back to target); K/V growth through claims + `Broker::grow` on `mem`; idle conversations' parts park-to-disk at ranks 3/6 (Q2); `regrow()` on claim release / park / trim / reclaim; fill-to-cap target (Q3). Fetch and diff `saguaro/q1-mac-arena-fill` first; its scenarios become the L1 cases of section 4 | MU-1, MU-4, MU-5, p3-broker-lib, evict_conversations, Q2, Q3 | L (+M for the L1 cases) | the regression: 2 conversations, one to 100K then idle/parked; arena GB timeline back to target; a lone chat >= 38 tok/s (today 10-15); G3 Mac row; G4 save/restore | kv_room's give-way loop, arena_regrow, the kv_room refusal (G:26473-26490), the idle-slot high-water cap |
| MU-3 | mac-pressure: PressureMonitor's Mac samplers + pressure_step as its config -> external_pressure / regrow | MU-2, p3-foreign-pressure | M | `memory_pressure -S -l warn` and `-l critical` during a 2-chat decode: give amounts, heartbeats continue, regrow after 10 s normal, no warn storm over 10 min | Window::pressure_tick, mem_pressure (W:3323-3380) |

- Exit: the L1 cases of section 4 green on Linux and macOS CI; GM + G3 + G4 on the Mac; the arena-regrow scenario
  passes.

### P4 (1.4.1) - QFN's Model interface with two steps; one Metal runtime; one CMake - 40-70 h

| # | Job | Deps | Size | Card check | Deleted |
|---|---|---|---|---|---|
| MU-6 | models/qfn Model with CudaStep + MetalStep; MetalStep = W's forward + prompt_chain.inc over runtime-owned SeqView/KvView; state parts declared (section 2 rule 2); the store saves parts | P4 split units (sched/conv) | L x2 | G1 greedy-identical on the Mac's fixed set (short, 32K, 120K, picture); G4 save -> restart -> restore; G3 | the 28-function seam + its ~64 #if sites in verify, prefill, mtp, session and conversation_*.cpp; W's slots/checkpoints (W:1796-1934, :3625-3900) |
| MU-7 | the shared host stops allocating for Metal: ModelSpec says "weights mapped, own residency" -> no slot carve, no host expert cache, no device weight copies, no prompt loan | MU-6 | M | load time and footprint after load (expect GBs less), G3 | `purge_device_allocations`, G:7463-7468, :7812-7818, :9602-9610, :12670-12677, :30922 |
| MU-8 | one CMake: SAGUARO_BACKEND=metal; engines/qfn/cmake/backend_metal.cmake; one source list; saguaro.py's Metal set-up on it; macOS ctest of L0/L1 | MU-6 (source sets) | M | the stock `--update` on the Mac builds saguaro-qfn; GS stamp; G1 + G3 (flags change, as P1.3) | QM/CMakeLists.txt, QM's stamp plumbing |
| MU-9 | one Metal runtime src/gpu/metal (runtime.cpp + mtl_rt.mm, metal-cpp); one device, one residency set; IK2's ik2_mtl_rt uses it | MU-1 | M-L | G3 ±3 %; per-window encode ms (run_ds) unchanged | QM/src/mtl_rt.mm, QM/src/gpu/runtime.cpp, the second device |
| MU-11 | host halves of iq_kernels/native_mmvq/gr/rope/... .cu into backend-neutral .cpp | - | S-M | build only (G0 on CUDA) | iq_host.cpp, mmvq_host.cpp, setup_host.cpp |

### P5 (1.4.2) - nothing Metal-specific

- Wire 3, ranks and closed errors reach MetalStep through the shared serve (one S job: verify on the Mac gate).
- GLM and IK2 Metal run on LegacyDriver until P7.

### P6 (1.4.3) - the kernel registry for MSL - 11-17 h

| # | Job | Deps | Size | Card check | Deleted |
|---|---|---|---|---|---|
| MU-10 | MSL ops registered `{op, needs, backend=metal, source, function, constants}`; Apple families as ArchClass rows; tuning/metal.toml from today's SAGUARO_METAL_* defaults (classified in names.csv); resource loader | P6 items 2-3 | L | G1 + G3 on every Apple family available (the Mac's M2 Max; others if testers report) | stubs*.cpp, missing.cpp, gen_stubs.py (CudaStep is no longer linked into the Metal build) |
| MU-12 | parity programs as L3 ctest `gpu-metal`; ref_quant onto the shared dequant | MU-8 | S-M | the suite on the Mac | QM/src/ref_quant.*, probes to bench/ |

### P7 - GLM and IK2 Metal ride their engines' ports (replaces P10) - 26-42 h

| # | Job | Deps | Size | Card check | Deleted |
|---|---|---|---|---|---|
| MU-13 | GLM port + its Metal step (glm_metal*.cpp over ggml-metal behind models/glm's Model; expert_pool policy onto Residency with the unified arena binding from MU-2) | GLM port (P7), MU-2, MU-6 pattern | L x2 | Mac gate for GLM: G1/G2 vs its oracles, G3, GM at low memory | src/metal/serve.cpp, main.cpp, sampler.*, spec.*, slot_*.hpp, glm_prefix_snapshot.hpp; cmake/metal_backend.cmake |
| MU-14 | IK2 port + its Metal step (engine forward + mtl_ops on gpu::Metal) | IK2 port (P7), MU-9 | L (+M) | Mac gate for IK2 | ik2_metal_main.cpp, ik2_metal_spec.hpp, src/ik2/metal/CMakeLists.txt |

P8 follow-ups: gguf_lite.* and gguf_ik2.hpp go to the artifact reader (S x2); GLM Metal's host sampler goes to the
one sampler's host path (with P8 item 1).

**Total: ~100-170 agent-hours.**

| Phase | Hours |
|---|---:|
| P3 | 21-36 |
| P4 | 40-70 |
| P6 | 11-17 |
| P7 | 26-42 |
| P8 | 2-4 |

- Compare P10's 19-30 h. P10 covered only GLM/IK2 memory and assumed QFN-Metal came free, which the code does not
  support (section 1).
- Mac card time: ~7 gate rounds (P3, P4 x2, P6, P7 x2, a P8 check) at 3-5 h = **21-35 Mac card-hours**.
- PLAN-migration's edits:
  - P10 deleted;
  - ARCH 17's last row and 17.1's "follows P2-P4 automatically" corrected to this plan;
  - the R9 guard gains "the Mac's L1-as-unified tests on every commit".

## 7. Risks

| # | Risk | Likelihood / impact | Guard |
|---|---|---|---|
| RM1 | MetalStep under the shared sched slows decode (host turns, row bookkeeping) | med / high | G3 per batch on the Mac; PERF-9 counter `saguaro_step_host_seconds` on Metal |
| RM2 | K/V growth: chunked parts cost kernel time; realloc copies stall | med / med | measured first (8.1); keep `copy` binding until the A/B (D-025) |
| RM3 | Park-to-disk at ranks 3/6 is slower than the arena giving on a slow SSD; agents return within `recent_s` | med / med | rank 6 only after rank 3; `saguaro_return_after_give_total`; Mac measures park/restore time (8.10) |
| RM4 | The cap-only free-bytes rule lets K/V grow while macOS is already short (other programs) | med / med | the pressure thread answers warn within 0.5 s; swap-out measured (8.3) |
| RM5 | phys_footprint does not count what the Ledger counts (mapped weights wired by Metal, lazily backed pages, purgeable-empty buffers) | med / med | `mapped` Ledger kind; the reconcile bound measured at four points (8.4) |
| RM6 | The Mac is a scarce, low-priority gate host (no ssh, its own agent; MEMORY: mac-test-manual) | high / med | batch the Mac checks per phase; L1-as-unified on Linux catches logic first |
| RM7 | GLM ggml-metal and our MSL diverge in residency handling (ggml's own buffers) | med / low | ggml buffers through the Ledger as one owner; GLM keeps ggml-metal (Q6) |
| RM8 | The reference fix (q1-mac-arena-fill) chose rules this design does not (it is not in the repo yet) | med / low | MU-2 starts by fetching it and diffing behaviour; its numbers become MU-2's acceptance |

## 8. What only a Mac can tell - exact measurements for the Mac agent

All runs on the Mac's own beta copy (port 8091+, its own var/sessions), clean build, Qwen4-35B-A3B UD-Q4_K_XL, the
production config unless noted. Report each with the build stamp.

1. **K/V growth cost today.**
   - Read the `strata metal: the K/V ... grew to N cells ... in X ms` lines (W:3444-3446) for 32K->64K->...->512K
     growth in one conversation. Note decode tok/s just before and after each line, and any stalled window.
   - A/B a chunked layout if a prototype exists: QSA attention kernel time at 8K/32K/128K (contiguous vs 64 MiB
     chunks + a gpuAddress table in the argument struct).
2. **Residency set churn.** The cost of `addAllocation` + `commit` and `removeAllocation` + `commit` for 64 MiB and
   256 MiB buffers on the set while a command buffer is in flight: wall ms, and whether the in-flight window stalls.
3. **Give-way honesty.**
   - After `give_way` of 1, 2 and 4 GB of arena slots: time until `host_statistics64` free rises by >= 50 %.
   - vm_stat pageouts/swapouts during a 100K K/V growth judged by the engine cap only (no macOS-keep wait):
     pageouts per minute, swap used before/after.
4. **Reconcile figures.** phys_footprint vs the sum of the window's buffers + host mallocs at four points: at load
   (streaming mode AND resident mode with the wrapped GGUF), after a 100K conversation, after a 4 GB give-way, after
   the conversation is dropped. Are wired file-backed pages of a no-copy MTLBuffer counted in phys_footprint?
5. **The bug's baseline and the reference fix.** On v1.3.11 and on saguaro/q1-mac-arena-fill, the same script:
   - 2 conversations; A grows to 100K and goes idle; then B alone for 512 tokens;
   - record the arena GB every 10 s (the `the arena is X GB now` lines) and B's decode tok/s;
   - target: B >= 38 tok/s within one regrow; today 10-15.
6. **Encode overhead of one runtime.** `run_ds` ms per window and the per-dispatch encode cost with the merged runtime
   vs today (after MU-9), solo and 2 chats.
7. **Pressure response.** `memory_pressure -S -l warn` for 60 s, then `-l critical` for 30 s, during a 2-chat decode:
   - bytes given per event;
   - heartbeat gaps (max ms);
   - time to the first regrow after normal;
   - the count of warn events in the following 10 min (the M2 Max warn-storm case).
8. **CI runner.** On GitHub's `macos-latest` and `macos-14` arm64 runners: does `supportsFamily:MTLGPUFamilyApple7`
   answer 1? (macos.yml's probe already prints it; read the last runs' logs.)
9. **Kernel compile at load.** Seconds spent in `newLibraryWithSource` for the 27 .metal files at a cold start vs a
   prebuilt .metallib, if `xcrun -f metal` exists on the Mac (Xcode installed?).
10. **Park/restore on the Mac's SSD.**
    - Park of an idle 100K and a 262K conversation: seconds to disk and RAM freed.
    - Restore seconds on the next turn. This judges ranks 3/6 before the arena (Q2).
11. **Apple families available.** Which GPUs (M1 / M2 Max / M4 / M5) testers can run, for the registry rows (MU-10).
