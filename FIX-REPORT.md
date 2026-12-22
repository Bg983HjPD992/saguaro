# FIX-REPORT.md — p7-ds4-port-2 fix pass 2 (unattended)

Branch `saguaro/q1-p7-ds4-port-2`. This pass addresses the FIX-FIRST findings of the
re-review (`REVIEW-RESULT.md`, `8907bb26c`) — the conformance remainder the prior pass
(`90bf0e07f`) deferred — per the manager's ruling 12-21 in `PLAN-p7-ds4-port-2.md`. Each
fix is its own commit (named-path `git add`). The run was CPU-only throughout: no GPU
work, no engine, no `nvidia-smi`; every shell command used relative paths; logs went to
`scratch/`.

The re-review's five coder-owned FIX-FIRST findings (the sixth — the raw-alloc allowlist
departure — ruling 12-21 reserves to the manager) map as follows. **Three are landed and
committed** (routing, `--describe`, the VMM family + its implementation); **two are
documented as remaining with the reason** (the named overheads, the conversation-owned
K/V), neither being out of the coder's reach but both beyond this pass's budget alongside
the routing completion and the VMM family.

## 1. Allocation routing was partial — LANDED (complete)

The review: ~24 raw `cudaMalloc`/`cudaHostAlloc`/`cudaMallocHost` lines in
`src/ds4/ds4_model.cu` plus the 5 HIP-spelling peer all-reduce sites (`21747-21776`)
remained, the helper pool among them being one ruling Q1 directs to route. Four commits
close them, observe-only — each routed site makes the exact raw call (flags, device, error
codes untouched) and every routed pointer's free un-records before the raw call (F2), with
re-track-on-failure:

- `16f9ac40b` (piece 1) — the expert/CPU-lane buffer-check clusters: `hc_fuse_check`'s
  in/out + back, `trim_run`'s, the drafter's hand-off check's src/dst + back,
  `router_check`'s `dw`/`dx`/`dy`, `route_fuse_check`'s in/out + back, the read group's
  `lm_state`, the lend staging's `rf_stage`/`rf_half` — each alloc paired with its free
  un-recorded. The central `dalloc`/`hmap`/`halloc` stay raw by design (they record via
  `track_alloc` themselves).
- `a86b94a59` (piece 2) — the helper GPU's allocations, per ruling Q1 ("route
  `helper_open`/`DS4_HELPER` allocations too"): `helper_open`'s scratch + mapped flags +
  `DS4_HELPER_SHARED` pool reservation, `helper_select`'s pool + per-layer table + pinned
  mirror, `hr_open`'s recent-slots stage; `helper_close`'s free loop now
  `routed_cudaFree`. (`ds4_ernie_rx.cu`'s ERNIE_RX helper stays off-ledger until P9, per
  the ruling.)
- `102d7055b` (piece 3) — the peer prefill all-reduce's 5 HIP-spelling sites
  (`21747-21776`), `init_peer_ar`'s non-VMM branch: the error/failure words' `hipMalloc`
  and the AR2 probe's progress `hipHostMalloc` become `routed_cudaMalloc`/
  `routed_cudaHostAlloc`; the two `hipExtMallocWithFlags` (recv rows, flags) keep the raw
  call (their shape differs per toolkit) with the record riding the new
  `mem_route::route_record_device`; `release()`'s four `hipFree` and the probe's two
  `hipHostFree(progress)` become `routed_cudaFree`/`routed_cudaFreeHost`. The VMM branch
  (`SAGUARO_DS4_PEER_VMM`) is untouched — its buffers ride `vmm::alloc/release`.
- `ee66d1bee` (NIT-1) — the lend shadow's `ns_alloc` success path records via
  `mem_route::track_alloc` (the `halloc` shape: the rounded pages, on the device's NUMA
  node, under the ambient tag), closing the review's one new NIT.

**Verified complete** (the census the review asked for): the only raw allocation *calls*
left in `src/ds4/ds4_model.cu` are the three central allocators — `dalloc` (`cudaMalloc`,
3246), `hmap` (`cudaHostAlloc` Mapped|Portable, 3409), `halloc` (`cudaHostAlloc` Portable,
3606) — which the review itself notes "stay raw by design (they record via `track_alloc`
themselves)". Every other `cudaMalloc`/`cudaHostAlloc` mention in the file is a string
literal or a comment. The routed wrappers now number 37 `routed_cudaMalloc` + 16
`routed_cudaHostAlloc` + 10 `routed_cudaMallocHost` (and 40 `routed_cudaFree` + 23
`routed_cudaFreeHost` on the free side). The raw frees that remain (3217, 3270, 3396,
3585, 6532, 19645, 20495) are the central allocator error paths, the central teardown /
rollback loops, and `lane_free` (19645, the N1 site, whose un-track landed in
`94fbc12bb`).

