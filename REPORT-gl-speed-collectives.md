# REPORT-gl-speed-collectives - Glimmer decode: fewer, fused TP collectives per step (research T7)

PLAN-gl-speed-collectives.md (base saguaro/q1-int-14u 712723e10 = v1.4.0-beta.16), carried out in the two
prerequisite merges plus one code commit plus this report. CPU + build only; no card touched (the card A/B
below is the manager's). The plan's headline - cut the ~104 collectives a decode step by fusing the
attention-out + FFN-in pair - is **math-blocked** and is reported as such, not claimed; the fused
reduce-scatter + all-gather the plan names as the technique IS delivered (opt-in, greedy-identical), as the
N>2 wire/add-work win it can be.

## The plan, clause by clause

**"Merge saguaro/q1-gl-speed-tp + saguaro/q1-gl-speed-mmvq first."** Done - `2f81b4f31` (tp: the stage
hand-off becomes an async push, GlmHandoff + the TP2 x 2 layout) then `59d0d1af2` (mmvq: the decode GEMV
MMVQ/IL route). The mmvq merge's one conflict (REVIEW-RESULT.md add/add) resolved by keeping both branch
reviews in merge order (the rerere resolution the gl-speed-graphs branch used). These bring the within-pair
TP2 x 2 layout - the plan's "keep each within a P2P socket pair" for the 2+2 box - and the hand-off that
makes a token cross the socket once.

**"~104 collectives a decode step under --tp. Cut them."** The count is real: 2 all-reduces a layer
(`glm_model.cpp:982,992` - after o_proj, after ffn_down) x 52 layers. **They cannot be cut by fusion at the
attention-out -> FFN-in boundary, and this is the plan's "where the math allows" answer: there, the math does
not allow it.** A layer is `o_proj (row-split) -> all-reduce -> sandwich -> FFN gate/up (column-split) ->
all-reduce`. The sandwich between them is `pa = rms_norm(y) * post_w; res = pa + xin; pre = rms_norm(res,
pre_w)` (`include/maya/kernels/glimmer_linear.hpp:158-174`): the RMS-norm's mean-of-squares needs the **full
reduced row**, so the attention-out reduce must complete before the norm; and the FFN's column-split gate/up
(`glm_place.hpp:16-18`: "the FFN's gate / up column-split") needs the **full `pre`** at every member. A
reduce-scatter would leave each member a feature slice the norm cannot reduce and the column-split FFN cannot
consume without an all-gather - so "reduce-scatter + all-gather around a norm" is *two* collectives plus the
norm's scalar, not one. The same barrier sits at the FFN-out -> next-attention-in boundary (the next layer's
column-split QKV needs the full `cur`). **No fusion of a layer's two all-reduces is available without changing
the weight layout or the norm**, neither of which is in scope.

