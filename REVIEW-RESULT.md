VERDICT: FIX-FIRST

# REVIEW-RESULT.md - p7-ds4-port-2 (DS4 unit 2 of 3 onto the 1.4 runtime) - local agent review (fourth review, after fix pass 3)

Read-only review of `git diff 214cf38ce..HEAD` (30 commits; 22 files +2648/-996) at HEAD `f6417bd2d`, against
PLAN-p7-ds4-port-2.md (with MANAGER RULING 12-21), REPORT-p7-ds4-port-2.md and FIX-REPORT.md (fix pass 3).
Every load-bearing claim re-verified at the source and every plan-named check re-run first-hand, CPU-only,
nothing taken on either report's word. No GPU test binary, no engine, no `nvidia-smi` run (the cards serve
other work); the GPU list is at the bottom.

## Why FIX-FIRST (the headline)

Fix pass 3 landed real, verified work and closed everything the third review FIX-FIRST'd that is within the
coder's reach: **item 5 (the elastic pool's rewiring onto the VMM family) is landed in full** - the pool is ONE
`Pool` holding a `saguaro::mem::Backend*` and calling the family for every VMM call, its 610-line local shape
block is gone, the rewired pool runs its whole path on CPU over `gpu::fake` (ds4_elastic_pool_test, 106 checks,
run first-hand); **item 8 (the named overheads at load) is landed in full** - four seats (driver_context,
blas_ws, comm, vision_tower) with begin/end pairs verified at each, the two kinds with no load-time step said
so at the seat, the load table printed at both success exits guarded on `samples()`; **NIT-A is closed**
(the corrected comment at runtime/mem/src/backend_cuda.cpp:323-328, `(void) alignment;` intact). **Item 9's
core is landed and tested** - the conversation-owned books in the Ledger (kv/conv tags + the ledger VA reserve,
design piece 2): `kv_tag` charges each conversation's backed granules under `Owner::kv` with the conversation's
own row, `add()` reserves the whole-context VA, `grow()` charges only runs that stand, `release()` un-charges
granule for granule, the destructor gives the reservation back - 32 new checks, all read back through a fresh
Ledger.

