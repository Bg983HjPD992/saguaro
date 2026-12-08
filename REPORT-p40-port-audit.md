# REPORT-p40-port-audit.md - the 1.3.6 port branches against Pascal sm_61 (the P40)

Read-only audit, per PLAN-p40-port-audit.md. Base: saguaro/dev (ec20e9978). Scope: every `saguaro/q1-port-*`
branch (39 of them, incl. the empty `card-batch` placeholder), each classified for P40 impact - **none / same path /
new path / disabled** - with what to measure on the P40 in the card batch and any port that would break or slow the
P40 build. No code changed, no GPU run, no engine run, no nvidia-smi; the only tool executed was the repo's own
CPU-only source gate `tools/check_pre75.py`, run against an export of every branch (results below). Nothing outside
the worktree was read, listed or written; temp files live under scratch/p40-audit/ (gitignored).

The plan's "never commit REPORT/PLAN files" line yields to the run brief's explicit "write and commit it" - the
precedence the sibling port reports recorded (9d2234182, d38c6bec3, ff2e8b2b7); this report is force-added past the
shared info/exclude that names it (line 837), the house way; the PLAN stays uncommitted.

## 1. What the P40 is in this tree

- The P40 is sm_61 (Pascal, no tensor cores). It needs a **CUDA 12.x toolkit**: CUDA 13 dropped sm_61 (tools/build.py
  refuses a CUDA 13 toolkit for Pascal/Volta up front; several port reports note the same).
- Engine CC floors (saguaro.py CC_FLOORS / the *_fit modules): **QFN (saguaro-qfn: Qwen3.8-Flash-Next, Qwen4) 61**,
  **DS4 (maya-ds4/saguaro-ds4) 61** (Pascal on again since 1.2.8 P3), **Ling (saguaro-ling) 61**, **GLM (maya) 60**,
  **Inkling 2 (saguaro-ik2) 60**; MiniMax 70/80 and **Hy4 70 (tensor-core only) are refused on Pascal**. docs/SPEEDS.md
  measures the P40 on Qwen3.8-Flash-Next and Qwen4 only (17.8/411 and 70.0/990 one card; 30.8/302, 18.1/339, 55.0/704
  on 2x P40); GLM/DS4/Ling/ik2 on a P40 are buildable but have no served/measured row.
