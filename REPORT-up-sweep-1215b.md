# REPORT-up-sweep-1215b.md

The daily upstream sweep (PLAN-up-sweep-1215b.md): every source in ref/UPSTREAM-SOURCES.md
read since the last sweep, ranked into what is worth porting, with the top three written up
as port briefs. Read-only run: no code changed, nothing built, no GPU of any kind touched.

Fleet the gains are judged against: mangonel (4x T4, sm_75), paul (P40, sm_61),
mortar (RX 9070 XT, gfx1201), M2 Max (Metal). Models: Qwen4-35B-A3B, DeepSeek-V4.1-Flash,
GLM, Flash-Next.

## 0. Inputs, method, deviations

**Window.** Opens at the up-sweep-1214 fetch, 2026-12-14T15:00Z. Recorded prior tips:
Strata `53f58154dc` (v0.2.31), Maya `58ad9406b0` (v1.2.16), PolyStrata `c0c115348f`,
basalt `b644b76368`. Tips at this sweep's fetch: Strata `16d6fc8dbc` (main; v0.2.32 tag
= `5b5df5c206`), Maya `f8cbd3e0ba` (v1.2.19), PolyStrata `24934ae945`
(v0.2.20-poly.16-rc.2), basalt `4d11db50d2` (v0.8.0), Avalon `8de3d527f0` (unmoved),
llama.cpp `08c00f2bec`.

**Counts.** Commits (total / in-window): Strata 350/210, Maya 101/90, PolyStrata 119/83,
basalt 127/127. New PR numbers (unmatched against the union of all prior reports' PR
numbers, 777 numbers recovered into scratch/up-sweep-1215/prev-pr-nums.txt): Strata 140,
Maya 36, PolyStrata 50, basalt 188. PRs merged in-window: Strata 6, Maya 0, PolyStrata 35,
basalt 76. New release tags: Strata v0.2.32; Maya v1.2.17/v1.2.18/v1.2.19; PolyStrata
v0.2.20-poly.15, -poly.16-rc.1, -poly.16-rc.2; basalt v0.8.0 (§4).

**Method.** `gh api` only (read-only): commit lists, PR lists and bodies (19 bodies under
scratch/up-sweep-1215/bodies/), release tags, fork lists, jordan01236's repos, Avalon's log.
Prior reports recovered with `git show` into scratch/up-sweep-1215/prev-*.md (up-sweep-1214,
up-avalon, up-sweep-1213b, up-forks-1213, up-strata-1213, up-maya-poly-1213, up-basalt-1213,
shortlist-138) so "new" means unmatched against everything previously reported. Every
our-tree status below was re-verified by reading the file at this base; file:line cites are
to this worktree.

**Deviations, disclosed.**
1. The fork pass is a bounded sample: 400/400/370/400 forks listed per parent, the 12
   most-recently-pushed compared per parent (§5.4). This is far narrower than
   up-forks-1213's method (all forks, 14-day filter, per-fork compare). A deeper pass is
   owed if the manager wants parity with that report's coverage.
2. `gh api repos/<parent>/forks?sort=pushed` is rejected ("Invalid sort"); the fork lists
   were paged whole and sorted locally.
3. `gh api repos/IK-LLM/ik_llama.cpp` and `repos/ggml-org/ik_llama.cpp` both 404; the
   correct owner is `ikawrakow/ik_llama.cpp` (found via the repository search API).
4. No tests run: the plan names no test modules and the sweep changed no code.
5. No GPU work of any kind: no engine run, no nvidia-smi load, no card touched. The card
   A/Bs the ranked items need are listed as owed in §7.

## 1. Crash / wrong-output class first

**Avalon `1de7424950`** - "CUDA/HIP: the per-expert fallback of mul_mat_id gives its
slices their sources" (PR #158). A null-deref/segfault in the per-expert fallback path of
mul_mat_id on Volta and gfx1100 with `-ub >= 64`. The only commit in the window not cited
by REPORT-up-avalon.md (Avalon is otherwise unmoved - §5.2). Fleet applicability: the
crash targets sm_70 and gfx1100; our fleet is sm_75/sm_61/gfx1201, so no card here hits
the reported shapes. Our third_party/llama.cpp is pinned at `3cf03257f`; whether that pin
carries the same defect was not checked (read-only sweep, and the pinned tree is not the
engine). Note the upstream commit carries Co-Authored-By/Claude-Session trailers - recorded
as found, not replicated. Verdict: **N/A to the fleet today; keep on the watch list** in
case a Volta or gfx1100 card enters the fleet or the pinned tree is ever re-based.

**Strata #9924** (open) - "dflash2: preserve ring-log stash across batch slot give-back
and state copies". A state-loss fix for a DFlash2 ring-log stash. **N/A**: our tree has no
`BATCH_DF2`/`slot_df2`/`stash` symbols (0 hits), and DFlash2 is refused under `--serve`
(engines/qfn/src/program/generate.cpp:7396), so the batch-slot give-back path the PR fixes
does not exist here.

**PolyStrata #695** (merged 2026-12-15) - "qwen4_qsa_tc: avoid 4x.b8 mov.b32 unpack that
crashes CUDA 12 ptxas on sm_120a". A compile-time crash on sm_120a. **N/A**: no sm_120
card in the fleet and no `qwen4_qsa_tc` file in this tree.

