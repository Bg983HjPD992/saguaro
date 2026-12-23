# REVIEW-RESULT

VERDICT: MERGE-WITH-NITS

# REVIEW - gl-dflash2-e2e: Glimmer decode with its DFlash-2 drafter driven end to end

Reviewed `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` against PLAN-gl-dflash2-e2e.md and
REPORT-gl-dflash2-e2e.md. The range's first half is the two merged, already-reviewed lanes the plan names
first (2a39def30 saguaro/q1-gl-speed-tp, 4d864b499 saguaro/q1-gl-speed-mmvq - both real two-parent merges;
their own reviews stand in the history at b4052489d and 0562cccc6, and this review replaces the merged
REVIEW-RESULT.md that carried them). This lane's own delta is 1289ffcd9 (the decision comment + the stale
register.cpp comment), f62fff45a (the plan's upstream citations at the seam), a440229a5 (the acceptance per
position on the done + ended lines), f289fefc5 (the end-to-end loop test) and 466b6b243 (the report).
Read-only review; this file is the only thing written.

The lane's code delta is small and honest: the draft/verify loop already existed in the tree and is
family-agnostic (HostLoop::decode_all proposes through the sm::DraftKind seat, runs ONE target step over
every row's drafted cells, verifies with the sampler's point-mass pick and appends only the accepted
prefix). What the lane adds is the decision made explicit with the plan's citations at the seam, the
acceptance-per-position telemetry on the engine's lines, and the family's first end-to-end loop test. No
correctness bug found; every plan item is done and committed; no test was weakened or flipped (the test
diff is purely additive: one new file + the CMakeLists registration; host_loop_test.cpp is untouched).

## Verification I ran myself (this box, CPU + build only; no GPU work, no card touched)

- **CPU build at HEAD** (scratch/build, Release, MAYA_ENABLE_CUDA/HIP=OFF): rc 0; zero warnings in any file
  this lane touched (scratch/review_cpu_build.log).
- **glm_draft_loop_test - the plan's unit test** (a tiny synthetic Glimmer + drafter on the host seat):
  ctest Passed (fixture glimmer_fixtures green first), then ran directly: 99 checks, 0 failed, rc 0
  (scratch/review_glm_draft_loop_test*.log). The report's numbers hold first-hand: cases A (four fixed
  prompts incl. the golden's 40 tokens) and A2 (chunk 7) and C (two rows in one step) and D (the second
  turn) all drafted == plain; case E's perfect chain books 22 of 70 accepted over mixed rounds in 7 steps
  against the plain 29, equality holding; the booking invariants (sum == accepted, monotone prefix, bounded
  by the rounds) are checked per run.
- **host_loop_test** (the loop-logic-on-fakes regression over the changed host_loop.cpp): OK; the new done
  line is present and correct - the toy family's drafting case carries `drafts accepted 15 of 25,
  acc/pos (0.889, 0.778), mean acc len 2.667` exactly as the report states, and the plain case degrades to
  the token count (scratch/review_host_loop_test*.log).
- **HIP syntax check - the brief's exact command** (`tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  rc 0, `app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201` - the
  report's final line, matched exactly (scratch/review_hip_check.log).
- **CUDA compile build** (FRESH dir scratch/build-cuda, nvcc 13.1.115, `-DCMAKE_CUDA_COMPILER=
  /usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75`; compute_75/sm_75 verified in every
  flags.make): 164 CUDA objects, 0 failures, every target built to 100% (scratch/review_cuda_*.log). The
  merged mmvq lane's IL kernels are in the objects (`native_mmvq_il_kernel<IlQ3K,...>` symbols in
  maya_kernels's native_mmvq.cu.o) and the parity tests link (glimmer_linear_parity, iq_mmvq_parity_test,
  ...). 19 warnings, all pre-existing in files outside the whole diff range (src/core/weights.cpp,
  src/ds4/ds4_kernels.cu, src/hy4/hy4_model.cu, models/nemochonk/kernels/dsa.cu, runtime/serve/src/
  engine_server.cpp, src/program/generate.cpp); zero in any changed file. No CUDA binary was run -
  compile-only.

