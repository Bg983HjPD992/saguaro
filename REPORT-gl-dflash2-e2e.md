# REPORT-gl-dflash2-e2e - Glimmer decode with its DFlash-2 drafter driven end to end

PLAN-gl-dflash2-e2e.md (base saguaro/q1-int-14u 712723e10 = v1.4.0-beta.16), carried out in four commits
plus this report. CPU + build only; no card touched (the card run below is the manager's). The loop was
already in the tree and is family-agnostic - what this lane added is the decision made explicit, the
acceptance per position on the engine's done line, the plan's upstream citations at the seam, and the
family's first end-to-end loop test. The acceptance figure itself is the card run's: the tiny synthetic
drafter's random weights do not agree with the tiny trunk (0 / 15 at both alignments - no off-by-one;
the probes are in scratch/), so the CPU test bars the wiring, not the rate.

## The plan, clause by clause

**"Drive the loop through the existing sm::DraftKind spec machinery (decide vs a Glimmer-local loop and
say why)."** The decision is the shared seat, and the reasons are now in the tree at the seam
(models/glimmer/glm_model.cpp's GlimmerDrafter comment, commit 1289ffcd9): the loop exists (HostLoop's
decode_all is the one step over every decoding row), is family-agnostic and is tested (host_loop_test's
toy-family greedy case), NemoChonk's MTP head takes the same seat (NcDrafter), and the family-specific
half - the trunk's taps into the drafter's ring inside the call that computed them - is exactly where
the seat puts it, so propose() reads only the conversation's drafter_kv part and no loop state lives in
the family. A Glimmer-local loop would fork that logic and drift from it.

**"Clean up the stale register.cpp:1-3 comment."** Done (same commit): "no engine path calls the
registry yet" is gone - the model host routes muse-glimmer here (host_main.cpp's kArchFamily) and the
placement is GL1.2's.

**"Draft block 16 (anchor + 15 masks) with target-feature taps as upstream injects them (... port, cite
file:line)."** The port exists and was verified clause by clause, and the citations are now at the seam
(commit f62fff45a):
- the block: llama.cpp's draft-dflash / draft-dflash2 types (common/speculative.cpp:78,80 - MIT) lay it
  as [dp.id_last, mask x n_draft] at positions n..n + n_draft (:1352-1356) with dp.id_last the target's
  freshest sample - the corrected token after verify, or the first after prefill (:809-812) - matching
  EAGLE3's (token[P+1], g_embd[P]) convention. propose() here places r.anchor at pos 0 through
  d->block(nullptr, 0, r.row.pos, r.anchor, fn), max_drafts() = block - 1 = 15 (glm_model.cpp).
- the taps: llama.cpp's muse-glimmer.cpp:81 registers t_layer_inp[il] = inpL - the residual stream
  ENTERING the tap layer, before its norm (src/models/muse-glimmer.cpp - MIT) - and speculative.cpp:605
  marks the target's tap layers with llama_set_embeddings_layer_inp; :1011,1153 are the device-buffer
  variant (inject the target's features from the target's device buffer instead of host copies,
  LLAMA_DFLASH_DEV). The walk's tap copy (glm_model.cpp's walk, the d2d of the entering residual into
  the drafter member's B_TAPS) is that injection onto our own scratch, fed to the drafter's ring by
  feed_drafter's df2->context(); the library's kernels are dflash2.cpp's (src/models/dflash2.cpp - MIT).
- the same features ride the spec elsewhere: vLLM's dflash2 speculator hands the target's hidden_states
  to the candidate generator and the selector (vllm/v1/worker/gpu/spec_decode/dflash2/speculator.py:266-281
  - Apache-2.0); SGLang's dflash op strides them per tap
  (sglang/python/sglang/kernels/ops/speculative/dflash.py:640-677 - Apache-2.0); ExLlamaV3 taps the
  layer output on its export basis - hidden_states[id + 1] = output of layer id, tap_shift 0, "raw taps
  accept 3.00 tok/round" (exllamav3/architecture/dflash2.py:25-26,42-43 + muse_glimmer_assistant.py:14-17
  - MIT); mistral.rs's dflash module states the no-rollback rule this lane relies on
  (mistralrs-core/src/speculative/dflash/mod.rs:5-7 - MIT).
