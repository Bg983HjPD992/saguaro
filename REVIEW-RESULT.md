# REVIEW-RESULT - up-maya-poly-1213 (the Project Maya + PolyStrata upstream intake survey)

**Verdict: MERGE-WITH-NITS.**

Range reviewed: `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` = 3 commits
(`96e7ec0b0f` batch 1, `9248d27a10` batch 2, `5ae4534d9d` batch 3; HEAD `5ae4534d9d`), one file,
`REPORT-up-maya-poly-1213.md` +555 lines, read-only against PLAN-up-maya-poly-1213.md and the report
itself. This is the report-only run the plan orders ("Survey only, no code, no GPU, no sub-agents;
commit REPORT-<task>.md"): no code file changed, so the correctness / feature-OFF byte-identity /
locks-threads-stdout / generated-file checks are moot by construction - `serve/qfn_engine.py` is
untouched in the diff (verified), and nothing else under src/, engines/ or serve/ moved.

## What this review verified (every file:line opened in this session, all in-worktree)

**The report's one crash-class item (REPORT 1.1, `ac58f5ce41` - the top-5 #1 port) holds at every
cited line.** `src/hy4/hy4_lane.cpp:485` is `Lane::parallel_for`; its job-state writes (`p->items`
partition :498-503, `p->f = &f` :522, `p->done` :523, `p->open` :524, `p->gen.fetch_add` :525) run
with NO caller-level lock - the only mutex (`std::mutex mu` at :144) is taken at exactly the five
worker-internal sites the report names (:169/:226/:241/:422/:527), and :527's hold is the sleeper
handshake only. `src/ling/ling_model.hpp`: the four counters are plain `unsigned long long`
(:575-578) and `last_kernel_` a plain `std::string` (:633), written from the stage_worker threads
(`ling_model.cu`:600/:3108/:3117/:3131/:3544/:3609/:4501/:4912/:5916/:5963 and the `last_kernel_`
writes at :3471/:4281/:5845). Reachability chain verified end to end: `stage_worker` at
`ling_model.cu:5443`, one per GPU, spawned at :5544, calls `run_gpu_stage` (:5125) which calls
`ffn_moe_prefill_macro` (:4234) at :5172 and :5335, which reaches `lane_->parallel_for` at :4506,
and `run_cpu_entries` (:3121) at :3161 - so with ngpu >= 2 two stage_workers can interleave the
Lane's job handoff, exactly the report's claim. The prefill H2D rides `g.s_copy` (:4509 region) and
the cross-GPU hop rides `gn.s_copy` (:5509) - the shared-stream fact behind the report's `s_xfer`
point is real.

**Section 1.2 / 2.4's GR citations hold.** `engines/qfn/src/kernels/cuda/fused_gr.cu`:1271 carries
the "same sums in the same order ... gr_parity checks ... bitwise" comment, :1286-1287 the
SAGUARO_HC_Q8 plain-down-kernel comment, :1409 the "AMD fast path (SAGUARO_GR_FAST, default 1"
comment - and the default is real: `gr_fast()` at :2297-2306 returns true unconditionally under
`#if defined(__HIPCC__)` (:2302-2303), so gfx1201 runs it by default.
`engines/qfn/src/kernels/gr_parity.cpp` (825 lines) tests T 1..8 (`kFusedGrMaxT = 8` at
`engines/qfn/include/strata/kernels/fused_gr.hpp:69`), direct AND captured-graph replays, plus the
SAGUARO_QFUSE q8_1 image check (:416-459) - matching the report's description and leaving the
1.2 audit (its own open question 6) honestly open.

**All twelve zero-hit NOT-APPLICABLE claims re-ran clean** (zero hits each): ATTN_OL/ol_q/ol_go in
src/ds4/; glm_hip_kda/block_sum_128/win_peer in src/; DSA_SELECT_MB/SELECT_MB; df2_early/
early_commit/ev_df2_tap in engines/qfn/; bell_on/bell_cap; wrap_reason in serve/; PrefaultPool;
FLY_WINDOW/fly_win; LATE_PART/late_post; moe_down_dedup/HIP_HC2P; `--parallel` in
engines/qfn/src/program/generate.cpp (the flag IS in our src/program/generate.cpp at :5972-5974,
SAGUARO_GLM_SEQS, as the report's parenthetical says).

**The remaining opened citations, all verified:** ds4_model.cu :26413 (`cudaGetLastError()` BEFORE
the :26414 instantiate - the report's item-3 NIT is real), :25882-25883 (graph_dbg.dot under
graphs_debug()), :26467-26471 (the inert HIP graphs stubs), :26463-26465 (recap), :25811 (member
re-feed), :4620/:4629 (DS4_FIN_FOLD/DS4_KV_ONE), :23378 (pick_path), :6140 (DS4_PICK_MAX), :23191
(PC speeds). glm_fast_state.hpp:55-65 (wait_event: 8 spins then 50 us sleeps), glm_window.cu:1858-1864
(same shape) and :686-688 (WIN_MULTI), glm_fast_path.cu:9673-9694 (spec_kda_copy on `F->cs`, the
copy inside the window at :9691) and :8976 (the bare `yield()` loop), glm_batch.cu:2752/:2825-2833
(SAGUARO_GLM_DSA_SCORE dispatch, TC default on CUDA), glm_fast.cu:1676/:1762 (`__CUDA_ARCH__ >= 800`
gates) and :1946/:5811 (mma_ok dispatch), glm_model.cu:1536-1548 (head split EXL3-only, `return true`
without splitting when the mats are absent). serve/server.py:2509-2513 and serve/qfn_engine.py:2003-2006
(projection_key, explicit-bools-only cvec), serve/qfn_engine.py:281-283 (BATCH_WRAP_SPILL).
engines/qfn/src/program/generate.cpp:6803 (batch MTP force-enable), :1077-1078 (--mtp-q4), :739-740/
:843-845 (PLE bounded row cache + prefetch A/B). engines/qfn/src/core/dflash2.cpp is 770 lines,
verify.cpp:2698/:2727 the df2 tap rows, engines/qfn/src/core/expert_source.cpp:5422 the doorbell ring,
engines/qfn/src/core/layer.cpp:483 doorbell_publish, engines/qfn/metal/include/metal_compat/
cuda_runtime.h:50 (cudaStreamCaptureModeRelaxed), include/maya/hip_compat/cuda_runtime.h:105
(cudaLaunchKernel -> hipLaunchKernel), src/hy4/hy4_model.cu:5809 (`Lane(o.cpu_threads)`),
tools/qfn_fit.py:36 (MIN_CC = 60), tools/test_ds4_tp_uneven.py exists, saguaro.py:1576 (rocm_sdk),
:2137/:4995/:5011 (disk checks), :10133/:14041 (the --reserve-gb wiring).

**The report's disclosed deviations are accurately disclosed.** Base: VERSION here is 1.3.7-rc1 and
the plan names rc4 - verified, and `8bae015fe3` exists with branch `saguaro/q1-rel-137-rc4` (open
question 3 is a real, correctly-stated question). The do-not-repeat branch copies
(`saguaro/q1-up-poly-1211`, `saguaro/q1-up-smp-1212`) exist as refs. `plans/q1/upstream-1213/*` is
indeed absent, and the working data (`scratch/upstream-1213/`, `scratch/polystrata-1213/`) is present
and gitignored (tree clean). The upstream counts (Maya 13 in-window, Poly 29 + 5 merged + 56 updated,
Maya "76 PRs" not reproducible) cannot be re-verified from inside the worktree - the clones are
outside it - and the report says exactly that.

**Hygiene.** Each batch commit touches only the report file; no attribution trailers in any of the
three; PLAN-up-maya-poly-1213.md untracked as stated; worktree clean at review start; the diff's
only path-like strings are prose (the two external clone paths named in the deviation disclosure and
"token" in the throughput sense) - no secrets, no key material. This review read nothing outside the
worktree (the shared info/exclude under the common git dir was NOT opened; the report's force-add
claim stands as disclosed).

## Findings (severity order)

- **NIT-1 (plan-compliance, the report's deliverable):** PLAN line 4's "Mark each item with the tag
  it shipped in" (v1.2.13 -> v1.2.14; v0.2.20-poly.13 -> poly.14, rc.1 12-11) is not implemented: no
  row of the 3.1/3.2/3.3 tables carries a release tag, and the omission is not disclosed. Only §0
  names the version transitions, the two Maya release commits appear as docs rows (REPORT:322-323),
  and "#690 poly.14 follow-up" is the one tag mention in the tables (REPORT:480). The substance is
  mostly covered - the release diffs' code IS the window's in-window commits the tables classify, and
  the window sweep cannot miss tag-only code that reached main - but a reader cannot tell which items
  shipped in v1.2.14 vs v1.2.13. One manager pass adding a tag column (or a paragraph in §0 saying
  the window subsumes the tag diff) closes it; no code impact.
- **NIT-2 (wrong line citation):** REPORT:179 cites `serve/qfn_engine.py:281-283`/`:1179` for the
  "SAGUARO_BATCH_WRAP_SPILL / thinking-budget path". :281-283 is right (verified), but :1179 is the
  READY-read timeout loop (`timed_out = False`, :1179-1180); the thinking-budget wrap-up sites are
  :1332 (`keep_slot_for_next`: "the thinking budget's wrap-up") and :2709 (the wrap-spill collection).
  The substantive claim (our wrap-up is that path, not an upstream `wrap_reason`) stands - zero
  wrap_reason hits verified - so this is a citation fix only.
- **INFO-1:** REPORT:107 says the four counters live at `ling_model.hpp:575-577`; they span :575-578
  (`ssd_fetch_picks_` is at :578). Off-by-one in a range, no substance.
- **INFO-2:** REPORT:263 cites `mla_attn_tc2_kernel` at `glm_batch.cu:1235`; :1235 is the kernel's
  doc comment, the definition is at :1245. Same declaration block, no action.
- **INFO-3:** the base-mismatch disclosure (REPORT:3-5, open question 3) checks out exactly as
  stated (see above) - recorded so the manager knows the review confirmed it rather than took it on
  trust.

## Runs and the GPU list

The plan names no test modules (it is a survey: "Survey only, no code, no GPU, no sub-agents"), so
this review ran none - no build, no test binary, nothing on any GPU, consistent with the run rules.
The report's own section 4 (GLM-on-gfx1201 baseline; the 1.2 GR-parity audit and its conditional
gfx1201 re-run; the T4 rows/DSA arch audit; the post-port suites for 1.1/2.4/2.2) stands as written
and is this review's GPU list for the manager - nothing added, nothing removed. The one FOR-1.3.7-
FINAL item (1.1) and its 2-4-hour port estimate, plus the licence decision (open question 2), are
the manager's to call; this review found no error in the report's reasoning behind either.

REVIEW-RESULT.md is the only file written and committed (added by named path past the shared
info/exclude that names it, the house way); nothing else edited or committed; no GPU touched; no
sub-agents; no questions asked; relative paths only; no cd, no git stash, no git add -A; scratch
files under scratch/.