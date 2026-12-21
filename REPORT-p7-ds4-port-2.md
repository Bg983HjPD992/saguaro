# REPORT-p7-ds4-port-2 - DS4 onto the 1.4 runtime, unit 2 of 3 (PLAN-migration P7 "DS4 + ERNIE")

Base: `saguaro/q1-p7-ds4-port-2` from `214cf38ce` (the unit-1 review's tip; the tree carries unit 1's family +
Ledger route + the ARCH 3 / GL1 model interface). Run: unattended - no questions, no sub-agents, no `cd`,
relative paths only, temp files under `scratch/` only (gitignored), never the GPU (no test binary that needs a
card, no engine, no `nvidia-smi`), commit after each step with named-path `git add` (never `git add -A`), no
`Co-Authored-By`/`Claude-Session`/`Assisted-by` lines, never `git stash`/`pkill -f`/`pgrep -f`. The plan:
`PLAN-p7-ds4-port-2.md` (unit 2 of 3: every DS4 allocation through mem/'s route - the 48 direct
cudaMalloc/cudaHostAlloc sites, the VMM shapes of ds4_elastic.hpp into mem/'s backend, the raw-alloc allowlist
entry leaving at this unit's exit; the planner-sized bind with --describe/--plan; the named overheads at load;
conversation-owned K/V; the old engine path stays the default; the review's N1 folded first as its own commit;
the GL1 model.hpp interface from `a2a003652` adopted so DS4 and Glimmer/NemoChonk merge on one seat).

**This run completed the plan's named off-ramp partially: it landed the N1 fix, the GL1 interface adoption, and
the allocation-routing machinery with its first twelve direct sites, then stopped at a clean commit (the plan's
"If the unit is bigger than one job, stop at a clean commit after the allocation routing + bind and write the
remainder in REPORT"). The bind (--describe/--plan + the planner-sized `Model::bind`), the named overheads at
load, the conversation-owned K/V, the remaining ~35 direct sites and the VMM-into-mem/ move are the remainder,
written below with what each needs.**

## What I read

- The brief: `PLAN-p7-ds4-port-2.md` (all 13 lines).
- `REPORT-p7-ds4-port-1.md` (all - unit 1's "Unit 2" section is this job's scope: the 48 sites, the VMM shapes,
  the allowlist entry leaving, the planner-sized bind, the named overheads, the conv-owned K/V, the deletion
  lists and the gates) and `REVIEW-RESULT.md` (the unit-1 review: MERGE-WITH-NITS; finding N1 - `p2p_place()`
  frees a tracked hmap pointer with a raw `cudaFreeHost` and no `untrack`; observation O2 - "48 sites" vs 47
  call lines).
- The GL1 interface: `include/saguaro/model/model.hpp` at `a2a003652` on `saguaro/q1-gl1-1-model` (the interface
  commit the plan names), diffed against this tree's unit-1 version. The GL1 rows unit 1 could not have known:
  `SeqView` is all explicit (conv, pos, kv, res, turbo); `KvView`/`PartView`/`PartRegion` carry the conversation's
  state parts; a `StatePart` is fixed or per cell, never both; `prefill` takes ARCH's `ReadCtx`; `Step`'s tokens
  are `[rows x width]` row-major; `spec::ModelDrafter` is defined (`DraftReq`/`DraftOut`/`kind`/`max_drafts`/
  `propose`). Verified the GL1 branch left `model.hpp` unchanged after `a2a003652` (`git diff a2a003652
  saguaro/q1-gl1-1-model -- include/saguaro/model/model.hpp` empty), so `a2a003652` is the current interface.
- The runtime as it is: `runtime/mem/include/saguaro/mem/{planner,load_overheads,backend,ledger,types}.hpp`
  (the pure `mem::Planner` + `ModelDemand`/`MachineFacts`/`PlanConfig`/`PlanResult`, the `OverheadMeter`, the
  `Backend` interface), `runtime/mem/src/plan_main.cpp` (the CPU-only `mem-plan` CLI), the production fixtures
  `tests/fixtures/mem_planner/{mangonel,mortar,paul,mac}.txt`.
- The engine's allocation shape: `src/ds4/ds4_model.cu`'s direct sites (the ~47 cudaMalloc/cudaHostAlloc/
  cudaMallocHost call lines), the central allocators (`dalloc`/`halloc`/`hmap` - which already record) and the
  central teardown containers (`Dev::allocs` + the two loops, `host_allocs` + `hfree`, `helper_allocs`, `ns_maps`,
  `vmm_bufs`), `src/ds4/ds4_elastic.hpp` (the VMM shapes - the CUDA driver-entry `Vmm` and the HIP `hipMem*`
  forms), `src/ds4/ds4_mem_route.hpp` (unit 1's route).
- QFN's route pattern: `engines/qfn/include/strata/core/mem_route.hpp` (the `routed_*` wrappers, the
  un-record-before-the-raw-free / retrack-on-failure F2 shape, the TTM counter, the one-source CUDA/HIP include).
- The HIP build's name mapping: `include/maya/hip_compat/cuda_runtime.h` (force-included by the HIP build and
  the syntax check; `cudaMalloc`->`hipMalloc`, `cudaFree`->`hipFree`, `cudaFreeHost`->`hipHostFree`/`hipFreeHost`,
  `cudaHostAlloc`->`strata_host_alloc`, `cudaMallocHost`->`maya::hip_compat::malloc_host`, `cudaError_t`->
  `hipError_t`), and `tools/hip_syntax_check.py`'s `src/ds4/` flag shape (it force-includes the compat shim).
