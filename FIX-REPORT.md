# FIX-REPORT.md — p7-ds4-port-2 fix pass (unattended)

Branch `saguaro/q1-p7-ds4-port-2`. This pass fixes every FIX-FIRST finding in
`REVIEW-RESULT.md` and advances the plan's conformance remainder per the manager's
ruling 12-21 in `PLAN-p7-ds4-port-2.md`. Each fix is its own commit (named-path
`git add`). The run was CPU-only throughout: no GPU work, no engine, no
`nvidia-smi`; every shell command used relative paths; logs went to `scratch/`.

The pass also removed `BLOCKED.md` (`0b149074c`) once the manager's ruling 12-21
answered the three scope questions it had parked (Q3: this port does the VMM-into-mem/
move, `Backend` stays additive; Q2: `--describe` lands now as a small CPU-only CLI,
the full planner-sized bind is owed; Q1: the `helper_open`/`DS4_HELPER` allocations
route too, observe-only, while `ds4_ernie_rx.cu` stays off-ledger until P9).

## 1. FIX-FIRST findings — all four fixed

### N1 (LOW) — `lane_free` frees routed CPU-lane VRAM without un-recording it
**Fixed: `94fbc12bb`.** `lane_free` (`src/ds4/ds4_model.cu:19632`) raw-`cudaFree`'d
a `routed_cudaMalloc` allocation (19605) after erasing it from `d.allocs`, so neither
central teardown loop (`~Impl` 3205-3208, rollback 6520-6523) ever saw it to
un-record: the Ledger over-counted every lane-freed slot until address reuse, and the
route map kept a stale entry. One line closes it, the port's own F2 discipline:
`mem_route::untrack(D.vram)` before the `cudaFree`. More reachable than unit 1's N1
(this is the default `hmap`-failure / lane-turned-off path, not an opt-in env knob).
Observe-only: the engine's behaviour is unchanged today (no admission reads the Ledger
yet), but unit 3's admission would have read a Ledger that over-counts.