Correctness checks first-hand (file:line):

- **The booking arithmetic** (runtime/sched/src/host_loop.cpp:518-530): a round accepting a drafts credits
  position i for every i < a, per row (acc_pos) and engine-wide (LoopStats.drafts_acc_per_pos); rounds
  count only the rounds a draft was offered (n > 0), so the rate denominator is right and `offered > 0`
  implies `rounds >= 1` - no division by zero (done_line guards `offered <= 0`, host_loop.cpp:24;
  host_main.cpp:614 guards `draft_rounds > 0`). The figures are consistent: sum(acc_pos) == accepted,
  acc_pos is a monotone non-increasing prefix vector, each count <= rounds (the test's check_booking pins
  all three, glm_draft_loop_test.cpp:234-248). Mean acc len = 1 + accepted/rounds (the anchor included) -
  verified against the test's own line (22 of 70 over 6 rounds: rates 1.000, 1.000, 0.667, 0.667, 0.333
  x 6 = 6, 6, 4, 4, 2, sum 22; mean 4.667).
- **No stale telemetry across slot reuse**: rows are reset wholesale at admit (`r = Row{}`,
  host_loop.cpp:222), so acc_pos/rounds/produced/accepted/offered start fresh per request.
- **The verify + append path is unchanged by the lane**: a is the leading accepted prefix from
  sampler_.verify, cells[0..a] are appended and out[0..a] emitted, r.pending = out[a]
  (host_loop.cpp:502-538) - the lane's booking sits between the stats update and the append, touching no
  existing line.
- **The no-rollback rule** the append-only-accepted design relies on holds in the library: the block's own
  keys stay out of the ring and a block reads ring positions strictly below its start (`j < s`,
  models/glimmer/kernels/dflash2_cpu.cpp:192-198), so a rejected cell's taps are never read before the
  next feed overwrites them.
- **The selector is greedy-lossless by construction**: df2_select (dflash2_cpu.cpp:261-284) takes a
  per-position greedy argmax over the top-k candidates with a strict `>` (ties to the lower candidate);
  the selector only proposes - the target's own verify decides, so a rejected candidate changes no token.
- **The block + taps the plan names are in the tree as described**: propose() places r.anchor at pos 0
  through `d->block(nullptr, 0, r.row.pos, r.anchor, fn)` with max_drafts() = block - 1 = 15
  (glm_model.cpp:289, 320); the walk d2d's the residual ENTERING the tap layer into the drafter member's
  B_TAPS before the layer's attention (glm_model.cpp:1019-1026); feed_drafter feeds those taps to the
  conversation's own drafter_kv ring (glm_model.cpp:1112-1128); propose() reads only that part
  (glm_model.cpp:313-319). The citations (f62fff45a) sit at the seam (glm_model.cpp:249-273) and name the
  plan's list: speculative.cpp:78,80,605,809-812,1011,1153,1352-1356 + muse-glimmer.cpp:81 (MIT),
  vLLM dflash2/speculator.py:266-281 (Apache-2.0), SGLang dflash.py:640-677 (Apache-2.0), ExLlamaV3
  dflash2.py:25-26,42-43 + muse_glimmer_assistant.py:14-17 (MIT), mistral.rs dflash/mod.rs:5-7 (MIT).
- **The stale register.cpp comment is gone and the replacement is accurate**: the engine path does call the
  registry - host_main.cpp:41's kArchFamily maps "muse-glimmer" to the family, :354 find_family resolves
  it, :507 calls fam->factory(cfg), and register.cpp:48 registers glimmer's describe_config + make_model.
