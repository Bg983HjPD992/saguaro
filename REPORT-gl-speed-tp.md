# REPORT-gl-speed-tp - Glimmer's 4 x T4 collectives: TP2 per P2P pair x 2 stages

PLAN-gl-speed-tp.md (base saguaro/q1-int-gl-host c3c2b0799), carried out in two commits plus this report.
CPU + build only; no card touched (the card A/B below is the manager's). The plan's fake-card bar holds:
TP2 x 2's logits equal TP4's within the family's 1e-5 bar (3.09e-07), and the plan books both layouts
right (the transfer shapes + the layout key, booked in the tests).

## The plan, clause by clause

**"Make the 4-card layout TP2 within each pair x 2 pipeline stages ... so a token crosses the socket
once."** The tp_stages layout itself was already in the tree (glm_place.hpp's mangonel-tp2x2 row - the
host's default - and exec::choose's socket-pairs answer; the walk drove it). What was missing was the
hand-off that makes the crossing: the walk's stage hand-off was a raw device-wide sync + two d2d copies
per destination, with no link shape - and on mangonel's 2+2 box the hand-off (card 1 -> cards 2, 3) has
no P2P, so it needed the runtime's two per-pair shapes. Now: **GlmHandoff** (new,
models/glimmer/kernels/glm_handoff.hpp) - the family's point-to-point hand-off, one peer copy within a
socket pair or the chunked pinned-ring bounce across it (exec::make_comm's per-pair shapes;
nemochonk's NcHandoff is the in-tree reference for moving between two different buffers, which exec's
same-offset send/recv cannot), driven by the walk in the Comm's two phases, carrying the stage's whole
payload - the residual and the normed input, staged contiguous on the source - in **one transfer per
destination**. A token crosses the socket once. The source's device-wide sync goes with it (the
null-stream path's every entry already device-syncs; on a card with streams the push orders on them -
the engine's / P9's wiring, as glm_tp_comm.hpp's note says).

**"Keep TP4 selectable (layout key in the plan)."** The layout key is the config's "layout"
(serve/model_host.py reads it -> --layout -> ModelConfig.layout -> place_config, glm_spec.hpp:377):
"mangonel-tp4" places one stage of four whose all-reduce crosses the sockets (its within link the
bounce, GR11); the empty layout is exec::choose's TP2 x 2 on the 2+2 facts. Booked by the new
place_config section in glm_layout_test (below), on mangonel's facts: TP2 x 2 and TP4 place, an unknown
row refuses by name, TP4 on two cards refuses naming the row.

**"Async pushes for the stage hand-off."** GlmHandoff carries GlmTpComm's two phases: push issues the
copy / the chunks on the stream and keeps the pending transfer; complete waits (the stream sync) and
drops it; one transfer outstanding per hand-off. The walk pushes every destination's transfer, then
completes every one - "the concurrency the real per-card streams give for free" (glm_tp_comm.hpp's
note), one host thread driving the hand-off. On the null-stream path the CPU / fake layer's copies are
synchronous and a card's are ordered on the stream, so complete's sync is what makes the landing
visible.

**"Fuse each layer's partial sums into one transfer."** Two readings, both delivered:
- the stage hand-off's payload - the residual and normed input carrying each layer's accumulated
  partial sums - now moves as **one contiguous transfer per destination** (the code: B_HAND stages x
  then cur on the source; one push per destination; the destination splits into B_X / B_CUR). Before:
  two transfers per destination.
- each layer's collectives in TP2 x 2 are **one within-pair transfer per member per sum point** (2 a
  layer; TP4: 6 a member a layer, 4 of them crossing sockets) - booked structurally in glm_tp_comm_test
  (below): TP4's sum books 4 within-pair peer copies + 64 bounce legs with no peer copy crossing a
  socket; TP2 x 2's books 2 peer copies a collective and no bounce at all.
If the manager meant a change to the all-reduce protocol itself (technique 7's (iii), the in-kernel-sync
small-message shape - ref/UPSTREAM-glimmer.md:424-425 prices it at 8-16 h, "only if (i)+(ii) measure
short on the box"), that stays the manager's call after the card A/B measures.

**"Do not touch glimmer_linear's GEMV kernels (gl-speed-mmvq does)."** Untouched: the diff is five
files, none of them a glimmer_linear source (glm_model.cpp, glm_handoff.hpp, glm_tp_comm.hpp's note,
the two test files).

**"Fake-card tests (glm_tp_comm_test runs on fake cards): TP2x2 logits = TP4 logits within the
documented bar."** glimmer_layout_test (the model on gpu::fake's cards) now compares the two 4-card
layouts' logits **directly** on the wide pack: worst rel **3.09e-07** against the family's documented
bar (the E1 1e-5 every layout grades at - the row splits cut the dots differently, TP4 four ways and
TP2 x 2 two ways a stage, so the member-order sums differ by a few ulps; never bitwise, always inside
the bar). Each layout also still grades against the one-card run (TP2 x 2: 3.41e-07 wide / 2.97e-07
tiny; the layer splits bitwise). glm_tp_comm_test - the fake-card Comm test the plan names - gains the
hand-off's unit section (the two phases, the peer / bounce shapes, the P2P fallback, the fused payload
in one transfer per destination, the refusals) and the booking section: **537 checks** (478 before).

