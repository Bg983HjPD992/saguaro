# REVIEW-RESULT - ds4-1214-drafter-fit

VERDICT: **MERGE-WITH-NITS**

Reviewed `git diff aaf9e5805a68cb598fca0620db7a5a79ad56b708..HEAD` (2 commits: `6849aa5014` the code fix - 3 files
+42/-4; `b7c2fdb0d2` the REPORT +265) read-only against PLAN-ds4-1214-drafter-fit.md and
REPORT-ds4-1214-drafter-fit.md. No correctness bug found; the feature-OFF path is byte-identical; no new locks or
threads; no generated file touched; the tests that exist pass. Two citation nits and four INFOs below; nothing owed
in code.

## Findings

### NIT-1 - REPORT cites "SETTINGS.md:1110" / "SETTINGS.md's row"; the file is docs/SETTINGS.md

REPORT-ds4-1214-drafter-fit.md:150 and :106-107 cite `SETTINGS.md:1110` (DRAFT_COST) and "SETTINGS.md's row"
(MARKOV_Q8) without the `docs/` prefix; the lines themselves are right - the DRAFT_COST row is
docs/SETTINGS.md:1110, MARKOV_Q8 is docs/SETTINGS.md:1632/1641. Every other cite in the report carries its full
path (`src/ds4/...`, `tools/ds4/...`, `ref/...`), so this is a citation slip only; no conclusion changes.

### NIT-2 - REPORT §2's pool-loss derivation uses the 1-chat figures without noting the 4-chat row

REPORT:71 says "No drafter: ~709 in VRAM (1 chat); with the full drafter: 300 - ~409 evicted" - correct for 1 chat,
but ref/CARD-BATCHES-1215.md:440 gives 709 / 708 / 641 of 4608 without the drafter at 1/2/4 chats, and the "~15 MB
an expert" derivation (:73-74) inherits that choice. The report does label the figure "rough" and turns the exact
geometry into a manager item (§8.1, §9.2), so this is a completeness nit, not an error - at 4 chats the eviction is
341 of 641, a *larger* fraction, which only strengthens the report's conclusion.

### INFO-1 - draft_vram_keep differs from the old inline formula only in degenerate inputs, strictly for the better

The replaced expression at src/ds4/ds4_model.cu:9015 was `std::min(vram_cap(l), (int) std::floor(r / (double)
ucount(l)))`; the new `draft_vram_keep` (src/ds4/ds4_draft_placement.hpp:52-58) is value-identical for every input
the cap path can validly see (cap > 0 - draft_caps guarantees 0..n_exp at :8830-8833 and vram_cap at :8796-8798
returns min(n_exp, cap) or n_exp - unit > 0, room >= 0: both compute min(cap, floor(room/unit))). The differences
are on inputs the old code handled badly: a room that drifted a hair negative (float subtraction at :9016) made the
old `(int)std::floor` produce a *negative* n_vram - which then added a whole expert's bytes back to the room at
:9016 - and a NaN made the cast UB; the new function returns 0 for both (`!(unit > 0.0) || !(room > 0.0)` at :54,
`cap <= 0` at :53). The REPORT's "identical for the valid room/unit/cap it sees" (REPORT:200) is accurate. No
regression; a latent-bug removal on an unreachable-in-practice path.

### INFO-2 - the load-line note's condition is correct

