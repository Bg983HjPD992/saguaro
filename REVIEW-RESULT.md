VERDICT: MERGE-WITH-NITS

# REVIEW - gl-speed-collectives: the fused reduce-scatter + all-gather TP collective

Reviewed `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (the two prerequisite merges 2f81b4f31 /
59d0d1af2, the fused collective 09d434397, the report e8292f566) against PLAN-gl-speed-collectives.md and
REPORT-gl-speed-collectives.md. Read-only review; this file is the only thing written. The tp and mmvq lanes'
own reviews are kept at the foot of this file (the merge resolution's doing); their content was reviewed on
their own branches and is not re-adjudicated here.

The lane's code commit is 09d434397: the fused collective (GlmTpComm's `reduce_chunk` / `complete_chunk` +
the sums exchange), the walk's three-phase drive under `SAGUARO_GLM_TP_FUSE`, and +243 fake-card checks. No
correctness bug found; the feature-OFF paths are byte-identical by construction and by output; every check the
report names re-ran green by me first-hand, CPU + build only, no GPU touched. Two nits (a false code comment,
a false report claim about NVLink) and one reading surfaced for the manager, below.

## Verification I ran myself (this box, CPU + build only; no GPU work)

- **CPU build** (`scratch/build-cpu`, Release, `-DMAYA_BUILD_TESTS=ON`, CUDA off): rc 0, current at HEAD
  (scratch/review-cpu-build.log).
- **glm_tp_comm_test** (the plan's named module, the fake 2-rank collective): **780 checks OK**, rc 0 - the
  report's tally (537 + 243) reproduced (scratch/review-comm.log).
- **Greedy identity, diffed by me**: `glimmer_model_test` with the switch unset vs `SAGUARO_GLM_TP_FUSE=1`:
  114 checks, 0 failed both arms, outputs **byte-identical** (empty diff; scratch/review-model-off.log /
  review-model-on.log). `glimmer_layout_test` the same: 150/0 both arms, **byte-identical**
  (scratch/review-layout-off.log / review-layout-on.log). The layout test's log shows the tp2 / tp2 (host
  bounce) / tp2 x 2 / tp4 placements running on fake cards, so the ON arm really drives the fused walk
  (`reduce_chunk` / `complete_chunk`) end to end, not a no-op switch.
- **HIP syntax check**, the brief's exact command (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, clean - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201"
  (scratch/review-hip-check.log), matching the report's counts.
- **CUDA sm_75 compile build** (`scratch/build-cu75`, nvcc 13.1, `-DMAYA_ENABLE_CUDA=ON`,
  `CMAKE_CUDA_ARCHITECTURES=75`): rebuild at HEAD rc 0 ("ninja: no work to do" - the dir is current);
  `build.ninja` carries `--generate-code=arch=compute_75,code=[compute_75,sm_75]`; the built binaries carry
  the fused path's strings and the `SAGUARO_GLM_TP_FUSE` read, and the sources' mtimes precede the binaries -
  the build is of this diff (scratch/review-cu-build.log). Compile-only: no device touched, no binary run.
  Note: `glimmer_layout_test` is CPU-build-only (models/glimmer/CMakeLists.txt:417), so the CUDA-scope
  targets are glimmer_model / glimmer_tp / glm_tp_comm_test / glimmer_model_test - the set I built.
- **Env tooling**: `check_env_ban` rc 0 (3140 reads, all in the allowlist) and `gen_env_switch_table
  --check` rc 0 (scratch/review-env-ban.log, review-gen-env.log) - the report's claims reproduced. The scan's
  TREES are `("src", "engines")` (tools/gen_env_switch_table.py:23), so the `models/`-read switch is
  deliberately outside both - verified against serve/env_switches.py and config/env_reads_allow.txt (neither
  names SAGUARO_GLM_TP_FUSE; both tools pass anyway, as the report says). But see NIT-1: the code comment at
  the read says otherwise.
- **Merges clean**: 2f81b4f31's combined diff (`git show --cc`) is empty; 59d0d1af2's only conflict is
  REVIEW-RESULT.md's add/add, resolved by keeping both branch reviews in merge order - no merge-specific
  changes beyond the two branch tips' content.
- **Test diff purely additive**: 09d434397 is +425/-1 across three files; the single `-`/`+` pair is
  `Group::build`'s signature gaining a defaulted `fused_` parameter (glm_tp_comm_test.cpp) - no assertion
  weakened, removed or flipped; the new section (TP2/TP4 F32 + F16 bit-identity vs the test's own
  member-order refs, the two arms agreeing on the same partials, the chunk-phase stall refusal D-054 logged
  and captured, the config refusal, the no-cross-socket-peer-copy booking) exercises exactly the change.
- **The fused protocol's two-round safety, verified by reading** (the one hazard class this design could
  carry): the sums exchange is a second sync point on the same two slots, so a member's round seq+1 chunk-sum
  push must not overtake a peer's round-seq gather of it. It cannot: `reduce_chunk(seq+1)` first waits the
  peer's PARTIALS flag for seq+1 (glm_tp_comm.hpp:296-299), and a peer stamps that only in its
  `push_reduce(seq+1)` (glm_tp_comm.hpp:225), which per member is serialized after its own
  `complete_chunk(seq)` (the `pending_` guard, glm_tp_comm.hpp:205, cleared only at :365) - so the peer has
  finished reading the previous round's regions before the next push can land, in either direction. The
  self-region overwrite is covered by the same wait. Safe under the walk's single host thread
  (glm_model.cpp:907-935) and under any drive that keeps each member's verbs in phase order - which the
  Comm's own `pending_` serialization enforces.
- **Feature OFF unchanged**: `fused` defaults false (glm_tp_comm.hpp:85); `build_comms` allocates no sums
  buffers when the switch is off (glm_model.cpp:657-664, the `if (fused)` guards); the walk's fused branch is
  gated on `comm->fused()` (glm_model.cpp:911); `push_reduce` / `complete_reduce` / `all_reduce`'s bodies are
  untouched by the diff. The byte-identical OFF-vs-ON outputs above are the end-to-end confirmation.
- **The report's "upstream does not" re-verified from git history** (no outside path read): over the vendored
  pin (`git grep` at `1ce0a315a^`), the pin's backend / allreduce files carry no scatter/gather anywhere (the
  few tree-wide matches are im2col/col2im/fattn data-movement idioms in ggml-cpu / ggml-cuda, not TP
  collectives) - the plan's "as upstream does" premise is verified false, as the report states.
- **The math-blocked claim spot-verified**: the sandwich rms-norms the full reduced row between the two
  all-reduces (include/maya/kernels/glimmer_linear.hpp:158-174) and the FFN's gate/up are column-split,
  needing the full `pre` (models/glimmer/glm_place.hpp:16-18) - so a reduce-scatter at the attention-out
  boundary would leave the norm and the column-split FFN unable to proceed without further collectives. The
  plan's "where the math allows" answer is evidence-backed, and the DS4 / ik2 citations check out
  (src/ds4/ds4_kernels.cu:3746-3750 `ar_rs_kernel`'s "two rows" reason; src/ik2/ik2_main.cu:9754 `tp_push`).
- **Hygiene**: no generated file touched (serve/qfn_engine.py and engines/ absent from the diff;
  serve/env_switches.py only via the reviewed mmvq merge, `--check` rc 0); no path outside the repo in the
  diff; no secrets; no locks added (no mutex anywhere in the diff; one host thread drives the group; the new
  log line goes to stderr and the test captures it - no stdout interleaving); the diff adds no `.cu`, so the
  sum's two backends (glm_tp.cu / glm_tp_cpu.cpp / glm_tp_sum.inc) are reused as-is.

## Findings

No correctness bug, no lock/thread hazard, no OFF-path change, no weakened test, no required plan item
outstanding. By severity:

**NIT-1 - the switch's code comment is false (models/glimmer/glm_model.cpp:225-226).** The comment over
`fused_tp_switch()` says the switch is "registered in serve/env_switches.py by tools/gen_env_switch_table.py"
- it is not, and cannot be: the generator scans TREES `("src", "engines")` only
(tools/gen_env_switch_table.py:23), `models/` is outside them, and `SAGUARO_GLM_TP_FUSE` appears in neither
serve/env_switches.py nor config/env_reads_allow.txt (verified; both tools pass anyway). The report (open
question 2) states the truth - deliberately not registered, the scan's TREES would have to grow - so the code
comment contradicts the report it sits next to. One-line comment fix; no behaviour impact.

**NIT-2 - the report overstates NVLink readiness (REPORT-gl-speed-collectives.md:64-67).** "an NVLink pair
on future V100s is picked by the chooser and rides the same path (`CommKind::Nvlink` is already a kind the
Comm accepts)" - the Comm does NOT accept it: `GlmTpComm`'s constructor refuses any link kind other than
Peer / HostBounce (glm_tp_comm.hpp:149, pre-existing at the base - 712723e10's glm_tp_comm.hpp:109), and
`build_comms` passes `st.within` straight through (glm_model.cpp:687), while `exec::pick_comm` answers
`Nvlink` for an NVLink pair (runtime/exec/include/saguaro/exec/comm.hpp:137) - so on an NVLink box the Comm
would come up invalid and `build_comms` would throw. Pre-existing limitation, not this diff's; the fused
path's topology-awareness is real for the two kinds it carries (per-peer `links_`, the TP4 test books no
cross-socket peer copy). NVLink support is a constructor extension the plan scopes as future; report wording
only.

**INFO-1 - the plan's fusion clause, the manager's reading (as the tp lane's open Q1 was surfaced).** The
plan names "fuse the attention-out + FFN-in pair into one reduce where the math allows (reduce-scatter +
all-gather around a norm, as upstream does)". The coder reports that boundary math-blocked (I re-verified the
evidence above), verified upstream's pin carries no RS/AG, and delivered the plan's named technique (the
fused reduce-scatter + all-gather) in the form the math does allow - inside the all-reduce, opt-in,
greedy-identical. The plan's own qualifier ("where the math allows") carries the answer, so this is conformance
with the evidence, not a skipped item; the alternative reading - a Megatron-style sequence-parallel
restructuring, the report's open question 3 - trades collective count for a placement/walk redesign beyond
this plan's scope. Surfaced for the manager to confirm the reading, nothing owed here either way.

## Plan conformance

Every numbered item the PLAN requires, each with its commit. The plan is one paragraph; its clauses are the
rows.

| # | PLAN item (binding) | Status |
|---|---|---|
| 1 | Merge saguaro/q1-gl-speed-tp + saguaro/q1-gl-speed-mmvq first | done (2f81b4f31, 59d0d1af2; both merges verified clean - the first's combined diff empty, the second's only the REVIEW-RESULT.md add/add kept as both reviews; the lanes' own reviews green on their branches, kept at this file's foot) |
| 2 | Cut the ~104 collectives a decode step, where the math allows | answered under the plan's own qualifier: the count is real (2 all-reduces a layer x 52) and the attention-out + FFN-in fusion is math-blocked, evidence re-verified by me (the sandwich's rms_norm needs the full reduced row, glimmer_linear.hpp:158-174; the column-split FFN needs the full pre, glm_place.hpp:16-18; the pin's TP path carries no RS/AG - grep over 1ce0a315a^). Investigated and reported, not claimed (09d434397 + e8292f566); INFO-1 surfaces the reading for the manager |
| 3 | Fuse the pair into one reduce (reduce-scatter + all-gather around a norm, as upstream does) | done as the fused collective (09d434397 - GlmTpComm's reduce_chunk / complete_chunk, DS4's ar_rs shape quoted; the "as upstream does" premise verified false over the pin, so the in-tree DS4/ik2 code is the follow; the "around a norm" trunk form is the blocked clause above, INFO-1) |
| 4 | Batch small reductions | done (09d434397 - the reduce-scatter and all-gather run as one fused chunked operation, the walk's three-phase push/reduce_chunk/complete_chunk drive carrying the second exchange, glm_model.cpp:907-935) |
| 5 | Keep each within a P2P socket pair (docs/TOPOLOGY.md 2+2) | done (the merged TP2 x 2 layout keeps every collective within a pair; the fused path preserves it - the chunk-sums ride the same per-peer links, glm_tp_comm.hpp:392-411 - and glm_tp_comm_test's TP4 section books no cross-socket peer copy, re-run green by me; docs/TOPOLOGY.md is absent from the worktree and its history, the 2+2 facts are glm_place_test's mangonel fixture, as the report discloses) |
| 6 | Follow QFN's / DS4's existing pair-collective code (quote it); N-way, topology-aware (future NVLink V100s) | done (09d434397 - DS4's ar_rs_kernel and ik2's tp_push/tp_reduce quoted in glm_tp_comm.hpp, citations verified at src/ds4/ds4_kernels.cu:3746-3750 and src/ik2/ik2_main.cu:9754-9776; N-way, any group 2..8 via kGlmTpMax; per-peer link kinds make it topology-aware for the Peer / HostBounce kinds it carries - NIT-2 records the NVLink caveat, a pre-existing constructor limit) |
| 7 | Greedy identical to today's path (switch to compare) | done (09d434397 - SAGUARO_GLM_TP_FUSE=1 selects the fused path, unset keeps today's; the bits are glm_tp_sum's one body in member order either way; proven by me: model + layout output byte-identical OFF vs ON, diffed empty, and the comm test runs the same partials through both arms bitwise) |
| 8 | CPU build + unit tests (a fake 2-rank collective) | done (09d434397 - the fake device layer's Group harness gains the sums exchange + run_all_fused; glm_tp_comm_test 780 checks, re-run green by me; the fused TP2/TP4 F32 + F16 bit-identity, the two arms agreeing, the stall refusal, the config refusal) |
| 9 | Card A/B owed - write what it must show | done (e8292f566 - REPORT's "The card A/B": fused vs unfused under TP4 and TP2 x 2 on mangonel's 4 x T4 under G3 with pass bars, the on-card parity run, the fused path under streams; none run here - the manager's, listed below) |
| 10 | Commit per part; REPORT-gl-speed-collectives.md | done (09d434397 the code, e8292f566 the report; the two prerequisite merges carried first per the plan) |

Nothing is outstanding and nothing was left for the coder to do later. The push step (the manager's) is
satisfied by the commits on the local branch.

Rules checked: none touched - plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are both absent from
this worktree (verified); the diff touches no SPEC rule's behaviour.

## GPU / card work left to the manager (listed, none run here)

- The report's card A/B items 1-4: fused vs unfused under TP4 (decode tok/s at 1/2/4 rows + per-step
  collective time, greedy-identical + a win-or-wash bar) and under TP2 x 2 (the served layout; wash-or-small-
  loss expected, the switch's default stays), the on-card parity run (model / layout / kv_tier with the switch
  on at the family's 1e-5 bar), and the fused path's ordering under per-card streams after technique 1 / P9.
- The CUDA-build test binaries on real cards (glimmer_model_test and glm_tp_comm_test are registered by the
  CUDA build; the build here is compile-only, no card binary was run, no engine started, no nvidia-smi).

## Run-rule disclosure

Review only: REVIEW-RESULT.md the only file written and committed (named-path add -f past the shared exclude,
the house pattern); no code edited, nothing else committed; no BLOCKED.md (nothing blocked, no FIX-FIRST
ground); no sub-agents; relative paths for every command (the HIP check's two toolchain arguments and the
CUDA compiler are the brief's own, used exactly as given); scratch/ for every log; the test modules run one
at a time - the plan-named glm_tp_comm_test plus glimmer_model_test and glimmer_layout_test (the modules
carrying the greedy-identity clause the plan names, OFF vs ON); no GPU work (builds compile GPU code only);
no cd, no git stash, no pkill -f / pgrep -f; no Co-Authored-By / Claude-Session / Assisted-by lines; nothing
pushed (the manager pushes). tools/review_lint.py REVIEW-RESULT.md: OK.

---

# The two prerequisite lanes' reviews, kept below in merge order (unchanged; each was written by its own
# lane review against its own PLAN/REPORT)

This worktree merged two reviewed lanes (saguaro/q1-gl-speed-mmvq, saguaro/q1-gl-speed-tp); both branch
reviews are kept here, in merge order.

# REVIEW - gl-speed-mmvq: Glimmer decode GEMVs on the native MMVQ/IL family

Reviewed `git diff c3c2b0799..HEAD` (commits d9cf89ab7, 8d10417de, a703a84ef) against
PLAN-gl-speed-mmvq.md and REPORT-gl-speed-mmvq.md. Read-only review; this file is the only thing written.

The route is real and faithfully ported: the decision is a pure header (`include/maya/kernels/glm_mmvq.hpp`)
the backend and the CPU test share; the IL kernels (`src/kernels/cuda/native_mmvq.cu:1143-1908`) are a faithful
transcription of QFN's family (verified cell-by-cell against `engines/qfn/include/strata/kernels/mmvq_il_table.hpp`
and QFN's IL section / `q8_1_il.cuh`); the wiring (`src/kernels/cuda/glimmer_linear.cu:385-408`) passes the right
shapes and keeps the old kernel as the fallback. No correctness bug found; no plan item outstanding. The nits
below are non-blocking.

## Verification I ran myself (this box, CPU + build only; no GPU work)

- **CUDA sm_75 build** (`scratch/build-sm75`, Release, `-DMAYA_NATIVE_EXPERTS=OFF`, nvcc 13.1): `maya_kernels`
  links; `glm_mmvq_route_test` and `glm_mmvq_device_test` both compile and link. Re-ran the build (EXIT=0); the
  objects carry the new symbols (`native_mmvq_il_kernel<IlQ3K,...>`, `native_q8_1_interleave_kernel`,
  `mmvq_switch` / `device_cc` / `il_scratch` / `routed_stream`, `kIlRows_61/75`), so the build is current.
- **HIP syntax check** (`tools/hip_syntax_check.py --rocm .../rocm-7.1-syntax --ggml .../llama.cpp-3cf03257
  --arch gfx1201 -j 16`): EXIT=0 - `src/ 110 of 110, engines/qfn 82 of 82`, clean. The IL section's HIP stubs
  (`native_mmvq.cu:1911-1921`) and the route compile under ROCm.
- **CPU ctest** (`ctest -L glimmer` in `scratch/build-cpu`): 32/32 passed, incl. `glm_mmvq_route_test`
  (ran it directly: 526 checks, 0 failed). `glm_mmvq_device_test` is correctly absent from the CPU build and
  from the `glimmer` label (it is `glimmer-device`, built not run).
- **check_non_linux**: EXIT=0 (642 entry points defined in every backend). The skipped TUs (native_expert.cpp,
  generate.cpp, ...) are the Mac-SDK / llama.cpp-dependent ones this box lacks; none is a file this lane touched.
- **check_env_ban**: EXIT=0 - 3128 reads, all allowlisted; the new `SAGUARO_GLM_MMVQ` read is registered.
- **gen_env_switch_table / gen_kernel_registry / gen_region_map / gen_settings_doc / gen_tuning_table** `--check`:
  all EXIT=0 (so `serve/env_switches.py` matches the scan - it is a generated file and was changed correctly).
- **check_win_macros**: the tool is NOT in HEAD (added by 74747b48c, not an ancestor - confirmed). I retrieved the
  latest history version (620a668f7) and ran it: 224 offenders tree-wide, **none in any file this lane touched**
  (all pre-existing in `src/ik2/*`, `src/metal/*`, `src/kernels/sampler_parity.cpp`, `models/nemochonk/tests/*`,
  etc.). The report ran the older 74747b48c version (173 offenders) to the same conclusion. The tool's absence
  from HEAD is a pre-existing tree state, not this lane's defect.

GPU tests left to the manager (listed, not run here): `glm_mmvq_device_test` (label `glimmer-device`, returns 77
with no card) on a T4 and a P40; and the card A/B the report's section 6 specifies (decode tok/s at 1 and 2 chats
on 4x T4 / one 9070 XT / a free P40, KL vs the old kernel).

## Findings

### Blocking (FIX-FIRST)

None. Every plan item is done and committed; no test was weakened or flipped; no required step was skipped.

### Nits / observations (non-blocking)

1. **The OFF path issues one extra `cudaGetDevice()` per `gemv_q` (CUDA builds).** `src/kernels/cuda/glimmer_linear.cu:388`
   evaluates `device_cc()` (which calls `cudaGetDevice`, `:302-318`) as an argument to `route()` *before*
   `route()` short-circuits on the switch (`glm_mmvq.hpp:154`). With `SAGUARO_GLM_MMVQ=0` the result is still
   byte-identical - `route()` returns `kOldKernel` and the per-row kernel runs unchanged - but the call is not
   strictly the base's instruction sequence. Trivial (a cheap host-side query, no output change); guarding on
   `mmvq_switch()` before evaluating `device_cc()` would remove it. Noted against the brief's "feature OFF =
   byte-identical path" check; it does not change any result.

2. **The `gemv_q` routing glue is not exercised end-to-end by a test that runs here.** `glm_mmvq_route_test`
   pins the pure decision (`route`/`rows_for`/`mmvq_type_covered`); `glm_mmvq_device_test` pins the kernels
   bitwise on a card. The branch in `glimmer_linear.cu:385-408` (switch read, cc read, scratch alloc, interleave
   + `native_mmvq_il`, the null-stream `routed_stream`/`sync` handling) is thin glue over those two tested halves,
   and the plan scopes end-to-end device quality to the manager's card A/B - so this is within plan scope, not a
   gap to fix here. Flagged so the manager knows the glue's first live exercise is the A/B.

3. **`il_scratch()` (`glimmer_linear.cu:327-345`) uses unlocked per-device statics and leaks the old buffer on
   growth.** The leak is deliberate and documented (freeing a buffer a still-in-flight kernel may read is unsafe;
   the decode walk device-syncs each entry, and the sizes settle after a couple of growths). The unlocked
   `buf[dev]`/`have[dev]` statics match the tree's existing `device_cc` / QFN `il_cc` pattern and assume a
   serialized decode path per device. No action owed; noted for the record.

4. **On HIP (gfx1201) the route lands on `native_mmvq`'s HIP kernels, which this lane's device test does not
   validate for Glimmer.** `device_cc()` returns 0 under `__HIPCC__` (`glimmer_linear.cu:304`), so `rows_for`
   reads 0 and the route answers `kMmvq` (`native_mmvq.cu:1911-1921` stubs: `native_mmvq_il` declines to
   `native_mmvq`). `native_mmvq`'s HIP path is the established QFN family (the same call QFN's HIP build runs),
   but `glm_mmvq_device_test` on a HIP card only exercises the decline (every cell declines, so it compares
   `native_mmvq` against itself). The 9070 XT's routed-decode quality is therefore measured by the manager's card
   A/B (KL vs the old kernel), exactly as the report's section 6 states - within plan scope, flagged so the A/B is
   read as the HIP path's verification.

None of these blocks the merge. (1) is a one-line cleanup if the manager wants the OFF path literal; (2)-(4) are
records of what is verified where, consistent with the plan deferring card work to the manager.

## Plan conformance

| # | PLAN item (binding) | Status |
|---|---|---|
| 1 | Route decode GEMVs (1-4 rows; list which types fall back) through native_mmvq/IL | done (d9cf89ab7) - `glm_mmvq.hpp:62` window `kRouteMaxRows=4`; `:67-74` covered types {2,6,8,11,12,13,14,20,23,42}; fallbacks listed in report sec.3 (F32/F16, rows outside 1-4, non-int-fittable, non-block-aligned, switch off, unaccepted) |
| 1 | Per-arch row tables: sm_75, sm_61, gfx1201 | done (d9cf89ab7) - `glm_mmvq.hpp:87-116` `kIlRows_75` / `kIlRows_61` + `kIl1Rows_61` (transcribed verbatim from QFN, verified); gfx1201 has no IL row (IL kernels are CUDA-only) so it reads 0 -> `kMmvq`, the report's stated gfx1201 answer |
| 1 | Keep old kernel as fallback; one switch `SAGUARO_GLM_MMVQ=0`, registered in the env table | done (d9cf89ab7) - `glimmer_linear.cu:291-298` switch, `:389` fallback; registered `serve/env_switches.py:677` + `config/env_reads_allow.txt:2127` (gen_env_switch_table --check EXIT=0) |
| 2 | Parity: device vs CPU per the family's rule - a fake/CPU-backend test + a card test labelled glimmer-device, built not run | done (8d10417de) - `glm_mmvq_route_test.cpp` (CPU, `glimmer` label, 526 checks pass); `glm_mmvq_device_test.cpp` (label `glimmer-device`, `SKIP_RETURN_CODE 77`, `models/glimmer/CMakeLists.txt:219-226`, built not run) |
| 2 | State the expected bit relationship (exact or documented ulp bar) | done (8d10417de / a703a84ef) - report sec.4: IL is bitwise `native_mmvq` (exact); `native_mmvq` vs the CPU double-accumulating core is the q8_1 format's bar (0.1 rel q8_1 path, 1e-5 f32 goldens, 4.5e-2 real slice), not bitwise - stated in `glm_mmvq_device_test.cpp:9-20` and the report |
| 3 | CUDA sm_75 build + HIP syntax check + CPU ctest glimmer + check_non_linux/env_ban/gen_*/check_win_macros | done (a703a84ef) - all re-run by me this box, all green (see Verification above); check_win_macros run from history (not in HEAD), lane's files clean |
| 3 | REPORT with what the card A/B should measure (decode tok/s 1 and 2 chats, 4x T4 and one 9070 XT; KL vs old kernel) | done (a703a84ef) - report sec.6: arms `SAGUARO_GLM_MMVQ=0` vs unset; decode tok/s at 1 and 2 chats on 4x T4 (sm_75), one 9070 XT (gfx1201), a free P40 (sm_61); KL vs the old kernel as the quality gate; `glm_mmvq_device_test` on T4/P40 |