- **Locks / threads / stdout**: no locks are involved; HostLoop runs on one sched thread; acc_pos/rounds
  are mutated only in decode_all and read in finish/fail; the done line is one fprintf to stderr per
  completion (unbuffered, line-atomic), so no in-engine line interleaving - the interleaving visible in a
  merged stdout+stderr capture of the test run is the shell merging the two streams, not the engine.
- **The wire is unchanged**: ev_.done's signature and the BDONE frame are untouched (the done line is
  stderr-only telemetry, as QFN's bdone_say precedent does - engines/qfn/src/program/generate.cpp:16079-
  16088, itself unconditional per answer, guarded on produced not on drafts); serve/qfn_engine.py and
  engines/ are untouched (not in the diff); the ended line's acc/pos append is byte-identical with the
  feature OFF (host_main.cpp:613-623, empty string when draft_rounds == 0). Nothing parses the model
  host's stderr shape: serve/test_model_host.py parses stdout's SSE/"tokens:" lines and uses stderr only
  for failure diagnostics; tools/test_p40_sweep_summary.py parses QFN's "saguaro batch:" line, not this
  one.
- **No paths outside the repo, no secrets** in the lane diff (the upstream citations are source-relative
  paths; the HIP tool's --rocm/--ggml arguments are the harness's own command, not the lane's).

## Findings

### Blocking (FIX-FIRST)

None. Every plan item is done and committed; no required step was skipped or deferred; no test was
weakened, flipped or changed from answered to refused.

### Nits / observations (non-blocking)

1. **"acc/pos ()" - empty parentheses when drafts were offered but none ever accepted.** done_line builds
   the rate list from acc_pos, which stays empty while every round's a == 0 (host_loop.cpp:26-33), so a
   row that offered 55 drafts and accepted none prints `drafts accepted 0 of 55, acc/pos (), mean acc len
   1.000` (the test's own D-case second turn shows exactly this); the ended line carries the same
   `, acc/pos ()` shape when draft_rounds > 0 and drafts_acc_per_pos is empty (host_main.cpp:614-623).
   Cosmetic - the figures are correct (mean acc len 1.000 says the story) - but a zero list or omitting
   the empty figure would read cleaner.
2. **The per-request done line is new stderr output that fires with drafting OFF too.** finish/fail emit
   it whenever produced > 0 || offered > 0 (host_loop.cpp:595-597, 615-618); pre-lane the model host
   emitted no such line, so the feature-OFF path is not byte-identical on stderr (it is on the wire and
   in model output). Noted against the brief's OFF-path bar and disclosed by the report ("the done line
   is additive stderr, and no Python test parses the engine's stderr shape" - verified: nothing does). The
   plan names the done line as the acceptance's carrier, so creating it is in scope, and the QFN bdone_say
   precedent the report cites is likewise unconditional per answer; gating the line on drafts-offered
   instead would be a defensible alternative, but that is a design call for the manager, not a defect -
   flagged here so the manager sees the one OFF-path delta first-hand.
3. **Info: the tiny synthetic drafter's own acceptance is 0/315 on every case-A prompt** (its random
   weights do not agree with the tiny trunk - the report's scratch probes' 0/15 at both alignments, no
   off-by-one). The a > 0 booking path is nonetheless exercised over the REAL loop, verify and booking by
   case E's fake (22/70, mixed rounds) and by host_loop_test's toy family; the trained drafter's rate is
   the card run's (the report's open Q1). Disclosed; the CPU test bars the wiring, not the rate, as the
   report says.
