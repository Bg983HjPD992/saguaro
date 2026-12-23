# REVIEW-RESULT-qfn-mu6b-metal-step

VERDICT: FIX-FIRST

Read-only review of `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (3 commits: `a264fe667` the
declaration, `79ed7b1fe` the test + CMake registration, `fac341cb8` the report; 4 files +463, no deletions)
against PLAN-qfn-mu6b-metal-step.md and REPORT-qfn-mu6b-metal-step.md. The diff is small and clean: a pure header
declaring the eight state parts, its CPU test, and the test's ctest registration. No correctness bug found in it.
The verdict is FIX-FIRST on plan conformance, not on code quality: the plan's "Do:" list has four items and the
branch delivers one of them ("declare the state parts"); the other three (MetalStep over runtime-owned
SeqView/KvView, the store saves the parts, deleting the seam's ~64 `#if` sites + the window's own
slots/checkpoints) are missing. The brief is binding on this: "Any required item missing or 'deferred' by the
coder is FIX-FIRST, never MERGE / MERGE-WITH-NITS, whatever the reason given." The coder's reason - the items
depend on the P4 split (models/qfn Model + sched/conv units), which this tree has not done, and the Metal build
cannot be compiled on this Linux box - is verified real below, but it is a scope/sequencing decision only the
manager can make, so ./BLOCKED.md is written alongside this review.

## What I verified first-hand (CPU-only, worktree-only, no GPU, no engine, no nvidia-smi)

1. **The new test builds and passes, standalone and under ctest.** The report's exact build line
   (`g++ -std=c++20 -O2 -I include -I engines/qfn/include -I runtime/exec/include -I runtime/mem/include
   -I runtime/sample/include engines/qfn/tests/core/metal_state_test.cpp -o scratch/metal_state_test`) ->
   `metal_state_test: OK`, rc 0. Under a real CUDA configure (below), `ctest -R "^metal_state_test$"` -> Passed.
2. **HIP syntax check - rc 0, clean (never deferred).** `python3 tools/hip_syntax_check.py --rocm
   /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` ->
   `app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/
   75/75, tools/ 2/2 HIP compiles clean for gfx1201` - identical to the report's result (log: scratch/hip-check.log).