- The repo's Pascal gate is **tools/check_pre75.py**: it reads the sources of the Pascal-tier targets (saguaro-ik2,
  saguaro-ling + its CUDA tests, maya-ds4 with its maya_kernels/maya_kernels_cpu/maya_spec link line, and engines/qfn's
  strata/strata_kq/strata_kq_tab) as an sm_61 pass sees them (`__CUDA_ARCH__=610` + the build's own macros) and fails
  on any unguarded sm_70+ device intrinsic (__nanosleep, wmma, __reduce_*/__match_*_sync, grid sync, mma.sync/wgmma/
  ldmatrix/cp.async PTX). The `maya` (GLM) executable is **not** in the scan set (see open question 1).
- Pre-existing sm_75+ gates that leave the P40 on the old path (base behavior, not changed by any port): the WMMA/
  tensor-core kernels (sm_70+), moe_fused_iq.cu's `native_supported` refusing non-Q2_0 pairs on t75, and the QSA
  thread/tiled scorer's sm75 default (opt-in elsewhere via SAGUARO_SCORES_THREAD). The P40 runs the FP32/DP4A kernels.

## 2. Method

1. Inventoried all 39 `saguaro/q1-port-*` branches: commits over the base, files changed (report-only branches
   filtered), and each branch's own REPORT/card-script P40 statements.
2. Generated the code diff of every branch (scratch/p40-audit/diffs/) and grepped the added lines for sm_70+
   intrinsics, arch guards (`__CUDA_ARCH__`, 700/750, SAGUARO_PRE75_BUILD, SAGUARO_USE_HIP/__HIPCC__) and switch
   defaults.
3. Ran `tools/check_pre75.py` against a sparse export (CMakeLists.txt, src, include, tests, engines, tools) of the
   base and of **every one of the 39 branches** (scratch/p40-audit/pre75.txt): **rc 0 everywhere** - 181 CUDA sources
   at the base, 182 on hip-int8-prefill and poly-draft-head (each adds one .cu to the scanned set, both clean).
4. No port adds a new sm_75+ gate; the gates above are the base's. No port changes a switch default that turns ON on
   the P40 except the three unconditional host-side correctness/robustness ports noted below (memhold, robustness,
   ple-reader-lock) and ling-topk (numerics-identical, ON as upstream ships it).

## 3. Per-port P40 impact

Verdicts: **none** = nothing the P40 build or runs touch; **same path** = compiled in but the default run is
bit-identical (switch off / HIP-only / refused); **new path** = the default P40 run takes new code; **disabled** =
the port's feature exists but is off (or refused) on the P40 unless explicitly turned on.

### 3.1 Report-only or empty branches - P40 impact: NONE (14)

No code file changed; the tree is byte-identical to the base apart from the report/script:
basalt-drafter-graphs (bug class absent), basalt-glm-kv-int8 (ALREADY-HAVE), basalt-sizing (ALREADY-HAVE),
card-batch (0 commits - the manager's placeholder), poly-batchmtp-prefix, poly-defect-audit, poly-hip-gdn-scan,
poly-indexer-tiled, poly-looped-sidecar (evaluate: not held), poly-qwen4-fusion, poly-stage-next,
qwen4-toolcall-serve, strata-dflash2-hip, strata-mixed-pack-t4. Nothing to measure, nothing to build differently.

### 3.2 QFN (saguaro-qfn) - the engine the P40 serves for both Qwen models

| Port | Switch / shape | P40 verdict | What to measure on the P40 |
| --- | --- | --- | --- |
| basalt-gate-expf | SAGUARO_GR_EXPF_GATES, a **build option**, default OFF; fused_gr.cu + cvec.cu | **disabled** (default build bit-identical); its report grades P40 sm_61 APPLY (strata_kernels compiles for CUDA) | Only for a separately-built ON arm: the parity gates on BOTH arms (cvec_parity, gr_parity, fused_gr_check), tools/qfn/kl.py OFF-vs-ON, decode tok/s of the precise expf (run.sh parity/ab/kl) |
| basalt-draft-costing | SAGUARO_SPEC_CAL / SAGUARO_SPEC_DRAFT_RULE, default OFF; host-side draft policy | **disabled**; default run same path | None owed unless a switch arm is graded; the P40 Qwen4 row uses drafting, so an ON arm would show in acceptance - host-side arithmetic, no kernel moves |
| strata-c1-drafting | SAGUARO_SUFFIX_CONS / SAGUARO_SUFFIX_DIGIT0, unset = plain lookup; host-side SuffixDrafter | **disabled**; default run same path | Only if graded: bench/c1json (the port's own driver) plain vs consensus/numeric arm, greedy-ids identity via --ref |
| strata-mtp-vram | SAGUARO_MTP_VRAM_RESERVE, default OFF; host-side start plan | **disabled**; its report: P40 APPLIES - "the tight-card ladder is its everyday shape" | If graded: run.sh test + check + ab at ARCH=61 (CUDA 12.x); expect the ladder note lines to fire on 24 GB; the POS evidence is a production config that used to fail at MTP init now starting |
| gu-nt512 | SAGUARO_GU_NT512, unset = the card's default: ON at cc 12.0/8.9, **OFF at 6.1**; new NT=512 expert kernels compiled into iq_kernels.cu (sm_61-clean) | **disabled on the P40 by default**; kernels compile but are not dispatched unless =1 | Only if =1 is graded: the few-SM A/B (upstream's own note: "P40 ... 14 SM - the few-SM case ... worth a card A/B"); bit-identical by construction, so exactness is free and only tok/s is owed |
| poly-draft-head | SAGUARO_MTP_HEAD2, opt-in OFF; mtp_head2.cu joins strata_kernels (scan set 182, clean; "CUDA and HIP only") | **disabled**; the 2-bit head copy costs 152 MiB VRAM when on (a real fraction of a 24 GB card) | Only if graded: the draft A/B - guesses change so answers CAN turn where two tokens are close (exactness/KL owed, not a free same-tokens port); the engine's "the draft's guesses from a 2-bit copy" line confirms it took |
| poly-basinkv | SAGUARO_BASINKV* default OFF; **no production caller** - basinkv.cpp/.cu build only into basinkv_host_test/basinkv_test, not into strata/strata_kernels | **none** for the served engine (the P40 engine build does not even compile it); inert switch | Compile gate only: run.sh build (BACKEND=cuda ARCH=61) then basinkv_test; its report admits P40 at the floor, no owed survey row |
| hip-kv-graphs | SAGUARO_KV_GROW_KEEP default on, but the whole block is `#if defined(SAGUARO_USE_HIP)` | **same path** - CUDA builds unchanged, byte-identical; its report: "T4/P40 batches are unaffected; no CUDA card time is owed" | None |
| hip-int8-prefill | SAGUARO_PF_FUSED_DIR / SAGUARO_PF_I8, default OFF, WMMA **HIP-only** (`__HIPCC__` guards; i8_dir.cu compiles as a stub on CUDA, scan set 182 clean) | **same path** on CUDA; the switches are inert on a P40 build | None |
| idx-fp16-rope-lazy | SAGUARO_IDX_FP16 (setter **refuses off HIP** - CUDA keeps f32 keys by design) + SAGUARO_ROPE_TABLE_LAZY (opt-in OFF) | **disabled / same path**; its report's own P40 item is a smoke ("the keys stay FP32") | Smoke only: a P40 run confirms f32 keys and no refusal; ROPE_TABLE_LAZY=1 would be a new path (table left out, only with the native rope + indexer kernels on) - measure the VRAM saved, and the two refusal lines stay correct |
| mmap-page-bound | three SSD expert page-cache flags, **all default off**; host-side FileExpertSource | **disabled**; default run same path | Only if graded (an SSD-expert config): the port's card script - LRU page-cache hit/miss and eviction behavior, exactness of the expert bytes |
| basalt-memhold | no switch; lock_resident hardening (256 MiB chunks, soft-to-hard RLIMIT raise, named-limit note), host-side (engines/qfn + src/platform) | **same path** (always on, robustness only; the new note appears only under a low ulimit -l) | None owed on the GPU; the memlock note is a host behavior |
| basalt-robustness | no switch; expert_source job_of reset on dispatch exit + residency-table guard, host-side | **same path** (always-on bug fix on the expert-cache dispatch the P40 runs) | None owed |
| ple-reader-lock | no switch; PLE reader worker submits outside its lock, collect spins 2 ms, host-side | **same path** (always-on concurrency fix) | Optional: the port's card script ab (before/after engines, same tokens) if the manager wants the row |

### 3.3 DS4 (maya-ds4 / saguaro-ds4) - offered on the P40 (DS4_MIN_CC 61), no measured P40 row

| Port | Switch / shape | P40 verdict | What to measure on the P40 |
| --- | --- | --- | --- |
| ds4-decode-graphs | SAGUARO_DS4_GRAPHS opt-in OFF (one cudaGraphLaunch per decode window, fail-closed disarm); src/ds4 + maya_kernels | **disabled**; its report: P40 sm_61 applies, **CUDA 12.x toolkit required** | If graded: the graphs' state line, same-state GC exactness (multi-row-prompt caveat), eager-against-graphs tok/s (run.sh per class) |
| ds4-layer-yield | SAGUARO_DS4_LAYER_YIELD opt-in OFF, one GPU only; host-side pause/yield + ds4_model.cu | **disabled**; its report: P40 APPLIES to a single-P40 DS4 build (check_pre75 rc 0 cited there too) | If a single-P40 DS4 config exists: --yield-check exactness, then agent_bench ttft ON vs OFF; --parts-check once for the lend_hold refactor |
| maya-1045 | **no new switch** - rides the existing --ssd-cache / SAGUARO_DS4_RAM_TIER; RAM-store size classes, host-side store + ds4_model.cu init_store | **disabled by default on NVIDIA** (the setup writes --ssd-cache only on AMD under Linux); same path unless the deployment turns the store on; when on: **new path** (more experts in the same RAM, +24% upstream) | Its report grades the T4/P40 rows "if ssd-cache is on": with the store on - the store's load/decode lines, experts read in at load (GB and count), greedy same-tokens A/B old-vs-new store (a cache: no arithmetic moves) |

### 3.4 GLM (maya) - CC floor 6.0 so a P40 could run it, but no served/measured P40 GLM row; the ports' own scripts grade P40 build-only

| Port | Switch / shape | P40 verdict | What to measure on the P40 |
| --- | --- | --- | --- |
| glm-hc3-deadlock | **no switch, always on** (correctness): the hc grid-barrier kernels launch via cudaLaunchCooperativeKernel, refusing grids that cannot be coresident and falling back to the barrier-free reference path; glm_fast.cu + the HIP mapping | **same path for every engine the P40 serves** (DS4 never calls the hc kernels; the change is in the GLM path); the new launch is a host API valid from CC 6.0, so the sm_61 compile and the fallback are sound | Build only: the maya target at ARCH=61 (CUDA 12.x) - its run.sh's P40 mode; no card row owed ("GLM is not served there either") |
| maya-630 | SAGUARO_GLM_ROUTE_ONE **on by default** as upstream (=0 off) - but it moves only the GLM decode's route kernel | **new path for a GLM-on-P40 run only** (default on); none for the served Qwen engines | Build only per its report ("P40 sm_61 - build only: GLM is not served there", no card row owed); glm_route_one_test is a GPU test for the manager on a class that serves GLM |
| maya-960 | SAGUARO_GLM_DEMOTE / SAGUARO_GLM_ADMIT default OFF; GLM VRAM/RAM tier policy | **disabled**; build-only on the P40 | Its report: run the ab there only if a P40 GLM config exists and the manager wants the row |
| maya-1166 | SAGUARO_GLM_LOOKUP unset = off; host-side GlmLookup + glm_dflash.cu wiring | **disabled**; build-only on the P40 | None owed (GLM not served on the P40) |

### 3.5 Ling (saguaro-ling) - offered on the P40 (LINGF.MIN_CC 61)

| Port | Switch / shape | P40 verdict | What to measure on the P40 |
| --- | --- | --- | --- |
| ling-topk | **no switch, ON unconditionally** as upstream ships it (numerics identical, proven three ways); build_target_dist is host-side CPU code in ling_main.cu (the sm_61 build compiles it; check_pre75 clean) | **new path - the only port that changes a served P40 engine's default behavior** (the sampler's top-k in one pass; the GPU kernels do not move) | Its report: P40 YES ("Ling is sm_61+ ... the P40 takes the FP32/DP4A kernels; needs a CUDA 12.x toolkit"), `run.sh p40`: sampled-decode tok/s with top_k set and T > 0 (upstream's +18% is gfx1100's; on the launch-bound P40 box the end-to-end effect may be smaller), plus the same-tokens A/B (the dist is identical by construction; the card run is the manager's proof) |

### 3.6 Hy4 (maya-hy4) - refused on Pascal (HY4F.MIN_CC 70, tensor-core only)

| Port | Switch / shape | P40 verdict | What to measure |
| --- | --- | --- | --- |
| hy4-lend | SAGUARO_HY4_LEND opt-in OFF; src/hy4 kernels + bookkeeping | **none** - the engine is not offered on a Pascal card at all; its report: "P40 sm_61 - N/A ... the script refuses politely" | None |

### 3.7 Serve layer / Mac

| Port | Switch / shape | P40 verdict | What to measure |
| --- | --- | --- | --- |
| maya-941-metal | Metal half (slots, snapshots): Mac only. Server half (serve/server.py's StrataEngine): a cancelled/disconnected request sends PAUSE keep instead of STOP when the engine says `pause` in READY and SAGUARO_CANCEL_STOP != 1 - **on by default**, host-side | Metal half **none**; server half **new path on cancel** for any pause-capable line-driver engine a P40 box serves (QFN's batch driver is unaffected); its report: "P40 sm_61 APPLIES the same way if a pause-capable config exists" | Only with a pause-capable P40 config: cancel a request mid-answer, then ask the follow-up - the second turn's prompt read should be skipped (the kept state) and the tokens identical to an uninterrupted run; SAGUARO_CANCEL_STOP=1 restores the old STOP |

### 3.8 HIP-only (gfx1201) - P40 impact: NONE

poly-hip-gdn-mma (the gfx12 chunked-GDN WMMA kernels; its report: "T4 (sm_75), P40 (sm_61), Mac Metal - DO NOT
APPLY: HIP-only change"); hip-int8-prefill and hip-kv-graphs above are CUDA-inert for the same reason.

### 3.9 Inkling 2 (saguaro-ik2) - offered on the P40 (MIN_CC 60), untouched

No port branch changes a single src/ik2 file: impact **none**, nothing to measure.

## 4. Ports that would break or slow the P40 build: NONE found

- `tools/check_pre75.py` is **rc 0 on the base and on all 39 branches** (scratch/p40-audit/pre75.txt): no unguarded
  sm_70+ device intrinsic enters any Pascal-tier target on any branch. The two branches that add a scanned source
  (hip-int8-prefill's i8_dir.cu, poly-draft-head's mtp_head2.cu) are clean at 182 sources.
- The manual grep of the added lines confirms it: the only intrinsic-looking hits are context lines, HIP-only blocks,
  or the host API cudaLaunchCooperativeKernel (CC 6.0+, with a fallback).
- No port raises a CC floor, adds an sm_75+ gate, or changes a default that turns ON a numerics-changing path on the
  P40. The default-on changes a P40 build does get are: ling-topk (numerics-identical sampler), glm-hc3-deadlock
  (a deadlock fix with a fallback, GLM-only), and the three host-side robustness ports (memhold/robustness/
  ple-reader-lock) - none can slow the P40's kernels; the first is a CPU-side speedup.
- Build-environment caveat that predates every port and applies to all of them: the P40 needs a **CUDA 12.x toolkit**
  (CUDA 13 dropped sm_61); tools/build.py refuses 13 for Pascal up front. Several ports' reports say the same.
- The GLM target (`maya`, src/program/generate.cpp + maya_engine) is outside check_pre75's scan set although GLM's
  floor is cc 6.0 - see open question 1. The GLM ports' diffs were grepped by hand: no new device intrinsics.

## 5. Tests run and their results

The plan names no test module (read-only audit). What ran, all CPU-only, in this worktree:

- `tools/check_pre75.py` against a sparse export (CMakeLists.txt, src, include, tests, engines, tools/check_pre75.py)
  of saguaro/dev and of every one of the 39 q1-port branches - **40 runs, all rc 0** (181 sources at the base and on
  37 branches; 182 on hip-int8-prefill and poly-draft-head). Log: scratch/p40-audit/pre75.txt.
- Per-branch diff generation and pattern greps (intrinsics, arch guards, switch defaults) - scratch/p40-audit/diffs/.
- No repo test module ran (none named by the plan; nothing in the tree changed, so none was owed).

## 6. GPU tests left to the manager (none run here)

The P40 rows the audit owes, per section 3 - a P40 build needs ARCH=61 with a CUDA 12.x toolkit:

1. **ling-topk** (the only default-on change to a served P40 engine): `run.sh p40` - sampled-decode tok/s with
   top_k set and T > 0, plus the same-tokens A/B (run.sh exists on the branch).
2. **strata-mtp-vram**: test + check + ab at ARCH=61 if graded (the tight-card ladder is the P40's everyday shape;
   expect the note lines; the POS evidence is a formerly-failing production config starting).
3. **ds4-decode-graphs**: graphs' state, same-state GC exactness, eager-vs-graphs tok/s - if a P40 DS4 config is graded.
4. **ds4-layer-yield**: --yield-check exactness + ttft ab - if a single-P40 DS4 config exists.
5. **maya-1045**: store lines + experts-read count + same-tokens A/B - only if the P40 deployment runs --ssd-cache.
6. **basalt-gate-expf**: parity gates on both arms + kl.py + tok/s - only if the ON arm is built for the P40.
7. **poly-draft-head / gu-nt512 / strata-c1-drafting / basalt-draft-costing / mmap-page-bound / idx-fp16-rope-lazy**:
   only if their switches are graded on the P40 (all default-off/disabled there; draft-head and gu-nt512 owe an
   exactness/KL or A/B row when on, the rest are host-side).
8. **maya-941-metal's server half**: a pause-capable P40 config's cancel-then-follow-up behavior (tokens identical,
   prompt re-read skipped).
9. Build-only, no card time: the maya (GLM) target at ARCH=61 for glm-hc3-deadlock / maya-630 / maya-960 / maya-1166;
   basinkv_test's compile gate (BACKEND=cuda ARCH=61) for poly-basinkv.
10. The real nvcc compile of every branch's P40 build (no toolkit on this box) - the first real sm_61 compile is the
    manager's; check_pre75's rc 0 is the source-level guarantee, not a compiler's.

## 7. Open questions

1. **check_pre75's scan set excludes the `maya` (GLM) target** although GLM's CC floor is 6.0 ("every Pascal card",
   saguaro.py:884) and a P40 build can compile it (the glm-hc3 card script builds it at ARCH=61). A future GLM kernel
   change could break the P40 GLM build without the gate noticing; the GLM ports were only hand-grepped here. Worth
   adding the maya target to the scan set (or a documented reason it stays out).
2. "Passed" is not a repo flag: 23 of the 39 branches carry a review trail, every one ending MERGE /
   MERGE-WITH-NITS or (maya-960, whose FIX-FIRST findings 1-3 were fixed in-branch and 4-5 dispositioned) "merge-
   ready per the review" - no FIX-FIRST stands open on any branch head; the strata-mtp-vram review cycle likewise
   ended MERGE-WITH-NITS after H1's revert. The other 16 (mostly the report-only branches, plus gate-expf, memhold,
   robustness, hip-int8-prefill, hip-kv-graphs, ling-topk, maya-630, ple-reader-lock, poly-draft-head,
   poly-hip-gdn-mma, strata-c1-drafting and the empties) have no review commit. The audit covered all 39 regardless,
   so the verdict filter changes nothing.
3. Deployment facts the repo cannot answer, each gating a P40 row above: does a P40 deployment run --ssd-cache
   (maya-1045), a pause-capable line-driver config (941), a single-P40 DS4 config (layer-yield, decode-graphs), a
   P40 GLM config (630/960/1166)?
4. The card-batch branch is empty (0 commits): the batch's composition is the manager's; sections 3 and 6 are the
   audit's input to it.
5. CUDA 13's sm_61 drop makes the CUDA 12.x toolkit a standing requirement for every P40 build and every port here
   that adds a kernel - a toolchain fact, not a port defect, but it bounds which manager boxes can compile the batch.

## 8. What changed, files

Nothing in the tree changed: this is a read-only audit. Files created (all untracked): this report (committed with
-f past info/exclude:837) and the scratch evidence under scratch/p40-audit/ (branches.txt, files.txt, diffs/*.diff,
pre75.txt; the per-branch tree exports were deleted after the gate runs). serve/qfn_engine.py untouched (no engines/
change, the extractor rule not engaged); saguaro.py/VERSION/CHANGELOG untouched. No attribution lines; named-path
commit (this one file); no sub-agents; no GPU, no engine, no nvidia-smi.