# REPORT-port-strata-dflash2-hip - dflash2 for q4_lite geometry on HIP Wave32 WMMA (Strata PR #8605)

Plan: PLAN-port-strata-dflash2-hip.md. Source: REPORT-up-strata-1207.md top-10 item 7 (recovered from this
repo's git history at 14085eb51 into scratch/REPORT-up-strata-1207.md; the plan's /data/llm path was not
opened - off-limits under the run brief). Base: saguaro/dev @ ec20e9978 (VERSION 1.3.5-dev; the plan's target
1.3.6 is the release process's, noted).

## 0. Verdict - the item does not apply; NO CODE CHANGED

Every mechanism PR #8605 changes either does not exist in our `engines/qfn` or is unreachable by any pack our
product can load:

1. **q4_lite geometry (N=2048 / NH=16 / NKV=2)** - our tree refuses DFlash2 for Qwen4 by design
   (generate.cpp:3571-3577), the only DFlash2 pack in our ecosystem is the Flash-Next one (N=2560 / NH=32 /
   NKV=8 - exactly the shape our hardcoded kernels implement), the pack tool was pruned from the tree, and the
   setup surface never offers QFN's DFlash2 for any model besides the CLI opt-in. A faithful port would be
   dead code (and the gate-widening alone would be harmful - see §2a).
2. **The hardcoded 2560/80 ring-log constants** - the LogChunk / log_flush / rebuild / flush_slot mechanism
   does not exist in our tree at all (zero grep hits; our ring holds only committed rows, no context log and
   no rebuild path). There is nothing to fix (§2b).
3. **The HIP Wave32 WMMA attention kernel** (`attn_part_wmma_gfx11_kernel`) - we never ported Strata's
   f-0226-q4-hip WMMA work; our HIP DFlash2 runs the scalar `attn_part_kernel`, which I read in full and which
   has no wave64 assumption - it is wave32-safe as it stands (§2c).

The survey classed the item PORT (not 'evaluate') but with an explicit verification instruction - "the Qwen4
geometry on HIP wave32 and the ring-log constants are the gap to verify" - and §2 is that verification. The
gaps named do not exist in our tree, so per the plan's rule ("If the report marks it 'evaluate' or conditional,
answer that first in a REPORT and stop if it does not apply") and the no-code precedent of the sibling port
tasks - d6a57cf0d (REPORT-port-basalt-drafter-graphs: "porting it would be dead code, which the plan's 'port
EXACTLY what the upstream PR does' rule does not license"), ff2e8b2b7 (REPORT-port-poly-defect-audit),
1bd6798b2 (port-poly-qwen4-fusion) - **this report is the deliverable and the port stops**: nothing built,
nothing ported, no switch, no NOTICE change, no card script (the plan's card rule - exactness + speed on vs off
per class - presupposes a ported change with a switch; ff2e8b2b7 recorded the same reasoning).

## 1. What PR #8605 is, and what it does

Niko1221/Strata PR #8605, "[Engine] dflash2: support q4_lite (N=2048, NH=16, NKV=2) on HIP Wave32 WMMA and
scalar attention", author MoFaye, branch `pr/dflash2-q4lite-hip`, one commit `5a3a67a62a2465541fcafd251ac6d3b33451184b`.
**State: CLOSED without merging** (closedAt 2026-12-08T09:17:50Z, mergedAt null, no mergeCommit - snapshot
drift from the 12-07 survey, which recorded it open; its cross-referenced CUDA-side PRs #7797/#7927 are also
unmerged per the PR body). Three files, +63/-43:

- `engine/include/strata/kernels/dflash2.hpp` (+2/-1): `df2_attention` gains trailing `int n_head = 32, int
  n_kv = 8` parameters.
- `engine/src/kernels/cuda/dflash2.cu` (+34/-22): `attn_part_kernel` and `attn_part_wmma_gfx11_kernel` take
  `n_head`/`n_kv` and derive the grid themselves (`n_qg = n_head >> 2`, `gqa = n_head / n_kv`,
  `qg_per_kv = gqa >> 2`, `kvh = qg / qg_per_kv`, `g0 = (qg % qg_per_kv) * 4`) instead of assuming NH=32 /
  NKV=8 / GQA=4; `attn_merge_kernel` likewise; the CUDA tensor-core path is gated `tc_ok && n_head == 32 &&
  n_kv == 8`; the launches move from `dim3(kDf2Kv, ...)` to `dim3(n_qg, ...)`.
- `engine/src/core/dflash2.cpp` (+27/-20): the load gate accepts a second shape - `flash_next_shape`
  (NH==32, NKV==8, N==2560) or `q4_lite_shape` (NH==16, NKV==2, N==2048), HD/rank/L/window checks unchanged;
  `record_block` reads the dynamic-convolution stride from the pack (`dyn_stride = find(akp).rows`,
  `dyn_half = dyn_stride / 2`) instead of the hardcoded 640/320, and passes `NH_, NKV_` to `df2_attention`;
  the ring-log paths (`log_flush`, `rebuild`, `context`) replace the hardcoded 2560/80 Q8_1 strides with
  `N_` / `N_ / 32`.

Their benchmark (RX 7900 XTX gfx1100, ROCm 7.2, Qwen4-35B-A3B UD-Q4_K_S, 512 tokens greedy): MTP `--spec 4`
baseline 95.78 tok/s (2.23 tok/rnd) -> DFlash2 `--spec 8 --draft-conf 0.15` with `STRATA_DF2_PRIO=1` +
`STRATA_Q4_OPT` + MoE RPW=1: 186.88-188.22 tok/s (3.84 tok/rnd, 64.5 % acceptance, 1.56 ms/rnd draft time).
License: Strata is MIT and NOTICE.md already credits it (survey §0, §7.5) - moot here: nothing crosses over,
no NOTICE change.

## 2. The verification the survey asked for, part by part

### 2a. Qwen4 geometry: no reachable pack, refused by design

- **Qwen4 refuses DFlash2 explicitly**: engines/qfn/src/program/generate.cpp:3571-3577 - "Qwen4-35B-A3B: the
  MTP drafter is its own block (--mtp <GGUF>, or tools/mtp_from_gguf.py's folder); DFlash2 is Flash-Next's" -
  `--draft dflash2` on a kQwen4 geometry clears the choice with "the MTP drafts".
- **The only DFlash2 pack in our ecosystem is Flash-Next's**: engines/qfn/strata_control/drafting.py:84-90
  (live code - strata_control is QFN's own package, serve/qfn_engine.py:10/:32 imports it) pins
  `incoai/Qwen3.8-Flash-Next-DFlash2` (Apache-2.0, revision a22a1744e85c17364dcc54a6a420af7135d4c7f6, 1.2 GB
  safetensors -> the ~0.76 GB Q8 runtime pack). That pack's geometry is N=2560 / NH=32 / NKV=8 / HD=128 -
  exactly what the load gate (src/core/dflash2.cpp:170: `NH_ != 32 || NKV_ != 8 || HD_ != 128 || rank_ != 256
  || N_ != 2560 || L_ > 8 || window_ + 16 > kRing`) and the hardcoded kernel constants implement
  (kDf2Kv=8 / kDf2Gqa=4, include/strata/kernels/dflash2.hpp:14-15; the 32-head/8-kvh grid, dflash2.cu:110/116/
  125/144/253-268/691/693; the dyn 640/320, dflash2.cpp:245/451/462/466/476; the member defaults
  include/strata/core/dflash2.hpp:98). drafting.py:8-12 says the same product-side: dflash2 is "the DFlash2
  block drafter ... for Qwen3.8-Flash-Next", and "DFlash2 for another model" is a choice that "does not stop
  the start" - i.e. never applies.
- **The pack tool is not in the tree**: `tools/dflash2_pack.py` was deleted by the prune f5ec61040 ("prune
  engines/qfn: Saguaro uses QFN's engine, its build and the generator's code, not the vendored whole product");
  the references to it (generate.cpp:976/:1225/:6617, include/strata/core/dflash2.hpp:6, drafting.py:84) are
  stale - pre-existing, unrelated to this item, flagged in §6.3, no action. No tool in the tree can produce a
  Qwen4-shaped pack, and no Qwen4 DFlash2 weights are pinned anywhere.
- **DFlash2 is a narrow opt-in even for Flash-Next**: generate.cpp:6613-6617 - it needs `--mtp` (as the
  fallback) and `--spec 2` or more, a native pack, one card and the CLI run ("not --serve, --batch or a layer
  split"); the QFN setup's drafting surface is the Lamina MTP layer (tools/qfn_calibrate.py:1-2, "does the
  Lamina MTP layer make THIS PC faster"); saguaro.py's `--draft dflash2` offer is GLM's - a different drafter
  in a different engine (saguaro.py:593-597, DFLASH = Anbeeld/GLM-5.3-Flash-DFlash2-GGUF, CC BY-NC-ND 4.0,
  src/core/glm_dflash.cu); docs/MODELS.md:381-392: Qwen4's opt-in drafter is DMTP
  (Piggy12/Qwen4-35B-A3B-dmtp), and docs/MODELS.md:364-370: the engine's kernels are compiled for Qwen4's and
  Flash-Next's sizes alone.
- **A faithful port would be dead code, and the dangerous half of it would be worse than nothing.** For the
  Flash-Next pack the PR's kernels are algebraically identical to ours (n_head=32, n_kv=8 -> n_qg=8, gqa=4,
  qg_per_kv=1, kvh=qg, g0=0: the same partials indexing, the same Q/block loads, the same merge and 4096-wide
  quant row; dyn_stride = find(akp).rows = 640 today, dyn_half = 320; the same launches) - so the port changes
  no reachable behavior, and its only effect would be to widen the load gate to accept a geometry (N=2048 /
  NH=16 / NKV=2) that nothing in our product can supply and that our engine explicitly refuses for Qwen4.
  Porting the gate-widening *without* the kernel threading would be actively harmful: the gate is the
  hardcoded kernels' precondition - a q4_lite pack that passed it would be miscomputed (attn_part_kernel reads
  q as [row][32][128] and the rings as 8 kvh). And making our tree actually serve Qwen4 DFlash2 (overturning
  generate.cpp:3571-3577, obtaining or packing Qwen4-shaped weights, deciding the serve/batch/split scope) is
  a product change beyond a port - one upstream itself has not landed (the PR is closed unmerged; #7797/#7927
  unmerged). The plan's "port EXACTLY what the upstream commit(s)/PR do" does not license porting dead code
  (precedent d6a57cf0d, quoted in §0).

### 2b. Ring-log constants (2560/80): the mechanism does not exist in our tree

- Zero hits tree-wide in engines/qfn for `LogChunk`, `log_flush`, `flush_slot`, `h_logq`, `h_logd`, `rb_q_`,
  `rb_d_`, or a `rebuild` path (the `async_log_flush` hits in generate.cpp are the engine's async *logging*
  facility, include/strata/core/async_log.hpp - unrelated).
- Our ring design has no context log to corrupt: "The ring holds only COMMITTED rows (an accepted window row's
  taps arrive after the verify window), and the block's keys stay outside it, so a rejected draft leaves
  nothing to roll back" (include/strata/core/dflash2.hpp:14-16). Our dflash2.cpp is 616 lines; Strata's
  post-PR tree (where the PR's hunks sit at lines ~885-1080) is roughly twice that - the log/rebuild machinery
  is Strata-side work we never took. The only `2560` in our dflash2.cpp is the load gate's `N_ != 2560`
  (dflash2.cpp:170), covered by §2a.
- The sibling port already recorded the same structural fact from the other side: 9a1dfef07 (port-idx-fp16-
  rope-lazy step 5, on PR #8319's dflash2-alone case) - "this tree's dflash2 needs --mtp, so mtp_loads is
  o.mtp's emptiness alone; the PR's dflash2-alone case has no counterpart here".

### 2c. HIP Wave32 WMMA attention: the kernel is not ours, and our scalar path is wave32-safe

- Our dflash2.cu has exactly one attention partial kernel - the scalar `attn_part_kernel` (dflash2.cu:102) -
  plus `attn_merge_kernel` (:253); zero hits for `wmma`, `gfx11`, `gfx12` or a `tc_kernel`. Strata's
  `attn_part_wmma_gfx11_kernel` is their f-0226-q4-hip work (their history: e360d16c5 "q4lite: Q4LITE_HIP
  builds strata-q4-lite for AMD wave32", 2452819c6, 7afa6a77b - all read from the survey's fetch in this
  repo's object store), which we never ported; their CUDA `attn_part_tc_kernel` (sm_80+ tensor cores) we also
  do not have. The PR's WMMA-kernel hunks have no counterpart to land on.
- Our `df2_attention` (dflash2.cu:689-695) launches the scalar kernel unconditionally on every backend, and
  DFlash2 compiles for HIP: engines/qfn/CMakeLists.txt:519-524 - `SAGUARO_HAVE_DFLASH2=1` for
  `SAGUARO_ENABLE_CUDA OR SAGUARO_ENABLE_HIP`, with the comment "the DFlash2 drafter ... exists in the CUDA
  and HIP builds; the Metal and SYCL builds compile without it". HIP-specific handling is already in place:
  SAGUARO_DF2_PRIO (dflash2.cpp:203-216), the two-stream fork defaulting off on HIP (dflash2.cpp:501-509),
  the gfx1151 UMA cap branch (generate.cpp:6626-6636).
- **The scalar kernel has no wave64 assumption** - I read it in full (dflash2.cu:102-249): 128-thread blocks,
  shared memory only, and the only cross-lane operations are `__shfl_xor_sync` with offsets 1 and 2 inside
  aligned 4-lane groups (the online-softmax reduction, :198-199 and :210-211) - identical semantics on wave32
  and wave64 (the xor never crosses a 4-lane boundary; the block's thread mapping is lane-group based, not
  warp-size based). So there is no wave32 defect in our HIP path for the PR's "scalar attention" part to
  fix; the part exists in their tree to make the *geometry* generic, which §2a covers.

### 2d. The survey's "Gives us: DFlash2 speculative drafting on the RX 9070 XT"

Our Flash-Next DFlash2 already compiles into the HIP build and runs the wave32-safe scalar attention (§2c) -
nothing in the tree blocks it on gfx1201. Whether it *wins* on the RX 9070 XT is unmeasured in our docs (no
gfx1201 DFlash2 row in docs/SPEEDS.md; docs/AMD_SAGUARO.md does not mention dflash) - a measurement/calibration
question the tree already has a pattern for (the per-card-class window cap `dflash2_auto_cap`,
generate.cpp:6636-6641; the speed-calibration keep-if-faster rule), not a code gap and not this item.

## 3. What a live port would have required (recorded, not done)

For the record - the survey's structural fact (§0 of the survey) says a q4lite PR is a re-implementation onto
QFN, not a patch; re-implementing PR #8605's *idea* ("DFlash2 drafting for Qwen4 on HIP wave32") in our tree
would take, in order:

1. a product decision to offer DFlash2 for Qwen4 - overturning generate.cpp:3571-3577's refusal and the
   drafting.py product table, deciding the serve/batch/layer-split scope (today: CLI-only, one card, --mtp
   fallback), docs and setup rows;
2. a Qwen4-shaped DFlash2 pack - no such weights exist in our ecosystem (the incoai pack is Flash-Next's; the
   pack tool was pruned; nothing pins a Qwen4 DFlash2 repo);
3. the engine changes themselves (the generic attention geometry and the dynamic conv stride re-implemented;
   the ring-log part has no counterpart to re-implement, §2b);
4. the plan's switch + exactness work (the survey grades it numerics-changing -> default OFF; and the repo's
   DFlash2 parity tooling is Flash-Next-only: dflash2_parity.cpp:29 hardcodes H = 2560).

None of 1-2 exists, and 3 alone is dead code (§2a). Stopped per the plan's rule.

## 4. Tests run and their results

- **None run and none owed**: no code changed, so nothing to build or test; the plan names no test module; the
  repo's DFlash2 tests are GPU tools not built by default (dflash2_parity / dflash2_gemm_bench /
  dflash2_attn_bench / dflash2_launch_bench / dflash2_bw_bench / dflash2_small_bench - all EXCLUDE_FROM_ALL,
  engines/qfn/CMakeLists.txt:940-951, and Flash-Next-only), and the cards serve other work regardless.
- What ran, all CPU-only and inside the worktree: `git show 14085eb51:REPORT-up-strata-1207.md` (the source
  report recovered into scratch/); `git cat-file` / `git log` reads of this repo's object store - the survey's
  Strata fetch is in the shared store (209be8e61 verified a commit), read for context only (the f-amd-rdna32 /
  f-0226-q4-hip history behind §2c); `gh pr view` / `gh pr diff` of PR #8605 (network read, disclosed, public
  PR reads on the ksanislo account - the house way: the survey read the PRs this way, and the basalt review
  disclosed the same) into scratch/port-strata-dflash2-hip/pr8605.diff; and the file:line reads/greps behind
  every claim above. `git check-ignore -v` confirmed the report's own exclude entry (the house force-add
  precondition) before committing.

## 5. The manager's GPU list

- **None owed for this item**: nothing built or changed, no A/B to run, no switch to grade POS/NEU/NEG.
- **No card script**: the plan's per-host-class rule (exactness + speed on vs off per class) presupposes a
  ported change with a switch and there is none - the same reasoning ff2e8b2b7 recorded.
- Host classes a future live port would touch (recorded per the 12-07 rule): **RX 9070 XT gfx1201 the primary**
  (HIP wave32 - the PR's target class, and where a Qwen4 DFlash2 measurement would run); **T4 sm_75 / P40
  sm_61 compile-only** (the scalar path is arch-generic; Strata's tc path is CUDA sm_80+ and we do not have
  it); **Mac Metal N/A** (dflash2 is not in the Metal build, CMakeLists.txt:523).
- Optional, not a gate: if a Flash-Next DFlash2 measurement on the RX 9070 XT is ever wanted (§2d), the target
  is the existing CLI path (`--draft dflash2 --draft-model PACK --mtp <GGUF> --spec 2+`, one card, CLI only) -
  but the tree ships no pack tool (pruned, f5ec61040), so the pack would come from outside the tree. That is a
  measurement task, owed by no one.

## 6. Open questions

1. **Snapshot drift**: the 12-07 survey recorded PR #8605 open; it is CLOSED unmerged (2026-12-08), and its
   cross-referenced CUDA-side PRs #7797/#7927 are unmerged per the PR body. If Strata lands q4_lite DFlash2
   later - or a Qwen4-shaped DFlash2 pack is released and Ken wants it - this item becomes a real port with
   the product decision of §3 attached; re-diff first.
2. **The survey's effort estimate** (~12-20 h, "medium") assumed the geometry gap existed in our tree; the
   audit's finding is that the gap's preconditions (a Qwen4 DFlash2 pack path, the ring-log mechanism, the
   WMMA kernel) are all absent, so the estimate does not apply to our tree as it stands.
3. **The stale `tools/dflash2_pack.py` references** (generate.cpp:976/:1225/:6617,
   include/strata/core/dflash2.hpp:6, engines/qfn/strata_control/drafting.py:84) - the tool was pruned
   (f5ec61040) but the references remain; pre-existing, unrelated to PR #8605, flagged only, no action (the
   path it names is a CLI-only opt-in for a pack that still exists upstream).
4. **Whether Flash-Next DFlash2 is worth it on gfx1201** (and on our T4/P40 fleet) is unmeasured (§2d); the
   tree's card-class cap logic (dflash2_auto_cap) has no gfx1201 row. A calibration pass would settle it -
   not this item's.

## 7. What changed, files, commits

- **What changed**: nothing in the tree except this report (the report-only deliverable for an item whose gap
  does not apply, per the plan's rule and the §0 precedents).
- **Files**: this report (REPORT-port-strata-dflash2-hip.md, force-added past the shared info/exclude that
  names it - line 817, confirmed via `git check-ignore -v`, the house way); scratch/REPORT-up-strata-1207.md
  (the recovered source report) and scratch/port-strata-dflash2-hip/pr8605.diff (the PR's diff, as fetched)
  stay untracked under the gitignored scratch/.
- **Commits**: one - this report, named-path (`git add -f` of this one file, never `git add -A`), no
  Co-Authored-By / Claude-Session / Assisted-by lines. The PLAN stays uncommitted per the plan and precedent.
- **Version**: stays at the base 1.3.5-dev (VERSION); the release process owns it; the plan's target 1.3.6
  noted.

## 8. Disclosures

- No GPU run of any kind (no CUDA/HIP binary executed, no engine, no nvidia-smi); no build (nothing to build -
  no code changed). The plan's cited /data/llm/saguaro-q1-up-strata-1207/ and /data/llm/ref/ were NOT opened
  (off-limits under the run brief): the source report was recovered from this repo's own git history
  (`git show 14085eb51:REPORT-up-strata-1207.md`) into scratch/, the way the sibling port tasks did it.
- Network: `gh pr view` / `gh pr diff` of PR #8605 (github.com/Niko1221/Strata, ksanislo account, public PR
  reads only) into scratch/ - disclosed, the house way (the survey read the PRs this way; the basalt review
  disclosed the same). The Strata commit objects read via git were already in this repo's shared object store
  from the survey's fetch; nothing outside the worktree was read, listed or written.
- serve/qfn_engine.py untouched (no engines/qfn change; the generated-file rule not engaged; no
  engines/qfn/serve/server.py edit, tools/saguaro/extract_qfn_engine.py not owed).
- Relative paths only; no cd / cd ..; no git stash; no pkill -f / pgrep -f; no sub-agents; scratch artifacts
  under scratch/ only.
- The plan's "never commit REPORT/PLAN files" line yields to the run brief's explicit "write and commit it"
  for this report - the precedence the sibling reports recorded (ff0e6c4fa, d6a57cf0d, 386ec89a4).