3. **`check_non_linux` (the tree's macOS build check) - rc 0**, as the report says: 34 of 35 sources, the skips
   the documented environmental classes (ggml.h include without a checkout, Mac-SDK/platform headers), backend
   definitions 642 declared / 563 called, all defined in every backend (log: scratch/check-non-linux.log).
4. **CUDA build - rc 0.** Configured the tree for real: `cmake -S . -B scratch/cuda-build -G Ninja
   -DCMAKE_BUILD_TYPE=Release -DMAYA_ENABLE_CUDA=ON -DMAYA_BUILD_TESTS=ON -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc
   -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257
   -DSAGUARO_QFN_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257 -DSAGUARO_QFN=ON` (the report's "needs a ggml
   checkout" claim is true of `third_party/ggml`, which is headers-and-patches only, but the toolchain checkout the
   brief sanctions for the HIP check configures fine) -> configure rc 0, `ninja -j 16` all targets rc 0 (920
   targets, CUDA 13.1 nvcc, sm_75; logs: scratch/cuda-configure.log, scratch/cuda-build-all.log). The one warning
   in the whole build is the diff's own: metal_state_test.cpp:8 `-Wcomment` (below). The report's check 4 ("not run
   here") was therefore over-cautious - the CUDA build was reachable and I ran it - but it cannot change the
   verdict: no source outside the diff moved.
5. **The report's blocking claims, checked against the tree (all true).** `models/` holds `fake`, `glimmer`,
   `nemochonk` - no `qfn` (the `sm::Model` the seam's `#if` arms hand off to does not exist);
   `docs/dev/P4-SPLIT-MAP.md:3` says "Analysis only - no engine code moves in this job" and generate.cpp is still
   monolithic; the MU-6 row of ref/DESIGN-metal-unify.md:405 lists deps "P4 split units (sched/conv)"; a grep for
   `conv::Store`/`conv/store` over `engines/qfn/` returns nothing (only runtime/sched + runtime/conv itself) - the
   store is not wired into QFN; the seam's `#if SAGUARO_GPU_METAL` sites are real and numerous (verify.cpp 18,
   mtp.cpp 22, conversation_snapshot.cpp 12, conversation_state.cpp 7, prefill.cpp 5, session.cpp 3,
   session_identity.cpp 1 = 68 across the plan's named files, "~64" as the plan says); window.cpp's figures the
   header transcribes check out (`slot_alloc` at :731 with `gst` 4*128*HV*128 at :742, the pooled alloc at :755,
   `kv_cell_bytes` at :3509, `checkpoint_save` at :1878).
6. **The declaration's figures check out arithmetically.** `compiled_geo.hpp`'s `select()`: Qwen4 -> kLayers 40,
   kQsaLayers 10, kGdnLayers 30, kVHeads 32, kC 2*128*16+128*32 = 8192, kHCD 4*2048 = 8192 -> gdn 62,914,560,
   conv_hist 2,949,120, ple_hist 294,912, indexer_tail 25,600; Flash-Next -> 12/36, kVHeads 48, kC 10240, kHCD
   10240 -> 113,246,208 / 4,423,680 / 368,640 / 30,720. All eight match the test's pins, and the eight names and
   their order match ref/DESIGN-metal-unify.md:128-135 exactly. `step.hpp`'s `state_part_bytes_per_cell` is 512+512,
   16+16, 128/4 as declared.

## Plan conformance

Every item the PLAN (and the binding refs it names: ref/PLAN-migration.md P4 item 3, ref/DESIGN-metal-unify.md
section 2 rule 2 + the MU-6 row, ref/DECISIONS-ken-metal-unify.md) requires:

| # | Plan item | Status |
|---|---|---|
| 1 | MetalStep = the window's forward + prompt_chain.inc over runtime-owned SeqView/KvView | missing (coder: blocked - Metal-only build cannot be compiled on Linux, and the handoff needs the P4 split's models/qfn Model; verified both) |
| 2 | Declare the state parts (DESIGN section 2 rule 2) | done (`a264fe667`: engines/qfn/include/strata/core/metal_state.hpp; verified against DESIGN-metal-unify.md:128-135 and step.hpp) |
| 3 | The store saves parts | missing (coder: blocked - conv::Store is not wired into QFN's conversation path; verified) |
| 4 | Delete the seam's ~64 #if sites in verify/prefill/mtp/session/conversation_*.cpp | missing (coder: blocked - the #if arms are the Metal handoff; deleting them needs models/qfn, which is the P4 split; verified: no models/qfn, 68 sites present) |
| 5 | Delete the window's own slots/checkpoints (W:1796-1934, :3625-3900) | missing (same blocker as 3-4; window.cpp untouched) |
| 6 | Linux CPU build + tests | done (verified: standalone build+run rc 0; CUDA configure + all-targets ninja rc 0; ctest metal_state_test Passed) |
| 7 | The macOS build check that exists in the tree | done (verified: check_non_linux rc 0, 34/35, documented skips) |
| 8 | No Mac here: write exactly what the Mac card round must show - G1 on the fixed set, G4 save->restart->restore, G3 | done (REPORT "The Mac card round MU-6 owes" section: G1 short/32K/120K/picture greedy-identical, G4 round-trip of the eight declared parts, G3 tok/s + encode ms + give-way/regrow, plus the pooled-figure reconciliation) |
| 9 | Commit per part; REPORT | done (`a264fe667`, `79ed7b1fe`, report `fac341cb8`; named-path commits, no attribution lines) |
| 10 | Push | not applicable - the manager's job (REVIEW-BRIEF 12-20); the commits are on the local branch |

Items 1, 3, 4, 5 missing -> FIX-FIRST (VER-6). The missing items are not the coder's to complete: they need the
P4 split of QFN's host path (a job the tree's own map calls analysis-only) and/or a Metal build this box cannot
run - a scope/sequencing decision for the manager. ./BLOCKED.md says so.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent - no plans/ dir; the diff adds no
runtime/engine/spec surface: one pure declaration header nothing includes yet, its CPU test, and the test's ctest
registration).

## Findings by severity

### Blockers (the FIX-FIRST ground - all four are the same scope decision, see BLOCKED.md)

- B1. Plan items 1/3/4/5 above: the MetalStep itself, the store saving the parts, and the two deletions are not
  done on this branch. Verified not skippable-as-done: the seam's `#if` sites are still in the tree (68 across the
  named files), window.cpp's slots/checkpoints are intact, and no `models/qfn` exists. The coder's evidence for
  why they cannot land here (P4-SPLIT-MAP analysis-only; no sm::Model for QFN; conv::Store unwired; Metal
  uncompilable on Linux) all check out - this is a real blocker, not effort withheld - but per the brief a missing
  required item is FIX-FIRST whatever the reason, and the reason is a manager scope decision (do the P4 split
  first, or rescope MU-6).