**"the plan books both layouts right."** glm_place_test already booked both rows' plans, placements and
fits (48 checks - unchanged, re-run green). The new booking adds the per-step transfer shapes of both
layouts on mangonel's 2+2 facts (the section above) and the layout-key placements through place_config.

## What changed (files)

| file | what |
|---|---|
| models/glimmer/kernels/glm_handoff.hpp (new, 155 lines) | GlmHandoff + GlmHandoffConfig: the family's point-to-point stage hand-off in the Comm's two phases; Peer (one copy) / HostBounce (chunked through a pinned ring, bounce_plan's arithmetic) / the P2P fallback / a None kind taking the device layer's pick; moved() for the booking; the refusals are the caller's (PLAT-5), no flags and no stall budget (a hand-off has one peer and the stream's order) |
| models/glimmer/glm_model.cpp | B_HAND (the fused payload, multi-stage placements only - Dims.handoff; the single-card / one-stage paths allocate nothing new); build_handoffs() at bind (one hand-off per next-stage member, from the stage's first member - the pusher, every member holding the same residual after the group's last sum - on the stage plan's handoff kind); the walk's hand-off rewritten: stage x + cur contiguous on the source, push every destination, complete every one, the destinations split into B_X / B_CUR; the source's sync_dev gone |
| models/glimmer/kernels/glm_tp_comm.hpp | the header's note: the hand-off is the family's GlmHandoff, not "the runtime's per-pair make_comm" (make_comm's send/recv move a buffer to the same offset on the peer; the hand-off moves between two different buffers - nemochonk's nc_comm.hpp reason) |
| models/glimmer/tests/glm_tp_comm_test.cpp | +59 checks: the hand-off's unit section + the two layouts' per-step transfer booking (TP4: 4 within-pair copies + 64 bounce legs a sum, no cross-socket peer copy; TP2 x 2: 2 peer copies a collective, no bounce; the hand-off: one fused transfer per destination, peer and bounce) |
| models/glimmer/tests/glm_layout_test.cpp | +7 checks: TP2 x 2 vs TP4 logits within the bar on the wide pack (3.09e-07); the layout key through place_config on mangonel's facts (empty = exec's TP2 x 2; mangonel-tp2x2 / mangonel-tp4 place; unknown row and TP4-on-two-cards refuse by name) |

## Commits

| commit | piece |
|---|---|
| 2956cbb44 | the stage hand-off becomes an async push (GlmHandoff + the walk + B_HAND; glm_layout_test 143/0, glimmer_model_test 114/0, glimmer_kv_tier_test 174/0) |
| 0e9c99521 | the plan's fake-card rows (the hand-off's unit + the layouts' booking in glm_tp_comm_test; the TP2x2-vs-TP4 bar + the layout key in glimmer_layout_test) |
| (this) | REPORT-gl-speed-tp.md |

## Plan conformance

