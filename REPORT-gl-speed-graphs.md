# REPORT-gl-speed-graphs - Glimmer decode: the whole step as one CUDA/HIP graph per shape

PLAN-gl-speed-graphs.md step 3's report. CPU + build only; no card touched (the card A/B below is the
manager's). The plan's bar: capture the decode step as one graph per (batch rows, stage) shape and replay
it, the host syncs removed from the step, following QFN's own capture/replay design and Glimmer's existing
tp-stages layout, greedy byte-identical to no-graph via the switch.

## Plan conformance

| plan clause | status |
|---|---|
| Base saguaro/q1-int-14u; merge gl-speed-mmvq + gl-speed-tp first | done (8861bc717, a30ae2e9a - REVIEW-RESULT.md's add/add kept both branch reviews in merge order, review_lint OK) |
| Capture the whole decode step as one graph per (batch rows, stage) shape and replay it | done (glm_graphs.hpp's segment_plan + glm_model.cpp's capture_segments/run_graph_step; one graph per member x segment x shape key, key = rows + workspace generation + the segment's split counts + the logits window) |
| The host syncs removed from the step | done for the captured segments (the per-launch stream syncs are gone - the graph replays device-side; the remaining host points are the segment boundaries: the TP collectives, the hand-offs, the drafter feed - QFN's session.cpp:598-702 pre/post shape). The plan's fuller forms - device-side picks, the host reads off the critical path - are follow-ups, "Open questions" below |
| Follow QFN's own design (generate.cpp decode graphs + the MTP drafter's re-capture - quote it) | done and quoted below ("The QFN design") |
| Glimmer's existing tp-stages layout | done (the plan walks placement.stages: one segment per tp-1 stage, three per layer of each TP stage, the head last) |
| Keep greedy byte-identical to no-graph (the switch to compare) | done (SAGUARO_GLM_GRAPHS unset/0 = the walk untouched, the literal old path; on = the same kernels, order and buffers replayed as graphs. The card A/B's parity arm verifies it on cards) |
| CPU build + unit tests | done (476/476; ctest -L glimmer 33/33 incl. the new glm_graphs_test, 107 checks) |
| The card A/B (per-card idle at 10 Hz, tok/s solo + 2 chats) is owed - write what it must show | written below ("The card A/B"); none run here |
| Commit per part; REPORT-gl-speed-graphs.md | done (72742809f the route; this report) |

## The QFN design (the plan's "quote it")

QFN captures its decode work as CUDA graphs and replays them; this route follows its shape at every point.

**The capture's four moves** - `engines/qfn/src/core/mtp.cpp:1586-1604`, `finish_capture`:

```cpp
bool finish_capture(cudaStream_t cs, bool ok, cudaGraphExec_t& exec, const char* what, std::string& err) {
    cudaGraph_t graph = nullptr;
    const cudaError_t ce = strata::core::end_capture(cs, &graph);
    ...
    if (ce != cudaSuccess || cudaGraphInstantiate(&exec, graph, 0) != cudaSuccess) { ... }
    mtp_list_nodes(graph, what);
    cudaGraphDestroy(graph);
    // an explicit upload: the first launch's implicit one blocked behind a device-side spin (verify.cpp)
    cudaGraphUpload(exec, cs);
    cudaStreamSynchronize(cs);
    return true;
}
```

begin (ThreadLocal, `engines/qfn/src/core/graph.cpp:48-50`) - record - end - instantiate - **explicit
upload + sync**. glm_model.cpp's `capture_segments` (models/glimmer/glm_model.cpp:1445) makes the same
four moves per segment, via glm_mem.hpp's capture_begin/capture_end/graph_instantiate/graph_upload.

**The captured graphs bake the host bases - staleness is refused, never replayed** -
`engines/qfn/src/program/generate.cpp:9498-9509`, `graphs_stale`:

```cpp
// P125z2: re-capture if the elastic host copies moved while the graphs were not running (the captured
// graphs bake the host bases; a give-back's epoch bump says they are stale - refuse to replay them).
// Review #11 F6: a FAILED re-capture no longer ends the engine. A capture failure is transient company
// (a hiccup ...), so try once more after a short pause; if that fails too, keep serving: ... a hiccup
// costs a detour, not a restart ...
```

This route's answer to the same problem: the cache key (glm_graphs.hpp:141 `GraphKey` - rows, the
workspace generation, the segment's split counts, the logits window) is compared exactly on every step
(`graph_key_match`, memcmp - never hashed: a collision would replay a graph at the wrong split count, and
the split count is the bits, `include/maya/kernels/glimmer_splitk.hpp`'s "the order is the contract"); a
miss re-captures, and a capture refusal falls back to the direct walk for that step - "a detour, not a
restart" - with three running refusals retiring the route for the model (glm_model.cpp:1511-1516).

**The exec's destroy blocks - drain first** - `engines/qfn/src/core/graph.cpp:37-46`, `CapturedGraph::reset`:

```cpp
// ORDER MATTERS: destroying a graph exec BLOCKS until the launch it is destroying has completed, so
// destroying it before the event is harmless but destroying it after a spin that was supposed to observe
// completion would silently become the thing that caused it. ...
```

This route's `~Impl` drains every member's stream (`gm::sync_dev`) before it destroys the execs and the
streams - the same order.

**The pre/post split - the shape a CPU slice would need** - `engines/qfn/src/core/session.cpp:598-702`,
`session_capture`: "**TWO GRAPHS PER LAYER, SPLIT AT THE ROUTER.** `pre` ends with the doorbell rung; the
host then runs the CPU pool on what it published; `post` combines those experts with THIS layer's weights.
Capturing them together is what the old single graph could not do, and the reason it could not is that
`moe_combine` needs the pool's answer and the pool needs the router's."  This route refuses the CPU-slice
placement outright (graph_mode answers kGraphsOff - the host FFN round trip is not capturable as one
graph); QFN's pre/post split is the follow-up that would lift the refusal ("Open questions" below).

## What the route does

`ref/UPSTREAM-glimmer.md:67`: a Glimmer decode step is **~1,190 launches per decode step** (39x23 +
13x22 + head/initial-norm ~3), plus 104 TP collectives when TP > 1 - and today every one is a launch
followed by a stream sync (the walk's entries device-sync on a null stream:
`src/kernels/cuda/glimmer_linear.cu:66-72`, `models/glimmer/kernels/glm_attn.cu:52-57`). The per-launch
round trip is paid ~1,190 times per token (`ref/UPSTREAM-glimmer.md:109`).

The route captures the step's device work as graphs and replays them:

- **One segment plan per placement** (glm_graphs.hpp:109 `segment_plan`). One stage of tp 1: the whole
  step - walk + head - as ONE graph per member (`kSegWhole`). Else: one segment per tp-1 stage
  (`kSegStage`); per layer of each TP stage three segments (`kSegTpAttn` - the taps' copy, the
  projections, the attention step, o_proj; `kSegTpFfn` - the first sandwich + the card's FFN rows;
  `kSegTpSandwich` - the closing sandwich); the head last (`kSegHead`, glm_model.cpp:1333 `run_segment`).
  The host-driven points stay on the host between replays - the TP collectives (GlmTpComm push/complete),
  the stage hand-offs (GlmHandoff push/complete), embd/norm, the input h2d, the drafter's work - QFN's
  pre/post session shape (session.cpp:598-702 above).
- **Per-member blocking streams** (glm_mem.cu `stream_create` - blocking, not NonBlocking: the TP
  protocol's legacy-stream copies order on them, glm_mem.hpp's note). Prefill and the drafter stay on
  the direct path.
- **Pinned staging for the pageable h2ds** (glm_model.cpp's `Work`: `views_pin` / `plan_pin` - the graph
  bakes the source address, so the pageable `views_host` / `plan_host` copies go through pinned buffers;
  `pos` was already pinned).
- **The split counts ride in the key, exactly** - `glimmer_attn_splits_for`'s per-layer answer is the
  bits (the order is the contract); a policy change re-captures, never replays stale.
- **The fallback**: any capture refusal or launch error falls to the direct walk for that step; three
  running refusals retire the route for the model (`graphs_dead`, a stderr note) - generate.cpp:9500-9505's
  company rule.

### The switch (SAGUARO_GLM_GRAPHS)

glm_graphs.hpp:69 `graph_switch_value` + :80 `graph_mode`; the read at glm_model.cpp:844.

| value | mode | cards |
|---|---|---|
| unset / 0 / garbage | `kGraphsOff` - the walk, untouched, every entry null-stream and device-synced (the A/B's byte-identical arm) | all |
| 1 | `kGraphsCapture` where the card allows: HIP (the graph API is native) or CUDA cc >= 70 (Volta+); pre-Volta CUDA gets `kGraphsStreams` - the async-stream half only, upstream's own Volta guard (`ref/UPSTREAM-glimmer.md:85`, `ggml-cuda.cu:4404-4417`) | T4 (sm_75) and the 9070 XT capture; the P40 (sm_61) gets streams |
| 2 | `kGraphsCapture` forced even pre-Volta - the P40 experiment (upstream disables graphs pre-Volta without saying why, `ref/UPSTREAM-glimmer.md:477`; switch 2 is how the card answers whether Glimmer's step is different) | the P40 captures |

The CPU-slice placement refuses the route in every mode (graph_mode's first line).

**Where the read lives (disclosure):** the switch is read at glm_model.cpp:844 - under `models/`, which is
outside both env tools' scan trees (`tools/gen_env_switch_table.py`'s TREES and `tools/check_env_ban.py`'s
C++ half are `src/` + `engines/`), so there is nothing to register in `serve/env_switches.py` /
`config/env_reads_allow.txt`; `check_env_ban` (3140 reads, all allowlisted) and `gen_env_switch_table
--check` are both rc 0 with the read present. The nemochonk model's direct env reads
(models/nemochonk/model/nc_model.cpp:1512 etc.) are the same profile - a model reading its own knob.

## What changed (files)

| file | change |
|---|---|
| models/glimmer/glm_graphs.hpp | new - the route's pure decisions: GraphMode + graph_switch_value + graph_mode (the switch, the backend's and the card's facts), SegKind/SegSpec + segment_plan (the step's segment decomposition), GraphKey + graph_key_match (the cache key, exact), segment_entry_xin (the entry-state simulation the test pins) |
| models/glimmer/tests/glm_graphs_test.cpp | new - the decisions pinned on CPU (107 checks, label glimmer): the switch's parsing, the mode per backend/card/switch, the segment plan's shapes (whole / per-stage / per-TP-layer / head, the CPU-slice refusal), the key's exactness (a split-count change misses, a same-count hits), the entry-state simulation |
| models/glimmer/glm_mem.hpp | the backend's graph/stream/async-copy API: device_backend/device_cc/graphs_native, stream_create/destroy/sync, capture_begin/end, graph_instantiate/upload/launch/destroy/exec_destroy, h2d_async/d2d_async/d2d_peer_async/d2d_2d_async - one API, one implementation per build |
| models/glimmer/glm_mem.cu | the CUDA/HIP implementation: blocking cudaStreamCreate, ThreadLocal capture, 3-arg cudaGraphInstantiate, explicit upload + sync; graphs_native() true only under __HIPCC__ (the graph API is native on HIP, version-gated on CUDA) |
| models/glimmer/glm_mem_cpu.cpp | the CPU backend's refusals/no-ops (graph_backend() false; the model reads it before any of these - the refusals are the second line, never the first) |
| models/glimmer/glm_model.cpp | the route: Impl's graph state (graph_route, segs, seg_xin, splits_stage, the exec cache, ws_gen, graph_fails/graphs_dead, tap_sources, staged_m, logits_win); Member::stream (+ destroyed in the dtor); Work's pinned staging (views_pin/plan_pin, ensured in host(), freed in the dtor); the route setup at bind (glm_model.cpp:839-884 - the switch, the members' compute capabilities, the placement -> mode, plan, key sizing, streams); attention/ffn_card/head_into_member take the stream + graph-stage flag; the runner (stage_step, seg_attention, seg_sandwich1/2, seg_handoff_in/out, run_segment, handoff_phase, seg_key, capture_segments, run_graph_step - glm_model.cpp:1251-1585); do_decode's graph path with the walk fallback (glm_model.cpp:1609-1620); ~Impl drains then destroys the execs/streams |
| models/glimmer/CMakeLists.txt | glm_graphs_test registered (links glimmer_ref + maya_warnings - the pure header needs no device; label glimmer, runs in every build) |

## Commits

| commit | what |
|---|---|
| 8861bc717 | merge saguaro/q1-gl-speed-mmvq (the plan's base: technique 1 builds on the MMVQ route) |
| a30ae2e9a | merge saguaro/q1-gl-speed-tp (the tp-stages layout the plan walks); REVIEW-RESULT.md's add/add resolved by keeping both branch reviews in merge order |
| 72742809f | the route: glm_graphs.hpp + the test, glm_mem's graph/stream API (CUDA/HIP + CPU), glm_model.cpp's graph path, the CMake registration |
| (this report) | REPORT-gl-speed-graphs.md |

## Verification (this box - CPU + build only, no card touched)

Named tests run one at a time at the final HEAD; fixtures via tools/glimmer/goldens.py check --out
scratch/goldens-out, rc 0.

| test | result | log |
|---|---|---|
| glm_graphs_test (new - the route's decisions) | 107 checks, 0 failed | scratch/test-glm_graphs_test.log (the suite run's copy) |
| glimmer_model_test (regression - the changed walk) | 114 checks, 0 failed | scratch/test-glimmer_model_test.log |
| glimmer_layout_test (regression - the layouts on fake cards) | 150 checks, 0 failed | scratch/test-glimmer_layout_test.log |
| glimmer_kv_tier_test (regression - the host tier) | 174 checks, 0 failed | scratch/test-glimmer_kv_tier_test.log |
| glm_tp_layer_test (regression - the TP layers) | 16980 checks OK | scratch/test-glm_tp_layer_test.log |
| glm_tp_comm_test (regression - the collectives + hand-off) | 537 checks OK | scratch/test-glm_tp_comm_test.log |
| glm_tp_split_test (regression) | 112 checks OK | scratch/test-glm_tp_split_test.log |
| glimmer_place_test (regression) | 48 checks, 0 failed | scratch/test-glimmer_place_test.log |
| glm_mmvq_route_test (regression - the MMVQ route) | 526 checks, 0 failed | scratch/test-glm_mmvq_route_test.log |

The counts match the tp lane's baseline exactly (model 114, layout 150, kv_tier 174, layer 16980, comm
537, split 112, place 48, mmvq_route 526) - the same green, the new checks added on top.

- **CPU `ctest -L glimmer`**: **33/33 passed** (scratch/ctest-glgraphs.log) - every module above plus the
  fixture/loader/ref/act/vision/spec/cpu-slice modules, all run with fixtures present.
- **CPU build**: 476/476 targets, rc 0 (scratch/build-glgraphs-full.log); **saguaro-model links**
  (401/476 in the same log).
- **CUDA sm_75 compile build** (nvcc 13.1.115, -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc,
  -DCMAKE_CUDA_ARCHITECTURES=75 - this host has no CUDA device, so the arch is named; compile-only, no GPU
  touched): **rc 0, 0 errors** (scratch/build-cu2.log) - glm_mem.cu's graph/stream/async-copy API compiles
  under nvcc for compute_75/sm_75 (the first attempt's one error - cudaMemcpy2DAsync's 7-arg form takes the
  kind, not the stream - fixed before this log; scratch/build-cu.log). No warning names a file of the diff
  (build-cu.log's glm_ffn.cu / glm_fast.cu warnings are pre-existing - neither file is in the diff; the
  tp report notes glm_ffn.cu's as pre-existing too).
- **HIP syntax check** (the brief's exact command, --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16): **clean, rc 0** (scratch/hip-check.log) -
  "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6,
  src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201". The check globs *.cu
  under models/ (hip_syntax_check.py) - glm_mem.cu's HIP path (the graph API through
  include/maya/hip_compat/cuda_runtime.h:137-270) compiles for gfx1201.
- **check_env_ban**: rc 0 - "3140 reads, all in the allowlist (2283 pairs)" (the switch read under models/
  is outside the tool's scan trees, "Where the read lives" above). **gen_env_switch_table --check**: rc 0.
- **check_non_linux**: rc 0 - "642 entry point(s) ... all defined in every backend (CUDA, HIP, Metal)".
- **raw_alloc lint**: rc 0 (its scope is engines/ - the diff touches nothing there). **review_lint**
  (REVIEW-RESULT.md): OK.

## The card A/B (the manager's; none run here - the cards serve other work)

The plan's booking: **per-card idle at 10 Hz, tok/s solo + 2 chats**. What it must show:

1. **Per-card idle at 10 Hz before each arm** - sample each card's idle power / utilisation at 10 Hz
   (nvidia-smi on the CUDA cards, rocm-smi on the 9070 XT) until the cards read idle and stay so; the
   numbers below are then the engine's, not a neighbour's. (The same booking the mmvq / tp lanes' A/Bs ask.)
2. **The arms** - SAGUARO_GLM_GRAPHS=0 (off - the walk), =1 (on - graphs where the card allows), and on
   the P40 only =2 (forced capture, the experiment). Greedy decode, the family's standard decode window,
   the same prompts in every arm.
3. **tok/s solo (1 chat = 1 row) and 2 chats (2 rows)** on every card - 4x Tesla T4 (sm_75), one RX 9070
   XT (gfx1201, HIP), a free P40 (sm_61). It must show:
   - **graphs >= walk on every card**, solo and 2 chats - the win is the host's per-launch overhead,
     largest where the step is launch-bound (1 row; the T4's sm_75 captures under both arms);
   - **the 2-chat arm's gain comparable to or better than the 1-chat arm's** - two rows amortise the host's
     per-step cost the same way, and the capture's one-time cost is paid once per shape;
   - **parity**: the graphs arm's greedy tokens == the walk arm's on every card (the switch's promise -
     byte-identical to no-graph, verified where it counts);
   - **the capture's one-time cost visible or not** - first-token latency on (the capture happens on the
     first decode step per shape) vs steady-state; the report should say whether the window shows it.
4. **The P40 (switch 2) answers the experiment's question** - does forcing capture on sm_61 work and help,
   or does upstream's Volta guard (`ggml-cuda.cu:4404-4417`) hold for Glimmer's step too? (Upstream disables
   graphs pre-Volta without saying why, `ref/UPSTREAM-glimmer.md:477`.) The P40 under switch 1 gets the
   async-stream half only (kGraphsStreams) - its tok/s there is the streams-only data point.
5. **Stacked, the prior lanes' owed card items** (listed so the manager runs them in one visit):
   glm_mmvq_device_test (glimmer-device label, returns 77 with no card) on a T4 and a P40 (the mmvq
   lane's), and glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on the cards (the tp
   lane's - the device kernels' run of the merged walk).

## GPU tests left to the manager (none run here)

- The card A/B above (the plan's owed measurement).
- glm_mmvq_device_test on a T4 + a P40 (the mmvq lane's owed item; the glimmer-device label, SKIP_RETURN_CODE
  77 - it declines to run with no card, as this box's runs show).
- The merged walk's on-card parity: glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on a
  card (the tp lane's owed item).

## Open questions / follow-up (not this lane)

1. **Device-side picks.** The plan's "device-side picks" full form: today the split count
   (glimmer_attn_splits_for's per-layer answer) is a host policy baked into the cache key - a policy change
   re-captures. Moving the pick device-side (the graph computes it) is the follow-up; the policy header's
   "the order is the contract" (include/maya/kernels/glimmer_splitk.hpp) is what makes it non-trivial - the
   split count changes the reduction order, hence the bits.
2. **The CPU slice.** Refused outright. QFN's pre/post session split (engines/qfn/src/core/session.cpp:598-702,
   quoted above) is the shape that would let a CPU-slice step be captured around the host FFN round trip -
   the doorbell rung ends `pre`, the host runs the pool, `post` combines.
3. **The step's host reads off the critical path.** The plan's fuller form. The drafter's feed and the TP
   comm's host phase still sync per step (the segment boundaries). QFN's event / doorbell shape (the graph's
   done_ event, graph.cpp:37-46's reset note) is the follow-up that would move them off.
4. **The kGraphsStreams mode's value.** Pre-Volta CUDA under switch 1 gets streams without capture -
   upstream's own Volta-guard-respecting shape. Whether the async-stream half alone helps on the P40 is the
   card A/B's switch-1 data point; if it does not, the P40's answer is switch 2's.

## Rules checked

Rules checked: the brief's run rules - worktree containment (the two toolchain paths the brief names,
used as given; /opt/llm/saguaro/.venv/bin/python not needed - the CPU build and tests are system python3 /
cmake / ninja), relative paths everywhere else, scratch/ for every temp file and log (scratch/build-glgraphs,
scratch/build-glgraphs-cu, scratch/hip-check, the logs), commit per piece with named-path git add (never
-A; the two new files under models/ needed -f past the .gitignore's /models/* entry - the house pattern),
no Co-Authored-By / Claude-Session / Assisted-by lines, tests run one at a time and only the modules the
plan names, no sub-agents, no questions asked, no GPU work (no CUDA/HIP test binary run, no engine, no
nvidia-smi; the CUDA build is compile-only), no cd / git stash / pkill -f / pgrep -f, no push. The plan's
"commit after each numbered step" holds: the merges (8861bc717, a30ae2e9a) and the route (72742809f) are
separate commits; this report is the last.