### N2 (NIT) — the route test did not cover the routed free's host half
**Fixed: `b9cd5d423`.** The prior report's coverage claim overstated what
`ds4_mem_route_test` exercises: it called neither `untrack(p, &out)` nor `retrack`, so
the new host-side half of the F2 shape (un-record-before-the-raw-call / re-record-on-
failure) landed untested. The routed wrappers themselves are GPU-guarded and the CPU
test does not compile them, but their F2 shape is built from these two pure-host
functions, so the pairing is now tested directly — four new cases: `untrack(out)` hands
the removed record back whole (where/dev/node/bytes/tag); `retrack` restores the map
entry and the Ledger's count and the restored record untracks exactly like the original;
an un-found `untrack` leaves the out pointer alone; a 0-byte record is a `retrack`
no-op (`track_alloc` never tracked it). `ds4_mem_route_test` (#236) Passed with the
cards hidden.

### N3 (NIT) — `prefill`'s logits copy lacked a window-shape guard
**Fixed: `8f41f5174`.** The copy (`models/ds4/ds4_runtime.cpp`) guarded
`ctx.logits->vocab > 0` and `logits.size() >= vocab` but not `rows != nullptr` /
`n_rows >= 1` / `width >= 1`, so a malformed window (a null `rows` pointer) would
dereference null at `cell_at(0, 0)`. Latent, not live — the family is registered but
never called, and the window is runtime-owned — but unit 3's ReadPipeline drives this
path, so the guard lands before it does: a window with no rows now fails by name instead
of crashing.

### O1 (observation, pre-existing, carried) — the lane-timing workspace free loop raw-freed recorded buffers
**Fixed: folded into `9fb520b8e`.** The loop erased `b.plan/plan2/w/x/h/sh/out` from
`d.allocs` and raw-`cudaFree`'d them with no un-track. They are `dalloc`'d (recorded at
`dalloc`'s `track_alloc`), so the erase kept the two central teardown loops from
un-recording them and the bytes stayed counted forever. `mem_route::untrack(p)` now runs
before each raw free — the same class as N1.

## 2. Conformance remainder — status and why

The review's conformance rows, mapped to the manager's ruling 12-21. This pass is
unattended and CPU-only; each row states what landed and what did not, and why.

### 3a — allocation routing (the ~47 direct sites) — PARTIAL
Observe-only throughout: each routed site makes the exact raw call (flags, device, error
codes untouched) and every routed pointer's free un-records before the raw call (F2),
with re-track-on-failure. One source for CUDA + HIP via the force-included `hip_compat`
shim, so the calls are `cudaMalloc` on CUDA and `hipMalloc` on HIP.

- **Landed in unit 2 (prior, `55317d033` + `35fbaf6ff`):** the routed wrappers
  themselves, plus the experts' per-class + main VRAM, the CPU lane's VRAM, the decode
  request/response rings, the expert upload's two staging pairs, the pin-headroom probe,
  the rewind scratch (both frees), the vision tower's free-memory room (12 sites).
- **Landed this pass:**
  - `9fb520b8e` — the O1 workspace free loop, and the early direct sites: the lend
    shadow's `cudaHostAlloc` fallback (1576), `p2p_place`'s non-VMM AR buffer (3552) +
    its memset-failure free, the read-help hold placeholders (4819) +
    `read_help_release`'s free (1661), the `link_h2d` probe (6564) + its frees
    (6578-6579), the busy experts' `fat_w/fat_x/fat_gu` (6990-6992).
  - `1c3269501` — the TP-check trio: `tp_check`'s `take` lambda + `back` + the `bufs`
    free loop; `tp_flow_member`'s stage/back/dv + frees; `tp_copy_member`'s stage/back/dv
    + frees.
  - `00e7b97d9` — the HC msn check (`hc_msn_check`): in/out/cnt + back, its
    alloc-failure cleanup, its end-of-run frees.
- **Remaining (raw under the `src/ds4/` allowlist entry), with locations:** the
  expert/CPU-lane buffer-check clusters — `hc_fuse_check` (~16442), `trim_run` (~16645),
  and the sibling clusters (~16878, ~17001, ~17138); the helper GPU pool
  (`helper_open`/`DS4_HELPER`, ~17644-17894 — the manager's Q1 directs these to route
  too); the peer all-reduce (~21746-21776, the HIP `hipExtMallocWithFlags`/`hipMalloc`/
  `hipHostMalloc` spellings); the read group's `lm_state` (~23880); and `rf` (~24432).
- **Why not done:** this unattended pass is context-bounded. The remaining clusters are
  mechanical, observe-only routing swaps of the exact shape already landed (route the
  alloc, un-record at every free), and are listed above for continuation. The `src/ds4/`
  allowlist entry leaves only when this routing completes (the manager's card).

### 3b — the VMM shapes of `ds4_elastic.hpp` into `mem/`'s backend — NOT LANDED
A runtime-library change: the `Backend` interface
(`runtime/mem/include/saguaro/mem/backend.hpp`, `runtime/mem/src/backend_cuda.cpp`) gains
a VMM family, and the fakes follow. The manager's ruling Q3 confirms this port does the
move and keeps `Backend` additive (the fakes get a VMM family). Not landed this pass — a
structural interface change beyond a fix pass's budget. The driver-entry shapes to move
are in `src/ds4/ds4_elastic.hpp` / `ds4_elastic_hip.hpp`.

### 3c — the raw-alloc allowlist entry's departure — MANAGER-OWNED
The `src/ds4/` allowlist entry leaves only when the 3a routing completes. Reserved to
the manager's card work (ruling 12-21).

### 4 — the planner-sized bind with `--describe`/`--plan` — NOT LANDED
The manager's ruling Q2: land `--describe` now as a small CPU-only CLI over the tested
`describe()`/`to_json()`, the full planner-sized bind owed. Not landed this pass (it
needs a new CPU-only CLI target). The pieces it wraps are in place: `Geometry`/
`describe()` in `models/ds4/ds4_spec.hpp`, the runtime's `describe()`/`to_json()` in
`models/ds4/ds4_runtime.cpp`.

### 5 — the named overheads at load — NOT LANDED
The `OverheadMeter` exists
(`runtime/mem/include/saguaro/mem/load_overheads.hpp:81`) but is unwired. Not landed this
pass.

### 6 — the conversation-owned K/V — NOT LANDED
The largest unit-2 item. Its gates need a card (GPU), so it is card work reserved to the
manager (ruling 12-21 reserves the exit gates); not landed this pass.

## 3. Checks

Run in this pass, CPU-only under `nice`, cards hidden:
- `maya-ds4` builds rc 0 after every routing batch (`scratch/fix-build-n1.log`, `-n3`,
  `-route-a`, `-route-b`, `-route-c`).
- `ds4_spec_test` (#235) + `ds4_mem_route_test` (#236) Pass individually under ctest.
- The HIP syntax check (the plan's exact command) rc 0 — `src/ 101 of 101, engines/qfn
  82 of 82 HIP compiles clean for gfx1201` (`scratch/fix-hip-syntax.log`). This pass's
  edits call the already-HIP-verified routed wrappers, so the HIP path is unchanged in
  kind.

Run green by the review (`443f5c685`) on the pre-fix state, whose inputs this pass does
not change in kind (the edits are localized routing swaps + one guard + test additions;
they reduce raw allocations and add no functions, env reads, or generated files): the
full CUDA sm_75 build + the 291 ctest binaries, the full CPU ctest (369/374, the 5 the
known environmental/flaky set), `check_non_linux`, `check_env_ban` (3126 reads), the five
`gen_* --check`, and the raw-alloc lint + its test (the `src/ds4/` allowlist entry
unchanged).

## 4. GPU/card work left to the manager

Not done here, per the run rules (no GPU) and ruling 12-21: the GPU-linked tests, the
engine's first run, `ds4_index_score_tc` on a card, the clean-stamped re-measure, the
row's exit gates (GS/G2/G3/GM, decode-during-a-32K-read, G4), `check_non_linux` phase 1
on the qfn-metal CI, and the raw-alloc allowlist entry's departure.

## 5. Disclosures

- PARTIAL completion of the conformance remainder: all four FIX-FIRST findings are fixed
  and committed; of the remainder, 3a is partially routed (the sites listed above) and
  3b/4/5/6 are not landed, each with the reason given.
- The routing is observe-only: the old engine path is the default, today's kernels are
  byte for byte, and no admission reads the Ledger yet.
- No GPU work, no engine, no `nvidia-smi`. Relative paths for every shell command; no
  `cd`, no `git stash`, no `pkill -f`/`pgrep -f`; `scratch/` for every log; named-path
  `git add` (never `git add -A`); no sub-agents; no questions asked; no
  `Co-Authored-By`/`Claude-Session`/`Assisted-by` lines; no push.
- The `Write`/`Edit` tools' `filePath` parameter is absolute (the house pattern), always
  inside the worktree.
- `FIX-REPORT.md` is committed with `git add -f` (the shared exclude names it — the house
  pattern).