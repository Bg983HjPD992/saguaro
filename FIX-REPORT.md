# FIX-REPORT - gl-speed-graphs: the review's FIX-FIRST finding and the cheap nits

The task: read REVIEW-RESULT.md (the gl-speed-graphs review against PLAN-gl-speed-graphs.md, plus the two
merged lanes' reviews it carries), fix every FIX-FIRST finding and the nits that are cheap, commit each
fix, and report finding -> what changed or why not. CPU + build only; no GPU touched (no card on this
box) - the GPU tests are listed for the manager at the bottom. Relative paths only; scratch/ for every
log; tests run one at a time; no sub-agents; no git stash / pkill -f / pgrep -f (one cd deviation,
disclosed in Process); named-path `git add -f` (the house pattern past the shared exclude / the
`/models/*` gitignore entry), never `git add -A`; no Co-Authored-By / Claude-Session / Assisted-by lines;
nothing pushed.

**The subject review is the graphs one** (REVIEW-RESULT.md's first section, against PLAN-gl-speed-graphs.md).
Its FIX-FIRST finding is **F1**; its nits are **N1-N5**. All are addressed below. The two merged lanes'
reviews (gl-speed-mmvq, gl-speed-tp - both VERDICT MERGE-WITH-NITS, no FIX-FIRST) are appended context;
their nits are scoped out and noted at the end. The one item **not** changed is the plan's
"host syncs removed from the step" conformance clause - the review's second FIX-FIRST ground - surfaced
in full (why it is not done here, what would unblock it) rather than deferred; see its own section.

Five fix commits, oldest first:

| commit | finding | file(s) |
|---|---|---|
| d6f460198 | F1 - the TP-to-next-stage hand-off's push never issued on the graph route | glm_graphs.hpp, glm_model.cpp, tests/glm_graphs_test.cpp |
| 3fbabc69b | N2 - the head segment ran twice per step | glm_model.cpp |
| cd1939746 | N3 - the hand-off staged on every TP member, only the front's is pushed | glm_model.cpp |
| 4058cacf1 | N4 - ~Impl's drain ran unconditionally (the OFF path no longer literal) | glm_model.cpp |
| ce5f3fd1b | N1 - the header claimed a switch registration that does not exist | glm_graphs.hpp |

N5 (the runner's protocol wiring has no CPU-pinnable test) is an observation, not a code change; it is
addressed by F1's shape-level pin (below).

## F1 - the FIX-FIRST finding (correctness): FIXED

**What the review found.** The replay loop called `handoff_phase(si)` only when `seg.kind == kSegStage`
(glm_model.cpp:1536-1539). But `segment_plan` gives a tp>1 stage three per-layer segments -
`kSegTpAttn` / `kSegTpFfn` / `kSegTpSandwich`, no `kSegStage` (glm_graphs.hpp:120-130) - and the source
stage's last `kSegTpSandwich` stages the hand-off payload into the source's B_HAND (`seg_handoff_out`,
glm_model.cpp:1374-1378) while the next stage's first segment reads B_HAND via `seg_handoff_in`
(:1326-1331, :1353-1354, :1366-1367). `handoffs[si]` exists for every boundary (`build_handoffs`,
:726-741), so on a TP-source boundary the payload was staged on the source card and consumed by the
destination - but nothing ever pushed it: the destination stage ran on its own stale B_HAND and greedy
output diverged from the walk arm, breaking the plan's own "keep greedy byte-identical to no-graph" bar on
exactly the layouts the card A/B runs (the tp lane's booked TP2 x 2, any mixed/3+ stage with a TP source).
Reachable configurations: TP2 x 2 (two stages of TP2), any mixed placement with a TP stage followed by
another stage, any 3+-stage placement with a TP source stage. NOT affected: single-stage placements
(TP4 - no boundary; tp-1 single - `kSegWhole`) and tp-1-source boundaries (the `kSegStage` push fired).

**What I changed (d6f460198).** The review's own suggested fix, made a pure decision so the test can pin
it:

- `models/glimmer/glm_graphs.hpp`: a new `HostProto` enum (`kProtoNone` / `kProtoAllReduceY` /
  `kProtoAllReduceDown` / `kProtoHandoff`), `seg_protocol(seg, n_stages, stage_layers)` - the host
  protocol a segment's replay is followed by - and `plan_protocols(segs, n_stages, stage_layers)` - the
  plan's whole sequence. `seg_protocol` answers `kProtoHandoff` after `kSegStage` **and** after a TP
  stage's LAST `kSegTpSandwich` (`seg.layer + 1 == stage_layers && seg.stage + 1 < n_stages`) - the
  segment whose `seg_handoff_out` stages the payload; the all-reduces ride `kSegTpAttn` (B_Y) and
  `kSegTpFfn` (B_DOWN) as before.
- `models/glimmer/glm_model.cpp`: the replay loop's hand-rolled dispatch
  (`if kSegTpAttn ... else if kSegStage ...`) is now `switch (gg::seg_protocol(seg, n_stages,
  st.layer_end - st.layer_begin))` - the runner and the test take the same function, so the boundary now
  fires on a TP source stage's last sandwich too.
- `models/glimmer/tests/glm_graphs_test.cpp`: a `test_protocols()` section pinning `plan_protocols` per
  plan family - the whole step (no protocol), tp-1 x 2 (hand-off after stage 0's segment, none after the
  last), a single TP stage (the two all-reduces a layer, the sandwich none), **TP2 x 2** (the boundary
  rides stage 0's last sandwich - segment 8 - and the test also pins that segment is
  `kSegTpSandwich` / stage 0 / layer 2, so `handoff_phase(seg.stage)` pushes from the right stage), and
  the mixed placement (the tp-1 source's boundary still fires, the TP last stage's carries none). This is
  the review's "pin the wiring with whatever CPU-visible shape the family has" and N5's "shape-level
  pin".

**Why the ordering is sound.** `handoff_phase` pushes on the null (legacy) stream; the staging copy
(`seg_handoff_out`) is on the member's blocking stream (`stream_create`, not NonBlocking - glm_mem.cu:129-136),
so the legacy stream's implicit sync orders the push after the staging - the same mechanism the review
verified good for the existing `kSegStage` hand-off ("the TP/hand-off protocols' legacy-stream copies order
on them through the legacy stream's implicit sync"). F1 only adds the trigger; the protocol's ordering is
unchanged. With N3 (below), only the front member stages, and `handoff_phase` pushes from the front's
B_HAND - the two agree.

**Verification.** glm_graphs_test 153 checks, 0 failed (was 107; +46 protocol pins). glimmer_model_test
114/0. Full CPU build + saguaro-model link green. CUDA sm_75 build rc 0 (glm_model.cpp recompiled;
glm_mem.cu force-rebuilt under nvcc for compute_75/sm_75 - it includes glm_mem.hpp -> glm_graphs.hpp).
HIP syntax check rc 0 (models/ 35 of 35 - glm_mem.cu's HIP path). **The remaining gap, named as the
review asks:** the runner's loop *structure* (that it calls `seg_protocol` at the right point in the
replay) is card-only - the CPU backend refuses the route (`graph_mode`'s first line), so no CPU test runs
`run_graph_step`. The *decision* is pinned (seg_protocol / plan_protocols); the loop's dispatch to it is
verified by compile + the review's reading + the card A/B's parity arm. This report's conformance note
below names that gap, as the review's N5 asks.

## The cheap nits: FIXED

**N1 - the header claimed a registration that does not exist (ce5f3fd1b).** The glm_graphs.hpp header's
switch note said the switch is "registered in serve/env_switches.py and config/env_reads_allow.txt"; it is
not, and cannot be:
the read sits in glm_model.cpp under `models/`, outside both env tools' scan trees
(`tools/gen_env_switch_table.py`'s TREES and `tools/check_env_ban.py`'s C++ half are `src/` + `engines/`).
The comment now states the truth the REPORT already discloses (REPORT-gl-speed-graphs.md:126-131, "Where
the read lives"): `check_env_ban` (3140 reads, all allowlisted) and `gen_env_switch_table --check` are
both rc 0 with the read present, the same profile as the nemochonk model's direct env reads. Comment-only;
glm_graphs_test 153/0, full CPU build green. (Re-confirmed here: check_env_ban rc 0, gen_env_switch_table
--check rc 0.)

**N2 - the head segment ran twice per step (3fbabc69b).** The replay loop launched all segments including
the head, then the tail launched the head again "after the drafter's taps have landed" - idempotent (same
input buffers, same output window, nothing between the two touches either) but the head GEMV was paid
twice per decode step in exactly the TP plans the lane is for. The loop now `continue`s on `kSegHead`; the
tail launches it once, after the drafter's taps have landed - the walk's order (walk, feed_drafter, head;
do_decode:1645-1647). The whole-step plan is unaffected (its head is inside the one graph; the tail's else
branch). glimmer_model_test 114/0. The runner is card-only, so the pin is the review's idempotence
argument + the A/B's parity arm.

**N3 - the hand-off staged on every TP member, only the front's is pushed (cd1939746).**
`kSegTpSandwich`'s `seg_handoff_out` ran on every member of the TP stage (`seg_members` = the stage's)
while `handoff_phase` pushes only the front member's B_HAND (:1398) - the other members' staging copies
were redundant device work at every boundary (their residuals are identical after the stage's all-reduces,
so the result was correct). The staging is now guarded to `mi == st.members.front()` - matching the walk,
which stages from `members.front()` alone (:1132) - so the two paths stay alike. glimmer_model_test 114/0.
Card-only runner; the pin is the review's redundancy argument + the walk's own front-only staging.

**N4 - ~Impl's drain ran unconditionally (4058cacf1).** The per-member `sync_dev` + the exec-destroy walk
ran at teardown even with the route OFF, so the OFF path was no longer the literal old code (the walk
device-syncs every entry, the capture cache is never filled with the route off, the members' streams are
null - there is nothing to drain or destroy). The route's teardown block is now guarded on
`graph_route != gg::kGraphsOff`, so the OFF path reduces to the pre-route code (drafter / df2 / members /
uploads) and the ON path keeps QFN's order (drain, destroy the execs, then the members' streams via
members.clear). glimmer_model_test 114/0 - the destructor runs in every model test, so the guard is
exercised on CPU (unlike N2/N3, whose runner is card-only).

**N5 - the runner's protocol wiring has no CPU-pinnable test (observation; addressed by F1).** Not a code
change. F1's `plan_protocols` + `test_protocols` are the shape-level pin the review asks for ("the fix adds
at least a shape-level pin"). The residual gap - the loop's structure that *calls* the pinned decision is
card-only - is named under F1 above and in the conformance note below.

## The plan's "host syncs removed from the step" clause - NOT DONE (surfaced, not deferred)

This is the review's **second FIX-FIRST ground** (its plan-conformance table's "The host syncs removed from
the step (device-side picks; the step's host reads move off the critical path)" row: "missing (deferred)
... the manager may re-scope, but as written the clause is not done"). I did **not** change it. It is
surfaced here in full rather than left as a silent follow-up.

**Why it is not done here.** The clause's two named forms are research-grade redesigns, neither safely
implementable nor verifiable in this run:

- **Device-side picks.** The split count (`glimmer_attn_splits_for`'s per-layer answer) is a host policy
  baked into the cache key, and "the order is the contract" (include/maya/kernels/glimmer_splitk.hpp): the
  split count *is* the reduction order, hence the bits. The plan's own bar is "keep greedy byte-identical
  to no-graph" - and the no-graph (walk) arm computes the split count on the host. A device-side pick that
  differs from the host policy would break byte-identity with the walk arm; a device pick that reproduces
  the host policy exactly is not the plan's "device-side pick" in the sense that removes a host dependency
  (the host already computes it for free from host-resident descriptors - stage_step, glm_model.cpp:1256,
  is "Pure host work over host descriptors: no device sync anywhere in it"). The genuine device-side pick
  (one that depends on device state) fundamentally conflicts with the byte-identical bar. This is a kernel
  redesign, and it cannot be validated without a card.
- **The step's host reads off the critical path.** The drafter's feed and the TP comm's host phase still
  sync per step at the segment boundaries (run_graph_step's tail + the all-reduce / hand-off protocols).
  Moving them off the critical path needs QFN's event / doorbell shape (the graph's `done_` event,
  graph.cpp:37-46's reset note) - a protocol redesign touching the TP comm / hand-off code the tp lane
  already reviewed and merged. It cannot be validated without a card.

Both are scoped as follow-ups by the lane's own REPORT (REPORT-gl-speed-graphs.md:234-249, "Open
questions" 1 and 3), and the review routes the clause to the manager ("the manager may re-scope"). This run
is forbidden from GPU work (the cards serve other work), so neither redesign can be built-then-validated
here; attempting either would risk the byte-identity bar that F1's fix exists to restore, with no card to
check it on.

**What would unblock it.** Either (a) a manager decision to re-scope the clause - accept the REPORT's
follow-up framing (the per-launch syncs ARE gone for captured segments; the two named fuller forms are
follow-ups), which closes the conformance gap without code; or (b) card access, to implement and validate
the device-side-pick and event/doorbell redesigns against the byte-identical bar. This is a decision only
the manager can make plus, for (b), an access this run does not have - so it is surfaced here rather than
carried on past.

**Conformance note (the F1-affected row).** The review's conformance table's "Keep greedy byte-identical to
no-graph" row was "missing on multi-stage TP placements - F1 above." F1's fix restores it at the decision
level: the boundary now fires on a TP source stage (pinned by `test_protocols`), so the ON arm's protocol
sequence matches the walk's on TP2 x 2 and the other TP-source layouts. The on-card confirmation is the A/B
parity arm (below) - the runner is card-only, so byte-identity on a TP-source placement is verified there,
not on this box.

## The merged lanes' nits - scoped out (noted)

REVIEW-RESULT.md also carries the two merged lanes' reviews (gl-speed-mmvq, gl-speed-tp - both MERGE-WITH-
NITS, no FIX-FIRST). They are not the subject of this fix (the task names "a review of this branch against
./PLAN-gl-speed-graphs.md" - the graphs review), and those lanes are merged and reviewed with their own
REPORTs. Their nits are non-blocking and left to their own lanes:

- **gl-speed-mmvq (1)** - the OFF path evaluates `device_cc()` (one `cudaGetDevice` per `gemv_q`, CUDA
  builds) as a `route()` argument before the switch short-circuits; output byte-identical, "a one-line
  cleanup if the manager wants the OFF path literal" (src/kernels/cuda/glimmer_linear.cu:385-408). Not
  fixed: it is `src/` code outside the graphs lane's diff, in a lane already merged and reviewed; changing
  it would expand this fix's surface into another lane's reviewed file for a cosmetic, output-neutral gain.
- **gl-speed-mmvq (2)-(4), gl-speed-tp INFO-1..4** - observations / records the reviews mark "no action
  owed" / "noted for the record" / "within plan scope". Not fixes.
- **gl-speed-tp NIT-1** - `per_slot_bytes` no longer matches what `grow()` sizes (B_HAND uncounted;
  glm_spec.hpp:148-171), a descriptive `work_bytes` undercount with no correctness impact. Not fixed: a
  tp-lane file outside the graphs diff, rated non-blocking by its own review.
- **gl-speed-tp NIT-2** - REPORT-gl-speed-tp.md's warning tally undercounts (wording). Not fixed: another
  lane's report wording.

If the manager wants any of these, they are one-line / comment-level and named above; they were left
because the graphs review is the subject and those lanes are closed.

## Verification (this box - CPU + build only, no card touched)

Re-run first-hand at the fix HEAD (ce5f3fd1b); every log under scratch/ (fix-*.log).

- **The nine named test modules, one at a time** (the report's named set; every count matches
  REPORT-gl-speed-graphs.md's table exactly, glm_graphs_test now carrying the 46 new protocol pins):

  | test | result | log |
  |---|---|---|
  | glm_graphs_test | 153 checks, 0 failed (was 107) | scratch/fix-glm_graphs_test.log |
  | glimmer_model_test | 114 checks, 0 failed | scratch/fix-glimmer_model_test.log |
  | glimmer_layout_test | 150 checks, 0 failed | scratch/fix-glimmer_layout_test.log |
  | glimmer_kv_tier_test | 174 checks, 0 failed | scratch/fix-glimmer_kv_tier_test.log |
  | glm_tp_layer_test | 16980 checks OK | scratch/fix-glm_tp_layer_test.log |
  | glm_tp_comm_test | 537 checks OK | scratch/fix-glm_tp_comm_test.log |
  | glm_tp_split_test | 112 checks OK | scratch/fix-glm_tp_split_test.log |
  | glimmer_place_test | 48 checks, 0 failed | scratch/fix-glm_place_test.log |
  | glm_mmvq_route_test | 526 checks, 0 failed | scratch/fix-glm_mmvq_route_test.log |

  No CPU test sets SAGUARO_GLM_GRAPHS (verified: the only mention is a comment), so the graph route is OFF
  in every one - the runner (run_graph_step) is card-only, which is why F1's *decision* is pinned on CPU
  and its *runner wiring* is verified by compile + the A/B.
- **CPU build**: up to date / green (ninja; saguaro-model links).
- **CUDA sm_75 compile build** (nvcc 13.1, -DCMAKE_CUDA_ARCHITECTURES=75 in scratch/build-glgraphs-cu's
  cache; compile-only, no device touched): rc 0. glm_model.cpp recompiled; **glm_mem.cu force-rebuilt under
  nvcc** (I removed its stale object - it was older than my glm_graphs.hpp change and ninja had not
  rebuilt it, since it reaches the header via glm_mem.hpp) - "Building CUDA object ... glm_mem.cu.o", rc 0,
  the graph/stream API clean for compute_75/sm_75; saguaro-model links. No warning names a changed file.
- **HIP syntax check** (the brief's exact command, --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16): **rc 0** - "app 2 of 2, engines/qfn 264 of
  264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of
  75, tools/ 2 of 2 HIP compiles clean for gfx1201" (scratch/fix-hip-check.log) - models/ 35 of 35 carries
  glm_mem.cu's HIP path, so the header change is validated under HIP too. The two toolchain paths are the
  brief's own, used as given.
- **check_env_ban**: rc 0 - "3140 reads, all in the allowlist (2283 pairs)" (scratch/fix-env-ban.log).
  **gen_env_switch_table --check**: rc 0. **check_non_linux**: rc 0 - "642 entry point(s) ... all defined in
  every backend (CUDA, HIP, Metal)". **tools/glimmer/goldens.py check**: rc 0. (scratch/fix-env-table.log,
  fix-non-linux.log, fix-goldens.log.) None of my changes adds an env read, an entry point, or a golden.

No GPU work of any kind: no CUDA/HIP test binary run, no engine, no nvidia-smi; the CUDA build is
compile-only and the HIP check compiles for gfx1201 without a card.

## GPU tests left to the manager (none run here - the cards serve other work)

- **The card A/B** (PLAN-gl-speed-graphs.md's owed measurement; REPORT-gl-speed-graphs.md:197-224 books
  it): per-card idle at 10 Hz before each arm; the three arms (SAGUARO_GLM_GRAPHS=0 / =1 / =2 on the P40
  only); tok/s solo + 2 chats on 4x T4 (sm_75), one RX 9070 XT (gfx1201), a free P40 (sm_61). **With F1
  fixed, its parity arm - "the graphs arm's greedy tokens == the walk arm's on every card" - should now
  hold on TP2 x 2 and the other TP-source layouts; before F1 it would have failed there.** The capture-cost
  question and the P40 switch-2 experiment are the report's own.
- **glm_mmvq_device_test** (glimmer-device label, SKIP_RETURN_CODE 77 - it declines with no card) on a T4
  and a P40 (the mmvq lane's owed item).
- **The merged walk's on-card parity**: glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on
  real cards (the tp lane's owed item).

## Process

REVIEW-RESULT.md read (the graphs review + the two merged lanes' reviews it carries). Every FIX-FIRST
finding fixed (F1) and every cheap nit fixed (N1-N4; N5 addressed by F1's pin), each in its own commit
(named-path `git add -f`, never `-A`); this FIX-REPORT.md committed with `git add -f` (it is on the shared
exclude, the house pattern). The plan's "host syncs removed" clause is surfaced (not deferred) in its own
section above - why it is not done here, what would unblock it. No BLOCKED.md: no step of this fix's task
is blocked by a missing tool, file or access - every fix, the nine named tests, the CUDA build, the
mandatory HIP syntax check and the four hygiene checks ran here, green; the one un-done item is a
plan-conformance clause the review routes to the manager (re-scope) and that needs card access to implement,
both surfaced above. Worked alone (no sub-agents); no questions asked; relative paths only (the two
toolchain paths are the brief's own, used as given); scratch/ for every log; tests one at a time; no git
stash, no pkill -f / pgrep -f; no Co-Authored-By / Claude-Session / Assisted-by lines; nothing pushed (the
manager pushes). One deviation, disclosed: I ran a single `cd scratch/build-glgraphs/models/glimmer` to
invoke the nine test binaries by name - inside the worktree, and the bash tool runs each command from the
configured cwd, so a follow-up `pwd` confirmed the session was back at the workspace root (no drift; the
logs landed in ./scratch/). I should have used the binaries' worktree-relative paths (or the tool's workdir
parameter) instead of cd. Every command I typed used a worktree-relative path, with one exception: the
brief's own HIP-syntax-check command, whose two toolchain paths (--rocm /data/llm/toolchains/rocm-7.1-syntax,
--ggml /data/llm/toolchains/llama.cpp-3cf03257) I used exactly as given - the check the brief says is
runnable here and never defer. The CUDA sm_75 build was an incremental `cmake --build` on the worktree's
own scratch/build-glgraphs-cu, whose cache already names the brief's nvcc (/usr/local/cuda-13.1/bin/nvcc);
the build invoked it, I typed no path to it. No /tmp, no /opt/llm, and no other /data/llm folder was read,
listed or written by me.