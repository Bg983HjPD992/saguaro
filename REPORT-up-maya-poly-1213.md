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
in-window merge `8a7a111400` (12-11 21:53 PST) brought to main - committer-dated 12-10 10:15 to
12-11 21:09 PST and unreachable from smp-1212's tip `b770796804`, so new to every past survey
(title-level triage plus targeted verification in 3.2). PolyStrata main moved `0903bdb96` (the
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

## 2. FOR-1.3.8 - the speed/feature items, ranked

Ranked by (expected gain on OUR fleet) x (confidence) / (agent-hours). "IDEA" = Maya license (ideas
only) or a design pass owed before any build; "PORT" = take the diff with credit (PolyStrata = MIT,
NOTICE when ported). The small ideas live in 3.3's table, not here.

### 2.1 The GLM HIP RDNA3/4 wave (Maya, ~20 applicable commits of 22) - IDEA, the window's biggest AMD throughput item.

The wave (`b9cd874fcd` auto discrete-lead + integrated-helper split and WMMA GEMMs, `afc4fa05a4`
large prefill sub-batches + auto MTP/graphs/RDNA GEMV, `e950bda787` RDNA3/4 FP16 WMMA grouped IQ
prefill with FP16 prompt wire, `d023f84171` padded-prefetch MLA WMMA2 + 32-head INT8 latent
attention - **2.26x dsa_attn**, `1b89898d66` 8-wave BM=128 grouped IQ prefill 0-ULP exact,
`f796b37a54` RDNA3 WMMA MLA split attention + wide BF16 router GEMV, `2f5355de2d` vectorised KDA
prep/out + 2-block/WGP XOR-swizzled RDNA GEMM + **24K Halo prefill window**, `3266d1f6a7` LDS-cached
16-warp IQ2_XXS gate/up, `3a7817eec4`/`9d2da4d2e4`/`b87b8b6ee7`/`7810ff725b` peer-mailbox decode +
128-bit mailbox + parallel T-token peer router, `62edae4cf7` draft-peer HIP graph + auto MTP_CHAIN,
`c177ab2c3c`/`87e7d584bd`/`f5b92a8ae3`/`e2651d149a`/`43194dc86e` the rest) targets exactly our AMD
card's class: gfx1201 is RDNA4, and the wave's headline numbers are RDNA3/4 WMMA + LDS-cached IQ
kernels. Two of the 22 are N/A here (`e870fb0d8c`: no `moe_down_dedup`/`HIP_HC2P`; `20819dd7c0`: no
`block_sum_128`/`win_peer` - 1.3). **Why IDEA and not PORT**: their RDNA path is a separate engine
branch from our `src/core/glm_multi.cu` + `engines/qfn` HIP build (the wave's files - `glm_hip_kda`,
peer mailbox, WGP swizzle - have no counterpart here), and the license says ideas only. **The owed
first step is a baseline**: our GLM-on-gfx1201 decode/prefill speed on the card box (section 4) -
without it, no item in this row can be sized. Their exactness claims (0-ULP, bit-exact take-two
defaults) are the bar any reimplementation must meet against our `gr_parity.cpp`-style checks.
Agent-hours: wave-scale (days, not hours); risk: medium (kernel rewrites on the answer path).

### 2.2 Omni-Tree v2 + SAM + RO15 zero-replay burst + Lattice-DDTree (PolyStrata, MIT) - PORT after a design pass.

The cluster: `886838713` (Omni-Tree v2, RO15 zero-replay burst, 128-slot MoE), `6e9664556` (Omni-Tree
SAM, MoE-coherent dynamic tree, L36 early commit), `9f2205e50`'s SAM fork threshold (neural drafters
fork at `sam_match >= 5` so short n-gram repeats stop breaking linear DFlash2/DMTP chains),
`6c328b25d`/`2a11125a2` (Lattice-DDTree B<=8 tree verify for DFlash2, extended to DMTP), `0aeb3d53d`
(the Metal RO-GDN verify + Lattice-DDTree port - the structure of the CUDA/Metal split to copy).
**Ours**: the draft stack is DFlash2 (`src/core/dflash2.cpp`) + MTP/batch MTP
(`engines/qfn/src/program/generate.cpp:6803`, `--mtp-q4` at `:1077-1078`) + the burst-a/b1/b2 line,
with `docs/design/burst-edit.md`'s invariants governing anything that touches speculation. The SAM
fork threshold alone is a ~5-line idea with a measurable acceptance-rate gain (their commit fixes a
real failure: short repeats breaking linear chains). **Design pass first** (how tree verify composes
with burst-edit and the hardening queue), then port MIT-credited. Agent-hours: 3-5 days for the
cluster, ~0.5 for the SAM threshold alone; exactness: acceptance math must stay bit-exact (their
verify is); risk: medium.

