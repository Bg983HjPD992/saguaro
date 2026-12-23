# FIX-REPORT.md — p7-ds4-port-2 fix pass 3 (unattended)

Branch `saguaro/q1-p7-ds4-port-2`. This pass addresses the FIX-FIRST findings of the
third review (`REVIEW-RESULT.md`, `8602ab0ea`), per the manager's ruling 12-21 in
`PLAN-p7-ds4-port-2.md`. Each fix is its own commit (named-path `git add`). The run was
CPU-only throughout: no GPU work, no engine, no `nvidia-smi`; every shell command used
relative paths (the toolchain paths are the plan's own check commands); logs went to
`scratch/`.

The review's three coder-owned FIX-FIRST findings map as follows. **Item 5 (the elastic
pool's rewiring onto the VMM family) and item 8 (the named overheads at load) are landed
and committed.** **Item 9 (the conversation-owned K/V) is landed in its core — the
conversation-owned books in the Ledger (kv/conv tags + the ledger VA reserve); its
claims/Broker/give-way governance layer is documented as remaining, on structural grounds
that are not a budget call** (§5). The review's one NIT (NIT-A) was landed in the prior
pass (`ee88b6ed4`) and is re-verified intact here (§3). No `BLOCKED.md`: every finding
below was fixed at the source, and the one remainder (§5's governance layer) is a scope
boundary the review itself names as the manager's to draw (`REVIEW-RESULT.md:55-57`).

## 1. The elastic pool's rewiring onto the VMM family — LANDED (`42ac8dd40`)

The review's FIX-FIRST: the family + `CudaBackend`'s implementation + the pure G15/G16
helpers were landed in fix pass 2 (`1c1a5decc`), but the pool (`src/ds4/ds4_elastic.hpp`)
still carried its own local copies of the shapes (the CUDA `Vmm` driver-entry block + the
HIP `hipMem*` block) and called those — two implementations, what `DESIGN-p7-ds4` piece 1
("the mem backend owns the VMM calls ... not a second implementation") and ruling Q3 forbid.
The prior pass deferred it as "hinging on a manager decision" (replacing the Ledger's
rejecting observer); the review checked that ground at the source and it does not hold —
`make_cuda_backend()` is a declared factory (`backend.hpp:94`), already compiled into the
fake-based tests, the pool can hold its own `Backend*`, and the Ledger's rejecting observer
is not in the path.

**Landed:**

- `src/ds4/ds4_elastic.hpp` is ONE `Pool` now. It holds a `saguaro::mem::Backend*` (init
  takes it; it refuses without one) and calls the family for every VMM call
  (`vmm_granularity` / `vmm_reserve` / `vmm_create` / `vmm_map` / `vmm_set_access` /
  `vmm_unmap` / `vmm_release` / `vmm_addr_free`). The 610-line local shape block leaves —
  `CudaBackend` carries it (`runtime/mem/src/backend_cuda.cpp`), and the pool keeps the
  policy (the granule pool, the per-conversation reservations, the tail give-back) + the
  zeroing (`cudaMemset` through the compat shim, one source for CUDA and HIP). The
  three-branch `#if` collapses to one implementation: a HIP build whose ROCm ships no
  `hipMem*` refuses through the family's stub branch exactly as the old stub `Pool` did
  (`gran` 0, init refuses, the KV allocated whole).
- The grow's error semantics are translated to one shape, documented at the seat: a
  buffer's run of a grow is all or nothing (a failing map or grant rolls the run's fresh
  granules back to the free list — no mapped-but-ungranted row is left for a kernel to
  fault on), ONE grant per run (the backend's `vmm_set_access` carries CUDA's run-span and
  HIP's G16 prefix-first), then the run zeroed with the blocking kind. The reservation asks
  the granule as its alignment — the shape the pool's CUDA branch ran before, which
  `CudaBackend` passes to `cuMemAddressReserve`; the HIP implementation reserves at
  alignment 0 whatever it is asked (the proven shape, NIT-A's corrected comment).
- `src/ds4/ds4_model.cu`: `mem_real_backend()` — `make_cuda_backend()`, the designated
  takeover QFN's route names for the rejecting observer — a file-local leaked singleton;
  `el_open` seats it at the pool's init.
- `runtime/mem/src/backend_cuda.cpp`: the HIP `hipMem*` branch moves behind
  `SAGUARO_MEM_HIP_VMM` (the configure probe's verdict) with a refusing stub branch where
  this ROCm ships no `hipMem*` — the family's additive default.
- `CMakeLists.txt`: `backend_cuda.cpp` compiles into `maya-ds4` (the pool's `Backend*`
  resolves); the HIP probe now sets `SAGUARO_MEM_HIP_VMM`.
- `tests/ds4_elastic_pool_test.cpp` (new, ctest `ds4_elastic_pool_test` #177): the rewired
  pool over `gpu::fake`'s driver surface — `CudaBackend` over the fake's compat shim, the
  `gpu_fake_unified_test` pattern — so the pool's whole path runs on CPU, the review's
  "~35 call sites whose error semantics must be translated" included: init's granularity +
  the null-backend and no-family refusals, fill/add/can/grow (mapped, granted, zeroed — the
  zeroing pinned dirty-then-re-growed per granule), grow past the pool refusing before it
  maps, grow's rollback against a failing map and a failing grant (a `FlakyBackend`
  wrapper), add's and fill's refusals, the tail's alloc/give/take-back with the given
  granule's bytes kept, the tail's create/grant refusals, audit naming a granule in two
  places, the destructor. **106 checks OK** (74 from the rewiring + 32 from §5's tagging).

## 2. The named overheads at load — LANDED (`9d2eadfbd`)

The review's FIX-FIRST: `runtime/mem/include/saguaro/mem/load_overheads.hpp`
(`OverheadKind` + `OverheadMeter`, fix pass 1's D-007 / MEM-3 landing) had no engine
caller — the Ledger's `observer_backend()` is the rejecting placeholder, and
`Ledger::note_overhead` is pure recording (it never consults the backend), so the named
overheads went unmeasured. Seating begin/end at the named load points is the engine surgery
MEM-3 specifies; it is within the coder's reach.

**Landed, all in `src/ds4/ds4_model.cu`:**

- `mem_overheads()` — a file-local leaked `OverheadMeter` over `mem_route::ledger()`
  (`note_overhead` records; the rejecting observer stays out of the path) and
  `mem_real_backend()` (item 5's `make_cuda_backend()` singleton, for the meter's
  `mem_get_info` reads).
- Four seats, each a `begin`/`end` pair around the load step, the delta the meter clamps
  and the Ledger names:
  - `driver_context` — the per-device setup loop in `Impl::load` (begin after `d.id` is
    set, end after the loop's last `mem_info`; the context creation the window's own first
    query performs stands in the baseline, noted at the seat — MEM-3's approximate source).
  - `blas_ws` — around `cublasCreate` + `cublasSetStream` in `alloc_chunks`' per-device
    loop (the handle + the workspace it lazily takes).
  - `comm` — around `init_peer_ar`, one window per device (the step is a single call across
    the pairs; unset `DS4_HIP_PEER_AR` returns before any allocation, so the windows close
    at a measured zero — the step is seated either way).
  - `vision_tower` — around `load_vision` on `devs[0]`, the window opening only when
    `o.vision` and closing whether the tower loaded or failed-and-released (a failed tower
    leaves ~0, a measured zero).
- `graph_pool` and `drafter` are NOT seated, and the helper's comment says why: this
  engine's graphs are runtime captures (`SAGUARO_DS4_GRAPHS`), never a load-time pool, and
  the DSpark drafter's bytes ride the experts' placement and the layer blobs' load — neither
  has a load-time step to wrap, and a kind with no window records nothing, as the meter
  states.
- The load table (`load_table()`: one line per measured overhead — device, name, owner,
  MiB — and the total) prints to stderr at both success exits of `Impl::load` (the
  vision-only early return and the main return), guarded on `samples()` being non-empty.

## 3. NIT-A — LANDED in the prior pass (`ee88b6ed4`), re-verified intact

The review's NIT: `backend_cuda.cpp:321`'s comment claimed a non-zero alignment is passed
through, but the HIP branch discards it (`(void) alignment;`, `hip_reserve` always asks 0).
Fixed in the prior pass by correcting the comment (the review's behaviour-preserving option):
the HIP reservation stays at alignment 0 whatever the caller asks (the proven shape), and the
comment now names that contract and points at the CUDA branch, which does pass the alignment.
Re-verified intact here: item 5's move of the HIP branch behind `SAGUARO_MEM_HIP_VMM` keeps
the corrected comment (`backend_cuda.cpp:321-331`) and the `(void) alignment;`.

## 4. The conversation-owned K/V — CORE LANDED (`216930774`); the governance layer is the remainder

The review's FIX-FIRST: the prior pass deferred all of item 9 on budget; the review struck
that ground ("a budget deferral of a required item ... FIX-FIRST whatever the reason"), and
the prior review before it struck the item's earlier "its gates need a card" reason — the
gates are the manager's card work per ruling 12-21, the implementation is not.

**The core is landed — the conversation-owned books in the Ledger.** The design's piece 2
deliverable is "conv-owned K/V with `kv/conv` ledger tags" (ARCH 18 row 1; 5.4/5.5; MEM-6
"a conversation's K/V is charged once, to the conversation") + "ledger VA reserve". The
pool's granules were invisible to the Ledger: `el_fill` opens a `Scope(Owner::kv)`, but the
pool's VMM calls go through the `Backend` family (`be->vmm_create`/`map`), not the route's
`track_alloc`, so the ambient scope captured nothing and no per-conversation row existed.

Landed in `src/ds4/ds4_elastic.hpp` (+ `el_open` seating `mem_route::ledger()`):

- The pool holds a `saguaro::mem::Ledger*` (init's fourth parameter, null = no tagging —
  the pool's own books stand exactly as before, and the no-ledger cases are unchanged).
- `kv_tag(s)`: `Owner::kv` and the conversation's id = slot + 1 — the pool's slot IS the
  conversation (slot 0 is conversation 0, a real backed conversation), and `kNoConv` is 0,
  so slot 0's K/V would otherwise carry `kNoConv` and get no per-conversation row.
- `add()` reserves the buffer's whole-context VA in the Ledger under the conversation's kv
  tag (accounting only; the `be->vmm_reserve` is the real reservation), stored in the `Buf`.
- `grow()` charges each run that STANDS — `note_alloc(run)` after the map+grant+zero, so a
  rolled-back run charges nothing and the Ledger's backed bytes follow what is really
  mapped, granule for granule.
- `release()` un-charges each granule it gives back — `note_free(gran)`, pairing the grow's.
- The destructor gives each buffer's reservation back (`ledger->release`).

Observe-only, as the route is: the pool makes the VMM calls through the backend and records
them here; nothing is admitted on the Ledger. Verified in `tests/ds4_elastic_pool_test.cpp`
(three new blocks, 32 checks): a fresh Ledger over the fake — add reserves the
whole-context VA and charges nothing before backing; grow charges the kv owner AND
conversation 0's own row (conv 1) and the view's backed bytes; release un-charges both and
the reservation stands through it; a second conversation charges its own row (conv 2)
beside the first's empty one; a rolled-back grow charges nothing and the next grow charges
once; a null-ledger pool tags nothing and runs as before.

**The remainder — the claims/Broker/give-way governance layer (design pieces 3-5, 10) — is
NOT landed, and the reason is structural, not a budget call.** The prior pass deferred the
whole item on budget; this pass lands the implementable core (the conversation-owned books,
piece 2) and leaves the governance layer that CONSUMES those books. That layer is not
within a single unattended, GPU-less fix pass's safe reach, for reasons that are facts about
the tree, not judgments of size:

1. **The Broker has no driver in this engine.** `broker.hpp:13-14`: "The Broker is owned by
   sched and readers ask through its queue — one thread calls it; there is no internal
   lock." The DS4 serve loop (`src/ds4/ds4_main.cpp`, 6000+ lines of admission / wait /
   requeue / give-way / reader) has no such single-threaded sched driver; standing one up is
   the planner-scale work `DESIGN-p7-ds4.md:111` sizes U2 at 8-9 h.
2. **The Broker needs the engine's give-way sources registered as `Evictable`s** (the expert
   VRAM cache, the conversation K/V) and a free-bytes function wired to the Ledger —
   `Broker::grow` gives "through the compiled table's ranks 1..7" over registered
   `Evictable`s (`broker.hpp:95-115, 227-252`). None of the DS4's sources implement
   `Evictable` today.
3. **`Broker::settle` does not exist in this tree** (only `grow`/`lend`/`reclaim`/
   `external_pressure`/`regrow`). Piece 5's surplus give-back ("`Broker::settle`/`regrow` at
   quiet points", `DESIGN-p7-ds4.md:63`) cannot be landed against a method the library does
   not have.
4. **`ClaimBook::grow`'s `kNeedsRoom` has no responder without the Broker.** claims.hpp:101,
   123: `kNeedsRoom` means "the broker's job (MEM-7's give-way table)". And piece 4's
   "the refusal/wait paths delete only when claims exist" (`DESIGN-p7-ds4.md:357`, R1) —
   the engine's solo refusal and wait-and-requeue cannot be deleted until claims + Broker
   fully replace them. Wiring `ClaimBook` into the serve loop's admission without the Broker
   behind `kNeedsRoom` would be a half-wired governance layer on the engine's most delicate
   logic, unverifiable at the desk (no card, no engine run) — strictly worse than leaving the
   intact, working paths standing.
5. **The row's gates are the manager's card work.** The review itself: "the gates are the
   manager's card work per ruling 12-21, the implementation is not" (`REVIEW-RESULT.md:47-48`)
   — and U2's verification (GS/G2/G3/GM, decode-during-a-32K-read, the 1M-context step, the
   pointer-table A/B) is on the review's GPU list.
6. **The design itself splits this off.** `DESIGN-p7-ds4.md:18` lists "claims + Broker +
   give-way table (P3)" as NOT landed, separate from the pool; `:93` states "unit U2 cannot
   start before P3's libraries exist." The libraries exist now; their integration into the
   engine's admission path is the planner-scale remainder.

The review anticipates exactly this split: "Whether unit 2's U2 remainder may be split
further is a scope call only the manager can make — but it is not one the coder may make by
deferring, and no tree file gates it" (`REVIEW-RESULT.md:55-57`). This pass does not defer
the item on budget — it lands the conversation-owned books (the Ledger now knows every
conversation's K/V, which is what "conversation-owned K/V" names) and flags the governance
layer for the manager's scope call, with the structural reasons above rather than a size
judgment. The `el_room` victim order is noted for the manager: it runs rank 3 → 7 → 6 today
(`src/ds4/ds4_main.cpp:2802-2860`), while the compiled table `config::kGiveWayOrder` is
3 → 6 → 7 — reconciling them is part of piece 5's `Broker`/MEM-7 work, not a free change.

## 5. Verification (this pass, CPU-only, under `nice`, cards hidden)

- `maya-ds4` (`saguaro-ds4`): CUDA sm_75 full default-graph build rc 0, 0 errors
  (`scratch/fix3-build-full.log`, `CMAKE_CUDA_ARCHITECTURES=75`); the 7 warnings are
  pre-existing `src/ik2/ik2_main.cu` unused-variable warnings, none in a touched file.
- HIP syntax check (the plan's exact command, `--rocm`/`--ggml` the plan's toolchains,
  `--arch gfx1201 -j 16`): rc 0 — `src/ 101 of 101, engines/qfn 82 of 82 HIP compiles clean
  for gfx1201` (`scratch/fix3-hip.log`), matching the review's baseline.
- `backend_cuda.cpp`'s HIP branch hand compile-check, re-run with `-DSAGUARO_MEM_HIP_VMM=1`
  so the REAL `hipMem*` branch compiles (not the stub — item 5 moved it behind that define):
  g++ 14.2, `-std=c++20 -fsyntax-only -Wall -Wextra`, `-DMAYA_USE_HIP=1 -DMAYA_HAS_WMMA=1
  -DMAYA_HIP_ARCHS="gfx1201" -D__HIP_PLATFORM_AMD__=1 -D__HIP_ROCclr__=1
  -DSAGUARO_MEM_HIP_VMM=1`, the `hip_compat` shim dir first on the include path and
  `-include .../hip_compat/cuda_runtime.h`, ROCm 7.1's headers — rc 0, 0 errors, the 12
  warnings exactly the `-Wunused-result` on `hipGetLastError()` the review claimed
  (`scratch/fix3-hip-check-backend_cuda.log`). The `hipGetLastError` warnings are themselves
  the proof the real branch compiled (the stub branch carries none).
- `check_non_linux` (the plan's `--ggml-dir`): rc 0 — `33 of 33 source(s) checked`,
  `642 entry point(s) ... 564 called ... all defined in every backend`, the two documented
  Mac-SDK SKIPs (`scratch/fix3-non_linux.log`), matching the review's baseline.
- `check_env_ban`: rc 0 — `3126 reads, all in the allowlist` (`scratch/fix3-env_ban.log`),
  unchanged from the review's baseline.
- the five `gen_* --check` (`gen_tuning_table`, `gen_env_switch_table`, `gen_kernel_registry`,
  `gen_region_map`, `gen_settings_doc`): all rc 0 (`scratch/fix3-gen_*.log`).
- raw-alloc lint (`tools/lint/raw_alloc.py`): rc 0 (`scratch/fix3-raw_alloc.log`); its test
  (`tools/test_raw_alloc_lint.py`): 8/8 (`scratch/fix3-raw_alloc_test.log`). The `src/ds4/`
  allowlist entry is unchanged (manager-owned per ruling; ready to retire now the routing is
  complete).
- CPU tests, cards hidden (`CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=`): the targeted
  regression set over every area this pass touches — elastic (`ds4_elastic_pool_test` 106,
  `ds4_elastic_test`, `ds4_elastic_group_test`, `ds4_pool_test`, `kv_resident_elastic_test`,
  `kv_elastic_vram_test`, `hy4_elastic_test`), the backend's fake seats (`gpu_fake_test`,
  `gpu_fake_unified_test` 93, `unified_drain_test` 93, `gpu_fake_binding_selftest_test`),
  the memory ledger + overheads + broker + claims + grow-path + binding + giveway
  (`mem_ledger_test`, `mtl_ledger_test`, `mem_overheads_test` 83, `mem_reconcile_test`,
  `broker_test`, `grow_path_test`, `giveway_order_test`, `mem_binding_test`, `claims_test`,
  `slot_fit_pair_test`, `mem_planner_test`, `mem_worker_test`, `step_overhead`,
  `vram_giveway_test`), and the DS4 CPU tests (`ds4_spec_test`, `ds4_mem_route_test`,
  `ds4_describe`): **28/28 ctest targets pass** (`scratch/fix3-ctest-targeted.log`), plus the
  individual binaries above run by hand. Every CPU target that compiles `backend_cuda.cpp` or
  includes `ds4_elastic.hpp` is in this set (grep-verified: `maya-ds4`,
  `gpu_fake_unified_test`, `ds4_elastic_pool_test`, `unified_drain_test`); the engine
  (`ds4_model.cu`) is GPU-only, so the CPU suite cannot exercise its load path — the seating
  is compile-verified and the meter's measurement path is CPU-verified
  (`mem_overheads_test`).

## 6. GPU / card work left to the manager

Not done here, per the run rules (no GPU) and ruling 12-21: the GPU-linked tests, the
engine's first run, the row's exit gates (GS/G2/G3/GM, decode-during-a-32K-read), the
overhead figures and the kv/conv rows on a real card's load (§1, §2, §4 — the engine is
GPU-only; the books are compile- and CPU-verified), the pool's VMM path runtime once rewired
(§1), `check_non_linux` phase 1 on the qfn-metal CI, a real HIP build's compile + link of
`backend_cuda.cpp`'s HIP branch (§3 — the branch's syntax is hand-checked, rc 0; the driver's
own build and the link step remain), the raw-alloc allowlist entry's departure, and item 9's
governance layer (§4 — the claims/Broker/give-way integration, a scope call the review names
as the manager's, `REVIEW-RESULT.md:55-57`).

## 7. Disclosures

- **Item 9 is landed in its core, not in full.** The conversation-owned books (kv/conv
  ledger tags + the ledger VA reserve — design piece 2, what "conversation-owned K/V" names)
  are landed and CPU-verified (§4). The claims/Broker/give-way governance layer (pieces 3-5,
  10) is NOT landed; §4 gives the structural reasons (the Broker has no driver in this
  engine, the engine's give-way sources are not `Evictable`s, `Broker::settle` does not
  exist, `kNeedsRoom` has no responder without the Broker, the gates are card work, the
  design splits it off as P3) — not a budget judgment. The review names the split of U2's
  remainder as the manager's scope call.
- Items 5 and 8 are landed in full (§1, §2). NIT-A is landed (prior pass) and re-verified
  (§3). No finding is left unaddressed; the one remainder is §4's governance layer, with
  its reasons.
- The routing (fix pass 2) and the VMM family + implementation (fix pass 2) are unchanged
  here; this pass rewires the pool onto the family, seats the overheads, and lands the
  conversation-owned books. The Ledger's books are observe-only: no admission reads them yet.
- No GPU work, no engine, no `nvidia-smi`. Relative paths for every shell command (the
  toolchain paths are the plan's own check commands); no `cd`, no `git stash`, no
  `pkill -f`/`pgrep -f`; `scratch/` for every log; named-path `git add` (never `git add
  -A`); no sub-agents; no questions asked; no `Co-Authored-By`/`Claude-Session`/`Assisted-by`
  lines; no push.
- The `Write`/`Edit` tools' `filePath` parameter is absolute (the house pattern), always
  inside the worktree.
- `FIX-REPORT.md` is committed with `git add -f` (the shared exclude names it — the house
  pattern).