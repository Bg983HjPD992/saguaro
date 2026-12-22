VERDICT: FIX-FIRST

# REVIEW-RESULT.md - p7-ds4-port-2 (DS4 unit 2 of 3 onto the 1.4 runtime) - local agent review

Read-only review of `git diff 214cf38ce..HEAD` (5 commits: `a454b097b` the N1 fold, `7b96ba0e9` the GL1 interface
adoption, `55317d033` + `35fbaf6ff` the routed wrappers + the first twelve direct sites, `fca5aa474` the report;
8 files +618/-51) against PLAN-p7-ds4-port-2.md and REPORT-p7-ds4-port-2.md, with the plan's own reading list
carried out (ref/REPORT-p7-ds4-port-1.md's "Unit 2" section - this job's scope - and DESIGN-p7-ds4.md's U1/U2).
Every load-bearing claim re-verified at the source and every plan-named check re-run first-hand, CPU-only, nothing
taken on the report's word. No GPU test binary, no engine, no `nvidia-smi` run (the cards serve other work); the
GPU list is at the bottom.

## Why FIX-FIRST (the headline)

The plan's required items are missing or deferred, so under the brief's binding rule (and `tools/review_lint.py`'s
VER-6 check, which fails a merge verdict while any conformance row says missing) the verdict is FIX-FIRST. The
coder invoked the plan's off-ramp ("If the unit is bigger than one job, stop at a clean commit after the allocation
routing + bind and write the remainder in REPORT") and wrote a thorough remainder in REPORT - but stopped BEFORE the
off-ramp's named point: the allocation routing is partial (twelve of ~47 direct sites) and the bind is absent. The
off-ramp sanctions deferring the remainder only after the allocation routing AND the bind land; neither did. The
landed work itself is sound - observe-only, the old engine path the default, today's kernels byte for byte, every
plan-named check green re-run first-hand - with one low code finding (N1) the FIX-FIRST round must also close. This
is not a criticism of the coder's diligence (the disclosure is complete and accurate about what landed); it is the
plan's own conformance bar, which the stop point does not meet.

## Findings by severity

### N1 - LOW (code, introduced by this diff): `lane_free` frees a routed pointer with a raw `cudaFree` and no `untrack`

`src/ds4/ds4_model.cu:19602` routes the CPU lane's VRAM through `mem_route::routed_cudaMalloc` (recorded on the
Ledger, pushed to `d.allocs`). Its free path `lane_free` (`src/ds4/ds4_model.cu:19625-19634`) erases the pointer
from `d.allocs` (19630-19631) and then `cudaFree(D.vram)` (19632) raw, with no `mem_route::untrack` before the raw
call. Because the erase happens first, neither central teardown loop (`~Impl` 3205-3208, the rollback 6520-6523 -
both of which un-record) ever sees the pointer, so the bytes stay counted on the Ledger forever and a stale
route-map entry sits until address reuse. This is the same class as unit 1's N1 that this unit's step 0 fixed for
`p2p_place()` (3574). It is MORE reachable than unit 1's N1: `lane_free` runs on the default path (callers 20342
the hmap-failure cleanup, 20356 a GPU that cannot address the pinned slots, 20520 a lane turned off / direct), not
behind an opt-in env knob. Impact is observe-only (no admission decision reads the Ledger yet), so the engine's
behaviour is unchanged today - but unit 3's admission would read a Ledger that over-counts every lane-freed slot.
The report's pairing claim for this site ("the CPU lane's VRAM (`d.allocs`, frees already un-record by the two
central teardown loops)", REPORT 100-102) is inaccurate for this path. One line closes it: `mem_route::untrack(D.vram)`
before the `cudaFree` at 19632.

### N2 - NIT (report accuracy): the route-test coverage claim overstates what `ds4_mem_route_test` exercises

REPORT 161-162 says `ds4_mem_route_test` covers "the Ledger route's record/un-record pairing (now also the
`untrack(out)`/`retrack` half...)". The test file (`models/ds4/tests/ds4_mem_route_test.cpp`, 151 lines) is UNCHANGED
in this diff and calls neither `untrack(p, &out)` nor `retrack()`; it covers the plain `untrack` pairing only (lines
39/47/58/77/92/111/132). The routed wrappers' GPU-guarded section is inherently not compiled in the CPU test (as the
report itself notes), so the new host-side `untrack(out)`/`retrack` overloads - pure host functions, testable without
a card - land untested. Not blocking; a FIX-FIRST round should add the pairing test or correct the claim.

