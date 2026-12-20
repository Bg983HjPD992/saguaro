# REPORT-p7-ds4-port-1 - DS4 onto the 1.4 runtime, unit 1 of 3: the family behind models/ds4, the engine's memory through the Ledger

Base: `saguaro/q1-p7-ds4-port-1` from `44f97cb49` (the int-14o tip; the tree carries p7-prep-ds4's design,
`DESIGN-p7-ds4.md`, and the runtime landings int-14o merged). Run: unattended - no questions, no sub-agents, no
`cd`, relative paths only, temp files under `scratch/` only (gitignored), never the GPU (no test binaries that
need a card, no engine, no `nvidia-smi`), commit after each numbered step with named-path `git add` (never
`git add -A`), no `Co-Authored-By`/`Claude-Session`/`Assisted-by` lines, never `git stash`/`pkill -f`/`pgrep -f`.
The plan: `PLAN-p7-ds4-port-1.md` (8 lines - unit 1 of 3: the DS4 Model behind `models/ds4`, the ARCH 3 Model
interface, the engine's own memory through the runtime Ledger with today's DS4 decode/prefill kernels called
unchanged, the old engine path staying the default; checks: CUDA sm_75 + CPU ctest, HIP syntax check,
check_non_linux, env_ban + gen_*; the units 2-3 split written here).

## What I read

