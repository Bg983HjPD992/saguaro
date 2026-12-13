# REVIEW-RESULT - shortlist-138: MERGE-WITH-NITS

**Verdict: MERGE-WITH-NITS.**

Reviewed `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` (one commit, 0d2cbe255f, one file:
`REPORT-shortlist-138.md`, +630/-0) read-only against PLAN-shortlist-138.md and the report itself.
No code changed, so the feature-OFF / locks / threads / stdout / generated-file checks are moot by
construction: `serve/qfn_engine.py` is untouched (the diff touches no file but the report), no lock,
thread or output line is added, and no build or test was owed - the plan is code-free and names no
test module, so none was run here either (the run brief allows only plan-named modules; the report's
"Tests run: none" at REPORT-shortlist-138.md:586-589 is consistent). No GPU touched, no sub-agents,
relative paths only.

## What was verified (all at this worktree's HEAD = the base tree; the commit adds only the report)

**Plan structure**: §1 carries the top 10 ranked by expected-gain x confidence / agent-hours, each with
what / source / exact / hosts / cost and a 4-line queue-ready brief (all ten fields present); §2 is the
card-test batch for the already-built work (one test line, arms per switch, <=5 min runs named, host
per arm, the ckpt-capture repro the single disclosed exemption); §3 is the rest, one line each; §0
merges the duplicates the plan asks to merge and folds the eight reviews' corrections. The base note
(:36-45, :604-610) discloses the local-vs-remote `saguaro/q1-rel-137` split.

**Verification table (§1, :292-305) - every row re-grepped, all hold**:
- Item 1: verify.cpp:5053 (`Verifier::commit_deferred`), :5120 (`cudaEventRecord(ev, cs_)` inside it);
  generate.cpp:2497 (`cudaEventSynchronize`), :20148-20157 (`slot_writers` -> `commit_events`),
  :22148 (the setup thread taking `writers`) - all as cited.
- Item 2: verify.cpp:2646 (`copy_rows_from_mapped_after`), :2667 (`native_moe_combine_multi_hits_gated`),
  :2672 (`..._added`) - the copy -> combine shape present.
- Item 4: iq_kernels.cu:255 (the IQ1_S comment), :259-260 and :1115-1116 (`get_int_b2` + the
  register byte-pointer cast on both IQ1_S paths); s2_expert_grouped.cu:842 (the cast) - present.
