# REPORT-qfn-mu6b-metal-step - MU-6 second half: the state parts declared; the rest of MU-6 is behind the P4 split

Branch `saguaro/q1-qfn-mu6b-metal-step`, base `saguaro/q1-int-14u` (712723e10 = v1.4.0-beta.16) with
`saguaro/q1-mu-6a-step-seam` already merged (the Step interface, CudaStep, MetalStep declared - the plan's
"merge ... first" was already done at this branch's head). Two commits, one per part. CPU-only throughout: no
GPU test binary run, no engine run, no `nvidia-smi`/NVML load. The worktree only; the one sanctioned external
argument is the HIP syntax check's toolchain path (the command the brief names); `scratch/` (gitignored) for the
build log and the temp binary; named-path commits, no attribution lines.

## The short version

The plan (PLAN-qfn-mu6b-metal-step.md) is MU-6's second half: *MetalStep = the window's forward +
prompt_chain.inc over runtime-owned SeqView/KvView; declare the state parts; the store saves parts; delete the
seam's ~64 #if sites in verify/prefill/mtp/session/conversation_*.cpp and the window's own slots/checkpoints.*

**One of those four is deliverable and verified on this box: "declare the state parts"** (DESIGN-metal-unify
section 2 rule 2), committed as `strata/core/metal_state.hpp` + a CPU test. **The other three are blocked here,
not by a missing tool or file but by MU-6's own listed dependency - "P4 split units (sched/conv)" - which this
tree has not done** (evidence below). They are not deferred silently: each is named with why it cannot be done
on Linux and what would unblock it. No Mac was used; the Mac card round MU-6 owes is written out exactly (G1 /
G4 / G3) for the manager.

## What was done

### Part 1 - the state parts declared (`engines/qfn/include/strata/core/metal_state.hpp`, commit a264fe667)

DESIGN-metal-unify section 2 rule 2: *"State is declared, not owned by the window. MetalStep's ModelSpec::state
declares its parts ... The store saves and restores parts through mem copies (ARCH 3: 'the model never writes
sessions'). window_checkpoint_* and kv_pools are deleted."* MU-6a declared the eight parts as a
`strata::core::StatePart` enum (`step.hpp`); this is the declaration in the form the conversation store actually
consumes - `metal_state_parts()` returns the design's eight, in the design's order, as `saguaro::model::StatePart`
entries (`runtime/conv`'s `Store` reads a `ModelSpec::state`, one entry per part):

| part | shape | figure, and where it comes from |
|---|---|---|
| `kv_q8` | per cell, per QSA layer | 512 + 512 B - `step.hpp`'s committed figure; the window's `kq` + `vq` (`slot_alloc`, `kv_cell_bytes`) |
| `kv_scale` | per cell, per QSA layer | 16 + 16 B - `step.hpp`; the window's `ksc` + `vsc` |
| `pooled` | per cell, per QSA layer | 128 per four cells (32 B) - `step.hpp`'s figure; **see the flagged discrepancy below** |
| `gdn` | fixed | `kGdnLayers * 4*128*kVHeads*128` - the window's `gst` (`slot_alloc`, `checkpoint_save`'s `gs`) |
| `conv_hist` | fixed | `kGdnLayers * 4*kC*3` - the window's `ghist` (the current hp; `checkpoint_save`'s `hs`) |
| `ple_hist` | fixed | `4*9*kHCD` - the window's `pleHist` |
| `indexer_tail` | fixed | `kQsaLayers * (4*4*128 + 4*128)` - the window's `tail` + `dead` (`checkpoint_save`'s `ts` + `dsz`) |
| `mtp_kv` | per cell | the kv parts' combined bytes a cell; one set per drafting conversation (the window's `mkq_`/`mvq_`/`mksc_`/`mvsc_`/`mpooled_`) |

The fixed figures are read off the compiled geometry (`strata/core/compiled_geo.hpp`, set at load by `select()`),
the same source the window itself reads. The header is PURE (ARCH 3): it declares, allocates nothing, touches no
device, reads no environment. It compiles on Linux (it is not Metal-gated) so the test below can pin it.