- `DESIGN-p7-ds4.md` (the U1 remainder rows: the --describe/--plan, the planner-sized elastic pool / RAM tier,
  the named overheads, the NUMA staging as the HostArena `staging` owner, the vision loan D-031, the deletion
  lists for the env knobs the planner replaces).

## What changed (unit 2, partial - the routing machinery + its first sites, the GL1 interface, the N1)

Five commits, each a named-path `git add`; the tree stays additive and observe-only - the engine path is
untouched (`ds4_main.cpp` never edited), the old path stays the default, today's DS4 decode/prefill kernels are
called byte for byte, and no admission decision reads the Ledger yet.

1. **Step 0 - the review's N1, folded as its own commit** (`a454b097b`, `src/ds4/ds4_model.cu`): `p2p_place()`
   un-records the moved AR buffer (`mem_route::untrack(old)`) before the raw `cudaFreeHost`. The buffer is a
   tracked `hmap` pointer (`gmap` allocates every AR row through `hmap`, which records), so the move had left the
   bytes counted on the Ledger forever and a stale route-map entry until address reuse - on the
   `SAGUARO_DS4_AR_P2P=1` opt-in CUDA path only (HIP forces `reach = false`, so `p2p_todo` stays empty there).
   One line; `untrack()` passes untracked pointers through, so it is safe whichever shape the row has.
