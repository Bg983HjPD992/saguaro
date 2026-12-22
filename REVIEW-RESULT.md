VERDICT: FIX-FIRST

# REVIEW-RESULT.md - p7-ds4-port-2 (DS4 unit 2 of 3 onto the 1.4 runtime) - local agent review (re-review after the fix pass)

Read-only review of `git diff 214cf38ce..HEAD` (14 commits: unit 2's five - `a454b097b` the N1 fold, `7b96ba0e9` the
GL1 interface adoption, `55317d033` + `35fbaf6ff` the routed wrappers + the first twelve direct sites, `fca5aa474`
the report; the prior review `443f5c685` with its BLOCKED.md; `0b149074c` removing BLOCKED.md after the manager's
ruling 12-21; the fix pass - `94fbc12bb` N1, `b9cd5d423` N2, `8f41f5174` N3, `9fb520b8e` O1 + the early direct
sites, `1c3269501` the TP-check trio, `00e7b97d9` the HC msn check, `90bf0e07f` the FIX-REPORT; 11 files
+1074/-289) against PLAN-p7-ds4-port-2.md (with MANAGER RULING 12-21), REPORT-p7-ds4-port-2.md and FIX-REPORT.md.
Every load-bearing claim re-verified at the source and every plan-named check re-run first-hand at the current HEAD
(90bf0e07f), CPU-only, nothing taken on either report's word. No GPU test binary, no engine, no `nvidia-smi` run
(the cards serve other work); the GPU list is at the bottom.

## Why FIX-FIRST (the headline)

All four of the prior review's findings are fixed and verified (N1 `94fbc12bb`, N2 `b9cd5d423`, N3 `8f41f5174`,
O1 folded into `9fb520b8e`), and the fix pass's new code - the O1 loop's untrack, the early direct sites, the
TP-check trio, the HC msn check, the prefill guard, the four new route-test cases - is sound (verified site by
site below; no new code finding beyond NIT-1's report-accuracy note). But the plan's required items are still
missing or deferred, so under the brief's binding rule (and tools/review_lint.py's VER-6 check) the verdict is
FIX-FIRST:

- The allocation routing is still partial. ~24 raw cudaMalloc/cudaHostAlloc/cudaMallocHost call lines remain in
  src/ds4/ds4_model.cu - 16442-16444 (hc_fuse_check), 16645-16647 (trim_run), 16878-16881, 17001-17002,
  17138-17140 (the sibling clusters), 17644-17894 (the helper GPU pool), 23880 (lm_state), 24432/24442 (rf) -
  locations grep-verified, matching FIX-REPORT's remainder list - plus the 5 HIP-spelling peer all-reduce sites
  (21747-21776). The helper pool among them is one the manager's ruling Q1 explicitly directs to route ("route
  helper_open / DS4_HELPER allocations too"). FIX-REPORT defers the rest as "context-bounded" - a deferral, and
  the brief: a required item missing or deferred is FIX-FIRST "whatever the reason given".
- The VMM-into-mem/ move is not landed. Ruling Q3: "this port does the VMM-into-mem move ... the DS4 port is who
  moves them there now", the Backend change additive. FIX-REPORT defers it as "beyond a fix pass's budget" - a
  deferral.
- --describe is not landed. Ruling Q2: "yes - land --describe now as the small CPU-only CLI over the tested
  describe()/to_json()". FIX-REPORT defers it as needing "a new CPU-only CLI target" - not a blocker (the
  mem-plan CLI at runtime/mem/src/plan_main.cpp is the in-tree pattern; the functions it wraps are tested); a
  deferral.