### 2.3 The hy4 RDNA3 wave (Maya, 4 commits + 1 build fix) - IDEA.

`f57ce66295` (RDNA3 WMMA GEMMs + heterogeneous lead+helper parallel split), `068e0f5d34` (native
RDNA3 WMMA IQ3_XXS/IQ4_XS expert prefill, parallel moe_sort, FP16 prompt wire), `bf5ea0bc72`
(helper-split HIP graphs, Q8_0 wire, auto attn_sub, BM=128 RDNA3 prefill), `897ac49e7c` (half-chunk
ping-pong prompt overlap + skip redundant rup q8_rows on helper split; `4b75a801b3` is the CUDA/SYCL
stub fix for the same helpers). hy4 is ours (`src/hy4/`), and the lead+helper heterogeneous split maps
onto the 2x/4x T4 boxes and a T4+gfx1201 pair - but same license rule as 2.1: ideas only, baseline
first (section 4). The half-chunk ping-pong overlap (`897ac49e7c`) is the most portable single idea
(it is a scheduling change, not a kernel rewrite).

### 2.4 `06772e4a3` - 256-thread full-block Q8_0 GR down + vec8 BF16 GEMV (PolyStrata) - PORT candidate, parity-gated.

No arch gate in the diff (verified: zero `__CUDA_ARCH__` lines). Ours: the GR down is the 128-thread
VDR=2 kernel (`fused_gr.cu`, per 9f2205e50's parity fix) - a 256-thread full-block variant is a
throughput idea for the same kernel family. **The caveat is their own**: 9f2205e50 keeps the
128-thread order so n=1..2 and n>=3 share exact reduction order; any 256-thread variant must preserve
that or it re-opens the 1.2 class. Gate: `gr_parity.cpp` bitwise multi-vs-single re-run (the 1.2
audit's coverage). Agent-hours: 1-2 + the parity re-run; risk: low if the order holds, FOR-1.3.8-block
if not.

### 2.5 `a2d0646474` multi-block DSA top-k + `cd9c898d9b` Volta tier for rows DSA (Maya) - IDEA, verify-first.

Two facts from our tree: (a) `1c591884cf`'s TC decode indexer scores are **ALREADY-HAVE** - our `SAGUARO_GLM_DSA_SCORE=2` TC tiled kernel is the CUDA default (`glm_batch.cu:2752`, `:2825-2833`, opened); (b) multi-block top-k selection is absent (zero `DSA_SELECT_MB`/`SELECT_MB` hits) and the rows-attn arch floor is unverified - their `MAYA_GLM_ROWS_ATTN` sm_70 tier exists because their kernel had no Volta path; our WMMA rows anchor `mla_attn_tc2_kernel` (`glm_batch.cu:1235`, opened) is sm_70+, so the T4 box (sm_75) should run it - the verify owed is whether any GLM rows/DSA path silently requires sm_80+ on the 4x T4 rig (the `mvc_mma_*` kernels at `glm_fast.cu:1676`/`:1762` ARE sm_80-gated - bodies inside `#if`, empty below - with a runtime `mma_ok()` dispatch at `glm_fast.cu:1946`/`:5811-5816` falling back to the non-MMA kernel; by design, but the rows path deserves the same audit). Agent-hours: 0.5 audit + 1-2 if a tier is owed.

### 2.6 `823d65bef8` - copy back each verify row's top-k instead of the whole row (Maya qwen4moe) - IDEA, verify-first.

Their fix cuts the verify-stage PCIe traffic (whole-row logits readback -> top-k only). Ours: the
qfn verify->select readback width is UNVERIFIED at line level this run (`verify_kernels.cu` is the
SSM a/b gates, not the logits path; the direction is `sampler.cu` + the selection in `generate.cpp`)
- a CPU read of the readback width decides whether there is anything to win. If our readback is
already top-k-only, this closes ALREADY-HAVE.

### 2.7 `8d7f81de59`'s remaining half - KDA backup on a side stream (Maya) - PORT/IDEA; the event-wait half is ALREADY-HAVE.

Verified this session: their fix (1) (sleep-backoff event waits) is IN our tree at both sites they
named - `glmfast::wait_event` (`glm_fast_state.hpp:55-65`: 8 spins then 50 us sleeps, the same
comment's reasoning) and `win_pipe_pick` (`glm_window.cu:1858-1864`). Fix (2) (`MAYA_GLM_KDA_BAK_PARALLEL`:
the ~150 MB recurrent-state backup on a side stream ordered after the compute stream, overlapping the
previous round's late tokens) is ABSENT - our `spec_kda_copy` copies on the compute stream `F->cs`
(`glm_fast_path.cu:9673-9694`, opened). Their own measurement: "individually below measurement noise
on our canonical bench; the value is the removed CPU waste" - so this is a load-concurrency idea for
the agent-workload goal, off = the on-stream copy exactly (exactness preserved). One observation for
the host-overhead work: the fast-path token wait at `glm_fast_path.cu:8976` is still a bare `yield()`
loop (upstream left it too). Agent-hours: 1-2; risk: low (stream ordering, output-neutral by
construction).

### 2.8 `c663325349` - pick_path learns the picks' spread per prompt-size class (Maya ds4) - IDEA.

Ours: `pick_path` exists (`ds4_model.cu:23378`, the prompt-size flow pick at `:6140`/`DS4_PICK_MAX`,
the PC's measured speeds at `:23191`). Their addition: keep the SPREAD of the picks per prompt-size
class in the times file - routing robustness when several paths are close (exactly the 2x/4x T4 and
T4+gfx1201 mixed boxes' failure mode under load). Small, output-neutral (a routing table).
Agent-hours: 1-2; risk: low.

### 2.9 Small ideas that do not rank (full rows in 3.3)

`05e3ad1a7` draft-head fast MMA (ours: `--mtp-q4`, `generate.cpp:1077-1078`); `1e45e8f49e` ROCm
Tensile-file setup check (ours: `saguaro.py:1576` `rocm_sdk()` is the hook - a missing Tensile file
for gfx1201 is a silent slow-GEMM trap); `#683` H2D pinned-upload statistics (diagnostic); `6435ea7a8`
/#613 exact RAM KV block cache (ours: conversation_cache is turn-level; a block-level RAM KV cache is
a long-context idea); `#680` Swift Qwen4 GSQ-RCO family seed (ours already carries GSQ-RCO packs -
`engines/qfn/tests/data/native_experts/` - the Swift family is their new pack seed); `c6519db747`
bound hy4 load-time quantization threads by `--cpu-threads` (theirs: new `hy4_load_threads.hpp`;
ours: `Lane(o.cpu_threads)` at `hy4_model.cu:5809` bounds the Lane, the load-time quantizer's bound
is unverified).

## 3. The rest, classified

One row per hash (the up-basalt-1209 bucket pattern). AH = ALREADY-HAVE (ours at the named file:line,
opened), NA = NOT-APPLICABLE (reason named), WATCH = re-check if the named condition arises,
STATUS = classified by an earlier survey (named), docs = documentation/benchmark/release text.
Maya rows carry the licence rule of section 6 (ideas only unless the manager says otherwise).

### 3.1 Project Maya - the 13 in-window commits (`b770796804..ab431aee28`, committer >= 2026-12-12T05:45Z; count matches the plan)

| hash | verdict | where / why |
|---|---|---|
| `8a7a111400` | vehicle | the merge that brought the 66-commit `glm/sun-split` wave to main (keeps GLM PRs #1662-#1667/#1683); its substance is the wave rows below and in 3.2 |
| `a13f99e2f6` | AH | HIP no-op stubs for the graphs feature (#1590 build fix): ours at `src/ds4/ds4_model.cu:26467-26471` |
| `e870fb0d8c` | NA | `moe_down_dedup` T=1 FMA order + `HIP_HC2P` gate: neither subsystem exists here (zero hits) |
| `0105845476` | NA | MSVC portability (`__atomic_store_n` -> atomic fence): no MSVC/Windows in the fleet; the GNU builtins live only inside `#if defined(MAYA_USE_HIP)` (`src/core/glm_window.cu:60-127`) |
| `fe30bf8203` | docs | Release v1.2.14 VERSION/CHANGELOG |
| `8e0ab8597c` | docs | v1.2.14 CHANGELOG figures + intel_src_pass line table |
| `7feea0abca` | AH | `--reserve-gb` on the Ling Models page: the reserve wiring is ours already (`saguaro.py:14041`, `:10133`, the `ffe1a3053b` row) |
| `110b54a837` | 2.1 | GLM HIP wave (draft off/on split slot layout); also the 1.3 observation on split+draft under --parallel |
| `aca025a77c` | 2.1 | GLM HIP wave (static-profile refill after prefill lending) |
| `f796b37a54` | 2.1 | GLM HIP wave (RDNA3 WMMA MLA split attention) |
| `2f5355de2d` | 2.1 | GLM HIP wave (24K Halo prefill window) |
| `3266d1f6a7` | 2.1 | GLM HIP wave (LDS-cached IQ2_XXS gate/up) |
| `ab431aee28` | docs | README speed reports (#1552/#1670/#1676/#1680/#1686) |

### 3.2 Project Maya - the 66-commit wave (arrived via `8a7a111400`; title triage + targeted verification)

**A. GLM HIP RDNA3/4 wave (16 rows; the 6 in-window GLM HIP rows are in 3.1) - section 2.1, IDEA.**
`b9cd874fcd` (WMMA GEMMs + auto lead/helper split), `afc4fa05a4` (large prefill sub-batches, auto
MTP/graphs/RDNA GEMV), `e950bda787` (FP16 WMMA grouped IQ prefill, FP16 prompt wire), `d023f84171`
(2.26x dsa_attn), `1b89898d66` (8-wave BM=128 IQ prefill, 0-ULP), `9d2da4d2e4` (dedup MoE verify +
128-bit peer mailbox), `3a7817eec4` (peer mailbox + 42-layer Halo peer graphs), `b87b8b6ee7` (vectorized
glc mailbox, graph-safe mHC), `7810ff725b` (parallel T-token peer router), `62edae4cf7` (draft-peer HIP
graph, auto MTP_CHAIN), `c177ab2c3c` (BF16 WMMA narrow), `87e7d584bd` (vectorized KDA prep/window),
`f5b92a8ae3` (zero-idle-warp moe_down), `e2651d149a` (skip empty wait/fetch with helper), `43194dc86e`
(overlap helper H2D on dedicated stream), `20819dd7c0` NA (1.3: no `block_sum_128`/`win_peer` here).

**B. hy4 RDNA3 wave (5 rows) - section 2.3, IDEA.** `f57ce66295` (WMMA GEMMs + heterogeneous
lead+helper split), `068e0f5d34` (native RDNA3 WMMA IQ3_XXS/IQ4_XS expert prefill), `bf5ea0bc72`
(helper-split HIP graphs, Q8_0 wire), `897ac49e7c` (half-chunk ping-pong prompt overlap), `4b75a801b3`
(the CUDA/SYCL stub fix rides with any port of the four).

**C. The graphs port and its post-port review (9 rows) - top-5 item 3.**

| hash | verdict | where / why |
|---|---|---|
| `737e6c1e93` | AH | `MAYA_DS4_GRAPHS=1` ported as the opt-in graphs feature (`d2e72e25aa`; ours `src/ds4/ds4_model.cu`) |
| `4a41540ff9` | AH | the recap/audit of a window's one traversal: ours at `ds4_model.cu:26463-26465` |
| `bd041f8c3e` | AH | every member's worker re-feeds its own exec: ours is per-member (`ds4_model.cu:25811` "member %d: the re-feed of entry %zu", opened) |
| `a602029b35` | AH | `cudaLaunchKernel` mapped for HIP: ours at `include/maya/hip_compat/cuda_runtime.h:105` |
| `a13f99e2f6` | AH | (3.1 row) HIP stubs |
| `32acc80255` | NIT | the launch hook installs through a setter (MSVC has no weak symbols): our port's hook shape predates this; rides item 3's sync |
| `aa26509813` | NIT | **the instantiate's error read AFTER the call** - ours reads `cudaGetLastError()` BEFORE `cudaGraphInstantiateWithFlags` (`ds4_model.cu:26413-26414`, opened): a refusal reports the previous call's state. Item 3. |
| `07939453c0` | NIT | the match's dot file dropped - ours still writes `graph_dbg.dot` under `graphs_debug()` (`ds4_model.cu:25882-25883`, opened). Item 3. |
| `cc7cef23e5` | docs | raw_launch joins the Intel port's line table (their line-table bookkeeping) |

**D. ds4 / qwen4moe / ling misc (19 rows).**

| hash | verdict | where / why |
|---|---|---|
| `ac58f5ce41` | PORT? | **section 1.1** - the one FOR-1.3.7-FINAL item (ling/hy4 Lane race, wave-side by committer time); licence call owed (open question 2) |
| `15e2c7a157` | NA | 1.3: the deferred-q rotation bug needs `MAYA_DS4_ATTN_OL`, absent here (zero hits); take the fixed shape if OL is ever ported |
| `ee95259f8d` | NA | 1.3: their qwen4moe `work_multi` shape absent; qfn has no `--parallel` and batch forces batch MTP (`engines/qfn/src/program/generate.cpp:6803`) |
| `d96262344b` | NA | 1.3: no mixed-vendor host; failure mode is a streaming fallback |
| `5bf96bcc14` | NA/WATCH | `MAYA_DS4_FLY_WINDOW` approximate spec verify: no FLy subsystem here (zero `FLY`/`fly_win` hits, opened); re-check if FLy is ever ported |
| `176ab40e6a` | NA | the late path's ring-slot re-feed: no `LATE_PART`/`late_post` here |
| `bd76059f5b` | AH | `--tp` that does not split warns (MAYA_DS4_TP_ERROR=1 to harden): ours `tools/test_ds4_tp_uneven.py` |
| `48c70c9a3e` | AH | uneven `--tp` is an error, not a silent fall-back (TP_FALLBACK=1): same tool |
| `c663325349` | 2.8 | pick_path learns the picks' spread per prompt-size class; ours `ds4_model.cu:23378` |
| `2bdada7995` | NA | HIP vision encoder build fix in THEIR `maya.py`/`test_maya_hip.py`; our setup is `saguaro.py` - a card-box build item, not a port |
| `823d65bef8` | 2.6 | verify-row top-k copyback; our readback width unverified |
| `b919e2d197` | WATCH | PLE table read into the page cache at load; ours: bounded row cache + prefetch A/B (`engines/qfn/src/program/generate.cpp:739-740`, `:843-845`, opened) - re-check if PLE gather latency shows in agent workloads |
| `4e46a8b715` | AH | Pascal sm_60/61 allowed in setup/catalog (#1685): ours `tools/qfn_fit.py:36` MIN_CC=60 |
| `7ecd8f66a6` | NA | gfx1100 takes the RDNA3 prompt paths: no gfx1100 card (ours is gfx1201) |
| `83f0998d51` | NA | gfx90a (MI200/MI210) wave64 target: no MI200/210 in the fleet |
| `d3f8a2dd92` | NA | same (test for gfx90a) |
| `45c924d868` | NA | ik2/sycl Arc B580 decode: no Intel Arc, no SYCL |
| `315adc2eaa` | NA | Intel ONEAPI_DEVICE_SELECTOR drop: no Intel |
| `4537647893` | AH | ExitStack in hy4 Drafts tests (Python 3.12 block limit): ours already uses ExitStack |

**E. GLM non-HIP (6 rows).**

| hash | verdict | where / why |
|---|---|---|
| `e0a9e6be5c` | NA | 1.3: our head split is EXL3-only (`glm_model.cu:1536-1548`) - the native-pack refusal cannot fire; the feature itself is net-negative on their rig |
| `8d7f81de59` | AH+IDEA | 2.7: the sleep-backoff half is ours (`glm_fast_state.hpp:55-65`, `glm_window.cu:1858-1864`); the KDA side-stream half is not (`spec_kda_copy` on `F->cs`, `glm_fast_path.cu:9673-9694`) |
| `1c591884cf` | AH | TC decode indexer scores: ours `SAGUARO_GLM_DSA_SCORE=2` TC tiled kernel is the CUDA default (`glm_batch.cu:2752`, `:2825-2833`, opened) |
| `cd9c898d9b` | 2.5 | Volta tier for rows DSA (sm_70); our WMMA rows anchor `mla_attn_tc2_kernel` (`glm_batch.cu:1235`) - T4 audit owed |
| `a2d0646474` | 2.5 | multi-block DSA top-k selection; absent here (zero hits) |
| `c6519db747` | 2.9 | hy4 load-time quantization threads bound (IDEA-low) |

**F. setup / serve / installer (7 rows).**

| hash | verdict | where / why |
|---|---|---|
| `ffe1a3053b` | AH | `--vram-reserve-mib`/`reserve_gb` wired into setup + Models page: ours `saguaro.py:14041`, `:10133` |
| `3fc27aef84` | AH(partial) | pre-build disk/HF-token/download checks: ours partially (`saguaro.py:2137`, `:4995`, `:5011`) |
| `1e45e8f49e` | 2.9 | ROCm Tensile-file setup check (IDEA; `saguaro.py:1576` `rocm_sdk()` is the hook) |
| `35902b3d9b` | NA | AMD multi-GPU picker + 2-GPU split for Inkling 2 Small: no Inkling 2 in the fleet; our multi-GPU setup pre-exists |
| `15d8e56fe5` | NA | Models page catalog/label alignment: our page is `saguaro.py`'s (the `ffe1a3053b` row); no action |
| `3fe8d12eb0` | NA | installer tolerates non-UTF-8 product_name: Windows installer path, no Windows in the fleet |
| `c937f9fc2b` | NA | vswhere sorted by VS version: Windows/MSVC only |

**G. docs / tests / release (9 rows).** `9ea674b7f0` (hy4 attn_sub key map + Qwen4 PARITY.md regen),
`8f1b276883` (intel LINE_PATCH/KEEP_AMD tables), `b5dc4d8443` (setup docs sync), `dff99fe7fe` (row_top
GPU regression cases), `1571412dd8` (tiny models before PLE checks), `ab431aee28` (3.1), `8e0ab8597c`
(3.1), `fe30bf8203` (3.1), `8a7a111400` (3.1) - docs bucket, no action.

### 3.3 PolyStrata - the 29 in-window commits (count matches the plan) + the PR pass

Licence: MIT - credit in NOTICE when ported (section 6).

| hash | verdict | where / why |
|---|---|---|
| `9f2205e50` | 1.2 + 2.2 | the GR parity fix (section 1.2 CHECK) AND the Omni-Tree SAM fork threshold (`sam_match >= 5`, section 2.2); also the Q8_planes prefill guard (their engine, NA) |
| `886838713` | 2.2 | Omni-Tree v2, RO15 zero-replay burst, 128-slot MoE |
| `0aeb3d53d` | 2.2 | the Metal RO-GDN verify + Lattice-DDTree port (the structure to copy) |
| `451dcd32f` | AH | respect `g_gr_fast_override` in Q6_K GR-up MMA: ours is the single `gr_fast()` accessor (`fused_gr.cu`) |
| `2ed0726ce` | NA | 1.3: our wire key is explicit-bools-only (`serve/server.py:2509-2513`, `serve/qfn_engine.py:2003-2006`) |
| `e8e790d28` | NA | 1.3: no `wrap_reason` anywhere in our serve/ |
| `1cd980983` | NA | #677 `--vram-pool` expert cache recovery: no `--vram-pool` here |
| `d562ae115` | NA | 8GB Windows WDDM reserve floor: no 8 GB Windows card |
| `d7300dee2` | NA | CPU Q3_K/Q4_K 8-row kernels (AVX2) + WDDM floor: AVX-only hosts (12-09 precedent) |
| `51df0ddfc` | NA | wide_mmvq fast MMA pipeline + Q45K min-sum fix: `__CUDA_ARCH__ >= 800`-gated, no sm_80+ card |
| `f508e3fae` | NA | TC Q6_K GR-up MMA: sm_80+ gated (same rule) |
| `c6cb96f3c` | NA | wide_mmvq m16n8k32 TC kernels: sm_80+ gated (gap-side commit; same rule) |
| `0d6cb833e` | NA | fused shared-expert gate+up+SwiGLU+Q8_1 TC kernel: `__CUDA_ARCH__ >= 800` gate verified in the diff |
| `06772e4a3` | 2.4 | 256-thread full-block Q8_0 GR down + vec8 BF16 GEMV; no arch gate (verified); parity-gated port candidate |
| `05e3ad1a7` | 2.9 | native draft head through fast MMA (IDEA; ours `--mtp-q4`, `generate.cpp:1077-1078`) |
| `24cd977df` | IDEA | Metal M5 Ultra speedups (single-stream K-quant/Q8 decode, staged GR MMA, opt-in RO-GDN): the M5 kernels are NA (our Mac is Apple9/M2-class); staged GR MMA + RO-GDN are idea material for the Metal cluster |
| `e5d73873f` | IDEA | Metal multi-row GR MMA + batched GQA-4 HD=256 attention: same Metal-cluster rule |
| `711f9e6b5` | IDEA | Metal M5 Ultra MMA MoE + zero-barrier router + Omni-Tree SAM: the SAM idea folds into 2.2; the M5 kernels NA |
| `00cfd9ac7` | NA | #672 keep AUTO_PLE_DIRECT opt-in (Windows prefill fix): no such flag/subsystem here |
| `88dcc0ab1` | NA | 1.3: the DFlash2 L36 event race needs their df2 early-commit tap (absent); the SYCL link stubs are SYCL (NA) |
| `411e39ef1` | NA | #675 gate==4 +inf/NaN guards in `poly_route_256_t`: their Metal kernel, absent here (zero hits) |
| `b5b55ddad` | NA | the #675 merge (same row as `411e39ef1`) |
| `5a6fbeb61` | STATUS | the #674 merge (reasoning_loop_recovery wrap): smp-1212's do-not-repeat list |
| `7327f603a` | STATUS | #674 itself: smp-1212 |
| `446d121c7` | vehicle | the Track 2 Wave 2 + Omni-Tree v2 merge (substance: `886838713`/`06772e4a3`/`9f2205e50` rows above) |
| `07b96c894` | vehicle | the Track 2 Omni-Tree SAM merge (substance: the 2.2 rows) |
| `b67a66503` | vehicle | the Track 3 M5 Metal merge (substance: `24cd977df` row) |
| `1d124302a` | vehicle | the Track 2 DFlash2 taps / RO GDN verify / Lattice-DDTree merge (gap-side; substance cross-referenced below) |
| docs/bench: `1cc7ca06b`, `68b73081c`, `300848c2c`, `548a38ed8`, `c135c5e92` | docs | bench-result paths/merges, settings register - no action |

**The 107-commit gap** (`0903bdb96..`, committer time before the window - the branch-side half of the
Track 2/3 merges): per the do-not-repeat rule these are NOT re-classified. Their PRs are covered by
`REPORT-up-poly-1211` (verified against the branch copy `saguaro/q1-up-poly-1211`: #604 AH, #609 AH,
#613 P9 queued, #616-#668 all carry rows) and smp-1212 (#630/#659/#660/#661/#673/#674). The gap PRs
that survey did NOT cover are classified above: #594 NA (Windows upload prefetch), #595 docs,
#671 NA (their `strata_poly_mmq` cmake target), #672 NA (row above), #677 NA (row above), plus the
new in-window PRs in the table below.

**The PR pass (the plan's 56 updated-in-window; 5 merged: #676/#675/#673/#620/#611).** New rows only
(everything #604-#668 is STATUS via up-poly-1211/smp-1212; #673/#674 via smp-1212):

| PR | verdict | where / why |
|---|---|---|
| #594 | NA | prefetch VRAM experts ahead of Windows uploads: WDDM-specific |
| #595 | docs | community benchmark (RTX 3060 MTP graft) |
| #671 | NA | cmake: link `strata_poly_mmq` against host libstdc++ - their target, absent here |
| #672 | NA | row above (`00cfd9ac7`) |
| #675 | NA | row above (`411e39ef1`) |
| #676 | docs | RX 6700 XT bench (merged in-window) |
| #677 | NA | row above (`1cd980983`) |
| #678 | docs | Swift-Qwen4 Q4_K_XL bench on RX 6700 XT |
| #680 | 2.9 | setup: Swift Qwen4 GSQ-RCO family seed (IDEA-low; our GSQ-RCO packs pre-exist) |
| #681 | docs | Windows CUDA package bench |
| #682 | NA | `cudaStreamCaptureModeRelaxed` for their HIP inkling2_test: no inkling2 here; the enum is already in our `engines/qfn/metal/include/metal_compat/cuda_runtime.h:50` |
| #683 | 2.9 | count pinned next-layer expert uploads in H2D statistics (diagnostic IDEA) |
| #684 | NA | Hungarian locale: no locale system in our serve |
| #686 | NA | IQ4_XS AVX2 dot prefetch: AVX-only hosts |
| #687 | NA | Q4_K/Q5_K/Q6_K AVX2 dot prefetch: AVX-only hosts |
| #689 | docs | RX 6700 XT bench |
| #690 | NA | poly.14 follow-up (Metal LUT footprint, Windows uncached fallback, BGEN flush, warm-pin budget): the subsystems are theirs |
| #691 | NA | 1.3: PrefaultPool/RamPolicy - no such subsystem here |
| #692 | NA | 1.3: multi-row doorbell - our doorbell is the single-shot expert-hit ring (`expert_source.cpp:5422`, `layer.cpp:483`) |
| #694 | docs | AVX1 Windows bench |
| #695 | NA | sm_120a ptxas crash workaround: no sm_120 card |
| #696 | NA | RDNA1 gfx1011/1012 int8 prompt kernel: no RDNA1 card (ours is gfx1201) |

## 4. What the manager's card box owes (GPU steps, in order)

1. **The GLM-on-gfx1201 baseline (mortar)** - decode tok/s + prefill tok/s of OUR current build on
   gfx1201, standard protocol. Prerequisite for sizing 2.1/2.3; without it the wave is unsizable.
2. **The 1.2 GR-parity audit** - CPU read of `gr_parity.cpp` coverage (GR_FAST=1 default path, Q8/
   staged down, n=1..2 vs n>=3). If a gap is found: a GPU re-run on gfx1201 (the card that defaults
   GR_FAST=1) and the item moves to FOR-1.3.7-FINAL.
3. **The T4 rows/DSA arch audit (mangonel)** - confirm no GLM rows/DSA path silently requires sm_80+
   on sm_75 (2.5); a CPU+compile check mostly, a T4 run if a tier is owed.
4. **After any port** (1.1 race fix, 2.4 GR variant, 2.2 Omni-Tree): the named test suites on the
   affected cards - hy4_lane_concurrent (1.1, CPU), gr_parity + the engine regression (2.4), the
   draft-acceptance suites (2.2).

## 5. Open questions (the manager's)

1. **The Maya "76 PRs"**: not reproducible from the public repo at fetch time (159 open, 142
   non-draft; nearest cutoffs 77 opened since 11-25 / 72 updated since 12-01 / 14 updated in-window).
   What snapshot/cutoff was the plan's file? This survey covers every PR created or updated in-window
   plus the carry-overs the window's commits name - if the file had a filter (drafts excluded? a
   label?), point it at the definition and the delta will be re-checked.
2. **Section 1.1's licence call**: the plan says Maya code is ideas only, but `ac58f5ce41` is a
   crash-class fix in fork-shared files, and the two past Maya bug-fix ports (#941 at `a9a359a738`,
   #1590 at `d2e72e25aa`) landed as credited ports. Port (credited) or idea-only?
3. **The base mismatch**: the plan names `saguaro/q1-rel-137 (v1.3.7-rc4)`; this run surveyed at
   `cde67168cb` (1.3.7-rc1 + slot-picture-saves) because that is the worktree's head. Citations name
   files as THIS head carries them. If the report must be re-based onto rc4 (`8bae015fe3`), say so.
4. **Section 2.2's design pass**: who owns it, and does Omni-Tree/SAM compose with the burst-a/b1/b2
   line and `docs/design/burst-edit.md`'s invariants as written, or does the design pass precede the
   hardening queue too?
5. **Multi-GPU ling**: does any shipped config run ling with ngpu >= 2 (1.1's reachability)? The port
   is owed either way (the code ships), but the answer sets the urgency.
6. **The 1.2 audit's timing**: the only unclosed section-1-class item; CPU-only, ~1 agent-hour. This
   run or the next?

## 6. Licence

- **PolyStrata/Strata: MIT.** Ported items (2.2's cluster, 2.4, and any 3.3 port) carry credit in
  NOTICE per the plan.
- **Project Maya: ideas only** per the plan - sections 2.1/2.3/2.5-2.8 are idea material, not code
  drops. The single exception proposed is 1.1 (`ac58f5ce41`, crash class, fork-shared files, the
  #941/#1590 credited-port precedent) - the manager's call (open question 2).
- No upstream code from either repo was copied into this worktree by this survey (report-only run).

## 7. Record

- Branch `saguaro/q1-up-maya-poly-1213`, base `cde67168cb` (VERSION 1.3.7-rc1 + slot-picture-saves;
  the plan's rc4 is `8bae015fe3` on `saguaro/q1-rel-137-rc4` - open question 3).
- Window 2026-12-11 21:45 PST = 2026-12-12T05:45:00Z. Counts verified at fetch: Maya 79 commits on
  main (`b770796804..ab431aee28`), 13 in-window (matches the plan), 66 via the wave merge `8a7a111400`;
  PolyStrata 29 in-window commits (matches), 5 PRs merged in-window (#676/#675/#673/#620/#611),
  56 PRs updated in-window (matches); Maya "76 PRs" NOT reproducible (open question 1).
- Inputs reconstructed (deviation disclosed in section 0): the plan's `plans/q1/upstream-1213/*`
  files are absent from the worktree and every ref; the plan's clones are outside the worktree (the
  run rules forbid reading them). Rebuilt with `gh` (read-only), `git fetch origin`, and a fresh clone
  at `scratch/polystrata-1213` (main `88dcc0ab1`) - the same deviation the 12-07/12-09/12-11/12-12
  intakes documented.
- Method: no per-PR diffs fetched for classification (title + body + tree verification), except the
  fix commits whose diffs the classification needed (`ac58f5ce41`, `9f2205e50`, `0d6cb833e`,
  `06772e4a3`, `8d7f81de59`, read from fetched objects). Do-not-repeat lists checked (smp-1212's 38
  items; up-poly-1211's 76 commits + 80 PRs - verified against the branch copy at
  `saguaro/q1-up-poly-1211`; the 38 `saguaro/q1-port-*` branches).
- Working data: `scratch/upstream-1213/` (maya_open_prs.tsv, poly_open_prs.tsv, poly_prs_window.tsv,
  maya_commits.txt, poly_commits.txt, poly_gap.txt, prev_smp1212.md, prev_poly1211.md, maya_ds4_model.cu)
  and the clone `scratch/polystrata-1213` - all gitignored.
- No code changed, nothing built, no GPU touched, no sub-agents, no questions asked mid-run; relative
  paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`, no `git add -A`. The PLAN file stays
  uncommitted; this REPORT is force-added past the shared `info/exclude` (line 1143, the house way -
  cf. `3ed8498dad`). No attribution trailers. Commits: batch 1 (scope/top-5/section 1), batch 2
  (section 2), batch 3 (this one).