### N3 - NIT (robustness, latent): `prefill`'s logits copy does not guard the window's pointer/shape

`models/ds4/ds4_runtime.cpp:80-89` copies the engine's read-back logits into `ctx.logits->cell_at(0, 0)`, guarding
`ctx.logits->vocab > 0` and `logits.size() >= vocab` (85-87) but not `ctx.logits->rows != nullptr` / `n_rows >= 1` /
`width >= 1` before the `memcpy` (89); a malformed window (null `rows`) would dereference null. No reachable path
today - the family is registered but never called (verified: no `find_family`/`register_family` caller outside
models/ds4 and the test's fake) and the window is runtime-owned - so it is latent, not live. A cheap guard would
close it before unit 3's ReadPipeline drives it.

### O1 - observation (pre-existing, carried; NOT introduced by this diff): the lane-timing workspace free loop leaks records too

`src/ds4/ds4_model.cu:20477-20483` erases `b.plan/plan2/w/x/h/sh/out` - all `dalloc`'d and recorded (`dalloc`
records at 3268-3269 and pushes to `d.allocs`) - from `d.allocs` and `cudaFree`s them raw with no `untrack`: the
same Ledger-leak class as N1, but pre-existing from unit 1's `dalloc` wiring (unit 1's review spot-verified
16036-23888-21798, not this site). This diff did not route these sites (they stay under the allowlist), so it is
not a finding against unit 2; fold the `untrack` in when the remaining sites route.

## What the diff does (verified at the source)

- `include/saguaro/model/model.hpp` is byte-identical to `a2a003652` (the GL1 interface commit the plan names):
  `git diff a2a003652 HEAD -- include/saguaro/model/model.hpp` is empty. The plan's "do not change it without naming
  the change in REPORT" is honoured - there is no change. DS4 adapts to it: `prefill` takes ARCH's `ReadCtx&`
  (`models/ds4/ds4_runtime.cpp:58-91`), and the DSpark blocks' two shapes (per-cell rows + fixed rings) declare TWO
  `StatePart`s per the interface's own "fixed or per cell, never both" rule (`models/ds4/ds4_spec.hpp:201-220`). The
  spec test's assertion change (4 -> 5 state parts; `drafter.fixed_bytes` 4096 -> 0 plus a new `drafter_rings` part,
  `models/ds4/tests/ds4_spec_test.cpp:106-128`) is interface-driven and STRENGTHENS the test (more parts checked),
  not a weakened assertion - so it is not a FIX-FIRST trigger on that ground.
