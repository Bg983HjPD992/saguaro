# REPORT-up-maya-poly-1213 - the upstream intake survey: Project Maya + PolyStrata, from 2026-12-11 21:45 PST

Run of 2026-12-12/13 on branch `saguaro/q1-up-maya-poly-1213` at `cde67168cb` (VERSION 1.3.7-rc1 +
the slot-picture-saves fix; the plan names `saguaro/q1-rel-137 (v1.3.7-rc4)` - rc4 is `8bae015fe3` on
`saguaro/q1-rel-137-rc4`, a different cut; every citation below names files as THIS head carries them,
open question 7). Report-only per the plan: no code changed, nothing built, no GPU touched, no
sub-agents. Every file:line below was opened in this session. Working data under
`scratch/upstream-1213/` (gitignored) and a fresh read-only clone `scratch/polystrata-1213`.

## 0. Scope, inputs, method, deviations, and the top 5 to do next

**Window.** 2026-12-11 21:45 PST = 2026-12-12T05:45:00Z. Project Maya `origin/main` moved
`b770796804` (v1.2.13, the smp-1212 survey's tip) -> `ab431aee28`: 79 commits, of which **13** carry
committer dates in the window (the plan's count, exact) and 66 are the `glm/sun-split` wave that the
in-window merge `8a7a111400` brought to main (dated 12-11 16:51-21:09 PST, new to every past survey -
title-level triage plus targeted verification in 3.2). PolyStrata main moved `0903bdb96` (the
up-poly-1211 survey's tip) -> `88dcc0ab1`: **29** commits in the window (the plan's count, exact),
plus 107 branch-side commits (12-07..12-12) that reached main only through the window's Track 2/3
merges - their substance is the PRs up-poly-1211 already classified at PR level (3.6).

**Input reconstruction (deviation, disclosed).** The plan's input files
`plans/q1/upstream-1213/mw00_project-maya.{prs,commits}.txt` and
`simplexai-labs_PolyStrata.{prs,commits}.txt` are absent from this worktree and from every ref in the
object store, and the plan's clones (`/data/llm/maya`, `/data/llm/ref/polystrata`) are outside the
worktree, which the run rules forbid reading - the same deviation the 12-11/12-09/12-07/12-12 intakes
documented. The lists were reconstructed with `gh` (authenticated, read-only), `git fetch origin` (the
worktree's own remote) and a fresh clone at `scratch/polystrata-1213` (main `88dcc0ab1`). Counts found
vs the plan's: Maya **13** commits in-window (matches); Maya **76 PRs - NOT reproducible**: 159 open at
fetch (142 non-draft), the closest cutoffs are 77 opened since 11-25, 72 updated since 12-01, 14
updated in-window - the manager's file was some filtered snapshot; this survey covers every PR created
in/after the window, every PR updated in-window, and the carry-overs the window's commits name (open
question 1). PolyStrata **56 PRs updated in-window** (matches), **5 merged in-window** (matches:
#676/#675/#673/#620/#611, all at 12-12T13:58:42Z), **29 commits** (matches).

**Method.** Per the 12-11 section 0.4 rule, per-PR diffs were NOT fetched for classification (title +
body + verification against this tree); the exceptions are the bug-class items whose diffs the
classification needed (#691/#692/#690 bodies and the window's fix commits, read from the fetched
objects). The do-not-repeat lists were checked: smp-1212's 38 items (Strata #9449/#9436/#9404/#9433/
#9420/#9434/#9452/#9445/#9444/#9443/#9439/#9438/#9429/#9428/#9421/#9311/#9221/#9141/#8919/#8877/
#8738/#8682/#7798/#7136/#4222/#3800/#3551, Maya #941/#1687/#1590/#1644, Poly #674/#673/#660/#661/
#659/#630), up-poly-1211's 76-commit + 80-PR pass, and the 38 `saguaro/q1-port-*` branches (plans/q1/
port-*): none of this report's items re-classifies those; #674/#673/#660/#941/#1687/#1590/#1644/#1661/
#1685/#1683/#1662-#1667/#1673/#1672/#1648 appear only as STATUS cross-references.

**Fleet weighting (the plan).** T4 sm_75 (4x, mangonel), P40 sm_61, RX 9070 XT gfx1201 HIP 16 GB
(mortar; AMD runs the CUDA codebase's HIP build), Mac Metal (Apple9-class M2 per up-poly-1211); host
CPUs AVX-only, no AVX2/AVX-512 (the 12-09 precedent); no sm_80+ card, no Intel Arc, no NVLink/P2P on
T4/P40, no mixed-vendor host; 2x/4x T4 boxes exist. Goal: throughput for 1-2 chats + agent workloads
(long contexts, resumes), then time to first token under load.

### The top 5 to do next (3-line briefs)

1. **Port `ac58f5ce41` - the ling/hy4-Lane multi-GPU race (the one FOR-1.3.7-FINAL item, section 1).**
   Our tree is the pre-fix shape: `hy4_lane.cpp:485`'s `parallel_for` has no caller-side serialization
   and ling's stage_worker threads (`ling_model.cu:5443`/`:5544`) reach it concurrently
   (`:3161`/`:4506`) - two GPUs fetching RAM/SSD experts in one block window race the Lane's job state.
   Small diff to fork-shared files, CPU-testable, 2-4 agent-hours; the license question is open
   question 2 (crash class argues for the port; #941/#1590 set the credited-port precedent).
2. **Finish the GR reduction-order parity audit (the 9f2205e50 class, section 1's CHECK).**
   Upstream fixed their GR-fused path so n=1..2 and n>=3 share the exact reduction order; ours claims
   the same (`fused_gr.cu:1271`, `gr_parity.cpp`'s T 1..8 bitwise multi-vs-single check) and
   `SAGUARO_GR_FAST` is default-1 on AMD (`fused_gr.cu:1409`) - our only RDNA4 card runs it by default.
   CPU-only read of the parity test's coverage (GR_FAST=1 path, Q8/staged down, n bands); a found gap
   moves it to FOR-1.3.7-FINAL, otherwise it closes ALREADY-HAVE.
3. **Sync the SAGUARO_DS4_GRAPHS port with upstream's post-port review fixes (section 3.2 row C).**
   Our port (`d2e72e25aa`) predates `aa26509813`/`07939453c0`: `ds4_model.cu:26413-26414` still reads
   `cudaGetLastError()` BEFORE the instantiate (a refusal reports the previous call's state) and
   `:25882-25883` still writes `graph_dbg.dot` under `graphs_debug()`. Diagnostic-only on an opt-in
   feature - cheap (~1 agent-hour) and owed before graphs ever nears default-on.
4. **The GLM HIP RDNA3/4 wave for gfx1201 (section 2 #1) - biggest AMD throughput idea in the window.**
   ~21 commits (2.26x dsa_attn `d023f84171`, 24K Halo prefill `2f5355de2d`, WMMA MLA split
   `f796b37a54`, LDS IQ2 kernels, peer-mailbox decode, draft-peer graphs) targeting exactly our AMD
   card's workload class. Maya license = idea only, and their engine's RDNA path is not our
   `glm_multi.cu` - a card-box baseline of OUR GLM-on-gfx1201 speed must come first (section 4).
5. **The Omni-Tree v2 / SAM / RO15 / L36-early-commit draft-tree cluster (section 2 #2).**
   PolyStrata's most substantial new speculation idea (MIT, portable with NOTICE credit): tree-shaped
   drafts with a SAM-match fork threshold that stops short n-gram repeats breaking linear chains, plus
   a zero-replay burst mode. It interacts with the burst-a/b1/b2 line and the burst-edit design
   (`docs/design/burst-edit.md`'s invariants) - a design pass precedes any build.

## 1. FOR-1.3.7-FINAL - crash / wrong-output / hang class

**One item in this window is crash class and reachable in our tree. Everything else the plan's
"crash or wrong-output fix" screen catches is NOT-APPLICABLE here for a stated reason (listed after
the item, so the screen reads as done, not skipped).**

### 1.1 `ac58f5ce41` - ling: serialize `hy4::Lane::parallel_for` and fix multi-GPU stage_worker races. PORT-S/M, agent-hours 2-4, risk low, exactness none.

Their fix (in the wave, dated 12-11 16:57 PST, merged to main in-window by `8a7a111400`): a
`call_mu` mutex in `hy4::Lane::parallel_for_cfg` taken around the whole call ("serializes concurrent
callers (e.g. multi-GPU stage_worker threads)"), ling's stats counters `cpu_lane_picks_`/`cpu_admitted_`/
`ram_fetch_picks_`/`ssd_fetch_picks_` and `last_kernel_` made atomic, a dedicated `s_xfer` stream per
GPU for the pipelined prefill's non-P2P cross-GPU host-bounce copies so they never race the neighbor's
`s_copy` expert staging, and a 45-line `hy4_lane_concurrent_test.cpp` (CMake + CPU CI). Their failure
mode: "one caller cleared p->f while another's workers dereferenced it (SIGSEGV)" - 2+ GPU pipelined
prefill on 8k+ prompts with unpinned host or SSD experts.

**Our tree is the pre-fix shape, verified this session:**

- `src/hy4/hy4_lane.cpp:485` - `Lane::parallel_for` writes the shared job state (`p->f = &f`,
  `p->done`, `p->open`, `p->gen.fetch_add`, the per-node `p->items` partition) with NO caller-level
  lock; the only mutex (`:144`, taken at `:169`/`:226`/`:241`/`:422`/`:527`) is the worker-internal
  sleeper handshake. Two concurrent callers interleave the job handoff: a worker can consume the wrong
  function pointer or a half-built partition - crash or wrong compute.
- `src/ling/ling_model.hpp:575-577`/`:633` - the four counters and `last_kernel_` (a plain
  `std::string`) are non-atomic, written from the stage_worker threads and read from `stats()` on the
  main thread - a data race (UB) even where the Lane lock would not fire.
- Reachability: `ling_model.cu:5443`'s `stage_worker` (one thread per GPU, spawned at `:5544`) calls
  `ffn_moe_prefill_macro` (`:4234`, from `:5172`/`:5335`), which reaches `lane_->parallel_for` twice
  (`:4506` prefill SSD/RAM expert reads, and `run_cpu_entries` `:3121` -> `:3161`); with ngpu >= 2 and
  two GPUs hitting the CPU/RAM/SSD expert path in the same block window, the race fires. Single-GPU
  ling has one caller and is unaffected; whether a multi-GPU ling config ships in our fleet is open
  question 5 - the code ships either way.
- Their `s_xfer` half: the prefill H2D copy shared `s_copy` with concurrent work; ours
  (`ling_model.cu:4508` region) copies on `g.s_copy` - port the dedicated stream with the lock or the
  stream sharing stays.

**Fix shape**: the mutex + atomics + `s_xfer` stream + the concurrent test, adapted to our names
(SAGUARO_ prefix where the switches are named). **Exactness**: none - serialization only; the
single-GPU path is unchanged bar an uncontended lock. **Risk**: low. **License**: the plan says Maya
code is idea-only; this is a bug fix in fork-shared files (`src/hy4`, `src/ling` are the same lineage
- our git history carries upstream's), and the two past Maya bug-fix ports (#941 at `a9a359a738`,
#1590 at `d2e72e25aa`) landed as credited ports - the manager's call (open question 2), but a
crash-class fix in shipped code argues for the port.

### 1.2 CHECK (CPU-only, owed this run or the next): the 9f2205e50 GR reduction-order class.

Upstream's fix keeps `launch_gr_down_q8` on the 128-thread VDR=2 kernel and GR_FUSED opt-in "so n=1..2
and n>=3 share exact GR reduction order (fixes poly_qwen4_test gr_down_fast bitwise check and
poly_regression_test Qwen4-QSA --basinkv --batch 2)" - i.e. their fused path's reduction order varied
with the row count: a batch-size-dependent-bit exactness bug. **Our state**: `fused_gr.cu:1271` claims
"the same sums in the same order as the kernels they replace (gr_parity checks the multi-token read
against single-token calls bitwise)", `engines/qfn/src/kernels/gr_parity.cpp` tests T 1..8 direct and
graph replays (plus the QFUSE q8_1 image), and Q8 weights take the plain down kernel
(`fused_gr.cu:1287`, SAGUARO_HC_Q8). `SAGUARO_GR_FAST` is default-1 on AMD (`fused_gr.cu:1409`) -
gfx1201 runs it by default. **The audit owed**: read `gr_parity.cpp`'s coverage against (a) the
GR_FAST=1 default path, (b) the Q8/staged-down variant, (c) n=1..2 vs n>=3 bands. A gap = wrong
output beyond rounding on our AMD card -> this section; no gap -> closes ALREADY-HAVE in 3.4's row for
9f2205e50. Not completed this run (time); it is a CPU read plus, if the switch is touched, a manager
GPU re-run (section 4).

### 1.3 The screen's other catches - all NOT-APPLICABLE, each with the reason (verified this session)

- `15e2c7a157` (Maya, ds4: the deferred q rotation waits wq_b - ATTN_OL+KV_ONE+FIN_FOLD answered with
  another layer's text, 39-75% of greedy requests): the bug needs `MAYA_DS4_ATTN_OL`, which is ABSENT
  from our tree (zero hits for ATTN_OL/ol_q/ol_go in `src/ds4/ds4_model.cu`; we have DS4_KV_ONE/
  DS4_FIN_FOLD at `:4620`/`:4629` but the split-finish path the fix repairs is the OL path's). If
  ATTN_OL is ever ported, take the fixed shape.
- `20819dd7c0` (Maya, glm hip: block_sum_128 race + kda_win 0-ULP + win_peer guard): the fixed kernels
  are absent - no `glm_hip_kda.cu`, no `block_sum_128`, no `win_peer` anywhere in our src/ (the wave's
  HIP KDA/peer-mailbox code never landed here); our `glm_window.cu:686-688` has the WIN_MULTI knob but
  no win_peer path to guard. Rides the wave's ideas if ever reimplemented (3.2 row A).
- `e0a9e6be5c` (Maya, glm: q8_1 activation staging - the head split's hi-half failed the request on
  native packs): our head split is EXL3-ONLY by construction - the helper's halves come from
  `exl3_mats_` (`glm_model.cu:1536-1548`, `return true` without splitting when the EXL3 mats are
  absent), so `mv` never meets a native-type job without its q8_1 and the refusal cannot fire. The
  native-pack + MTP-head-split FEATURE is idea-only (upstream measured it net-negative on their rig:
  59.8/56.9 vs 61.3/59.5 tok/s at 126k/253k).
- `88dcc0ab1` (Poly, DFlash2 L36 event race - `df2_l36_ev_ready_` set without a `!halves_` guard):
  their engine's df2 early-commit tap mechanism does not exist here - no `df2_early`/`early_commit`/
  `ev_df2_tap`/L36 tap in `engines/qfn` (our DFlash2 is the 770-line `core/dflash2.cpp` + the tap rows
  at `verify.cpp:2698`/`:2727`, a different design). If the early-commit/hardening port (up-poly-1209's
  P4) is ever taken, it takes the fixed shape.
- Poly #692 (inkling2 multi-row doorbell capacity - bell_on vs card_moe mismatch corrupted slot B's
  state during prefill, 0.93 divergence): their multi-row bell subsystem is absent here - our doorbell
  is the single-shot expert-hit ring (`expert_source.cpp:5422`, `layer.cpp:483`'s `doorbell_publish`),
  no `bell_on`/`bell_cap`/multi-row bell anywhere. The wrong-output CLASS (a capacity gate disagreeing
  with the consumer's) is noted for the queued ik2 work; no site here.
- Poly #691 (PrefaultPool drain contract + RamPolicy concurrency): no PrefaultPool subsystem in our
  tree (zero hits in engines/qfn, src, serve); our conversation disk store is session_dir/
  conversation_cache's own, and up-poly-1209/1211 already carried its audits.
- `2ed0726ce` (Poly, cvec=0 wire key on a bare engine): our wire key is explicit-bools-only -
  `projection_key` (`serve/server.py:2509-2513`, `serve/qfn_engine.py:2003-2006`) emits `cvec=0|1`
  only when the request carries the bool, and an engine without a vector ignores the key; there is no
  implicit emission to gate.
- `e8e790d28` (Poly, undefined wrap_reason branch): no `wrap_reason` exists anywhere in our serve/
  (zero hits); our wrap-up is the SAGUARO_BATCH_WRAP_SPILL / thinking-budget path
  (`serve/qfn_engine.py:281-283`/`:1179`, smp-1212's #674 row).
- `51df0ddfc` (Poly, wide_mmvq Q45K min-sum fix): the fixed kernel is `__CUDA_ARCH__ >= 800`-gated
  (their `wide_mmvq.cu`'s fast MMA path) and our fleet has no sm_80+ card (T4 sm_75, P40 sm_61); the
  min-sum bug cannot fire on hardware we run. Noted for any sm_80+ future: their test's expectation
  moved with the fix.
- `d96262344b`/PR #1683 (Maya, GLM mixed-GPU prompt buffer registration - CUDA lead + HIP helper on
  one host): no mixed-vendor host in the fleet (smp-1212's standing fact), and the failure mode is a
  streaming fallback (performance, not wrong output). If a Strix-Halo-plus-discrete rig ever appears,
  the fix's order (register on the lead before the helper maps) applies.
- `ee95259f8d`/PR #1661 (Maya, qwen4moe MTP loaded but unused under --parallel > 1): the shape lives
  in their `src/qwen4moe` engine's `work_multi()`/`spec_decoder`, which is absent here - our Qwen4
  runs on saguaro-qfn, whose argument parser has no `--parallel` (the flag is the maya engine's, for
  GLM rows at `src/program/generate.cpp:5972`), and qfn's batch path FORCE-enables batch MTP
  (`engines/qfn/src/program/generate.cpp:6803`, `if (o.batch >= 1 && o.serve) batch_mtp = true;`) -
  the loaded-but-unused-advertised shape cannot arise. Observation for the GLM-rows work, not an item:
  the wave's `110b54a837`/`aca025a77c` show upstream still tuning their GLM split+draft interaction
  under --parallel; if our GLM rows ever grow a split-draft mode, re-read those two.