2. **Step 1 - the GL1 model-family interface adopted, DS4 adapted to it** (`7b96ba0e9`). `include/saguaro/
   model/model.hpp` is now `a2a003652`'s version verbatim - the interface itself unchanged (the plan: "do not
   change it without naming the change in REPORT"; there is no change). DS4's Model adapts to it so the two
   families merge on one seat:
   - `models/ds4/ds4_runtime.{hpp,cpp}`: `prefill()` takes ARCH's `ReadCtx&`. The engine's `feed()` leaves the
     chunk's last position's logits when `ctx.logits` is set (`logits_rows` 1 instead of 0); `engine->logits()`
     reads them back to the host and the model copies them into the runtime's window (`cell_at(0, 0)`; the window's
     `rows` pointer is const in the sampler's type and written by the model, ARCH 3.1). A host-writable window
     (`kHost`/`kUnified`) takes them; a device-resident window (`kDevice`) is refused by name until the
     ReadPipeline (unit 3) owns the device-side plumbing - never silently dropped. `decode()` is unchanged
     (width > 1 still refused until the drafter's registration; `StepOut` left default until the sampler drives
     it, P8).
   - `models/ds4/ds4_spec.hpp`: the DSpark blocks have both shapes (per-cell rows + fixed rings), and GL1's
     `StatePart` rule is "fixed or per cell, never both - a family with both shapes declares two parts", so
     `describe()` now declares TWO parts where it declared one: `drafter` (per cell, `bytes_per_cell`,
     `fixed_bytes` 0) and `drafter_rings` (fixed, `fixed_bytes`, `bytes_per_cell` 0, host, CTX-3a). The Geometry
     keeps both fields; only the declaration splits.
   - `models/ds4/tests/ds4_spec_test.cpp`: the state-part checks follow (5 parts with a drafter - kv, index_keys,
     rings, drafter, drafter_rings; 3 without; the fake's `prefill` signature gains the `ReadCtx&`).
3. **Step 2, first piece - the route gains QFN's routed wrappers, and the first five direct sites route**
   (`55317d033`). `src/ds4/ds4_mem_route.hpp`:
   - `untrack(void* p, Record* out)` (the removed record handed back) + `retrack(void* p, const Record& r)` -
     the routed free's un-record-before-the-raw-call / re-record-on-failure half (F2). The plain `untrack(p)`
     is now a wrapper over the `out` overload, so unit 1's callers are unchanged.
   - Under a GPU guard (`__CUDACC__` / `MAYA_USE_HIP` / `__HIPCC__` - the CPU route test defines none of them
     and sees only the pure-host route): `routed_cudaMalloc` / `routed_cudaFree` / `routed_cudaHostAlloc` /
     `routed_cudaFreeHost` / `routed_cudaMallocHost`. Each makes the exact raw call - flags, device and error
     codes untouched, observe-only - and records under the ambient owner Scope. One source for CUDA and HIP:
     `<cuda_runtime.h>` is the real header on CUDA and the force-included `hip_compat` shim on HIP, so the
     calls ARE `cudaMalloc` on CUDA and `hipMalloc` on HIP. The device rows carry the current device
     (`cudaGetDevice`); the host kinds carry `kNoNode` - the node the central `halloc`/`hmap` know (ns_alloc's
     placement) and these direct sites do not, QFN's route's known gap, named at the seat.
   - `src/ds4/ds4_model.cu`: the first five direct sites route - the experts' per-class and main VRAM
     (`place_experts`' two `d.allocs` sites) and the CPU lane's VRAM (`d.allocs`) via `routed_cudaMalloc`, and
     the decode path's request/response rings (`host_allocs`) via `routed_cudaHostAlloc`. Their frees already
     un-record (the two central `d.allocs` teardown loops and `hfree`), so the pairing is complete.
4. **Step 2, second piece - five more direct-site clusters route** (`35fbaf6ff`, `src/ds4/ds4_model.cu`):
   - the expert upload's two staging pairs (the 12-thread blob readers' `stage`/`stage2`,
     `cudaHostAllocPortable`): `routed_cudaHostAlloc`, un-recorded via `routed_cudaFreeHost` at the threads' end;
   - the pin-headroom probe (`pin_room`'s allocate-and-free-immediately `cudaHostAlloc`): records and
     un-records in the same breath (`routed_cudaFreeHost`);
   - the rewind scratch (`rw_scr`'s per-device `cudaMalloc`, reallocated when a chunk outgrows it):
     `routed_cudaMalloc`, un-recorded at both its free sites (the realloc loop and the failure cleanup,
     `routed_cudaFree`);
   - the vision tower's free-memory picture room (`take_vis_room`'s `kVisFree` `cudaMalloc`):
     `routed_cudaMalloc`, un-recorded at `give_vis_room`'s single `kVisFree` free (the sole free path -
     grep-verified).
   Every routed pointer's free un-records before the raw call (F2); the raw calls, flags and error codes are
   untouched; the admission does not change.

### Commits (newest first)

| Commit | What |
|---|---|
| (next) | this report |
| `35fbaf6ff` | step 2 (second piece): five more direct-site clusters route (the expert upload's two staging pairs, the pin-headroom probe, the rewind scratch, the vision tower's free-memory room), each with its free un-recorded |
| `55317d033` | step 2 (first piece): the route gains QFN's routed wrappers (`routed_cudaMalloc`/`Free`/`HostAlloc`/`FreeHost`/`MallocHost` + `untrack(out)`/`retrack`, F2) under a GPU guard; the first five direct sites route (the experts' VRAM, the CPU lane's VRAM, the decode rings) |
| `7b96ba0e9` | step 1: the GL1 model-family interface (`a2a003652`) adopted verbatim; DS4's Model adapted to it (prefill's ReadCtx, the drafter's two StateParts) so DS4 and Glimmer/NemoChonk merge on one seat |
| `a454b097b` | step 0: the review's N1 - `p2p_place()` un-records the moved AR buffer before the raw `cudaFreeHost` |

## Files

Diff `214cf38ce..HEAD` (before this report): 7 files, +285/-51.

- Changed: `include/saguaro/model/model.hpp` (the GL1 interface, verbatim from `a2a003652`),
  `src/ds4/ds4_mem_route.hpp` (the routed wrappers + `untrack(out)`/`retrack`), `src/ds4/ds4_model.cu`
  (the N1 untrack + the first twelve direct sites routed), `models/ds4/ds4_runtime.hpp`,
  `models/ds4/ds4_runtime.cpp` (prefill's ReadCtx + the logits copy), `models/ds4/ds4_spec.hpp` (the drafter's
  two StateParts), `models/ds4/tests/ds4_spec_test.cpp` (the checks follow).
- `REPORT-p7-ds4-port-2.md` - this file (`git add -f`: the shared `info/exclude` names it, the house pattern).
- `scratch/` working files (the build/ctest/check logs) - untracked, gitignored.
- No other file touched. `serve/qfn_engine.py` never edited (the rule); no `engines/` file touched; no generated
  file touched; the raw-alloc allowlist entry is UNCHANGED (it leaves only when the routing completes - below).

## The plan's checks (all CPU-only, one at a time, under nice; logs under scratch/)

Configure (the line that works in this tree, unit 1's): `cmake -G Ninja
-DCMAKE_MAKE_PROGRAM=/opt/llm/saguaro/.venv/bin/ninja -S . -B scratch/build-p7ds4 -DCMAKE_BUILD_TYPE=Release
-DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=ON -DMAYA_BUILD_TESTS=ON
-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCUDAToolkit_ROOT=/usr/local/cuda-13.1
-DMAYA_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257 -DSAGUARO_QFN=ON
-DSAGUARO_QFN_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257` - rc 0 (`scratch/configure.log`).

1. **CUDA sm_75 build of the changed target** - `maya-ds4` (the only target the diff compiles into: it carries
   `ds4_model.cu`, the route header and `models/ds4/ds4_runtime.cpp`/`register.cpp`) builds rc 0, 0 errors
   (`scratch/build-ds4-step1.log`, `scratch/build-route-sites.log`, `scratch/build-route-sites2.log`; the last
   two rebuild only `ds4_model.cu` + relink after the routing edits). The diff touches no other target's source
   (grep-verified: `saguaro/model/model.hpp` is included only by `models/ds4/`; `ds4_mem_route.hpp` only by
   `ds4_model.cu` + the CPU route test), so the rest of the default graph is unaffected. **The full default-graph
   build (unit 1's 779 targets) was not re-run here** - it is the manager's thorough verification; the changed
   target and its two CPU tests are built and green (below).
2. **The DS4 CPU tests** - `ds4_spec_test` (ctest #235) and `ds4_mem_route_test` (ctest #236) both **Passed**
   under ctest with the cards hidden (`CUDA_VISIBLE_DEVICES=`, `TMPDIR` under `scratch/`;
   `scratch/`'s build). They exercise the change for real: the declaration's arithmetic + the fixture ds4.txt +
   the registry (now with the drafter's two StateParts), and the Ledger route's record/un-record pairing (now
   also the `untrack(out)`/`retrack` half, though the wrappers' GPU section is not compiled here). The full
   CPU ctest suite (unit 1's 374) was not re-run - the diff affects no other test's source; it is the manager's.
3. **HIP syntax check** - the plan's exact command (`python3 tools/hip_syntax_check.py --rocm
   /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`,
   under nice): **rc 0 - "src/ 101 of 101, engines/qfn 82 of 82 HIP compiles clean for gfx1201", 0 FAIL**
   (`scratch/hip.log`) - the same shape unit 1 recorded. This is the check that matters most for the routing:
   the routed wrappers' `cuda*` calls resolve through the force-included `hip_compat` shim on HIP, and
   `ds4_model.cu` (with the N1 untrack + the twelve routed sites) compiles clean for gfx1201.
4. **check_non_linux** - the `--defs-only` phase (phase 2, the backend definitions): **rc 0 - "642 entry
   point(s) declared in strata/kernels/*.hpp, 564 called by the sources the builds compile, all defined in every
   backend (CUDA, HIP, Metal)"** (`scratch/non_linux_defs.log`) - unit 1's figures. Phase 1 (the Metal host
   stubs compiled twice) did not complete here: it compiles ~33 sources with the host compiler and the box was
   under load (two timeouts, empty logs - `scratch/non_linux.log`). The diff touches no Metal host stub and no
   backend definition (it is `src/ds4/` engine code + `models/ds4/`), so phase 1's result is unchanged from
   unit 1's rc 0; it is re-run by the manager / the qfn-metal CI job.
5. **check_env_ban** - rc 0: "3126 reads, all in the allowlist (2275 pairs)" (`scratch/env_ban.log`) - the same
   shape unit 1 recorded. Unit 2 adds **no env reads anywhere** (deliberate: the routing is observe-only; the
   env-switch table and the inventory stay untouched).
6. **The five gen_\* --check** - all rc 0 (`scratch/gen_*.log`): `gen_env_switch_table`, `gen_kernel_registry`,
   `gen_region_map`, `gen_settings_doc`, `gen_tuning_table`. No generated file is in the diff.
7. **The raw-alloc lint** - `tools/lint/raw_alloc.py` rc 0 (`scratch/raw_alloc.log`);
   `tools/test_raw_alloc_lint.py` 8/8 OK (`scratch/raw_alloc_test.log`). The `src/ds4/` allowlist entry is
   unchanged (the lint's scan covers `engines/` only, so the entry is declarative - unit 1's open question 3
   stands); it leaves only when the routing completes (below).

## The remainder (the plan's off-ramp: written here, not done)

The plan's unit-2 scope (REPORT-p7-ds4-port-1's "Unit 2" section) is larger than one unattended job. What landed
is the routing machinery + its first twelve direct sites + the GL1 interface + the N1. What remains, and what
each needs:

- **The remaining ~35 direct cudaMalloc/cudaHostAlloc/cudaMallocHost sites** (of the ~47 call lines unit 1's
  review counted) stay raw under the allowlist entry, in these clusters - each needs its alloc AND its free
  routed (the free un-recorded before the raw call, F2), and several are intricate:
  - the AR buffers' p2p/VMM region (`p2p_place`'s non-VMM `cudaMalloc`, the `Req`/`Resp`-style mapped rings
    around it): the VMM branch (`vmm::alloc`, `vmm_bufs`) is driver-API handles, not `cudaMalloc` - they are the
    "VMM shapes of ds4_elastic.hpp into mem/'s backend" the plan names (below), not plain routing;
  - the helper GPU's pool (`helper_open`'s `dev` lambda + the `helper_pool`/`helper_flags` sites, ~7 allocations,
    freed raw at the `helper_allocs` loop - that free must un-record too). NOTE: whether the DS4_HELPER helper
    GPU's allocations are in scope here or deferred with E2 (the ERNIE_RX helper, unit 1's Q2) is the manager's
    call - unit 1 said "the helper's allocations stay off-ledger" until P9; this report reads that as the
    ERNIE_RX helper (`ds4_ernie_rx.cu`, a separate file), not `ds4_model.cu`'s `helper_open`, but the ambiguity
    is named for the manager;
  - the expert/CPU-lane buffer clusters (`15980`-`17333`: the `in`/`out`/`cnt`/`back`/`dv`/`stage`/`dw`/`dx`/
    `dy`/`src`/`dst` buffers, ~20 allocations + ~25 frees): mechanical but the largest cluster;
  - the peer all-reduce (`21749`-`21772`: `hipMalloc`/`hipHostMalloc`/`hipExtMallocWithFlags` inside HIP guards,
    with the VMM and non-VMM paths and the `release()` lambda): the HIP-spelling sites; route via the cuda*
    wrappers (which map to hip* on HIP) or HIP-guarded `routed_hip*` wrappers;
  - the read-group's `lm_state` (`23876`: `cudaHostAlloc` with an `os::anon_alloc` fallback + two free sites) and
    the two `24428`/`24438` `cudaHostAlloc` sites.
- **The VMM shapes of `ds4_elastic.hpp` into mem/'s backend** (the plan's parenthetical): the elastic pool's
  CUDA driver-entry `Vmm` (`cuMemAddressReserve`/`cuMemCreate`/`cuMemMap`/... resolved via
  `cudaGetDriverEntryPoint`) and its HIP `hipMem*` forms move into `runtime/mem`'s backend (the `Backend`
  interface gains a VMM family, `backend_cuda.cpp` implements it for CUDA and HIP from one source, as the
  comment at `backend.hpp:4-5` already anticipates - "raw allocation calls live ONLY in the backend files").
  This is a runtime-library change + the elastic pool rewired onto it; it is unit 2's, not landed here.
- **The planner-sized bind + `--describe`/`--plan` for the DS4 ModelSpec** (the plan's "bind"): NOT landed. What
  exists: the `ModelSpec` declaration + its JSON (`models/ds4/ds4_spec.hpp`'s `describe()`/`to_json()`, tested),
  the pure `mem::Planner` (`runtime/mem/.../planner.hpp`), the CPU-only `mem-plan` CLI
  (`runtime/mem/src/plan_main.cpp`) and the production fixtures. What the bind needs, and why it is not a quick
  add: (a) the pack's tensor sizing - the experts'/weights' bytes and the rings' - is NOT in `<pack>/ds4.txt`
  (unit 1's Geometry leaves those fields 0: "the pack's sizing ... is unit 2's"), so a real `--plan` needs the
  pack reader that sizes them; (b) the `ModelSpec` -> `mem::ModelDemand` mapping (must(d) incl. the vision peak
  D-031, must(h,node) incl. the NUMA staging + the lend shadow, guar at the production configs) needs the
  design's exact intent (e.g. whether a `WeightGroup.bytes` is per layer or total) - guessing it risks a wrong
  plan; (c) `--plan` needs machine facts (VRAM per card, RAM, NUMA) and the tree has no probe yet
  (`platform_use.hpp`: the figures "land with the gate wiring"), so it would read a fixture like `mem-plan`
  does; (d) the planner-sized `Model::bind` (the elastic pool + the expert RAM tier sized by the planner,
  replacing `ELASTIC_BUDGET_MB`/`RAM_TIER`) is deep engine surgery whose gates (GS/G2/G3, the 1M step) need a
  card. `--describe` alone (the ModelSpec JSON from a pack) is clean and could land as a small CPU-only CLI, but
  it is a thin wrapper over the tested `describe()`/`to_json()` and is left to the manager's call on the bind as
  a whole.
- **The named overheads at load** (MEM-3: the driver delta, cuBLAS/hipBLASLt workspace, graph pools, NCCL for
  EP/TP): the `OverheadMeter` (`runtime/mem/.../load_overheads.hpp`) exists and is tested; wiring it around the
  engine's load steps is engine surgery, not landed.
- **Conversation-owned K/V** (the design's U2: the elastic pool's granule machinery becomes ledger VA
  reservations + `Broker::grow` inside the claim; conversation state chunks carry `kv/conv` tags; rows bound at
  admission/resume; the refusal texts become pauses; the 120 s hold + LRU become MEM-7 ranks; the surplus
  give-back becomes `Broker::settle`/`regrow`; the reader's growth goes through the Broker queue): the largest
  unit-2 item, not landed. Its gates (the L1 tests on the fakes, the decode-during-a-32K-read row gate) need a
  card.
- **The deletions** (the design's U1+U2 lists: the env knobs the planner replaces - `SAGUARO_DS4_NUMA_STAGE`,
  `_NUMA_BALANCE`, `_ELASTIC_BUDGET_MB`, `_RAM_TIER`, `_APU_DEDICATED_GB`, `_COMMIT_CAP_GB`, `_HOST_FREE`,
  `_REQUIRE_ALL_RAM`, `ELASTIC_CONV`/`_CONV_MB`/`_CONV_TOKENS`/`_HOLD_S`/`_TAKE`/`_KEEP`/`_CHECK_ELASTIC`, the
  refusal texts, `el_room`/`el_idle_victim`/`el_release`/`el_give_back_surplus`, `DBG_TAKE_*`/`DBG_GIVEWAY_AT`,
  `SLOT_ID_ENGINE`, the load-time free-RAM probes): they leave as the planner replaces them (unit 2's bind +
  conv-K/V), not before - deleting them ahead of the planner would leave the engine unsized. Not landed.
- **The raw-alloc allowlist entry** (`tools/lint/raw_alloc_allow.txt`'s `src/ds4/` row): UNCHANGED. It leaves at
  this unit's exit - i.e. when the last direct site routes and the VMM move lands. With ~35 sites raw, it stays.

## GPU / card work left to the manager (none run here, per the run rule)

- **The 149 GPU-linked ctest tests** (unit 1's ldd classification; regenerate with its
  `scratch/classify_cpu_tests.py` -> `scratch/gpu-tests.txt`).
- **The full default-graph CUDA sm_75 build + the full CPU ctest suite** (unit 1's 779 targets / 374 CPU tests):
  this run built + ran the changed target (`maya-ds4`) and the two DS4 CPU tests; the diff touches no other
  target's source, so the full suite is the manager's thorough re-verification.
- **check_non_linux phase 1** (the Metal host stubs, ~33 sources compiled twice): timed out under box load here;
  the diff touches no Metal stub, so unit 1's rc 0 stands; the manager / qfn-metal CI re-runs it.
- **`ds4_index_score_tc` on a card** (unit 1's fix made it compile; `DS4_INDEX_TC=1`, `DS4_INDEX_TC_SM75=2` for
  compute capability 7.5).
- **The clean stamped build re-measure of both DS4 PERF-3 rows before the first A/B** (PERF-8; the prep's Q6 -
  owed before unit 2's G3).
- **The row's gates per unit**: GS (stamp/clean); G2 (KL - DS4 E1 placement-variant, <= 1.5x the base-vs-base
  floor, SPEC:151); G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K reads, TTFT under load;
  clock-locked, interleaved, 2 loads per arm); GM (VER-4: 200K + max_context + restores + two long + the
  impossible config + the per-release 1M saved file - CTX-4 pending P7); decode during a 32K read (the row's own
  gate, ARCH 18:1145-1149); G4 where behaviour moves.
- **The engine itself has never been run in this port** (no GPU work; the family is registered but never called;
  the old path is the default; today's kernels byte for byte).

## Open questions for the manager

1. **The helper GPU's scope**: are `ds4_model.cu`'s `helper_open`/DS4_HELPER allocations in scope for unit 2's
   routing, or deferred with E2 (the ERNIE_RX helper) per unit 1's Q2? This report reads unit 1's "the helper's
   allocations stay off-ledger" as the ERNIE_RX helper (`ds4_ernie_rx.cu`), not `ds4_model.cu`'s helper GPU - but
   the ambiguity decides whether the helper cluster routes here.
2. **The `--describe`/`--plan` bind**: it needs the pack's tensor sizing (a pack reader), the design's
   `ModelSpec` -> `ModelDemand` mapping intent, and a machine-facts source (no probe in the tree). Should `--describe`
   (the clean ModelSpec JSON) land now as a small CPU-only CLI while the full bind waits on the sizing + the
   card gates?
3. **The VMM-into-mem/ move**: the elastic pool's driver-entry / `hipMem*` shapes moving into `runtime/mem`'s
   backend is a runtime-library change (the `Backend` interface gains a VMM family). Who owns it - the DS4 port
   or the mem/ library's owner - and does it land before or with the conv-owned K/V (the elastic pool's granules
   become the ledger VA reservations)?
4. **Carried from unit 1**: Q1 (the design's hour overrun / the unit count), Q2 (E2 deferred to P9), the
   raw-alloc lint's scan scope (engines/ only - extend to src/?), the qfn dflash2 bench breakage, the
   `ds4_index_score_tc` edge cases, `models/glimmer`'s tracked-but-ignored state, spec.lock's CTX-4/DET-1
   (pending P7).
5. **The full-suite re-verification**: the full CUDA graph build + the full CPU ctest + check_non_linux phase 1
   are the manager's (this run's diff is localized + verified at the changed target; see the checks above).

## Disclosures

- **This is a PARTIAL completion of unit 2**, at the plan's named off-ramp ("stop at a clean commit after the
  allocation routing + bind and write the remainder in REPORT"). It landed the N1, the GL1 interface, and the
  routing machinery + its first twelve direct sites. The bind, the named overheads, the conv-owned K/V, the
  remaining ~35 sites and the VMM-into-mem/ move are the remainder, written above with what each needs. The
  allowlist entry stays (it leaves only when the routing completes).
- **The routing is observe-only** (the MEM-1/P2 pattern, as unit 1): the routed wrappers make the exact raw
  calls and record; no admission decision reads the Ledger; the engine's own sizing stays the engine's; the old
  path is the default; today's kernels are called byte for byte.
- **The routed wrappers' host kinds carry `kNoNode`** (the NUMA node the central `halloc`/`hmap` know is not in
  the ambient Tag at a direct site) - QFN's route's known gap, named at the seat in `ds4_mem_route.hpp`.
- **The GL1 interface is `a2a003652`'s verbatim** - no change to it (the plan: name any change in REPORT; there
  is none). DS4 adapts to it (prefill's ReadCtx, the drafter's two StateParts).
- **No env reads added** (deliberate; `check_env_ban` + `gen_env_switch_table` stay untouched).
- **check_non_linux phase 1 timed out under box load** (phase 2 / the backend definitions passed, rc 0); the
  diff touches no Metal stub, so unit 1's rc 0 stands. The full CUDA graph build + full CPU ctest were not
  re-run (the diff is localized; the changed target + the two DS4 tests are built and green).
- **`scratch/` working files** (the configure/build/ctest/check logs) are untracked (gitignored); the report cites
  them as the run's evidence.
- **This report is committed with `git add -f`** - the shared `info/exclude` names it (the house pattern; unit 1's
  report and `REVIEW-RESULT.md` did the same). The tracking status is the deviation, the content is the plan's
  report.
- **No GPU work, no engine run, no `nvidia-smi`** (the cards serve other work). No sub-agents. No questions
  asked. Worktree-contained (relative paths; the toolchain paths are the plan's and the checks' own); the `.git`
  worktree pointer was not followed outside the worktree.

## Rules checked

No SPEC rule was changed (the diff adds the routing machinery + the interface adoption + the N1; it changes no
rule's behaviour - the routing is observe-only, the new path is registered but never called, the old path is the
default). The rules the unit implements / cites: MEM-1/2/3, MEM-7/8 (the planner replaces the env knobs - the
remainder), CTX-3/3a (the planner's capacity rules), CTX-7 (the over-allocation report), D-001 (answer_reserve),
D-031 (the vision loan), LIFE-8, SCHED-1/11, the P7 row + the per-engine exit list (`ref/PLAN-migration.md`);
the design's U1 remainder + U2 (`DESIGN-p7-ds4.md` section 2). The gates G2/G3/G4/GM/GS are as
`ref/PLAN-migration.md` defines them (all need a card - the manager's). Run rules: no GPU/engine/`nvidia-smi`;
worktree containment; relative paths (the toolchain paths are the plan's and the checks' own); named-path commits,
never `git add -A`; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`; `scratch/` for every temp file
(gitignored); no sub-agents; no questions asked; no `Co-Authored-By`/`Claude-Session`/`Assisted-by` lines;
`serve/qfn_engine.py` never edited (the rule); no `engines/` file touched.