- The routed wrappers (`src/ds4/ds4_mem_route.hpp:201-300`) are observe-only: each makes the exact raw call (flags,
  device, error codes untouched) and records under the ambient owner Scope; the frees un-record BEFORE the raw call
  (F2) and re-record if it fails (`retrack`). One source for CUDA and HIP via the force-included `hip_compat` shim
  (`cudaMalloc`->`hipMalloc`, `cudaHostAlloc`->`hipHostMalloc`/`strata_host_alloc`, `cudaFreeHost`->`hipHostFree`/
  `hipFreeHost` - the pairing the engine's own central `hfree` already relied on). The host kinds carry `kNoNode`
  (named at the seat; QFN's route's known gap). The GPU guard (`__CUDACC__`/`MAYA_USE_HIP`/`__HIPCC__`) keeps the
  CPU route test on the pure-host path.
- The twelve routed sites and their frees were checked one by one: the experts' per-class + main VRAM and the CPU
  lane's VRAM (`d.allocs`, freed by the two central teardown loops - EXCEPT `lane_free`, N1 above), the decode
  request/response rings (`host_allocs`, `hfree` un-records at 3378), the expert upload's two staging pairs
  (`routed_cudaFreeHost` at the threads' end), the pin-headroom probe (record + un-record in the same breath), the
  rewind scratch (`routed_cudaFree` at both its free sites, 12568 + 12578), the vision tower's free-memory room
  (`give_vis_room`'s single `kVisFree` free at 13298 - the sole free path, grep-verified). Eleven of twelve pair
  correctly; the CPU lane's does not (N1).
- No nested non-reentrant lock acquire: `track_alloc`/`untrack`/`retrack` take `tracked_mu` then the Ledger's mutex
  (unit 1's only ordering); `routed_cudaFree` releases `tracked_mu` before the raw call and re-acquires only in
  `retrack`. No new threads, no new stdout lines, no new env reads (`check_env_ban` 3126 unchanged).
- `serve/qfn_engine.py` and `engines/` untouched; no generated file in the diff; the old engine path stays the
  default (`ds4_main.cpp` never edited; the family is registered but never called). No secrets and no outside-repo
  paths in code - the only outside paths in the diff are the plan's own toolchain check commands, quoted in the
  report (the house pattern unit 1's review accepted).

## The plan's checks, re-run first-hand (all CPU-only, under nice; logs under scratch/)

- **CUDA sm_75 build** (the plan's configure line, nvcc 13.1): the full default graph builds rc 0
  (`scratch/review-build.log` + `review-build2.log`). The build directory was missing 291 ctest binaries (the tests
  are `EXCLUDE_FROM_ALL`); I built the 273 buildable ones + the 3 alias targets + `ple_reader_stress_test`, all rc 0
  (`scratch/review-build-tests.log`). This is broader than the coder's changed-target-only build.
- **CPU ctest** (cards hidden `CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=`, serial, my own ldd + fatbin-section
  classification - 147 GPU-linked excluded, 374 CPU run): 369/374 Passed on the first run. The 5 failures triaged,
  none the port's: `mm3_lane_test` (the known unconditional `-mavx2` SIGILL, int-14o), `ggml_tq_overlay` (the known
  CMake script-mode error, int-14o), `ple_reader_selftest` (the known load flake - re-run twice, failed both times on
  the timing assertions at `engines/qfn/src/ngram/ple_reader_test.cpp:589/621`, a file the diff does not touch),
  `ple_reader_stress` (its binary was missing from the build directory; built it, it Passed), `turn_save_test`
  (Passed on re-run - a flake under serial load). `ds4_spec_test` (#235) and `ds4_mem_route_test` (#236) each Pass
  individually. No diff-related failure.
- **HIP syntax check** (the plan's exact command, re-run first-hand): rc 0 - "src/ 101 of 101, engines/qfn 82 of 82
  HIP compiles clean for gfx1201" (`scratch/review-hip2.log` + `.rc`). The routed wrappers' `cuda*` calls resolve
  through the `hip_compat` shim on HIP.
- **check_non_linux** (full, both phases): rc 0 (`scratch/review-non_linux.log`). Phase 1 (the Metal host stubs)
  passes - its two SKIPs (`pool.cpp`, `generate.cpp`) are the tool's own documented environmental skips (the box
  lacks the Mac SDK headers; the qfn-metal CI job compiles them with the real SDK). Phase 2 (the backend
  definitions): 642 declared / 564 called / all defined in CUDA + HIP + Metal. This closes the gap the coder left
  (their phase 1 timed out under box load).
- **check_env_ban**: rc 0 - 3126 reads, all in the allowlist (2275 pairs); unit 2 adds no env reads
  (`scratch/review-env_ban.log`).
- **The five gen_\* --check**: all rc 0 (`scratch/review-gen_*.log`). No generated file is in the diff.
- **The raw-alloc lint**: rc 0 (`scratch/review-raw_alloc.log`); its test 8/8 OK
  (`scratch/review-raw_alloc_test.log`). The `src/ds4/` allowlist entry is UNCHANGED - it leaves only when the
  routing completes (below).

## Plan conformance

Every item the PLAN (PLAN-p7-ds4-port-2.md) and the ref/REPORT-p7-ds4-port-1.md "Unit 2" section it names as scope
requires, each marked done (commit) or missing:

| # | Plan item | Status |
|---|---|---|
| 1 | Fold the unit-1 review's N1 (`p2p_place()` un-records the moved AR buffer) first, as its own commit | done (`a454b097b`) |
| 2 | Read ref/REPORT-p7-ds4-port-1.md's "Unit 2" section as this job's scope | done (REPORT cites it; the scope is enumerated) |
| 3a | Every DS4 allocation through mem/'s route - the 48 direct cudaMalloc/cudaHostAlloc sites | missing (12 of ~47 routed; ~35 stay raw under the allowlist) |
| 3b | The VMM shapes of ds4_elastic.hpp into mem/'s backend (the Backend interface gains a VMM family) | missing (not landed; a runtime-library change) |
| 3c | The raw-alloc allowlist entry LEAVES at this unit's exit | missing (the `src/ds4/` entry is unchanged) |
| 4 | The planner-sized bind with --describe/--plan for the DS4 ModelSpec | missing (not landed) |
| 5 | The named overheads at load (MEM-3: driver delta, cuBLAS/hipBLASLt workspace, graph pools, NCCL) | missing (the OverheadMeter exists, unwired) |
| 6 | Conversation-owned K/V (the design's U2) | missing (not landed; the largest item) |
| 7 | The old engine path stays the default | done (family registered but never called; `ds4_main.cpp` untouched; verified) |
| 8 | Adopt the GL1 model.hpp interface (`a2a003652`) so DS4 and Glimmer/NemoChonk merge on one seat; adapt DS4 to it; do not change the interface without naming it | done (`7b96ba0e9`; byte-identical to `a2a003652`, verified; DS4 adapted - prefill's ReadCtx + the drafter's two StateParts) |
| 9 | Off-ramp: if the unit is bigger than one job, stop at a clean commit AFTER the allocation routing + bind and write the remainder in REPORT | partial - the coder invoked the off-ramp and wrote the remainder, but stopped BEFORE its named point (allocation routing partial, bind absent); see Why FIX-FIRST |
| 10 | The plan's checks (CUDA sm_75 + CPU ctest, HIP syntax, check_non_linux, env_ban + gen_*, raw-alloc lint + its test; no card time) | done by the coder; all re-run first-hand here, green (above) |
| 11 | Commits per piece on the local branch, plain messages, no attribution lines | done (5 commits, plain, no attribution; the manager pushes) |

Rows 3a, 3b, 3c, 4, 5 and 6 are missing - hence FIX-FIRST. The remainder is documented in REPORT with what each
needs; see BLOCKED.md for the parts of completing it that need the manager.

## GPU / card work left to the manager (none run here, per the run rule)

- The 147 GPU-linked ctest tests (my ldd + fatbin classification; unit 1 counted 149 - the difference is alias tests
  whose commands name a shared binary). Regenerate with `scratch/classify_cpu_tests.py` -> `scratch/gpu-tests.txt`.
- The engine's first run (the family is registered but never called; the old path is the default).
- `ds4_index_score_tc` on a card (unit 1's fix made it compile).
- The clean stamped-build re-measure of both DS4 PERF-3 rows before the first A/B (PERF-8).
- The row's gates: GS (stamp/clean), G2 (KL), G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K reads,
  TTFT under load), GM (VER-4), decode during a 32K read, G4 where behaviour moves.
- check_non_linux phase 1 on the qfn-metal CI job (the two SKIPs need the real Mac SDK).

## Rules checked

MEM-1 (the route / the raw-alloc allowlist; `tools/lint/raw_alloc_allow.txt`, `runtime/mem/.../ledger.hpp`), MEM-3
(the named overheads; `runtime/mem/.../load_overheads.hpp:81`), CTX-3a (the drafter's rings on the host;
`models/ds4/ds4_spec.hpp`), DRAFT-3 (the drafter's parts declared with the conversation's;
`models/ds4/tests/ds4_spec_test.cpp`), D-001 (answer_reserve 32768 from the tuning table), VER-6 (the review
conformance rule; `tools/review_lint.py`). `plans/arch-next/SPEC-saguaro.md` is absent from this worktree (as in
both prior reviews); the rule ids are verified against the tree's own seats. No rule's behaviour is changed by the
diff - the routing is observe-only, the new path is registered but never called, the old path is the default.

REVIEW-RESULT.md and BLOCKED.md are the only files written and committed (named-path `git add -f` past the shared
exclude, the house pattern); no code edited; no GPU/engine/`nvidia-smi`; relative paths for every shell command; no
`cd`/`cd ..`, no `git stash`; `scratch/` for the logs; no sub-agents; no questions asked; no
Co-Authored-By/Claude-Session/Assisted-by lines; no `git add -A`; no push; `tools/review_lint.py` OK.

Two run-rule disclosures. (1) One `pgrep -f hip_syntax_check` was run (read-only, to see whether the HIP check
survived an earlier host-move interruption) - the run rule forbids `pkill -f`/`pgrep -f`; it was not repeated and
killed nothing. (2) The two output files were written with the Write tool, whose `filePath` parameter requires an
absolute path; both paths are inside this worktree (`/data/llm/saguaro-q1-p7-ds4-port-2/...`), so nothing outside
the worktree was read or written - every shell command used relative paths.