**ikawrakow/ik_llama.cpp #3176** (merged) - "iqk: clamp AVX2 IQ6_K scale index to the
value table"; **#3183** - "ffn: fix Prism double rotation and GLM4 LoRA precision
assertion". Both are fix-only items in ik's own CPU/Prism code. **N/A**: our engine is
CUDA/HIP; the GLM path here is our own (src/kernels/cuda/glm_fast.cu), not ik's Prism FFN.

**llama.cpp #34265** (merged) - "webgpu: fix ROPE src binding aliasing and BF16 src0
overflow in MUL_MAT_ID". WebGPU backend. **N/A**.

Nothing in the window is a crash or wrong-output fix that lands on a fleet shape.

## 2. The ranked port list

Ranking basis: gain x confidence / cost, weighted by fleet relevance (a gain measured on
sm_75/sm_61/gfx1201 counts above one measured on cards we do not run), then by whether the
shape exists in our tree at all. Cost: S = hours, M = a day-ish, L = a feature.

### 2.1 basalt #2532 - eliminate quadratic streaming overhead (MERGED 2026-12-15T18:28:31Z)

**What.** The per-token Python streaming output pipeline is fixed in three shapes:
StopMatcher (one precompiled leftmost-first alternation regex + last-character prefix
buckets, replacing the per-stop linear scan and nested prefix-hold loops), CodeTracker
(buffered `_line_parts` + `@property line`, fast path when `"\n" not in text`, replacing
the O(L^2) `self.line += part`), ToolMarkupHold/dead_markup_tail (buffered `_text_parts`
with a rolling closer tail + `@property text`, `"<"`-not-in-text fast path, `rfind`
backwards scans, replacing the O(N^2) `self.text += text` and the offset-0 forward scans).
Files on their side: serve/util/text.py, serve/output_parser.py, serve/markup.py, plus
serve/tests/test_streaming_pipeline_parity.py (9 suites, 1,894 subtests).

**Claimed gain.** CPU-only, bit-exact: 11/11 benchmark workloads produce identical
SHA-256 digests of all emitted pieces/states across all 4 ABBA runs; 128 tests / 2,933
subtests including the 1,894 new parity subtests. Microbench (quiet sequential ABBA,
median of 7): stop_matcher_4stops_10k 16.84 -> 5.74 ms (2.93x), 12stops 42.62 -> 4.98 ms
(8.56x), code_tracker_singleline_40k 89.83 -> 4.65 ms (19.3x), output_parser_singleline_40k
2.48x, markup_hold_held_8k 3.82x, dead_markup_tail 543x/1179x on the dead cases.

**Our status: MISSING - all three shapes exist in our serve/.**
- CodeTracker shape: serve/frontend.py:1929 `self.line += part` (the O(L^2) accumulate).
- ToolMarkupHold shape: serve/frontend.py:2502 `self._held_markup += self.call_start +
  body + self.call_end` (the O(N^2) held-text concatenate).
- StopMatcher shape: serve/server.py:8369 `hits = [(i, s) for s, i in ((s, held.find(s))
  for s in stops) if i >= 0]` - every stop re-`find`-scanned per token, no precompiled
  alternation, no prefix buckets.

The serving path runs this per generated token, so the gain lands on every streamed
response; long single-line outputs (the 40k-token bench shape) are where it is largest.

**Cost: M.** Python-only, no kernel, no GPU. The parity harness idea (overlapping stop
strings split at every chunk boundary, 40k-token fence/quote/backtick cases, snapshot/
restore) ports with it. One caveat for the port: their StopMatcher tie-breaking
(earliest-start, earlier-in-list) must be checked against our :8369 semantics before the
regex is dropped in (§8).

### 2.2 basalt #2682 - the lookup reads on from the position it found (MERGED 2026-12-15T18:01:18Z)

**What.** The suffix-lookup drafter keeps the index position its last proposal read from
and reads on from it while the history keeps reproducing it, instead of re-deciding the
source every round. A long quote follows one source position, so it cannot switch to a
newer occurrence of the same suffix mid-quote. Every rebuild (reset, sync, slot reuse at
admission) clears the cursor; `propose()` is idempotent (their serve calls it twice a
round: the launch-skip check, then the draft); `propose_after()` simulates the same
advance so the skip check agrees with the next proposal; `last_match()` reports the
matched suffix length as before.