- our basis is llama.cpp's, and the two agree by construction: the family's golden is generated through
  the same API (tools/glimmer/llama_ref.cpp:227-228,262 registers the target's t_layer_inp taps), and
  glimmer_model_test's section G pins propose() against tiny-dflash.llama.gld through the Model's own
  taps (114 checks, 0 failed).

**"The DFlash-2 per-position candidate selector (greedy-lossless)."** In the library (kernels/
dflash2_cpu.cpp's df2_select, the same body as the CUDA / HIP single source - kernels/dflash2_body.inc):
per-position greedy argmax over the top-k candidates, ties to the lower candidate. Greedy-lossless by
construction: the selector only proposes, and the target's own verify (the sampler's point-mass verify,
greedy exact) decides - a rejected candidate changes no token. ExLlamaV3 states the same
(exllamav3/architecture/dflash2.py's note that the greedy selector is trivially lossless at every
temperature). Tested by glimmer_dflash2_test and the fixture tests on the CPU backend.

**"Verify all drafted rows in one target step (the rows on Glimmer's TP2x2 layout if gl-speed-tp is
merged - merge saguaro/q1-gl-speed-tp + saguaro/q1-gl-speed-mmvq first)."** Both lanes merged first
(2a39def30, 4d864b499; the one conflict - REVIEW-RESULT.md's add/add - resolved by keeping both reviews
verbatim). HostLoop::decode_all is the one step over every decoding row: propose through the seat, one
target step (rows x width), the sampler's verify, append only accepted. The verify step is
layout-agnostic - the walk runs the placement's members over the step's slots - and the TP2 x 2 rows
are booked by glm_layout_test: its proposals equal the one card's, two rows x width 2 included
(150 checks, 0 failed; TP2 x 2's logits = TP4's within the family's 1e-5 bar at 3.09e-07, the merged
lane's own booking).

**"Append only accepted positions (no rollback needed for a dense SWA model - mistral.rs's note)."**
HostLoop appends cells[0..a] and emits out[0..a] (a = the leading accepted prefix). The ring's rule
makes a rejected tail safe without rollback: the block's own keys stay out of the ring, and a block
reads ring positions strictly below its start - df2_attention's j < s (kernels/dflash2_cpu.cpp) - so a
rejected cell's taps are never read before the next feed overwrites them (the comment at GlimmerDrafter
names this; mistral.rs's dflash/mod.rs:5-7 states the rule).

**"Log acceptance per position (llama.cpp's n_acc_tokens_per_pos instrumentation,
speculative.cpp:195) in the engine's done: line."** Done (commit a440229a5), QFN's bdone_say precedent
(one line where the slot's BDONE goes out, the BDONE wire frame itself unchanged - the server reads it
positionally, so nothing on the wire schema moved):
- HostLoop keeps per row acc_pos[i] (the rounds that accepted at least i + 1 drafts) and rounds (the
  rounds a draft was offered - n_call_accept's role), aggregated engine-wide on LoopStats
  (drafts_acc_per_pos / draft_rounds).
- the per-request done line (host_loop.cpp's done_line, on finish and fail):
  `[host] slot N done (<why>): P tokens, drafts accepted A of O, acc/pos (r0, r1, ...), mean acc len M`,
  where position i's rate is acc_pos[i] / rounds and the mean accepted length is 1 + accepted / rounds
  (no drafts offered: no drafting figures - the line degrades to the plain token count).
- the engine's ended line (host_main.cpp) carries the same figure engine-wide: `, acc/pos (...)`.
- host_loop_test green with the line (the toy family's drafting case: acc/pos per position, mean acc
  len 2.667; the done line is additive stderr, and no Python test parses the engine's stderr shape).

**"Greedy: drafted text == undrafted text (the test)."** Done - models/glimmer/tests/glm_draft_loop_test.cpp
(commit f289fefc5), the family's first end-to-end loop test (the plan's "a tiny synthetic Glimmer +
drafter where the family has one"):
- A. greedy drafted == undrafted on the fixed set: the fixture golden's 40 tokens + three synthetic
  lengths (23 / 40 / 9); A2. the same chunked (chunk 7) - the taps' ring path exercised in pieces;
- B. the loop drafts (drafts offered) and the acceptance per position is booked: the counts sum to the
  accepted, monotone, bounded by the rounds; the row's done event carries the totals;
- C. two rows in one step, each text equal to its alone run's;
- D. the second turn - the ring survives the conversation's reuse;
- E. the accept path forced by a test fake over the real loop (the toy family's ToyDrafter's pattern):
  the perfect chain drafts the trunk's own greedy continuation with one deliberate error per round (the
  draft at pos % 7), so the rounds mix accepted and rejected positions - 22 of 70 accepted, 7 steps
  against the plain 29, the equality still holds.
99 checks, 0 failed, no compiler warnings. Cases A / A2 / C / D print the tiny drafter's own acceptance
(0 / 315) without barring it: its random weights do not agree with the tiny trunk (the scratch probes'
0 / 15 at both alignments - no off-by-one in the wiring; the width-1 picks are bit-identical to the
width-16 verify step's cell argmax, 15 / 15). The acceptance figure is the card run's.

**"CPU build + unit tests; the card run is owed - say what it must show."** CPU build green, unit tests
green (below). The card run is owed and listed below.

## What changed

- runtime/sched/include/saguaro/sched/host_loop.hpp - LoopStats: drafts_acc_per_pos (engine-wide
  per-position accepted counts) + draft_rounds; Row: acc_pos (per-position) + rounds.
- runtime/sched/src/host_loop.cpp - after verify, per-position credit (a round accepting a drafts
  credits position i < a); the file-local done_line helper; emission in finish / fail when a draft was
  offered; the ended figure is the loop's stats, so no new state outside the loop.
- app/model_host/host_main.cpp - the ended line appends the engine-wide acc/pos figure.
- models/glimmer/glm_model.cpp - the GlimmerDrafter decision comment (why the shared seat) + the plan's
  upstream citations at the block / tap seam; no code change (the port was already in the tree).
- models/glimmer/register.cpp - the stale "no engine path calls the registry yet" comment, gone.
- models/glimmer/tests/glm_draft_loop_test.cpp + root CMakeLists.txt - the new test (CPU-only block,
  next to host_loop_test's registration; links saguaro_host glimmer_model glimmer_ref maya_warnings,
  LABELS glimmer, FIXTURES_REQUIRED glimmer_fixtures).
- no wire schema change (the BDONE frame is unchanged; the acceptance rides the engine's stderr, as
  QFN's bdone_say does), no serve/qfn_engine.py edit, no GPU source edit.

## Tests run (CPU only, one at a time; all green)

- glm_draft_loop_test (new): 99 checks, 0 failed (the numbers above).
- host_loop_test: OK (the toy family's drafting case carries the new done line).
- glimmer_model_test: 114 checks, 0 failed (the family's Model + the drafter's golden through the
  Model's own taps - section G).
- glimmer_layout_test: 150 checks, 0 failed (the merged gl-speed-tp lane's booking; TP2 x 2 vs TP4).
- glm_tp_comm_test: 537 checks, 0 failed (the merged gl-speed-tp lane's comm booking).
- glm_mmvq_route_test: 526 checks, 0 failed (the merged gl-speed-mmvq lane's decision test).
- glimmer_kv_tier_test: 174 checks, 0 failed (GL1.3's host tier, TP2 x 2 on four fake cards).
- glimmer_place_test: 48 checks, 0 failed (the placement, the merged lanes' shared ground).
- glimmer_dflash2_test: 267 checks, 0 failed; glimmer_dflash2_fixture_test: 65 checks, 0 failed (the
  selector + block/select library and the golden through it - the clause's own coverage).
- the fixtures: tools/glimmer/goldens.py check --out scratch/build/glimmer-fixtures - rc 0 (tiny
  Glimmer + drafter packs, the two goldens, the manifest).
- HIP syntax check (the brief's exact command, gfx1201): clean after the merges and after every change
  of this lane - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of
  14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201"
  (scratch/hip_check_merge_baseline.log, scratch/hip_check_after_changes.log,
  scratch/hip_check_final.log). No CUDA device here, compile-only.

## The card run is owed - what it must show

The plan's figure (tok/s solo + 2 chats drafting on/off, accepted tok/round by position, greedy
equality on the fixed set) is the manager's g4_drafting row (tools/glimmer/card_rows.py, on
mangonel / mortar / paul), and this lane's telemetry is what feeds it:

1. greedy draft-on = draft-off where the window is exact (GL0.7's parity pattern, DRAFT-1) - the fixed
   set's text, per host; the CPU test bars the wiring, the card bars the trained drafter's agreement.
2. tok/s solo + 2 chats, drafting on vs off, per host - the speed claim (research N3: ~3 tok/round is
   the biggest decode lever; ExLlamaV3's published figure for the trained 30B drafter is 3.00 accepted
   tok/round - muse_glimmer_assistant.py:16-17; the card row's own estimate is ~3-5 accepted at
   temperature 0, fewer at the recommended 1.0).
3. accepted tok/round by position - from the engine's own done line (`acc/pos (...)`, per request) and
   the ended line (engine-wide), the two figures this lane added (OBS-3's draft telemetry seam).
4. the width per host from the spec controller's cost model (ARCH 8; the Mac and the P40 are
   compute-bound at width 16 - the card row's note); GR12: the controller turns drafting off where it
   loses.
5. the GPU build's own tests on the manager's cards: the glimmer-device label (glm_mmvq_device_test -
   the merged mmvq lane's device test, SKIP 77 without a card) and the dflash2 device path
   (kernels/dflash2.cu - nvcc sm_75+ / hipcc wave32 - compiles clean here; its on-card agreement with
   the CPU body is the card run's). The new glm_draft_loop_test is CPU-only by construction (the tiny
   synthetic family runs on the host seat); it needs no card registration.

## Open questions

1. The trained drafter's acceptance on our weights is unmeasured here - the tiny synthetic drafter is
   random-weighted and agrees with nothing (by design); the card run's figure (item 3 above) is the
   first real one.
2. The served default (the drafter on vs off per config, the width per host) is the manager's call -
   this lane changes no default; the engine drafts when the config's --draft > 0 and the pack carries
   the drafter (serve/model_host.py flows "draft" -> --draft).
3. The spec controller's cost model (ARCH 8) is not in this tree - the width choice it owns is the
   card run's seam, not this lane's.
4. ExLlamaV3's tap basis (layer output, tap_shift 0) differs from llama.cpp's (layer input) by one
   layer - our basis is llama.cpp's (the golden's), noted at the seam; if a future pack is exported on
   ExLlamaV3's basis, the tap index shifts by one layer (the conversion owns it, as it owns the
   weight+1 folding at muse-glimmer.cpp's norm).