**One required item is still not landed, and its ground is one the coder cannot fix - so this review is
FIX-FIRST with BLOCKED.md written alongside it (the run rule's shape for a manager-gated ground):**

- **Item 9's governance layer - the claims/Broker/give-way integration (design pieces 3-5, 10; U2's
  "admission gives claims and never refuses", the MEM-7 victim order at recent_s, `Broker::settle`/`regrow`
  surplus give-back, the reader's growth through the Broker queue, and the deletion of the refusal texts /
  `el_room`/`el_idle_victim`/`el_release`/`el_give_back_surplus` / `ds4_elastic.hpp` itself) - is NOT landed**
  (FIX-REPORT §4 states it plainly). The grounds given are structural, and **every one was verified at the
  source this round** (seats below) - this is not a budget or size judgment:
  1. **The Broker has no driver in this engine.** runtime/mem/include/saguaro/mem/broker.hpp:13-14: "The Broker
     is owned by sched and readers ask through its queue - one thread calls it; there is no internal lock."
     `src/ds4/ds4_main.cpp` (the 6000-line serve loop) references no `Broker` and no `ClaimBook` (grep-verified);
     standing a single-threaded sched driver up is planner-scale work (DESIGN-p7-ds4.md:111 sizes U2 at L, 8-9 h).
  2. **`Broker::settle` does not exist in this tree** - the library carries `grow`/`lend`/`reclaim`/`note_quiet`/
     `has_queued`/`external_pressure`/`regrow` only (broker.hpp, read whole); there is no queue API either
     (`has_queued` is loan-based). Piece 5's "surplus give-back becomes `Broker::settle`/`regrow` at quiet
     points" (DESIGN-p7-ds4.md:63) and piece 10's "the reader's growth goes through the Broker queue" cannot be
     landed against methods the library does not have; adding them is a runtime-library change the design puts
     in P3.
  3. **The engine's give-way sources are not `Evictable`s** - no `Evictable` implementation exists in src/ds4/ or
     models/ds4/ (grep-verified); `Broker::grow` gives only through registered `Evictable`s (broker.hpp:77-83,
     227-252). Registering the expert VRAM cache / the conversation K/V as Evictables is U3's Residency work
     (DESIGN piece 6), not this fix pass's.
  4. **`ClaimBook::grow`'s `kNeedsRoom` has no responder without the Broker** - runtime/conv/.../claims.hpp:45,
     102, 123: "kNeedsRoom ... the broker's job (MEM-7's table)". And DESIGN-p7-ds4.md:357 (R1): "the
     refusal/wait paths delete only when claims exist". Wiring ClaimBook into the serve loop's admission without
     the Broker behind `kNeedsRoom` is a half-wired governance layer on the engine's most delicate logic -
     unverifiable at the desk (no card, no engine run) - so the intact, working paths correctly stay standing.
  5. **The P2.5 binding verdict is pending and the tree says no coder round can produce it** - "rows bound at
     admission/resume per the P2.5 verdict" (DESIGN piece 2): runtime/mem/.../binding.hpp:79-87 carries the
     verdict table with `unknown` as the shipped default, "P2.5's measured remap verdict ... via the manager's
     CB0 card runs ... no coder round can produce it". This is a manager card action, not coder work.
  6. **The design itself splits this off as P3** - DESIGN-p7-ds4.md:18 lists "claims + Broker + give-way table
     (P3), conversation-owned K/V + binding (P3 item 6)" as NOT landed, separate from the pool; :93: "unit U2
     cannot start before P3's libraries exist." The libraries partially exist now (the Broker, the ClaimBook,
     the binding table - all landed, all tested); their integration into the engine's admission path is the
     planner-scale remainder the design itself does not put in this unit's reach.
  7. **The row's gates are the manager's card work** per ruling 12-21 - U2's verification (GS/G2/G3/GM,
     decode-during-a-32K-read, the 1M step, the pointer-table A/B) is on every review's GPU list.

  The third review named this exact split as the manager's to draw: "Whether unit 2's U2 remainder may be split
  further is a scope call only the manager can make" (REVIEW-RESULT.md at 8602ab0ea, lines 55-57 - re-quoted
  accurately by FIX-REPORT §4). This pass did NOT defer item 9 on budget: it landed the implementable core
  (piece 2's deliverable - the conversation-owned books - which is what "conversation-owned K/V" names at the
  Ledger level) and flagged the governance layer for the manager with the structural reasons above. What the
  manager must now decide is the scope call itself: either (a) accept the landed core as unit 2's
  conversation-owned K/V deliverable and schedule the governance layer as its own unit, as DESIGN-p7-ds4.md's
  own P3/U2 split does, or (b) direct the coder to land specific pieces together with the library work they
  entail (`Broker::settle` + a queue, Evictable registrations for the engine's sources, the P2.5 verdict from
  the CB0 card runs). That is a scope decision only the manager can make - hence BLOCKED.md, per the run rule.

**No other finding.** The pass's code is sound (verified site by site below); the prior reviews' findings all
remain fixed (re-verified); no test was weakened; nothing outside the repo, no secrets, no generated file.

## What fix pass 3 changed (verified at the source)