- The brief: `PLAN-p7-ds4-port-1.md` (all 8 lines).
- `ref/REPORT-p7-prep-ds4.md` (all - the port's asks, the unit plan, the gates, the open questions Q1-Q9) and
  `DESIGN-p7-ds4.md` (sections 1-2 in full: the 21 pieces' owners, the U1-U4/E1-E2 units with their gates and
  deletion lists; sections 3-5's headings).
- `ref/ARCH-saguaro.md` sections 0, 3 (the Model interface; `models/ds4/ernie/` as a second family at :324-326),
  5 (memory: ledger/planner/loans/HostArena), 17-18 (the engine table; the DS4 mapping rows and the port gate
  block), per the prep report's reading list.
- `REPORT-int-14o.md` (the check records this port reproduces: the build/ctest shapes, the two known environmental
  failures, the HIP/non-linux/env-ban/gen_* outputs).
- The runtime as it is in this tree: `runtime/mem/include/saguaro/mem/` (ledger, planner, broker, evictable,
  host_arena, binding, reconcile, load_overheads, platform_use - verified present), `runtime/conv/include/saguaro/
  conv/claims.hpp` (P3's claims - landed), `runtime/exec/include` (Plan/choose/Comm), `runtime/sample/include`
  (LogitsWindow), `include/saguaro/config/tuning_table_generated.hpp` (`kAnswerReserve`: ds4 = 32768 per
  tuning/ds4.toml:27, D-001).
- `src/ds4` as it is today: `ds4_model.cu`'s allocation sites (`dalloc`/`halloc`/`hmap`/`hfree`, the two central
  teardown loops, `place_experts`, `el_fill`, `~Impl`), `ds4_kernels.cuh:33` (`kv_row_bytes` - the KV arithmetic
  unit 1's declaration re-derives), the engine's load/feed/step API (`ds4_model.cu`'s public surface +
  `ds4_main.cpp`'s use of it), `ds4_elastic.hpp` (the VMM shapes unit 2 moves).
- `models/glimmer/` + `models/nemochonk/` (the family precedents: the CMake shape, the .gitignore treatment).
- `tools/lint/raw_alloc.py` + `tools/lint/raw_alloc_allow.txt` + `tools/test_raw_alloc_lint.py` (the expiring
  list's format, its scan scope - engines/ only - and its test), `tools/hip_syntax_check.py` (the per-target flag
  shapes), `tools/check_non_linux.py`, `tools/check_env_ban.py`, the five `tools/gen_*.py`.
- `.gitignore` (the `/models/*` rule and its nemochonk/fake re-inclusions; glimmer's tracked-but-ignored state).

## What changed (unit 1)

Eight commits, each a named-path `git add`; the tree is additive - `ds4_main.cpp` is untouched, the new path is
registered but nothing in the engine path calls it, the old path stays the default (the plan's "behind the
existing engine path"), and today's DS4 decode/prefill kernels are called byte for byte.

1. **Step 1 - the ARCH 3 Model interface** (`include/saguaro/model/model.hpp`, new): `Status`, `ParallelMode`,
   `DraftKind`, `Tier`, `DeterminismClass`, `LayerRange`, `NumaAffinity`, `Caps`, `StatePart`, `ModelInfo`,
   `WeightGroup`, `ExpertGroup`, `VisionSpec`, `StepShape`, `ScratchView`, `HandleSet`, `SeqView`, `ModelSpec`,
   `Step`, `StepOut`, `class Model` (nested `BindInput{const mem::PlanResult* plan; const exec::Plan* exec;}` +
   `bind/prefill/decode/drafter/tower`), `ModelConfig`, `DescribeFn`, `Factory`, `Family`, and the registry
   (`register_family`/`find_family`/`family_names`). **`models/qfn` does not exist in this tree** (verified: no
   directory, no git history) - the plan says "as models/qfn has it", so the interface was created from scratch
   from ARCH 3's text; every substitution is named at its seat inline (`mem::PlanResult` for ARCH's `mem::Plan` -
   the runtime's bind result type today; `sample::LogitsWindow` reused as the one window; `spec::ModelDrafter` and
   `vision::Tower` forward-named - units 2-3's seats). Pure header, compiles host-only.
2. **Step 2 - the engine's Ledger boundary** (`src/ds4/ds4_mem_route.hpp`, new, namespace `maya::ds4::mem_route`):
   the process `Ledger` over a refusing `ObserverBackend` (the engine keeps its raw calls until units 2-3 route
   them), the ambient owner `Scope` (innermost wins), `track_alloc`/`untrack` (the un-record before the raw free -
   QFN's F2 shape; untracked pointers pass through), `tracked_count`. Pure host C++ (no CUDA/HIP), CPU-testable.
3. **Step 3 - the engine's own memory through the route** (`src/ds4/ds4_model.cu`): `dalloc` records device bytes
   on the card; `halloc`/`hmap` record pinned bytes on their NUMA node (ns_alloc's page rounding accounted);
   `hfree` and the two central teardown loops (`~Impl`'s `d.allocs` loop, the rollback loop) un-record before the
   raw free; `place_experts` opens the experts' scope, `el_fill` the kv scope. The ~48 direct
   `cudaMalloc`/`cudaHostAlloc` sites (the elastic VMM pool, the AR buffers, the helper GPU, the scratch) stay raw
   until units 2-3 - the allowlist entry names them. `maya-ds4` gains the runtime's + the family's include seats.
4. **Steps 4+5 - the family behind `models/ds4/`**: `ds4_spec.hpp` (the `ModelSpec`'s seat: the state parts
   declared - kv, index_keys, rings, the drafter's with it per DRAFT-3; the caps; the compiled `answer_reserve`
   from the table; the KV arithmetic re-derived from the engine's `ds4_kernels.cuh:33` with its source cited -
   `ckv_rb`/`ik_rb`'s shapes, the ratio<=0 no-compressed-source rule; the pack's `ds4.txt` parser; the JSON),
   `ds4_runtime.{hpp,cpp}` (`saguaro::model::ds4::Ds4Model` - the `Model` over today's engine: `bind()` loads it
   as it loads, its memory through the route; `prefill()`/`decode()` call `feed()`/`step_multi()` unchanged),
   `register.cpp` (`register_family("ds4", ...)` - linked into `maya-ds4`, never called yet), the CMake, and the
   two CPU tests (`ds4_spec_test`: the declaration's arithmetic + the fixture ds4.txt; `ds4_mem_route_test`: the
   route's record/un-record pairing). `models/ds4` re-included in `.gitignore` as source (the nemochonk pattern).
5. **Step 6 - the allowlist entry** (`tools/lint/raw_alloc_allow.txt`): `src/ds4/` joins MEM-1's expiring list,
   naming its phase (units 2-3 route the 48 direct sites; the entry leaves at the row's end). The lint's scan
   covers `engines/` only today, so the entry is the port's record until the scan extends (disclosed below).
6. **Step 7 - the plan's checks** (below) + two pre-existing-breakage fixes the checks surfaced (below).

### Commits (newest first)

| Commit | What |
|---|---|
| (next) | this report |
| `bdd5c7527` | step 7 (fix): `tools/hip_syntax_check.py`'s `src/ds4/` variants - the plan's HIP check failed on `src/ds4/ds4_model.cu` after step 3 put the route's include in it; the tool mirrors CMake's targets, and `maya-ds4`'s include dirs gained the runtime's + the family's seats in step 3, so the tool's `src/ds4` case now mirrors the target (the `ds4_iq`/`ds4_lt` case - three targets compile those - stays above it, untouched). Re-run: rc 0, 101/101 + 82/82, 0 FAIL |
| `043bcded7` | step 7 (fix): `tests/ds4_index_score_tc.cu`'s `Case` struct - the port that added the file (`e964f1ab9`) dropped upstream's `edge` member but kept its use, so the target could never compile (EXCLUDE_FROM_ALL; no record's target list had it). Fixed with upstream's line verbatim (`dc6e746a4`: `bool cand, edge = false`); the port's 8 cases keep `edge=false`; upstream's two pushed edge cases NOT restored (flagged below) |
| `73226e1a4` | step 6: the `src/ds4/` raw-alloc allowlist entry (the 48 direct sites named; leaves at the row's end) |
| `45a8810b9` | steps 4+5: the family behind `models/ds4` (spec/runtime/register/tests + CMake + the .gitignore re-inclusion) |
| `5730ed988` | step 3: the engine's memory through the Ledger (dalloc/halloc/hmap record; hfree + the two teardown loops un-record; the owner scopes; maya-ds4's include seats) |
| `9c64bf5ee` | step 2: `src/ds4/ds4_mem_route.hpp` - the engine's Ledger boundary (process Ledger + refusing observer backend, ambient Scope, track_alloc/untrack, the ambient tag; pure host C++) |
| `8de15477e` | step 1: the ARCH 3 Model interface at `include/saguaro/model/model.hpp` (models/qfn absent - created from ARCH 3's text; substitutions named at each seat) |

## Files

Diff `44f97cb49..HEAD` (before this report): 15 files, +1613/-13.

- New: `include/saguaro/model/model.hpp`, `src/ds4/ds4_mem_route.hpp`, `models/ds4/{ds4_spec.hpp,
  ds4_runtime.hpp, ds4_runtime.cpp, register.cpp, CMakeLists.txt}`, `models/ds4/tests/{ds4_spec_test.cpp,
  ds4_mem_route_test.cpp}`.
- Changed: `src/ds4/ds4_model.cu` (the route wiring, +57/-13), `CMakeLists.txt` (maya-ds4's include seats +
  `target_sources` + `add_subdirectory(models/ds4)`), `.gitignore` (models/ds4 re-included),
  `tools/lint/raw_alloc_allow.txt` (the entry), `tests/ds4_index_score_tc.cu` (the pre-existing fix, 1 line),
  `tools/hip_syntax_check.py` (the `src/ds4/` include set, +3).
- `REPORT-p7-ds4-port-1.md` - this file (`git add -f`: the shared `info/exclude` names it, the prep report's
  precedent; `REPORT-int-14o.md` is not named - the exclude's naming is per-file).
- `scratch/` working files (the classifier, the test lists, the build/ctest logs) - untracked, gitignored.
- No other file touched. `serve/qfn_engine.py` never edited (the rule); no `engines/` file touched.

## The plan's checks (all CPU-only, one at a time, under nice; logs under scratch/)

Configure (the line that works in this tree): `cmake -G Ninja
-DCMAKE_MAKE_PROGRAM=/opt/llm/saguaro/.venv/bin/ninja -S . -B scratch/build-p7ds4 -DCMAKE_BUILD_TYPE=Release
-DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=ON -DMAYA_BUILD_TESTS=ON
-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCUDAToolkit_ROOT=/usr/local/cuda-13.1
-DMAYA_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257 -DSAGUARO_QFN=ON
-DSAGUARO_QFN_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257` - rc 0.

1. **CUDA sm_75 build** - the default graph: 779 targets, rc 0, 0 errors (`scratch/build.log`). The 171 warnings
   in the log are all pre-existing and in other engines (mm3/hy4/kernels/core) - none in any file this port
   touched or added (verified by grepping the log per-path). Then every ctest-registered test binary: 183 were
   missing after the default graph (EXCLUDE_FROM_ALL); 170 buildable targets built rc 0
   (`scratch/build-tests.log`, `-k 20`), plus the 3 variant binaries the ctest names differ from the target names
   (`ple_reader_test`, `ple_reader_stress_test`, `nvfp4_avx512_parity` - int-14o's describe-binary miss, same
   shape) and the fixed `ds4_index_score_tc` (builds clean, first time ever). The two qfn dflash2 benches stay
   broken - pre-existing, out of scope (below).
2. **CPU ctest** - 523 entries registered in the tree (int-14o: 521; +2 this port's tests). ldd classification
   (`scratch/classify_cpu_tests.py`, the int-14o method): 374 CPU (371 binaries + 3 script tests) + 149 GPU-linked
   left to the manager (the same 149 int-14o recorded). Serial run, the cards hidden (`CUDA_VISIBLE_DEVICES=`),
   `TMPDIR` under `scratch/` (`scratch/ctest-cpu.log`): first run 369/374 - the 3 "Not Run" were the variant-binary
   misses above (built; re-run 3/3 passed, 56.17 s), and the 2 failures are the known environmental ones int-14o
   recorded, neither this port's: `mm3_lane_test` (ILLEGAL - SIGILL in 0.02 s; the test compiles `-mavx2 -mfma
   -mf16c` unconditionally and this E5-2660 v2 has no AVX2) and `ggml_tq_overlay` (the CMake 3.31.6 script-mode
   error - "CONFIGURE_DEPENDS is invalid for script and find package modes" at
   `engines/qfn/cmake/strata_ggml_tq_overlay.cmake:73`). **Final tally: 372 of 374 passed (99%)**, the two new
   tests (`ds4_spec_test`, `ds4_mem_route_test` - ctest #235/#236) green in the run. No test weakened or skipped.
3. **HIP syntax check** - first run rc 1, 1 FAIL: `src/ds4/ds4_model.cu` - step 3's route include
   (`ds4_mem_route.hpp` -> `saguaro/mem/backend.hpp`) needs `runtime/mem/include`, and the tool's `src/ds4/`
   include set predated step 3 (the tool mirrors CMake's targets - `maya-ds4`'s seats grew in step 3). Fixed the
   tool (committed `bdd5c7527`; the `ds4_iq`/`ds4_lt` three-target case untouched). Re-run of the plan's command
   (`python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
   /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`, under nice): **rc 0 - "src/ 101 of 101,
   engines/qfn 82 of 82 HIP compiles clean for gfx1201", 0 FAIL** - the same shape int-14o recorded.
4. **check_non_linux** - rc 0. Default run: "32 of 33 source(s) checked, 1 skipped" (the skip is `mtp.cpp`'s
   ggml.h needing a llama.cpp checkout at the default location). With `--ggml-dir
   /data/llm/toolchains/llama.cpp-3cf03257`: **"33 of 33 source(s) checked"** - int-14o's shape. Backend
   definitions: 642 entry points declared, 564 called, all defined in every backend (CUDA, HIP, Metal).
5. **check_env_ban** - rc 0: "3126 reads, all in the allowlist (2275 pairs)" - the same shape int-14o recorded.
   Unit 1 adds **no env reads anywhere** (deliberate: the new path is registered but never called; the env-switch
   table and `check_env_ban`'s inventory stay untouched).
6. **The five gen_\* --check** - all rc 0 (`scratch/gen_*.log`): `gen_env_switch_table`, `gen_kernel_registry`,
   `gen_region_map`, `gen_settings_doc`, `gen_tuning_table`.
7. **The raw-alloc lint** (the step 6 entry's own verification): `tools/lint/raw_alloc.py` rc 0;
   `tools/test_raw_alloc_lint.py` 8/8 OK (the entry parses; no `engines/qfn` prefix; the repo scan - engines/ only
   - unaffected).

## Pre-existing breakage found (two fixed, one left, one noted)

- **Fixed - `tests/ds4_index_score_tc.cu`** (`043bcded7`): the port that added the file (`e964f1ab9`, upstream
  `7f1b17da2` #801) dropped upstream's `edge` member from `struct Case` but kept its use at line 50 (`cs.edge`
  writes the 0-2 scale bytes for the edge cases), so the target could never compile. It is EXCLUDE_FROM_ALL and no
  record's target list had it - int-14o's 490-binary extraction missed it too; this port's full-graph build of the
  plan's check surfaced it. Fixed with upstream's line verbatim (`dc6e746a4`: `bool cand, edge = false`); the
  port's 8 cases keep `edge=false` via the aggregate default. **Upstream's two pushed edge cases
  (`Case{20000, 6, false, true}`, `Case{20000, 1, true, true}`) were NOT restored** - the port replaced them with
  its own case list; whether to restore them is the manager's (the test needs a card to run either way).
- **Fixed - `tools/hip_syntax_check.py`** (`bdd5c7527`): the `src/ds4/` include set now mirrors `maya-ds4`'s
  target (step 3 grew the target's seats). Disclosed because it is a tool change, not a plan step.
- **Left - `engines/qfn`'s `dflash2_bw_bench` + `dflash2_launch_bench`**: since p2-route-allocs (`99c2709aa`) added
  `#include "strata/core/mem_route.hpp"` to every rewritten file, the two `.cu` benches cannot find
  `strata/core/mem_route.hpp` - their targets' include dirs are `${_strata_gpu_include_directories}` (the CUDA
  toolkit's), not `engines/qfn/include` where the header lives. Pre-existing (my diff touches no `engines/` file),
  not ctest-registered, not in the default build, not in int-14o's list - out of scope for a DS4 port; flagged for
  the manager / qfn's owner.
- **Noted - `models/glimmer`** is tracked but pattern-ignored (`.gitignore:36` `/models/*` has no glimmer
  negation - it was force-added at `637fb7113`). Pre-existing; I re-included `models/ds4` the nemochonk way (a
  negation line) rather than force-adding; the glimmer cleanup (adding its negation) is not mine to make.

## The unit split for units 2-3 (the plan's ask)

The design planned 4 DS4 units (U1-U4) + 2 ERNIE (E1-E2), ~36.5-47 h against the row's L x3 / 24-35 h - flagged as
its open question Q1 (absorb / PLAN-UPDATE / defer E2; the manager's call). This port's brief says unit 1 of 3;
unit 1 landed the declaration half of the design's U1 (the family + the Ledger boundary + the registration) plus
the allowlist entry. The remaining work folds into two units as follows - the design's deletion lists and gates
carry over verbatim (DESIGN-p7-ds4.md section 2); the entry condition for the whole remainder (P3's
claims/Broker/conv-KV/loans/Evictables) is **met in this tree** (verified: `runtime/conv/.../claims.hpp`,
`runtime/mem/.../{broker,ledger,planner,evictable,host_arena}.hpp` - the prep base lacked them; the landings
between prep and this port brought them).

**Unit 2 (L, the design's U1 remainder + U2, ~12-16 h) - "every allocation owned, the plan decides the sizes;
conv-owned K/V":**
- The 48 direct `cudaMalloc`/`cudaHostAlloc` sites through the route; the VMM call shapes (`ds4_elastic.hpp`'s
  driver-entry and hipMem forms) move into mem/'s backend - **the raw-alloc allowlist entry leaves at this unit's
  exit** (MEM-1).
- Planner-sized bind: `Model::bind` takes the planner's sized result (the elastic pool + the expert RAM tier sized
  by the planner - replaces `ELASTIC_BUDGET_MB`/`RAM_TIER` sizing); `--describe`/`--plan` for the DS4 ModelSpec
  (must(d) incl. the vision peak D-031, must(h,node) incl. NUMA staging + the lend shadow, guar at the production
  configs; `answer_reserve` 32768 from `tuning/ds4.toml:27` per D-001); `DS4_NUMA_STAGE`'s staging becomes the
  HostArena `staging` owner in must(h,node).
- Named overheads at load (MEM-3: the driver delta, cuBLAS/hipBLASLt workspace, graph pools, NCCL for EP/TP).
- Conv-owned K/V (the design's U2): the elastic pool's granule machinery becomes ledger VA reservations +
  `Broker::grow` inside the claim; conversation state chunks carry `kv/conv` tags; rows bound at admission/resume
  per the P2.5 verdict; admission gives claims and never refuses (the wait path becomes heartbeats SCHED-11; the
  solo refusal and the end-an-answer give-way become pauses via the park path LIFE-8); the 120 s hold + LRU victim
  order become MEM-7 ranks 3/6 at `recent_s`; surplus give-back becomes `Broker::settle`/`regrow`; the reader's
  growth goes through the Broker queue.
- Deletes (the design's U1+U2 lists): the allowlist entry; `SAGUARO_DS4_NUMA_STAGE`/`_NUMA_BALANCE`/
  `_ELASTIC_BUDGET_MB`/`_RAM_TIER`/`_APU_DEDICATED_GB`/`_COMMIT_CAP_GB`/`_HOST_FREE`/`_REQUIRE_ALL_RAM`;
  `ds4_elastic.hpp` (both backends - mem/ owns VMM); `ELASTIC_CONV`/`_CONV_MB`/`_CONV_TOKENS`/`_HOLD_S`/`_TAKE`/
  `_KEEP`/`_CHECK_ELASTIC`; the refusal texts (ds4_main.cpp:2415-2420, 3055-3061); `el_room`/`el_idle_victim`/
  `el_release`/`el_give_back_surplus`; `DBG_TAKE_*`/`DBG_GIVEWAY_AT`; `SLOT_ID_ENGINE`; the load-time free-RAM
  probes.
- Gates: GS + GM (the DS4 row incl. the 1M step - CTX-4 pending P7) + G2 short KL + G3 (decode 1/2/4 per chat +
  8K/32K reads at the 1214+xs2 row; nothing slower beyond noise) on mangonel 4xT4; mortar 9070 build + GM;
  **decode during a 32K read**; the L1 tests on the fakes (two growing conversations to exhaustion with the
  equal-rank break, parked resume with no duplicate token, no refusal path).

**Unit 3 (L->M-L, the design's U3 + U4 + E1, ~13-18 h) - "expert tails, reader, drafter, store, wire; the family
becomes the engine":**
- Expert tails (U3): `el_take_solo/group/for` + `el_ram_*` become `experts::Residency` as an Evictable (rank 7),
  released at the quiet points (`saguaro_quiet_wait_seconds` measured there - the take's ~0.6 s worst case);
  taken experts' home = host, compute from the RAM tier or the file exactly as today (never refused - RULE);
  `el_ram_reserve` becomes planner RAM-tier sizing; borrow/lend-shadow/fat-lent become the MEM-12 loan (lender
  `scratch.read`, borrower `experts_vram`, reclaimed at read start) + the `experts_ram.shadow` host owner in
  must(h,node) + the ResidencyView-keyed kernel choice; the read-help buffers' sizing joins the planner's
  must(d) scratch.read.
- Reader, drafter, store, wire (U4): the bg reader thread + gate become the ReadPipeline `reader[r]` (the
  interleave knobs become tuning rows); the DSpark/suffix/markov drafter registers through `Model::drafter()` with
  its state a declared StatePart (DRAFT-3 - unit 1's declaration already reserves the drafter's parts) and its
  VRAM experts under Residency; the slot machinery becomes `conv::Store` (the SessionDir shape; the prefix cache
  folds into PrefixIndex/LIFE-I5); the engine speaks wire 3 with the LegacyDriver seam retired for this engine;
  the solo loop (`while (!multi)`, ds4_main.cpp:2391-2589) is deleted with SCHED-1 (the lone-chat speed is
  SCHED-2's, gated); watchdog/trace knobs go to OBS-2/3 events; Turbo moves under the registry (P6's is in).
- ERNIE E1 (the row is "DS4 + ERNIE"): `models/ds4/ernie/` as a second family sharing DS4's layers (ARCH
  3:324-326) - the `Geo::ernie` model branches, the ERNIE kernel section (ds4_kernels.cu:6313-6844), the arch
  detection, pack_ernie55.py + the serve side move to the family files; `--tp` > 1 stays refused as a
  plan/validity check; `ERNIE_CHUNKS`/`ERNIE_HEAD_Q8` become family tuning rows (the Q8 head is a DET-1-class
  documented trade). **E2 (the ERNIE_RX helper GPU onto the plan) deferred to P9** per the prep's Q2 unless the
  manager says otherwise - until then the helper's allocations stay off-ledger, named in the release notes.
- **The flip**: the engine path calls the registered family (`find_family("ds4")`) instead of the direct engine
  load. Unit 1 registered the family but nothing calls it; the old path stays the default until this unit's card
  gates pass (the plan: G2/G3 at the DS4 1214 + xs2 row, GM, decode during a 32K read - the manager's).
- Deletes (the design's U3+U4+E1 lists): `ds4_borrow.hpp` + the tail/borrow/lend-shadow machinery; `BORROW`/
  `LEND_SHADOW`/`FAT_LENT`/`EXL3_LEND`/`TP_BORROW`/`PROMPT_KEEP_LEND`/`CHECK_LEND`/`CHECK_SWAPS`/`FAT_PIECE`/
  `FAT_RING`/`FAT_ROWS`/`COPY_SWAP*`; the solo loop; the slot table + BgWriter wiring + `SLOT_DIR`/`_KEEP`/`_DAYS`/
  `_GB`/`_BG`/`_CAP`/`_MIN`/`_SLOT_RAM_GB`; `DISK_SKIP_*` (6); `PREFIX_GB`/`_KEEP`/`_MIN`; `RESTORE_TAIL`/`_AUTO`/
  `_KEEP_EARLY`; `READERS`; `READER`/`_READER_MIN`/`_READER_PIECE_TOKENS`/`_READ_HELP*`; `WATCHDOG_S`; `TIMER_MS`;
  `SELF_ANSWER`; `SERVE_DUMP`; the `ernie` branches from the shared DS4 layers; `ERNIE_CHUNKS`/`ERNIE_HEAD_Q8`/
  `ERNIE_SYNC`; the GEN/STOP/PAUSE handling for this engine (the shared line-protocol deletion lands at P7's end).
- Gates: GS + G2 + G3 (incl. lone chat at solo speed from every origin + TTFT under load) + GM + G4 (save ->
  restart -> restore, ranks, the 1M smoke, the exit within budget, a give-way mid-read hands back correctly) + the
  wire replay/retransmission tests on the fakes; ERNIE's parity reference (`ref_ernie55.py`: layer 0 to 1e-4
  relative, median logits KL 0.008-0.012, docs/ERNIE55.md section 5).
- The per-engine exit list (PLAN-migration.md:284-290) applies at the row's end: the parity matrix row no cell
  worse, the Windows (clang-cl) build, the raw-alloc allowlist entry removed (unit 2), the per-model kernel copies
  on `saguaro_kernel_variants` or templates, the Windows support level in docs.

Hour accounting: unit 1 (landed) + units 2-3 above ≈ the design's U1+U2+U3+U4+E1 ≈ 33-47 h against the row's
24-35 h - the design's Q1 stands (the absorb-shaped proposal above defers E2; PLAN-UPDATE or a further deferral is
the manager's call, not this report's).

## GPU / card work left to the manager (none run here)

- **The 149 GPU-linked ctest tests** (ldd classification; regenerate with `scratch/classify_cpu_tests.py` ->
  `scratch/gpu-tests.txt` - `scratch/` is gitignored).
- **`ds4_index_score_tc` on a card** (compiles for the first time with this port's fix; `DS4_INDEX_TC=1`, the
  sm_75 case per its header - `DS4_INDEX_TC_SM75=2` for every case on compute capability 7.5).
- **The clean stamped build re-measure of both DS4 PERF-3 rows before the first A/B** (PERF-8; the prep's Q6 -
  both rows are marked "re-measure on a clean stamped build"; ARCH 21 lists the clean EP-branch measurement as a
  pending input; SPEC:231 says it is being measured). Owed before unit 2's G3.
- **The row's gates per unit**: GS (stamp/clean); G2 (KL - DS4 is E1 placement-variant, <= 1.5x the base-vs-base
  floor, SPEC:151); G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K reads, TTFT under load;
  clock-locked, interleaved, 2 loads per arm; ERNIE rides the same row); GM (VER-4: 200K + max_context + restores +
  two long + the impossible config + the per-release 1M saved file - CTX-4 pending P7); **decode during a 32K
  read** (the row's own gate, ARCH 18:1145-1149); G4 where behaviour moves.
- The engine itself has never been run in this port (no GPU work; the family is registered but never called - the
  old path is the default, today's kernels byte for byte).

## Open questions for the manager

1. **Q1 carried (the design's)**: the unit count vs the row - the split above is the absorb-shaped proposal
   (units 2-3 carry U1-remainder+U2+U3+U4+E1, E2 deferred); PLAN-UPDATE or a further deferral is the manager's.
2. **Q2 carried**: E2 (the ERNIE_RX helper GPU onto the plan) - deferred to P9's ExpertHome, or in P7? Until
   decided, the helper's allocations stay off-ledger (the allowlist entry's phase line names them).
3. **The raw-alloc lint's scan scope**: it covers `engines/` only, so the `src/ds4/` entry is declarative. Extend
   the scan to `src/` (it would name the other src/ engines' phases too - the sibling ports' rows)?
4. **The dflash2 bench breakage** (qfn's territory, above): who fixes, and when? (Two lines of CMake - the
   benches' targets need `engines/qfn/include` - but it is not this port's to make.)
5. **`ds4_index_score_tc`'s edge cases**: restore upstream's two pushed edge cases (the port dropped them), or keep
   the port's 8? (The fix restored only the member, so the file compiles; the cases are a coverage call.)
6. **`models/glimmer`'s tracked-but-ignored state**: add the `.gitignore` negation (the cleanup) or leave?
7. **spec.lock**: CTX-4 (1M per engine) and DET-1 (exact math) are `pending: P7` - units 2-3 owe them (the 1M step
   is U2's gate; DET-1 rides the ERNIE Q8-head row).
8. **The clean-build re-measure** (Q6) before unit 2's first A/B - owed by the manager (cards).

## Disclosures

- **`models/qfn` does not exist in this tree** (the plan says "as models/qfn has it"): the ARCH 3 interface was
  created from scratch at `include/saguaro/model/model.hpp` from ARCH 3's text; every substitution is named at its
  seat inline (`mem::PlanResult` for `mem::Plan`, `sample::LogitsWindow` reused, `spec::ModelDrafter`/`vision::
  Tower` forward-named for units 2-3).
- **The Ledger routing is observe-only** (the MEM-1/P2 pattern): the engine keeps its raw calls; `dalloc`/
  `halloc`/`hmap` record, `hfree` + the two central teardown loops un-record before the raw free (F2's shape);
  untracked pointers pass through; the ~48 direct sites stay raw under the allowlist entry. No admission change,
  no behaviour change.
- **Unit 1 adds no env reads anywhere** (deliberate: `check_env_ban` + `gen_env_switch_table` stay untouched; the
  new path is registered but never called).
- **The raw-alloc entry is declarative** (the lint scans `engines/` only - open question 3).
- **`models/glimmer`** is tracked but pattern-ignored (pre-existing); `models/ds4` re-included the nemochonk way.
- **Two pre-existing fixes are in this port's commits** (`ds4_index_score_tc.cu`, `hip_syntax_check.py`) - minimal,
  upstream-cited, disclosed above; neither was a plan step.
- **The 2 ctest failures are the known environmental ones** int-14o recorded (mm3_lane_test's unconditional
  -mavx2 on a no-AVX2 host; ggml_tq_overlay's CMake script-mode error) - not this port's, neither fixed here.
- **`scratch/` working files** (the classifier, the test lists, the build/ctest/HIP logs) are untracked
  (gitignored); the report cites them as the run's evidence.
- **This report is committed with `git add -f`** - the shared `info/exclude` names it (the prep report's
  precedent); the tracking status is the deviation, the content is the plan's report.

## Rules checked

No SPEC rule was changed (the diff adds the family + the interface + the route; it changes no rule's behaviour -
the new path is registered but never called, the old path is the default). The rules the unit implements / cites:
MEM-1/3/6/7/8/9/12, CTX-1/3/4 (pending P7), DRAFT-3, LIFE-8, SCHED-1/2/11, OBS-2/3, CFG-1..5, PERF-3/7/8, DET-1
(pending P7), VER-4 (`ref/SPEC-saguaro.md`); D-001/025/027/031 (`ref/DECISIONS.md`); the P7 row + the per-engine
exit list (`ref/PLAN-migration.md:277,284-290`). The gates G2/G3/G4/GM/GS are as `ref/PLAN-migration.md` defines
them. Run rules: no GPU/engine/`nvidia-smi`; worktree containment; relative paths (the toolchain paths are the
plan's and the checks' own); named-path commits, never `git add -A`; no `cd`, no `git stash`, no `pkill -f`/
`pgrep -f`; `scratch/` for every temp file (gitignored); no sub-agents; no questions asked; no `Co-Authored-By`/
`Claude-Session`/`Assisted-by` lines; `serve/qfn_engine.py` never edited (the rule); no `engines/` file touched.