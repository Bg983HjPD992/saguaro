VERDICT: FIX-FIRST

# REVIEW-RESULT.md - int-speed-a local agent review (read-only; REVIEW-RESULT.md is the only file written)

Read-only review of `git diff f1664b3052a622859c60614e78d95be9a6a7d80f..HEAD` (the int-14v base to the
int-speed-a tip `4bff7e0869`) against `PLAN-int-speed-a.md` (body + the manager's 12-22 evening Update) and
`REPORT-int-speed-a.md`. Every plan-named check re-run first-hand, CPU / build only, no GPU touched: the CUDA
sm_75 build (fresh dir, rc 0), the tools suite (4468 ran), and the HIP syntax check (the brief's exact command,
rc 0). The merge is mechanically sound - the conflict resolution, the byte-identity of every merged branch file
to its reviewed tip, the additive test diffs, the untouched generated file, the zero-change-to-other-families
claim all verify - but the plan's binding Update item "All switches default OFF here" was **deferred** by the
coder (four switches default ON, REPORT §4 note + §10 Q2) rather than done or blocked on. Per the brief that is
FIX-FIRST whatever the reason given, and `tools/review_lint.py` fails a merge verdict over a deferred row. The
manager must resolve Q2 before this goes into rc2.

## FIX-FIRST ground (the one blocking item)

**F1 - the plan's Update requires "All switches default OFF here"; four switches default ON and the coder
deferred the flip to the manager instead of doing it or blocking.**

- The plan's Update (PLAN-int-speed-a.md:12): "All switches default OFF here; with them off, rc2 must behave as
  without this merge (say how you checked)."
- Four switches default **ON** (the new fast path runs when the env is unset), verified in code, not just the
  report's table:
  - `SAGUARO_GLM_MMVQ` - `mmvq_switch()` returns true when unset (`v == nullptr || v[0] != '0'`),
    src/kernels/cuda/glimmer_linear.cu:291-296; OFF arm `=0`.
  - `NEMOCHONK_MMVQ_IL` - `il_on()` returns true when unset, models/nemochonk/kernels/mm_il_table.hpp:153-158;
    OFF arm `=0`.
  - `NEMOCHONK_GDP_FUSED` - `NcOptions::gdp_fused = true` (models/nemochonk/model/nc_model.hpp:69) and
    `gdp_fused_env()` returns true when unset, nc_model.cpp:766-773; OFF arm `=0`.
  - `NEMOCHONK_GDP_ROLLBACK` (replay) - `NcOptions::gdp_replay = true` (nc_model.hpp:80) and `replay_on()` is
    the default path, nc_model.cpp:1627-1638; OFF arm `=snapshot`.
  (`SAGUARO_GLM_TP_FUSE` does default OFF, glm_model.cpp:231-237 - conformant; the TP hand-off and the
  draft-measure line carry no env switch at all - the hand-off is config-layout-selected, glm_model.cpp:638, and
  the draft line is the branch plan's own "behind no switch, cheap" design, disclosed at REPORT §4.)
- The coder did not flip them and did not block. REPORT §4 note (REPORT-int-speed-a.md:100-127) gives three
  reasons - the plan's line 6 "as the branch has it" + the default column only makes sense if defaults vary;
  flipping breaks branch-pinned family tests this run cannot run; and the substantive requirement is met anyway
  because the ON path is bit-identical - and defers the decision to the manager as §10 Q2 (REPORT-int-speed-a.md:
  290-293). No `BLOCKED.md` was written (REPORT §11, REPORT-int-speed-a.md:330-332).
- Why this is FIX-FIRST and not a merge nit:
  1. The brief's plan-conformance rule (REVIEW-BRIEF.md:10-11): "Any required item missing or 'deferred' by the
     coder is FIX-FIRST, never MERGE / MERGE-WITH-NITS, whatever the reason given." "All switches default OFF
     here" is a required Update item; the coder deferred it. `tools/review_lint.py` enforces exactly this - a
     MERGE / MERGE-WITH-NITS verdict with a `deferred` conformance row fails.
  2. The task's own rule (and REVIEW-BRIEF.md's sibling): a required step that "cannot be done here ... or a
     decision only the manager can make" must be written to `./BLOCKED.md` and the run stopped - "do NOT defer
     it in your report." The coder's own reason 2 (the flip needs the family C++ tests, which need card access
     this run does not have) is precisely a "cannot be done here / manager decision" case, so `BLOCKED.md` was
     the prescribed handling; continuing to a committed report with the item open as Q2 is not.
  3. The coder's reason 3 (bit-identical output either way) addresses **output**, not the **default code path**.
     The manager's "default OFF here" for an rc2 build reads as release posture: rc2 should run the proven base
     paths by default and leave the card-unvalidated fast paths opt-in (every GPU / card test for these four
     switches is "left to the manager", REPORT §9). Whether the four fast paths may ship default-ON in rc2 is a
     release decision only the manager can make - which is why it is Q2, and why it must be answered before
     merge, not after.