## 2. The VMM-into-mem/ move — LANDED (family + implementation); the pool rewiring is the remaining step

The review: ruling Q3 ("this port does the VMM-into-mem move ... the DS4 port is who moves
them there now", the Backend change additive) was deferred as "beyond a fix pass's
budget".

**Landed in `1c1a5decc`:**

- `backend.hpp`: the `Backend` interface gains the VMM family — nine virtuals
  (`vmm_supported` / `vmm_granularity` / `vmm_reserve` / `vmm_addr_free` / `vmm_create` /
  `vmm_release` / `vmm_map` / `vmm_unmap` / `vmm_set_access`), **additive**: every default
  refuses with `BackendError::unsupported` (the out-params written: `*supported` false,
  `*gran` 0), so a backend without virtual memory — the Metal build, gfx906, the DS4
  route's rejecting observer, the CPU fakes that do not opt in — is unchanged and compiles
  exactly as before. Handles are opaque `uint64_t`; a reservation or mapping is a `void*`.
- `backend_cuda.cpp`: `CudaBackend` implements the family — the one source of the
  CUDA/HIP/Metal builds (ARCH 14). The CUDA branch (`#if !defined(MAYA_USE_HIP)`) reaches
  `cuMemAddressReserve`/`cuMemCreate`/`cuMemMap`/`cuMemSetAccess` & co. through the
  runtime's entry-point query (`cudaGetDriverEntryPointByVersion` on 12.5+,
  `cudaGetDriverEntryPoint` before — no link to `libcuda`), resolved once, a `CUresult`
  mapping to `BackendError`. The HIP branch (`MAYA_USE_HIP`) calls ROCm's own `hipMem*`
  API through the force-included `hip_compat` shim (`hip_backend.cmake` force-includes it
  for CXX and HIP alike, so this `.cpp` gets `hip_runtime.h`'s declarations as the pool's
  `.cu` does) — the shapes `src/ds4/ds4_elastic.hpp`'s HIP branch carried (hy4's
  G12/G15/G16: `hip_why`, `hip_granule`, `hip_grant`, `hip_create`/`hip_release`/
  `hip_reserve`/`hip_addr_free`/`hip_map`/`hip_unmap`) live here now.
- `vmm_step.hpp` (new, `runtime/mem`): the two pure helpers the HIP branch's arithmetic
  rides on — `hip_alloc_step` (G15: the 2 MiB allocation step, a power-of-two RECOMMENDED
  above the MINIMUM winning) and `vram_grant_bytes` (G16: the whole-backed-prefix grant
  range) — moved verbatim (comments intact) out of `src/ds4/ds4_elastic_hip.hpp`, beside
  the family that uses them; one implementation, no device, no CUDA.
  `ds4_elastic_hip.hpp` now forwards them into `maya::ds4::elastic` (using-declarations),
  so the DS4 pool's callers and `tests/ds4_elastic_test.cpp` — which pins both on CPU —
  are unchanged.
- `gpu_fake_unified_test.cpp`: the family's seat — `CudaBackend`'s reserve / create / map /
  set_access / unmap / release / addr_free run over `gpu::fake`'s driver surface (granule
  the fake's 2 MiB), and a backend that does not override the family reports no virtual
  memory (the additive default). 93 checks OK.

**Remaining (the second piece, not landed this pass):** the DS4 elastic pool
(`src/ds4/ds4_elastic.hpp`) still carries its own local copies of the shapes (the CUDA
`Vmm` driver-entry block + the HIP `hip_*` functions) and calls those instead of the
`Backend` family; removing them and rewiring the pool's ~35 call sites to call the family
through a `Backend` (and linking `backend_cuda.cpp` into `maya-ds4`) is the completion.
It is not a mechanical follow-up, though: the pool is default-constructed with no `Backend`
to call (`el = std::make_unique<elastic::Pool>()`, `src/ds4/ds4_model.cu:2087`), so seating
the family means threading a real `Backend` into the pool — and the engine's Ledger today
holds the route's rejecting `observer_backend()` (§4's same blocker). The rewiring and the
named overheads therefore hinge on one engine surgery: replacing the rejecting observer with
a real `Backend`, which answers `mem_get_info` and changes the Ledger's memory accounting
with GPU-runtime consequences. That decision is the manager's to make; it is not specified
by ruling 12-21, and landing it blind on a CUDA-only tree (no card, no engine run) would be
the one change here whose every consequence is unverifiable at the desk.