- The named overheads at load are not landed. The ruling assigns them to this fix pass ("Do the rest of the
  review's FIX-FIRST remainder (the ~35 direct sites, the named overheads at load, the conversation-owned K/V) in
  this fix pass"). The OverheadMeter exists and is tested; the wiring is engine surgery the ruling directs.
- The conversation-owned K/V is not landed. The ruling assigns it to this fix pass; FIX-REPORT's reason ("its
  gates need a card, so it is card work reserved to the manager") conflates the implementation with the gates -
  the ruling reserves only the exit gates (GS/G2/G3/GM, decode-during-a-32K-read) and the allowlist departure as
  card work.
- The raw-alloc allowlist entry's departure is the one remainder row that is NOT a coder omission: ruling 12-21
  reserves it ("the manager's, not the coder's"), and it can leave only once the routing completes anyway.

None of these grounds is one the coder cannot fix: the ruling answered every scope question (Q1-Q3), the
remaining routing is the "mechanical, observe-only" swap shape FIX-REPORT itself describes, and the CLI, the
overheads and the conv K/V are specified and unblocked - so no BLOCKED.md is written this round (the prior
round's BLOCKED.md was correct then; the ruling dissolved it, and the deferrals that replaced it are the coder's
to close).

## The prior review's findings, verified fixed at the source

- **N1 (LOW) - FIXED (`94fbc12bb`)**: `lane_free` (src/ds4/ds4_model.cu:19632) now runs
  `mem_route::untrack(D.vram)` before the `cudaFree` - the routed CPU-lane pointer (`routed_cudaMalloc` at 19602,
  pushed to `d.allocs`) is un-recorded before the raw free even though the erase at 19630-19631 keeps the central
  teardown loops (~Impl 3205-3208, rollback 6520-6523) from seeing it. One line, correct, the F2 shape.
- **N2 (NIT) - FIXED (`b9cd5d423`)**: ds4_mem_route_test gains four cases - `untrack(p, &out)` hands the removed
  record back whole (where/dev/node/bytes/tag); `retrack` restores the map entry and the Ledger's count and the
  restored record untracks exactly like the original; an un-found `untrack` leaves the out pointer alone (sentinel
  checked); a 0-byte record is a `retrack` no-op (matching `track_alloc`'s 0-byte skip at ds4_mem_route.hpp:161).
  The binary is verified built from the current source ("ninja: no work to do" against it) and Passes with the
  cards hidden - the F2 pairing's pure-host half is now tested, the report's coverage claim made good.
- **N3 (NIT) - FIXED (`8f41f5174`)**: prefill's logits copy (models/ds4/ds4_runtime.cpp) now guards
  `ctx.logits->rows != nullptr` / `n_rows >= 1` / `width >= 1` before the memcpy - a malformed window fails by
  name instead of null-dereferencing at `cell_at(0, 0)`.
- **O1 - FIXED (folded into `9fb520b8e`)**: the lane-timing workspace free loop (20479-20483) un-records each
  dalloc'd buffer before the raw `cudaFree`. The `untrack` is unconditional (outside the `d.allocs.erase`'s if) -
  correct: `untrack` passes untracked pointers through, and the buffers are dalloc-recorded (3269).

## New findings

### NIT-1 (report accuracy + pre-existing ledger gap): the lend shadow's ns_alloc path does NOT record, contra FIX-REPORT's claim

FIX-REPORT section 3a says of the lend shadow's fallback (src/ds4/ds4_model.cu:1576) that "the ns_alloc path
already records via hmap". Inaccurate for this site: `ns_alloc` (3343-3371) records nothing on the Ledger - the
recording lives in its central callers hmap (track_alloc at 3409) and halloc (3605), which call it and then record.
`lend_shadow_pin` (1567-1580) calls `ns_alloc` directly (1574) and returns on success, so a shadow pinned through
ns_alloc - the DS4_NUMA_STAGE path, up to `tail_bytes` per lending device, potentially GBs of pinned host memory -
never reaches the Ledger, while the fallback (now routed, correct) does. Pre-existing (this diff changed only the
fallback call), observe-only, on an opt-in path, and the shadow is never freed - so it is a ledger gap, not a leak:
no record is lost, the bytes are simply invisible. Same treatment as O1: fold a `track_alloc` for the ns_alloc path
(with the node, as halloc does) when the remaining routing completes. The fallback's routing itself is verified
correct. It is the only direct `ns_alloc` caller outside halloc/hmap (grep-verified), so the gap is confined to
this one site.

No other finding: the fix pass's new routing sites were each checked alloc-and-free, including every partial-failure
combination (p2p_place's `v` is nullptr-initialized at 3517 and the success push to `d.allocs` is un-recorded by the
central teardown; link_h2d's h/v are nullptr-initialized and every short-circuit combination frees what it
allocated via the routed wrappers; tp_check/tp_flow_member/tp_copy_member/hc_msn_check's failed allocs set their
pointers to nullptr and the frees are nullptr-guarded and routed; the busy experts' fat_w/fat_x/fat_gu are never
freed anywhere - grep-verified - so "live for the run, recorded and kept" is accurate and the ledger stays
consistent).

## What the fix pass changed (verified at the source)

- The early direct sites (`9fb520b8e`): the lend shadow's fallback (1576 - see NIT-1), p2p_place's non-VMM AR
  buffer (3552), the read-help hold placeholders (4819) + read_help_release's `routed_cudaFree` (1661 - the sole
  free path, verified), the link_h2d probe (6564, frees 6578-6579), the busy experts' fat_w/fat_x/fat_gu
  (6990-6992). Each routed alloc's free un-records before the raw call (F2); the raw calls, flags and error codes
  are untouched.