The new " - the room's bound, not the cap" suffix (src/ds4/ds4_model.cu:9596-9598) fires when
`vram_cap(l) > l.n_slots`. That is exactly "the room, not the cap, bounded the block": n_slots is
`std::min(l.n_vram, l.n_exp)` (:9433) set after the cap path, and n_vram <= vram_cap always (the cap path :9015 and
the profile path :9036/:9047 both clamp to the cap or below); the expert-cache adjustment (:9434-9437) moves n_vram
but not n_slots, and only for n_slots < n_exp, which already implies the cap did not bind (cap = n_exp there, since
draft_caps rejects a cap under a mixed-precision block's experts, :8843-8850). The whole line is inside
`if (l.mtp && !draft_vram.empty())` (:9594), so it prints only with DS4_DRAFT_VRAM set.

### INFO-3 - the EP prefix lands on the failure path only, and dalloc always fills err there

`else err = "DS4_EP: the partner's expert pool: " + err;` (src/ds4/ds4_model.cu:18455) runs only when the
`if (P.cap == 0 || !dalloc(...))` at :18451 was entered with err non-empty - i.e. dalloc failed, and dalloc sets
err on every failure return (:3239-3244 for cudaMalloc, :3255-3258 for the zeroing). The `P.cap == 0` case keeps
"DS4_EP: no expert room on CUDA%d" as before. Success paths are untouched; the 12-15 bare
"cudaMalloc 1810 MiB ... failed" (ref/CARD-BATCHES-1215.md:442) now carries its phase.

### INFO-4 - the call-site equivalence is compile-verified, not runtime-verified (disclosed)

The unit test (tests/ds4_draft_placement_test.cpp) exercises `draft_vram_keep` directly - I re-ran it:
`g++ -std=c++20 -Wall -Wextra -O1` + run, both check lines, rc 0 - but the place_experts call-site swap needs the
engine, so its equivalence rests on the build. The REPORT's build claim is corroborated by the worktree's own logs:
scratch/build-fit.log ends "[100%] Built target maya-ds4" with 0 error lines, and scratch/build-recheck.log shows
`ds4_model.cu` recompiled and `saguaro-ds4` relinked after the fix, 0 error lines - matching REPORT §7's "the
committed tree was recompiled afterwards". The runtime equivalence is inherently a card item and is in the manager's
list (REPORT §8).

## What I verified (file:line at HEAD)

- **Diff hygiene**: exactly 4 files (src/ds4/ds4_draft_placement.hpp, src/ds4/ds4_model.cu,
  tests/ds4_draft_placement_test.cpp, REPORT-ds4-1214-drafter-fit.md); `serve/qfn_engine.py` and
  `serve/env_switches.py` not in the diff and not regenerated; no env name changed (the new strings are a log
  suffix and an error prefix only); no paths outside the repo, no secrets; no attribution trailers in either commit
  message (grep over `git log --format=%B` returns 0); working tree clean; scratch/ gitignored
  (`git check-ignore` confirms).
- **Feature OFF byte-identical**: the cap path's only change is the call swap (INFO-1 - identical for valid
  inputs); the per-block DSpark line is guarded by `!draft_vram.empty()` (ds4_model.cu:9594) so unset
  DS4_DRAFT_VRAM prints exactly the old line; the EP prefix is failure-path only (INFO-3). With the drafter off
  (`--dspark none`, the stock saguaro.py:9448 default) none of the three sites runs differently.
- **Locks/threads/stdout**: no new lock, no new thread; the one new output is a single stderr fprintf on the
  single-threaded load path (ds4_model.cu:9595-9598) beside the pre-existing ones, and an error-string prefix -
  no stdout interleaving surface.
- **The tests exercise the change**: 11 new `draft_vram_keep` checks (tests/ds4_draft_placement_test.cpp:34-50)
  cover cap-fits, room-clamps-at-31.5, huge-room, cap 0 / negative, no room, negative room, zero / NaN unit, a hair
  short of one expert, and 1e18 room -> cap with no int overflow (the `fit >= (double) cap` compare at hpp:56 happens
  in double before any cast); re-run here, rc 0. The prior `draft_gpu_indices` checks still pass.