**Nothing consumes the declaration yet.** Wiring it to the Metal window's conversations - the store saving the
parts, `window_checkpoint_*` and `kv_pools` deleted - is MU-6's store unit, which is behind the P4 split (below).
This is the declaration rule 2 asks for, the foundation that unit builds on; like MU-6a's CudaStep seat it is
landed ahead of its consumer, and says so in its header.

### Part 2 - the test (`engines/qfn/tests/core/metal_state_test.cpp` + the CMake registration, commit 79ed7b1fe)

A CPU-only unit (no device, no engine, no Metal) pinning the declaration: eight parts, the design's names in the
design's order, the per-cell figures (512+512, 16+16, 128/4, `mtp_kv` the kv parts combined, all `Tier::vram`),
and the fixed figures the window's `slot_alloc`/`checkpoint_save` give for **both** shapes the engine runs -
Qwen4-35B-A3B (`gdn` 62,914,560; `conv_hist` 2,949,120; `ple_hist` 294,912; `indexer_tail` 25,600) and
Flash-Next (113,246,208; 4,423,680; 368,640; 30,720) - plus the model.hpp invariant (a part is per cell or
fixed, never both). Registered as a ctest target in the top `CMakeLists.txt`'s `MAYA_BUILD_TESTS` block next to
`mac_facts_test` (MU-5 -> MU-6b), the same pattern as `grow_path_test`/`pause_path_test`.

## Why the other three "Do:" items are blocked here - MU-6's own dependency is not in this tree

The plan's remaining items are not skipped for want of effort; each needs work this tree has not done. The
evidence, from the tree itself:

1. **MU-6 lists its dependency.** ref/PLAN-migration.md / ref/DESIGN-metal-unify.md:405, the MU-6 row: deps
   *"P4 split units (sched/conv)"*, size *"L x2"*. MU-6a was its first half and said so; this is the second half.

2. **The P4 split has not happened.** `docs/dev/P4-SPLIT-MAP.md:3` (the map for splitting QFN's `generate.cpp`
   into the ARCH units): *"**Analysis only - no engine code moves in this job.**"* QFN's host path is still the
   monolithic `engines/qfn/src/program/generate.cpp` (~31K lines) + `verify.cpp`/`prefill.cpp`/`mtp.cpp`; it was
   never split into `sched/`/`conv/`/`model/` units.

3. **"The shared code calls the Model" needs a `models/qfn` Model that does not exist.** DESIGN rule 1: the seam
   and its `#if SAGUARO_GPU_METAL` call sites *"disappear: the shared code calls the Model."* The Model here is
   `saguaro::model::Model` (`include/saguaro/model/model.hpp`), implemented per family under `models/<family>/`.
   `models/` holds `fake`, `glimmer`, `nemochonk` - **no `qfn`**. QFN's engine does not implement or call
   `sm::Model` at all. Deleting the seam's `#if` sites (the plan's item 4) without that Model leaves the Metal
   build with no handoff to the window - the `#if` arms *are* the Metal handoff (verify.cpp:3756 `run`, :4356
   `commit`, :908 `init`, ...). So the deletion is not doable until `models/qfn` exists, which is the P4 split.

4. **"The store saves parts" needs `conv::Store` wired into QFN, which it is not.** `runtime/conv`'s `Store`
   saves any declared `ModelSpec::state` through `mem` copies - so once the parts are declared (part 1 above) the
   store *can* save them. But QFN's Metal conversations do not go through `conv::Store`: a grep for
   `conv::Store`/`conv/store.hpp` over `engines/qfn/` returns nothing (only `runtime/sched/src/host_loop.cpp`
   uses it). QFN saves conversations through its own `conversation_state.cpp` -> `ConversationCheckpoint` -> the
   window's `checkpoint_save`/`restore`. Deleting the window's slots/checkpoints (the plan's item 4, W:1796-1934
   and W:3625-3900) therefore needs `conv::Store` (or an equivalent) wired into QFN's Metal conversation path
   first - MU-6's store unit.