- Item 5: generate.cpp:27915 (`mtp.draft`), :27561 (`policy.choose`), :27546 (`wide_skip` T=1),
  :27881-27892 (the zeroed-drafts machinery + the comment's exactness argument) - present.
- Item 6: sampler.cu:305/:486/:891 (`inv_t`), :868/:964/:1252/:1350 (the NaN-unsafe greedy tests);
  generate.cpp:9607/:19994/:26765/:29845; verify.cpp:4002/:4882/:5744; mtp.cpp:829; the four
  sampler_parity.cpp copies at :38/:74/:221/:351 (all four are the `inv_t` line) - the 17-site list's
  every spot-checked member present and NaN-unsafe as described.
- Item 7: server.py:2415 (`bias_key`, `:g`), logit_bias.py:101 (`engine_key`, `:g`), logit_bias.hpp:9
  (the -100 comment) /:26-31 (`value == -100 ? -inf` at :30); test_server.py:767-769's expectations
  (`logit_bias=7:-100,42:2.5`, `3:1`) format identically under `.9g` - the report's hold claim checks.
- Item 8: frontend.py:884 (`MalformedToolCall` class), :2193 (the catch - parse-failure logging only);
  response_schema.py:6-8 (KEYWORDS lack `$ref`/`$defs`/`oneOf`/`allOf`), :71 (the unsupported raise) -
  present; the frontend's `$ref`/`oneOf`/`allOf` parser at frontend.py:1088-1096 confirmed.
- Item 9: ple_reader.cpp:398 (`max_inflight` set) before :402-403 (`free_slots` filled); :443-446 (the
  unbounded drain, `wait(c, 64, -1)`) - present.
- Item 10: hy4_lane.cpp:485 (`parallel_for`), :522 (`p->f = &f`), :525 (`gen.fetch_add`) with the only
  mutex at :527 (sleeper wake-up, not the job state) - the unlocked shape present; ling_model.cu:5443
  (`stage_worker`), :5544 (one thread per GPU), :4506/:3161 (the two `lane_->parallel_for` reach sites)
  - present.

**Base-note claims**: remote `saguaro/saguaro/q1-rel-137` = `fcea245180`, VERSION `1.3.7-rc7`, exactly
35 commits ahead of `cde67168cb`; the rc7 line shifts verified (generate.cpp:9662 = this tree's 9607,
:20135 = 19994, :5806 = 5805); the ckpt-capture step-3 commits `2fc840c7ca`/`72e616149c` are ancestors
of rc7 (the pullback is in the line); `b2a2c3360c` exists with the 132-mount validation shape cited by
the ckpt-capture report; `e428f00756` (batch-mtp-passes tip) merged into int-138a at `258c57a88e`
("int-138a merge 1"). All as stated.

**§0/§3 claims spot-checked**: all eight scratch/inputs review copies carry MERGE-WITH-NITS (nothing
rejected, nothing dropped - correct); the #9434 Q8_V70 absence is a zero-hit grep and the Q8G
ALREADY-HAVE half is native_mmvq.cu:2980-2988 (`SAGUARO_SM75_Q8G`, default-on since K1); qsa_select.cu:3190-3194
(`SAGUARO_TOPK_REG_MIN_BLOCKS`, default 7168 at :3194); native_router.cu:434 (`route_topk<256, 8>`) vs
:440 (the 512x10 resident comment); conversation_cache.hpp:662-671 (`put`'s four-vector publish);
server.py:10255-10265 (`/slots` list-only); pinned.cu:60-69 (`SAGUARO_NO_LARGEPAGES` default-on) and
:314 (the half-arena rule); server.py:569-591 (`claim_yield`), :3223-3246 (the http(s) image fetch with
the R7 body limit at :3228), :4515-4528 (the start cooldown), :8363-8371 (held/release);
generate.cpp:8510-8511 (the profile-only cap), :5805-5806 (`loop_adapter_load`); fused_gr.cu:1409
(GR_FAST default 1); qsa_decode_attn.cu:374/:481-489 (V3 CUDA-only); native_head.cpp:21/:80-81 (Q6_K
head); expert_cache.cpp:431-459 (one-at-a-time grow) /:526 (the give-back comment); peer_experts.hpp:42-46
(complement-only `open`); ds4_store.hpp:170-178 (`cls_[]` size classes); ds4_model.cu:23378 (`pick_path`),
:26413-26414 (`cudaGetLastError` before the instantiate), :25882-25883 (`graph_dbg.dot`); docs/DIVERGENCE.md:634-635
(slots 8 -> 4, n4 +3.6 %); saguaro.py:11114 (`--spec-min-p 0.7`), :1576 (`rocm_sdk()`);
CMakeLists.txt:242 (#2280); VERSION = 1.3.7-rc1 and serve/test_update.py:113-119 (the VERSION gate);
glm_fast.cu:1676/:1762 (the sm_80-gated `mvc_mma_*`); glm_fast_state.hpp:55-65 + glm_window.cu:1858-1864
(the event-wait ALREADY-HAVE) and glm_fast_path.cu:9673-9694 (`spec_kda_copy`); inkling2v_patch.py:264-270
(the cap-and-resize shape); mm3_vision.py:29-58 (the M3.1 cap); tools/qfn/build_hip.sh and the
qfn-hip-compile CI job exist; docs/design/burst-b.md and burst-edit.md exist; int-138a's report §7.2
(the wiring step, "the branch's REPORT section 5, in scratch/") and §8.3 (the DRAFT_PASSES gate) are the
sections the shortlist cites; int-138a's CHANGELOG carries the hesitation bullet under the released
1.3.6 heading with the stale `=0 turns it off` wording, and the two stale docstring lines are
loop_guard.py:27 and test_loop_guard.py:260 ON THAT BRANCH (both verified there - default off, wrong
wording); `bad7c2a059` exists; mtp_pass.cpp:263-264 on int-138a is the multi-gate hold (the per-
participant `HostGateGuard` array). The batch-mtp-passes source figures are at that branch's REPORT
:134-135 (see NIT-1).

**House/process**: the commit adds exactly its named file, no attribution trailers (trailers empty),
PLAN-shortlist-138.md stays untracked (shared info/exclude :1158), the report was force-added past the
exclude's :1159 REPORT pattern (confirmed via `git check-ignore --no-index`: :1159 for the report, :42
for REVIEW-RESULT.md - the report's :581-583 and :625-629 process claims hold); the scratch/inputs
copies are uncommitted under gitignored `scratch/`; no absolute paths and no secrets in the report
(scan clean); no paths outside the worktree read or written.

## Findings

### NIT-1 - §1 item 3's slot figures: three numbers for four slot counts (REPORT-shortlist-138.md:124)

"Basalt measured +1.32/+3.23/+6.66% at 2/4/8/16 slots" - the source (saguaro/q1-batch-mtp-passes's
REPORT, :134-135) gives FOUR figures: +1.32 / +3.23 / +6.66 / +6.35 % at 2 / 4 / 8 / 16 slots. The
16-slot figure (+6.35 %) is dropped while its slot count stays in the list. The wiring brief's
expectation ("should land in that neighbourhood") is unaffected; quote all four or drop the 16.

### NIT-2 - §3's #2413 line points at a line that does not carry the cited figure (REPORT-shortlist-138.md:463)

"(our start-path read carries vram_free_mib, generate.cpp:9143)" - generate.cpp:9143 is a comment in
the layer-split pre-flight region (:9141 mentions `cudaMemGetInfo`); the `vram_free_mib` token lives at
generate.cpp:2191/:2202 (`g_req_vram_free_mib`), :15551 and :16194 (the start/log format lines) and
:23987 (the store). The claim itself holds (the start path does carry `vram_free_mib` - :15551 is the
start line), the pointer is off; fix to :15551 (or :2191) when the item is queued.

### NIT-3 - §3's #8529/#8512 line points at a `return;` (REPORT-shortlist-138.md:562)

"our session_dir.cpp:747 already reads off NVMe" - :747 is a `return;` in the save-log path; the NVMe
read is the reader pool at session_dir.cpp:899-902 ("read on a pool thread ... read together on the
NVMe", the F10 comment). The claim holds at :899-902; the pointer is off by ~150 lines.

### INFO-1 - length vs the plan's "Short and plain" (REPORT-shortlist-138.md:1-630)

630 lines for a shortlist (the surveyed reports ran ~100-300). Every top-10 item is fully structured
and §3's entries are one logical line each (some wrapping to two), so the manager's queue reads fine;
recorded because the plan said "Short". No action owed - the density is the verified-citation burden
the plan's own "verify each top item" clause creates.

### INFO-2 - §2 arm 4's tool path is branch-local, stated implicitly (REPORT-shortlist-138.md:336-337)

`tools/qwen4/ckpt_reuse_bench.py` does not exist in this tree - it is on `saguaro/q1-ckpt-reuse-workload`
(verified via `git ls-tree`). The report's own framing ("tool-only - no engine impact, its arms run on
any 2-slot build", :316-317) covers it, but the brief could name the branch path so the arm is cut
without a grep. No correctness impact.

## What this review did NOT do

No test modules were run: the plan names none (code-free report task) and the brief allows only
plan-named modules - the report's own "none" is the correct record. No GPU code was built and no GPU
touched; the manager's card list is the report's §2 as written (mangonel arms 1-4, mortar arms 1-5,
paul's config arms, the Mac's separate temp-0 confirmation) plus §1's briefs' card gates - this review
adds nothing to it and removes nothing from it. The three NITs are citation fixes for whoever queues
the items; none changes a ranking, a verdict on a branch, or a card arm.

REVIEW-RESULT.md is the only file written and committed (force-added past the shared info/exclude that
names it at line 42, the house way); nothing else edited or committed; no GPU; no sub-agents; no
questions asked; relative paths only, no cd, no git stash, no git add -A; scratch files under scratch/.