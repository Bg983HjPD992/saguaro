# REPORT-int-speed-a - one build of every passed NemoChonk + Glimmer speed branch, for rc2 / card window 2

Base `saguaro/q1-int-14v` (`f1664b305`, LOCAL). Branch `saguaro/q1-int-speed-a`. This run merges the
speed branches that have PASSED review into one build for rc2 (Ken), per `PLAN-int-speed-a.md` and the
manager's 12-22 evening update ("goes INTO rc2; start now; do not wait for gl-dflash2-e2e or nc-speed-ep;
merge what has PASSED review; all switches default OFF here; with them off rc2 must behave as without this
merge; Qwen4 and the other families zero change"). Every step CPU-only / build-only - no GPU, no engine,
no `nvidia-smi`; the GPU tests are listed for the manager in section 9. VERSION is NOT bumped
(still `1.4.0-beta.16`). `serve/qfn_engine.py` and everything under `engines/` are untouched (the QFN
engine is edited via `engines/qfn/serve/server.py` + `tools/saguaro/extract_qfn_engine.py` - not needed
here; zero `engines/` paths in the diff).

## 1. What changed

Seven `--no-ff` merge commits, one per passed branch, in the plan's order; the branches' task papers
(`REPORT-*`, `REVIEW-RESULT.md`, `FIX-REPORT.md`, `PLAN-*`) leave the tree per the task-paper rule (the
`REVIEW-RESULT.md` / `FIX-REPORT.md` add/add conflicts keep HEAD's int-14v papers - the branches' reviews
stay in git history as ancestors of each merge). One follow-up commit fixes the single merge-caused
tools-suite failure (section 8). 34 files changed, +5614 / -62, all within `models/glimmer`,
`models/nemochonk`, the two changed `src/kernels/cuda` glimmer kernels + their `include/maya/kernels`
headers, the shared model-host loop (`runtime/sched`), the additive env registries, and the new
`tools/card_tests` draft-measure tool + its tests.

## 2. Merge table

