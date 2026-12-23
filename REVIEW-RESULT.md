# REVIEW-RESULT

VERDICT: FIX-FIRST

# REVIEW - gl-speed-graphs, the re-review after the fix round (supersedes cb173d7bd's)

Reviewed `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (HEAD be55af532) against
PLAN-gl-speed-graphs.md, REPORT-gl-speed-graphs.md and FIX-REPORT.md. This is the re-review of the round the
prior review (cb173d7bd, FIX-FIRST) sent back: the five fix commits (d6f460198 F1, 3fbabc69b N2, cd1939746 N3,
4058cacf1 N4, ce5f3fd1b N1) and the FIX-REPORT (be55af532) are inside the range. Read-only review; this file
and BLOCKED.md are the only things written.

**The verdict's ground is one clause, and it is a manager action, not a coder defect.** Every finding of the
prior review is verified fixed below; the code is otherwise in mergeable shape. The single surviving FIX-FIRST
ground is the plan's "with the host syncs removed from the step (device-side picks; the step's host reads move
off the critical path)" clause - not done, by the coder's own words (FIX-REPORT.md:133-170, "NOT DONE
(surfaced, not deferred)"; REPORT-gl-speed-graphs.md:14, :236-246), and not fixable by the coder without a
manager re-scope decision or card access - so it is FIX-FIRST per the brief's binding conformance rule, and
BLOCKED.md names it for the manager at once.

## The prior review's findings: all verified fixed

**F1 - the TP-to-next-stage hand-off's push never issued on the graph route (the correctness FIX-FIRST): FIXED
(d6f460198), verified.**

- The fix: `seg_protocol` / `plan_protocols` (models/glimmer/glm_graphs.hpp:148-182) - the boundary carried
  as `kProtoHandoff` after `kSegStage` AND after a TP stage's LAST `kSegTpSandwich`
  (`seg.layer + 1 == stage_layers && seg.stage + 1 < n_stages`, glm_graphs.hpp:163-166); the replay loop's
  hand-rolled dispatch is now that same function (glm_model.cpp:1554-1559), so the runner and the test take
  one decision. Verified against the walk's boundary block (glm_model.cpp:1124-1153): the per-layer protocol
  order matches (attn -> all_reduce B_Y, ffn -> all_reduce B_DOWN, sandwich last - the walk's :1096-1122),
  the boundary fires after the source stage's last sandwich - the segment whose `seg_handoff_out` stages the
  payload (glm_model.cpp:1325-1330) - and `handoff_phase(seg.stage)` pushes from the source's front member
  (:1398-1415) while the destination's first segment splits B_HAND into B_X/B_CUR (`seg_handoff_in`,
  :1331-1336). The ordering is the verified one: the staging copy is on the member's blocking stream
  (glm_mem.cu's `stream_create`, not NonBlocking), the push is on the legacy stream - the legacy stream's
  implicit sync orders the push after the staging - and the destination's split is ordered after the legacy
  work; F1 only adds the trigger, the protocol's ordering is unchanged from the `kSegStage` path the prior
  review verified good.
- The pin: `test_protocols` (models/glimmer/tests/glm_graphs_test.cpp:243-322) pins `plan_protocols` over
  every plan family - the whole step (none), tp-1 x 2 (the boundary after stage 0's segment), a single TP
  stage (the two all-reduces a layer, none on the sandwich), **TP2 x 2** (the boundary rides segment 8, and
  the test pins that segment is `kSegTpSandwich` / stage 0 / layer 2 - so `handoff_phase(seg.stage)` pushes
  from the right stage), the mixed placement (the tp-1 source's boundary fires, the TP last stage's carries
  none). 153 checks, 0 failed - re-run first-hand here. The TP2 x 2 expectation is exactly F1's shape: before
  the fix, segment 8 carried no protocol and the payload was staged and consumed but never pushed.
- The residual gap, disclosed as the review's N5 asks (FIX-REPORT.md:82-87): the runner's loop *structure*
  that calls the pinned decision is card-only (the CPU backend refuses the route - `graph_mode`'s first line,
  glm_graphs.hpp:85), so the decision is pinned on CPU and the wiring is verified by compile + the card A/B's
  parity arm. This is the best CPU-visible pin the family has, and the gap is named - accepted, not a finding.

**N2 - the head segment ran twice per step: FIXED (3fbabc69b), verified.** The replay loop skips `kSegHead`
(glm_model.cpp:1536-1538); the tail launches it once after the drafter's taps have landed
(glm_model.cpp:1564-1577) - the walk's order (walk, feed_drafter, head; do_decode:1645-1647). The
whole-step plan is unaffected: its head is inside the one graph (run_segment's kSegWhole case,
glm_model.cpp:1352) and the tail's else branch (:1578-1581) does not launch a head. The head's members (all
of the last stage's) match the walk's `head_into` loop (glm_model.cpp:1184-1186). `seg_protocol` answers
`kProtoNone` for `kSegHead`, consistent with the skip.

**N3 - the hand-off staged on every TP member while only the front's is pushed: FIXED (cd1939746), verified.**
`seg_handoff_out` in `kSegTpSandwich` is guarded to `mi == st.members.front()` (glm_model.cpp:1381-1387),
matching the walk, which stages from `members.front()` alone (:1132); the guard's condition
(`seg.layer + 1 == st.layer_end - st.layer_begin && seg.stage + 1 < n_stages`) is exactly `seg_protocol`'s
`kProtoHandoff` condition, so the staging and the push fire on the same segment, and `handoff_phase`'s push
source (:1399) is the same front member's B_HAND.

**N4 - ~Impl's drain ran unconditionally: FIXED (4058cacf1), verified.** The route's teardown (per-member
`sync_dev` + the exec-destroy walk) is guarded on `graph_route != gg::kGraphsOff` (glm_model.cpp:326-336),
so the OFF path reduces to the pre-route code (drafter / df2 / members / uploads) - the byte-identical bar is
literal again; the ON path keeps QFN's order (drain, destroy the execs, then the members' streams via
`members.clear` - Member's dtor destroys the stream, glm_model.cpp:361-366).

**N1 - the header claimed a switch registration that does not exist: FIXED (ce5f3fd1b), verified.** The
comment now states the truth the REPORT discloses (glm_graphs.hpp:34-38): the read sits in glm_model.cpp
under `models/`, outside both env tools' scan trees - re-verified first-hand (tools/gen_env_switch_table.py:23
`TREES = ("src", "engines")`; tools/check_env_ban.py:85 uses the same TREES) - and both tools re-run rc 0
with the read present (below). The same profile as the nemochonk model's direct env reads, as the comment
says.

**N5 - the runner's protocol wiring had no CPU-pinnable test: addressed by F1's shape-level pin** (above);
the residual card-only gap is named in FIX-REPORT.md:82-87, as the prior review's "at minimum the report's
conformance table should name that gap" asked.

## The surviving FIX-FIRST ground (a manager action - see BLOCKED.md)

**The plan's "with the host syncs removed from the step (device-side picks; the step's host reads move off
the critical path)" (PLAN-gl-speed-graphs.md:4) is not done.** What IS done, and verified here: the ~1,190
per-launch syncs a step are gone for captured segments - every entry's null-stream device sync is a no-op on
a passed stream (src/kernels/cuda/glimmer_linear.cu:66-72, models/glimmer/kernels/glm_attn.cu:52-57,
models/glimmer/kernels/head.cu:46-50) and no segment body issues a synchronous cudaMemcpy (re-grepped over
the three kernel files the segment bodies call: zero hits). What the clause names and the route does not
carry:

- **Device-side picks.** The split count stays a host policy baked into the cache key (REPORT Open Q1,
  REPORT-gl-speed-graphs.md:236-240). The coder's byte-identity argument holds on inspection: the split count
  IS the reduction order - "the order is the contract" (include/maya/kernels/glimmer_splitk.hpp:7, the policy
  at :36-41) - the walk arm computes it on the host from host-resident descriptors with no device sync
  anywhere (stage_step, glm_model.cpp:1251-1286, the comment at :1255), so a device-side pick either changes
  the bits (breaking the plan's own byte-identical bar and the A/B's parity arm) or reproduces the host
  policy exactly (removing no sync - the host pick is already free). A genuine device-side pick (one that
  depends on device state) is a kernel redesign the current step has no target for.
- **The step's host reads off the critical path.** The drafter's feed and the TP comm's host phase still sync
  per step at the segment boundaries (run_graph_step's tail + the all-reduce / hand-off protocols; REPORT Open
  Q3, REPORT-gl-speed-graphs.md:244-246). Moving them off needs QFN's event / doorbell shape - a protocol
  redesign touching the merged tp lane's reviewed GlmTpComm / GlmHandoff code - and the plan's own "follow
  QFN's own design" clause keeps host phases between graphs (session.cpp:598-702's pre/post split, quoted at
  session.cpp:636: the host runs the CPU pool between the two graphs). The plan is internally in tension here,
  and resolving which reading wins is a scope decision.
- **Neither form is verifiable without a card.** The runner is card-only (the CPU backend refuses the route,
  glm_graphs.hpp:85), and this run - the coder's and this review's - is forbidden GPU work (the cards serve
  other work). Attempting either redesign here would risk the byte-identity bar F1's fix exists to restore,
  with no card to check it on.

The coder surfaced this rather than deferring it silently (FIX-REPORT.md:133-170, with the unblock paths
named), and the prior review already routed it to the manager ("the manager may re-scope, but as written the
clause is not done"). Per the brief's binding rule a deferred required item is FIX-FIRST whatever the reason,
and per this run's instruction a FIX-FIRST ground the coder cannot fix - a manager action / scope decision -
is ALSO written to BLOCKED.md. The manager's options, unchanged from FIX-REPORT.md:165-170: (a) re-scope the
clause - accept the REPORT's follow-up framing (the per-launch syncs ARE gone; the two fuller forms are
follow-ups Q1/Q3), closing the conformance gap with no code; (b) fund card access and send the redesign back
to be implemented and validated against the byte-identical bar; (c) merge with the clause recorded open -
that last one is the manager's call, not this review's to make (the brief forbids a merge verdict on a
deferred required item).

## Plan conformance

The plan is one paragraph; every clause it requires, each done (commit) or missing:

| plan clause | status |
|---|---|
| Base saguaro/q1-int-14u (712723e10); merge saguaro/q1-gl-speed-mmvq + saguaro/q1-gl-speed-tp first | done (8861bc717, a30ae2e9a - lane content preserved: every lane file byte-identical since the merge, spot-checked here (`git diff a30ae2e9a HEAD` over the mmvq/tp lane files: empty), the prior review verified both merges in detail; the only non-models/ deltas in the range are the mmvq lane's reviewed SAGUARO_GLM_MMVQ registration) |
| Capture the whole decode step as one graph per (batch rows, stage) shape and replay it | done (72742809f + d6f460198: glm_graphs.hpp's segment_plan + GraphKey, glm_model.cpp's capture_segments/run_graph_step - one graph per (member, segment, shape key); single-stage tp-1 = ONE graph (kSegWhole); the key = rows + workspace generation + the segment's split counts + the logits window, compared exactly, never hashed - glm_graphs.hpp:190-203, pinned by glm_graphs_test) |
| The host syncs removed from the step (device-side picks; the step's host reads move off the critical path) | missing (deferred) - the per-launch syncs ARE gone for captured segments (verified first-hand: the entries' device sync is a no-op on a passed stream, glimmer_linear.cu:66-72 / glm_attn.cu:52-57 / head.cu:46-50, and no synchronous cudaMemcpy in any segment body), but the clause's two named forms are not done - device-side picks (the split count stays a host policy in the key; REPORT Open Q1) and the host reads off the critical path (the drafter feed / TP comm still sync per step at the segment boundaries; REPORT Open Q3) - the coder's own FIX-REPORT.md:133-170 says "NOT DONE (surfaced, not deferred)" with the byte-identity / merged-lane-scope / no-card arguments above. Per the brief's binding rule a deferred required item is FIX-FIRST whatever the reason; the ground is a manager action (re-scope) or needs card access, so it is ALSO in BLOCKED.md |
| Follow QFN's own design (generate.cpp decode graphs + the MTP drafter's re-capture - quote it) | done (the report's quotes re-verified first-hand against the engine sources: mtp.cpp:1586-1604's finish_capture - begin/end/instantiate/upload+sync; graph.cpp:37-46's reset note ("an exec's destroy BLOCKS") + :48-52's ThreadLocal begin; generate.cpp:9499-9510's graphs_stale ("the captured graphs bake the host bases ... refuse to replay them" + the detour-not-a-restart rule); session.cpp:598-702's pre/post split at :636; the route follows each - the capture's four moves (capture_segments, glm_model.cpp:1455-1492), staleness refused never replayed (the exact GraphKey + ws_gen), the destroy order (drain, execs, streams - ~Impl :326-336), the company rule (three running refusals retire the route, :1519-1530)) |
| Glimmer's existing tp-stages layout | done (segment_plan walks placement.stages: kSegStage per tp-1 stage, three per layer of each TP stage, the head last - glm_graphs.hpp:113-137; the bind feeds it the placement's stage_tp / stage_layers - glm_model.cpp:857-866; pinned by glm_graphs_test's plan shapes incl. the mixed placement) |
| Keep greedy byte-identical to no-graph (the switch to compare) | done at the decision level after F1's fix (the boundary now fires on a TP source stage's last sandwich - pinned by test_protocols over TP2 x 2 and the mixed placement; the OFF arm is byte-identical, verified: the bind's route block is skipped when off (glm_model.cpp:857), the direct calls pass the old literals (nullptr/false/0 - e.g. attention(..., nullptr, false, 0) at :1098), the pin staging is skipped when graph_stage is false (:202), ~Impl's teardown is guarded (N4)), and the ON arm replays the same kernels, order and buffers as graphs; the on-card confirmation is the A/B's parity arm - the runner is card-only, the disclosed shape of the lane |
| CPU build + unit tests | done (re-ran first-hand at HEAD: the CPU build up to date (ninja rc 0), the nine named modules one at a time at the FIX-REPORT's exact counts, the CUDA sm_75 compile build rc 0, the HIP syntax check rc 0, the four hygiene tools rc 0 - details below) |
| The card A/B (per-card idle at 10 Hz, tok/s solo + 2 chats) is owed - write what it must show | done (REPORT-gl-speed-graphs.md:197-224: the 10 Hz idle booking, the three arms incl. the P40 switch-2 experiment and the streams-only data point, the four must-show requirements incl. parity and the capture-cost question, the prior lanes' stacked card items; none run here - correct, this box has no card) |
| Commit per part; REPORT-gl-speed-graphs.md | done (72742809f the route, a0b643bba the report, the two merges separate commits; the fix round: d6f460198 / 3fbabc69b / cd1939746 / 4058cacf1 / ce5f3fd1b + FIX-REPORT be55af532) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md, SPEC-saguaro.md and ref/SPEC-saguaro.md all
absent from the worktree - verified; the plan cites no SPEC rule).

## Verified good (no finding) - re-verified first-hand this pass

- **The OFF path is the walk, byte for byte** (glm_model.cpp): the switch read (:849) answers kGraphsOff on
  unset/0/garbage (glm_graphs.hpp:73-78 - the dark-launch rule: an unknown value keeps the walk), the bind's
  whole route block is skipped when off (:857-889: no streams, no pinned staging, no plan), the direct calls
  pass the pre-route literals, Work's pin staging is guarded on graph_stage (:202-208) and freed in the dtor
  (:188-192), and ~Impl's teardown is guarded (N4). The only OFF-path work left is unobservable.
- **Capture legality**: every segment-body entry no-ops its device sync on a passed stream and issues only
  launches + cudaMemcpyAsync (the three kernel files re-grepped: no synchronous cudaMemcpy); capture is
  ThreadLocal (glm_mem.cu's capture_begin, matching QFN's graph.cpp:48-52); a refusal returns false and the
  step falls back to the walk (glm_model.cpp:1519-1530, 1629-1640 - QFN's detour-not-a-restart), three
  running refusals retire the route for the model (graphs_dead, a one-line stderr note).
- **The F1 fix's protocol ordering**: the staging (seg_handoff_out) is on the member's blocking stream, the
  push (handoff_phase) on the legacy stream - the legacy stream's implicit sync orders the push after the
  staging, and the destination's seg_handoff_in after the legacy work - the same mechanism the prior review
  verified for the kSegStage path; the staging trigger (N3's guard) and the push trigger (seg_protocol) are
  the same condition on the same segment; handoffs[si] is built from the source's front member to every
  next-stage member (build_handoffs, glm_model.cpp:728-747), matching the push's source and destinations.
- **The entry-state simulation is consistent with the runner**: seg_xin is set before every segment's
  capture and replay (glm_model.cpp:1466, 1543); the simulation (glm_graphs.hpp:213-226) flips only at
  kSegTpSandwich and resets per stage - matching the hand-off's landing state (seg_handoff_in sets B_X,
  :1335) - and the head reads B_CUR, not xin (:1163), so its simulated entry is irrelevant; pinned by
  test_entry_xin.
- **The merges are clean**: lane files byte-identical since the merge (spot-checked: `git diff a30ae2e9a
  HEAD` over glm_handoff.hpp, glm_tp_comm.hpp, native_mmvq.cu, glm_mmvq.hpp, env_switches.py,
  env_reads_allow.txt - empty); no engines/ or serve/qfn_engine.py change anywhere in the range (the
  generated-file rule is not engaged; serve/env_switches.py's +1 is the mmvq lane's reviewed registration,
  and gen_env_switch_table --check rc 0 confirms it matches the scan); the test diffs are purely additive
  across the whole range (numstat: every test file N/0 - no existing test changed, no assertion weakened or
  flipped; glm_graphs_test.cpp is new in the range, extended by F1's pin).
- **No lock or thread hazard**: the range adds no lock, no thread, no atomic (grepped); the route is driven
  by the one host thread (do_decode), GlmHandoff / GlmTpComm are lockless (the tp lane's review verified the
  same); the member streams are per-member objects created at bind and destroyed in Member's dtor.
- **stdout/stderr**: the route adds two single-line stderr notes on error paths only (the route retired,
  glm_model.cpp:1523-1526; the step's fallback, :1638) - no stdout print, no interleaving surface.
- **No paths outside the repo, no secrets**: the toolchain paths appear only in the reports' prose (the
  review brief's own commands); no code path leaves the worktree; nothing secret in the range.

## Re-run first-hand (CPU + build only; no GPU touched - no card on this box)

- **CPU build**: up to date at HEAD (`cmake --build scratch/build-glgraphs` rc 0, "ninja: no work to do").
- **The nine named test modules, one at a time**, every count matching FIX-REPORT.md's table exactly:
  glm_graphs_test 153 checks 0 failed (the +46 protocol pins); glimmer_model_test 114/0; glimmer_layout_test
  150/0 ("wide: tp2 x 2 vs tp4 worst rel 3.09e-07 (bar 1e-05)"); glimmer_kv_tier_test 174/0; glm_tp_layer_test
  16980 OK; glm_tp_comm_test 537 OK; glm_tp_split_test 112 OK; glimmer_place_test 48/0; glm_mmvq_route_test
  526/0 (scratch/review2-*.log).
- **CUDA sm_75 compile build** (nvcc 13.1.115, -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc +
  CMAKE_CUDA_ARCHITECTURES=75 in scratch/build-glgraphs-cu's cache, `--generate-code=arch=compute_75,
  code=[compute_75,sm_75]` verified in the ninja DB): forced a rebuild of the lane's two files under nvcc
  (glm_mem.cu + glm_model.cpp - glm_mem.cu reaches glm_graphs.hpp via glm_mem.hpp): rc 0, zero warnings
  naming any file of the diff (the ik2_main.cu warnings are pre-existing, that file is outside the diff),
  saguaro-model links (scratch/review2-build-cu.log / -cu-link.log). Compile-only - no device touched.
- **HIP syntax check** (the brief's exact command, --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16): **rc 0** - "app 2 of 2, engines/qfn 264 of
  264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75,
  tools/ 2 of 2 HIP compiles clean for gfx1201" (scratch/review2-hip-check.log) - models/ 35 of 35 carries
  glm_mem.cu's HIP path, so the graph API compiles for gfx1201.
- check_env_ban rc 0 (3140 reads, all in the allowlist, 2283 pairs); gen_env_switch_table --check rc 0;
  check_non_linux rc 0 (642 entry points, all defined in every backend) (scratch/review2-env-ban.log,
  review2-env-table.log, review2-non-linux.log).
- **GPU left to the manager** (none run here, as the report books - REPORT-gl-speed-graphs.md:226-232,
  FIX-REPORT.md:244-255): the card A/B (the plan's owed measurement - with F1 fixed, its parity arm should
  now hold on TP2 x 2 and the other TP-source layouts; before F1 it would have failed there),
  glm_mmvq_device_test on a T4 + a P40 (glimmer-device, SKIP_RETURN_CODE 77 - it declines with no card), and
  the merged walk's on-card parity runs (glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on a
  card).

## Process

REVIEW-RESULT.md and BLOCKED.md are the only files written and committed (named-path `git add -f` past the
shared exclude, the house pattern); no code edited; the prior review's text is superseded here and preserved
in git (cb173d7bd); relative paths only (the two toolchain paths are the brief's own, used as given);
scratch/ for every log; no cd / cd .., no git stash, no pkill -f / pgrep -f; no git add -A; no sub-agents;
tests run one at a time and only the modules the report names; no GPU work (no CUDA/HIP test binary run, no
engine, no nvidia-smi - the CUDA build is compile-only, the HIP check compiles for gfx1201 without a card);
no Co-Authored-By / Claude-Session / Assisted-by lines; nothing pushed (the manager pushes).---

The two merged lanes' reviews follow, in merge order (unchanged from a30ae2e9a).

This worktree merged two reviewed lanes (saguaro/q1-gl-speed-mmvq, saguaro/q1-gl-speed-tp); both branch
reviews are kept here, in merge order. Each was written by its own lane review against its own PLAN/REPORT.

VERDICT: MERGE-WITH-NITS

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
back() does not would request the bounce for pairs where a peer copy would work - a performance nuance, never
a correctness one. No action; noted so the manager knows the shape.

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
layouts' per-step booking (glm_tp_comm_test.cpp:452-615, 537 checks, re-run green). A comm test cannot express
a logits comparison; both modules are fake-card and the report discloses the placement. Noted for the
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