### Correctness

- None found in the diff. The declaration is pure (allocates nothing, no device, no environment), every
  `saguaro::model::StatePart` field it sets has a default (model.hpp:88-104, LayerRange defaults to {0,0} so the
  fixed parts' empty `layers` are defined), the per-cell/fixed split follows model.hpp's invariant, and the figures
  are pinned for both shapes the engine runs. Nothing consumes the header yet, so no behaviour with the feature
  OFF can change - byte-identical paths hold trivially (the diff adds files and one ctest target; no existing
  source, kernel, or build edge moves).

### Nits (non-blocking; fix at the coder's next touch)

- N1. engines/qfn/tests/core/metal_state_test.cpp:8 - the build-line comment's trailing `\` continues the `//`
  comment, and the tree's `maya_warnings` set flags it: the only warning in the whole 920-target CUDA build
  (`-Wcomment: multi-line comment`). Harmless, but it is the diff's own noise in an otherwise clean build.
- N2. engines/qfn/tests/core/metal_state_test.cpp:1 - the header comment names the file
  `engines/qfn/src/core/metal_state_test.cpp`; the file is `engines/qfn/tests/core/metal_state_test.cpp`.
- N3. REPORT check 4 says the full CUDA build "needs ... the ggml checkout ... outside the worktree, which this
  run's path rules do not allow it to reference for a build" - the toolchain checkout the brief itself sanctions
  for the HIP check (`--ggml /data/llm/toolchains/llama.cpp-3cf03257`) configures the CUDA build fine (I ran it,
  rc 0). The report understates what was reachable; it changes no verdict.

### Flagged by the coder, correctly, for the manager (not defects of this branch)

- The `pooled` figure: step.hpp/DESIGN say 128 bytes per four cells (32/cell), the window allocates and counts it
  ~128/cell (window.cpp:755, :3509) - a 4x spread the declaration follows step.hpp on and flags
  (metal_state.hpp:84-88). It must be settled (the stride lives in the MSL qsa kernels) before the store saves
  `pooled`, or a saved conversation's pooled rows would be the wrong size. Right call to land the declaration on
  the committed figure and flag it.
- `mtp_kv` as one combined part (1088 B/cell) vs three; `indexer_tail` covering `tail` + `dead` - both are store-
  unit calls, flagged as open questions. Fine as declarations.

## GPU / card work left to the manager (none run here; no test binaries touched a GPU)

- The 149 GPU-linked ctest entries MU-6a listed and the engine binary's first card run.
- The Mac card round the REPORT writes out (G1 / G4 / G3), once MetalStep + the store unit land, including the
  pooled-figure reconciliation.
- The Metal build + MetalStep test on the Mac (MU-6a's step_metal.{hpp,cpp} and this branch's metal_state.hpp are
  both unbuilt on the Mac until wired).
- (The full CUDA sm_75 build and the CPU ctest of the new target are NOT owed - I ran both, rc 0 / Passed. The
  370-test full CPU ctest suite was not re-run: the diff touches no existing test or source, the all-targets build
  and the HIP/check_non_linux sweeps cover compilation of everything the diff could regress.)

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent - no plans/ dir; no runtime/engine/spec
surface added by the diff).