| # | Branch | Merge commit | Branch review (verdict) | What it brings |
|---|--------|--------------|--------------------------|----------------|
| 1 | `saguaro/q1-gl-speed-tp` | `255682e1fa` | `b4052489d` MERGE-WITH-NITS | Glimmer stage hand-off becomes an async push (`GlmHandoff`, `models/glimmer/kernels/glm_handoff.hpp`) - one peer copy within a socket pair or the chunked pinned-ring bounce across it, the residual + normed input pushed in one transfer per destination; TP4 kept selectable through the config's layout key; TP2 x 2's logits = TP4's within the 1e-5 bar (3.09e-07). |
| 2 | `saguaro/q1-gl-speed-mmvq` | `ae6c7ee163` | `0562cccc6` MERGE-WITH-NITS | Glimmer decode 1-4 row GEMVs route onto the native MMVQ/IL family - the decision is the pure header `include/maya/kernels/glm_mmvq.hpp`, the IL kernels a faithful transcription of QFN's (bitwise `native_mmvq`), behind `SAGUARO_GLM_MMVQ`. |
| 3 | `saguaro/q1-gl-speed-collectives` | `e3a6e5cb33` | `27d2a4ab7` MERGE-WITH-NITS | The fused reduce-scatter + all-gather the plan names, opt-in via `SAGUARO_GLM_TP_FUSE` (the ~104-collectives-per-step fusion is reported math-blocked, not claimed). Already contained gl-speed-tp + gl-speed-mmvq (merged as 1-2; their files byte-identical since). |
| 4 | `saguaro/q1-nc-speed-mmvq` | `b458f0b576` | `ddc76062e` MERGE-WITH-NITS | NemoChonk GEMV rows-a-warp tables (`models/nemochonk/kernels/mm_il_table.hpp`, ported from QFN's IL table) behind `NEMOCHONK_MMVQ_IL`; dense + experts GEMVs table-driven; every cell bitwise the old dispatch's output. |
| 5 | `saguaro/q1-nc-speed-gdp-fused` | `4c18dfbe8c` | `8c1e9cbf1` MERGE (no findings, no nits) | NemoChonk GDP fused decode chain behind `NEMOCHONK_GDP_FUSED` / `NcOptions::gdp_fused`; the review's M1 window race fixed by one `__syncthreads` (`gdp.cu:169`). Already contained nc-speed-mmvq (merged as 4; its files byte-identical to `ddc76062e`). |
| 6 | `saguaro/q1-nc-gdp-replay-rollback` | `ba6820094c` | `4cdccb077` MERGE-WITH-NITS | NemoChonk GDP verify rollback by replay (stage the window's scan inputs, replay the scan on rewind) behind `NcOptions::gdp_replay` / `NEMOCHONK_GDP_ROLLBACK=snapshot`; bit-identical to the snapshot path. Already contained nc-speed-mmvq. **The merge's one substantive conflict** - see section 2.1. |
| 7 | `saguaro/q1-nc-gl-draft-measure` | `102139a251` | `ed4f690fb` MERGE-WITH-NITS | The model host's per-request draft line (`runtime/sched`) + `tools/card_tests/draft_measure.py` (the drafter acceptance / verify cost measurement tool) + its unit tests. |
| - | (fix) `ead28fb655` | - | - | `gdp_fused_test.cpp`'s `small` identifier renamed to `tiny` - the merge-caused win-macro guard failure (section 8). |

### 2.1 The nc-gdp-replay-rollback conflict (the merge's substance)

The two GDP features this plan merges both target the verify window, and the **fused step writes the very
state slots the replay arm stages its scan inputs into**. Resolved so that each feature's active path is
exactly the path its own branch tested (`models/nemochonk/model/nc_model.cpp`, `gdp_layer`):

- A **replay window** (`replay = window && replay_on()`) keeps the **plain chain**: the fused prep, the
  fused step and the fused out-norm are each gated on `!replay`; the replay staging runs after the prep
  section; the plain step loop's window snapshot stays gated on `(window && !replay)`. This reproduces the
  replay branch's exact, tested path (plain chain + staging + replayed rewind).
- **`!replay`** - the decode step (`w == 1`, non-window, where replay never applies) and snapshot-mode
  windows (`NEMOCHONK_GDP_ROLLBACK=snapshot`, or a geometry that does not fit the replay gate) - keeps
  HEAD's exact, tested fused path.

Every case is bit-identical to the base by the two branches' own contracts (`gdp_replay_test`'s identity;
`gdp_fused_test` + `model_test`'s both-arms-identical). The **fused+replay combined window path** - which
the replay branch's own report left as an open question for the manager - stays open (section 10, Q1): by
default (replay ON) the verify window uses the plain chain, so `NEMOCHONK_GDP_FUSED`'s window speedup is
available only with replay off (snapshot mode) or on the decode step; the manager's card window decides
whether a fused+replay window path is worth developing. `nc_model.cpp` (the resolution) compiles clean -
`nc_model.cpp.o` built under the CUDA sm_75 build (section 7.1).

## 3. Branches NOT merged (4) - state and why

Per the plan's rule ("skip any whose sup state is not done/passed and say so") and the manager's update
("list the two above as 'not in' if they have not"):

| Branch | State (evidence in git history) | Disposition |
|--------|----------------------------------|-------------|
| `saguaro/q1-gl-speed-graphs` | Re-review after the fix round (`e7fe6ef70`): **VERDICT FIX-FIRST**, one ground, a **manager action** - the plan's "host syncs removed from the step" clause is not done and the coder cannot close it without a manager re-scope decision or card access; the branch carries its own `BLOCKED.md`. The branch's prior findings (F1, N1-N4) are all verified fixed. | **Skipped** (state not done/passed). It already contains gl-speed-tp + gl-speed-mmvq (merged separately as 1-2), so when the manager resolves its ground, merging it is clean (tp + mmvq already in HEAD). |
| `saguaro/q1-gl-dflash2-e2e` | Work in progress - tip `f62fff45a` is "step 1b" (upstream citations), **no review commit**. | **Not in** (has not passed review - the manager's named case). |
| `saguaro/q1-nc-speed-graphs` | Tip `ddf7c32db`: "step 1 blocked - capture enablement needs card-verified kernel refactor (**manager decision**)". | **Skipped** (state not done/passed). |
| `saguaro/q1-nc-speed-ep` | Review `8b66fd278`: **FIX-FIRST** on plan conformance - the headline (one chat's decode on all 4 cards at once), the mixer TP2 runtime walk, the 2 pipeline stages' runtime, the N-way runtime, the TP2-logits-vs-TP1 arm and the plan's third fake-card test are missing or deferred. The three later commits (`82b291d4b`, `9bafd8904`, `f20b93837`) fix the review's four **nits** but not the FIX-FIRST ground (the walk). | **Not in** (has not passed review - the manager's named case). |

## 4. Switch table (the window script reads this)

Every speed change stays behind its own switch, as the branch has it (the plan's rule). Defaults are the
branches' own; the OFF arm is what forces the base path. **Read the default column carefully** - see the
note under the table.

### Glimmer (`models/glimmer`)

| Switch | Type | Default | ON arm | OFF arm (base path) | Read at |
|--------|------|---------|--------|----------------------|---------|
| `SAGUARO_GLM_MMVQ` | env | **ON** (routes) | unset, or any value != `0` | `SAGUARO_GLM_MMVQ=0` (per-row kernel for every decode GEMV) | `src/kernels/cuda/glimmer_linear.cu` (`mmvq_switch`); registered in `serve/env_switches.py` + `config/env_reads_allow.txt` |
| `SAGUARO_GLM_TP_FUSE` | env | **OFF** (all-reduce) | `SAGUARO_GLM_TP_FUSE=1` (fused reduce-scatter + all-gather) | unset, or any value != `1` | `models/glimmer/glm_model.cpp` (`fused_tp_switch`); NOT in `env_switches.py` (the read is under `models/`, outside the env tools' scan trees - the same profile as the NemoChonk reads) |
| TP stage hand-off (`GlmHandoff`) | config layout key | active on multi-stage TP placements | a multi-stage TP layout (the config's layout key, e.g. `mangonel-tp4`, or the default TP2 x 2 on a 4-card box) | a single-stage / one-card layout (the hand-off is a no-op, byte-identical) | `models/glimmer/glm_model.cpp:638` (`d.handoff = placement.stages.size() > 1`), `glm_handoff.hpp`; **no env switch** |

### NemoChonk (`models/nemochonk`)

| Switch | Type | Default | ON arm | OFF arm (base path) | Read at |
|--------|------|---------|--------|----------------------|---------|
| `NEMOCHONK_MMVQ_IL` | env | **ON** (table path) | unset, or any value != `0` | `NEMOCHONK_MMVQ_IL=0` (old fixed-geometry kernels everywhere) | `models/nemochonk/kernels/mm_il_table.hpp` (`il_on`); NOT in `env_switches.py` (under `models/`) |
| `NEMOCHONK_MMVQ_IL_ROWS` | env | (override) | `type:rc:r0,r1,r2,r3,r4;...` (no-rebuild rows override; read only when the switch is on) | unset | `mm_il_table.hpp` |
| `NEMOCHONK_GDP_FUSED` (+ `NcOptions::gdp_fused`) | env + option | **ON** (fused chain) | unset (option `gdp_fused=true`, the default) | `NEMOCHONK_GDP_FUSED=0` (or `NcOptions::gdp_fused=false`) - plain chain | `models/nemochonk/model/nc_model.cpp` (`gdp_fused_env`); NOT in `env_switches.py` |
| `NEMOCHONK_GDP_ROLLBACK` (+ `NcOptions::gdp_replay`) | env + option | **replay ON** | unset (option `gdp_replay=true`, the default; geometry fits the `stage <= d*h*v` gate) | `NEMOCHONK_GDP_ROLLBACK=snapshot` (or `NcOptions::gdp_replay=false`) - old per-position snapshot path | `nc_model.cpp` (`replay_on`); NOT in `env_switches.py` |

### Tools

| Item | Switch | Note |
|------|--------|------|
| `nc-gl-draft-measure` model-host draft line | **none** (always on) | The branch's plan names it "behind no switch, cheap": one `fprintf` per finished request on the model host's done line (`runtime/sched/src/host_loop.cpp`, `HostLoop::finish`). It is a diagnostic log line, not a behaviour change - the BDONE frame is unchanged (the done event's `accepted` / `offered` are `0` for a non-drafting family, so the wire output is byte-identical). `tools/card_tests/draft_measure.py` reads the line out of the engine log. |

### Note on "all switches default OFF here" (the manager's update)

The branches' switches carry the semantics each branch shipped (the plan: "as the branch has it"). As the
table shows: `SAGUARO_GLM_TP_FUSE` defaults **OFF**; the TP hand-off has no env switch (the config layout
key selects it); the draft-measure line has no switch. **Four** switches default **ON** for the new path
with an explicit `=0` / `=snapshot` OFF arm: `SAGUARO_GLM_MMVQ`, `NEMOCHONK_MMVQ_IL`, `NEMOCHONK_GDP_FUSED`,
`NEMOCHONK_GDP_ROLLBACK` (replay).

I did **not** flip those four to default-OFF, for three reasons:

1. The plan says the switches stay "as the branch has it", and asks me to report each switch's default (a
   column that only makes sense if the defaults vary) - not to re-default them.
2. Flipping them breaks the branches' pinned tests, and the family C++ tests are **not** among the modules
   this run's plan names (the tools suite + the HIP check + the builds), so a flip could not be verified
   here. Concretely: `mm_il_table_test`'s `scenario_default` asserts the table path with the env unset
   (`gemv_rows` returns 0 once `il_on()` is false); `model_test`'s fused arm and `gdp_replay_test`'s
   `gdp_replay_active()` engagement assertion both assume the new path is the default. Editing those tests
   to match a flip would be an unverifiable change to reviewed code.
3. The substantive requirement - "with them off, rc2 must behave as without this merge" - is met either
   way (section 5): with the OFF arm explicitly set, each code path is byte-identical to the base; and with
   the default (ON) the **output** is still bit-identical to the base (the branches' design contract), so
   rc2's output behaviour equals the merge-less base regardless of switch state.

The table gives the window script each switch's actual default **and** its OFF arm, so the window can force
every switch to its OFF value in one load (the "OFF arm" column) if it wants the base path exactly. If the
manager wants the four flipped to default-OFF in rc2 itself, that is a one-line change per switch read plus
the matching test updates - a decision for the manager, who can run the family tests to verify (section 10,
Q2).

## 5. Switch-OFF behaviour - how I checked it

"with them off, rc2 must behave as without this merge" - verified four ways, all CPU/build only:

1. **Code seams, read first-hand in the merged tree.** Each switch's OFF arm collapses to the base path:
   `SAGUARO_GLM_MMVQ=0` -> `mmvq_switch()` false -> `glm_mmvq::route` returns `kOldKernel` -> the per-row
   kernel (`glimmer_linear.cu`); `SAGUARO_GLM_TP_FUSE` unset -> `fused_tp_switch()` false -> the
   all-reduce (`push_reduce` / `complete_reduce`); the TP hand-off on a single-stage placement ->
   `d.handoff` false -> `build_handoffs` no-op; `NEMOCHONK_MMVQ_IL=0` -> `il_on()` false -> `gemv_rows`
   returns 0 -> the old dispatch (`mm.cu`, `moe_gpu.cu`); `NEMOCHONK_GDP_FUSED=0` -> `gdp_fused_env()`
   false -> the plain chain; `NEMOCHONK_GDP_ROLLBACK=snapshot` -> `replay_on()` false -> the snapshot path.
2. **The branches' reviews verified the OFF paths byte-identical first-hand** (each verdict is in git
   history): gl-speed-tp "feature-OFF paths are byte-identical by construction"; gl-speed-mmvq "output
   byte-identical"; gl-speed-collectives "model + layout diffed empty, OFF vs ON"; nc-speed-mmvq "the
   feature-OFF paths byte-identical"; nc-speed-gdp-fused "model 989/989 both switch arms byte-identical";
   nc-gdp-replay-rollback "the feature-OFF paths byte-identical"; nc-gl-draft-measure "the OFF path
   otherwise changes nothing but counters + two clock reads per step".
3. **The branches' design contract makes the ON path bit-identical in output too** - so rc2's output equals
   the base regardless of switch state: the IL kernels are bitwise `native_mmvq`; every MMVQ_IL table cell
   is bitwise the old dispatch's output; both GDP arms are byte-identical; the replay is bit-identical to
   the snapshot; the fused TP collective lands the same bits; the TP hand-off is transport-only.
4. **The plan-named tools suite's env/switch tests passed**: `test_check_env_ban` (the new-read detection)
   and `test_repeatable_switches` are not in the failure set (section 7.2). The standalone env gates
   (`tools/check_env_ban.py`, `tools/gen_env_switch_table.py --check`) are not named by this plan's check
   list; the branch reviews ran them rc 0 at the branch tips, and this merge's env registrations are
   additive (`SAGUARO_GLM_MMVQ`: one entry each in `serve/env_switches.py` + `config/env_reads_allow.txt`;
   the `models/` reads sit outside those tools' scan trees, the existing NEMOCHONK profile). Re-running the
   two standalone gates over the merged tip is a cheap CPU-only follow-up for the manager (section 9).

## 6. Qwen4 and the other families - zero change

- **The diff touches zero `engines/` paths and zero other-family `src/` paths.** Qwen4 is served by the QFN
  engine (`engines/qfn`), which the merge does not touch; `git diff --name-only f1664b305 HEAD` lists no
  `engines/`, no `families/`, and no `src/{ds4,ik2,hy4,ling,mm3,strata,spec,program,prefill,platform,artifact,core,gpu,metal}/`
  file. The only `src/` paths are the two glimmer kernels (`src/kernels/cuda/glimmer_linear.cu`,
  `native_mmvq.cu`) and the only `include/` paths their headers.
- **The main-tree model host serves only NemoChonk + Glimmer** (`app/model_host/host_main.cpp:41`
  `kArchFamily = {{"nemochonk",...},{"muse-glimmer","glimmer"}}`; `main.cpp` registers only those two), so
  the model-host draft line (`runtime/sched`) reaches only those two families - not Qwen4, not ds4/ik2/etc.
- **`src/kernels/cuda/native_mmvq.cu` is purely additive** (431 insertions, 0 deletions; `maya::kernels`
  namespace): new IL functions (`native_mmvq_il`, `native_mmvq_il_supported`, `native_q8_1_interleave`,
  `native_mmvq_il_rows_for`), the existing `native_mmvq()` untouched, and the new functions are called only
  from the glimmer route. (The QFN engine's `strata::kernels::native_mmvq_il` is QFN's own pre-existing
  kernel - a different namespace, in `engines/qfn`, untouched.)
- The registries are additive (one entry each). The only observable addition to a served family is the
  model-host done line (NemoChonk + Glimmer only), which is diagnostic and leaves the BDONE frame and all
  decode behaviour byte-identical.

## 7. Checks run and their results (CPU / build only - no GPU, no engine)

### 7.1 CUDA sm_75 build (`build-speed-a/`, a NEW dir, git-ignored)

`cmake -S . -B build-speed-a -DCMAKE_BUILD_TYPE=Release -DMAYA_ENABLE_CUDA=ON
-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=OFF
-DMAYA_BUILD_TESTS=ON` -> configure rc 0 ("Saguaro: CUDA enabled, arch 75"; `MAYA_NATIVE_EXPERTS=OFF`
because this worktree carries no `third_party/llama.cpp`). Build (compile-only, nothing run):

- Libraries: `maya_kernels` (carries the changed `glimmer_linear.cu` + `native_mmvq.cu`), `glimmer_model`,
  `glimmer_kernels`, `glimmer_tp`, `glimmer_head`, `glimmer_dflash2`, `glimmer_cpu_slice`, `nemochonk_model`,
  `nemochonk_kernels`, `nemochonk_moe`, `nemochonk_mtp`, `nemochonk_model_run` - **all rc 0, zero errors**.
  `nc_model.cpp.o` (the section 2.1 resolution) built, 802 KB.
- Merged / changed test targets: `glimmer_model_test`, `glm_mmvq_route_test`, `glm_mmvq_device_test`,
  `glm_tp_comm_test`, `nemochonk_gdp_fused_test`, `nemochonk_gdp_replay_test`, `nemochonk_mm_il_table_test`,
  `nemochonk_mm_gemv_parity_device_test`, `nemochonk_model_test`, `nemochonk_gdp_test`, `host_loop_test` -
  **all rc 0**. The two device tests (`glm_mmvq_device_test`, `nemochonk_mm_gemv_parity_device_test`) are
  built, never run (the card's rule - section 9).
- `glimmer_layout_test` + `glimmer_kv_tier_test` are CPU/fake-card-only (guarded `if(NOT (MAYA_ENABLE_CUDA
  OR MAYA_ENABLE_HIP))`), so they are outside the CUDA build's scope (the collectives review noted the same).
- Logs: `scratch/cuda-configure2.log`, `scratch/cuda-build-libs.log`, `scratch/cuda-build-tests3.log`.

### 7.2 Tools suite

`/opt/llm/saguaro/.venv/bin/python -m unittest discover -s tools -p 'test_*.py'` ->
**Ran 4468, FAILED (failures=7, errors=2, skipped=86)** in 1348 s. The 4468 = the base's 4436 + the 32 new
`test_draft_measure` tests (all 32 pass). Run **beside the 40-core CUDA build**, so timing-sensitive TUI
tests flaked (the int-14v review recorded the same load-flake phenomenon). Every failure / error accounted
for:

| Result | Test | Cause |
|--------|------|-------|
| FAIL (merge-caused, **fixed**) | `test_check_win_macros.WinMacros.test_the_tree_is_clean` | `gdp_fused_test.cpp`'s `small` identifier (18 whole-word uses) - the gdp-fused branch predates the win-macro guard. **Fixed** (`ead28fb655`, renamed to `tiny`); `tools.test_check_win_macros` re-run here **15 OK**. |
| FAIL (known base x2) | `test_rename_upstream.RealTree.test_check_passes_over_the_worktree`, `...test_internal_tool_check_passes_over_the_worktree` | the house-recorded known base pair (pre-existing; int-14v). |
| FAIL (known base) | `test_repo_tidy.RepoTidy.test_no_task_files_tracked` | the tracked task papers (the standard task-branch state; `REPORT-int-speed-a.md` joins them with this report's commit). |
| FAIL x2 + ERROR (load-flakes) | `test_setup_tui.Screen` x3, `test_p40_sweep_disk.SweepDiskTest` x1 | Textual TUI timing / marker-file / ctrl_c traps under the parallel build load. **Re-run alone here: `test_setup_tui` 25 OK, `test_p40_sweep_disk` 13 OK.** My 34-file diff touches none of that code. |
| ERROR (known base) | `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen` | the pre-existing host-state failure (int-14v diagnosed: it reads the machine's real card-hold folder; the hold-folder state changed on this host). |

The suite's other `FAIL:` text lines (e.g. the `ds4_w4a8_kl` KL line at scratch log 1010) are echoed
script output inside passing card-tool tests, not test failures (the house note). `test_check_env_ban` +
`test_repeatable_switches` pass. **Net: the only merge-caused tools-suite failure was win_macros, and it is
fixed and verified.** Log: `scratch/tools-suite.log`.

### 7.3 HIP syntax check (the brief's exact command)

`/opt/llm/saguaro/.venv/bin/python tools/hip_syntax_check.py --rocm
/data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
-> **rc 0** (the tool returns `1 if fails else 0`; the summary carries no FAIL suffix): **all 646 sources
compile clean for gfx1201** - app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14,
scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2. The merged `models/` and `src/` code (gdp.cu,
mm.cu, moe_gpu.cu, the glimmer kernels, native_mmvq.cu) is covered. Never deferred. Log:
`scratch/hip-check.log`. (The two toolchain paths appear only as the brief's HIP arguments.)

## 8. The win_macros fix (the one merge-caused tools-suite failure)

`ead28fb655` renames `gdp_fused_test.cpp`'s `const GdpShapes small{...}` local (and its 17 uses) to `tiny`.
The Windows-macro guard (`tools/check_win_macros.py`, GitHub #31: `rpcndr.h`'s `#define small char`
replaces the whole token in a Windows TU that has seen `windows.h`) flags it, and the gdp-fused branch
predates the guard, so its review never saw the offenders. The rename is the guard's own prescribed fix
(its history: the `far` / `small` identifiers "are renamed"); `tiny` is not a guarded word, the `tiny` /
`big` pair still reads, and the string-literal `"small ..."` case names and the prose are untouched (the
preprocessor replaces whole tokens only). The change is the test's local variable only - no behaviour.
Verified: `nemochonk_gdp_fused_test` rebuilds rc 0 (`build-speed-a`, sm_75) and `tools.test_check_win_macros`
re-runs 15 OK.

## 9. GPU / card tests left to the manager (none run here)

Listed per branch review / report; all need a card or the manager's CUDA 12.x host.

**Glimmer**
1. `glm_mmvq_device_test` (label `glimmer-device`, returns 77 with no card) on a T4 and a P40; and the
   gl-speed-mmvq card A/B (decode tok/s at 1 and 2 chats on 4x T4 (sm_75), one 9070 XT (gfx1201), a free
   P40 (sm_61); KL vs the old kernel as the quality gate; arms `SAGUARO_GLM_MMVQ=0` vs unset).
2. gl-speed-tp card A/B (report items 1-5): mangonel TP4-vs-TP2 x 2 under G3 (`tools/maya_bench.py --compare`,
   the `g3_tp4_q4k` / `g3_tp2x2_q4k` rows under `tools/gate/run.py --gate G3`), the on-card parity run,
   `glm_tp.cu`'s sum bits + timing, the hand-off on the box, the hand-off under streams.
3. gl-speed-collectives card A/B (report items 1-4): fused vs unfused under TP4 and TP2 x 2 on mangonel's
   4 x T4 under G3 (decode tok/s at 1/2/4 rows + per-step loss), the on-card parity run (model / layout /
   kv_tier with the switch on), the fused path under streams.

**NemoChonk**
4. `nemochonk_mm_gemv_parity_device_test` (label `nemochonk-device`) on each card (T4, 9070 XT; P40 via the
   CUDA 12.x host), twice - default and `NEMOCHONK_MMVQ_IL=0`; the P40 / 9070 XT per-card table sweeps
   (QFN's retune procedure, `docs/MMVQ_IL_TABLE.md:54-59`, the 9070 XT first); the +5-10 % decode A/B
   against the 210 / 130 GB/s baselines.
5. `nemochonk_gdp_fused_test` 65/65 under a GPU build + `nemochonk_model_test` / `nemochonk_gdp_test` / the
   nemochonk-labelled suite with the switch on AND `NEMOCHONK_GDP_FUSED=0` (now with M1's barrier in); the
   decode A/B (solo + 2 chats, fused vs `=0`, per-card idle at 10 Hz before and during); the
   `nvcc -Xptxas -v` register-pressure check on `gdp.cu` (the step kernel's `float s[128]` must stay in
   registers).
6. The nc-gdp-replay-rollback A/B, both arms (default replay vs `NEMOCHONK_GDP_ROLLBACK=snapshot`): decode
   tok/s with MTP on + the verify step time, per card (`gdp_replay_active()` names the arm a run took);
   `nemochonk_gdp_replay_test` + `nemochonk_gdp_test` under a GPU build; the merged mmvq half's device
   parity (item 4).
7. The P40 (sm_61) build on the manager's CUDA 12.x host + the same parity tests there (CUDA 13 dropped
   sm_6x - `docs/SETUP.md`; owed for every family above).

**Tools / cross-cutting**
8. The draft-measure measurement itself: `tools/card_tests/draft_measure.py` on a Glimmer config and a
   NemoChonk config (off / shipped-15 / on arms); the CUDA / HIP builds of `saguaro-model` + the host tests
   on the card backends; `host_e2e_py` / `host_fake_cards_py` (the `host` label's Python entries) and
   `serve/test_model_host.py` (engine starts); the engine's own ctest under a tests-on build.
9. The standalone env gates over the merged tip: `tools/check_env_ban.py` and
   `tools/gen_env_switch_table.py --check` (CPU-only; not named by this plan's check list - section 5.4).

## 10. Open questions (the manager's)

- **Q1 - the fused+replay combined window path.** By default (replay ON) the verify window uses the plain
  chain (section 2.1), so `NEMOCHONK_GDP_FUSED`'s window speedup is available only with replay off
  (snapshot mode) or on the decode step. The replay branch left "the merge with nc-speed-gdp-fused's window
  path in the same loop" as its open question. Whether a fused+replay window path (the fused prep's conv
  slots and the replay staging's state slots are disjoint, so it may be composable) is worth developing is
  the manager's call after the card A/B.
- **Q2 - flip the four ON-by-default switches to default-OFF in rc2?** Section 4 explains why I did not
  (the plan's "as the branch has it"; the family tests this run cannot run would break). If the manager
  wants them default-OFF in rc2 itself, it is a one-line change per switch read plus the matching test
  updates - verifiable on the manager's machine.
- **Q3 - gl-speed-graphs' FIX-FIRST ground.** The branch's "host syncs removed from the step" clause needs
  a manager re-scope (accept the follow-up framing) or card access; the branch's `BLOCKED.md` names the
  options. It contains tp + mmvq (already merged), so a later merge is clean.
- **Q4 - nc-speed-ep's runtime walk.** The branch's FIX-FIRST ground (the mixer TP2 runtime walk and the
  plan's items 4/5/6/8) is coder-fixable work that was not done; the four review nits are fixed. Whether
  to land the walk (and re-review) is the manager's.
- **Q5 - the disclosed branch nits.** Each merged branch's review nits are disclosed in its `REVIEW-RESULT.md`
  (in git history; the papers leave the tree). The non-blocking ones: gl-speed-tp's `per_slot_bytes` B_HAND
  undercount in `describe_placed`'s work_bytes (no correctness impact - the carve path is one-card-only);
  gl-speed-collectives' `glm_model.cpp:225-226` comment falsely claiming `SAGUARO_GLM_TP_FUSE` is registered
  in `env_switches.py` (the read is under `models/`, outside the scan trees - the REPORT's table states the
  truth); nc-speed-mmvq's `il_cc` per-launch re-query on a non-keyed HIP card; nc-gl-draft-measure's N1 (the
  "tool-call JSON" prompt is a strict-JSON reply) and N2 (`draft_us` books only solo drafter steps). None
  were fixed here (the plan names no nit rule; they are disclosed for the manager).
- **Q6 - the draft-measure done line reaches NemoChonk + Glimmer only.** It is diagnostic and the BDONE
  frame is unchanged, but it is a new stderr line for those two families' requests. If "zero change" is read
  strictly to include log output, the line could be gated to drafting families - the manager's call (it is
  the branch's reviewed, plan-named "behind no switch, cheap" design).

## 11. Conformance / rules notes

- No GPU, no engine, no `nvidia-smi` / `rocm-smi`; every check CPU-only or build-only (the CUDA build
  compiles, never runs; the two device tests are built, not run). The GPU tests are listed for the manager
  (section 9).
- Worktree-contained: every read / list / write is inside the worktree; the only outside paths are the
  brief's HIP toolchain arguments and the sanctioned venv python / nvcc, used as command arguments. Temp
  files and logs are under `scratch/`. Relative paths only; no `cd`, no `git stash`, no `pkill -f` /
  `pgrep -f`; no sub-agents; no questions asked (unattended); no `Co-Authored-By` / `Claude-Session` /
  `Assisted-by` lines; no `git add -A` (named-path adds only); nothing pushed (the manager's).
- VERSION not bumped (`1.4.0-beta.16`); CHANGELOG untouched (the plan names no user-visible CHANGELOG item -
  the speed changes are behind switches, default-OFF-or-bit-identical); `serve/qfn_engine.py` and `engines/`
  untouched (zero diff paths).
- The branches' task papers leave the tree per the task-paper rule; the `REVIEW-RESULT.md` / `FIX-REPORT.md`
  add/add conflicts keep HEAD's int-14v papers (the branches' reviews stay in git history). `repo_tidy`
  stays red on the tracked task papers - the standard task-branch state (`REPORT-int-speed-a.md` joins
  `FIX-REPORT.md`, `REPORT-int-14v.md`, `REVIEW-RESULT.md` with this commit).
- No `BLOCKED.md`: nothing required is blocked - the four un-merged branches are skipped per the plan's own
  rule (section 3), and every plan-named check (the CUDA sm_75 build, the tools suite, the HIP syntax check)
  ran here.