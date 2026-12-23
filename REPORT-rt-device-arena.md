# REPORT-rt-device-arena - mem::DeviceArena, the one card memory pool of the runtime (1.4.x)

Base: `saguaro/q1-rc2` at `09c930cde0`. Six commits, then this report:

| commit | what |
|---|---|
| `2da2f6e8b9` | steps 1-2: `runtime/mem/include/saguaro/mem/device_arena.hpp` + `runtime/mem/src/device_arena.cpp` |
| `6b7fb39bd0` | step 3: `runtime/mem/src/device_arena_backend.cpp` (the CUDA VMM ops, the HIP dynamic pool) |
| `06d23bd2d1` | step 4: `runtime/mem/tests/device_arena_test.cpp` + the CMakeLists seats |
| `d4e22067e4` | the give-way's ask moved outside the arena's mutex (a deadlock the expert cache would have hit), + the test that pins it |
| `808f88b1c8` | a comment: the header names the relief's round cap the way QFN's source does |
| `94a79bbc83` | three of the ported-rule citations corrected to the lines that carry them (comments only) |

**The library only.** No engine is moved onto it (the plan's line 3): nothing in `engines/`, `src/`,
`serve/` or `models/` calls the arena, and `serve/qfn_engine.py` is untouched. The one change outside
`runtime/mem/` is `CMakeLists.txt`: the new test's seat beside `host_arena_test`'s, and the backend
file added to `saguaro-model`'s GPU source list so the HIP syntax check and a CUDA build compile it
(the plan's item 4 asks for both). Nothing calls it; it compiles.

## 1. What the plan asked, and what landed

### Step 1 - the arena (`device_arena.hpp` + `device_arena.cpp`)

Reserve a large address range, back it with memory as it is used, give it back in granules; the
address of live data never changes. Two shapes, picked at `reserve()` by what the backend has
(`ops.granularity(dev)`):

* **`vmm`** - a reserved address range whose granules are mapped physical chunks
  (`cuMemAddressReserve` / `cuMemCreate` / `cuMemMap` / `cuMemSetAccess`; `hipMem*` where ROCm ships
  them). The address of live data never changes, backed or not: a pointer taken once stays valid
  across backing, giving back and re-backing.
* **`pointer_table`** - a backend with no virtual memory (D-025; ARCH 5.5's third binding): the range
  is blocks from a dynamic pool, and **the caller asks for the current address per step**
  (`address_of(id)`). A live block never moves either (a block is given back only when every
  sub-allocation in it has been released), so the address is stable while a slot lives; what changes
  is which block stands behind an offset.

The file's shape follows `mem/host_arena.hpp` as the plan asks - the same names where they map
(`ensure_ahead`, `alloc`, `release`, `live_bytes`, `config`, the injected `*Ops`, one mutex, the
one-shot log), the same claim types (a `Tag` carrying `Owner` + `conv` + `dev`, a `ConvId`), the
same Ledger records (`note_alloc` / `note_free`), and the same MEM-1 rule (no raw allocation call in
the library; every driver act is an injected op). One name differs and one is missing, on purpose:
`registered_bytes` becomes `backed_bytes` (the device's counterpart of the host's pinned figure), and
there is no `retag` - the give-way between our own owners is the Ledger's `retag` on committed chunks
(`ledger.hpp:199-216`), and a sub-allocation has no Ledger chunk of its own to retag.

The sub-allocation is a free list over the range - first fit, split, coalesce on release - restricted
to granules that are actually backed, so `alloc()` never maps, never takes the Ledger's lock and never
touches the driver: the step's cost is the search, exactly as `host_arena.hpp:182-190` and ARCH 2.4's
"The only per-row costs are the comparisons" require. `alloc()` returns `kNoArenaSlot` when the backed
room has no fit, the same rule the HostArena's `alloc` uses ("ensure_ahead() must have stayed ahead").

### The QFN rules ported (the plan's ask: say which, quote file:line)

Every one is quoted in the header's comment block with its line, so a reader can check each against
the source. In short:

| rule | source | where it lives here |
|---|---|---|
| reserve once, map and unmap in chunks of the **device's** granularity, and neither moves | `engines/qfn/include/strata/core/vmm.hpp:3-4,56-59` | `reserve()` + `ensure()` + `address_of()` |
| "Maps chunks [lo, hi) that are not mapped yet ... false: out of memory (**what was mapped stays mapped**)" | `vmm.hpp:66-68` | `ensure()` returns false at the refusal and leaves the granules it already backed backed (pinned by the test's 17th-chunk case) |
| a granule whose access could not be set is unmapped and dropped again, so none counts as backed without access | `engines/qfn/src/core/vmm.cpp:239-243` (`commit_run`) | `back_chunk_locked()` |
| the relief is asked at most **24** rounds, and a relief that answers 0 stops the loop | `engines/qfn/include/strata/core/vmm_grow.hpp:44,49-50,66` | `back_granule()`'s `kReliefRounds` (pinned: a relief that keeps giving and a card that keeps refusing is asked exactly 24 times) |
| the ORDER: the room is asked for **before** the map is retried, the whole remaining shortfall at a time, and again while the relief keeps giving ("a card that gave 70 MiB and refused has more to give") | `vmm_grow.hpp:46-74` (`vmm_grow_room`) | `back_granule()` + `ask_broker()` |
| a driver-API refusal leaves `cudaGetLastError()` clean, so the failing call records itself | `vmm.cpp:64-78` | `device_arena_last_error()` in the backend file (pinned: the record names `cuMemCreate`) |
| reserve address space with no RAM committed; the addresses never move; give it back and re-ensure() takes it again - and nothing may be in flight | `include/maya/core/granule_arena.hpp:68-87, 100-103, 142-157` | `reserve()` / `address_of()` / `give_back()` + the step's fence |
| ROCm's map does not flush the GPU's translations, so a map is followed by a flush | `vmm.cpp:429-438` | the HIP branch's `flush_translations()` |
| the granularity is rounded up to 2 MiB chunks on a card whose minimum is 4 KiB | `vmm.cpp:330-332` | `kDeviceArenaGranuleBytes` + the HIP branch |

Not ported, and why: `vmm.cpp:196-207`'s exit watch (`vmm_exit.hpp`) guards a static destructor that
runs after the runtime tore itself down - a QFN static-pool accident, not a rule an arena owned by a
live object needs; the arena's destructor gives every granule back in order and is called while the
runtime is alive.

### Step 2 - the Ledger, the Broker and the fence

* **Every backing / release goes through the Ledger with its kind.** Each granule's backing is a
  `note_alloc(Where::device, dev, kNoNode, bytes, tag)` and each give-back a `note_free`, under the
  tag `reserve()` was given (its `Owner` + `conv` + `dev`). The sub-allocation makes **no** second
  note - it lies inside granules already counted, the same reason `host_arena.hpp:257-259` gives for
  not double-noting an adopted range. So the Ledger's `backed` figure *is* what is backed, and the
  test asserts that equality granule by granule, across a grow, a sub-allocation and a give-back, and
  back to zero at the arena's end.
* **A grow that does not fit asks the Broker** (`Broker::grow(conv, Where::device, dev, want,
  QuietPoint::decode_step_end)`, MEM-7's ranks 1..7) for the whole remaining shortfall, and retries.
  A grow the table cannot cover ends with `false` and the numbers - it never throws, and never refuses
  a request (MEM-9: "waiting is not refusing"). The ask runs **outside the arena's mutex** - see
  commit `d4e22067e4` below; that is not a detail, it is the difference between working and deadlocking
  on the card.
* **A release while a step runs waits for its fence.** `step_begin()` / `step_end()` /
  `pending_releases()` / `drain_releases()`. A release that arrives during a step does not free: the
  slot stays live, the granule stays mapped, the Ledger keeps counting it, and the free runs off the
  step's thread (the `mem` worker's `JobKind::unback` job, whose handler calls `drain_releases()`).
  This is the 1.3.3 stall: a prompt read growing its FP16 conversion buffer freed the old one with
  `cudaFree`, which waits for the whole GPU while a decode window on that GPU waits for the host - a
  deadlock over the driver's lock (CHANGELOG 1.3.3; the card test `gemm_grow_beside_spin_test`).
  ARCH 2.3 states the rule (work that frees memory a kernel may still touch waits only for the stream
  sets that can touch it - the decode set's step end, <= 1 step) and `mem_worker.hpp:23-25` states
  that such work is not a `mem` job until the quiet point has arrived. `give_back()` is the arena's
  quiet-point operation and refuses a range with live data in it.

### Step 3 - the backends

`runtime/mem/src/device_arena_backend.cpp` is the arena's raw-call boundary, exactly as
`backend_cuda.cpp` is the Ledger's (`tools/lint/raw_alloc.py` names `runtime/mem` as the ledger's own
home, so the raw names are allowed here and nowhere else in the runtime).

* **the fake one** - every test's. The test compiles THIS file against `src/gpu/fake/compat` first on
  the include path (the `gpu_fake_binding_selftest_test` pattern), so the entry-point resolution and
  the granule's map / access / unmap / release are the code the card would run.
* **CUDA VMM** - `make_vmm_ops(dev)`: `cuMemAddressReserve` / `cuMemCreate` / `cuMemMap` /
  `cuMemSetAccess`, resolved through the runtime's entry-point query so nothing links the driver
  library (`vmm.cpp:30-44`'s `resolve`, the same list).
* **HIP** - `make_pool_ops(dev)`: a **dynamic pool**, as today's engines do where the card has no
  virtual memory. Today's engines on such a card fall back to a plain allocation and say so
  (`engines/qfn/src/core/expert_cache.cpp:542`'s `routed_cudaMalloc`, `vmm.cpp:460-476`'s "this build
  has no virtual memory (Metal, gfx906 or ROCm older than 6)", `src/ds4/ds4_elastic.hpp:6-9`'s
  refusal); this makes that fallback a pool the arena grows and shrinks block by block instead of one
  whole allocation, which is what the pointer-table binding needs. Where the card **does** report
  virtual memory the same file's HIP branch gives the VMM ops (`hipMemAddressReserve` /
  `hipMemCreate` / `hipMemMap` / `hipMemSetAccess`, ROCm 6+), because QFN's own HIP path is exactly
  that (`vmm.cpp:269-456`). `make_device_arena_ops(dev)` picks, and `device_arena_reason(dev)` is the
  load's one line (`vmm.hpp:35-38`'s `vmm_reason`).
* **Metal** - the unified binding, **stated, not written**: one pool the device and the host share
  (ARCH 17.1, D-046 / D-049 - the Mac's arena fills to the footprint cap and gives way to K/V). Its
  ops are the pool's over the Metal build's own allocation, which `metal_compat` already forwards;
  nothing here compiles for it and no Metal code is added.

### Step 4 - the tests

`runtime/mem/tests/device_arena_test.cpp`, on `gpu::fake`, one module, 212848 checks. Two things make
it more than a bookkeeping test: the ops are the real backends compiled against the fake's shim (above),
and **every write and read goes THROUGH the arena's addresses** with the fake's `memcpy_sync`, which
resolves a device address only where a granule is actually mapped - so "backed" is proved by the bytes,
not by a counter.

The plan's eight, each a section of `main()`:

| the plan's | what is pinned |
|---|---|
| grow | a reserve backs nothing and counts nothing; `ensure_ahead` backs granules, charges them to the Ledger under the claim's owner, and the bytes read back byte for byte |
| shrink | `give_back` unmaps and un-charges granule by granule, and refuses a range with live data in it (saying why) |
| reuse | the space given back is re-taken at the same address, and the fresh granule is zeroed - a position never written reads zero, not the last conversation's bytes |
| addresses stay | a live allocation's address never moves across a neighbour's give-back and re-back, its bytes survive it, and the per-step ask answers the same figure while it lives |
| fragmentation over 10K random grow / release | 10K random ops over 512 granules: every one fits, no two live slots ever overlap, and at the end the coalesced free list is one block over the whole range |
| refusal + give-way | a grow the card refuses asks the Broker for the whole shortfall and lands, with MEM-7's one `mem.give{...}` line per give; a grow nothing can cover ends with `false` and never throws, with the driver's own words recorded; and the relief's round cap holds at 24 against a relief that keeps giving and a card that keeps refusing |
| release during a step | the release waits for the fence: nothing is freed on the step's thread, the granule cannot be given back while the release waits, and it runs off the step |
| accounting = what is backed | the Ledger's `backed` figure is exactly what is backed - granule by granule, across a grow, a sub-allocation (which makes no second note) and a give-back - and back to zero at the arena's end |

Two more the ported rules needed, and two the shape needs:

* a granule whose **access** could not be set is not backed (`vmm.cpp:239-243`), and **what landed by a
  refused call stays landed** (`vmm.hpp:66-68`) - the 17th chunk of a run refuses and the first 16 stay;
* the **pointer table**: a backend with no virtual memory takes the pool's shape, the one-shot notice
  says so, the blocks are real device memory (a write lands and reads back), and the caller asks for
  the current address per step (D-025);
* `make_device_arena_ops` picks the VMM ops where the card reports virtual memory;
* **the give-way reaches back into the arena** - see below.

**The tests bite.** Seven mutations of the library were run and each was caught: the fence removed
(the release frees during the step), the access rule removed, the Ledger note removed, the Broker ask
removed, the coalescing removed, `give_back`'s live-data refusal removed, and the relief-round cap
removed. The eighth - putting the Broker ask back under the arena's mutex - makes the test **hang**,
which is the deadlock (section 2).

## 2. The deadlock the expert cache would have hit (`d4e22067e4`)

`ensure()` first held the arena's mutex across the whole grow, the Broker ask included. That is fine
for a give-way that only hands back numbers, and fatal for the one this arena exists to serve: the
expert VRAM cache's rank-7 release frees the cache's slots (ARCH 1186's `DS4_ELASTIC_TAKE` row -
"expert slots' tail granules move to the conversation pool ... `release` at the quiet point unmaps
tail granules exactly as today"), and those slots are sub-allocations **of this arena**. So
`Broker::grow` -> `Evictable::release` -> `DeviceArena::release` re-enters a non-recursive mutex the
calling thread already holds.

The fix: `back_granule()` backs one granule under the mutex and asks the relief **outside** it - the
loop is still `vmm_grow.hpp:46-74`'s, and the two relief counters are the only arena state touched
across the call. The test's `ReentrantGiver` is an `Evictable` whose `release()` calls
`arena.release()` on a slot of the arena that is asking it. Verified by mutation: with the ask back
under the mutex the test hangs; with the fix it passes.

## 3. Checks run here, and their results

CPU only. No GPU, no engine, no `nvidia-smi`, no CUDA or HIP test binary run; the toolchain paths
appear only as the brief's HIP-syntax-check arguments and the sanctioned `nvcc`.

| check | command | result |
|---|---|---|
| CPU build (full tree) | `cmake -S . -B scratch/build-cpu -G Ninja -DMAYA_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release` then `cmake --build scratch/build-cpu -j 40` | rc 0, 550/550 targets, no errors. Four warnings, all pre-existing and outside this branch's diff (`models/nemochonk/kernels/dsa.cu:158`, `runtime/serve/src/engine_server.cpp:44`, two system headers) |
| ctest, the plan's test module | `ctest --test-dir scratch/build-cpu -R '^device_arena_test$' --output-on-failure` | **Passed**; `device_arena_test: 212848 checks OK`, rc 0 |
| HIP syntax check (never deferred; run once per code state, the last on the delivered state) | `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | rc 0: `app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 15 of 15, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201` - 647 sources; `runtime/` is 15 because `runtime/mem/src/device_arena_backend.cpp` is in it (confirmed in the configure's `compile_commands.json`; the tree's other runtime/ entries are the 14 that were there before) |
| CUDA compile of the backend file | `/usr/local/cuda-13.1/bin/nvcc -std=c++20 -Xcompiler -Wall,-Wextra -I runtime/mem/include -I include -c runtime/mem/src/device_arena_backend.cpp` (nvcc 13.1.115), and the same as `-x cu` | rc 0, no warnings, both object files built (never run) |
| raw-alloc lint | `python3 tools/lint/raw_alloc.py` | rc 0 (`runtime/mem` is the ledger's own home and is not scanned) |
| stdout lint | `python3 tools/lint/stdout_lint.py` | rc 1 - **pre-existing**, 31 failures, all in `engines/qfn/src/core/*_test.cpp` (the allowlist is stale for them); none in any file this branch touches (`runtime/mem/tests/` is not a scanned root) |

`tools/review_lint.py` is the review conformance lint (its own docstring: "A migration review
(REVIEW-RESULT.md) must carry ..."); this is a report, not a review, so it does not apply and is not
listed as a check.

One HIP-syntax run (`scratch/hip-check4.log`) was killed by the harness when the shell that launched it
timed out - its log is empty and it checked nothing; the run above was re-launched detached
(`scratch/hip-check5.log`) and is the result quoted.

The full ctest suite, the card gates and the push are the manager's (section 6).

## 4. What `experts::Residency` and `sched::Scheduler` need from it

The plan's last line, and the plan's second line's two sources: `ref/REPORT-p7-glm-port-1.md:247-252`
lists `mem::DeviceArena` among the runtime's P3 pieces that are part 2's entry condition, so with this
library the condition is met on the memory side. `ref/BLOCKED.md:18-21` lists exactly these two as the libraries the rest of MM3-1 cannot be coded
without - "`mem::DeviceArena` does not exist: `runtime/mem/include/saguaro/mem/` has no
`device_arena.hpp` ... Blocks the VMM migration", and "`sched::Scheduler` does not exist:
`runtime/sched/` carries only `displace.hpp`" - and
`ref/REPORT-p7-mm3-port-2.md:139-143` says the same for MM3's `mm3_vmm.hpp`. Neither is blocked by
anything here any more; what each needs to *use* it is below.

### `experts::Residency` (ARCH 52: "experts/ ExpertResidency (VRAM cache, RAM tier, file tier, peer; per-rank counters) [Evictable]")

1. **One arena per card for the VRAM cache's slots.** `reserve(cache_bytes, dev,
   Tag{Owner::experts, conv, dev})` at load, `ensure_ahead` ahead of the fill (the mem worker's
   `JobKind::back`), `alloc(slot_bytes)` per slot, `release(id)` on a swap-out. The granule is the
   unit the tail gives and re-takes - ARCH 1186's `DS4_ELASTIC_TAKE` row is the shape it replaces
   (`ds4_elastic.hpp`'s `tail_give` / `tail_take_back` unmap and remap the expert tail's granules).
2. **`Evictable::release(where, dev, want, quiet)` maps onto two arena calls in one order:** release
   the cache's slots first (`DeviceArena::release`, which waits for the fence during a step), then
   `give_back` the now-free granules at the quiet point. The arena's `give_back` refuses a range with
   live data in it, so that order is the contract, not a preference.
3. **The give-way's round trip is now safe** (`d4e22067e4`): the residency's `Evictable` is called
   from inside the arena's own `ensure`, because the arena's bytes are what the cache holds. The ask
   runs outside the mutex and the test pins it.
4. **`address_of(id)` per step.** The kernels read each expert row's base from a device table (ARCH
   5.5's pointer-table binding, 8 B per row per part, updated by a captured memcpy node), so the
   residency writes the slot's current address into that table each step - and on a card with no
   virtual memory that is the only way the row is reachable at all (D-025).
5. **The Ledger's per-rank counters** (ARCH 52, D-032): the arena records every granule under the tag
   it is handed, so the residency passes the rank's tag and reads `ledger.bytes(Owner::experts, ...)`.
   `relief_asks()` / `relief_bytes_given()` are the give-way's readings for the residency's own
   counters (`vmm_grow.hpp:34-38`'s `VmmRoomStat` in the arena's words).
6. **What it does not get, and must keep:** no heat / LRU / home metadata (that is the residency's),
   no RAM tier, no file tier, no peer (the arena is the card's pool only), and no `offer()` - the
   residency implements `Evictable` itself and the arena is its backing.

### `sched::Scheduler` (ARCH 47, 188-199's step loop, 732-773)

1. **The step loop's two per-row lines** (ARCH 196-197) read the arena directly:
   `ensure growth -> per row: pos + window <= backed_hi ? else wait on the pre-grow (counted)` takes
   `backed_hi` from `backed_bytes()`, and `pre-grow -> per row: backed_hi - pos < 4096 cells ? post a
   back job to mem` posts `JobKind::back` to the `MemWorker`, whose handler calls `ensure_ahead`.
   The step's own cost is `alloc()`'s search - no driver call, no Ledger lock, no map (ARCH 2.4).
2. **The fence.** The scheduler's step loop brackets each step with `step_begin()` / `step_end()`; at
   the step end it posts the pending releases to the `mem` worker (`JobKind::unback`, whose handler
   calls `drain_releases()`), so no free ever lands on the sched thread. This is the rule that keeps
   the 1.3.3 stall from coming back through the new pool.
3. **Admission and the Broker.** A claim's bytes come from the arena's tag (the conv), and the arena's
   grow ask IS the Broker's grow - the scheduler owns the Broker (ARCH 169: "Broker, claims"), so it
   must hand the arena the same instance and keep the one-thread discipline (`broker.hpp:13-14`: the
   Broker has no internal lock).
4. **Displacement and pause** (SCHED-9, ARCH 588-608): a paused conversation's window is `give_back`
   over its range at the quiet point - the arena's quiet-point operation - and its resume re-`ensure`s
   it, at the same addresses.
5. **What it does not get:** rows, `StepPolicy`, ranks, the ReadPipeline, displacement. None of that
   is here; `runtime/sched/` still carries only `displace` and `host_loop`. The arena is
   memory, and nothing else.

## 5. Files changed

```
 CMakeLists.txt                                   |  23 +-
 runtime/mem/include/saguaro/mem/device_arena.hpp |  389 +
 runtime/mem/src/device_arena.cpp                 |  507 +
 runtime/mem/src/device_arena_backend.cpp         |  485 +
 runtime/mem/tests/device_arena_test.cpp          |  593 +
```

Nothing else. No engine, no `serve/`, no `models/`, no generated file, no spec rule touched (no
`@rule` tag is added and `spec.lock` is unchanged - the new test is untagged, the pattern
`runtime/mem/tests/binding_test.cpp` already uses, because the measured clauses of PERF-7 / MEM-2 are
card work).

## 6. The GPU work owed to the manager (listed, none run here)

The cards serve other work; every one of these needs a card.

1. **The arena on a card.** The HIP syntax check and the CUDA compile are compile-only. The VMM path
   (`make_vmm_ops`) has never run against a real driver: `cuMemAddressReserve` / `cuMemCreate` /
   `cuMemMap` / `cuMemSetAccess` / `cuMemUnmap` / `cuMemRelease` / `cuMemAddressFree`, and the HIP
   branch's `hipMem*` + `flush_translations()`. One card per backend (a T4 and a P40 on CUDA, the
   RX 9070 XT on HIP) loading the arena, backing a range, writing through it, giving it back and
   re-taking it.
2. **ARCH 20's remap A/B** (ARCH-saguaro.md 1225-1262's question and pass bar - the measurement this
   library exists to feed; the plan itself sets no card gate): bind 280 granules <= 5 ms p99, unbind
   <= 5 ms p99, no blocking beside a busy kernel (5a, while a decode-like loop runs on two other
   streams), 1,000/1,000 bitwise, first replay <= 1.05x steady; and the pointer-table variant's cost
   against D-025's 0.5 % of a T4 decode step at 1 and 4 rows (~63 us). The arena's `address_of()` per
   step is what that section's item 5 measures.
3. **The 1.3.3 stall's card test against the fence** - `gemm_grow_beside_spin_test`'s shape, with the
   arena's release deferred by the fence instead of freed on the read's thread.
4. **The full ctest suite on the box**, and the push.

## 7. Open questions

1. **"HIP (dynamic pool, as today's engines do)" - my reading.** No such API exists in the tree (no
   `hipMemPool`, no `cudaMallocAsync`, no "dynamic pool" anywhere), so I read it as: the HIP arena is
   backed by a pool of device blocks taken as they are used and given back when the granules are -
   the plain-allocation fallback today's engines already take where the card has no virtual memory
   (`expert_cache.cpp:542`, `vmm.cpp:460-476`, `ds4_elastic.hpp:6-9`), made dynamic. If the manager
   meant something else - the CUDA/HIP **graph** memory pool (`Owner::graph_pool`), or DS4's
   load-time granule pool (`ds4_elastic.hpp`'s `Pool`, whose granules are made at load and grown by
   taking the expert tail) - the change is small and local: the ops are injected, so only
   `make_pool_ops()` (and which one `make_device_arena_ops()` picks) moves.
2. **`mem::Backend` still has no VMM family.** `ref/REPORT-p7-mm3-port-2.md:141` names it as a gap
   ("`mem::Backend` has no VMM family"). I did not extend it: the arena's ops are injected (the
   `HostArenaOps` pattern) and `make_cuda_backend()` stays the Ledger's pointer backend, so
   `Ledger::commit` still allocates whole blocks. If the manager wants the Ledger itself to allocate
   through VMM - so a `Reservation`'s chunks are mapped granules and `unback` is a sub-chunk unmap,
   which `ledger.hpp:170-173` says "arrives with the DeviceArena in P3" - that is a second change to
   `Backend` + `backend_cuda.cpp`, and it is the manager's call whether it rides here or with the
   engine adoption.
3. **The sub-allocation is by bytes, not by row.** `experts::Residency`'s fixed-size slots fit it
   fine, but a caller with a fixed row count may want a slot-shaped allocator (a size-classed free
   list) so a row's address is derivable from its index. Not built; the free list is the arena's
   whole answer to fragmentation and it is tested over 10K random ops.
4. **`kReliefRounds = 24` is QFN's number, carried over unmeasured.** A card that keeps refusing is
   asked 24 times per granule. Whether 24 is right for the runtime's give-way (whose relief is the
   compiled table, not one expert cache) is a measurement, not a code question.
5. **The fence is per arena.** Two arenas (a K/V window and the expert cache) each bracket their own
   step. A step that must fence both needs both bracketed - the scheduler's call, and the reason
   `step_begin()` / `step_end()` are on the arena and not on a global.
6. **`give_back` is all-or-nothing per call** and refuses a range with live data in it. A caller that
   wants a partial give-back splits the range. Stated, not built.
7. **`ensure` / `give_back` run on one thread** - the `mem` worker, or the caller at a quiet point -
   as the Broker's single-threaded ownership requires (`broker.hpp:13-14`). Concurrent `ensure` from
   two threads is untested and forbidden by that rule; the mutex keeps the tables honest but not the
   order of two growers' asks.
8. **The CMakeLists change to `saguaro-model`.** The backend file is added to its GPU source list so
   the HIP syntax check and a CUDA build compile it (the plan's item 4 asks for both). Nothing calls
   it. If the manager would rather the file stayed out of the production target until an engine
   adopts it, the alternative is a small `saguaro_mem_device` static library both link - a one-line
   change, and the manager's preference.