- Resolution for the manager (either closes F1): (a) direct the flip of the four switches to default-OFF plus
  the matching test updates, verified with card access for the GPU-dependent ones; or (b) explicitly accept the
  four ON-by-default switches and reconcile that against the plan's line 6 ("as the branch has it") and the
  Update's "all default OFF", recording the decision. Until then rc2 would merge against its stated directive.

## Findings - non-blocking (nits / info; disclosed, do not hold the merge on their own)

**N1 - REPORT §3's description of `saguaro/q1-gl-dflash2-e2e` is stale (its disposition is still correct).**
REPORT §3 (REPORT-int-speed-a.md:67) records gl-dflash2-e2e as "Work in progress - tip `f62fff45a` is 'step 1b'
(upstream citations), **no review commit** ... Not in (has not passed review)." The branch tip is in fact
`a77d13549e` - "gl-dflash2-e2e local agent review: VERDICT MERGE-WITH-NITS" (committed 12-22 22:58, after the
coder's last merge at 22:23 and before the report at 00:05) - a passing review whose own text says "all 10 items
done with commits ... none outstanding, no test weakened or flipped." The branch also carries the tp + mmvq
merges (`2a39def30c`, `4d864b499e`), so it would merge cleanly. The **disposition (not in) is still correct** -
the Update says "do not wait for gl-dflash2-e2e" and "merge what has PASSED review when you start," and at the
coder's start (21:30) it had not passed - but the report misleads the manager into thinking the branch is still
unreviewed. The manager should know gl-dflash2-e2e has since **passed** and is available for a follow-up merge
into rc2 if wanted.

**N2 - REPORT §3's description of `saguaro/q1-nc-speed-ep` is stale (its disposition is still correct).**
REPORT §3 (REPORT-int-speed-a.md:69) cites the older review `8b66fd278` (12-22 17:56) and says "the mixer TP2
runtime walk ... [is] missing or deferred ... The three later commits (`82b291d4b`, `9bafd8904`, `f20b93837`)
fix the review's four nits but not the FIX-FIRST ground (the walk)." The branch has since landed the walk
(`929f7da4c`, 21:47 - "item 2 + 4: the TP runtime walk - the plan's headline"), a books-vs-bind pin
(`0fd840a325`), a FIX-REPORT (`4d5a48b649`) and a re-review (`4548ced8e`, 22:54) that is **still FIX-FIRST but
on a different, narrower gap**: under the headline tp-stages layout the MoE blocks run on the group's rank 0
alone (the expert-parallel-within-a-group half is declined in code, `nc_model.cpp:1858-1873`), while the walk,
the books-vs-bind pin and the four nits are "all landed and verified sound." The **disposition (not in) is
correct** - nc-speed-ep is still FIX-FIRST, and it is one of the manager's two named "do not wait" branches -
but the report's evidence describes a pre-walk state.

**N3 - `glm_model.cpp:225-226` comment falsely claims `SAGUARO_GLM_TP_FUSE` is registered in
`serve/env_switches.py`.** This is the collectives branch review's disclosed nit (REPORT §10 Q5,
REPORT-int-speed-a.md:303-304); it is still present at HEAD (the read sits under `models/`, outside the env
tools' scan trees, so it is deliberately not in `env_switches.py`). Comment-only; the REPORT §4 table states the
truth. Carried, not fixed, per the plan naming no nit rule.

**N4 - the model-host draft line is always-on (no switch) and reaches NemoChonk + Glimmer.** The nc-gl-draft-
measure branch plan names it "behind no switch, cheap" and its review (ed4f690fb) flagged the always-on line vs
the generic OFF-unchanged rule as an INFO item; the REPORT discloses it at §4 (tools table) and §10 Q6. The
BDONE frame and wire output are unchanged (the done event's `accepted`/`offered` are 0 for a non-drafting
family), and `runtime/sched`'s HostLoop serves only the two families the model host registers
(`app/model_host/host_main.cpp`), not Qwen4. If "zero change" is read to include new stderr log lines for those
two families, gating the line to drafting families is the manager's call. Info only.

## Verified clean (re-checked first-hand; no finding)

- **The merge's substance - the `nc_model.cpp` `gdp_layer` conflict (REPORT §2.1) - is sound.** The merged file
  is the gdp-fused branch's `gdp_layer` with the replay arm's gates added: a replay window (`replay = window &&
  replay_on()`, nc_model.cpp:788) keeps the plain chain - the fused prep (nc_model.cpp:852), the fused step
  (:915) and the fused out-norm (:942) are each gated on `!replay`, the replay staging runs after the prep
  section (:888-905), and the plain step loop's window snapshot stays gated on `(window && !replay)` (:927-929)
  - reproducing the replay branch's exact tested path; `!replay` keeps HEAD's fused path. Diffed against both
  branch tips: vs the replay branch (`ba6820094c^2`) the only deltas are the `!replay` gates + the `gdp_fused_env`
  helper; vs the gdp-fused branch (`4c18dfbe8c^2`) the only deltas are the replay arm (staging, `replay_on`,
  `replay_o`, the `m.rollback` mode record and the begin() replay rebuild). The slot-0 base write
  (nc_model.cpp:828-833) is ungated, so both modes get the boundary base; `begin()`'s replay arm
  (nc_model.cpp:703-736) refuses a cross-mode window read by name and rebuilds the state by replaying
  `gdp_step` over the staged inputs (`slot/4` float-element arithmetic is consistent with `gdp_slot_bytes()` in
  begin() and the element-unit `slot` in gdp_layer). The M1 window-race barrier is present at gdp.cu:169.
- **Every merged branch file is byte-identical to its reviewed tip** (hash-compared): the gdp-fused branch's
  `gdp.cu` / `gdp.hpp` / `gdp_body.inc` / `gdp_cpu.cpp` / `mm.cu` / `moe_gpu.cu` / `mm_il_table.hpp` at
  `8c1e9cbf1`; the mmvq branch's `mm_il_table.hpp` / `native_mmvq.cu` at `ddc76062e` / `0562cccc6`; the tp
  branch's `glm_handoff.hpp` at `b4052489d`; the collectives branch's `glm_model.cpp` / `glm_tp_comm_test.cpp`
  at `27d2a4ab7`; the draft-measure branch's `host_loop.{cpp,hpp}` / `host_loop_test.cpp` / `draft_measure.py` /
  `test_draft_measure.py` at `ed4f690fb`. All seven merges' second parents are exactly the reviewed tips
  (`b4052489d`, `0562cccc6`, `27d2a4ab7`, `ddc76062e`, `8c1e9cbf1`, `4cdccb077`, `ed4f690fb`), each an ancestor
  of its merge.
- **Feature-OFF seams collapse to the base path** (read first-hand): `SAGUARO_GLM_MMVQ=0` -> `route(false,...)`
  returns `kOldKernel` (include/maya/kernels/glm_mmvq.hpp:153-154) -> the per-row kernel
  (glimmer_linear.cu:388-411); `SAGUARO_GLM_TP_FUSE` unset -> `fused_tp_switch()` false -> all-reduce;
  `NEMOCHONK_MMVQ_IL=0` -> `il_on()` false -> `gemv_rows` returns 0 -> the old dispatch; `NEMOCHONK_GDP_FUSED=0`
  / `NEMOCHONK_GDP_ROLLBACK=snapshot` -> the plain / snapshot chain (above). The ON paths are bit-identical by
  the branches' own reviewed contracts.
- **Draft-line safety** (host_loop.cpp diff, +54/-2): counters sized to the clamped `max_draft`
  (`host_main.cpp:598` `std::min(a.draft, drafter()->max_drafts())`) and indexed `d < n <= max_draft`; `admit()`
  re-sizes both per-position vectors on the fresh `Row{}` (host_loop.cpp:199-200); solo-only booking with a
  `>0` division guard; one `fprintf(stderr, ...)` per finished request on the same thread as the other `[host]`
  lines (no new lock, no interleaving surface); the BDONE frame (`ev_.done`) is unchanged.
- **No generated file touched.** `serve/qfn_engine.py` and `engines/` are absent from the diff (the QFN engine
  is edited via `engines/qfn/serve/server.py` + `tools/saguaro/extract_qfn_engine.py`; not needed here). The
  only `serve/` path is the additive `SAGUARO_GLM_MMVQ` registration in `serve/env_switches.py` +
  `config/env_reads_allow.txt` (one entry each).
- **Tests really exercise the change; none weakened.** All test diffs are purely additive except one defaulted
  parameter (`glm_tp_comm_test.cpp`'s `Group::build(..., bool fused_ = false)` - the collectives review's noted
  -1/+1); no assertion flipped or removed. The win-macro fix `ead28fb655` renames `gdp_fused_test.cpp`'s local
  `small` -> `tiny` (18 whole-word uses; the six remaining `small` tokens are string-literal case names / prose
  the preprocessor does not touch); `test_check_win_macros` is absent from my tools-suite failure set.
- **Qwen4 and other families: zero change.** Zero `engines/` and zero other-family `src/` paths in the diff;
  the only `src/` paths are the two glimmer kernels + their `include/maya/kernels` headers; `native_mmvq.cu` is
  purely additive (+431/-0, new `maya::kernels` IL functions called only from the glimmer route); the model
  host registers only nemochonk + glimmer.
- **No secrets, no paths outside the repo.** The only absolute paths in the diff are the brief's HIP toolchain
  arguments (command-line only) and `/opt/llm/saguaro/bin/saguaro-model` in `draft_measure.py` - the house
  convention for card tools (the same path appears in `tools/release_gate.py`, `tools/card_tests/*.py`, etc.).
- **VERSION not bumped** (`1.4.0-beta.16` at base and HEAD); task papers dropped (the tree carries only the
  int-14v papers + `REPORT-int-speed-a.md`; the branches' `REVIEW-RESULT.md` / `FIX-REPORT.md` add/add conflicts
  keep HEAD's, their reviews stay in git history).

## Checks re-run first-hand (CPU / build only - no GPU, no engine, no nvidia-smi)

- **CUDA sm_75 build** (fresh dir `scratch/int-speed-a-review/build`, the plan's flags): configure rc 0;
  `compute_75,code=[compute_75,sm_75]` confirmed in the command DB; the 12 glimmer + nemochonk libraries
  (maya_kernels, glimmer_model/_kernels/_tp/_head/_dflash2/_cpu_slice, nemochonk_model/_kernels/_moe/_mtp/
  _model_run) rc 0 zero errors; the 11 merged/changed test targets rc 0 (the two device tests `glm_mmvq_device_
  test` / `nemochonk_mm_gemv_parity_device_test` linked, **built not run** - the card's rule); `nc_model.cpp.o`
  (the conflict resolution) built. The full `all` build's only failures are the pre-existing `ggml.h` /
  `ggml-cpu.h`-absent `tests/ds4_*`, `tests/mm3_gguf_test` and `hy4` targets - none in this diff (the worktree
  carries no vendored ggml, `MAYA_NATIVE_EXPERTS=OFF`), the same pre-existing failure the nc-speed-mmvq branch
  report recorded. Logs: `scratch/int-speed-a-review/cuda-{configure,build,build-libs,build-tests}.log`.
- **Tools suite** (`/opt/llm/saguaro/.venv/bin/python -m unittest discover -s tools -p 'test_*.py'`): **Ran
  4468, FAILED (failures=3, errors=1, skipped=86)** in 1250 s, run clean (no build beside it). All four
  failures/errors are the known base set: `test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen`
  (host-state, int-14v), `test_rename_upstream.RealTree` x2, `test_repo_tidy.RepoTidy.test_no_task_files_tracked`
  (the tracked task papers). **Zero merge-caused failures** - `test_check_win_macros`, `test_check_env_ban`,
  `test_repeatable_switches` and the 32 `test_draft_measure` tests are absent from the failure set (the win-macro
  fix holds; draft_measure ran, writing `scratch/test_draft_measure/`). The `FAIL: ...mean KL 0.009000...` text
  line is echoed script output inside a passing card-tool test (the house note), not a unittest failure. Log:
  `scratch/int-speed-a-review/tools-suite.log`.
- **HIP syntax check** (the brief's exact command): `/opt/llm/saguaro/.venv/bin/python tools/hip_syntax_check.py
  --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201
  -j 16` -> **rc 0**, "all ... HIP compiles clean for gfx1201" (app 2/2, engines/qfn 264/264, ggml 56/56,
  models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 = 646 sources). Never
  deferred. Log: `scratch/int-speed-a-review/hip-check.log`.
- **CPU-only decision tests** (no card; the route is a pure header, the table test is pure-header dispatch):
  `glm_mmvq_route_test` 526 checks 0 failed; `nemochonk_mm_il_table_test` OK across its four scenarios
  (51+39+7+3). Both match the branch reviews. The GPU-dependent family tests (gdp_fused / gdp_replay / model /
  gdp / the two device parity tests) are **left to the manager** and listed below.

## GPU / card tests left to the manager (none run here)

Per REPORT §9 and the branch reviews: `glm_mmvq_device_test` + the gl-speed-mmvq card A/B (T4 / 9070 XT / P40,
KL vs the old kernel); the gl-speed-tp and gl-speed-collectives card A/Bs (mangonel TP4 / TP2x2 under G3, parity,
the hand-off / fused path under streams); `nemochonk_mm_gemv_parity_device_test` per card twice (default and
`=0`) + the P40 / 9070 XT table sweeps + the +5-10 % decode A/B; `nemochonk_gdp_fused_test` / `gdp_replay_test`
/ `model_test` / `gdp_test` under a GPU build with the switch on AND off; the replay-vs-snapshot decode A/B; the
`nvcc -Xptxas -v` register check on gdp.cu; the P40 (sm_61) build on the manager's CUDA 12.x host; the
draft-measure runs (`tools/card_tests/draft_measure.py` on both families); `host_e2e_py` / `host_fake_cards_py`
/ `serve/test_model_host.py`; the standalone env gates (`tools/check_env_ban.py`,
`tools/gen_env_switch_table.py --check`) over the merged tip.

## Plan conformance

Every numbered item the PLAN (body + the binding 12-22 Update) requires, each marked done (commit) or missing.

| # | PLAN / Update item | Status |
|---|--------------------|--------|
| 1 | Base `saguaro/q1-int-14v` (`f1664b305`) | done (base; diff anchored there) |
| 2 | Merge `q1-gl-speed-tp` (one merge commit) | done (`255682e1fa`, review `b4052489d`) |
| 3 | Merge `q1-gl-speed-mmvq` | done (`ae6c7ee163`, review `0562cccc6`) |
| 4 | Merge `q1-gl-speed-collectives` | done (`e3a6e5cb33`, review `27d2a4ab7`) |
| 5 | `q1-gl-speed-graphs`: skip if sup state not done/passed, and say so | done (skipped - FIX-FIRST on a manager action, branch carries `BLOCKED.md`; reported §3) |
| 6 | `q1-gl-dflash2-e2e`: list as "not in" if it has not passed (do not wait for it) | done (not in, reported §3) - **but see N1: its review `a77d13549e` (MERGE-WITH-NITS) landed after the merges; the report's "no review commit / has not passed" is stale** |
| 7 | Merge `q1-nc-speed-mmvq` | done (`b458f0b576`, review `ddc76062e`) |
| 8 | `q1-nc-speed-graphs`: skip if not done/passed, and say so | done (skipped - blocked, card-verified refactor needs a manager decision; reported §3) |
| 9 | Merge `q1-nc-speed-gdp-fused` | done (`4c18dfbe8c`, re-review `8c1e9cbf1` MERGE) |
| 10 | `q1-nc-speed-ep`: list as "not in" if it has not passed (do not wait for it) | done (not in, reported §3) - **but see N2: the report cites the stale `8b66fd278`; the walk has since landed and the re-review `4548ced8e` is FIX-FIRST on a narrower MoE-within-a-group gap** |
| 11 | Merge `q1-nc-gdp-replay-rollback` | done (`ba6820094c`, review `4cdccb077`; the §2.1 conflict resolved - verified above) |
| 12 | Merge `q1-nc-gl-draft-measure` (tools) | done (`102139a251`, review `ed4f690fb`) |
| 13 | Every speed change behind its own switch; list each switch, default, how to set, in the REPORT as a table | done (REPORT §4 table; defaults accurate, verified in code) |
| 14 | CUDA (sm_75) build for models/glimmer + models/nemochonk into `build-speed-a/` (new dir) | done (coder's `build-speed-a/`; re-verified rc 0 in a fresh dir here) |
| 15 | Tools suite | done (re-ran: 4468 ran, only the known-base failures) |
| 16 | HIP syntax check | done (re-ran rc 0, 646 sources gfx1201) |
| 17 | Do NOT bump VERSION | done (`1.4.0-beta.16` unchanged) |
| 18 | Commit; REPORT | done (7 merges + fix `ead28fb655` + REPORT `4bff7e0869`) |
| 19 | (Update) Start now; do not wait for gl-dflash2-e2e / nc-speed-ep; merge what passed at start | done (started 21:30; 7 passed-at-start branches merged; the two named not waited for) |
| 20 | (Update) Drop the branches' task papers (FIX-REPORT / REVIEW-RESULT / REPORT-* / PLAN-*) | done (verified: only int-14v papers + REPORT-int-speed-a remain) |
| 21 | (Update) **All switches default OFF here**; with them off rc2 behaves as without the merge (say how checked) | **deferred** - the "say how checked" half is done (REPORT §5, four ways), but four switches default ON and the coder deferred the flip to §10 Q2 instead of flipping or writing BLOCKED.md (finding **F1**, the FIX-FIRST ground) |
| 22 | (Update) Qwen4 and the other families: zero change | done (REPORT §6; verified: zero engines/ + other-family src/ paths, native_mmvq.cu additive, host serves only the two families) |

Row 21 is deferred -> per REVIEW-BRIEF.md:11 and `tools/review_lint.py` the verdict is FIX-FIRST, never a merge
verdict. Rows 6 and 10 are done (the dispositions are plan-conformant) but carry the stale-evidence nits N1/N2.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent from this worktree - both candidate paths
verified; no wire / behaviour / spec rule changes in this diff).

REVIEW-RESULT.md is the only file written and committed (named-path `git add -f` past the shared exclude, the
house pattern); no code edited; no `BLOCKED.md` (this is a review verdict, not a blocked run); relative paths
only except the brief's HIP toolchain arguments and the sanctioned venv python / nvcc; `scratch/` for every log
and the fresh build dir; tests one at a time; no GPU / engine / nvidia-smi / rocm-smi; no `cd` / `cd ..`, no
`git stash`, no `pkill -f` / `pgrep -f`; no sub-agents; no questions asked (unattended); no Co-Authored-By /
Claude-Session / Assisted-by lines; no `git add -A`; nothing pushed (the manager's).