5. **"MetalStep = the window's forward over SeqView/KvView" cannot be built or checked on Linux.** That item moves
   ~2.7K lines of `engines/qfn/metal/src/engine/window.cpp` (the encode/run/run_rows/prompt/MTP chain +
   `prompt_chain.inc`) into a `models/qfn/step_metal.cpp` implementing `sm::Model`'s virtuals over
   runtime-owned `SeqView`/`KvView`. The Metal build is macOS-only; on Linux the most that can be done is
   `tools/check_non_linux.py`'s stub-symbol proxy (it does not compile `window.cpp` here - it SKIPs it for
   `mach-o/dyld.h`). Rewriting the window's state ownership onto runtime-owned views is a behaviour-affecting
   Metal change that cannot be compiled, let alone run, on this box; landing it unverifiable would risk the Mac
   (a scarce gate host) for no proven gain.

So: the declaration (rule 2) is the one MU-6 item that is pure, Linux-checkable and safe to land ahead of its
consumer, and it is landed. The rest waits on the P4 split - a manager sequencing decision (do the P4 split of
QFN's host path first, or rescope MU-6), not something this run can decide or complete.

## Checks run, and their results (all CPU-only, worktree-only)

1. **The new test, standalone build + run - PASS.** `g++ -std=c++20 -O2 -I include -I engines/qfn/include
   -I runtime/exec/include -I runtime/mem/include -I runtime/sample/include
   engines/qfn/tests/core/metal_state_test.cpp -o scratch/metal_state_test` then `./scratch/metal_state_test`
   -> `metal_state_test: OK`, rc 0. (`model.hpp` needs C++20's `std::span`; the test's header comment carries the
   build line.) This is the "Linux CPU build + tests" of the change: the declaration and its test build and pass
   on CPU.

2. **HIP syntax check - rc 0, clean (never deferred).** `python3 tools/hip_syntax_check.py --rocm
   /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
   (the brief's command, the one sanctioned external path): `app 2/2, engines/qfn 264/264, ggml 56/56, models/
   35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 HIP compiles clean for gfx1201`.
   The change adds a header nothing includes yet, so it is not in this set; the set confirms no existing source
   regressed (none was touched).

3. **`check_non_linux` (the tree's macOS build check) - rc 0.** `python3 tools/check_non_linux.py` (no
   `--ggml-dir`, to stay inside the worktree): 34 of 35 sources checked, the Linux and non-Linux worlds compile
   and define the same `strata::` symbols; stub syntax 15 of 17; backend definitions 642 declared / 563 called,
   all defined in every backend. The skips are the documented environmental classes, each named by the tool, not
   hidden: `core/mtp.cpp` + `kernels/cpu/native_expert.cpp` (include `ggml.h`; no llama.cpp checkout was passed -
   MU-6a passed `--ggml-dir` and checked them, this run could not, the checkout living outside the worktree),
   `metal/src/engine/stream.cpp` (Darwin `mincore` spelling), `window.cpp` + `program/generate.cpp` +
   `kernels/cpu/pool.cpp` (Mac-SDK / platform headers this Linux box does not have - the qfn-metal CI job
   compiles them with the real SDK). The change touches none of these sources.

4. **Not run here, and why.** The full CUDA/ninja build and the 370-test CPU ctest suite MU-6a ran need a
   configured build, which needs the ggml checkout (`MAYA_GGML_DIR`); the tree's `third_party/ggml` is
   headers-and-patches only (`ggml-common.h`, no `ggml.h`), and the only full checkout is outside the worktree
   (`/data/llm/toolchains/llama.cpp-3cf03257`), which this run's path rules do not allow it to reference for a
   build. The change cannot regress that suite regardless: it adds a new header that no existing source includes
   and a new test target; no existing source, kernel, or build edge changes (checks 2 and 3 confirm the existing
   sources still compile in both worlds). The full build + ctest is listed for the manager below.

## The Mac card round MU-6 owes - written exactly, as the plan asks (no Mac here)

When MU-6's MetalStep lands (after the P4 split + the store unit), the Mac card round must show, on the Mac's own
beta copy (port 8091+, its own var/sessions), clean build, Qwen4-35B-A3B UD-Q4_K_XL, production config, each with
the build stamp (DESIGN-metal-unify section 8):

- **G1 - greedy-identical on the Mac's fixed set:** short, 32K, 120K, and a picture request; the MetalStep output
  must be greedy-identical to the reference (the window's argmax path, `sample.metal`, and the host re-pick for
  sampled/penalised/biased rows - verify.cpp's `metal_sample`/`metal_sample_rows`).
- **G4 - save -> restart -> restore:** a conversation saved (through the store's parts, once wired), the engine
  restarted, the conversation restored and continued - the declared parts (`kv_q8`, `kv_scale`, `pooled`, `gdn`,
  `conv_hist`, `ple_hist`, `indexer_tail`, `mtp_kv`) round-tripping; the reply continues from the restored state.
- **G3 - throughput:** decode tok/s and the per-window encode ms (`run_ds`) within the design's band (MU-2's
  regression: a lone chat >= 38 tok/s; G3 per batch), and the arena/K/V give-way + regrow behaving (the
  regrow-fix scenario of DESIGN section 4).
- **Plus, for this branch's declaration specifically:** the Metal build with `metal_state_parts()` wired into
  QFN's `ModelSpec::state`, and the **pooled figure reconciled** (below) before the store is trusted to save it.

## GPU / card work left to the manager (none run here)

- The full CUDA sm_75 build + the 370-test CPU ctest suite (needs the ggml checkout; see check 4).
- The 149 GPU-linked ctest entries MU-6a listed (`scratch/gpu-tests.txt` in that branch's tree) and the engine
  binary's first card run.
- The Mac card round above (G1 / G4 / G3) once MU-6's MetalStep + store unit land.
- The Metal build + MetalStep test on the Mac (MU-6a left `step_metal.hpp`/`step_metal.cpp` unbuilt; this branch
  adds `metal_state.hpp`, also unbuilt on the Mac until wired).

## Open questions (for the manager)

1. **The pooled figure - a 4x spread to reconcile before the store is wired.** `step.hpp` (MU-6a, committed) and
   DESIGN rule 2 declare `pooled` as 128 bytes per four cells (32 B/cell). But the window allocates it at
   `4 * (max_cells/4 + 2) * 128` bytes (`slot_alloc`, window.cpp:755 ~ 128 B/cell) and `kv_cell_bytes`
   (window.cpp:3509) counts it 128/cell. This declaration follows `step.hpp`'s committed figure (32/cell) and
   flags the spread in its header. Which figure the QSA kernels actually stride (128/cell, or 128 per 4-cell
   block) decides whether `step.hpp`'s declaration or the window's allocation is the one to correct - it must be
   settled before the store saves `pooled` from the window's buffers, or a saved conversation's pooled rows would
   be the wrong size. (It cannot be settled on Linux: the stride lives in the MSL `qsa` kernels.)
2. **`mtp_kv` as one combined part.** Declared as one per-cell part carrying the kv parts' combined bytes a cell
   (step.hpp: "the same as kv_q8/kv_scale/kPooled, one set per drafting conversation"). Whether the store wants
   it as one part or three (mirroring `kv_q8`/`kv_scale`/`pooled`), and how "one set per drafting conversation"
   maps onto the store's per-conversation part allocation (DRAFT-3), is the store unit's call.
3. **`indexer_tail` covering `tail` + `dead`.** The design names one `indexer_tail` part; the window's checkpoint
   saves the indexer's tail rows (`ts`) and its dead keys (`dsz`) separately. This declaration covers both under
   `indexer_tail`. If the store unit wants `dead` as its own part, the declaration splits.
4. **Sequencing.** MU-6's remaining items need the P4 split of QFN's host path (`models/qfn` Model + the
   sched/conv units) first - a job the tree's own map calls analysis-only and which is far beyond this plan.
   Whether to do that split before resuming MU-6, or to rescope MU-6, is the manager's decision.

## Files changed

- `engines/qfn/include/strata/core/metal_state.hpp` (new) - the declaration.
- `engines/qfn/tests/core/metal_state_test.cpp` (new) - the CPU test.
- `CMakeLists.txt` (modified) - the `metal_state_test` ctest target in the `MAYA_BUILD_TESTS` block.

Commits: `a264fe667` (the declaration), `79ed7b1fe` (the test + registration). This report committed after.