| plan item | state |
|---|---|
| TP2 within each pair x 2 pipeline stages for the 4-card layout; a token crosses the socket once | done (2956cbb44 - GlmHandoff + the walk's fused one-transfer-per-destination hand-off; the layout row itself was in the tree, mangonel-tp2x2 the default) |
| Keep TP4 selectable (layout key) | done (0e9c99521 - the config's "layout" key places mangonel-tp4; booked in glimmer_layout_test's place_config section) |
| Async pushes for the stage hand-off | done (2956cbb44 - GlmHandoff's push/complete phases; the walk pushes every destination, then completes every one) |
| Fuse each layer's partial sums into one transfer | done (2956cbb44 - the hand-off's fused payload, one transfer per destination; 0e9c99521 - the per-layer within-pair shape booked; the reading is open question 1) |
| Do not touch glimmer_linear's GEMV kernels | done (the diff is five files, none of them a glimmer_linear source) |
| Fake-card tests: TP2 x 2 logits = TP4 logits within the documented bar | done (0e9c99521 - glimmer_layout_test compares the two layouts directly on the wide pack: 3.09e-07 against the 1e-5 bar; glm_tp_comm_test 537 checks) |
| The plan books both layouts right | done (0e9c99521 - the per-step transfer shapes of both layouts + the layout-key placements booked; glm_place_test's 48 checks re-run green) |
| Checks as usual | done (HIP syntax check clean; CUDA sm_75 compile build 60/60 rc 0; CPU build + saguaro-model rc 0; the named tests + the two regression modules green - the tables above) |
| REPORT with the card A/B to run | done (this report - the card items 1-5 under "The card A/B") |

Rules checked: the brief's run rules - worktree containment (the two toolchain paths the brief names,
used as given), relative paths everywhere else, scratch/ for every temp file and log, commit per piece
with named-path git add (never -A), no Co-Authored-By / Claude-Session / Assisted-by lines, tests run
one at a time and only the modules the plan names, no sub-agents, no questions asked, no GPU work
(no card binary, no engine, no nvidia-smi), no cd / git stash / pkill -f / pgrep -f. No SPEC /
migration rule file is in this worktree (as in the branch's prior reports); the diff touches no rule's
behaviour.

## Tests run (CPU only, one at a time, at the final HEAD; fixtures via tools/glimmer/goldens.py check, rc 0)

| test | result | log |
|---|---|---|
| glimmer_place_test | 48 checks, 0 failed | scratch/test-place.log |
| glm_tp_comm_test | 537 checks OK | scratch/test-comm.log |
| glm_tp_layer_test | 16980 checks OK | scratch/test-layer.log |
| glm_tp_split_test | 112 checks OK | scratch/test-split.log |
| glimmer_layout_test | 150 checks, 0 failed - TP2 x 2 vs TP4 3.09e-07 (bar 1e-05); every layout within bar vs one card, the layer splits bitwise | scratch/test-layout.log |
| glimmer_model_test (regression - the changed walk) | 114 checks, 0 failed | scratch/test-model.log |
| glimmer_kv_tier_test (regression - TP2 x 2 on four fake cards + the host tier) | 174 checks, 0 failed | scratch/test-kvtier.log |

Baseline at c3c2b0799 for comparison: place 48/0, comm 478 OK, layer 16980 OK, split 112 OK, layout
143/0 - the same green, the new checks added on top.

## Checks as usual

- **HIP syntax check** (the brief's exact command, --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16): **clean** - "src/ 110 of 110,
  engines/qfn 82 of 82 HIP compiles clean for gfx1201", no FAIL (the tool's summary line carries the
  FAIL count when there is any; its absence is rc 0). Log: scratch/hip-check.log. The check globs *.cu
  under src/, models/ and engines/qfn (hip_syntax_check.py:139-144) - the diff adds no .cu;
  glm_handoff.hpp is host C++ with no toolkit dependency (the same profile as glm_tp_comm.hpp),
  compiled by the CPU build and the CUDA build below. Disclosure: the first invocation was interrupted
  by the run's host move; the log is the re-run's, completed.
- **CUDA sm_75 compile build** (nvcc 13.1.115, -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc,
  -DCMAKE_CUDA_ARCHITECTURES=75 - this host has no CUDA device, so the arch is named; compile-only, no
  GPU touched): **60/60 targets, 0 errors** - the glimmer libraries (glimmer_model with the changed
  glm_model.cpp, glimmer_tp, glimmer_kernels, glimmer_head, glimmer_dflash2, glimmer_cpu_slice,
  glimmer_vision) + the five test binaries; the CUDA flags carry
  --generate-code=arch=compute_75,code=[compute_75,sm_75]. No warning names a file of the diff (the
  two warnings in the log are pre-existing: src/kernels/cuda/glm_ffn.cu's unused dsigmoid,
  src/core/weights.cpp's format). Logs: scratch/cu-build.log (the first configure's failure - no CUDA
  device on this host), scratch/cu-build2.log.
- **CPU build + saguaro-model link** (the app that serves the family): rc 0
  (scratch/build-gltp-model.log).
- check_non_linux / check_env_ban / the gen_* checks / the raw-alloc lint: not run - the diff adds no
  env reads, no generated-file input, and touches nothing under engines/qfn, src/ or the metal sources
  those tools scan (noted with the reason, not deferred; the plan's "checks as usual" for a
  models/glimmer-only diff is the set above).

## The card A/B (the manager's; none run here - the cards serve other work)

1. **mangonel, the plan's A/B - TP4 vs TP2 x 2 on the 4 x T4 box**: the config's "layout" key,
   "mangonel-tp4" vs "mangonel-tp2x2" (or the empty layout - exec::choose's TP2 x 2 on the 2+2 facts).
   Decode 1/2/4 rows + 8K/32K reads, greedy, clock-locked (PERF-6), interleaved (tools/maya_bench.py's
   --compare under tools/gate/run.py --gate G3; the rows are tools/glimmer/card_rows.py's
   g3_tp4_q4k / g3_tp2x2_q4k - the first rows become the family's floors, D-011). What to watch: the
   plan's ~104 collectives a step crossing the sockets - booked above as 832 cross-socket push pairs a
   step under TP4 (every one the bounce) vs 104 within-pair collectives + one hand-off boundary (two
   destinations x one fused transfer) under TP2 x 2 - and the decode tok/s the layout change buys
   (GR11's answer; the plan's ESTIMATE ~30 solo / ~55-60 pipelined for TP2 x 2).
2. **On-card parity (the CUDA build's own test run)**: glimmer_model_test / glimmer_layout_test /
   glimmer_kv_tier_test on the cards (the CUDA build registers them; the device kernels' run is the
   manager's batch) - TP2 x 2 / TP4 / layer-split logits against the goldens at the family's bars on
   real cards, and the hand-off's fused payload on real device memory.
3. **glm_tp.cu's group sum**: against the CPU twin's bits (the order is fixed, so the bits must match -
   the Comm's member-order invariant) and timed against ik2's (the plan's all-reduce figures: ~15 us a
   pair, ~40 us across sockets - glm_tp.cu:9-11's own owed line).
4. **The hand-off on the box**: the bounce hand-off (card 1 -> cards 2, 3 across the sockets) timed
   against the peer hand-off within a pair - the fused payload's one transfer per destination, and the
   null-stream push/complete's cost at the step's width (m x 6,656 x 4 B, 26 KB at width 1 to 426 KB at
   width 16 - ref/UPSTREAM-glimmer.md:370-373).
5. **The hand-off under streams** (after technique 1 / P9 gives the walk per-card streams): the push
   ordering on the source's stream and the complete's event wait - the engine-side wiring glm_tp_comm.hpp
   and glm_handoff.hpp both name as not theirs.

## Open questions

1. **The "fuse each layer's partial sums into one transfer" clause** - my reading is above (the fused
   hand-off payload + the booked within-pair per-layer shape). If the manager meant the all-reduce
   protocol's small-message shape (technique 7's (iii) - in-kernel sync, upstream's chunked-kernel case,
   ref/UPSTREAM-glimmer.md:344-350), that is a protocol change the fake-card bookings would need to
   re-pin; the plan's own ranking defers it to "only if (i)+(ii) measure short on the box".
2. **docs/TOPOLOGY.md** - the plan cites it for mangonel's 2+2 facts ("cards 2+2 across sockets, P2P
   only within 0-1 / 2-3"); the file is not in this worktree and not in the git history (git ls-files
   and git log --all find no such path). The facts used throughout are glm_place_test's mangonel()
   fixture (4 x T4 15 GiB, NUMA 0,0,1,1, P2P within the pairs at 10 GB/s, host 5 GB/s) - the same
   facts exec's choose_test boxes carry. If TOPOLOGY.md exists elsewhere with different figures, the
   bookings' constants (the 832 push pairs, the link kinds) want a re-check.
3. **The hand-off's device-side ordering on a real box** - push/complete on the null stream rely on the
   null-stream path's per-entry device sync; with per-card streams the push orders on the source's
   stream and the complete becomes the event wait (the engine's / P9's wiring, named in both headers).
   Card item 5 above is where it shows.
4. **The served default** - mangonel-tp2x2 is already the row's default and exec::choose's answer on
   the 2+2 facts, so "make the 4-card layout TP2 x 2" needed no default change; if the manager wants
   TP4 served until G3 measures, that is a row flip (glm_place.hpp's is_default), not code.

## Run-rule disclosures

- Worktree containment: every read, list and write inside this worktree; the only paths outside are the
  two the brief itself names - the HIP check's toolchain arguments and the CUDA compiler - used exactly
  as given. No /tmp, no /opt/llm, no other /data/llm folder.
- No GPU work: no CUDA/HIP test binary run, no engine, no nvidia-smi; the CUDA build is compile-only
  (no device present, arch named on the command line); the cards' work is listed above, not run.
- Relative paths for every command except the brief's own toolchain arguments; scratch/ for every temp
  file, log and build dir; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents; no questions
  asked; git add by name, never -A (the -f past the shared exclude for the new header and this report,
  the house pattern - models/* and REPORT-*.md are excluded); no Co-Authored-By / Claude-Session /
  Assisted-by lines; nothing pushed.
- Tests run one at a time, only the modules the plan names (the fake-card TP / layout / place tests)
  plus the two regression modules that exercise the changed walk (glimmer_model_test,
  glimmer_kv_tier_test).
- Two run interruptions (host moves) during the checks: the HIP check was re-run to completion (its log
  is the re-run's) and the CUDA build finished before its tool call was cut (its log carries all 60
  steps); both are disclosed above with their logs.