**Claimed gain.** Copy-heavy task (model reprinting a file, 40,828-token prompt, 24,000
output tokens, temp 0, RTX 5090, Qwen4-35B-A3B, spec 30 / suffix-draft 16): acceptance
91% -> 100%, tokens/window 7.3 -> 8.0, decode 1347.4 -> 1524.55 t/s (+13.1%, ABBA on the
cursor commit's own base), greedy output byte-identical on all four arms
(SHA-256 prefix CBA2255DC09B1CF9). spec_tests cover it including the new cursor cases.
Explicitly NOT included: the 64-row window / kVerifySegMaxT raise (not correct yet -
the recurrence tree is 32 rows).

**Our status: MISSING - we have the exact anti-pattern.**
- engines/qfn/src/spec/suffix_drafter.cpp:77-84: `propose()` re-searches every round -
  `find_slot(key_at(cur), false)` on the current trigram, then scores all candidates.
  Nothing carries the position forward between rounds.
- Our tree does have a `cursor_` (engines/qfn/include/strata/spec/suffix_drafter.hpp:80,
  :98) but it is a different mechanism: the burst-edit relock bonus
  (SAGUARO_BURST_EDIT, default off; engines/qfn/src/program/generate.cpp:16211-16218).
  It is not a read-on cursor and does not change where `propose()` searches.
- The launch-skip check exists on our side too (suffix_drafter.hpp:37 `replaces_launch`;
  the SAGUARO_SFX_SKIP port of Basalt #2403 at generate.cpp:7240-7245), so the
  propose/propose_after agreement their PR needs has a real site here.

**Cost: M.** Engine code outside the kernels; greedy-identical is the gate (their output
was byte-identical across arms, ours must be too). The copy-heavy A/B is owed to the
manager (§7).

### 2.3 Strata #6783 - Turing (sm_75): mode 8 for every native pack (OPEN, updated 2026-12-16T01:52:57Z)

**What.** On Turing with the series switch on, `exp_mode()` takes the grouped mode 8 for
every native pack - the i-quant families (IQ2_XXS 16 / IQ2_XS 17 / IQ3_XXS 18 / IQ3_S 21)
AND Q2_0 (42). Their first revision split it per pack (mode 4 for Q2_0); measuring the
Q2_0 pack end-to-end showed the exemption does not hold, so the accessor and per-pack
branch were dropped: five lines in iq_kernels.cu, nothing else. `sm75_down_em` (the
down-projection window switch) is untouched - it still takes mode 0 for 4+ token windows
under the default, which is why their forced `=4` arm sits slightly below the default.

**Claimed gain.** Qwen3.8-Flash-Next gsq_q20 pack, 3x RTX 2080 Ti 22 GB (sm_75), 8-way
burst of 80 new tokens: mode 8 is +3.2% over the default (164.1 -> 168.9 tok/s, two runs
each) and +4.4% over env-forced mode 4; arms repeat to +/-0.2%. i-quant single-stream
numbers +2.7% to +12.3% over mode 4 (their 2026-12-09 comment). Kernels are bitwise equal
across modes on that card. Refs #2197 (the default-ON half of #2197 landed upstream in
0.2.23 as `sm75_series_from`).

**Our status: MISSING - and directly aimed at mangonel.**
- engines/qfn/src/kernels/cuda/iq_kernels.cu:6285 pins Turing to mode 4:
  `... || p100 || p40 ? 8 : turing ? 4 : kExpModeDefault`. Note our tree already gives
  P100/P40 mode 8 by default - Turing is the odd one out at 4.
- The comment above it (iq_kernels.cu:6280-6283) says the Turing-4 choice was measured on
  an RTX 2080 Ti (real Q2_0 rows of Flash-Next, bitwise equal to mode 0: 10 experts x 1
  entry 47.3 -> 41.4 us, 30 x 1 120.2 -> 100.2 us) - the same card family their PR
  measures on, so this is a direct re-measurement candidate, not a blind port. The switch
  is SAGUARO_SM75_EXP (strata::sm75_switch at :6284).
- sm75_down_em at iq_kernels.cu:6295 only acts when em0 == 4 - the same interaction their
  caveat names, so the down-em behaviour carries over as-is.
- The env knob exists here: SAGUARO_EXP_MODE (iq_kernels.cu:6252-6254), so the A/B needs
  no code at all - only a card measurement before any default flip.

**Cost: S-M.** The change itself is S (one line at :6285, pending measurement); the
mangonel A/B is the real cost. The PR is OPEN (not merged) - we would port the idea, not
the merge (§8).

### 2.4 Strata #9914 + #9921 - opt-in Q3_K / Q2_K prompt experts in native_expert_i8 (OPEN, updated 2026-12-16T02:39Z)

**What.** Q3_K (type 11) and Q2_K (type 10) gate/up or down weights currently keep a
prompt layer out of the tiled native_expert_i8 path, sending the layer to the FP16 path.
With `STRATA_EXPERT_I8_KQUANTS=1`, eligible q4_lite CUDA and HIP builds decode Q3_K (and
Q2_K) gate/up and down in native_expert_i8 at 2048x512. #9914 adds a 110-byte Q3_K
superblock decoder (2-byte-aligned reads, two signed 6-bit scales per 32 values, reusing
the Q6_K two-scale dot loops), instantiated only on tiles 2/3/4 with a clean shared-memory
fallback (on Pascal's 49,152 B limit tile 4 falls back to tile 3). #9921 is the Q2_K stage.
Default path unchanged; real-weight greedy outputs matched the parent 27/27 byte-for-byte
(unset) and 7/7 (=0).

**Claimed gain.** Dual NVIDIA TITAN Xp (sm_61), Qwen4-35B-A3B-GSQ-RCO-Q3_K: 19 of 40
trunk layers move from FP16 to true DP4A native_expert_i8 (47.50% of routed entries, 0
few-rows grouped fallbacks), fresh prefill +9.2% to +27.5% across 256-24,576 prompt
tokens, decode unchanged (~55.2 tok/s), VRAM unchanged, 24/24 needle retrieval. The sm_61
measurement is the closest published number to paul's P40 in the whole window.

**Our status: MISSING - and re-implementation, not a port.**
- engines/qfn/src/kernels/cuda/iq_kernels.cu:894-897 says it outright: "Q2_K 10 and Q3_K
  11 are in no format list - this tree has no expert or dense GEMV kernel for them ...
  adding them is new kernel work, not an extension of this family".
- No `kSplit<10>`/`kSplit<11>` exist; `native_expert_i8` has 0 hits in our tree (the
  family name itself is theirs).
- Consistency gap worth flagging regardless of the port decision:
  tools/qwen4/models.json:151 and :193 DO list `UD-Q2_K_XL` and `UD-Q3_K_XL` while no
  type-10/11 kernel exists here (§8).

**Cost: L.** New superblock decoders, tile planning, parity tests - their own PRs are
stage-1-of-2 pending maintainer scope agreement. The idea (DP4A prompt experts for the
K-quants on sub-sm_80 cards) is sound for mangonel/paul; the code is not portable.

### 2.5 ALREADY-HAVE closures verified this sweep

These moved or were touched in the window and were re-checked against the tree so they
do not resurface next sweep:

- **Strata #9169** (merged) - gfx12 (Linux RDNA4) defaults DFlash2 to cap=4 and
  draft-conf=0.10 (+15% to +65% bit-exact decode). **ALREADY-HAVE**:
  engines/qfn/src/program/generate.cpp:7365-7379 cites #9169 by number;
  engines/qfn/include/strata/core/draft_cap.hpp:12-16 carries no gfx12 case because
  cc_major is 0 on HIP (the case is handled on our side of that boundary).
- **Strata #8859** (merged) - opt-in STRATA_PCIE_FAST_LINK=1 (+36..47% IQ3_S, +18..57%
  UD-Q4_K_XL on 16 GB PCIe x16). **ALREADY-HAVE**: generate.cpp:2772/:3026/:4696 carry
  SAGUARO_PCIE_FAST_LINK, cited by number.
- **PolyStrata #740** - sm_61 build fix, `__grid_constant__` gating. **ALREADY-HAVE /
  N/A**: src/kernels/cuda/glm_fast.cu:44-51 already carries the MAYA_GRID_CONSTANT guard
  (also glmd_arch.cuh, glmd_batch.cu:284-286), and engines/qfn/ has zero
  `__grid_constant__` uses - there is nothing here for the fix to bite.
- **ikawrakow/ik_llama.cpp #3173** (merged) - "server: Qwen4 enable_thinking=false drops
  the server reasoning_effort". **ALREADY-HAVE in substance**: serve/frontend.py:137-151
  `_qwen4_kwargs` already drops the inherited level when `enable_thinking is False`.
- **Strata #8806** (merged) - dflash2 auto-selects `--draft-tap block-input` for Qwen4 /
  cfg tap packs (+113% struct decode). The tap MECHANISM is present here
  (generate.cpp:3819, :29588, :29960 - Qwen4's DFlash2 pack reads the block-input taps,
  set_taps_mix, cited by number); the auto-selection POLICY was not compared in depth
  this sweep (§8). CLI-side only regardless - DFlash2 is refused under `--serve`
  (generate.cpp:7396).

## 3. The remainder, grouped

### 3.1 Strata (140 new PR numbers, 6 merged in-window)

- **Q4S tier series** (157b2483b5, 0242cd00f6, e742df2fc8, 84a1f54d33, 765117fd61,
  fa0a651977, 6687d60569, ab9ce25fc5): the page-locked expert tier, adaptive swaps
  evicting only tier-held experts, no file read-ahead for tier-held experts, the CPU pool
  reading a tier expert's body from the page-locked tier, Q4S sizing under RAM pressure,
  installed-config migration. Their q4_lite geometry and tier manager; **re-implementation
  reference only** - our expert cache / hosted-MoE dispatch (expert_source.cpp:5537-5700)
  is a different design (up-avalon already mapped the overlap).
- **HIP wave32 series** (#9510 via 9de620de1d - HIP wave32 IQ2/IQ3 expert decode kernels,
  STRATA_HIP_WAVE32_KERNELS off; #9686 - opt-in native_mmvq_il, STRATA_HIP_MMVQ_IL=1;
  #9688 - opt-in STRATA_RDNA2_PERF=1 decode preset, +27..38% on RX 6700 XT). #9688's
  claim is RDNA2 (gfx1030) - **N/A to mortar's gfx1201 as measured**, but the wave32 IL
  idea (#9686) is worth a review pass for gfx1201 next time HIP decode is tuned.
- **#9141** (merged) - consolidated CUDA Tier-1 (0-ULP) / Tier-2 performance, VRAM
  reclamation and serving stack, absorbing #9128/#9067/#9073/#9072. #9128 (dense_i8_tc
  T=33..64) is **N/A** - no dense_i8_tc*.cu in engines/qfn/src/kernels/cuda/. The rest of
  the consolidation was not itemized this sweep; none of its headline claims target a
  fleet shape we run.
- **#9876** (open) - opt-in STRATA_HC_BF16TC=1 native BF16 Tensor Core HC read (T=1..8).
  sm_80+ only: **N/A to mangonel/paul**; a review item for mortar only if BF16 TC ever
  enters the gfx1201 HC path.
- **#9875** (open) - SWAR sign negation for IQ3_XXS and IQ3_S (#8517). Our Split<18>
  (iq_kernels.cu:1039-1047) already mixes SWAR negation
  (`(grid_pos.x ^ ml) + (ml & 0x01010101u)`) with `__vcmpne4`/`__vsub4` - **partial
  overlap, review only**, no measured claim against our shapes.
- **#9160** (merged) - qsa_prompt_attn Free-Half m16n8k32 radix folding (+20% 0-ULP
  default i8v3). sm_80+ only: **N/A to the fleet**.
- **#9902/#9907** (new, bodies fetched) - not ranked; no fleet-shape claim in the window.
- The rest of the 140: GUI/TUI/benchmarks/docs/downloads (e.g. #9728 web-chat cache,
  #8157 HF_ENDPOINT, #7975 CPU vision token limit) - **no action**.

### 3.2 basalt (188 new PR numbers, 76 merged in-window)

- **qwen4exp / deepseek41 series** (#1234 --no-prompt-split, #1616 auto prompt chunk
  cap, #2261 DFlash2 on layer splits, #2753 between-chunks prefill with a peer card,
  #2495 q6k_vhead two-stage verify, #2513 STQ peer prefill offload, #2734 vectorized
  BF16 MMVQ + 32-warp MXFP8 dispatch, #2746 peer-local activations, #2694/#2740
  DeepSeek-V4.1 native packs, #2466/#2482/#2706/#2707/#2688/#2718/#2730/#2738/#2161/
  #2412/#2415/#2489/#2719 peer/tier/VRAM-slot items, #2792/#2605 split-D NVFP4 prefill):
  basalt's own qwen4exp/deepseek41 codebases. **Re-implementation reference only** - the
  engine here is engines/qfn, not their trees; the ideas that matter (peer prefill, tier
  eviction) are already mapped in up-avalon/up-sweep-1214.
- **CPU kernel series** (#2535 IQ1 AVX2/VNNI 8-token tiles, #2536 Q8_K AVX2 quantizer,
  #2507 nvfp4_avx512 pre-packed activations, #2259 q2_avx2 NT=5..8 rows, #2159/#2175
  Arm64 NEON STQ-PAIR1/MXFP4): **N/A** - our engine is CUDA/HIP GPU; the CPU path is not
  where our decode lives.
- **Converter series** (#2256 IEEE-754 bit-rounding FP8/MXFP8, #2530 BF16->E4M3 sentinel
  LUT, #2531 bit-exact q8_0/_bf16_to_f32 speedups): conversion-time only; relevant if we
  ever re-convert, **no serving action**.
- **serve/grammar/tokenizer items**: #2528 (bulk-accept self-looping trie subtrees, one
  sorted Vocab pass) - review against our grammar path (serve/response_schema.py);
  #2529 (stream hy4/joyai/ernie55/inkling2 pre-tokenizers with O(1) LUTs) - review
  against serve/ernie55_encoding.py; #2704 (ngram direct-read cache rows on demand,
  set-local LRU) - review; #2679 (Prometheus metrics) - **ALREADY-HAVE**: our /metrics
  exists (serve/server.py:6502+ per the port-metrics review); #2519/#2764/#2786/#2726/
  #2725/#2727/#2700/#2722/#2710/#2696/#2698/#2721/#2667 and the rest - their serve
  layout, **no action**.
- **~30 community/benchmark rows** (NVFP4 runs on RTX 5080/5090/5070 Ti/PRO 6000,
  ThreadRipper, RTX 2000 Blackwell, etc.): recorded, **no action**.

### 3.3 Maya (36 new PR numbers, 0 merged in-window, 90 commits)

Maya merged nothing in the window; the 36 new PR numbers are opt-in experiments on their
codebase, sampled 15: #1022 (arm64 NEON + dot-product MXFP4 tier - N/A), #1045 (DeepSeek
RAM store slots - N/A), #1048 (MFMA wave64 MLA prompt attention for CDNA - N/A), #1087
(Engram table locking - N/A), #1140 (DS4_ROUTER_ROWS=2 one-token router GEMV - review
only if our DS4 router path is ever tuned), #1141 (MAYA_GEN_KEEP - N/A), #1142
(MAYA_LOOP_GUARD_MEMO - review), #1145 (sampler per-entry parallel - review), #1147/
#1148 (GLM-5.3-Flash side stream / pool fill - review only if the GLM path needs them),
#1157/#1158 (TP2 NVLink peer all-reduce - N/A, no NVLink pair in the fleet), #1030/
#1050/#1119 (N/A). **Nothing ranked**; the GLM path here is our own glm_fast.cu. The
Enoch2090/project-maya fork (270 ahead) is a MUSA port - **N/A** (§5.4).