- **The REPORT's anchors, spot-checked at their cited lines**: vram_cap ds4_model.cu:8796; draft_caps :8805-8849
  (the 0..n_exp parse :8826-8833, the mixed-precision refusal :8843-8850); the cap path :9011-9017; ucount :8944;
  n_slots :9433; the per-layer main alloc :9469-9470; draft_gpus :8731-8748 with the DRAFT_DEV-together guard
  :8737-8739; draft_devs :8750+; ep_layer's `nm == 1` :18382; ep_reserve's refusals :18395-18397 (DS4_HELPER /
  DS4_TP_GGUF_UNEVEN - and no DRAFT_GPU guard, matching REPORT §8.4's "the tree shows no guard"); MARKOV_Q8
  :4680-4693; the drafter-blocks-first placement :5056-5068 and whole-on-the-lead :5148-5151; saguaro.py:9448
  (`--dspark none` until calibration); pack_gguf.py:37 (ggml 39 = MXFP4) and :222-224 (block 5, markov rank 256,
  128 routed experts, top 3, targets 37-39); ds4_gguf.cuh kTypeMXFP4 = 39 (:35) with 17 B/32 values = 4.25 bpw;
  drafter_pack_gguf.py:11-14 ("copy as they are ... no requantisation"); ds4_main.cpp:2584 (the per-request CPU-lane
  picks line) and :5637-5642 (DRAFT_COST's window); ref/CARD-BATCHES-1215.md:436-443 (the 13.6/13.3, 9.7/9.2,
  6.1/5.5, 78/80/78 % table, the 709->300 eviction, the cudaMalloc 1810 MiB OOM, the llama-swap note);
  include/maya/platform/saguaro_env.hpp:10-12 (SAGUARO_ prefix, no bare fallback).
- **The REPORT's arithmetic, re-derived**: markov head 129280 x 256 x 2 B x 2 = 132.5 MB ("132.6" - fine); seed fc
  Q8_0 [15360,5120] = 15360 x 160 x 34 B = 83.6 MB; 6.27 GB / 409 experts = 15.7 MB ("~15 MB", labelled rough);
  5 % of 709 = 35 experts = ~0.5 GB; dense floor ~0.7 GB = ~45 experts = ~6.4 % - the §2 conclusion (no cap meets
  the 5 % bar on the lead alone; DRAFT_GPU spread + cap 16 + MARKOV_Q8 is the edge) follows from its own numbers.
- **The branch's base claims**: `saguaro/q1-ds4-dspark-1214-cal` exists, is 13 commits ahead of aaf9e5805a, and
  carries tools/card_tests/dspark1214_arms.py and tools/ds4/drafter_vram.py (`git ls-tree`), neither present in
  this worktree - matching REPORT §9.6's disclosure that §5/§8 reference cal-branch tools nothing here depends on.
- **Plan coverage**: all four plan items are answered - (1) §1 (DRAFT_VRAM counts VRAM experts per block, not
  bytes; the two OOM readings, honestly bounded); (2) §2 (the 5 % bar is at/beyond the edge; the bounded best fit);
  (3) §3 (no smaller expert quant exists - already MXFP4; the placement levers are the fit); (4) §4 (the model from
  the engine's own numbers, the break-even framing, the arm-4 bet). The "small code fix (OOM -> clear error or
  auto-clamp)" is §6's three changes; the four-arm card plan is §5.

## GPU owed to the manager (nothing run here - no GPU, no engine, no CUDA/HIP binary, no nvidia-smi)

The REPORT §8 list stands as written: (1) drafter_vram.py's exact per-expert bytes on the real dspark.json;
(2) arm 3 (`DRAFT_VRAM=32 + DRAFT_COST=1`) on an idle card - the two §1 OOM readings decided by the now-named EP
phase; (3) the four arms (§5) with the per-arm figures; (4) confirming `SAGUARO_DS4_DRAFT_GPU=0,1,2` is accepted
beside `SAGUARO_DS4_EP=1`; (5) the first real drafter run settling the cal branch's markov w1/w2 order question;
(6) the standing sm_75 build precondition. My only runs were CPU: the unit test above (rc 0) and reading the
coder's build logs.

## Process

REVIEW-RESULT.md is the only file written and committed (named path, force-added past the shared info/exclude that
names it (the shared info/exclude's line 42, per `git check-ignore -v`) - the house way, as the 42aca707cb / a02b162665 / ce95b947fa
precedents); no code edited, nothing else committed; no sub-agents; no questions asked; relative paths only; no
cd, no git stash, no git add -A; the reviewer's test binary went to scratch/review/ (gitignored); no GPU touched;
no attribution lines.