VERDICT: FIX-FIRST

# REVIEW-RESULT.md - p7-ds4-port-2 (DS4 unit 2 of 3 onto the 1.4 runtime) - local agent review (third review, after fix pass 2)

Read-only review of `git diff 214cf38ce..HEAD` (23 commits: unit 2's five, the prior reviews `443f5c685` +
`8907bb26c` with their BLOCKED.md / its removal `0b149074c`, fix pass 1 `94fbc12bb`/`b9cd5d423`/`8f41f5174`/
`9fb520b8e`/`1c3269501`/`00e7b97d9`/`90bf0e07f`, fix pass 2 `ee66d1bee`/`16f9ac40b`/`a86b94a59`/`102d7055b`/
`15d62de70`/`1c1a5decc`/`4361b87a8`/`5838bf787`/`2a223fae8`; 20 files +1888/-392) against
PLAN-p7-ds4-port-2.md (with MANAGER RULING 12-21), REPORT-p7-ds4-port-2.md and FIX-REPORT.md. Every load-bearing
claim re-verified at the source and every plan-named check re-run first-hand at the current HEAD (`2a223fae8`),
CPU-only, nothing taken on either report's word. No GPU test binary, no engine, no `nvidia-smi` run (the cards
serve other work); the GPU list is at the bottom.

## Why FIX-FIRST (the headline)

Fix pass 2 landed real, verified work: the allocation routing is now COMPLETE (the census below, grep-verified),
`--describe` is landed and tested (ruling Q2), the VMM family + CudaBackend's implementation + the pure G15/G16
helpers are landed and exercised on CPU (ruling Q3's additive core), and the prior review's NIT-1 is closed. The
code of the pass is sound (verified site by site below; one NIT, no other finding). But three of the plan's
required items are still missing or deferred, so under the brief's binding rule (and tools/review_lint.py's
VER-6) the verdict is FIX-FIRST:

- **The elastic pool's rewiring onto the VMM family (ruling Q3's "the DS4 port is who moves them there now") is
  not landed.** The family and CudaBackend's implementation live in mem/ (`1c1a5decc`), but the pool
  (`src/ds4/ds4_elastic.hpp`, constructed Backend-less at src/ds4/ds4_model.cu:2087) still carries its own local
  copies of the shapes and calls those - so today there are two implementations, the very thing DESIGN-p7-ds4
  piece 1 ("not a second implementation") and ruling Q3 forbid. FIX-REPORT §2 defers the rewiring as hinging on
  "one engine surgery: replacing the rejecting observer with a real Backend ... That decision is the manager's".
  **That ground does not hold, verified at the source** (see the next bullet's shape): the pool can hold its own
  `Backend*` - `make_cuda_backend()` is a declared factory (runtime/mem/include/saguaro/mem/backend.hpp:94),
  already compiled into gpu_fake_unified_test / unified_drain_test against the real file - and threading it into
  the pool's init touches nothing of the Ledger's. Linking backend_cuda.cpp into maya-ds4 is a CMake change within
  the coder's reach. No manager decision sits between the coder and this item.
- **The named overheads at load (ruling: "in this fix pass") are not landed.** FIX-REPORT §4 / commit 2a223fae8
  give the same ground: the OverheadMeter "must be constructed against a real Backend (the DS4 engine's Ledger
  currently uses the route's rejecting observer_backend(), which answers no mem_get_info)". **That ground does not
  hold either:** `OverheadMeter` takes its Backend as an independent constructor parameter
  (runtime/mem/include/saguaro/mem/load_overheads.hpp:83) - the engine constructs `make_cuda_backend()` for the
  meter and the Ledger's observer is never consulted; `Ledger::note_overhead` is pure recording, it touches no
  backend (runtime/mem/include/saguaro/mem/ledger.hpp:115). The tree's own design says so: QFN's route carries the
  rejecting ObserverBackend as the P2 placeholder and names `make_cuda_backend()` as the designated takeover
  (engines/qfn/include/strata/core/mem_route.hpp:123-126). Seating begin/end at the named load points is the
  engine surgery MEM-3 specifies; it is within the coder's reach.
- **The conversation-owned K/V (ruling: "in this fix pass") is not landed.** FIX-REPORT §5 now states plainly
  that "the implementation is within the coder's reach" but defers it as "a large, GPU-runtime-heavy unit that did
  not fit this pass's budget" - a budget deferral of a required item, which the brief makes FIX-FIRST "whatever
  the reason given". (The prior review struck the same item's earlier "its gates need a card" reason; the gates
  are the manager's card work per ruling 12-21, the implementation is not.)

**No BLOCKED.md this round, and the reason is the point of this review:** every FIX-FIRST ground above is one the
coder CAN fix. The "manager decision" ground the coder gave for two of the three was checked at the source and
does not hold (the two bullets above cite the seats); the third is the coder's own admission. So the next pass has
no unblocked excuse left for deferring them - and the manager, reading this, sees that the deferrals are budget/
size judgments the ruling 12-21 has already overruled once ("Do the rest of the review's FIX-FIRST remainder ...
in this fix pass"). If the manager's intent is instead that unit 2's U2 remainder is too large for one more pass,
that is a scope call only the manager can make - but it is not a call the coder may make by deferring, and it is
not one the tree's files gate.

## The prior reviews' findings, verified fixed at the source

- **N1 (fix pass 1, `94fbc12bb`)**: lane_free un-records the routed CPU-lane VRAM before the raw cudaFree -
  unchanged since, re-verified.
- **N2 (`b9cd5d423`)**: ds4_mem_route_test's four untrack(out)/retrack cases - unchanged, Pass (#236 below).
- **N3 (`8f41f5174`)**: prefill guards the logits window's rows/n_rows/width - unchanged, re-verified.
- **O1 (folded into `9fb520b8e`)**: the lane-timing workspace free loop un-tracks - unchanged, re-verified.
- **NIT-1 (fix pass 2, `ee66d1bee`) - FIXED and verified**: the lend shadow's ns_alloc success path now records
  via `mem_route::track_alloc` (src/ds4/ds4_model.cu:1575-1584). Checked at the source: the recorded bytes are
  `(tail_bytes + 4095) & ~4095` - exactly ns_alloc's own rounding (its first line rounds the same way) - on the
  device's node from `ns_node(d)` (which ns_alloc itself requires non-negative on success), under the ambient tag,
  the halloc shape. The shadow is never freed (grep-verified), so "recorded and kept" is right and there is no
  free to pair. This was the only direct ns_alloc caller outside halloc/hmap (prior review's grep; unchanged).

## What fix pass 2 changed (verified at the source)

- **The routing is complete - the census, grep-verified first-hand.** The only raw allocation *calls* left in
  src/ds4/ds4_model.cu are the three central allocators - dalloc (cudaMalloc, 3246), hmap (cudaHostAlloc
  Mapped|Portable, 3409), halloc (cudaHostAlloc Portable, 3606) - which record via track_alloc themselves, raw by
  design per the prior review's own note. Every other cudaMalloc/cudaHostAlloc/cudaMallocHost mention in the file
  is a string literal, a comment, or a continuation line of a routed call (the one candidate, 17678, is the
  flags line of the helper's routed_cudaHostAlloc at 17676-17678). The routed wrappers now number 46
  routed_cudaMalloc + 16 routed_cudaHostAlloc + 10 routed_cudaMallocHost call sites.
- The remaining clusters route correctly, each alloc paired with its free un-recorded before the raw call (F2),
  every partial-failure path covered (`16f9ac40b`/`a86b94a59`/`102d7055b`, hunk-by-hunk re-read): hc_fuse_check /
  trim_run / the drafter hand-off (src on a, dst on b - each device row records under its own current device via
  route_tag) / router_check / route_fuse_check; lm_state (routed pin + routed free at both the lc-failure and
  lm_end sites, the anon_alloc fallback untouched); rf_stage/rf_half (host_allocs, whose hfree un-records); the
  helper GPU per ruling Q1 (helper_open's dev lambda scratch + the mapped flags + the DS4_HELPER_SHARED pool
  reservation, helper_select's pool + per-layer table + pinned mirror, hr_open's stage; helper_close's
  helper_allocs loop now routed_cudaFree - every helper_allocs entry is device memory, verified: the pinned
  mirrors ride host_allocs, not helper_allocs; the kept-memory paths - helper_keep, a still-copying fill - keep
  their records as the bytes stay live, right); the peer all-reduce's five HIP-spelling sites (the
  `std::array<PeerAr, 2> a{}` is value-initialized, so release()'s nullptr-guarded routed frees are safe on every
  partial-failure combination; the two hipExtMallocWithFlags keep the raw call with the record riding the new
  `mem_route::route_record_device` (src/ds4/ds4_mem_route.hpp:267) and the frees routed; the AR2 probe's progress
  rides routed_cudaHostAlloc with both its free sites routed, and its ar2-selection path still rides host_allocs).
  The VMM branch (SAGUARO_DS4_PEER_VMM) is untouched - its buffers ride vmm::alloc/release, not the route, as
  FIX-REPORT says.
- The VMM family (`1c1a5decc`) is additive as ruling Q3 requires: every default in runtime/mem/.../backend.hpp
  refuses with BackendError::unsupported and writes the out-params (supported false, gran 0), so a backend
  without the family compiles and behaves exactly as before; gpu_fake_unified_test runs the REAL
  backend_cuda.cpp's CudaBackend over the fake's driver surface (reserve/create/map/set_access/unmap/release/
  addr_free) plus a BareBackend's additive refusals - Pass in ctest (#176 below, 93 checks). The G15/G16 helpers
  moved verbatim into runtime/mem/.../vmm_step.hpp with ds4_elastic_hip.hpp forwarding them into
  maya::ds4::elastic, so the pool's callers and ds4_elastic_test are unchanged - verified (the test Pins both on
  CPU and Passes).
- `--describe` (`15d62de70`): describe_main.cpp is the thin CLI ruling Q2 directs - verified by hand first-hand:
  the fixture pack prints the ModelSpec JSON (family ds4, answer_reserve 32768, the caps/rows), exit 0; a missing
  pack dir and an unknown argument both exit 2; --help exits 0. ds4_describe_test (#237) Passes; the ctest
  registration pins the JSON's family row.
- No nested non-reentrant lock acquire: track_alloc/untrack/retrack's lock_guards are scoped and release
  tracked_mu before the Ledger call (src/ds4/ds4_mem_route.hpp:160-207); route_record_device goes through
  track_alloc's shape; the VMM family's statics are function-local init + atomics, no engine lock; CudaBackend's
  pinned_mu_ is scoped. No new threads, no new stdout lines in engine paths (the describe CLI's stdout is its own
  process), no new env reads (check_env_ban 3126 unchanged - fix pass 2 added none).
- include/saguaro/model/model.hpp is still byte-identical to a2a003652 (`git diff a2a003652 HEAD --
  include/saguaro/model/model.hpp` empty - re-verified; the plan's "do not change it" honoured).
- serve/qfn_engine.py, engines/ and src/ds4/ds4_main.cpp untouched (`git diff` empty - the old engine path stays
  the default; the family is registered but never called); no generated file in the diff; no secrets and no
  outside-repo paths in the code (grep-verified; the only absolute paths are the plan's own toolchain check
  commands, quoted in the reports - the house pattern the prior reviews accepted).
- No test weakened: ds4_spec_test's part-count change (5 with a drafter, 3 without) is the GL1 interface's own
  fixed-or-per-cell rule applied (the prior review verified it as item 3's adaptation), not a softened assertion;
  ds4_mem_route_test and gpu_fake_unified_test gained cases.

## New findings

### NIT-A (comment accuracy, backend_cuda.cpp): the HIP branch's vmm_op_reserve does NOT pass a non-zero alignment through

runtime/mem/src/backend_cuda.cpp:321's comment says "(the pool asks alignment 0 - the proven shape; a non-zero
alignment is passed through)" but the HIP branch discards it: vmm_op_reserve (317-327) does `(void) alignment;`
and hip_reserve (270-279) always calls hipMemAddressReserve with alignment 0. The CUDA branch (114-124) does pass
alignment through. Behaviour today is unaffected (the pool asks 0, and 0 is the proven shape on both APIs), but
the comment describes the CUDA branch's contract on a line that sits in the HIP branch's function - a future
caller passing a non-zero alignment on HIP would get 0 silently, against the comment's promise. One-line fix:
either pass the alignment to hipMemAddressReserve or correct the comment. NIT, not a behaviour finding.

### Observation (not a finding): the shim's Coherent flag on routed mapped host allocations

On the gfx906 / wave64 HIP builds, the force-included shim turns every Mapped host allocation coherent
(include/maya/hip_compat/cuda_runtime.h:106-129: strata_host_alloc / the wave64 cudaHostAlloc add
hipHostMallocCoherent when Mapped is set), so the AR2 probe's progress buffer - originally a raw hipHostMalloc
with Mapped|Portable - now carries Coherent on those platforms through routed_cudaHostAlloc. This is the route's
existing, documented policy ("every mapped allocation is made coherent here" - the shim's own comment) that every
routed mapped host allocation in this diff (the decode rings, the helper flags, the lend shadow's fallback) and
the prior reviews already accepted; it is flag-preserving on the wave32/gfx1201 build the HIP check compiles for.
Recorded so the next reader does not mistake it for a new behaviour change of this pass. FIX-REPORT's "flags pass
through untouched" (102d7055b) is accurate on the wave32 build and imprecise on the coherent ones - the same
imprecision the prior review passed for the decode rings, so not raised as a finding.

## The plan's checks, re-run first-hand at the current HEAD (all CPU-only, under nice; logs under scratch/)

- **CUDA sm_75 build**: the full default graph is up to date and builds rc 0 (nvcc 13.1; 785 units - the
  incremental run rebuilt the CMake cascade and relinked; every binary verified newer than the last source
  change; 0 errors in scratch/review3-build.log). The diff compiles into maya-ds4/saguaro-ds4, the two DS4 CPU
  tests, ds4_describe, ds4_elastic_test, gpu_fake_unified_test and unified_drain_test; all built.
- **CPU ctest** (cards hidden `CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=`, serial, classification regenerated at
  this HEAD: 524 tests = 149 GPU + 375 CPU - the new ds4_describe_test is CPU): **373/375 Passed**
  (scratch/review3-ctest.log). The 2 failures are the known environmental set, both untouched by the diff and
  both failed identically in the prior review: `mm3_lane_test` (the known unconditional -mavx2 SIGILL) and
  `ggml_tq_overlay` (the known CMake script-mode error, "CONFIGURE_DEPENDS is invalid for script ... mode").
  The DS4 tests all Pass: ds4_elastic_test (#49), gpu_fake_unified_test (#176, 93 checks), unified_drain_test
  (#185), ds4_spec_test (#235), ds4_mem_route_test (#236), ds4_describe_test (#237). The prior review's two
  load-flaked timing tests Passed this run on a lighter box: window_guard_test 1.64 s, pool_tasks_test 934.66 s
  (its 1800 s timeout never approached); ple_reader_selftest Passed (102 s).
- **HIP syntax check** (the plan's exact command, re-run first-hand): **rc 0** - "src/ 101 of 101, engines/qfn 82
  of 82 HIP compiles clean for gfx1201" (scratch/review3-hip.log). The routed calls and the moved shapes compile
  clean for HIP through the hip_compat shim.
- **backend_cuda.cpp's HIP branch compile-check** (the plan's check globs .cu only and the file is a .cpp, so I
  re-ran the coder's hand-check first-hand, the way cmake/hip_backend.cmake's maya_hip_runtime carries it):
  g++ -std=c++20 -fsyntax-only -Wall -Wextra with MAYA_USE_HIP=1, MAYA_HAS_WMMA=1, MAYA_HIP_ARCHS="gfx1201",
  the platform defines, the shim dir first and the shim force-included, ROCm 7.1's headers - **rc 0**, and the
  12 warnings are exactly the claimed -Wunused-result on the hipGetLastError(); statements (the pre-existing
  house pattern src/ds4/ds4_elastic.hpp carries; MAYA_WERROR is OFF by default)
  (scratch/review3-hip-check-backend_cuda.log). What remains the manager's is the real HIP build's own compile +
  link (listed below).
- **check_non_linux** (FULL, --ggml-dir, re-run first-hand): **rc 0** - 33/33 sources checked, the two documented
  Mac-SDK SKIPs (pool.cpp, generate.cpp - the qfn-metal CI job compiles them with the real SDK); phase 2: 642
  entry points declared / 564 called / all defined in CUDA + HIP + Metal (scratch/review3-non_linux.log).
- **check_env_ban**: rc 0 - 3126 reads, all in the allowlist (2275 pairs), unchanged (scratch/review3-env_ban.log).
- **The five gen_\* --check**: all rc 0 (scratch/review3-gen_*.log). No generated file is in the diff.
- **The raw-alloc lint**: rc 0 (silent on success; scratch/review3-raw_alloc.log); its test: rc 0, 8/8 OK
  (scratch/review3-raw_alloc_test.log). The `src/ds4/` allowlist entry is unchanged (tools/lint/raw_alloc_allow.txt
  diff empty) - its departure is manager-owned per ruling 12-21, and with the routing now complete it is ready to
  retire (listed below).

## Plan conformance

Every item the PLAN (PLAN-p7-ds4-port-2.md, with MANAGER RULING 12-21) requires, each marked done (commit) or
missing:

| # | Plan item | Status |
|---|---|---|
| 1 | Fold the unit-1 review's N1 (`p2p_place()` un-records the moved AR buffer) first, as its own commit | done (`a454b097b`) |
| 2 | Read ref/REPORT-p7-ds4-port-1.md's "Unit 2" section as this job's scope | done (REPORT cites it; the scope is enumerated) |
| 3 | Adopt the GL1 model.hpp interface (`a2a003652`) verbatim; adapt DS4 to it; do not change it without naming the change | done (`7b96ba0e9`; byte-identical re-verified; DS4 adapted - prefill's ReadCtx + the drafter's two StateParts) |
| 4 | Every DS4 allocation through mem/'s route - the ~48 direct sites; ruling Q1: route helper_open/DS4_HELPER too (ERNIE_RX stays off-ledger) | done (the census above, grep-verified: only the 3 central allocators raw, by design; the helper pool routed per Q1; the peer AR's 5 HIP-spelling sites routed; NIT-1 closed `ee66d1bee`; ds4_ernie_rx.cu untouched) |
| 5 | The VMM shapes of ds4_elastic.hpp into mem/'s backend (ruling Q3: additive; "the DS4 port is who moves them there now") | missing - partial: the family + CudaBackend's implementation + the pure G15/G16 helpers + the fake's seat are done (`1c1a5decc`, tested on CPU); the pool's rewiring onto them (the pool calls the family through a Backend; its local copies leave) is not landed, and the "manager decision" ground given does not hold (verified above: make_cuda_backend() at backend.hpp:94, the pool can hold its own Backend*, the Ledger's observer is not in the path) |
| 6 | The raw-alloc allowlist entry LEAVES at this unit's exit | manager-owned (ruling 12-21: "the manager's, not the coder's"; card work) - not a coder omission; with item 4 now complete it is ready to retire |
| 7 | The planner-sized bind with --describe/--plan; ruling Q2: land --describe now as the small CPU-only CLI | done per the ruling (`15d62de70`: the CLI + ds4_describe_test #237, verified by hand and under ctest); the full planner-sized bind is owed per the ruling's own words ("waits for the pack reader + the machine-facts probe ... list it as owed, not a blocker") |
| 8 | The named overheads at load (MEM-3), in this fix pass per the ruling | missing (the OverheadMeter is landed + tested but unwired; the "rejecting observer" ground does not hold - the meter takes an independent Backend& at load_overheads.hpp:83 and note_overhead is pure recording at ledger.hpp:115) |
| 9 | The conversation-owned K/V (the design's U2), in this fix pass per the ruling | missing (not landed; FIX-REPORT §5 admits the implementation is within the coder's reach and defers it on budget - the brief: a deferred required item is FIX-FIRST whatever the reason) |
| 10 | The old engine path stays the default | done (ds4_main.cpp/serve/engines untouched - verified; the family is registered but never called) |
| 11 | The plan's checks (CUDA sm_75 + CPU ctest, HIP syntax, check_non_linux, env_ban + gen_*, raw-alloc lint + its test; no card time) | done (all re-run first-hand here, all green; the 2 ctest failures the environmental set, triaged above) |
| 12 | Commits per piece on the local branch, plain messages, no attribution lines | done (23 commits in range, plain, no Co-Authored-By/Claude-Session/Assisted-by trailers - grep-verified on the trailers; the manager pushes) |
| 13 | Off-ramp: if the unit is bigger than one job, stop at a clean commit AFTER the allocation routing + bind and write the remainder in REPORT | not met as a sanction - the routing is complete and --describe is landed, but the ruling's last paragraph (12-21) separately directs "the named overheads at load, the conversation-owned K/V ... in this fix pass", and those two are not landed; the brief's binding rule (a missing or deferred required item is FIX-FIRST whatever the reason) decides it. Whether unit 2's U2 remainder may be split further is a scope call the manager can make - but it is not one the coder may make by deferring, and no tree file gates it |

Rows 5 (partial), 8 and 9 are missing - hence FIX-FIRST. Row 6 is reserved to the manager by the ruling. The
remainder is documented in FIX-REPORT with what each needs; the "manager decision" grounds attached to rows 5 and
8 were checked at the source this round and do not hold (the seats are cited above) - so no BLOCKED.md is written:
every ground is within the coder's reach.

## GPU / card work left to the manager (none run here, per the run rule)

- The 149 GPU-linked ctest tests (my ldd classification regenerated at this HEAD: scratch/gpu-tests.txt; 524
  total = 149 GPU + 375 CPU).
- The engine's first run (the family is registered but never called; the old path is the default).
- `ds4_index_score_tc` on a card (unit 1's fix made it compile; `DS4_INDEX_TC=1`, `DS4_INDEX_TC_SM75=2`).
- The clean stamped-build re-measure of both DS4 PERF-3 rows before the first A/B (PERF-8).
- The row's gates: GS (stamp/clean), G2 (KL), G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K reads,
  TTFT under load), GM (VER-4), decode during a 32K read, G4 where behaviour moves - all reserved to the manager
  by ruling 12-21.
- The raw-alloc allowlist entry's departure (ruling 12-21; ready now that the routing is complete).
- The real HIP build's own compile + link of backend_cuda.cpp's HIP branch (its syntax is hand-checked rc 0 here,
  with the exact flags; the driver's build and the link step remain).
- check_non_linux phase 1's two SKIPs (pool.cpp, generate.cpp) on the qfn-metal CI job (the real Mac SDK).
- The elastic pool's VMM path runtime once the pool is rewired (item 5's remainder is GPU-only; its runtime
  correctness is card-gated like the rest of the unit).

Rules checked: MEM-1 (the route / the raw-alloc allowlist; tools/lint/raw_alloc_allow.txt,
runtime/mem/.../ledger.hpp, runtime/mem/src/backend_cuda.cpp's header note), MEM-3 (the named overheads;
runtime/mem/.../load_overheads.hpp), CTX-3a (the drafter's rings on the host; models/ds4/ds4_spec.hpp), DRAFT-3
(the drafter's parts declared with the conversation's; models/ds4/tests/ds4_spec_test.cpp), D-001 (answer_reserve),
VER-6 (the review conformance rule; tools/review_lint.py). plans/arch-next/SPEC-saguaro.md is absent from this
worktree (as in all three prior reviews; verified again this round); the rule ids are verified against the tree's
own seats. No rule's behaviour is changed by the diff - the routing is observe-only, the new path is registered but
never called, the old path is the default, the VMM family is additive (every default refuses).

## Disclosures

- This is the third review of the branch: `443f5c685` (FIX-FIRST + BLOCKED.md), `8907bb26c` (FIX-FIRST after the
  manager's ruling 12-21 dissolved that BLOCKED.md and fix pass 1), and this one after fix pass 2. Everything was
  re-verified at the current HEAD and every plan-named check re-run first-hand; nothing is taken on either
  report's word.
- No BLOCKED.md is written: the FIX-FIRST grounds are all within the coder's reach - the "manager decision" ground
  for two of them was checked at the source and does not hold (the seats are cited in the headline), and the third
  is the coder's own admission (FIX-REPORT §5). The manager is told the analysis in this file so the next pass
  cannot re-defer on the same ground.
- REVIEW-RESULT.md is the only file written and committed this round (named-path `git add -f` past the shared
  exclude, the house pattern); no code edited; no GPU/engine/`nvidia-smi`; relative paths for every shell command
  (the toolchain paths are the plan's own check commands and the hand-check's, both named in the reports); no
  `cd`/`cd ..`, no `git stash`, no `pkill -f`/`pgrep -f`; `scratch/` for the logs; no sub-agents; no questions
  asked; no Co-Authored-By/Claude-Session/Assisted-by lines; no `git add -A`; no push; tools/review_lint.py OK.
- The Write tool's `filePath` parameter requires an absolute path; the one file written is inside this worktree
  (/data/llm/saguaro-q1-p7-ds4-port-2/REVIEW-RESULT.md).
- The box was at load average 30-70 (40 cores) during this review's runs - lighter than the prior review's 90-146;
  the two timing tests that flaked there passed here, and the 2 ctest failures are the known environmental set
  (their failure modes are quoted above, both independent of load and of this diff).
- The CUDA build was verified as an up-to-date full default-graph build (the coder's build dir was current against
  HEAD; the incremental re-run relinked the CMake cascade, rc 0, 0 errors, every binary newer than the last source
  change) rather than a from-scratch recompile - the diff's compile coverage is maya-ds4 + the six test targets
  listed, all built and green here.