### 3.4 PolyStrata (50 new PR numbers, 35 merged in-window)

PolyStrata merged heavily in the window but its direction is its own engine (Metal,
XGrammar, BasinKV, Spill):

- **#788** (merged) - dynamic Radix prefix reuse, Anthropic cache_control breakpoints,
  same_turn_tail. Our serve/ has **no prefix cache or radix** (0 grep hits) - a genuine
  gap, but a feature study, not a window port; routed to §8.
- **#787** (merged) - token-triggered Qwen XML tool-call grammar and recovery fixes. Our
  frontend.py:9-10 already parses both XML tool-call forms (GLM's and Qwen's); theirs is
  grammar-triggered - **review only**.
- **#784/#782** (merged) - XGrammar constrained decoding engine, optimistic GPU argmax,
  live SSE streaming, pin preemption. We have serve/response_schema.py (a different
  mechanism); **review only**, large surface.
- **#789** (merged) - 16GB Metal VM governance, BasinKV hot-slab/doorbell, QSA-sparse
  prefill: **N/A** (M2 Max governance is theirs; no QSA-sparse path here).
- **#735** (merged) - fused HC up projection and gate mean for prompt batches on BF16
  tensor cores (STRATA_POLY_HC_UP_FUSED=1, opt-in): sm_80+/gfx11-class hardware -
  **N/A to mangonel/paul**; a mortar review item at most.