- The TP-check trio (`1c3269501`): tp_check's take lambda + back + the bufs free loop; tp_flow_member's and
  tp_copy_member's stage/back/dv + their frees - every alloc paired, every free routed.
- The HC msn check (`00e7b97d9`): in/out/cnt + back routed; the alloc-failure cleanup frees in/out/cnt via
  `routed_cudaFree` (a failed `routed_cudaMallocHost` of back tracks nothing, so nothing to un-record); the
  end-of-run frees all routed.
- The O1 loop + the N1 one-liner above.
- No nested non-reentrant lock acquire: `track_alloc`/`untrack`/`retrack` release `tracked_mu` before the Ledger
  call (the lock_guard is scoped - ds4_mem_route.hpp:160-207); the routed frees un-track (releasing `tracked_mu`)
  before the raw call and re-acquire only in `retrack` on failure. No new threads, no new stdout lines, no new env
  reads (check_env_ban 3126 unchanged).
- The GL1 interface is still byte-identical to `a2a003652` (`git diff a2a003652 HEAD --
  include/saguaro/model/model.hpp` empty - the plan's "do not change it" honoured).
- serve/qfn_engine.py, engines/ and src/ds4/ds4_main.cpp untouched (`git diff` empty - the old engine path stays
  the default; the family is registered but never called); no generated file in the diff; no secrets and no
  outside-repo paths in the code (the only absolute paths are the plan's own toolchain check commands, quoted in
  the reports - the house pattern the prior reviews accepted).

## The plan's checks, re-run first-hand at the current HEAD (all CPU-only, under nice; logs under scratch/)

- **CUDA sm_75 build**: the full default graph builds rc 0 (nvcc 13.1; 783 work units across
  scratch/review2-build.log + review2-build2.log - the build dir was missing the rest of the default graph's
  targets; now built). The diff compiles into maya-ds4 + the two DS4 CPU tests only (model.hpp's include closure is
  models/ds4/ - grep-verified); all rc 0, 0 errors.
- **CPU ctest** (cards hidden `CUDA_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES=`, serial, classification regenerated -
  523 tests = 149 GPU + 374 CPU): 366/374 Passed. The 5 failures, none the port's: `mm3_lane_test` (the known
  unconditional -mavx2 SIGILL), `ggml_tq_overlay` (the known CMake script-mode error), `ple_reader_selftest` (the
  known load flake), and - new this run, both environmental - `window_guard_test` and `pool_tasks_test`: pure-CPU
  qfn timing tests the diff does not touch (window_guard_test links strata_engine/strata_kernels/strata_core only;
  0 GPU libs in its ldd; engines/ is untouched by the diff), run on a box at load average 146 on 40 cores -
  window_guard_test's process got 0.29 s of user time in 1.96 s real, and its `windows > 100` assertion is a 1500 ms
  wall-clock throughput check; pool_tasks_test hit ctest's timeout under the same load. The prior review passed
  window_guard_test in 1.77 s on a lighter box. `ds4_spec_test` and `ds4_mem_route_test` Pass individually; both
  binaries verified built from the current source ("ninja: no work to do").