- **Item 5 - the pool rewiring (`42ac8dd40`), verified against the old pool line by line:**
  - `src/ds4/ds4_elastic.hpp` is ONE `Pool`: it holds a `saguaro::mem::Backend*` (`init`'s third parameter,
    refusing without one - ds4_elastic.hpp:89-91) and calls the family for every VMM call
    (`vmm_granularity`/`reserve`/`create`/`map`/`set_access`/`unmap`/`release`/`addr_free`). The old file's
    CUDA `Vmm` driver-entry block and HIP `hipMem*` block (scratch/old-ds4_elastic.hpp, read whole) are gone;
    `CudaBackend` (runtime/mem/src/backend_cuda.cpp) carries both - the CUDA branch passes the alignment to
    `cuMemAddressReserve` (backend_cuda.cpp:116-124), the HIP branch (behind `SAGUARO_MEM_HIP_VMM`,
    backend_cuda.cpp:165) reserves at alignment 0 (the proven shape, the corrected NIT-A comment), and the
    refusing stub branch (:382) keeps the pre-family behaviour where a ROCm ships no `hipMem*`.
  - The grow's error semantics are translated to ONE shape, and the translation is faithful to the old HIP
    branch (the safer of the two old shapes): a buffer's run is all or nothing - a failing map breaks the loop,
    a failing grant or zero rolls the run's fresh granules back to the free list (ds4_elastic.hpp:174-192,
    identical in shape to the old HIP grow's rollback), ONE grant per run through `vmm_set_access` (the backend
    carries CUDA's run-span and HIP's G16 prefix-first with the per-process remembered form - the old
    `hip_grant`'s logic, moved verbatim), then the run zeroed with the blocking kind. The old CUDA branch's
    "what was mapped stays" (old file :159, :180-186) gave way to that rollback - a deliberate, documented
    error-path change (the FIX-REPORT and the seat's comment both say so), strictly safer: no mapped-but-
    ungranted row is left for a kernel to fault on. The success path is equivalent to both old branches
    (same map→grant→zero order, same reservation at the granule as alignment - the old `add`/`tail_alloc`
    asked `gran`, old file :126, :273).
  - The zeroing is `cudaMemset` (blocking) through the compat shim (`#define cudaMemset hipMemset`,
    include/maya/hip_compat/cuda_runtime.h:178) - one source for CUDA and HIP, and the hy4 engine's card-proven
    shape for VMM-backed rows (src/hy4/hy4_model.cu:4685-4693: "It is the blocking kind on purpose ... the wait
    is what guarantees the span is zero when a kernel first names it" - the new pool's comment at
    ds4_elastic.hpp:159-161 carries the same reasoning; the old DS4 CUDA branch's `cudaMemsetAsync` +
    `cudaStreamSynchronize(0)` and the old HIP branch's `hip_zero`'s `hipMemset` are the same wait).
  - `src/ds4/ds4_model.cu`: `mem_real_backend()` - `make_cuda_backend()`, a file-local leaked singleton (the
    designated takeover QFN's route names, engines/qfn/include/strata/core/mem_route.hpp); `el_open` seats it
    at the pool's init (ds4_model.cu:2118). The refusing paths are unchanged: no VMM on a card → granularity 0
    → `init` false → `el.reset()` + the one NOTE message, every conversation's KV allocated whole - the same
    outcome the old CUDA/HIP/stub branches gave (verified against the old `init`/`granule`).
  - CMake: `backend_cuda.cpp` compiles into `maya-ds4` (CMakeLists.txt:1398-1404); the HIP probe now sets
    `SAGUARO_MEM_HIP_VMM` (:1499-1503); `MAYA_USE_HIP` reaches the file through `maya_hip_runtime`'s
    INTERFACE definition (cmake/hip_backend.cmake:125, linked at CMakeLists.txt:1440) - the branch selection is
    correct on both toolchains. `SAGUARO_DS4_HIP_VMM` is read by NOTHING now (git-grep verified; the only
    remaining mentions are DESIGN-p7-ds4.md's historical rows, which describe the pre-port tree).
  - `tests/ds4_elastic_pool_test.cpp` (new, ctest): the rewired pool over `gpu::fake` - CudaBackend over the
    fake's compat shim, the gpu_fake_unified_test pattern. Run first-hand: **106 checks OK**. It exercises the
    translation's risky parts for real: grow's rollback against a failing map AND a failing grant (a
    FlakyBackend wrapper), the zeroing pinned dirty-then-re-growed per granule, the tail's give/take-back with
    the given granule's bytes kept, add's/fill's/tail's refusals, audit, the destructor, and the additive
    refusals (a BareBackend's family). `maya-ds4` + the CPU targets that compile the pass-3 code (`backend_cuda.cpp`
    in `ds4_elastic_pool_test` / `gpu_fake_unified_test` / `unified_drain_test`, the pure-helper header in
    `ds4_elastic_test`) were force-recompiled from source this round: rc 0, 0 warnings (scratch/review4-build*.log).
- **Item 8 - the named overheads (`9d2eadfbd`), verified at each seat:**
  - `mem_overheads()` - a file-local leaked `OverheadMeter` over `mem_route::ledger()` + `mem_real_backend()`
    (ds4_model.cu:1249-1256). The Ledger's `note_overhead` is pure recording - it touches no backend
    (ledger.hpp:115-121) - and the meter takes its `Backend&` as an independent constructor parameter
    (load_overheads.hpp:83), so the route's rejecting observer is never consulted. Verified.
  - Four seats, each a begin/end pair around the named load step: `driver_context` - the per-device setup loop
    in `Impl::load` (begin after `d.id` is set, end after the loop's last `mem_info`; the window's own first
    query's context creation stands in the baseline, noted at the seat - MEM-3's approximate source);
    `blas_ws` - around `cublasCreate` + `cublasSetStream` in `alloc_chunks`; `comm` - around `init_peer_ar`,
    one window per device (unset `DS4_HIP_PEER_AR` returns before any allocation, the windows close at a
    measured zero); `vision_tower` - around `load_vision` on `devs[0]`, opening only when `o.vision`. The
    `driver_context` window's baseline is read on the right device: `CudaBackend::mem_get_info` sets the
    queried device and restores the caller's (backend_cuda.cpp:472-489). The delta is clamped at zero and the
    named row kept even at zero (load_overheads.hpp:101-121) - "a measured zero" is right.
  - `graph_pool` and `drafter` are NOT seated, and the reason is at the seat (ds4_model.cu:1240-1247): this
    engine's graphs are runtime captures (`SAGUARO_DS4_GRAPHS`), never a load-time pool, and the DSpark
    drafter's bytes ride the experts' placement and the layer blobs' load - neither has a load-time step to
    wrap, and a kind with no window records nothing (the meter states so, load_overheads.hpp). Verified
    against the meter's own semantics.
  - The load table prints to stderr at both success exits (the vision-only early return and the main return),
    guarded on `samples()` being non-empty. `mem_overheads_test` (the meter's CPU path) passes (run first-hand).
- **NIT-A (`ee88b6ed4`), re-verified intact through item 5's move:** backend_cuda.cpp:321-331 - the HIP
  `vmm_op_reserve`'s comment now names the contract (HIP reserves at alignment 0 whatever the caller asks - the
  proven shape - and points at the CUDA branch, which passes the alignment through), and `(void) alignment;`
  is unchanged. Behaviour-preserving, the review's own option.
- **Item 9's core - the conversation-owned books (`216930774`), verified against the Ledger's API:**
  - `kv_tag(s)` = `Owner::kv` + `conv = s + 1` (ds4_elastic.hpp:79-84). The mapping's premise verified: the
    pool's slot IS the conversation and slot 0 is a real backed conversation - ds4_model.cu:5519 ("elastic KV:
    conversation 0's too, backed as it is used") - and `kNoConv` is 0 (types.hpp:26), so slot 0's K/V would
    otherwise carry `kNoConv` and get no per-conversation row. The seat's comment names the reconciliation
    obligation when the claim book is wired with the request key instead (unit 2's remainder) - right.
  - `add()` reserves the buffer's whole-context VA in the Ledger under the conversation's kv tag (accounting
    only; the `be->vmm_reserve` above is the real reservation - ds4_elastic.hpp:122-125); a refused reserve
    leaves the buffer standing, untagged. `grow()` charges each run that STANDS - `note_alloc(run)` after the
    map+grant+zero (:193-198), so a rolled-back run charges nothing. `release()` un-charges each granule it
    gives back - `note_free(gran)` (:213-218), pairing the grow's note_alloc granule for granule. The
    destructor gives each buffer's reservation back (`ledger->release`, :369-373); a never-taken reservation is
    a no-op there (verified: `next_res_` starts at 1, `kNoReservation` is 0, `release_locked` finds no state -
    ledger.hpp:537-539, types.hpp:59).
  - Signatures verified against ledger.hpp: `reserve(Where, int, size_t, Tag, Reservation*)` (:127),
    `note_alloc(Where, int, int, size_t, Tag)` (:213), `note_free(...)` (:229), `release(const Reservation&)`
    (:179). All are pure accounting on the route's Ledger - no backend call, no admission reads them
    (observe-only, as the route is). Locking: the pool holds NO lock of its own; each Ledger call takes the
    Ledger's own mutex, scoped, non-nested - no nested acquire of a non-reentrant lock anywhere in the new
    paths (the pool's methods call the Ledger without holding anything; `track_alloc`'s shape is unchanged).
  - Tests: three new blocks in ds4_elastic_pool_test (32 checks) - add reserves the whole-context VA and
    charges nothing before backing; grow charges the kv owner AND conversation 0's own row (conv 1) and the
    view's backed bytes; release un-charges both and the reservation stands through it; a second conversation
    charges its own row (conv 2) beside the first's empty one; a rolled-back grow (a failing map) charges
    nothing and the next grow charges once; a null-ledger pool tags nothing and runs as before. All read back
    through the table's owner rows (the per-owner total row carries `conv == kNoConv`, distinct from a
    conversation's row - ledger.hpp:358). Run first-hand: 106 checks OK.
- **The prior reviews' findings, re-verified fixed:** N1 (`94fbc12bb` - lane_free un-records), N2 (`b9cd5d423`
  - the route test's untrack(out)/retrack cases), N3 (`8f41f5174` - prefill guards the logits window), O1
  (folded into `9fb520b8e`), NIT-1 (`ee66d1bee` - the ns_alloc record), NIT-A (above). The routing census
  re-verified at this HEAD: the only raw allocation calls left in src/ds4/ds4_model.cu are the three central
  allocators - dalloc (cudaMalloc, :3277, records at :3310), hmap (cudaHostAlloc Mapped|Portable, :3440,
  records at :3450), halloc (cudaHostAlloc Portable, :3637, records at :3646) - raw by design; every other
  mention a string literal, a comment, or a routed call's continuation.
- `include/saguaro/model/model.hpp` is still byte-identical to `a2a003652` (`git diff` empty - re-verified;
  the plan's "do not change it" honoured). `src/ds4/ds4_main.cpp`, `serve/` and `engines/` untouched (`git
  diff` empty - the old engine path stays the default; the family is registered but never called). No
  generated file in the diff; `serve/qfn_engine.py` never edited. No secrets and no outside-repo paths in the
  code (the pass-3 diff grep-verified; the only absolute paths are the plan's own toolchain check commands,
  quoted in the reports - the house pattern the prior reviews accepted). No new threads, no new env reads
  (check_env_ban 3126 unchanged - pass 3 added none), no new stdout lines in engine paths (the load table is
  stderr, the engine's own logger's side). No test weakened: ds4_elastic_pool_test is new (gains coverage),
  gpu_fake_unified_test gained the family cases (pass 2), ds4_spec_test/ds4_mem_route_test unchanged in pass 3.
- No attribution trailers on any of the 30 commits (grep-verified); plain per-piece messages; the manager pushes.

## Findings

No new code findings this round. Observations (not findings), recorded so the next reader does not mistake
them for regressions:

- **The grow error-path change on CUDA** (the old branch's "what was mapped stays" → the all-or-nothing
  rollback): deliberate, documented at the seat and in FIX-REPORT §1, error-path only, strictly safer (no
  mapped-but-ungranted row left for a kernel to fault on). The rollback loop ignores `vmm_unmap` failures -
  identical to the old HIP branch's rollback shape, moved verbatim (old file :623-627), not new.
- **The load table is new stderr output on the default load path** (every successful load now prints it when
  a window closed - which is every load, `driver_context` being seated unconditionally). It is the meter's
  documented delivery ("The engine prints it on its load line's side" - load_overheads.hpp:127), observe-only
  logging on the engine's own logger side, and the figures are what D-007/MEM-3 exist to produce. The
  behaviour-with-the-feature-OFF question does not bite: there is no feature switch over the measurement, and
  the measurement changes no allocation, no admission, no kernel.
- **Failure paths leave an overhead window open** (`o.vision_only` with a failing tower returns before
  `end()`; `init_peer_ar`'s failure returns with the comm windows open; `cublasCreate`'s failure likewise):
  nothing is recorded (a window that never closed measures nothing), the next `begin()` on that device
  replaces it (load_overheads.hpp:88-89), and the load fails anyway - a measured zero at worst. Not a leak:
  the meter is a leaked singleton by design (the seat's comment).
- **`el_room`'s victim order (rank 3 → 7 → 6 today, ds4_main.cpp:2811-2843) differs from the compiled
  `kGiveWayOrder` (3 → 6 → 7, tuning_table_generated.hpp:96-107)** - pre-existing, noted by FIX-REPORT §4 for
  the manager, correctly NOT changed free: it is a card-gated behaviour change to the give-way order that the
  design replaces wholesale with the Broker's `give_through_table` (piece 5), and reconciling it by hand now
  would be work the governance layer deletes.
- The routed host kinds' `kNoNode` (the NUMA node the central `halloc`/`hmap` know is not in the ambient tag
  at a direct site) - QFN's route's known gap, named at the seat; unchanged from the prior passes, the prior
  reviews' observation stands.

## The plan's checks, re-run first-hand at the current HEAD (all CPU-only, under nice; logs under scratch/)

- **CUDA sm_75 build**: the full default graph is up to date and builds rc 0 (nvcc 13.1; the incremental run
  relinked the one stale unit, 0 errors - scratch/review4-build.log; `saguaro-ds4` verified newer than the
  last source change, every touched source older than the binary). The four CPU targets that compile the
  pass-3 code (`ds4_elastic_pool_test`, `gpu_fake_unified_test`, `unified_drain_test`, `ds4_elastic_test`)
  were force-recompiled from source: rc 0, 0 warnings (scratch/review4-build-targets.log). The full
  default-graph from-scratch recompile stays the manager's thorough re-verification, as in all prior reviews.
- **CPU tests** (cards hidden `CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=`, one at a time): the targeted
  regression set over every area the diff touches - elastic (`ds4_elastic_pool_test` 106 checks,
  `ds4_elastic_test`, `ds4_elastic_group_test`, `kv_resident_elastic_test`, `kv_elastic_vram_test`,
  `hy4_elastic_test`), the backend's fake seats (`gpu_fake_test`, `gpu_fake_unified_test`, `unified_drain_test`,
  `gpu_fake_binding_selftest_test`), the Ledger + overheads + broker + claims + grow-path + binding + giveway
  (`mem_ledger_test`, `mtl_ledger_test`, `mem_overheads_test`, `mem_reconcile_test`, `mem_planner_test`,
  `mem_worker_test`, `broker_test`, `claims_test`, `grow_path_test`, `giveway_order_test`, `mem_binding_test`,
  `slot_fit_pair_test`, `vram_giveway_test`, `step_overhead`), and the DS4 CPU tests (`ds4_spec_test`,
  `ds4_mem_route_test`, `ds4_describe_test`) - **27/27 Passed**. The `ds4_describe` CLI re-verified by hand:
  the fixture pack prints the ModelSpec JSON (family ds4), exit 0; no args → exit 2. The full CPU ctest suite
  (the prior review's 375-test classification) was not re-run - the diff touches no other test's source
   (grep-verified: `model.hpp` is included only by models/ds4/, `ds4_elastic.hpp` only by ds4_model.cu +
   ds4_elastic_pool_test.cpp, `backend_cuda.cpp` compiled only by maya-ds4 + the three test targets above);
   the full-suite re-run is the manager's.
- **HIP syntax check** (the plan's exact command, re-run first-hand): **rc 0** - "src/ 101 of 101, engines/qfn
  82 of 82 HIP compiles clean for gfx1201" (scratch/review4-hip.log). The rewired pool (one source, the family
  calls, the `cudaMemset` zeroing) compiles clean for HIP through the force-included shim.
- **check_non_linux** (FULL, --ggml-dir, re-run first-hand): **rc 0** - 33/33 sources checked, the two
  documented Mac-SDK SKIPs (pool.cpp, generate.cpp - the qfn-metal CI job compiles them with the real SDK);
  phase 2: 642 entry points declared / 564 called / all defined in CUDA + HIP + Metal
  (scratch/review4-non_linux.log). The diff touches no Metal stub and no strata/kernels backend.
- **check_env_ban**: rc 0 - 3126 reads, all in the allowlist (2275 pairs), unchanged (scratch/review4-env_ban.log).
- **The five gen_\* --check**: all rc 0 (scratch/review4-gen_*.log). No generated file is in the diff.
- **The raw-alloc lint**: rc 0 (silent on success; scratch/review4-raw_alloc.log); its test: rc 0, OK
  (scratch/review4-raw_alloc_test.log). The `src/ds4/` allowlist entry is unchanged (tools/lint/
  raw_alloc_allow.txt diff empty) - its departure is manager-owned per ruling 12-21, and with the routing
  complete it is ready to retire (listed below).

## Plan conformance

Every item the PLAN (PLAN-p7-ds4-port-2.md, with MANAGER RULING 12-21) requires, each marked done (commit) or
missing:

| # | Plan item | Status |
|---|---|---|
| 1 | Fold the unit-1 review's N1 (`p2p_place()` un-records the moved AR buffer) first, as its own commit | done (`a454b097b`; unchanged since) |
| 2 | Read ref/REPORT-p7-ds4-port-1.md's "Unit 2" section as this job's scope | done (REPORT + FIX-REPORT cite it; the scope is enumerated) |
| 3 | Adopt the GL1 model.hpp interface (`a2a003652`) verbatim; adapt DS4 to it; do not change it without naming the change | done (`7b96ba0e9`; byte-identical re-verified this round; DS4 adapted - prefill's ReadCtx + the drafter's two StateParts) |
| 4 | Every DS4 allocation through mem/'s route - the ~48 direct sites; ruling Q1: route helper_open/DS4_HELPER too (ERNIE_RX stays off-ledger) | done (the census re-verified at this HEAD: only the 3 central allocators raw, by design, each recording; the helper pool routed per Q1; the peer AR's 5 HIP-spelling sites routed; `ds4_ernie_rx.cu` untouched) |
| 5 | The VMM shapes of ds4_elastic.hpp into mem/'s backend (ruling Q3: additive; "the DS4 port is who moves them there now") | done (`1c1a5decc` the family + CudaBackend's implementation + the pure G15/G16 helpers + the fake's seat; `42ac8dd40` the pool's rewiring onto them - its local shape copies gone, ONE Pool calling the family, the rewired pool run on CPU over the fake, 106 checks; the additive default keeps the pre-family behaviour; `SAGUARO_DS4_HIP_VMM` read by nothing now) |
| 6 | The raw-alloc allowlist entry LEAVES at this unit's exit | manager-owned (ruling 12-21: "the manager's, not the coder's"; card work) - not a coder omission; with item 4 complete it is ready to retire |
| 7 | The planner-sized bind with --describe/--plan; ruling Q2: land --describe now as the small CPU-only CLI | done per the ruling (`15d62de70`: the CLI + ds4_describe_test, re-verified by hand and under ctest this round); the full planner-sized bind is owed per the ruling's own words ("waits for the pack reader + the machine-facts probe ... list it as owed, not a blocker") |
| 8 | The named overheads at load (MEM-3), in this fix pass per the ruling | done (`9d2eadfbd`: `mem_overheads()` over the route's Ledger + the real backend; the four seats driver_context/blas_ws/comm/vision_tower verified at each; graph_pool/drafter unseated with the reason at the seat; the load table at both success exits; `mem_overheads_test` passes) |
| 9 | The conversation-owned K/V, in this fix pass per the ruling | PARTIAL - the core done (`216930774`: the conversation-owned books in the Ledger - kv/conv tags + the ledger VA reserve, design piece 2; 32 new checks, all read back); the claims/Broker/give-way governance layer (pieces 3-5, 10 + the refusal-path deletions) MISSING - and its ground is one the coder cannot fix: the Broker has no driver in this engine (broker.hpp:13-14; no Broker/ClaimBook in ds4_main.cpp), `Broker::settle` and a queue API do not exist (broker.hpp read whole), the engine's give-way sources are not `Evictable`s (grep-verified), `kNeedsRoom` has no responder without the Broker (claims.hpp:45,102,123; DESIGN R1:357), the P2.5 binding verdict is the manager's CB0 card runs and "no coder round can produce it" (binding.hpp:79-87), and the design itself splits it off as P3 (DESIGN:18, :93) with U2 sized L, 8-9 h (:111) - hence FIX-FIRST with BLOCKED.md: the scope call is the manager's |
| 10 | The old engine path stays the default | done (`ds4_main.cpp`/`serve/`/`engines/` untouched - `git diff` empty re-verified; the family is registered but never called; today's kernels byte for byte) |
| 11 | The plan's checks (CUDA sm_75 + CPU ctest, HIP syntax, check_non_linux, env_ban + gen_*, raw-alloc lint + its test; no card time) | done (all re-run first-hand here, all green - the CUDA build, the HIP check, 27/27 targeted CPU tests, check_non_linux FULL, env_ban, the five gen_*, the raw-alloc lint + its test; the full CPU ctest re-run and the from-scratch full build are the manager's, as in all prior reviews) |
| 12 | Commits per piece on the local branch, plain messages, no attribution lines | done (30 commits in range, plain, no Co-Authored-By/Claude-Session/Assisted-by trailers - grep-verified; the manager pushes) |
| 13 | Off-ramp: if the unit is bigger than one job, stop at a clean commit AFTER the allocation routing + bind and write the remainder in REPORT | the routing is complete and --describe is landed (the off-ramp's named point passed); the ruling's last paragraph (12-21) separately directs the named overheads and the conversation-owned K/V in this fix pass - the overheads are landed, the K/V's governance layer is not (row 9), and the brief's binding rule (a missing or deferred required item is FIX-FIRST whatever the reason) decides the verdict. Whether the U2 remainder may be split further is the manager's scope call (this review's BLOCKED.md asks it); the coder landed the implementable core and flagged the rest with verified structural grounds rather than deferring on budget |

Row 9's governance layer is missing - hence FIX-FIRST, with BLOCKED.md because the ground is one the coder
cannot fix (a scope decision + library pieces the tree does not have + a manager card-run verdict). Rows 6 and
the GPU gates are reserved to the manager by ruling 12-21. The remainder is documented in FIX-REPORT §4 with
verified file:line grounds; this review re-verified every one of them at the source.

## GPU / card work left to the manager (none run here, per the run rule)

- The 149 GPU-linked ctest tests (the prior review's ldd classification; regenerate with its
  scratch/classify_cpu_tests.py).
- The engine's first run (the family is registered but never called; the old path is the default).
- `ds4_index_score_tc` on a card (unit 1's fix made it compile; `DS4_INDEX_TC=1`, `DS4_INDEX_TC_SM75=2`).
- The clean stamped-build re-measure of both DS4 PERF-3 rows before the first A/B (PERF-8).
- The row's gates: GS (stamp/clean), G2 (KL), G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K
  reads, TTFT under load), GM (VER-4), decode during a 32K read, G4 where behaviour moves - all reserved to
  the manager by ruling 12-21.
- The raw-alloc allowlist entry's departure (ruling 12-21; ready now that the routing is complete).
- The real HIP build's own compile + link of backend_cuda.cpp's HIP branch (the coder hand-checked it with
  `-DSAGUARO_MEM_HIP_VMM=1`, rc 0, the 12 -Wunused-result warnings the review's own count; the driver's build
  and the link step remain).
- check_non_linux phase 1's two SKIPs (pool.cpp, generate.cpp) on the qfn-metal CI job (the real Mac SDK).
- The elastic pool's VMM path runtime on a card (now rewired onto the family: the pool's whole path is
  CPU-verified over the fake, the real driver's runtime is card-gated like the rest of the unit).
- The overhead figures and the kv/conv rows on a real card's load (the engine is GPU-only; the seating is
  compile-verified and the meter's measurement path + the books are CPU-verified).
- The P2.5 binding verdict (the manager's CB0 card runs - binding.hpp:79-87: "no coder round can produce
  it") - needed by item 9's governance layer ("rows bound at admission/resume").

Rules checked: MEM-1 (the route / the raw-alloc allowlist / the VMM family additive -
tools/lint/raw_alloc_allow.txt, runtime/mem/include/saguaro/mem/backend.hpp, runtime/mem/src/backend_cuda.cpp),
MEM-2 (the Ledger's table - the per-conversation rows read back in the pool test, ledger.hpp:338-366), MEM-3
(the named overheads - runtime/mem/include/saguaro/mem/load_overheads.hpp, the four seats), MEM-6 ("a
conversation's K/V is charged once, to the conversation" - the kv/conv tags, ds4_elastic.hpp:73-84), D-007
(the overhead meter's landing), DRAFT-3 + CTX-3a (the drafter's two StateParts - unit 2's step 1, unchanged
this pass but in the diff; models/ds4/ds4_spec.hpp, models/ds4/tests/ds4_spec_test.cpp), D-001
(answer_reserve - the describe CLI's declared spec), VER-6 (the review conformance rule;
tools/review_lint.py). plans/arch-next/SPEC-saguaro.md is absent from this worktree (as in all four reviews;
verified again this round); the rule ids are verified against the tree's own seats. No rule's behaviour is
changed by the diff - the routing and the tagging are observe-only, the new path is registered but never
called, the old path is the default, the VMM family is additive (every default refuses), the overhead
measurement records and prints without changing any allocation or admission.

## Disclosures

- This is the fourth review of the branch: `443f5c685` (FIX-FIRST + BLOCKED.md), `8907bb26c` (FIX-FIRST after
  the manager's ruling 12-21 dissolved that BLOCKED.md and fix pass 1), `8602ab0ea` (FIX-FIRST after fix pass
  2), and this one after fix pass 3. Everything was re-verified at the current HEAD (`f6417bd2d`) and every
  plan-named check re-run first-hand; nothing is taken on either report's word.
- **BLOCKED.md is written** (the run rule's shape for a FIX-FIRST ground the coder cannot fix): item 9's
  governance layer needs a manager scope decision (whether unit 2's U2 remainder may be split, which the third
  review itself named as the manager's) plus library pieces the tree does not have (`Broker::settle` + a queue
  API, `Evictable` registrations for the engine's sources, a sched driver) plus the P2.5 binding verdict the
  tree says no coder round can produce. The manager's two ways through are in the headline and in BLOCKED.md.
- REVIEW-RESULT.md + BLOCKED.md are the only files written and committed this round (named-path `git add -f`
  past the shared exclude, the house pattern); no code edited; no GPU/engine/`nvidia-smi`; relative paths for
  every shell command (the toolchain paths are the plan's own check commands); no `cd`/`cd ..`, no `git
  stash`, no `pkill -f`/`pgrep -f`; `scratch/` for the logs; no sub-agents; no questions asked; no
  Co-Authored-By/Claude-Session/Assisted-by lines; no `git add -A`; no push; tools/review_lint.py OK.
- The Write tool's `filePath` parameter requires an absolute path; the two files written are inside this
  worktree.
- The CUDA build was verified as an up-to-date full default-graph build (the coder's build dir was current
  against HEAD; the incremental run relinked the one stale unit, rc 0, 0 errors, the binary newer than the
  last source change) plus a force-recompile of the four CPU targets that compile the pass-3 code - not a
  from-scratch recompile of all 785 units; the full-suite re-verification is the manager's, as in all prior
  reviews.
- The full CPU ctest suite was not re-run; the 27 targeted modules cover every area the diff touches (the
  grep-verified include census above) and all pass; the prior review's full-suite result (373/375, the 2
  failures the known environmental set) stands as the baseline this diff does not touch.