- **#729** (merged) - keep DenseTc's prompt scratch from load so a read short of VRAM
  headroom no longer falls to the Q8_0 planes decode kernel: their DenseTc; **review
  only** (the VRAM-headroom fallback idea echoes our own expert-cache sizing).
- **#780/#779/#777/#776/#773/#772/#767/#746/#732/#720/#707/#703/#684/#680/#708/#682/
  #737** and the benchmark rows (#694/#695/#700/#701/#714/#715/#736/#739 etc.): their
  engine surface, Spill/checkpoint, SYCL, locales, community benchmarks - **no action**.

### 3.5 Cross-repo

The community/benchmark PR wave (basalt ~30 rows, poly ~15 rows, strata's bench rows)
is recorded and needs no action; it is where the published numbers in §2's "claimed
gain" column come from.

## 4. Release tags

- **Strata v0.2.32** - tag `5b5df5c206`, main tip `16d6fc8dbc` (prior v0.2.31 =
  `53f58154dc`). Carries the six in-window merges of §2.5/§3.1 (#9141 consolidation,
  #9686, #9688, #8859, #8806, #9728).
- **Maya v1.2.17, v1.2.18, v1.2.19** - tip `f8cbd3e0ba` (prior v1.2.16 = `58ad9406b0`).
  No merges in-window; tags track their commit stream (§3.3).
- **PolyStrata v0.2.20-poly.15, v0.2.20-poly.16-rc.1, v0.2.20-poly.16-rc.2** - tip
  `24934ae945` (prior tip `c0c115348f`, untagged in the last sweep's record). The rc.2
  carries the 35 in-window merges (§3.4).
- **basalt v0.8.0** - tip `4d11db50d2` (prior `b644b76368`). Carries #2532 and #2682
  (§2.1/§2.2) plus the 74 other in-window merges.

Nothing in the tags is a release we pin or vendor; recorded for the sweep log.

## 5. jordan01236, Avalon, llama.cpp, ik_llama.cpp, forks

### 5.1 jordan01236 - NO new repo

The plan's standing instruction is to watch for a NEW repo from jordan01236. Checked
this sweep: the account holds only 3 repos (scratch/up-sweep-1215/jordan-repos.txt).
strata-qwen4 was created 2026-12-06 and has not been pushed since (pushed 2026-12-06);
the other two are unrelated. **Nothing to watch; no change from last sweep.**

### 5.2 Avalon (freriadoc/Avalon) - unmoved

Tip `8de3d527f0`, pushed 2026-12-14T18:10:56Z - before the up-avalon study
(REPORT-up-avalon.md, committed b55c0757de). The window's only uncited commit is
`1de7424950` (#158, the mul_mat_id fallback null-deref - §1, N/A to the fleet). **No new
Avalon work owed**; the study's five reusable items and eight GPU debts stand as written.

### 5.3 llama.cpp and ikawrakow/ik_llama.cpp - fix/reference only

We do not run upstream llama.cpp (third_party/llama.cpp is pinned at `3cf03257f` for the
ggml headers); the engine is ours. Window: llama.cpp 69 commits (tip `08c00f2bec`),
ik_llama.cpp 9 commits. Notable, none ported:

- llama.cpp **#34805** - cuda: keep MUL_MAT_ID tiles contiguous per expert (MoE decode
  locality; echoes the mul_mat_id family of §1).
- llama.cpp **#33473** - use the large prefill scratch space as the MOE cache during
  decode. The same idea Avalon's moe-cache carries; up-avalon already mapped it against
  our expert cache - **no new action**.
- llama.cpp **#34769** (widen MoE MMQ tiles on Blackwell), **#33137** (faster BF16
  RMS_NORM for 2049-4096 rows), **#33664** (quantized/asymmetric KV in tiled flash
  attention), **#34669** (rpc: erase cached graphs on buffer free) - reference.
- ik_llama.cpp **#3173** - ALREADY-HAVE in substance (§2.5). **#3176/#3183** - fix-only
  (§1). **#3180** - gguf-py adds Q2_0/MXFP4_R8/Q2_0_R8 types: relevant context for the
  Q2_0 pack work behind Strata #6783 (§2.3) and the Q2_K gap (§2.4), not a port.
  **#3159/#3167/#3165/#3169** - CPU/bench items, N/A.

### 5.4 Forks - bounded sample (deviation 1 of §0)

Forks listed per parent: Strata 400, Maya 400, PolyStrata 370, basalt 400. The 12
most-recently-pushed per parent were compared (scratch/up-sweep-1215/fork-ahead.txt).
Forks ahead of their parent, with a verdict each:

- Enoch2090/project-maya 270 - MUSA port. **N/A** (Moore Threads hardware).
- YWtheGod/Strata 49 - a merge of main, nothing of their own. **No action**.
- codedad1983/project-maya 39, 4osme/project-maya-xestream 31, ZhymabekRoman/project-maya
  23 - Maya-side experiments on their codebases; none reviewed deep enough to rank
  (bounded sample). **No action this sweep**.
- DeusesPR/basalt 18 - docs. **No action**.
- AA-anon/project-maya 9, AA-anon/basalt 6 - small; **no action**.
- praetorian667/PolyStrata 7, AkshatRajVerma/PolyStrata 4, Mikifrfr/project-maya 4,
  twally3/Strata 3, antonocik/Strata 2 - small; **no action**.
- **jdxin0/Strata 7** - the `sm75-prefill-tuning` branch, up-forks-1213 §1.1 item S6,
  now rebased onto `16d6fc8dbc`: commits a357f54b, 80eaa33c, 76bd9a1a, 3fa0a328,
  0e6805bc, 66cf5426, 2db1492d. q4_lite-class prefill tuning; **re-implementation
  reference for mangonel**, no new finding beyond the prior report. It composes with §2.3
  (both are sm_75 expert/prefill tuning on the same card family).

Coverage limit: 12 per parent is far narrower than up-forks-1213's all-forks method;
disclosed as deviation 1. A full fork pass is owed only if the manager asks for parity
with that report.

## 6. Top-3 port briefs

### BRIEF 1 - basalt #2532: the three quadratic streaming shapes in our serve/

**Attach as ref/**: basalt's serve/util/text.py (StopMatcher), serve/output_parser.py
(CodeTracker), serve/markup.py (ToolMarkupHold/dead_markup_tail), and
serve/tests/test_streaming_pipeline_parity.py (the 9-suite / 1,894-subtest parity
harness). Credit line per the house rule; confirm basalt's license terms before the
attach (not checked this sweep).

**Our sites** (all re-verified at this base):
- serve/server.py:8369 - the per-token stop scan: `hits = [(i, s) for s, i in
  ((s, held.find(s)) for s in stops) if i >= 0]`. Replace with the precompiled
  leftmost-first alternation + last-character prefix buckets, AFTER checking tie-breaking
  semantics (§8).
- serve/frontend.py:1929 - `self.line += part`. Replace with buffered parts + a
  `@property line` that joins on read, plus the `"\n" not in text` fast path and the
  guarded quote/backtick scans.
- serve/frontend.py:2502 - `self._held_markup += ...`. Replace with the buffered held
  text + rolling closer tail + `@property text`, and the `"<"`-not-in-text fast path.

**Gate**: bit-exact streaming - identical emitted pieces, stop positions and parsed
events. Their evidence bar (SHA-256 identical across ABBA arms; overlapping stops split
at every chunk boundary; 40k-token single-line/multiline fences/quotes/backticks;
snapshot/restore) is the bar to copy into our parity test. No GPU needed; the microbench
is CPU-only.

**Cost M.** Expected gain: the serving path's per-token parser overhead collapses on
long outputs (their 2.93x-19.3x on the stop/tracker shapes, 543x-1179x on the dead-markup
cases); on short outputs the fast paths make it neutral-to-better.

### BRIEF 2 - basalt #2682: the read-on cursor in our suffix drafter

**Attach as ref/**: basalt's suffix-lookup drafter source and its spec_tests cursor cases
(reads-on-from-source, idempotent propose, divergent token clears the cursor, last_match
is the matched suffix, periodic quote, stale cursor does not survive admission).

**Our sites**:
- engines/qfn/src/spec/suffix_drafter.cpp:77-84 - `propose()` re-searches every round
  (`find_slot(key_at(cur), false)` on the current trigram). Add the cursor: keep the
  position the last proposal read from, read on while the history reproduces it.
- engines/qfn/include/strata/spec/suffix_drafter.hpp:80/:98 - our existing `cursor_` is
  the burst-edit relock bonus (SAGUARO_BURST_EDIT, default off; generate.cpp:16211-16218),
  a different mechanism. The new cursor must not collide with it; clear it on every
  history rebuild (reset, sync, slot reuse at admission) exactly as theirs does.
- The launch-skip agreement: suffix_drafter.hpp:37 `replaces_launch` and the
  SAGUARO_SFX_SKIP path (generate.cpp:7240-7245) play the role their `propose_after()`
  plays - the skip check must simulate the same advance or the two disagree.
- `propose()` must stay idempotent if our serve calls it twice a round (theirs does;
  check ours at the generate.cpp construction site :16208 and the call sites).

**Gate**: greedy-identical output (their four ABBA arms were byte-identical,
CBA2255DC09B1CF9); acceptance and t/s measured on a copy-heavy task before any default
change. Expected gain if it reproduces: +13.1% decode on copy-heavy, acceptance
91% -> 100% - large on reprint/edit workloads, neutral elsewhere.

**Cost M.** Engine code outside the kernels. The copy-heavy A/B is owed to the manager
(§7). Do NOT bring their 64-row window raise - they explicitly excluded it as not
correct yet.

### BRIEF 3 - Strata #6783: Turing mode 8 on mangonel

**Attach as ref/**: the PR body and its #2197 thread references (the series switch
`sm75_series_from` landed upstream in 0.2.23; the per-pack split was measured down and
dropped).

**Our site**: engines/qfn/src/kernels/cuda/iq_kernels.cu:6285 -
`turing ? 4 : kExpModeDefault`, with the comment at :6280-6284 recording that the
Turing-4 default was measured on an RTX 2080 Ti (real Q2_0 rows of Flash-Next, bitwise
equal to mode 0: 10 experts x 1 entry 47.3 -> 41.4 us, 30 x 1 120.2 -> 100.2 us), under
the SAGUARO_SM75_EXP switch (strata::sm75_switch at :6284). The sm75_down_em interaction
(iq_kernels.cu:6295-6296, returns early unless em0 == 4 and SAGUARO_EXP_MODE is unset)
matches their caveat and carries over.

**Step 0 is measurement, not code**: SAGUARO_EXP_MODE exists (iq_kernels.cu:6252-6254),
so the A/B is `default` vs `SAGUARO_EXP_MODE=8` on mangonel's 4x T4 with the Qwen4 pack,
burst protocol (their 8-way burst of 80 new tokens, arms repeating to +/-0.2%, and their
PLE-direct-read cold-cache trap watched - a cold cache faked a 4x difference on their
rig). Only if mode 8 wins on T4 (a different sm_75 part from the 2080 Ti) does the one
line at :6285 change.

**Gate**: bitwise equality across modes is claimed on their card; our gate is the
task-level A/B (their 24-case aider-polyglot shape is a reasonable template) plus the
greedy-identical check. The PR is OPEN - port the idea after our own measurement, do not
wait for their merge, and do not cite their +3.2% as ours until mangonel says so.

**Cost S-M** (one line + the card A/B). Expected gain if it reproduces: +3-4% decode on
mangonel's expert path, the oldest cards in the fleet.

## 7. Tests run; GPU work owed to the manager

**Tests run: none.** The plan names no test modules and the sweep changed no code -
there is nothing to run and nothing built.

**GPU work owed to the manager (none run here, per the run's constraints):**
1. mangonel (4x T4): the §2.3/BRIEF 3 expert-mode A/B - default vs SAGUARO_EXP_MODE=8,
   Qwen4 pack, burst protocol, task-level A/B before any default flip at iq_kernels.cu:6285.
2. A copy-heavy decode A/B for the §2.2/BRIEF 2 cursor port (acceptance + t/s +
   greedy-identical), on whichever card runs the spec path.
3. If §2.4 (#9914/#9921 re-implementation) is ever scheduled: a sub-sm_80 prefill A/B
   (TITAN Xp-class numbers are their claim; ours would be T4 or P40).
4. BRIEF 1 needs no GPU - its parity harness and microbench are CPU-only.

## 8. Open questions

1. **The models.json gap**: tools/qwen4/models.json:151/:193 list `UD-Q2_K_XL` and
   `UD-Q3_K_XL` while iq_kernels.cu:894-897 says no type-10/11 expert or dense GEMV
   kernel exists. What does the engine do today if a user picks those quants (refuse at
   load, fall to a slow path, misbehave)? Flagged, not investigated (read-only sweep).
2. **Strata #6783 timing**: the PR is open and its Q2_0 measurement is on 2080 Ti +
   Flash-Next gsq_q20. Do we run the mangonel A/B now (SAGUARO_EXP_MODE needs no code)
   and hold the :6285 flip until their merge, or adopt on our own measurement?
3. **StopMatcher tie-breaking**: basalt #2532's precompiled alternation reproduces
   earliest-start/earlier-in-list tie-breaking; our serve/server.py:8369 semantics were
   not compared line-by-line this sweep. The BRIEF 1 port must check this first.
4. **Strata #8806 auto-tap policy**: the block-input tap mechanism is ours
   (generate.cpp:29588/:29960); whether their auto-selection policy differs from ours
   was not compared. CLI-side only (DFlash2 refused under --serve), so low priority.
5. **Fork coverage depth**: 12 forks per parent vs up-forks-1213's all-forks method -
   is a full fork pass owed, or is the bounded sample accepted for daily sweeps?
6. **PolyStrata #788 prefix reuse**: our serve/ has no radix/prefix cache at all. A
   feature study (not a window port) - route to the manager as a candidate plan.
7. **Avalon #158 vs our pinned llama.cpp**: does third_party/llama.cpp at `3cf03257f`
   carry the mul_mat_id fallback null-deref? Fleet does not hit Volta/gfx1100, so this
   is watch-list only unless the pin is re-based.

## 9. Files / commit; process footer

The only file written and committed is this report, force-added past the shared
info/exclude that names REPORT-up-sweep-1215b.md (the house way, per 186dcafef3 and
b55c0757de). scratch/up-sweep-1215/ (gitignored, .gitignore:22) holds the sweep data:
commit lists, PR TSVs and bodies (19), window/new/merged/fork sets, the recovered prior
reports (prev-*.md) and prev-pr-nums.txt (777 numbers). PLAN-up-sweep-1215b.md and ref/
stay untracked.

No GPU of any kind, no engine run, no nvidia-smi load; no code changed, nothing built;
no tests run (the plan names none); relative paths only, no cd, no git stash, no
`git add -A`, named-path commit; no sub-agents; no questions asked; serve/qfn_engine.py
untouched (moot - no code); no attribution lines.