- **HIP syntax check** (the plan's exact command, re-run first-hand): rc 0 - "src/ 101 of 101, engines/qfn 82 of
  82 HIP compiles clean for gfx1201" (scratch/review2-hip.log). The fix pass's new routed calls compile clean for
  HIP through the hip_compat shim.
- **check_non_linux** (FULL, `--ggml-dir`, re-run first-hand): rc 0 - 33/33 sources checked, the two documented
  Mac-SDK SKIPs (pool.cpp, generate.cpp - the qfn-metal CI job compiles them with the real SDK); phase 2: 642 entry
  points declared / 564 called / all defined in CUDA + HIP + Metal (scratch/review2-non_linux2.log).
- **check_env_ban**: rc 0 - 3126 reads, all in the allowlist (2275 pairs) (scratch/review2-env_ban.log).
- **The five gen_\* --check**: all rc 0 (scratch/review2-gen_*.log). No generated file is in the diff.
- **The raw-alloc lint**: rc 0 (silent on success); its test: rc 0, OK (scratch/review2-raw_alloc.log,
  review2-raw_alloc_test.log). The `src/ds4/` allowlist entry is unchanged (it leaves only when the routing
  completes - the manager's, per ruling 12-21).

## Plan conformance

Every item the PLAN (PLAN-p7-ds4-port-2.md, with MANAGER RULING 12-21) requires, each marked done (commit) or
missing:

| # | Plan item | Status |
|---|---|---|
| 1 | Fold the unit-1 review's N1 (`p2p_place()` un-records the moved AR buffer) first, as its own commit | done (`a454b097b`) |
| 2 | Read ref/REPORT-p7-ds4-port-1.md's "Unit 2" section as this job's scope | done (REPORT cites it; the scope is enumerated) |
| 3 | Adopt the GL1 model.hpp interface (`a2a003652`) verbatim; adapt DS4 to it; do not change it without naming the change | done (`7b96ba0e9`; byte-identical to `a2a003652`, re-verified; DS4 adapted - prefill's ReadCtx + the drafter's two StateParts) |
| 4 | Every DS4 allocation through mem/'s route - the ~48 direct cudaMalloc/cudaHostAlloc sites; ruling Q1: route helper_open/DS4_HELPER too | missing (partial - the fix pass added the early sites, the TP-check trio and the HC msn check on unit 2's twelve; ~24 raw call lines + the 5 HIP-spelling peer all-reduce sites remain raw, including the helper pool Q1 directs to route; locations grep-verified) |
| 5 | The VMM shapes of ds4_elastic.hpp into mem/'s backend (the Backend interface gains a VMM family, additive; ruling Q3: this port does it now) | missing (not landed; deferred as "beyond a fix pass's budget" - a deferral) |
| 6 | The raw-alloc allowlist entry LEAVES at this unit's exit | manager-owned (ruling 12-21: "the manager's, not the coder's"; card work) - not a coder omission; it leaves when item 4 completes |
| 7 | The planner-sized bind with --describe/--plan; ruling Q2: land --describe now as the small CPU-only CLI | missing (--describe not landed; deferred; the full planner-sized bind is owed per the ruling, listed as owed not a blocker) |
| 8 | The named overheads at load (MEM-3), in this fix pass per the ruling | missing (the OverheadMeter exists and is tested; unwired) |
| 9 | The conversation-owned K/V (the design's U2), in this fix pass per the ruling | missing (not landed; FIX-REPORT's "card work" reason conflates the implementation with the gates the ruling reserves) |
| 10 | The old engine path stays the default | done (ds4_main.cpp/serve/engines untouched - verified; the family is registered but never called) |
| 11 | The plan's checks (CUDA sm_75 + CPU ctest, HIP syntax, check_non_linux, env_ban + gen_*, raw-alloc lint + its test; no card time) | done (re-run first-hand here, all green; the 5 ctest failures the environmental set, triaged above) |
| 12 | Commits per piece on the local branch, plain messages, no attribution lines | done (14 commits in range, plain, no Co-Authored-By/Claude-Session/Assisted-by trailers - grep-verified; the manager pushes) |
| 13 | Off-ramp: if the unit is bigger than one job, stop at a clean commit AFTER the allocation routing + bind and write the remainder in REPORT | not met - the routing is partial and the bind is absent, so the off-ramp's named point is not reached; the fix pass defers the remainder with reasons, which the brief makes FIX-FIRST whatever the reason |

Rows 4, 5, 7, 8 and 9 are missing - hence FIX-FIRST. Row 6 is reserved to the manager by the ruling. The remainder
is documented in FIX-REPORT with what each needs and where; the locations are re-verified above.

## GPU / card work left to the manager (none run here, per the run rule)

- The 149 GPU-linked ctest tests (my ldd classification, regenerated: scratch/gpu-tests.txt; 523 total = 149 GPU +
  374 CPU).
- The engine's first run (the family is registered but never called; the old path is the default).
- `ds4_index_score_tc` on a card (unit 1's fix made it compile).
- The clean stamped-build re-measure of both DS4 PERF-3 rows before the first A/B (PERF-8).
- The row's gates: GS (stamp/clean), G2 (KL), G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K reads,
  TTFT under load), GM (VER-4), decode during a 32K read, G4 where behaviour moves - all reserved to the manager by
  ruling 12-21.
- check_non_linux phase 1's two SKIPs (pool.cpp, generate.cpp) on the qfn-metal CI job (the real Mac SDK).
- The raw-alloc allowlist entry's departure (ruling 12-21).

Rules checked: MEM-1 (the route / the raw-alloc allowlist; tools/lint/raw_alloc_allow.txt,
runtime/mem/.../ledger.hpp), MEM-3 (the named overheads; runtime/mem/.../load_overheads.hpp), CTX-3a (the drafter's
rings on the host; models/ds4/ds4_spec.hpp), DRAFT-3 (the drafter's parts declared with the conversation's;
models/ds4/tests/ds4_spec_test.cpp), D-001 (answer_reserve), VER-6 (the review conformance rule;
tools/review_lint.py). plans/arch-next/SPEC-saguaro.md is absent from this worktree (as in both prior reviews); the
rule ids are verified against the tree's own seats. No rule's behaviour is changed by the diff - the routing is
observe-only, the new path is registered but never called, the old path is the default.

## Disclosures

- This is a re-review after the fix pass: the prior review (`443f5c685`) was FIX-FIRST + BLOCKED.md; the manager's
  ruling 12-21 answered its Q1-Q3; the coder removed BLOCKED.md (`0b149074c`) and ran the fix pass. This review
  re-verified everything at the current HEAD, re-ran every plan-named check first-hand, and takes nothing on either
  report's word.
- No BLOCKED.md is written: every FIX-FIRST ground this round is within the coder's reach (the ruling answered the
  scope questions; the remainder is mechanical or specified) - none is a manager action, a missing tool or file, or
  a scope decision.
- REVIEW-RESULT.md is the only file written and committed this round (named-path `git add -f` past the shared
  exclude, the house pattern); no code edited; no GPU/engine/`nvidia-smi`; relative paths for every shell command;
  no `cd`/`cd ..`, no `git stash`, no `pkill -f`/`pgrep -f`; `scratch/` for the logs; no sub-agents; no questions
  asked; no Co-Authored-By/Claude-Session/Assisted-by lines; no `git add -A`; no push; tools/review_lint.py OK.
- The Write tool's `filePath` parameter requires an absolute path; the one file written is inside this worktree
  (/data/llm/saguaro-q1-p7-ds4-port-2/REVIEW-RESULT.md) - every shell command used relative paths (the toolchain
  paths are the plan's own check commands).
- The box was at load average 90-146 (40 cores) during this review's test runs - the environmental basis for the
  window_guard_test/pool_tasks_test triage is recorded above with the numbers (0.29 s user / 1.96 s real for
  window_guard_test; 0 GPU libs in its ldd; engines/ untouched by the diff).