4. **Info: case E's PerfectDrafter runs the trunk's own decode inside propose** (glm_draft_loop_test.cpp:
   154-204, the toy family's ToyDrafter pattern), writing KV at the drafted positions through the
   conversation's SeqView; the loop's verify step recomputes those positions and the equality check pins
   the consistency - it holds over the full 30-token mixed-round run (re-run first-hand). Test-fake
   design, as disclosed.
5. **Info: the ended line's acc/pos append (host_main.cpp:611-631) has no direct test assertion** - no
   Python test or unit test captures the engine's ended line. It is covered indirectly: the same
   LoopStats fields check_booking pins feed it, the construction is guarded (draft_rounds > 0) and
   byte-identical with the feature OFF. The per-request done line IS covered (the test's runs print it;
   host_loop_test's toy drafting case asserts the loop's totals through the done event).

## Plan conformance

| # | PLAN-gl-dflash2-e2e.md item | Status |
|---|-----------------------------|--------|
| 1 | Drive the loop through the existing sm::DraftKind spec machinery; decide vs a Glimmer-local loop and say why | done - 1289ffcd9; the decision comment at glm_model.cpp:228-247 names the reasons (the loop exists, is family-agnostic and is tested; NemoChonk's MTP takes the same seat; the family-specific taps live where the seat puts them; the verify step is layout-agnostic). Verified against the code: decode_all proposes through the seat, one target step over every row's drafted cells, append only accepted |
| 2 | Clean up the stale register.cpp:1-3 comment | done - 1289ffcd9; the replacement is accurate (host_main.cpp:41,354,507 route muse-glimmer through the registry; register.cpp:48 registers the family) |
| 3 | Draft block 16 (anchor + 15 masks) with target-feature taps as upstream injects them; port, cite file:line | done - the port was already in the tree and is verified clause by clause (glm_model.cpp:289,320 the anchor-at-pos-0 block with max_drafts = block - 1 = 15; :1019-1026 the walk's tap copy of the entering residual into B_TAPS; :1112-1128 feed_drafter's ring feed; :313-319 propose reads only the conversation's drafter_kv part); the citations landed at f62fff45a (glm_model.cpp:249-273) covering the plan's whole list (llama.cpp, vLLM, SGLang, ExLlamaV3, mistral.rs, with licenses and the basis note) |
| 4 | The DFlash-2 per-position candidate selector (greedy-lossless) | done - in the library, verified: df2_select (dflash2_cpu.cpp:261-284) per-position greedy argmax, ties to the lower candidate; lossless by construction (the target's verify decides); coverage: glimmer_dflash2_test 267/0 + the fixture test 65/0 (the coder's CPU run) |
| 5 | Verify all drafted rows in one target step (rows on the TP2x2 layout); merge saguaro/q1-gl-speed-tp + saguaro/q1-gl-speed-mmvq first | done - both merges are real and precede the lane's commits (2a39def30, 4d864b499 - two-parent merges carrying the lanes' reviewed tips b4052489d, 0562cccc6); decode_all's one step is rows x width, layout-agnostic; the test's case C pins two rows in one step, each text equal to its alone run's |
| 6 | Append only accepted positions (no rollback for the dense SWA model - mistral.rs's note) | done - the loop appends cells[0..a] / emits out[0..a] (host_loop.cpp:531-537, untouched by the lane); the ring's j < s rule (dflash2_cpu.cpp:192-198) makes a rejected tail safe without rollback; the rule is cited at the seam (glm_model.cpp:245-248, 271-272) |
| 7 | Log acceptance per position (llama.cpp's n_acc_tokens_per_pos, speculative.cpp:195) in the engine's done: line | done - a440229a5; per-row acc_pos/rounds (host_loop.hpp:132-133) + engine-wide LoopStats.drafts_acc_per_pos/draft_rounds (:91-92); done_line on finish/fail (host_loop.cpp:20-40, 595-597, 615-618); the ended line carries the engine-wide figure (host_main.cpp:611-631); re-ran: the line carries the figures, degrades to the plain token count with no drafts, and the wire frame is unchanged |
| 8 | Greedy: drafted text == undrafted text (the test) | done - f289fefc5; glm_draft_loop_test re-run first-hand: 99 checks, 0 failed - the fixture golden's 40 tokens + three synthetic lengths + the chunked read + two rows + the second turn, all drafted == plain, plus case E's forced accept path |
| 9 | CPU build + unit tests (a tiny synthetic Glimmer + drafter where the family has one); the card run is owed - say what it must show | done - the CPU build is green (re-ran) and the family HAS the tiny synthetic pair, so the plan's test is glm_draft_loop_test (re-ran, green); the report's "The card run is owed" section lists the five things it must show (greedy draft-on == draft-off per host on the fixed set; tok/s solo + 2 chats drafting on/off; accepted tok/round by position from the new telemetry; the width per host from ARCH 8's controller; the glimmer-device label + the dflash2 device path on the cards) |
| 10 | Commit per part; REPORT | done - four part commits (1289ffcd9 the decision + comment, f62fff45a the citations, a440229a5 the acceptance, f289fefc5 the test) on the two merges (2a39def30, 4d864b499), plus the report (466b6b243) |

No item is outstanding on any commit: every row above is done and committed on the local branch (pushing
is the manager's job - the branch not being on the remote is not a finding). No test was changed from
answered to refused/failed; the test diff is purely additive (one new 413-line file + 11 CMakeLists lines
registering it CPU-only, LABELS glimmer, FIXTURES_REQUIRED glimmer_fixtures); no assertion weakened
anywhere in the range that this lane owns.

Rules checked: none touched (SPEC-saguaro.md is absent from the worktree - plans/arch-next/SPEC-saguaro.md
and ref/SPEC-saguaro.md both verified absent at HEAD, the latter added in dda06010e and not in the current
tree; the lane's comments cite rule ids - SCHED-1, ARCH 8, OBS-3 - but there is no spec text present to
check them against, and no wire/behaviour rule of the served engine changes: the BDONE frame and the wire
schema are untouched).

## GPU left to the manager (listed, not run here - the cards serve other work)

- **The card run the report specifies** (the g4_drafting row, tools/glimmer/card_rows.py, on mangonel /
  mortar / paul): (1) greedy draft-on == draft-off on the fixed set's text, per host (the CPU test bars
  the wiring, the card bars the trained drafter's agreement); (2) tok/s solo + 2 chats, drafting on vs
  off, per host; (3) accepted tok/round by position - from the engine's own done line (`acc/pos (...)`)
  and the ended line, the two figures this lane added; (4) the width per host from the spec controller's
  cost model (ARCH 8), GR12's off-where-it-loses; (5) the GPU build's own tests on the cards.
- **The glimmer-device label on the cards**: glm_mmvq_device_test (the merged mmvq lane's device test,
  SKIP/77 without a card) on a T4 and a P40, and the dflash2 device path (kernels/dflash2.cu - nvcc
  sm_75+ / hipcc wave32; compiles clean here, compile-only) with its on-card agreement against the CPU
  body.
- The new glm_draft_loop_test needs no card registration (CPU-only by construction, registered inside
  `if(NOT (MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP))`, CMakeLists.txt:3515-3524).

## Housekeeping

REVIEW-RESULT.md is the only file written and committed; the two merged-lane reviews stay in the git
history (b4052489d, 0562cccc6, and the merge 4d864b499's tree) - this review replaces the merged file,
the house overwrite pattern. No code edited; no BLOCKED.md (nothing blocked - the HIP check and the CUDA
compile build both ran here); no GPU/engine/nvidia-smi work (the CUDA build is compile-only, no binary
run); no path outside the worktree read/listed/written (the HIP tool's --rocm/--ggml arguments are the
harness's own command); relative paths only; no cd / cd .., no git stash, no pkill -f / pgrep -f;
scratch/ holds this review's logs (review_cpu_build.log, review_glm_draft_loop_test.log,
review_glm_draft_loop_test_out.log, review_host_loop_test.log, review_host_loop_test_out.log,
review_hip_check.log, review_cuda_configure.log, review_cuda_build.log) and the fresh CUDA build dir
(scratch/build-cuda); test modules run one at a time; no sub-agents; no Co-Authored-By / Claude-Session /
Assisted-by lines; no git add -A; nothing pushed.