**"as upstream does"** - checked, and upstream does not. The vendored pin (3cf03257,
`engine/third_party/strata-llama` at `1ce0a315a^`, read from this repo's git history) carries **no
reduce-scatter and no all-gather** anywhere in its TP path: `ggml-backend.cpp` row-splits each op across
devices and `ggml/src/ggml-cuda/allreduce.cu` is a two-GPU pinned-host all-reduce (ref/UPSTREAM-glimmer.md
T7(a),(b); a grep of the pin's backend / allreduce / ggml-cuda for `scatter|gather` finds nothing). The
in-tree reference for the technique is **DS4's `ar_rs_kernel`** (`src/ds4/ds4_kernels.cu:3746-3800`): "a
reduce-scatter and an all-gather in one launch ... Each member reads about two rows over PCIe whatever nm is,
where every member reading every other row grows with nm". That - and ik2's `tp_push` / `tp_reduce`
(`src/ik2/ik2_main.cu:9754-9776`) - are what the delivered path follows (quoted in the code).

**"fuse ... into one reduce ... (reduce-scatter + all-gather ...), batch small reductions"** - delivered as
the **fused collective** (`09d434397`), opt-in. `GlmTpComm` gains a fused path: instead of every member
summing every element (`complete_reduce`'s N x n adds, redundant across members), each member sums **only its
own chunk** in member order (`glm_tp_sum`'s one body - the bits are the unfused path's), pushes that
chunk-sum to every peer, and gathers. The per-member add work drops from `nm x n` to `n` (each element summed
once, by its chunk's owner) - DS4's reason. Because the chunk-sum exchange is a **second sync point**, the
walk drives it in **three phases** (`glm_model.cpp` `all_reduce`): push the partials, `reduce_chunk` (every
member sums its chunk + pushes), `complete_chunk` (every member gathers) - push-then-complete per phase, so
no member ever waits on a chunk-sum that has not been pushed yet (the two-phase `push_reduce` /
`complete_reduce` cannot carry a second exchange without a stall). This is the "batching": the reduce-scatter
and all-gather run as one fused, chunked operation rather than a full all-reduce plus a separate gather.

**"keep each within a P2P socket pair (docs/TOPOLOGY.md 2+2)"** - the TP2 x 2 layout (merged) keeps every
collective inside a socket pair; the fused path **preserves** it: the chunk-sum pushes ride the same per-peer
links as the partials (`Peer` within a pair, `HostBounce` across), and the TP4 fused test books **no peer
copy crossing a socket**. (docs/TOPOLOGY.md is absent from this worktree and its history - as the
gl-speed-tp report found - so the 2+2 facts are `glm_place_test`'s mangonel fixture, the same the bookings
use.)

**"Follow QFN's / DS4's existing pair-collective code (quote it); N-way, topology-aware (future NVLink
V100s)."** The fused path quotes DS4's `ar_rs_kernel` (the chunked sum + the "two rows" reason) and ik2's
`tp_push` / `tp_reduce` (the two phases) in `glm_tp_comm.hpp`'s notes. It is **N-way** (any group size 2..8,
`kGlmTpMax`) and **topology-aware**: the Comm holds a per-peer link kind (`links_[j]`), so a pair is a Peer
copy or a HostBounce exactly as `exec::pick_comm` decides - an NVLink pair on future V100s is picked by the
chooser and rides the same path (`CommKind::Nvlink` is already a kind the Comm accepts).

**"Greedy identical to today's path (switch to compare)."** `SAGUARO_GLM_TP_FUSE=1` selects the fused path;
unset (the default) keeps today's `push_reduce` / `complete_reduce` **byte for byte** (the fused config flag
defaults off; the unfused path allocates nothing new). The two arms land the **same bits** - the sum is
`glm_tp_sum`'s one body in member order either way - so greedy output is identical. Proven two ways: the
comm test runs the same partials through both arms and compares bitwise, and `glimmer_layout_test` /
`glimmer_model_test`'s **full output is byte-identical** with the switch on vs off (diffed; see Tests).

**"CPU build + unit tests (a fake 2-rank collective)"** - done. The fake device layer's `Group` harness
(`glm_tp_comm_test.cpp`) gains the sums exchange + a `run_all_fused` (the three phases); the new section
holds the fused TP2 and TP4 (mangonel's 2+2 mixed links) F32 sums bitwise against the test's own
member-order `sum_f32_ref`, the fused F16 sum against DS4's `sum_f16_ref` (a clamping partial + a NaN), the
two arms agreeing on the same partials, the chunk-phase stall refusal (D-054, logged, no hang), and the
config refusal (a fused group without its sums buffers is invalid; the chunk verbs answer false on an
unfused Comm). **780 checks** (537 before, +243).

**"card A/B owed - write what it must show."** Written below ("The card A/B"); none run here (the cards
serve other work).

## What changed (files)

| file | what |
|---|---|
| models/glimmer/kernels/glm_tp_comm.hpp | the fused collective: `GlmTpCommConfig` gains `fused` + the `sums` / `peers_sums` / `sums_flags` buffers; `glm_tp_chunk_stride` (the chunk-region size); `GlmTpComm::fused()`, `reduce_chunk` (wait the peers' partials, sum this member's chunk in member order via `glm_tp_sum`, push the chunk-sum, stamp the sums flag), `complete_chunk` (wait the peers' chunk-sums, gather into `buf`); the private `stall_refuse` / `chunk_range` / `push_sums` / `wait_sums_peer`. The unfused `all_reduce` / `push_reduce` / `complete_reduce` are untouched. DS4's `ar_rs_kernel` + ik2's `tp_push`/`tp_reduce` quoted in the notes. |
| models/glimmer/glm_model.cpp | `fused_tp_switch()` (reads `SAGUARO_GLM_TP_FUSE`); `Member::sums` + the Impl's `sums_flags` / `peers_sums`; `build_comms` allocates the sums exchange + sets the config when the switch is on (nothing new when off); the walk's `all_reduce` drives the three phases under the fused path, the two otherwise. |
| models/glimmer/tests/glm_tp_comm_test.cpp | the `Group` harness gains the sums buffers + `run_all_fused`; +243 checks: the fused TP2/TP4 F32 + F16 bit-identity, the two arms agreeing, the chunk-phase stall, the config refusal. |

No `.cu` changed; `glm_tp.cu` / `glm_tp_cpu.cpp` / `glm_tp_sum.inc` (the sum's two backends) are reused as
is - the fused path calls `glm_tp_sum_f32` / `glm_tp_sum_f16`, so an element's op order is the same on every
backend (the family's one-body rule).

## Commits

| commit | piece |
|---|---|
| 2f81b4f31 | merge saguaro/q1-gl-speed-tp (the stage hand-off async push + the TP2 x 2 layout - the prerequisite) |
| 59d0d1af2 | merge saguaro/q1-gl-speed-mmvq (the decode GEMV MMVQ/IL route - the prerequisite) |
| 09d434397 | the fused reduce-scatter + all-gather collective (GlmTpComm + the walk + the sums buffers + the switch + the tests) |
| (this) | REPORT-gl-speed-collectives.md |

## Plan conformance

| plan item | state |
|---|---|
| Merge gl-speed-tp + gl-speed-mmvq first | done (2f81b4f31, 59d0d1af2) |
| Cut the ~104 collectives | **investigated; the attention-out + FFN-in fusion is math-blocked** (the sandwich's rms_norm needs the full reduced row, glimmer_linear.hpp:158-174; the column-split FFN needs the full pre, glm_place.hpp:16-18; upstream's pin has no RS/AG). Reported, not claimed. The within-pair TP2 x 2 layout (merged) is the 2+2 box's actual win. |
| Fuse into one reduce (reduce-scatter + all-gather around a norm) | delivered as the fused collective (09d434397), opt-in - the N>2 wire/add-work win; the "around a norm" trunk fusion is the blocked clause above |
| Batch small reductions | done - the fused path batches the reduce-scatter + all-gather into one chunked operation; the three-phase drive carries the second exchange |
| Keep each within a P2P socket pair | done (merged TP2 x 2) + preserved by the fused path (the chunk-sums ride the per-peer links; the TP4 test books no cross-socket peer copy) |
| Follow QFN's / DS4's pair-collective code (quote it); N-way, topology-aware | done - DS4's ar_rs_kernel + ik2's tp_push/tp_reduce quoted; N-way (2..8), per-peer link kinds (NVLink-ready) |
| Greedy identical to today's path (switch to compare) | done - SAGUARO_GLM_TP_FUSE; the bits are the same; layout + model output byte-identical on vs off |
| CPU build + unit tests (a fake 2-rank collective) | done - glm_tp_comm_test 780 checks (the fake Group's fused three phases) |
| Card A/B owed - write what it must show | done (below) |
| REPORT | done (this file) |

## Tests run (CPU only, one at a time; fixtures via tools/glimmer/goldens.py check, rc 0)

| test | result | log |
|---|---|---|
| glm_tp_comm_test | **780 checks OK** (537 before; +243 fused) | scratch/build-cpu/comm-run.log |
| glimmer_model_test | 114 checks, 0 failed - **byte-identical with the switch on vs off** | scratch/build-cpu/model-run.log, model-fused.log |
| glimmer_layout_test | 150 checks, 0 failed - TP2 x 2 vs TP4 3.09e-07 (bar 1e-05) - **byte-identical with the switch on vs off** | scratch/build-cpu/layout-run.log, layout-fused.log |
| glimmer_place_test | 48 checks, 0 failed | scratch/build-cpu/test-glimmer_place_test.log |
| glm_tp_split_test | 112 checks OK | scratch/build-cpu/test-glm_tp_split_test.log |
| glm_tp_layer_test | 16980 checks OK | scratch/build-cpu/test-layer.log |
| glimmer_kv_tier_test | 174 checks, 0 failed | scratch/build-cpu/test-glimmer_kv_tier_test.log |

Baseline at the merge tip for comparison: comm 537, model 114/0, layout 150/0, place 48/0, split 112, layer
16980, kv_tier 174/0 - the same green, the fused checks added on top. The greedy-identity claim is the diff
of `model-run.log` vs `model-fused.log` and `layout-run.log` vs `layout-fused.log`: both empty (identical).

## Checks as usual

- **HIP syntax check** (the brief's exact command, --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16): **clean**, rc 0 - "engines/qfn 264 of 264,
  ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, src/ 192 of 192, tests/ 75 of 75 ... HIP compiles
  clean for gfx1201", no FAIL. Log: scratch/hip-check.log. (The diff adds no `.cu`; glm_tp_comm.hpp is host
  C++ over the device layer, the same profile as before, compiled by the CPU + CUDA builds below.)
- **CUDA sm_75 compile build** (nvcc 13.1.115, -DMAYA_ENABLE_CUDA=ON
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75 - this host has no CUDA
  device, so the arch is named; compile-only, no GPU touched): **rc 0** - glimmer_model, glimmer_tp,
  glm_tp_comm_test, glimmer_model_test all compile + link for sm_75. No warning names a file of the diff (the
  log's warnings are pre-existing: exl3.cu's WmmaSmem). Logs: scratch/cmake-cu.log, scratch/build-cu-glm.log.
  Disclosure: glm_tp_comm_test.cpp carries one benign `-Wstringop-overflow` warning (GCC cannot range-prove
  the computed `vector::assign` size in the test's sums buffer; both builds pass, no -Werror in this tree).
- **CPU build** (scratch/build-cpu, -DMAYA_BUILD_TESTS=ON, no toolkit): configures + builds; the named tests
  above run from it.
- **env tooling**: `gen_env_switch_table.py --check` rc 0 and `check_env_ban.py` rc 0 (3140 reads, all in the
  allowlist). `SAGUARO_GLM_TP_FUSE` is read in `models/glimmer/glm_model.cpp`, and the env scan's trees are
  `("src", "engines")` (tools/gen_env_switch_table.py:23) - `models/` is outside them, so the switch is
  deliberately **not** in serve/env_switches.py (adding it by hand would make that file disagree with the
  scan and fail --check). It works as a runtime environment toggle regardless; see open question 2.
- check_non_linux / the gen_kernel_registry / gen_region_map / gen_settings_doc / gen_tuning_table --check /
  the raw-alloc lint: not run - the diff adds no generated-file input, no kernel-registry row, and touches
  nothing under engines/qfn, src/ or the metal sources those tools scan (noted with the reason, not deferred;
  the plan's "checks as usual" for a models/glimmer-only diff is the set above).

## The card A/B (the manager's; none run here - the cards serve other work)

The fused path's value is structural (the per-member add work drops from nm x n to n) and only a card shows
whether it pays at the step's latency. On **mangonel's 4 x T4 (the 2+2 box)**, interleaved under
tools/gate/run.py --gate G3 (tools/maya_bench.py --compare, clock-locked per PERF-6), greedy:

1. **Fused vs unfused, under TP4** (`SAGUARO_GLM_TP_FUSE` unset vs =1, layout "mangonel-tp4"): decode tok/s
   at 1 / 2 / 4 rows + the per-step collective time. What it must show: the fused path's sum does each
   element's add once (not four times), so the sum kernel's time drops; whether the extra chunk-sum exchange
   (a second push + wait per collective) costs more than the add work saves at the step's width (m x 6,656 x
   4 B, 26 KB at width 1 to 426 KB at width 16 - ref/UPSTREAM-glimmer.md:370-373). **Pass bar: greedy output
   identical (the bits are - proven on CPU; the card run confirms on real device memory), and a decode tok/s
   win or a wash on TP4** (TP4 is where the nm x n -> n win is largest and the collectives cross the sockets
   over the bounce, GR11).
2. **Fused vs unfused, under TP2 x 2** (the served layout, layout empty / "mangonel-tp2x2"): the same
   comparison. What it must show: at N=2 the fused path's chunk-sum exchange is an **extra** round trip over
   an all-reduce that is already one push a member - so this arm is expected to be a **wash or a small loss**.
   It is run to confirm the switch is safe to leave off on the served layout (the default keeps today's
   path). **Pass bar: no regression beyond noise; if it loses, TP2 x 2 stays on the unfused path** (the
   switch's default).
3. **On-card parity**: glimmer_model_test / glimmer_layout_test / glimmer_kv_tier_test on the cards (the
   CUDA build registers them) with the switch on - the fused path's logits against the goldens at the
   family's 1e-5 bar on real device memory, and the hand-off + the fused collectives together on the box.
4. **The fused path under streams** (after technique 1 / P9 gives the walk per-card streams): the
   reduce_chunk / complete_chunk ordering on the members' streams - the engine-side wiring glm_tp_comm.hpp
   names as not the library's (the null-stream path's per-entry device sync is what orders it today).

## Open questions

1. **The fused path's home layout.** The add-work win (nm x n -> n) is largest at N=4+, but the served
   2+2 layout is TP2 x 2 (N=2 a stage), where the extra chunk-sum exchange is expected to cost more than it
   saves (card A/B item 2). So the fused path is most likely a **TP4 / future-NVLink-V100s** win, not a
   TP2 x 2 one. Whether to serve it (a row flip, not code) is the manager's call after the A/B; the default
   (off) keeps today's path everywhere.
2. **The switch's registration.** `SAGUARO_GLM_TP_FUSE` is read in `models/glimmer/glm_model.cpp`, outside
   the env scan's trees (`src`, `engines`), so it is not in serve/env_switches.py and the server's old-name
   warning will not cover it. If the manager wants it in the official table, the scan's TREES would have to
   grow to `models/` (a tooling change, not this lane's) or the switch would have to move to a scanned
   engine source. Flagged, not decided.
3. **The "around a norm" reading.** The plan's "reduce-scatter + all-gather around a norm" describes a
   Megatron-sequence-parallel shape whose norm sits between the scatter and the gather. That shape needs the
   norm's scalar all-reduced across the scattered slices **and** an all-gather to feed the column-split FFN -
   more collectives, not fewer - so it is not delivered; the delivered fused path is the all-reduce's
   internal implementation (DS4's ar_rs), which is what "one reduce" can mean here. If the manager meant the
   sequence-parallel restructuring (which trades collective count for activation memory + a scattered
   residual stream), that is a placement/walk redesign beyond this plan's scope.
4. **docs/TOPOLOGY.md** - still absent from this worktree and its history (as the gl-speed-tp report found);
   the 2+2 facts used are glm_place_test's mangonel fixture. If TOPOLOGY.md exists elsewhere with different
   figures, the bookings' constants want a re-check.

## Run-rule disclosures

- Worktree containment: every read, list and write inside this worktree; the only paths outside are the ones
  the brief itself names - the HIP check's toolchain arguments (--rocm /data/llm/toolchains/rocm-7.1-syntax,
  --ggml /data/llm/toolchains/llama.cpp-3cf03257) and the CUDA compiler (/usr/local/cuda-13.1/bin/nvcc) -
  used exactly as given. No /tmp, no /opt/llm, no other /data/llm folder. The upstream pin was read from this
  repo's git history (`git show 1ce0a315a^:...`), never from a path outside the worktree.
- No GPU work: no CUDA/HIP test binary run, no engine, no nvidia-smi; the CUDA build is compile-only (no
  device present, the arch named on the command line); the cards' work is listed above, not run.
- Relative paths for every command except the brief's own toolchain arguments; scratch/ for every temp file,
  log and build dir; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents; no questions asked; git add
  by name with -f past the shared exclude for the models/ paths (the house pattern - models/* is excluded),
  never -A; no Co-Authored-By / Claude-Session / Assisted-by lines; nothing pushed.
- Tests run one at a time, only the modules the plan names (the fake-card comm test) plus the regression
  modules that exercise the changed walk and the TP path (model, layout, place, split, layer, kv_tier).
- serve/qfn_engine.py and engines/ untouched; no hand edit of any generated file.