**Why not landed this pass:** the pool's VMM path is GPU-only — no CPU test exercises it
(its runtime correctness is gated by the manager's card, the review's exit gates
GS/G2/G3/GM); the rewiring is ~35 call sites across two branches whose error semantics must
be translated (`CUresult`/`hipError_t` → `BackendError`) with no CPU coverage to catch a
mistranslation; and it requires linking `backend_cuda.cpp` into `maya-ds4`. The HIP
branch's compile-check gap (the plan's HIP syntax check globs `.cu` only, and
`backend_cuda.cpp` is a `.cpp`) is closed — the branch was compile-checked by hand against
ROCm 7.1's headers through the project's own `hip_compat` shim, with the real build's
defines and `-Wall -Wextra`, rc 0 (the verification section below); what remains the
manager's is the real HIP build's own compile + link. Landing the family + implementation
(`1c1a5decc`) is the additive, verifiable core ruling Q3 names; the pool rewiring is the
cleanup that follows it, and it is the piece whose runtime the card gates.

## 3. `--describe` — LANDED

The review: ruling Q2 ("land `--describe` now as the small CPU-only CLI over the tested
`describe()`/`to_json()`") was deferred as needing "a new CPU-only CLI target".

**Landed in `15d62de70`:** `models/ds4/describe_main.cpp` — a thin wrapper over the tested
`describe()`/`to_json()` (`ds4_spec.hpp`): it reads a pack's `<PACK_DIR>/ds4.txt` through
`geometry_from_ds4_txt` (the same parse the engine's `Pack::load` does), runs `describe()`,
and prints the ModelSpec as JSON. Exit 0 on success, 2 on usage/parse error (the mem-plan
pattern's 0/2; there is no valid/invalid verdict — this is a declaration, not a plan). It
accepts `--describe PACK_DIR` (the canonical ARCH 3 form), a bare positional pack dir, and
`--help`. CMake: the `ds4_describe` target under `MAYA_BUILD_TESTS` (the mem-plan precedent
— `runtime/mem/src/plan_main.cpp`), the same include seats `ds4_spec_test` carries;
`ds4_describe_test` (#237) runs the CLI over a synthetic pack fixture
(`models/ds4/tests/fixture/ds4.txt`, the declaration's test's own keys) and pins the JSON's
family row. The pack's sizing (the experts'/weights' bytes, the rings') is not in
`ds4.txt` — the tensors size them — so those fields stay 0 until the pack reader fills
them; the full planner-sized bind is owed per the ruling, not a blocker here.

## 4. The named overheads at load — NOT LANDED

The review: the ruling assigns them to this fix pass; the `OverheadMeter` exists and is
tested; the wiring is engine surgery.

**Not landed this pass.** The `OverheadMeter`
(`runtime/mem/include/saguaro/mem/load_overheads.hpp`, tested by
`runtime/mem/tests/overheads_test.cpp`) is landed but unwired. Seating it is engine
surgery on the load path: the meter must be constructed against a real `Backend` (the DS4
engine's Ledger currently uses the route's rejecting `observer_backend()`, which answers no
`mem_get_info`), and `begin`/`end` seated at each named load point — `driver_context`,
`blas_ws`, `graph_pool`, `comm`, `vision_tower`, `drafter` — so the load's approximate
overheads reach the Ledger labelled, per MEM-3. That changes the load path's memory
accounting with GPU-runtime consequences and did not fit this pass's budget alongside the
routing completion, the VMM family, and `--describe`. The meter itself is landed + tested;
the seating is the remaining work.

## 5. The conversation-owned K/V — NOT LANDED

The review: the ruling assigns it to this fix pass; the prior pass's reason ("its gates
need a card") conflated the implementation with the gates — only the exit gates are card
work.

**Not landed this pass.** This is the largest item — the full U2 unit
(`DESIGN-p7-ds4.md:112-128`): it deletes the elastic pool (`ds4_elastic.hpp`), ~15 env
knobs, and rewrites admission → heartbeats, refusal → pause/park, the 120 s hold + LRU →
MEM-7 ranks 3/6, the surplus give-back → `Broker::settle/regrow`, and the reader growth →
the Broker queue. The implementation is within the coder's reach (the `ClaimBook` —
`runtime/conv/include/saguaro/conv/claims.hpp` — is pure + MEM-6, and the `Broker` exists),
but it is a large, GPU-runtime-heavy unit that did not fit this pass's budget. The exit
gates (GS/G2/G3/GM, decode-during-a-32K-read) + the allowlist departure remain the
manager's card work per ruling 12-21, as the review notes.

## 6. The raw-alloc allowlist departure — MANAGER-OWNED

Per ruling 12-21, the raw-alloc allowlist entry's departure is "the manager's, not the
coder's", and it "can leave only once the routing completes anyway". With §1's routing now
complete (the census above), the `src/ds4/` departure is ready for the manager to retire.
Not a coder action.

## Verification (this pass, CPU-only, under `nice`, cards hidden)

- `maya-ds4` (`saguaro-ds4`): CUDA sm_75 full build rc 0 after every routing batch + after
  the VMM family (`scratch/fix2-build-*.log`, `scratch/vmm-build-engine.log`); no new
  warnings (the 10 are pre-existing: `src/core/weights.cpp:144`'s `%llu` format,
  `src/ds4/ds4_kernels.cu:104`'s `glmf_launch_hook` extern).
- `gpu_fake_unified_test`: 93 checks OK (the VMM family's seat added).
- `unified_drain_test`, `ds4_elastic_test`: Pass (`scratch/vmm-test-{drain,elastic}.log`).
- `ds4_describe_test` (#237): Pass; the CLI verified by hand (the fixture's ModelSpec JSON,
  the missing-`ds4.txt` / unknown-arg / no-arg / `--describe`-no-value exit-2 paths, the
  `--help` and bare-positional exit-0 paths).
- `ds4_spec_test` (#235), `ds4_mem_route_test` (#236): Pass.
- raw-alloc lint (`tools/lint/raw_alloc.py`): rc 0 (`scratch/vmm-lint.log`).
- HIP syntax check (the plan's exact command): rc 0 — `src/ 101 of 101, engines/qfn 82 of
  82 HIP compiles clean for gfx1201` (`scratch/vmm-hip.log`, `scratch/fix2-hip.log`). This
  pass's edits call the already-HIP-verified routed wrappers + move the pure G15/G16 helpers
  and the `hipMem*` shapes into `mem/`; the `.cu`-compiled HIP path is unchanged in kind.
- `backend_cuda.cpp`'s HIP branch compile-checked by hand, closing the gap the plan's check
  leaves (it globs `.cu` only, and the file is a `.cpp`): g++ 14.2, `-std=c++20
  -fsyntax-only -Wall -Wextra`, `-DMAYA_USE_HIP=1 -DMAYA_HAS_WMMA=1`,
  `-DMAYA_HIP_ARCHS="gfx1201"`, `-D__HIP_PLATFORM_AMD__=1 -D__HIP_ROCclr__=1`, the
  `hip_compat` shim dir first on the include path and `-include
  .../hip_compat/cuda_runtime.h` (as `cmake/hip_backend.cmake`'s `maya_hip_runtime`
  carries it for CXX and HIP alike), ROCm 7.1's headers — rc 0. The only 12 warnings are `-Wunused-result` on the `hipGetLastError();`
  statements — the same pre-existing house pattern `src/ds4/ds4_elastic.hpp:382` et al.
  carry (the shapes moved verbatim per ruling Q3; `MAYA_WERROR` is OFF by default)
  (`scratch/fix2-hip-check-backend_cuda.log`).

## GPU / card work left to the manager

Not done here, per the run rules (no GPU) and ruling 12-21: the GPU-linked tests, the
engine's first run, the row's exit gates (GS/G2/G3/GM, decode-during-a-32K-read),
`check_non_linux` phase 1 on the qfn-metal CI, the raw-alloc allowlist entry's departure
(§6), a real HIP build's compile + link of `backend_cuda.cpp`'s HIP branch (§2 — the
branch's syntax is hand-checked, rc 0; the driver's own build and the link step remain),
and the elastic pool's VMM path runtime once the pool is rewired (§2).

## Disclosures

- PARTIAL completion of the conformance remainder: routing (§1) and `--describe` (§3) are
  landed; the VMM move's family + implementation (§2) are landed, its pool rewiring is the
  remaining step; the named overheads (§4) and the conversation-owned K/V (§5) are not
  landed, each with the reason given. None is out of the coder's reach; the two unlanded
  units are beyond this pass's budget, and the VMM pool rewiring's runtime is card-gated.
- The routing is observe-only: the old engine path is the default, today's kernels are byte
  for byte, and no admission reads the Ledger yet. The VMM family is additive: every
  default refuses, so no backend's behaviour changes.
- No GPU work, no engine, no `nvidia-smi`. Relative paths for every shell command; no
  `cd`, no `git stash`, no `pkill -f`/`pgrep -f`; `scratch/` for every log; named-path
  `git add` (never `git add -A`); no sub-agents; no questions asked; no
  `Co-Authored-By`/`Claude-Session`/`Assisted-by` lines; no push.
- The `Write`/`Edit` tools' `filePath` parameter is absolute (the house pattern), always
  inside the worktree.
- `FIX-REPORT.md` is committed with `git add -f` (the shared exclude names it — the house
  pattern).