No item is outstanding and none was left for the coder to do later. The push step (the manager's) is satisfied by
the three commits on the local branch.

Rules checked: none touched - `plans/arch-next/SPEC-saguaro.md` is not in this tree and the plan cites no SPEC
rule; the family's bitwise-IL / q8_1-tolerance rules (`docs/MMVQ_IL_TABLE.md`, which the report is held to) were
checked against the code and the report, and the findings above are where they land.

---

# REVIEW-RESULT - gl-speed-tp (the 4 x T4 collectives: TP2 per P2P pair x 2 stages)

VERDICT: MERGE-WITH-NITS

Reviewed `git diff c3c2b0799..HEAD` (3 commits: 2956cbb44 the hand-off, 0e9c99521 the plan's fake-card rows,
03abb0457 the report) against PLAN-gl-speed-tp.md and REPORT-gl-speed-tp.md. Six files: REPORT + five under
models/glimmer (glm_model.cpp +68, kernels/glm_handoff.hpp new +155, kernels/glm_tp_comm.hpp's note, the two
test files +172/+73). No correctness bug found; the feature-OFF paths are byte-identical by construction; every
check the report names re-run green by me first-hand, CPU only. Two nits (both cosmetic) and four info items
below; the plan's conformance table is under it.

## What I re-ran myself (CPU only, one at a time, at HEAD 03abb0457)

- **glm_tp_comm_test** (the module the plan names): 537 checks OK, rc 0 - matches the report
  (scratch/review-test-comm.log).
- **glimmer_layout_test** (the module carrying the plan's bar + layout-key rows): 150 checks, 0 failed, rc 0;
  "wide: tp2 x 2 vs tp4 worst rel 3.09e-07 (bar 1e-05)" - matches the report exactly
  (scratch/review-test-layout.log).
- **HIP syntax check**, the brief's exact command (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, "src/ 110 of 110, engines/qfn 82 of 82 HIP compiles clean for gfx1201" (scratch/review-hip-check.log).
- **CUDA sm_75 compile build**, fresh dir (scratch/review-cu-build): configure rc 0
  (scratch/review-cu-configure.log); the 12 glimmer-scope targets (glimmer_model, glimmer_tp, glimmer_kernels,
  glimmer_head, glimmer_dflash2, glimmer_cpu_slice, glimmer_vision + the five test binaries) 60/60, rc 0
  (scratch/review-cu-build.log). nvcc V13.1.115, -DCMAKE_CUDA_ARCHITECTURES=75 -> the ninja command DB carries
  `--generate-code=arch=compute_75,code=[compute_75,sm_75]` (verified, as the report claims). Compile-only: no
  device touched, no binary run. The warnings in the log are all pre-existing and all in src/ files outside the
  diff (weights.cpp format, exl3.cu unused WmmaSmem, glm_fast.cu, glm_ffn.cu dsigmoid); zero name a file of
  the diff. The report's target list is right - `glimmer_linear` is an INTERFACE lib (CMakeLists.txt:44) and
  not a buildable target (the report's first configure attempt's failure the coder disclosed).
- **CPU build + saguaro-model link**: up to date at HEAD (`cmake --build scratch/build-gltp --target
  saguaro-model` -> "ninja: no work to do"); the test binaries likewise up to date at HEAD.
- **Test diffs purely additive**: glm_tp_comm_test.cpp +172/-0, glm_layout_test.cpp +73/-0 - no assertion
  weakened or removed; the tallies are consistent (comm 478+59=537; layout 143+7=150, both re-run green).
- **Scope of the diff**: serve/qfn_engine.py, engines/ and src/ untouched (the generated file's rule is not
  engaged); no path outside the repo in the diff (the only "/tmp" string is the report's own disclosure text);
  no secrets.
- **Feature OFF unchanged**: B_HAND sizes only when d.handoff (glm_model.cpp:144, set at :618 from
  stages.size() > 1); the walk's hand-off branch runs only when si + 1 < stages.size() (glm_model.cpp:1006);
  build_handoffs() builds nothing on a one-stage placement (glm_model.cpp:669-687); the ScratchView carve
  fires on one card only (glm_model.cpp:1093-1095), where B_HAND is 0 B; the Buf enum addition is internal
  (the enum is the only index; carve_bytes adds align_up(0) = 0 with the hand-off off). The one-card / TP4 /
  layer-split-off paths take byte-identical code.

## Findings

No correctness bugs, no lock or thread hazard (GlmHandoff carries no lock and the walk drives it from the one
host thread; no nested acquire anywhere in the diff), no stdout interleaving (the diff adds no print outside
the tests), no generated-file or engines/ touch, no weakened test. By severity:

**NIT-1 - per_slot_bytes no longer matches what grow() sizes (glm_spec.hpp:148-171, :460).** The comment
(:149-150) claims "exactly the buffers glm_model.cpp's Impl::grow() sizes per slot", but B_HAND (2 x E floats
per slot, multi-stage placements only - glm_model.cpp:116, :144) is not in the estimate, so
describe_placed's descriptive `work_bytes` (glm_spec.hpp:460) undercounts a multi-stage placement's workspace
by 2 x E x 4 B per slot. No correctness impact: the placed spec.scratch is overridden with the exact
carve_bytes over the placed Dims - B_HAND included (glm_model.cpp:765-776) - and the ScratchView carve path
is one-card-only (glm_model.cpp:1093-1095), where the hand-off buffer is 0 B. Worth a comment fix or the
2 x E added to the estimate; not blocking.

**NIT-2 - the report's warning tally undercounts (REPORT-gl-speed-tp.md:141-143).** "The two warnings in the
log are pre-existing" - my fresh CUDA build shows pre-existing warnings in four src/ files (weights.cpp,
exl3.cu, glm_fast.cu, glm_ffn.cu), not two sites. All outside the diff; the substantive claim (no warning
names a file of the diff) holds. Report wording only.

**INFO-1 - the hand-off kind is picked for one pair but applied per pair (glm_place.hpp:388-392 vs
glm_model.cpp:669-687).** row_plan sets st.handoff from (devs.back(), next-stage devs.front()) via
handoff_comm, while build_handoffs() builds from members.front() to every next-stage member. GlmHandoff's
per-pair fallback keeps every topology correct (glm_handoff.hpp:64-71: a Peer kind without P2P rides the
bounce; None / Nvlink take the device layer's pick). On mangonel's 2+2 both members of a stage sit on one
socket, so all hand-off pairs are uniform (the bounce). A hypothetical topology where front() has P2P and
back() does not would request the bounce for pairs where a peer copy would work - a performance nuance, never a
correctness one. No action; noted so the manager knows the shape.

**INFO-2 - the source's sync_dev removal rests on null-stream ordering (glm_model.cpp:1006-1035, was the
old :970-981).** Verified sound for the tree as it stands: the family's kernels launch on the stream passed
in (the walk passes nullptr; the glm_ffn.cu:30 shape), gm::d2d is a blocking cudaMemcpy (glm_mem.cu:42-44),
the CPU backend is plain synchronous copies (glm_mem_cpu.cpp:31-33, :50-53), and the group's all_reduce
completes with a stream sync before the stage's last kernels run. The coder disclosed exactly this (report
open Q3, card item 5): with per-card streams (technique 1 / P9's wiring) the push orders on the source's
stream and complete becomes the event wait - both headers name that as the engine's job. Correct today; the
card run is where streams show it.

**INFO-3 - a refused push mid-bounce leaves issued copies on the stream (glm_handoff.hpp:96-115).** push()
returns false with pending_ unset after some chunks may have been issued; the walk throws
(glm_model.cpp:1022-1024) and the destructor unpins the ring. Error path only (a copy refusal), and the same
shape exec's HostBounceComm::move carries (comm_impl.hpp:250-265). No action.

**INFO-4 - where the plan's bar clause lands.** The plan reads "fake-card tests (glm_tp_comm_test runs on
fake cards): TP2x2 logits = TP4 logits within the documented bar". The model-level logits comparison lives in
glimmer_layout_test (fake cards via maya_gpu_fake - the direct TP2 x 2-vs-TP4 wide-pack comparison at
glm_layout_test.cpp:346-360, 3.09e-07 against the 1e-5 bar, re-run green by me), while the plan-named
glm_tp_comm_test - a Comm-level test with no model - carries the hand-off's unit section and the two
layouts' per-step booking (glm_tp_comm_test.cpp:452-615, 537 checks, re-run green by me). A comm test cannot
express a logits comparison; both modules are fake-card and the report discloses the placement. Noted for the
manager, not a gap.

## Plan conformance

The plan is one paragraph; its clauses are the rows. Every row done, each with its commit.

| plan clause | state |
|---|---|
| Make the 4-card layout TP2 within each pair x 2 pipeline stages, so a token crosses the socket once | done (2956cbb44 - GlmHandoff + the walk's fused one-transfer-per-destination hand-off; the tp_stages row was in the tree - mangonel-tp2x2 the default row, glm_place.hpp:240, and exec::choose's socket-pairs answer; under TP2 x 2 the hand-off is the layout's only cross-socket traffic - the collectives stay inside the pairs, booked in glm_tp_comm_test) |
| Keep TP4 selectable (layout key in the plan) | done (0e9c99521 - the config's "layout" key: serve/model_host.py:59-60 -> --layout -> ModelConfig.layout -> place_config, glm_spec.hpp:377-408; the mangonel-tp4 row (glm_place.hpp:242) places one stage of four whose all-reduce crosses the sockets; booked in glimmer_layout_test's place_config section on mangonel's 2+2 facts, re-run green by me) |
| Async pushes for the stage hand-off | done (2956cbb44 - GlmHandoff's push/complete phases, glm_handoff.hpp:92-127; the walk pushes every destination's transfer then completes every one, glm_model.cpp:1020-1034, one host thread driving; the overlap the real per-card streams give is disclosed as awaiting technique 1 / P9's wiring - report open Q3, card item 5) |
| Fuse each layer's partial sums into one transfer | done (2956cbb44 - the stage's whole payload (the residual and the normed input carrying the accumulated sums) staged contiguous on the source and pushed in ONE transfer per destination, where it was two, glm_model.cpp:1017-1033; 0e9c99521 - each layer's TP2 x 2 collectives booked as one within-pair transfer per member per sum point, 2 a layer; the plan's own reference ranks the all-reduce protocol's small-message shape (technique 7 (iii)) "only if (i)+(ii) measure short on the box", ref/UPSTREAM-glimmer.md:382-384 - that protocol reading stays the manager's call after the A/B, surfaced as the report's open Q1) |
| Do not touch glimmer_linear's GEMV kernels (gl-speed-mmvq does) | done (the diff is six files - the REPORT + five under models/glimmer (glm_model.cpp, glm_handoff.hpp new, glm_tp_comm.hpp's note, the two test files); no glimmer_linear source touched) |
| Fake-card tests: TP2 x 2 logits = TP4 logits within the documented bar | done (0e9c99521 - glimmer_layout_test compares the two 4-card layouts directly on the wide pack: worst rel 3.09e-07 against the family's 1e-5 bar, re-run by me green; the plan-named glm_tp_comm_test carries the hand-off's unit + the layouts' booking, 537 checks, re-run by me green - see INFO-4 for the clause's landing) |
| The plan books both layouts right | done (0e9c99521 - the two layouts' per-step transfer shapes on mangonel's 2+2 facts booked in glm_tp_comm_test (TP4: 4 within-pair peer copies + 64 bounce legs a sum, no peer copy crossing a socket; TP2 x 2: 2 peer copies a collective, no bounce; the hand-off: one fused transfer per destination, peer and bounce) + the layout-key placements booked in glimmer_layout_test; glm_place_test's 48 checks unchanged by the diff) |
| Checks as usual | done (HIP syntax check rc 0 - re-run by me with the brief's exact command; CUDA sm_75 compile build 60/60 rc 0 - re-run by me in a fresh dir, flags verified; CPU build + saguaro-model link up to date at HEAD; the named tests + the two regression modules (glimmer_model_test 114/0, glimmer_kv_tier_test 174/0) green per the report's logs, the changed walk exercised on fake cards by the layout test's read/decode/two-row steps) |
| REPORT with the card A/B to run | done (REPORT-gl-speed-tp.md committed at 03abb0457; the card A/B's five items listed for the manager, none run here) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md - and ref/SPEC-saguaro.md - absent from this
worktree, verified; the diff touches no SPEC rule's behaviour).

## GPU / card work left to the manager (listed, none run here)

The report's card A/B items 1-5: (1) mangonel TP4-vs-TP2 x 2 under G3 (tools/maya_bench.py --compare under
tools/gate/run.py --gate G3, the g3_tp4_q4k / g3_tp2x2_q4k rows); (2) the on-card parity run of
glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on real cards; (3) glm_tp.cu's group sum
against the CPU twin's bits + the ik2 timing; (4) the hand-off's bounce-vs-peer timing on the box; (5) the
hand-off under per-card streams after technique 1 / P9. The CUDA build here is compile-only - no card binary
was run, no engine started, no nvidia-smi.

## Run-rule disclosure

Review only: REVIEW-RESULT.md the only file written and committed (named-path add past the shared exclude);
no code edited, nothing else committed; no BLOCKED.md (nothing blocked, no FIX-FIRST ground); no sub-agents;
relative paths for every command (the HIP check's two toolchain arguments are the brief's own, used exactly
as given); scratch/ for every log and the fresh CUDA build dir; the test modules run one at a time - the
plan-named glm_tp_comm_test plus glimmer_layout_test, the module carrying the plan's bar + layout-key rows;
no GPU work (the builds compile GPU code only, no device touched); no cd, no git stash, no pkill -f /
pgrep -f; no Co-Authored-By / Claude-Session / Assisted-by lines; nothing pushed (the manager pushes).
tools/review_lint.py REVIEW-RESULT.md: OK.