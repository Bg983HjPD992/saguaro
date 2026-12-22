# REPORT-p7-hy4-port-1 - Hy4 onto the 1.4 runtime, unit 1 of the row: the family behind models/hy4, the engine's memory through the Ledger

Base: `saguaro/q1-p7-hy4-port-1` from `ca9a857fb` (the int-14q tip). Run: unattended - no questions, no sub-agents,
no `cd`, relative paths only, temp files under `scratch/` only (gitignored), never the GPU (no test binary that
needs a card, no engine, no `nvidia-smi`), commit after each numbered step with named-path `git add` (never
`git add -A`), no `Co-Authored-By`/`Claude-Session`/`Assisted-by` lines, never `git stash`/`pkill -f`/`pgrep -f`.
The plan: `PLAN-p7-hy4-port-1.md` (11 lines - the FIRST unit of `ref/DESIGN-p7-mm3-hy4.md`'s Hy4 row only: the
Hy4 Model behind `models/hy4` - bind + state parts declared + register, the engine's own memory through the
runtime's Ledger/route, today's kernels called unchanged, the old engine path still the default; the model
interface taken as-is from `a2a003652` on `saguaro/q1-gl1-1-model`, NOT written anew; checks: CUDA sm_75 + CPU
ctest, HIP syntax check, check_non_linux, env_ban + gen_*, raw-alloc lint + its test; no card time; the
remaining-units split written here). `ref/REPORT-p7-ds4-port-1.md` is the shape followed (mem route, raw-alloc
allowlist entry, CPU tests).

## What I read

- The brief: `PLAN-p7-hy4-port-1.md` (all 11 lines) and `ref/DESIGN-p7-mm3-hy4.md`'s Hy4 section (Hy4 - Hy4.1's
  runtime-relevant pieces, Hy4.2's units, Hy4.3's switch classes, Hy4.4's risks) + the cross-engine notes and the
  P7 rows table (the row's L + M / 11-19 h, "CPU-lane copy merge; AVX1 parity").
- `ref/REPORT-p7-ds4-port-1.md` (all - the unit-1 shape this port reproduces: the mem route, the raw-alloc
  allowlist entry, the two CPU tests, the check records, the known environmental failures).
- The model interface as it must be: `git show a2a003652:include/saguaro/model/model.hpp` (the completed ARCH 3
  seat on `saguaro/q1-gl1-1-model` - `Status`, `Caps`, `StatePart`, `ModelSpec`, `Model` with
  `bind`/`prefill`+`ReadCtx`/`decode`+`StepOut` over `sample::LogitsWindow`/`drafter`/`tower`, `StepShape`,
  `SeqView`, `Step`, `ModelConfig`, the registry). The plan's rule: take it as-is, do NOT write a version (DS4
  unit 1 wrote its own from ARCH 3's text and now reconciles).
- The runtime as it is in this tree: `runtime/mem/include/saguaro/mem/` (ledger, planner, backend, types -
  verified present; `Owner`, `Where`, `Tag`, `Ledger::note_alloc/note_free`, `PlanResult`), `runtime/exec/
  include/saguaro/exec/plan.hpp` (`exec::Plan`), `runtime/sample/include/saguaro/sample/types.hpp`
  (`sample::LogitsWindow`, `sample::Where`), `include/saguaro/config/tuning_table_generated.hpp`
  (`kAnswerReserve`: hy4 = 32768, the D-001 row).
- `src/hy4` as it is today: `hy4_model.cu`'s allocation sites (`Gpu::alloc` the device shape; the `KvPinner`
  granule registration `hy4_model.cu:308`; the eager whole-context host rows `kv_host_rows` `hy4_model.cu:4313`;
  the two central teardown loops in `~Impl`; the MTP rollback loop; `give_way` `hy4_model.cu:808`; `load_layer`'s
  expert allocation; `caches()` `hy4_model.cu:4902`; `kv_host_grow` `hy4_model.cu:4370`), `hy4_model.hpp`'s public
  surface (`load`/`forward`/`draft`/...), `hy4_pack.hpp`'s `Geo`/`Pack::load`/`Pack::geo` (the hy4.txt keys),
  `hy4_elastic.hpp`'s `el::kv_bytes_token`/`el::pool_rows`, `hy4_kernels.cu:3475`'s `k::kv_q8_row_bytes`,
  `hy4_ring.hpp`, `hy4_vision.hpp`.
- `models/ds4/` (via `git show 45a8810b9`) and `models/glimmer/`, `models/nemochonk/` (the family precedents:
  the CMake shape, the .gitignore treatment, the spec/runtime/register layout, the two CPU tests).
- `tools/lint/raw_alloc.py` + `tools/lint/raw_alloc_allow.txt` + `tools/test_raw_alloc_lint.py` (the expiring
  list's format, its scan scope - engines/ only - and its test), `tools/hip_syntax_check.py` (the per-target flag
  shapes; the `src/hy4/` case), `tools/check_non_linux.py`, `tools/check_env_ban.py`, the five `tools/gen_*.py`.
- `.gitignore` (the `/models/*` rule and its fake/nemochonk re-inclusions; glimmer's tracked-but-ignored state).

## What changed (unit 1)

Six commits, each a named-path `git add`; the tree is additive - `hy4_main.cpp` is untouched, the new path is
registered but nothing in the engine path calls it, the old path stays the default (the plan's "the old engine
path still the default"), and today's Hy4 decode/prefill kernels are called byte for byte.

1. **Step 1 - the ARCH 3 Model interface** (`include/saguaro/model/model.hpp`, new): copied **unchanged** from
   `a2a003652` (`git show a2a003652:include/saguaro/model/model.hpp`, byte-identical - verified with `diff`). The
   plan's rule: the interface is ONE seat every family builds on, taken as-is, not written anew. Pure header, no
   allocation, no device; verified host-compilable in THIS tree (`g++ -std=c++20 -Wall -Wextra -fsyntax-only`
   rc 0, plus a linking TU against the runtime/mem + runtime/exec + runtime/sample includes, rc 0).
2. **Step 2 - the engine's Ledger boundary** (`src/hy4/hy4_mem_route.hpp`, new, namespace `hy4::mem_route`): the
   process `Ledger` over a refusing `ObserverBackend` (the engine keeps its raw calls until the row's later units
   route them), the ambient owner `Scope` (innermost wins), `track_alloc`/`untrack` (the un-record before the raw
   free - QFN's F2 shape; untracked pointers pass through), `tracked_count`. The DS4 port's
   `src/ds4/ds4_mem_route.hpp`'s shape, re-pointed at Hy4's central allocation shapes. Pure host C++ (no
   CUDA/HIP), CPU-testable; verified host-compilable and linkable (rc 0).
3. **Step 3 - the engine's own memory through the route** (`src/hy4/hy4_model.cu`): `Gpu::alloc` records the
   device bytes on the card; the `KvPinner` records the streamed host rows' granule registration (`host_pinned`;
   the arena pins a granule once - its state gate - and `release()` unpins it once, so the record and its
   un-record pair); the eager whole-context host rows (`kv_host_rows`) record at their `cudaHostAlloc`. `~Impl`'s
   two central teardown loops (`hm.allocs`, `gp.allocs`), the MTP rollback loop, `give_way` and the eager rows'
   free un-record BEFORE the raw free (F2's shape; untracked pointers pass through). `load_layer`'s expert
   allocation opens the experts' scope (the MTP block's: the drafter's) and `caches()` the kv scope (mirroring
   their `VPart` switches); `kv_host_grow` the conversation's kv scope. The direct `cudaMalloc`/`cudaHostAlloc`/
   `cudaHostRegister` sites (the bandwidth probe, the PP buffers, the elastic VMM pools' driver calls, the TP/
   host staging allocs, `hy4_vision.cu`'s, `hy4_kernels.cu`'s, the shared `src/hy4/ds4/` copy's) stay raw until
   the row's later units - the allowlist entry names them. `maya-hy4` gains `runtime/mem/include` + `models/` +
   the runtime's exec/sample seats on its include path; `tools/hip_syntax_check.py`'s `src/hy4/` case mirrors the
   target (the plan's HIP check re-run on `hy4_model.cu`: rc 0).
4. **Steps 4+5 - the family behind `models/hy4/`**: `hy4_spec.hpp` (the `ModelSpec`'s seat: the state parts
   declared - `kv` (the indexed layers' latent rows, tiers `both`: the KV streaming's VRAM ring + the host's
   every row), `indexer` (the pooled keys, `vram`), `rings` (the bounded rows, `vram`), the MTP block's with it
   per DRAFT-3; the caps - solo (`read_beside` false), `images` from the pack, `kv_host_tier` true (the streaming
   IS the conversations' host tier, not the experts' tier as on DS4), the three parallel shapes
   (layer_split/tp/cpu_lane), the `mtp` drafter; the compiled `answer_reserve` 32768 from the table; the KV
   arithmetic re-derived from the engine's `kv_rb` / `k::kv_q8_row_bytes` (hy4_kernels.cu:3475) / `el::pool_rows`
   with their sources cited; the pack's `hy4.txt` parser; the JSON), `hy4_runtime.{hpp,cpp}`
   (`saguaro::model::hy4::Hy4Model` - the `Model` over today's engine: `bind()` loads it as it loads, its memory
   through the route; `prefill()`/`decode()` call `forward()` unchanged - a step of one row, the engine is solo;
   width > 1 refused until the drafter's registration lands), `register.cpp` (`register_family("hy4", ...)` -
   linked into `maya-hy4`, never called yet), the CMake, and the two CPU tests (`hy4_spec_test`: the declaration's
   arithmetic + the fixture hy4.txt; `hy4_mem_route_test`: the route's record/un-record pairing). `models/hy4`
   re-included in `.gitignore` as source (the nemochonk pattern).
5. **Step 6 - the allowlist entry** (`tools/lint/raw_alloc_allow.txt`): `src/hy4/` joins MEM-1's expiring list,
   naming its phase (the row's later units route the direct sites; the entry leaves at the row's end). The lint's
   scan covers `engines/` only today, so the entry is the port's record until the scan extends (disclosed below).
6. **Step 7 - the plan's checks** (below). No pre-existing breakage needed fixing: the build, the HIP check,
   check_non_linux, env_ban, gen_* and the raw-alloc lint all passed on the first run of this tree's own state.

### Commits (newest first)

| Commit | What |
|---|---|
| (next) | this report |
| `8654ded5d` | step 6: the `src/hy4/` raw-alloc allowlist entry (the direct sites named; leaves at the row's end) |
| `8d3582440` | steps 4+5: the family behind `models/hy4` (spec/runtime/register/tests + CMake + the .gitignore re-inclusion) |
| `7dd8c7d2a` | step 3: the engine's memory through the Ledger (Gpu::alloc/KvPinner/eager rows record; the two teardown loops + the MTP rollback + give_way + the eager rows' free un-record; the experts/kv owner scopes; maya-hy4's include seats; the HIP tool's `src/hy4/` case) |
| `3dc49b93d` | step 2: `src/hy4/hy4_mem_route.hpp` - the engine's Ledger boundary (process Ledger + refusing observer backend, ambient Scope, track_alloc/untrack, the ambient tag; pure host C++) |
| `8740bc19f` | step 1: the ARCH 3 Model interface at `include/saguaro/model/model.hpp` (copied unchanged from `a2a003652`; byte-identical verified) |

## Files

Diff `ca9a857fb..HEAD` (before this report): 14 files, +1800/-7.

- New: `include/saguaro/model/model.hpp`, `src/hy4/hy4_mem_route.hpp`, `models/hy4/{hy4_spec.hpp,
  hy4_runtime.hpp, hy4_runtime.cpp, register.cpp, CMakeLists.txt}`, `models/hy4/tests/{hy4_spec_test.cpp,
  hy4_mem_route_test.cpp}`.
- Changed: `src/hy4/hy4_model.cu` (the route wiring, +58/-7 incl. comments), `CMakeLists.txt` (maya-hy4's include
  seats + `target_sources` + `add_subdirectory(models/hy4)`), `.gitignore` (models/hy4 re-included),
  `tools/lint/raw_alloc_allow.txt` (the entry), `tools/hip_syntax_check.py` (the `src/hy4/` include set, +3/-1).
- `REPORT-p7-hy4-port-1.md` - this file.
- `scratch/` working files (the CPU/GPU classifier, the test lists, the build/ctest/HIP logs, the ctest runner) -
  untracked, gitignored.
- No other file touched. `serve/qfn_engine.py` never edited (the rule); no `engines/` file touched; `hy4_main.cpp`
  untouched (the old path stays the default).

## The plan's checks (all CPU-only, one at a time, under nice; logs under scratch/)

Configure (the line that works in this tree): `cmake -G Ninja -S . -B scratch/build-p7hy4
-DCMAKE_BUILD_TYPE=Release -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=ON
-DMAYA_BUILD_TESTS=ON -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCUDAToolkit_ROOT=/usr/local/cuda-13.1
-DMAYA_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257 -DSAGUARO_QFN=ON
-DSAGUARO_QFN_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257` - rc 0. (The toolchain paths are the plan's and
the checks' own - the HIP check command the brief names and the CUDA compiler the brief names; no path outside the
worktree was read, listed or written beyond those and the brief's `/opt/llm/saguaro/.venv` Python, which this run
did not need - the system `ninja`/`cmake`/`g++`/`python3` on `PATH` did the work.)

1. **CUDA sm_75 build** - the default graph: 785 targets, rc 0, 0 errors (`scratch/logs/build.log`,
   `scratch/logs/build_all.log`; a re-run confirms "no work to do"). The family's objects compiled into `maya-hy4`
   (`models/hy4/hy4_runtime.cpp.o`, `models/hy4/register.cpp.o`) and linked into `saguaro-hy4` (verified:
   `describe_hy4`, `factory_hy4`, `Hy4Model::bind`, the `family_table` registry and the
   `_GLOBAL__sub_I_register.cpp` static initializer are all in the binary - the registrar runs at start, nothing
   in the engine path calls it yet). Then every ctest-registered test binary: 306 of the 427 ctest names are
   EXCLUDE_FROM_ALL (not in the default graph); the 264 that are valid ninja targets built rc 0
   (`scratch/logs/build_tests.log`, `-j 16`), plus the 3 variant binaries whose ctest names differ from the target
   names (`nvfp4_avx512_parity`, `ple_reader_test`, `ple_reader_stress_test`). The remaining 42 ctest names are
   variant/fixture/script tests whose binary is not their name (listed in `scratch/logs/nobin-tests.txt`; the
   CPU-runnable ones - `q8k_quant_parity_avx`, `nvfp4_cpu_parity`, `hy4_kernels_test_lend_par/serial`,
   `comm_bench_fake`, etc. - ran under their real target names in the ctest pass below; the GPU/fixture/script ones
   are the manager's).
2. **CPU ctest** - 526 entries registered in the tree (int-14q's base carried 524; +2 this port's tests). ldd classification (`scratch/classify_cpu_tests.py`, the int-14o/DS4 method): 266 CPU
   binaries + 119 GPU-linked left to the manager (`scratch/logs/gpu-tests.txt`) + 42 variant/fixture/script names
   (`scratch/logs/nobin-tests.txt`). Serial run, the cards hidden (`CUDA_VISIBLE_DEVICES=`), `TMPDIR` under
   `scratch/`, one test at a time (`scratch/run_cpu_ctest.sh` -> `scratch/logs/ct_<test>.log`): **263 of 266
   passed**, the two new tests (`hy4_spec_test` #236, `hy4_mem_route_test` #237) green in the run. The 3 failures
   are all pre-existing / environmental, none this port's (none in my diff - my diff touches no `engines/` file):
     - `mm3_lane_test` - SIGILL (Illegal) in 0.06 s: the test compiles `-mavx2 -mfma -mf16c` unconditionally and
       this E5-2660 v2 has no AVX2 (`/proc/cpuinfo` shows AVX only). The known environmental failure int-14o,
       int-14q and DS4 all recorded; not fixed here.
     - `pool_tasks_test` - hit its registered 1800 s (30 min) TIMEOUT (a pre-existing heavy qfn stress test,
       `engines/qfn/src/core/pool_tasks_test.cpp`, child at 100% CPU the whole window). Not in my diff; unrelated
       to the Hy4 port.
     - `turn_save_test` - FLAKY: failed once on "handover: the reset's second land_turn", then passed 1 of the
       next 3 re-runs (a pre-existing qfn timing race, `engines/qfn/src/core/turn_save_test.cpp`, ~1-in-4 pass).
       Not in my diff; unrelated to the Hy4 port.
   No test weakened or skipped. **Final tally: 263 of 266 passed (99%)**; the 3 are the known environmental pair's
   `mm3_lane_test` plus two pre-existing qfn tests (a timeout and a flaky race), neither this port's, none fixed
   here.
3. **HIP syntax check** - the plan's command (`python3 tools/hip_syntax_check.py --rocm
   /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`,
   under nice): **rc 0 - "src/ 101 of 101, engines/qfn 82 of 82 HIP compiles clean for gfx1201", 0 FAIL** - the
   same shape int-14o/int-14q/DS4 recorded. (The tool's `src/hy4/` include set was updated in step 3 to mirror
   `maya-hy4`'s target after the route's include landed in `hy4_model.cu`; the `ds4_iq`/`ds4_lt` three-target case
   and the `hy4_kernels.cu` two-variant case untouched.)
4. **check_non_linux** - rc 0. **"33 of 33 source(s) checked"** (with `--ggml-dir
   /data/llm/toolchains/llama.cpp-3cf03257`) - int-14o's shape. Backend definitions: 642 entry points declared,
   564 called, all defined in every backend (CUDA, HIP, Metal). Stub syntax: 15 of 17 compile in the Mac's world,
   2 skipped (the Darwin-libc `stream.cpp` and the Mac-SDK-header `window.cpp` - the known skips, named not
   hidden; the qfn-metal CI job compiles them with the real SDK).
5. **check_env_ban** - rc 0: "3127 reads, all in the allowlist (2276 pairs)". Unit 1 adds **no env reads anywhere**
   (deliberate: the new path is registered but never called; the env-switch table and `check_env_ban`'s inventory
   stay untouched).
6. **The five gen_\* --check** - all rc 0: `gen_env_switch_table`, `gen_kernel_registry`, `gen_region_map`,
   `gen_settings_doc`, `gen_tuning_table`.
7. **The raw-alloc lint** (the step 6 entry's own verification): `tools/lint/raw_alloc.py` rc 0;
   `tools/test_raw_alloc_lint.py` 8/8 OK (the entry parses; no `engines/qfn` prefix; the repo scan - engines/ only
   - unaffected).

## Pre-existing breakage found

None required fixing. The build, the HIP check, check_non_linux, env_ban, the five gen_* and the raw-alloc lint +
test all passed on this tree's own state; the 3 CPU ctest failures are the known environmental `mm3_lane_test`
plus two pre-existing qfn tests (a 30-min-timeout stress test and a flaky timing race), none in my diff, none
fixed here (the plan's checks are CPU-only; fixing qfn engine tests is out of scope for a Hy4 port and would need
a card to characterise fully).

## The unit split for the row's remaining units (the plan's ask)

The design planned Hy4 as two units (Hy4-1 L, Hy4-2 M; ~11-19 h, `ref/PLAN-migration.md:276`): **Hy4-1** the
CPU-lane copy merge (A9 2.3), **Hy4-2** AVX1 parity + Hy4 onto the memory runtime. This port's brief is the FIRST
unit only - the Hy4 Model behind `models/hy4` (bind + state parts declared + register), the engine's own memory
through the Ledger/route, today's kernels unchanged, the old path still the default. It landed the declaration
half of the design's Hy4-2's "wire Hy4 onto the runtime" (the family + the Ledger boundary + the registration +
the allowlist entry). The remaining work folds into the design's two units as follows - the design's deletion
lists and gates carry over verbatim (`ref/DESIGN-p7-mm3-hy4.md`'s Hy4.2); the entry condition for the whole
remainder (P3's claims/Broker/conv-KV/loans/Evictables/HostArena/DeviceArena, `conv::Store`, `experts::
Residency`) is **partly met in this tree** (`runtime/mem` has the observe-only Ledger + the Planner + broker +
evictable + host_arena; `runtime/conv` has claims.hpp) but `mem::HostArena`/`DeviceArena` for the elastic K/V,
`conv::Store` and `experts::Residency` are the design's stated P3 pieces the Hy4-2 wiring needs (Hy4.4 names them
as "not built" / "only the observe-only Ledger and the Planner today").

**Hy4-1 (L, the design's Hy4-1, ~6-10 h) - "the CPU-lane copy merge (A9 2.3)":**
- Converge the diverged `src/hy4/ds4/` copy back into the shared CPU rows: `src/hy4/ds4/ds4_iq_cpu.cpp` (924 diff
  lines from `src/ds4/ds4_iq_cpu.cpp`) folds its IQ2s / IQ4_XS rows and Hy4's clamped SwiGLU (swigluoai) into the
  shared `src/kernels/cpu` row set (`iq2v_rows.cpp`, `iq3v_rows.cpp`, `native_expert.cpp`), with the activation
  (DS4's clamped swiglu vs Hy4's swigluoai vs MiniMax's) a parameter of the row call rather than a fork of the
  file. The three consumers - Hy4 (`hy4_lane.cpp`), Ling (`src/ling/ds4_gguf_cpu.hpp` redirects its include) and
  IK2 (`CMakeLists.txt:1540-1542` links `hy4::Lane` + `src/hy4/ds4`'s rows) - then link the one row set. The AVX1
  (`iq_avx1.cpp` / `iq_avx1_kern.inc`), AVX2 and AVX512 paths all stay.
- *Gate:* G2 (bit-parity KL vs the reference - the rows are "the same numbers bit for bit",
  `src/hy4/ds4/ds4_iq_cpu.cpp:1`) + the CPU parity tests (`src/kernels/cpu/native_rows_exact_test.cpp`,
  `expert_parity.cpp`) + G3 (the CPU-lane decode row, the lane is on the decode path).
- *Deletes:* the diverged `src/hy4/ds4/ds4_iq_cpu.cpp` / `ds4_iq.cu` / `ds4_lt.cu` forks (their unique rows move
  into the shared set); the per-engine include redirect in `src/ling/ds4_gguf_cpu.hpp`; the duplicated row
  arithmetic across `src/ds4` and `src/hy4/ds4`.
- *Depends on:* nothing new in the runtime (a models/ + kernels/ merge); it is the prerequisite for Hy4-2's lane
  parity and for IK2-2 / Ling-1's lane (the cross-engine note: pull it early).

**Hy4-2 (M, the design's Hy4-2, ~5-9 h) - "AVX1 parity, and Hy4 onto the memory runtime":**
- Prove the merged lane runs **bit-identical on an AVX1-only host** (mangonel's E5-2660 v2, Ivy Bridge - no AVX2)
  and at parity speed (the AVX1 path `iq_avx1.cpp` must not silently fall to a slower or different-rouding scalar
  path); fix what the parity check finds.
- Then wire Hy4 onto the runtime (the remainder of this port's declaration half): the remaining direct allocation
  sites through the route (the allowlist entry leaves at this unit's exit - MEM-1); the elastic K/V's granule
  arena + `cudaHostRegister`-on-grow (`hy4_model.cu:304-338`, `kv_host_grow`) become `mem::HostArena`, the
  whole-context VRAM rows' VMM (`kv_reserve_rows`/`kv_grow_vmm`) become `mem::DeviceArena`; the conv2 save
  (`hy4_conv.hpp`, `SAGUARO_HY4_SLOT_DIR`) becomes `conv::Store` (the shared `BgWriter` is already the store's
  writer shape); the TP `Crew`/`Summer` (`hy4_tp.cpp`) become `exec::Plan` + `exec::Comm` (P9 - see Hy4.4: if
  `exec::Comm` is not ready, the TP half overruns and waits for P9, the lane merge and parity still ship); the
  routed experts + lend/hot/fetch become `experts::Residency` (the lend a `mem` loan); the planner-sized bind
  (`Model::bind` takes the planner's sized result, no allocation inside - ARCH 3's contract), the claims, the
  `--describe`/`--plan` for the Hy4 ModelSpec (the pack's sizing - the experts' and the weights' bytes from the
  tensors, the rings' from the engine's layout - the unsized `Geometry` fields this port left at 0), the
  drafter's registration through `Model::drafter()` with its rows declared `StatePart`s (DRAFT-3).
- *Gate:* G2 (KL - AVX1 vs AVX2 vs the GPU, the E1 floor) + G3 (the CPU-lane decode on an AVX1 host, clock-
  locked) + GM (VER-4) + GS.
- *Deletes:* `SAGUARO_HY4_SLOT_DIR` (-> `session_dir`); the hand-rolled granule-arena elastic K/V
  (`hy4_elastic.hpp` as the mechanism; the arithmetic may stay pure under `HostArena`); the `Crew`/`Summer`
  host-sum TP machinery (-> `exec::Comm`); `SAGUARO_HY4_KV_VRAM_ELASTIC`/`HIP_VMM` as env (-> `DeviceArena`); the
  per-engine save (A9 2.4); the `src/hy4/` raw-alloc allowlist entry (MEM-1).
- *Depends on:* Hy4-1 (the merged lane); `mem::HostArena`/`DeviceArena` (P3); `conv::Store` (P3/P4);
  `exec::Plan`/`Comm` (P9); `experts::Residency` (P3).
- **The flip**: the engine path calls the registered family (`find_family("hy4")`) instead of the direct engine
  load. This port registered the family but nothing calls it; the old path stays the default until this unit's
  card gates pass (the manager's).

Hour accounting: this unit 1 (landed) + Hy4-1 + Hy4-2 above ≈ the design's Hy4-1 + Hy4-2 ≈ 11-19 h, matching the
row's L + M / 11-19 h. The design's Hy4 is solo (no multi-conversation scheduler work), which keeps the wiring
smaller than MM3's or IK2's.

## GPU / card work left to the manager (none run here)

- **The 119 GPU-linked ctest tests** (ldd classification; `scratch/logs/gpu-tests.txt` - `scratch/` is gitignored;
  regenerate with `python3 scratch/classify_cpu_tests.py scratch/build-p7hy4`).
- **The 42 variant/fixture/script ctest names** whose binary is not their name (`scratch/logs/nobin-tests.txt`):
  the CPU-runnable ones ran under their real target names in the ctest pass; the GPU/fixture/script ones
  (`iq_*_parity_sm75`, `prefill_fused_iq_test_sm75_*`, `glimmer_fixtures`, `nemochonk_fixtures`,
  `ggml_tq_overlay`, the `ds4_iq*_rows*`/`qsa_*`/`iq_*` parity variants, etc.) are the manager's.
- **The row's gates per unit**: G2 (KL - Hy4 is E1, <= 1.5x the base-vs-base floor, SPEC:151) on the card hosts
  (mangonel T4, mortar 9070 XT, Paul P40); G3 (the PERF-3 rows - decode 1/2/4 conversations, 8K/32K reads, TTFT
  under load, the long-context step; the layer-split, TP/EP and CPU-lane arms, clock-locked, interleaved, 2 loads
  per arm, PERF-6/PERF-8 clean stamped builds); G4, GM (VER-4), GS where behaviour moves.
- **The engine itself has never been run in this port** (no GPU work; the family is registered but never called -
  the old path is the default, today's kernels byte for byte). The `saguaro-hy4` binary builds and links the
  family (the registrar's static initializer is in it) but was not executed.

## Open questions for the manager

1. **The `DraftKind` enum has no `dfly2` kind** (`include/saguaro/model/model.hpp:45`: `mtp, dspark, dflash`).
   Hy4 carries two drafters - the MTP block (declared `DraftKind::mtp`) and the pack's **DFly2** drafter
   (`--drafting auto|mtp|dfly2|none`, `hy4_main.cpp:41-55`). Unit 1 declares `caps.drafts = {mtp}` and notes
   DFly2 in the spec; whether DFly2 maps to `dflash`, or the enum grows a kind, is the manager's (the plan's rule:
   "If Hy4 needs something it lacks, write it in REPORT, don't add it" - so I did not add it).
2. **The raw-alloc lint's scan scope**: it covers `engines/` only, so the `src/hy4/` entry is declarative (as on
   DS4). Extend the scan to `src/` (it would name the other src/ engines' phases too - the sibling ports' rows)?
3. **`models/glimmer`'s tracked-but-ignored state** (carried from DS4/int-14q): `.gitignore:36` `/models/*` has no
   glimmer negation - it was force-added at `637fb7113`. Pre-existing; I re-included `models/hy4` the nemochonk way
   (a negation line) rather than force-adding; the glimmer cleanup is not mine to make.
4. **The two pre-existing qfn CPU test failures** (`pool_tasks_test` 30-min timeout, `turn_save_test` flaky
   ~1-in-4): pre-existing, not in my diff, not fixed here. Whether to chase them (a card to characterise
   `pool_tasks_test`'s runtime; a race fix for `turn_save_test`) is the manager's / qfn's owner's.
5. **`mem::HostArena`/`DeviceArena`, `conv::Store`, `experts::Residency`** (the design's P3 pieces Hy4-2's wiring
   needs): the design's Hy4.4 names them as not built / observe-only-Ledger-only today. This tree has the
   observe-only Ledger + Planner + broker + evictable + host_arena + conv claims, but not those three owners. The
   entry condition for Hy4-2's full wiring is the manager's to confirm (the design flags it as a risk).
6. **spec.lock**: CTX-4 (1M per engine) and DET-1 (exact math) are `pending: P7` - the row's later units owe them
   (Hy4's context is to 1M, tested to 131K, `serve/models.py:71,83`; DET-1 rides the AVX1-parity row).

## Disclosures

- **The model interface is taken as-is, not written** (the plan's rule): `include/saguaro/model/model.hpp` is
  byte-identical to `a2a003652:include/saguaro/model/model.hpp` (verified with `diff`). DS4 unit 1 wrote its own
  from ARCH 3's text and now reconciles; this port did not repeat that.
- **The Ledger routing is observe-only** (the MEM-1/P2/DS4 pattern): the engine keeps its raw calls;
  `Gpu::alloc`/`KvPinner`/the eager host rows record, the teardown loops + `give_way` un-record before the raw
  free (F2's shape); untracked pointers pass through; the direct sites stay raw under the allowlist entry. No
  admission change, no behaviour change.
- **Unit 1 adds no env reads anywhere** (deliberate: `check_env_ban` + `gen_env_switch_table` stay untouched; the
  new path is registered but never called).
- **The raw-alloc entry is declarative** (the lint scans `engines/` only - open question 2).
- **`models/glimmer`** is tracked but pattern-ignored (pre-existing); `models/hy4` re-included the nemochonk way.
- **The 3 ctest failures are pre-existing / environmental** (`mm3_lane_test`'s unconditional -mavx2 on a no-AVX2
  host - the known pair; `pool_tasks_test`'s 30-min timeout and `turn_save_test`'s flaky race - two pre-existing
  qfn tests) - not this port's, none fixed here.
- **`scratch/` working files** (the classifier, the test lists, the build/ctest/HIP logs, the ctest runner) are
  untracked (gitignored); the report cites them as the run's evidence.
- **This report is committed with `git add -f`** - the shared `info/exclude` names it (the DS4/prep report's
  precedent); the tracking status is the deviation, the content is the plan's report.
- **No path outside the worktree was read, listed or written** beyond the brief's own toolchain paths (the HIP
  check's `--rocm`/`--ggml` and the CUDA compiler `-DCMAKE_CUDA_COMPILER`, which the brief names) - the system
  `ninja`/`cmake`/`g++`/`python3` on `PATH` did the work; the brief's `/opt/llm/saguaro/.venv` Python was not
  needed.

## Rules checked

No SPEC rule was changed (the diff adds the family + the interface + the route; it changes no rule's behaviour -
the new path is registered but never called, the old path is the default). The rules the unit implements / cites:
MEM-1/2/3/6/7/8/9/12, CTX-1/3/4 (pending P7), DRAFT-3, LIFE-5/8, SCHED-1/2/11, OBS-2/3, CFG-1..5, PERF-3/7/8,
DET-1 (pending P7), VER-4 (`ref/SPEC-saguaro.md`); D-001/015/025/027/031/039 (`ref/DECISIONS.md`); the P7 row +
the per-engine exit list (`ref/PLAN-migration.md:276,284-290`); A9 2.3/2.4/2.6/2.9 (the design's cross-engine
notes). The gates G2/G3/G4/GM/GS are as `ref/PLAN-migration.md` defines them. Run rules: no GPU/engine/
`nvidia-smi`; worktree containment; relative paths (the toolchain paths are the brief's and the checks' own);
named-path commits, never `git add -A`; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`; `scratch/` for every
temp file (gitignored); no sub-agents; no questions asked; no `Co-Authored-By`/`Claude-Session`/`Assisted-by`
lines; `serve/qfn_engine.py` never edited (the rule); no `engines/` file touched; `hy4_main.cpp` untouched (the
old path stays the default).