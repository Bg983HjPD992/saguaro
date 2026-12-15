# REPORT-up-avalon.md - what can we reuse from freriadoc/Avalon? (STUDY; ranked list; no engine code)

PLAN-up-avalon.md carried out on int-1310d (aaf9e5805a, 1.3.10-beta.2), branch saguaro/q1-up-avalon.
Source studied: `ref/avalon/` (the shallow copy, MIT, last 300 commits per `ref/avalon-log.txt`) and our tree
with QFN checked first (`engines/qfn`), then `src/ds4`, `src/core`, `src/hy4`, `saguaro.py`, `serve/`, `docs/`,
`CHANGELOG.md` and the queued branches (`saguaro/q1-qwen4-hc-fuse`, `saguaro/q1-plan-qwen4-ep`,
`saguaro/q1-qwen4-ep-build`, `saguaro/q1-rdna-mall-residency`, `saguaro/q1-ds4-1214-drafter-fit`).
No GPU, no engine run, no nvidia-smi, no network; every claim below cites a file:line in this tree, in a
named branch, or in `ref/avalon/`. Hardware the gains are judged on: 4x T4 sm_75 (mangonel), P40 sm_61 (Paul),
RX 9070 XT gfx1201 (mortar), Mac Metal; the plan's T4 profile (experts ~25-30 %, hyper-connections ~24 % of a
stage, from the per-arch kernel tables work) is used as given.

## 0. The short answer

Avalon and Saguaro converged on the same design space - both stand on Strata and buun-llama-cpp (Avalon's own
credits, `ref/avalon/README.md:444-459`; ours, `README.md:90-115`) - and almost every macro idea in Avalon's
300 commits is already in our tree, several in more elaborate form (the tables in §2-§3 carry the citations):
the VRAM expert cache with a ranked profile, the RAM tier of hot experts, the hosted-MoE CPU/GPU split with a
cost-aware dispatcher, the prefill expert prefetch, the KV-cache tail lent to the expert cache (our `--kv-grow`),
tail skip (Avalon's own comment calls it "Strata's STRATA_ROUTE_TAIL_SKIP, the same rule",
`ref/avalon/ggml/src/ggml-cuda/moe-cache.cu:10818`), the fused hyper-connection decode read, QSA sparse
attention compiled for Qwen4's shape, the chunked GDN prompt recurrence on tensor cores (ours has a dedicated
sm_75 variant Avalon lacks), backend sampling, MTP prefill elision, cost-aware draft length (our
`SAGUARO_SPEC_COST`), pipeline/layer-split multi-GPU (ours adds EP design work in flight).

What is genuinely reusable, ranked by gain x confidence / cost, is short:

1. **`SAGUARO_HC_Q8`'s default for Flash-Next on CUDA** - the mechanism is in-tree and measured (+2.5-4 %
   decode on an R9700, +9.5 % on Strix Halo, `engines/qfn/src/core/native_dense.cpp:58-105`); it is off on
   T4/P40 and hyper-connections are ~24 % of a T4 stage. A card A/B and a default flip, no new code. BRIEF 1.
2. **The DFlash2 drafter's GEMM+epilogue fusion** (Avalon 4961baf) - bitwise, ports near-verbatim onto our
   `dflash2.cu`, and the "last block runs the epilogue" counter it needs is already our own DS4 pattern. BRIEF 2.
3. **The kernel-memory sysctl tune + never-swap scope** (Avalon 13b0ad7) - two lines of setup that remove
   0.5-2.5 s GPU stalls on registered/pinned expert memory; we have the memlock half, not the compaction half. BRIEF 3.
4. **The summed MoE down / FP16 down rows** (Avalon b7d8f5a, e09e775, 3370955, f0ba896) - prefill VRAM relief
   on 16 GB cards and +1-3 % prefill on theirs; answer-changing, so behind a quality gate. BRIEF 4.
5. **The prompt-side hyper-connection fusions for sub-sm_80 CUDA** (Avalon 367cf8b, e681cfd, 3d5aa1f, b6a13cc,
   36f8855) - our `SAGUARO_HC_UPMIX` is sm_80+/gfx11 only (`engines/qfn/src/prefill/prefill.cpp:498-500`), so
   the T4's prompt up+mix runs as two launches; +1.5-3 % prefill on theirs. BRIEF 5.

Everything else is HAVE (cited in §2), COVERED by a queued branch (§3), or N/A for our fleet (§4).

## 1. Method

- Read `ref/avalon/README.md`, `AGENTS.md` (theirs - a llama.cpp fork's contributor rules, not binding here),
  `docs/speculative.md`, `docs/multi-gpu.md`, `benches/` (dgx-spark, mac-m2-ultra, nemotron - result dumps),
  then all 300 lines of `ref/avalon-log.txt` and the source behind the commits that matter
  (`ggml/src/ggml-cuda/`: qwen4-hc.cu, moe-cache.cu, moe-weighted-reduction.cu, moe-f16.cu, dflash2-kernels.cu,
  qsa-*.cu, gdn-wmma.cu, topk-moe.cu, argmax.cu, mmq.cuh; `ggml/src/ggml.c`, `src/llama-graph.cpp`,
  `src/llama-context.cpp`, `src/llama-kv-cache.cpp`, `src/models/qwen4exp.cpp`, `common/speculative.cpp`,
  `data/draft-vocab/`).
- For each idea, checked our tree QFN-first: `engines/qfn/src/{core,kernels/prefill,program}`,
  `engines/qfn/include/strata/`, then the Maya engines for the shared patterns (`src/ds4/ds4_ep.hpp`,
  `src/ds4/ds4_kernels.cu`, `src/core/glm_*.cu`, `src/hy4/`), the setup (`saguaro.py`, `docs/SETTINGS.md`),
  and the register (`docs/DIVERGENCE.md`, `CHANGELOG.md`, `docs/BENCHMARKS.md`, `docs/SPEEDS.md`).
- Cross-checked the queued/running work named by the plan (§3) so nothing is duplicated; the per-arch kernel
  tables work (`ref/DESIGN-per-arch-kernels.md`, cited by `DESIGN-qwen4-ep.md:10` on
  `saguaro/q1-plan-qwen4-ep`) lives in another worktree and is not readable from here - its scope is taken
  from those citations plus this tree's `docs/MMVQ_IL_TABLE.md` and `docs/AMD_EXPERT_KERNELS.md`.
- No code was written (the plan: "STUDY, ranked list; no engine code"). The only file this run commits is
  this report.

## 2. The ranked table - what is reusable (gain x confidence / cost)

Gain is on OUR hardware, estimated from Avalon's measured figures adjusted for the card class (T4 320 GB/s,
70 W-capped; P40 360 GB/s; gfx1201 640 GB/s; Metal = unified memory). "Exact" = same tokens / bit-identical.
Cost is porting work for one engineer: S (<= a day), M (a few days + a card A/B), L (a week+).

| # | idea (Avalon commit) | what it does | us | expected gain on our hardware | exact | cost | verdict |
|---|---|---|---|---|---|---|---|
| 1 | hc weights read as Q8_0 (85afa4e; README:387-393) | hc_ffn projections Q8_0 not BF16: decode step -2.4..-4.8 % (6800 XT), +3.0..+5.7 % gen (7800 XT), -1.5 % step (7900 XT); KL +0.0027 | HAVE the mechanism: Qwen4 reads the GGUF's Q8_0 hc rows on every card, Flash-Next on by default on gfx12/gfx1151 only (`native_dense.cpp:58-105`, `verify.cpp:1688`, `weights.cpp:584-596`) | Flash-Next on T4/P40: hc is ~24 % of a T4 stage, halving its weight traffic is worth ~1-4 % decode (R9700 +2.5-4 %, Strix Halo +9.5 %); T4's 70 W cap trims it | no (near-tie answers; KL 0.0003-0.0010 on R9700) | S | MEASURE - BRIEF 1 |
| 2 | DFlash2 drafter's GEMMs fused with the elementwise step (4961baf; `dflash2-kernels.cu:2403-2591`) | gemm + conv_quant / qkv_norm_rope / kv_ring in one launch, "last block runs the epilogue" counter; bitwise the unfused pair | MISSING: our `dflash2.cu` runs the same kernels as separate launches (`gemm8_kernel:289`, `gemm4_kernel:358`, `conv_quant_kernel:460`, `norm_rope_qk_kernel:522`, `kv_ring_kernel:546`, `swiglu_quant_kernel:568`); the counter pattern is ours already (`src/ds4/ds4_kernels.cu:529-559`, reused by the hc-fuse branch) | drafter-round latency where DFlash2 drafts (Flash-Next today; Qwen4 behind `SAGUARO_DF2_QWEN4`, `CHANGELOG.md:353-354`): ~10-30 % of a draft round on launch-bound cards -> a few % on dflash2 runs | yes (bitwise, their claim; our parity discipline pins it) | M | PORT - BRIEF 2 |
| 3 | kernel memory settings + never-swap scope (13b0ad7; README:225-230) | `vm.compaction_proactiveness=0`, `vm.watermark_boost_factor=0`, `vm.watermark_scale_factor=30`; server in a systemd scope that never swaps: no 0.5-2.5 s GPU stalls when compaction moves registered expert pages | PARTIAL: `LimitMEMLOCK=infinity` (`docs/SETUP.md:284`, `tools/test_setup_memlock.py`), no vm.* tune, no scope | removes a tail-latency class (multi-second stalls) on hosts whose expert RAM is registered/pinned - mortar's RAM tier, Paul's 31 GB box; Avalon: no stall over 10 servers at 64/32/16 GB | n/a (system config) | S | PORT - BRIEF 3 |
| 4 | summed MoE down `ggml_mul_mat_id_sum` + FP16 down rows (b7d8f5a, e09e775, 3370955, f0ba896, b8eb909; `ggml.c:3511-3545`, `llama-graph.cpp:2533-2585`) | the down projection weighted and summed in one node ([n_embd, 1, n_tokens] not [n_embd, K, n_tokens] + MUL + ADDs): compute buffer 2636->2180 MiB at -ub 9536, 19k prefill +1-3 % | PARTIAL: our prefill keeps unweighted FP32 rows `Dm` (T x K x N, `prefill.cpp:1948`) and a separate combine (`prefill.cpp:6133-6135`); the peer path already sums (`SAGUARO_PF_PEER_SUMS`, `prefill.cpp:845-847`) | 16 GB cards: Dm is ~626 MB at T=9536 on Qwen4 - FP16 halves it, a summed down removes it; the freed VRAM is expert-cache slots (more hits) + +1-3 % prefill | no (their KLD "rounding only", actually better than fusion-off; the atomic-add variant is run-varying) | M-L | PORT behind a quality gate - BRIEF 4 |
| 5 | prompt hc fusions: combine+grouped norm one kernel (367cf8b), hc pre/post thread-per-(column,token) (e681cfd, prefill +1.5 %), gate+mix on FP16 TC (36f8855, opt-in), inject computed in the hc norm (3d5aa1f, b6a13cc) | the prompt path's hyper-connection boundary in fewer launches / on tensor cores | PARTIAL: decode-side fused read yes (`fused_gr.cu:270/322/383`); prompt up+mix fused only sm_80+/gfx11 (`SAGUARO_HC_UPMIX`, `prefill.cpp:498-500`) - the T4's prompt runs bf16_proj + gr_mix_r as two launches (`prefill.cpp:4417,4423`) | +1.5-3 % prefill (their class of number) on 8K+ reads on T4/P40; gfx1201's prompt hc is untuned anyway (per-arch tables' scope) | yes on their side (same ops); ours must be parity-pinned | M | PORT - BRIEF 5 (fold into the per-arch tables work if it owns prompt kernels) |
| 6 | MTP draft vocabularies, chosen by the machine's languages (9254f3a, 3ad2d2c, 811b99e; `data/draft-vocab/*.bin`, `common/arg.cpp`) | the draft LM head cut to a token list at load; installer picks en-fr / cjk / ... by locale | PARTIAL: `rt/draft_vocab.bin` + `tools/draft_vocab.py` (English+code base, +CJK scripts after #137); the dynamic restricted band for Qwen4's 248K head (`SAGUARO_DF2_FASTDRAFT`, `CHANGELOG.md:217`) | minor: draft-head speed on non-English answers; the Han-starvation bug is already fixed our way | yes (draft policy only) | S | NOT NOW - the mechanism exists; only the per-language auto-choice is missing |
| 7 | IQ4_K / IQ5_K / IQ6_K from ik_llama.cpp + the hybrid 5-bit Qwen4 quant (dcf596c, 32e1250, edb71b9, 483bc9c) | three new expert types + a 5.09 bpw hybrid (gate/up IQ4_K, down IQ5_K, edges IQ5_K/IQ6_K): top-1 92.39 % vs UD-Q4_K_XL 91.27 %, KL 0.0621 vs 0.0723 (README:380-385) | MISSING as types (we have EXL3, the Maya quants, the KQ library `SAGUARO_MMQ_KQ`, `moe_f16_kq.cu`); our Qwen4 ladder is unsloth's (`docs/MODELS.md:366-407`) | quality-first: a closer-to-BF16 Qwen4 at ~4 % fewer expert bytes; speed neutral-to-slightly-positive | no (a different quant) | L | NOT NOW - a quant-ecosystem job, and our own pipeline (maya_quant, iq_pack, EXL3) is the house way |
| 8 | HIP hc details: stream read fused into down only where the kernel does not spill (8de3d52, #163); gate+mix weight/input kept alive until the mix (bdcbf42, #70; `qwen4-hc.cu:857`) | register-pressure and lifetime guards around the fused hc kernels on HIP | N/A directly (our fused read is not ggml-alloc'd; the lifetime issue is theirs) - but the spill guard is a lesson for the HIP wave32 build of `fused_gr.cu` | small; HIP-side hardening | yes | S | ROUTE to `saguaro/q1-qwen4-hc-fuse` (its HIP compile is already owed there) |
| 9 | HRX runtime (baf99e6, 4f24e39, 7dea0d6) | AMD's experimental HIP runtime preloaded: step -7.4 % (Flash-Next), -11 % (Qwen4) on gfx1100; DFlash2's GPU drafter off under it | N/A: gfx1100-only measurement, an AMD-internal experiment, DFlash2-disabled | unknown on gfx1201 | n/a | - | WATCH |
| 10 | odds and ends: 128-token ubatch slack (e9062da), cgroup-quota thread bound (d8be5ef), CPU team counts at load (fd6ab2c), memset_now before a counter read (399d5a5), host-row ticket on the kernel's stream (3b5432e), per-batch host rows (5605eb9), multi-slot hosted-block hang (3406cad), backend-sampler graph marking (aa8772d), multi-stream row padding (7388da3) | Avalon's bug fixes, mostly ggml-graph-specific | our architecture differs (own prefill pipeline, own sampler chain); the multi-slot ones concern a 12-slot serve we run | small; mostly already solved our way (the sampler chain `sampler.cu:13-21`, the slot give guards) | - | - | NOTE only |

## 3. Covered already - the full per-idea check (QFN first)

Every idea below was checked against `engines/qfn` first; "ours" cites this tree unless a branch is named.

### 3.1 Hyper-connection fusion (decode) - COVERED, queued branch extends it

- **Avalon**: the hc boundary between blocks (15 nodes/token) as three kernels - K1 combine+grouped norm,
  K2 W_i+W_d over xn, K3 W_u with the gated stream mean as epilogue (`ref/avalon/ggml/src/ggml-cuda/qwen4-hc.cu:1-16`,
  T <= 8: `QWEN4_HC_MAX_TOKENS` :24; Q8_0-or-BF16 weights; K1/K3 launch bounds hold 64 registers, :248-250, :712-714;
  K1+K2 in one kernel when they follow, :462-560). Commits: 3d5aa1f, b6a13cc, 367cf8b, e681cfd, 90514ff (prefill),
  dda012a, bdcbf42, 8de3d52, 36f8855, b9ac8cd, e09e775, 50b6376, 53ba258.
- **Ours**: the same structure - `fused_gr_read_multi` is three kernels per read (norm with the previous write
  folded in on the fly, `gr_norm_multi_kernel` `engines/qfn/src/kernels/cuda/fused_gr.cu:270`; down,
  `gr_down_multi_kernel` :322; up with the gated mix in the same launch, `gr_up_multi_kernel` :383), two reads
  per layer, writes folded (`engines/qfn/src/core/verify.cpp:1673-1707`, the map with every path and shape:
  `docs/HC-FUSE-MAP.md` on `saguaro/q1-qwen4-hc-fuse`, commit 194fbecd65). Variants we carry that Avalon lacks:
  `SAGUARO_HC_PERSIST` (one persistent kernel, HIP wave32, `fused_gr.cu:2734+`), `SAGUARO_GR_V3` (two kernels,
  deferred-rms :631+), `SAGUARO_HC_Q8`/`SAGUARO_HC_REQ8` (Q8_0 / int8 weight reads, :101-126, :1269+,
  `native_dense.cpp:440-515`), the Turing up kernel (`fused_gr.cu:449-456`), and the sm_75 GDN/prefill shapes.
- **In flight**: `saguaro/q1-qwen4-hc-fuse` (steps 1-3 done: the map, `SAGUARO_HC_FUSE=1` - the router's logits
  accumulated in the up+mix stage in deterministic 64-bit fixed point, commit 5a7e5612f5 - and the CPU
  double-precision reference test, 99770deb6e). That removes the separate router GEMV launch Avalon still runs
  (their router is its own launch plus a PREGATE look-ahead, `ref/avalon/ggml/src/ggml-cuda/moe-cache.cu:8479`).
  The decode side needs nothing from Avalon; the two HIP items (#8 above) are noted for that branch.
- **Verdict**: HAVE/COVERED. Gain already banked or queued; nothing to port.

### 3.2 KV rows lent to the MoE cache + hybrid-memory restore - HAVE (`--kv-grow`)

- **Avalon**: the expert cache takes the KV cache's end past the current context (`README.md:184-186`); the
  rows come back as the context grows, the stale V tail zeroed only after the rows are taken back (008a62b),
  a partial hybrid-memory restore keeps the lent rows (b0e0cda), a state restore takes the first pipeline
  stage's lent rows back too (c403438). Code: `ref/avalon/src/llama-kv-cache.cpp:448-454, 1278-1289,
  1401-1416, 2209-2212`.
- **Ours**: `--kv-grow` (elastic K/V) is the same idea with the same fix built in: "the K/V takes VRAM only
  for the cells requests reach and the expert cache keeps the rest, giving slots back as the context grows"
  (`docs/SETTINGS.md:2550`); `kvg_ensure`/`kvg_trim` (`engines/qfn/src/program/generate.cpp:10613-10787`)
  grow from the cache's lend region and hand chunks back, addresses never move so captured graphs stay valid;
  the restore path grows first - "a parked conversation is restored whole, and it may be longer than this
  prompt" (`generate.cpp:25766-25770`) - which is Avalon's b0e0cda/c403438 concern answered at the design
  level. The V-tail zeroing concern (008a62b) maps to our grow's "the new memory zeroed"
  (`engines/qfn/include/strata/core/layer.hpp:336-338`). The elastic resident window's design
  (`docs/design/kv-vram-elastic.md`) covers the streamed side.
- **Verdict**: HAVE. Nothing to port; the three Avalon fix commits are the analogue of machinery we built in.

### 3.3 Variable draft length - HAVE (`SAGUARO_SPEC_COST`), opt-in pending A/B

- **Avalon**: `draft_len_rule` (`ref/avalon/common/speculative.cpp:1009-1100+`): keep draft j while the
  cumulative acceptance chance c >= R x verify_ms, R the observed tok/ms, verify_ms from a step-time table
  T[k] plus the step's CPU-expert cost (cexp x m); per-position, per-probability-bin acceptance tables
  (calibrated, `LLAMA_DFLASH_CAL_FILE` overridable); on by default up to 4 (2e5c0ef, 37581e9; installer's
  Qwen4 default 4 since Dec 14, 3b8b565). Their gain: +5.2 % average vs 2 fixed drafts, worst -0.2 %
  (`README.md:301-306`). DFlash2's variable length: 010e057.
- **Ours**: `DraftPolicy` (`engines/qfn/include/strata/spec/draft_policy.hpp:1-80`) + `SAGUARO_SPEC_COST=1`
  (`generate.cpp:16210`, the window at :28021-28030): the same expected-tokens-per-ms rule with MEASURED
  round times per window size (EMA, context buckets <6K/<24K/longer, robust to graph-capture outliers),
  calibrated per-probability-bin acceptance (`draft_cum.hpp`, plus basalt's DraftRule and cal-prior options),
  a per-card seeded cost table (`SAGUARO_SPEC_COST_TABLE`), and the lookup/suffix and chain policies on the
  same budget. "It only chooses which drafts to verify: the output is unchanged" (exact). The CPU-expert cost
  term enters by measurement, not modelling - "on a card with experts in RAM a window of 3 costs about a
  window of 2" is captured because the round time includes the CPU work (draft_policy.hpp:78-80). Confidence
  floors also exist: `--spec-min-p` (`generate.cpp:3617`, the window cut at :28023-28026, default 0.5 on
  Qwen4 after the 9070 XT measurement, `CHANGELOG.md:508`) and `--draft-conf` for DFlash2.
- **Verdict**: HAVE. The remaining work is the manager's card A/B to move `SAGUARO_SPEC_COST` from A/B arm
  to default (Avalon runs theirs default-on); if a cold start on a new card needs a prior, their G0 table
  shape is a reference for our `seed_costs`. Not a port.

### 3.4 Tail skip - HAVE, ours more nuanced than theirs

- **Avalon**: `GGML_CUDA_MOE_TAIL_SKIP` (Strata's rule, default 7; `ref/avalon/ggml/src/ggml-cuda/moe-cache.cu:10818+`),
  on by default for Qwen3.8, OFF for Qwen4 (`ref/avalon/src/models/qwen4exp.cpp:281-290`, fb46c1c: "every
  token computes all its experts"), aside on prompt blocks (9e4f26f). Their gain from it: 66.1 / 98.4 t/s
  (32k short prompt, no MTP / MTP, README:53-58) against 62.8 / 90.7 without (README:62-63).
- **Ours**: `SAGUARO_ROUTE_TAIL_SKIP` - default 7 on CUDA serve AND on HIP gfx1200/gfx1201
  (`engines/qfn/src/program/generate.cpp:14501-14543`), with the gates Avalon's flat default lacks: off when
  nearly every expert is cached (#1884: the skip then costs more draft acceptance, 70.1->68.2 %, than it
  saves), off with NVFP4 experts (the skip moved answers as much as the quant does), off with --batch 2+,
  60 % cached cap on a HIP layer split; the dispatch side at `engines/qfn/src/core/expert_source.cpp:5628-5650`.
- **Verdict**: HAVE. Our default policy already encodes the trade-off Avalon settled per-model; open question
  4 asks why theirs is off for Qwen4 (their MTP acceptance sensitivity?) - ours is measured, not guessed.

### 3.5 Hosted MoE, dispatch, prefetch, RAM tier - HAVE, ours wider

- **Avalon**: the GPU keeps each MoE block, computes cached experts while the CPU computes misses, moves one
  or two missing experts to the GPU when that finishes sooner, all inside the graph (dda012a, 55bc386,
  9c5addb, 12abd35, c8347c9, fe87a8d; `ref/avalon/ggml/src/ggml-cuda/moe-cache.cu:18-32` hosted block/wait,
  :7944+ per-layer streams); the hosted limit from the link's copy rate and the CPU's speed (7990545); CPU
  IQ2_S/IQ3_KS kernels with scales converted once (0513318); the prefill ring through the arena with absent
  experts read ahead by a thread (b7eacfc, 8b9a0f4, 043ffd0, dc6169a, 66182c6, 15eb051, b2f41e2, 5942fb7,
  88313b6; `moe-ring.h`, `moe-ring-ahead.h`); the RAM arena of registered slots (03c749e, 517ca1b, 213b569,
  b028725, 67753ac, 3f0b124, b9addc7; `moe-arena.h`).
- **Ours**: the dispatch `expert_pool_dispatch_multi` (`expert_source.cpp:5537-5700`) decides per entry
  kind 0 (VRAM hit) / 1 (PCIe fetch) / 2 (peer card computes, `peer_experts.cpp:248`) / -1 (CPU lane) /
  -2/-3 (tail-skipped, dropped; kind 2 at :5683), with `SAGUARO_PCIE_BALANCE` (the count from measured CPU
  and GPU costs, #1548 - 7990545's analogue), `SAGUARO_PCIE_MIN1` (the "move at least one" analogue,
  :5655-5658), a helper
  GPU (RemoteExperts), `RouterLookahead` (one layer ahead on the previous layer's MoE input),
  `QfnPrefetch` (`SAGUARO_QFN_PREFETCH`, `qfn_prefetch.cpp`), `ForesightSwap` (the swap space that is also
  the prefetch ring, `foresight_swap.hpp:1-30`), the prompt path's lend region (slots' experts streamed
  during a prompt and copied back, `expert_source.cpp:4206-4248`) and the prefill ring budget
  (`Prefill::set_ring_budget`, `generate.cpp:10610`). The RAM side: the host tiers with the PLE-room sizing
  (`CHANGELOG.md:344-348`), O_DIRECT when the drive serves it (`expert_source.cpp:936-938`), pinned complements.
  CPU expert kernels: `engines/qfn/src/kernels/cpu/` (expert.cpp, iq_avx1/2/512, native_expert, pool).
- **Verdict**: HAVE. Avalon's arena targets 16-32 GB RAM machines; our tiers target the same problem with the
  room rule and the file tier, and our fleet has 31-256 GB. The registration-in-place trick (no staging
  buffer) is a possible micro-gain on AMD, noted in open questions; not worth a port alone.

### 3.6 QSA sparse attention + prompt attention at GQA 8 - HAVE

- **Avalon**: QSA (2c346ba, 1200934, 070eb95, 0019bc9, e6498d9, d66513f, ...): masks on the GPU, gathered
  cells, split across speculative steps; the RDNA query-pair prompt attention for Qwen4's 8-heads-per-KV-head
  (b2c27c6, `ref/avalon/ggml/src/ggml-cuda/qattn-i8.cu:413, 1076`), the RDNA2 list attention (ffce262,
  5aec657, f26ec8e), and ParadiceNZ's fix for "Qwen4's ran on the CPU and hung a long prompt" (f7ea989).
- **Ours**: the full QSA suite compiled once per shape - `native_qsa.cu`, `qsa.cu`, `qsa_select.cu`,
  `qsa_decode_attn.cu`(+`_qwen4`), `qsa_pattn.cu`(+`_qwen4`), `qsa_prompt_attn.cu`(+`_qwen4`),
  `native_qsa_indexer.cu`, `native_qsa_score.cu` (`engines/qfn/CMakeLists.txt:708-726`, the Qwen4 copy a
  `#define` away, `qsa_pattn_qwen4.cu:1-4`); the prompt attention is parameterised by `n_head_kv` and the
  group G (`qsa_pattn.cu:85-90, 240-247, 450-468`) and built for CUDA and HIP alike. Qwen4's GQA-8 never ran
  on a CPU path here.
- **Verdict**: HAVE. Whether our prompt attention is OPTIMAL on gfx1201 is the per-arch kernel tables' scope
  (`docs/AMD_EXPERT_KERNELS.md:12,133`: "gfx1201 is unchanged and untuned"); Avalon's query-pair kernel is a
  tuning input for that work, not a port (their kernel is RDNA2/3 wave-tuned).

### 3.7 GDN prompt recurrence on tensor cores - HAVE (ours covers sm_75, theirs does not)

- **Avalon**: the chunked GDN on mma.sync sm_80+ (b793040, 76c3c64 default on sm_80+, 7a4f613), the RDNA3
  matrix-core version from Strata (e2b9b60, `ref/avalon/ggml/src/ggml-cuda/gdn-wmma.cu:11-26` - gated to
  gfx1100-1151), FP16 chunks on RDNA3 (09af32e), TC2 at 32 value heads for Qwen4's prompt (1e9a6d4), the two
  gate products in one kernel on RDNA3 (c060457), the cached ssm_conv for prompt batches (ad4ff65).
- **Ours**: `gdn_chunk.cu` - the chunked (WY form) prompt recurrence, plain-FP32 and a WMMA m16n16k16 variant
  on sm_70+ (`engines/qfn/src/prefill/gdn_chunk.cu:1-10, 230-252`) - plus `gdn_chunk_sm75.cuh`: the Turing
  variant, mma.m16n8k8 with hi/lo operand splitting for FP32-level products, state in accumulator registers,
  measured on a T4 ("T4, T = 8192, one layer: prep 1.8 ms + scan 8.5 ms against ...", :24-25), with its own
  gate test. Qwen4's 32 value heads are the compiled shape (`kernel_geo.hpp:20,29`).
- **Verdict**: HAVE - and ahead on our main card: Avalon's TC path needs sm_80+, ours runs on sm_75. Their
  RDNA3-only wmma does not cover gfx1201 either; a wave32 gfx1201 variant would be Strata-kernel work
  (their gdn-wmma.cu is Strata's gfx11 kernels), i.e. the per-arch tables' scope, not an Avalon port.

### 3.8 Backend sampling, MTP elision, draft rows - HAVE

- **Avalon**: backend sampling (7fc4827, a387071, 1e19315, e5ce5b0; `ref/avalon/ggml/src/ggml-cuda/argmax.cu`,
  two-stage argmax for long rows; +6 %/step on a 4090, neutral on a 7900 XT where it stays off); the MTP
  draft takes the target's prompt rows on the device without the host copy (c3b6e6f, 54e8d9c, 3bd94ac,
  6032e96, 16d787c).
- **Ours**: the sampler chain on the GPU (`engines/qfn/src/kernels/cuda/sampler.cu:13-21`: greedy argmax,
  split top_k, Gumbel sampling - the chain "in llama.cpp's order", run by default); the MTP prefill elision
  (`engines/qfn/include/strata/core/mtp_prefill_elision.hpp:1-30`: MTPB_KV + MTP_1ROW - a prefill batch fills
  only the draft layer's K/V, the last batch runs the rest for one row, bit-identical by construction, pinned
  by `mtp_prefill_elision_test.cpp`) - the same elision Avalon's device-rows work buys, pinned as a pure
  header.
- **Verdict**: HAVE.

### 3.9 Pipeline stages / expert split / EP - COVERED by queued work

- **Avalon**: two GPUs as pipeline stages by default (a40bb4f, 61e069f, 5658177, 6731db3, 9e9cbb8; the prompt
  pipelined, each GPU streaming its own layers' experts, `README.md:324-356`; 2x A4000: prefill 1027-1190 ->
  1598-1761 t/s); experts split between the cards' caches (8763579) and the dispatcher moving experts to any
  card (9a2f85d); the multi-GPU expert cache (809e688). >2 GPUs untested (README:356).
- **Ours**: the layer split with per-stage streams/caches/verifiers and the hand-off
  (`generate.cpp:1947`, `verify.hpp:198-268`; mangonel's 11,22,33, `docs/TUNING.md:79`),
  `SAGUARO_SPLIT_OVERLAP` (the in-graph ready word, `verify.cpp:2812`/`:1511`, `generate.cpp:12182-12192` -
  "measured on 2x RX 7900 XTX only", never on a T4: a free A/B the EP design names), `--prefill-pipe` (the
  prompt pipe, `docs/BENCHMARKS.md:39`), the peer tier (kind 2), and the in-flight EP design:
  `DESIGN-qwen4-ep.md` on `saguaro/q1-plan-qwen4-ep` (commits a7a9ae1425..00e7815c44) - the four options, the
  measure-first recommendation (`SAGUARO_QFN_EP`), the bit-exactness argument, and the refusal to duplicate
  Avalon's plain layer split (which we have). `saguaro/q1-qwen4-ep-build` is cut from HEAD, build not started.
- **Verdict**: COVERED by the queued EP work. Nothing from Avalon's stage code to port (their stages are a
  ggml-context construction; ours is the verifier chain); their measured prefill gains belong to a design we
  already run and are extending.

### 3.10 Compute buffers, ubatch fit, checkpoints - DIFFERENT ARCHITECTURE, concepts present

- **Avalon**: the prompt's compute buffer 5707->3896 MiB at 32768 (25d8515), 7029->6752 (c1d215a), down rows
  as FP16 + three outputs not allocated (f0ba896), placement at the graph's live maximum (05bd064), borrowed
  chunks (7cd93b5, c0ff9ec, 5d72de3), the ubatch fitted to what the cache can lend (29e013b,
  `ref/avalon/src/llama-context.cpp:2574-2579`); the checkpoint host work (5f1cdc7: 0.4 s less per 19k prompt;
  07dcefe pinned capture; 02fb71e/2478d5e spare buffers; 910fc5d/a90959a checkpoint placement; 525aff2 the
  reservation at load).
- **Ours**: no ggml compute buffer in the decode path and our own prefill allocations (`prefill.cpp`'s
  Alloc/take); the prefill chunk is fitted to the room at start (the chunk pick, `generate.cpp:10590-10611`,
  the ring budget beside it) and the elastic K/V moves VRAM between the K/V and the cache at runtime
  (§3.2). Checkpoints: our conversation checkpoints + KV streaming + turn saves
  (`SAGUARO_TURN_SAVE_DELAY_S` etc., `docs/USING.md:340-362`, `bench/card-1310`'s ckpt-live-reuse) are a
  different machine from theirs - nothing of their host-work fixes transfers, and our disk-write policy is
  already measured against a week of mangonel traffic.
- **Verdict**: the CONCEPTS (fit the ubatch to the lendable VRAM; keep transient buffers small) are present;
  the ggml-specific fixes do not port. The one transferable piece - FP16 down rows - is inside BRIEF 4.

### 3.11 The rest of the log, one line each

- IQ3_K/IQ3_KS types + the MMQ/CPU kernels (dcf596c, edb71b9, 483bc9c, 9f74c6a, 0513318): their quant pair for
  the 89 GiB model; we have EXL3 + the Maya quants + the KQ library for our models - N/A unless BRIEF 7's
  hybrid quant is ever taken.
- moe-f16, the FP16 prompt kernels on RDNA3 matrix cores (32e1250, `ref/avalon/ggml/src/ggml-cuda/moe-f16.cu:1-21`,
  GGML_CUDA_MOE_F16 off by default, 46-54 TFLOPS on a 7900 XT): RDNA3-gated; our KQ path
  (`prefill/moe_f16_kq.cu`, `SAGUARO_MMQ_KQ` on by default since PA9) covers the prompt MoE on CUDA and AMD;
  gfx1201's tuning is the per-arch tables' scope (`docs/AMD_EXPERT_KERNELS.md:12`).
- mmvq Q8_0 tuning (2d0c982 RDNA3, 14ab0a7 NVIDIA): our per-card MMVQ IL tables are the same job, measured
  (`docs/MMVQ_IL_TABLE.md`, `mmvq_il_table.hpp`, tables for sm_60/61/70/75/86/120/1201) - HAVE.
- top_k radix (3e89281, 1a4f992, 1200934's indexer side): our compiled-shape router top-k
  (`native_router.cu`, `router_top10.cu`, `router_top10.cu`'s geo variants) - HAVE, different kernel.
- PLE table in RAM (c49a469, 4884cd5, 64d4edd, 15f14af, ab87027): our PLE handling (`ple.cu`,
  `native_ple_postops*.cu`, `ple_auto.hpp`'s room rule, the prompt path's PLE tables read from CUDA0's arena,
  `generate.cpp:4962`) -
  HAVE.
- RDNA2 list attention + queue caps + EXPERT SPLIT hang fixes (a5c4db8, 78f18d3, 8068a29, c891539, fe87a8d,
  ffce262, 5aec657, f26ec8e): no RDNA2 in the fleet (gfx1201/gfx1100/gfx1151 only, `docs/AMD_RDNA4.md:1-5`) -
  N/A.
- snapshot/checkpoint instrumentation, the Windows port, the UI, install.sh mechanics, the vision projectors,
  the language-fix LoRA (b9162e4, LPFchan's): server/packaging items outside this study's scope; the LoRA is
  a model-side option worth a look when Qwen4's language drift is reported here.
- The 3 upstream-llama.cpp commits at the log's tail (d0e4843..b7da22c): base-sync noise, not Avalon work.

## 4. Cross-check against the queued/running work (nothing duplicated)

- **qwen4-hc-fuse** (`saguaro/q1-qwen4-hc-fuse`, steps 1-3 done, review pending): the decode hc fusion map +
  `SAGUARO_HC_FUSE=1` + the CPU reference test (§3.1). Avalon's decode hc fusion adds nothing to it; the two
  HIP items (8de3d52's spill guard, bdcbf42's lifetime) are noted for that branch (§2 #8). Its HIP compile is
  already owed to the manager there.
- **qwen4-ep-build / plan-qwen4-ep** (`saguaro/q1-plan-qwen4-ep` done, `saguaro/q1-qwen4-ep-build` cut from
  HEAD, build not started): the EP design (§3.9). Avalon's pipeline stages and expert split are the same
  space; the design's §5 measurement gate owns the question. No Avalon port folds in.
- **rdna-mall-residency** (`saguaro/q1-rdna-mall-residency`, steps 1-4 + review done): `SAGUARO_RDNA_MALL`,
  the MALL (Infinity Cache) residency policy on RDNA, from scoria - not from Avalon; it touches
  iq_kernels/native_bf16/native_mmvq. Avalon's RDNA cache work (the MALL-adjacent tuning behind their
  RDNA3 numbers) is the per-arch tables' territory; this branch is the cache-policy half of it. No overlap
  with any brief below (none touches those kernels' load policy).
- **ds4-1214-drafter-fit** (`saguaro/q1-ds4-1214-drafter-fit`, step 1 done): the DS4 DSpark drafter's
  `DS4_DRAFT_VRAM` clamp (the 12-15 4x T4 OOM). Avalon's variable-draft-length work is the QFN-side
  drafter-width question (§3.3) - different engine, different problem (VRAM fit vs window policy). No overlap.
- **the per-arch kernel tables** (`ref/DESIGN-per-arch-kernels.md`, another worktree; cited by
  `DESIGN-qwen4-ep.md:10,14,44,55-57,651,665`): the per-architecture kernel map and its admission bar.
  BRIEF 5's sm_75 prompt upmix and the gfx1201 prompt-kernel tuning (§3.6, §3.7, §3.11) are exactly that
  work's subject matter - BRIEF 5 says to fold into it if it owns prompt kernels; this study does not start
  it. This tree's own per-arch machinery: `docs/MMVQ_IL_TABLE.md` (MMVQ), `docs/AMD_EXPERT_KERNELS.md`
  (the expert kernels; gfx1201 untuned), `docs/ARCH-NV-GATING.md`, `docs/SM61-FP16-AUDIT.md`.

## 5. Their published numbers vs ours, and what explains the gap

### 5.1 The tables

Avalon, Qwen4-35B-A3B, ggml-org's MTP head Q8_0, `--spec-draft-n-max 2` (installer's 4 since Dec 14, #162),
greedy, 512 tokens, medians of 3, one server per run, their hybrid 5-bit quant (5.09 bpw; README:375-385,
402-414):

| machine | generation (short / 19k / 32k / 65k / 131k / 250k) | prefill (19k / 32k / 65k / 131k / 250k) |
|---|---|---|
| RX 7900 XT 20 GB (RDNA3, 800 GB/s, PCIe 3.0, ROCm 10.2, -ub 32768) | 136.9 / 149.7 / 149.2 / — / 135.4 / 127.7 t/s | 6,227 / 6,183 / — / 6,028 / 5,820 t/s |
| RTX 4070 12 GB (EPYC 7F52, PCIe 4.0, CUDA 12.8, -ub 16384) | 109.6 / 119.8 / 118.3 / 112.2 / 108.1 / 94.5 t/s | 3,947 / 4,031 / 3,923 / 3,753 / 3,489 t/s |

Best singles: 151.4 t/s and 6,258 t/s (7900 XT); 120.4 t/s and 4,031 t/s (4070, peak VRAM 11.0 GiB at 262k).
Their Qwen3.8-Flash-Next on the same card: 66.1 / 98.4 t/s (32k short, no MTP / MTP), 57.3 / 81.1 at 250k
filled, prefill up to 1,854 t/s (README:53-58); a user-reported R9700 (gfx1201, 32 GB) row: 86.6 t/s MTP on
Flash-Next, prefill 1,522-1,906 (README:150).

Ours, Qwen4-35B-A3B (this tree):

| machine | generation | read | source |
|---|---|---|---|
| mortar, RX 9070 XT 16 GB (gfx1201, 640 GB/s, PCIe 5.0, 9800X3D, 92 GB RAM), UD-Q4_K_XL, int8 K/V, MTP 89 % accepted | 108.6 t/s (v1.3.2-rc1); 113.0 beta engine (~900-token answers; 105.0 with the built-in older MTP, 109.6 with Unsloth's Dec 7 MTP); 1 / 2 at once 75.3 / 78.0 total | 2,273 / 4,438 t/s | `docs/BENCHMARKS.md:51`, `docs/SPEEDS.md:11` |
| Paul, Tesla P40 24 GB (sm_61), UD-Q4_K_XL, MTP 88 % | 70.0 t/s (v1.3.2-rc1); 1 at once 42.8 total | 857 / 990 t/s | `docs/BENCHMARKS.md:52` |
| mangonel, 4x T4 (sm_75, clock-locked), UD-Q4_K_XL, MTP ~89 % | the plan's live figures 79 / 133 / 176 tok/s at 1 / 2 / 4 chats; in-tree: 92 t/s one chat (1.3.0), 4 chats +30 %, 8 chats +64 % over the earlier engine | 64K prompt 17.6 s; 8K read 1.5x | plan; `docs/TUNING.md:79-85` |
| 2x T4 of the same machine, UD-Q4_K_XL, MTP 90 %, every expert in VRAM | 97.9 t/s (1.3.1); "1 / 2 / 4 at once 57.2 / 58.9 / 68.7 total" | 1,020 / 1,423 t/s | `docs/BENCHMARKS.md:38` |
| Apple M2 Max 32 GB | 62.0 (UD-IQ3_XXS, 256K) / 17.2 (UD-Q4_K_XL, experts SSD-streamed, Dec 7 MTP 86 %) | 619-635 / 317 t/s | `docs/SPEEDS.md:15`, `docs/BENCHMARKS.md:44` |

### 5.2 What explains the gap

- **mortar vs the 7900 XT (the fair-ish single-GPU AMD pair): 108.6-113.0 against 136.9-151.4, we are at
  72-82 %.** The bandwidth ratio is 640/800 = 0.80, and 108.6/136.9 = 0.794 - the generation gap is very
  nearly the memory-bandwidth ratio, which is what a decode bound by expert bytes should show. The residual
  (~3-8 %) is: their hybrid quant's ~4 % fewer expert bytes (5.09 vs 5.32 bpw); their 20 GB vs our 16 GB
  (a bigger expert cache, fewer RAM-tier misses on the same ~19.9 GiB expert set, `CHANGELOG.md:344`); and
  their variable draft
  length default-on since Dec 14 against our opt-in `SAGUARO_SPEC_COST` (§3.3). Where we are AHEAD: our
  Qwen4 hyper-connection weights are read as the GGUF's Q8_0 rows on every card with no switch
  (`native_dense.cpp:59-61`) - their published GGUF kept hc_ffn in BF16 until Dec 14 and only then measured
  the -1.5..-4.8 % step it was costing (README:387-393); and our 1M-context elastic memory, multi-user
  serving with priorities and checkpoints, and multi-GPU layer split are not in their single-GPU design at
  all.
- **Prefill: 4,438 t/s (8K, mortar) against 6,258 peak / ~6,200 at 19-32k (7900 XT).** Theirs runs -ub 32768
  with RDNA3-tuned kernels (moe-f16, the GDN wmma, the QSA pair attention tuned on gfx1100); ours on gfx1201
  is explicitly untuned (`docs/AMD_EXPERT_KERNELS.md:12,133`) and chunks the prompt by the room rule. The
  gap is kernel tuning for RDNA4 - the per-arch kernel tables' subject, with Avalon's gfx1100 kernels as the
  reference, not a port (their moe-f16/GDN-wmma are RDNA3-gated, §3.7, §3.11).
- **The R9700 row (86.6 t/s Flash-Next, 32 GB, user-reported) against our ~40 t/s Flash-Next on mortar's
  16 GB**: not a fair pair - twice the VRAM (a much larger expert cache on an 89 GiB-class model whose experts
  mostly live in RAM here), their arena + RDNA4 user tuning, and a different quant (their IQ3_KS hybrid).
  Open question 7.
- **mangonel's 4x T4 has no Avalon counterpart**: they measure one GPU (and pairs of NVIDIA cards on
  Flash-Next: 2x A4000 pipeline stages, 35.05 ms/step generation, README:336-343; >2 GPUs untested). Our
  4-card run puts every expert in VRAM (64 GB) - the capacity play their design cannot make. The plan's
  79/133/176 at 1/2/4 chats shows 2.2x scaling at four chats, better than the in-tree 2x-T4 row's 1.2x
  (`docs/BENCHMARKS.md:38`) - two different harnesses or engine versions; `DESIGN-qwen4-ep.md` §1.7 raises
  the same question (open question 1). The 4-card 1-chat figure below the 2-card one is consistent with the
  EP design's finding that a layer split buys capacity, not bandwidth (extra stage boundaries and syncs).
- **Acceptance and drafting**: theirs 80.7 % teacher-forced, 0.55-0.95 in generation by text (README:176-177);
  ours 88-90 % accepted on Qwen4 (MTP, `docs/TUNING.md:84-85`, `docs/BENCHMARKS.md:38,51-52`). Comparable;
  neither number is directly comparable across harnesses.

## 6. Port briefs (top 5) - PLAN-shaped

Each brief: the goal, the steps, the switch, exactness, what the manager owes. "Attach as ref/" names the
Avalon files to copy into `ref/` when the port starts (the plan's clause); anything ported credits Avalon
(MIT) in the commit body and the file headers, the house way for Strata/Maya/PolyStrata/Basalt intakes
(`NOTICE.md`, `docs/DIVERGENCE.md`).

### BRIEF 1 - `SAGUARO_HC_Q8` for Flash-Next on CUDA: measure, then flip the default

- **Why**: the Q8_0 hc read halves the hyper-connection weight traffic (1.20 -> 0.65 GiB per verify step,
  `engines/qfn/src/kernels/cuda/fused_gr.cu:1627-1631`); hc is ~24 % of a T4 stage (the plan's profile);
  it is measured +2.5-4 % decode on an R9700 (KL 0.0003-0.0010 over the noise floor) and +9.5 % decode on
  Strix Halo, and on by default for Qwen4 on every card - but off on CUDA (`native_dense.cpp:58-105`, the
  `#else return false`). Avalon's independent measurement of the same byte cut (their hc_ffn BF16->Q8_0):
  -1.5 % step on a 7900 XT, -2.4..-4.8 % on a 6800 XT (README:387-393).
- **Steps**: (1) card A/B on mangonel: Flash-Next UD-Q4_K_XL, `SAGUARO_HC_Q8=1` vs unset, decode tok/s at
  1/2/4 chats + the start-log line, greedy answers vs the bf16 read on a fixed text set (the KL gate: within
  the R9700 band, 0.0003-0.0010, or better); (2) the same on Paul's P40; (3) note the layer-split shape:
  the single-GPU skip path (`generate.cpp:4946-4950`) does not apply on a split - both copies stay resident,
  so the gain is decode traffic, not VRAM - measure it as-is; (4) if the gain holds (>= ~1 % decode) and the
  KL gate passes, flip the CUDA default in `hc_q8_env` (or a per-arch auto like gfx12's), else record the
  measurement in `docs/DIVERGENCE.md` and leave it opt-in.
- **Switch**: `SAGUARO_HC_Q8` (exists; `=0` keeps the bf16 read; the documented behaviour,
  `docs/SETTINGS.md:2732`). **Exactness**: no - near-tie answers can
  differ (the R9700/Strix Halo notes say so; the Qwen4 path is exact because the GGUF's Q8_0 IS the model's
  weights). **Tests**: none new; the existing load-gate and the card A/B's KL gate decide. **Manager owes**:
  the two card runs and the KL gate. **Attach as ref/**: none needed (mechanism in-tree); Avalon's note is
  `ref/avalon/README.md:387-393`.
- **Risk**: low. The mechanism has run on two AMD card families; the CUDA path is the same kernels (the Q8
  read is backend-general, `fused_gr.cu:1627+`).

### BRIEF 2 - the DFlash2 drafter's GEMM+epilogue fusion (Avalon 4961baf)

- **Why**: our DFlash2 runs each GEMM and its following elementwise step as separate launches
  (`engines/qfn/src/kernels/cuda/dflash2.cu:289,358` gemm; `:460` conv_quant; `:522` norm_rope_qk; `:546`
  kv_ring; `:568` swiglu_quant); Avalon fuses each pair in one launch with the "last block runs the epilogue"
  counter (`ref/avalon/ggml/src/ggml-cuda/dflash2-kernels.cu:2403-2591`: `df2_fuse_row` - the gemm row's
  arithmetic verbatim, `df2_fuse_last` - the counter, `df2_gemm_conv_quant_kernel`,
  `df2_gemm_qkv_norm_rope_kernel`, the kv_ring variant), bitwise the unfused pair, after Strata-rdna3's
  q4dfuse (nicejunjie 25c78ed, MIT - Avalon's own credit line, :2403-2404). The drafter round is launch-bound
  on our cards; the counter pattern is already ours (`src/ds4/ds4_kernels.cu:529-559`, reused by the hc-fuse
  branch's `gr_up_router_kernel`).
- **Steps**: (1) attach the ref files (below); (2) port the three fused kernels into `dflash2.cu` against our
  `gemm8_kernel`/`gemm4_kernel` row code (our GEMM family is the same shape - the port keeps OUR row arithmetic
  and adds the counter + epilogue bodies, as Avalon keeps theirs); (3) wire into the drafter's round loop
  (`engines/qfn/src/core/dflash2.cpp`) behind `SAGUARO_DF2_FUSE=1`, default off; graph-replay safety: the
  counter self-zeros (Avalon's `df2_fuse_last` does; ours must too - the hc-fuse branch's
  `hc_router_fuse_check` is the template); (4) the parity test: the CPU double-precision mirror discipline of
  `hc_router_fuse_test` (99770deb6e) - bitwise against the unfused launches on both shapes (Flash-Next and
  Qwen4), the wrong-readings-must-differ check; (5) the card A/B rides the pending DFlash2 Qwen4 A/B
  (`CHANGELOG.md:353-354`: acceptance, VRAM - still owed) plus a draft-round-ms figure; default only if
  bitwise and faster.
- **Switch**: `SAGUARO_DF2_FUSE` (new, default off). **Exactness**: yes, bitwise (their claim; our parity
  test pins it - the epilogue reads other blocks' rows, so the counter's fence/acquire ordering is the one
  thing that must be right). **Tests**: the parity test (CPU) + the card check at Verifier::init if the
  house way wants one (the hc-fuse branch's `hc_router_fuse_check` precedent). **Manager owes**: the card
  A/B (round ms + the DFlash2 acceptance/VRAM run it rides). **Attach as ref/**:
  `ref/avalon/ggml/src/ggml-cuda/dflash2-kernels.cu` (:2403-2591), `dflash2-kernels.cuh`, `dflash2.cuh`;
  credit Avalon (MIT) in the ported code, noting Strata-rdna3's q4dfuse as the idea's source (Avalon's credit).
- **Risk**: medium-low. The kernels are small; the counter pattern is proven in our tree; the scope is
  contained (DFlash2 runs only when chosen - MTP stays the default drafter).

### BRIEF 3 - the kernel-memory tune + never-swap scope (Avalon 13b0ad7)

- **Why**: kernel memory compaction moves the pages of registered/pinned expert memory and the driver stops
  the GPU until it remaps them - 0.5-2.5 s stalls mid-token (Avalon README:225-230; their tune:
  `vm.compaction_proactiveness=0`, `vm.watermark_boost_factor=0`, `vm.watermark_scale_factor=30`, plus the
  server in a systemd scope that never swaps; measured: no GPU stall over 10 servers at 64, 32 and 16 GB).
  Our hosts pin expert RAM (the RAM tier, `cudaHostAlloc`/`hipHostRegister`; `docs/SETUP.md:284`'s
  `LimitMEMLOCK=infinity` is the memlock half only) - the same exposure, and mortar is a gaming PC where
  other apps' allocations invite compaction.
- **Steps**: (1) setup gains an opt-in write of the three sysctls (the `AVALON_TUNE=1` shape: once, to
  `/etc/sysctl.d/`, sudo - `saguaro.py`'s setup, beside the memlock check; `tools/test_setup_memlock.py`
  extends to pin it); (2) the systemd unit in `docs/SETUP.md` gains the never-swap scope option (the
  Avalon launcher's shape); (3) `docs/TROUBLESHOOTING.md` gains the stall symptom and the two fixes.
- **Switch**: a setup question / `--tune-memory` (new, opt-in like `AVALON_TUNE`). **Exactness**: n/a
  (system config; no tokens move). **Tests**: `tools/test_setup_memlock.py` extended (the house pattern).
  **Manager owes**: on mortar, a long-session look for the stall symptom with the tune on (Avalon's
  measurement is the reference; reproduction is not guaranteed - the stalls are rare). **Attach as ref/**:
  `ref/avalon/README.md:225-230`, `ref/avalon/install.sh` (the tune block). Credit Avalon (MIT) for the
  sysctl set in the docs' citation.
- **Risk**: very low. Opt-in; the sysctls are the documented AMD-recommended shape Avalon measured.

### BRIEF 4 - the prefill's expert down: FP16 rows first, the summed down behind a gate (Avalon b7d8f5a et al.)

- **Why**: our prefill keeps the unweighted down rows as FP32 `Dm` (T x K x N, `engines/qfn/src/prefill/prefill.cpp:1948`)
  and weights+sums them in a separate combine (`:6133-6135`); at T=9536 on Qwen4 that is ~626 MB of transient
  VRAM competing with the expert cache on 16 GB cards. Avalon's summed down (`ggml_mul_mat_id_sum`,
  `ref/avalon/ggml/src/ggml.c:3511-3545`; the use site and its gates, `ref/avalon/src/llama-graph.cpp:2533-2585`;
  the summed MMQ variant, `ggml/src/ggml-cuda/mmq.cuh` + `moe-weighted-reduction.cu`; first-product-store
  instead of zeroing, 3370955; every MMQ type, b8eb909) removed the [n_embd, K, n_tokens] product: their
  compute buffer 2636->2180 MiB at -ub 9536 and 19k prefill +1-3 %, with a KLD that came out BETTER than
  the unfused path's ("rounding only", llama-graph.cpp:2536-2538). Their FP16 down rows (f0ba896) are the
  cheaper half of the same saving.
- **Steps**: (1) measure `Dm`'s share of the prefill's transient allocation on mortar (the Alloc/take budget,
  `prefill.cpp:1943-1967`) and the expert-cache slots it costs; (2) FP16 `Dm` + the combine reading FP16 rows
  (the peer path's FP16 sums are the precedent, `prefill.cpp:845-847, 2696-2697`) behind `SAGUARO_PF_DM_F16=1`,
  with the parity/quality gate (top-1 agreement + KL against the FP32 path on our packs - the
  `SAGUARO_PF_FUSED_SM75` precedent, `CHANGELOG.md:352`: numerics-changing, opt-in, the card A/B decides);
  (3) the summed-down variant ONLY if (2)'s measurement shows the rows are still the binding cost: a down MMQ
  that accumulates the weighted sum per token (Avalon's weighted-atomic-add shape, e09e775/3370955 - note it
  is run-varying in the last bits, which our parity culture must weigh; their answer: the KLD says rounding
  only); (4) the card A/B: prefill tok/s at 8K/32K + the cache-slot delta on mortar, the KL gate.
- **Switch**: `SAGUARO_PF_DM_F16` (new, default off); the summed variant, if ever, `SAGUARO_PF_DOWN_SUM`.
  **Exactness**: no - FP16 rows round (their class of number: KLD within the fusion's own rounding); the
  atomic variant is run-varying. **Tests**: the quality gate above; `mmq_qwen4_parity.cpp`'s discipline for
  whatever kernel changes. **Manager owes**: the mortar measurement and the card A/B. **Attach as ref/**:
  `ref/avalon/ggml/src/ggml.c` (:3511-3545), `ref/avalon/src/llama-graph.cpp` (:2533-2585),
  `ref/avalon/ggml/src/ggml-cuda/mmq.cuh` (the summed variant), `moe-weighted-reduction.cu`; credit Avalon
  (MIT).
- **Risk**: medium. The VRAM relief is real on 16 GB cards but the numerics change needs the house quality
  gate; on mangonel (all experts in VRAM, 64 GB) the gain is prefill speed only - measure before porting the
  harder half.

### BRIEF 5 - the prompt hc fusions for sub-sm_80 CUDA (Avalon 367cf8b, e681cfd, 3d5aa1f, b6a13cc, 36f8855)

- **Why**: our prompt path's up+mix fusion (`SAGUARO_HC_UPMIX`, `gr_upmix`) is sm_80+/gfx11 only
  (`engines/qfn/src/prefill/prefill.cpp:498-500`) - on the T4 the prompt's hyper-connection up projection and
  mix run as two launches (`bf16_proj` + `gr_mix_r`, `prefill.cpp:4417,4423`), while Avalon fuses the prompt
  boundary on
  NVIDIA (36f8855's gate+mix on FP16 tensor cores, opt-in; 367cf8b's hc_combine + the next half's grouped norm
  in one kernel; e681cfd's hc pre/post with the residual read once, prefill +1.5 %; 3d5aa1f/b6a13cc's inject
  computed in the hc norm with the activation image written by its producer). Their reference kernels:
  `ref/avalon/ggml/src/ggml-cuda/qwen4-hc.cu` (K1/K2/K3, the K1+K2 single kernel at :462-560, the launch
  bounds at :248-250/:712-714).
- **Steps**: (0) FIRST check the per-arch kernel tables work (`ref/DESIGN-per-arch-kernels.md`, other
  worktree): if it owns the prompt kernels' per-arch map, this brief folds into it and stops being separate;
  (1) an sm_75 `gr_upmix` variant (the existing kernel's shape at sm_75's register/shared budget - the
  `gr_up75_kernel` precedent in the decode read, `fused_gr.cu:449-456`, is the template), behind the existing
  `SAGUARO_HC_UPMIX` switch's card gate; (2) the parity pin (`SAGUARO_HC_UPMIX_CHECK`'s comparison shape,
  `prefill.cpp:4394-4417` - rel RMS + max |diff| against the default pair, the gr_parity discipline);
  (3) the card A/B on mangonel: prefill tok/s at 8K/32K reads, `SAGUARO_PF_SWITCH_MIN_T`'s rounding-level
  gate as the safety; (4) only if (1) measures flat on the T4, take Avalon's combine+norm fusion (367cf8b's
  shape) as the next step - it is a bigger change to the prompt path's node order.
- **Switch**: `SAGUARO_HC_UPMIX` (exists; the card gate extends). **Exactness**: yes if parity-pinned
  (the sm_80+ variant is bitwise the default pair's - `prefill.cpp:498-500`; the sm_75 one must be too, or
  the switch stays per-arch as the sm_80+ one is). **Tests**: the CHECK comparison + the card A/B.
  **Manager owes**: the mangonel prefill A/B. **Attach as ref/**: `ref/avalon/ggml/src/ggml-cuda/qwen4-hc.cu`
  (+ `.cuh`), `ref/avalon/ggml/src/ggml-cuda/dsv4-hc.cu`; credit Avalon (MIT).
- **Risk**: medium. The decode-side fusion work (the hc-fuse branch) owns the shared kernel family; this is
  the prompt side only, and step (0) may absorb it.

## 7. GPU work owed to the manager (nothing run here - no GPU, no engine, no nvidia-smi)

1. BRIEF 1: the `SAGUARO_HC_Q8` Flash-Next A/B on mangonel (4x T4) and Paul (P40) - decode tok/s 1/2/4 chats,
   the KL gate vs the bf16 read, the start-log line.
2. BRIEF 2: the DFlash2 fusion's card parity + draft-round A/B, riding the pending Qwen4 DFlash2 A/B
   (`CHANGELOG.md:353-354`: acceptance, VRAM, the HIP compile owed there).
3. BRIEF 3: the stall-reproduction look on mortar with the tune on (optional; the symptom is rare).
4. BRIEF 4: the mortar `Dm` measurement + the FP16-rows card A/B (prefill tok/s, cache slots, KL gate).
5. BRIEF 5: the mangonel prompt-upmix prefill A/B (after step (0)'s check).
6. The hc-fuse branch's owed HIP compile (noted there; Avalon's 8de3d52 spill guard is a review input for it).
7. `SAGUARO_SPEC_COST`'s default decision (the existing A/B arm, §3.3 - not Avalon-derived, but their
   default-on is the reference point the manager's run settles).
8. The gfx1201 prompt-kernel tuning questions (§3.6, §3.7, §3.11) belong to the per-arch kernel tables work;
   Avalon's gfx1100-tuned kernels (moe-f16, gdn-wmma, the QSA pair attention) are the reference set.

## 8. Open questions

1. **mangonel's live Qwen4 figures** (the plan's 79 / 133 / 176 tok/s at 1/2/4 chats) against the in-tree
   92 one-chat (1.3.0, `docs/TUNING.md:81`) and the 2x-T4 row's "1/2/4 at once 57.2/58.9/68.7"
   (`docs/BENCHMARKS.md:38`): which harness produced which? The 4-card 1-chat below the 2-card figure is
   consistent with the EP design's capacity-not-bandwidth finding; the 2.2x four-chat scaling against that
   row's 1.2x is not (`DESIGN-qwen4-ep.md` §1.7 raises the same).
2. **mortar's "beta engine" 113.0 vs v1.3.2-rc1's 108.6** (`docs/SPEEDS.md:11`): the cell attributes most of
   it to the Dec 7 MTP (105.0 with the built-in older MTP) - confirmed, or is some of it the engine?
3. **Why is `SAGUARO_HC_Q8` off on CUDA for Flash-Next?** The code gives no reason (`native_dense.cpp:58-105`);
   the R9700/Strix Halo measurements suggest the default could flip after BRIEF 1's gate, but if a quality or
   correctness issue was found on a CUDA card, the record should say so (DIVERGENCE has no entry).
4. **Avalon's Qwen4 tail-skip default-off** (`ref/avalon/src/models/qwen4exp.cpp:281-290`, fb46c1c) against
   our default-on-with-gates: their reason is not stated beyond "every token computes all its experts"; our
   #1884 note (the skip costs draft acceptance 70.1->68.2 % when nearly all experts are cached) is the same
   phenomenon - worth one line in DIVERGENCE so the two policies are visibly the same trade-off.
5. **Their CPU-expert cost term vs our measured cost**: `draft_len_rule`'s `cexp * m` prices the step's CPU
   experts analytically; `SAGUARO_SPEC_COST` measures the round time that includes them. On mortar's RAM-tier
   runs, does the analytic term add anything at cold start (before the cost EMA has samples) - i.e. is their
   G0-style prior shape worth borrowing for `seed_costs`?
6. **The per-arch kernel tables' scope**: BRIEF 5 and the gfx1201 prompt tuning must fold into
   `ref/DESIGN-per-arch-kernels.md` (other worktree) if it owns prompt kernels - its admission bar
   (`DESIGN-qwen4-ep.md:651` citing :56-57) is the one to honour.
7. **The R9700 comparison** (Avalon 86.6 t/s Flash-Next on 32 GB vs our ~40 on mortar's 16 GB): how much is
   VRAM capacity (cache hits) and how much kernel tuning? No 32 GB gfx1201 card in the fleet to settle it.
8. **Which of our Qwen4 quants store hc_ffn as Q8_0**: our loader reads the GGUF's Q8_0 hc rows on every card
   for Qwen4 (`native_dense.cpp:59-61`), and our synthetic tool writes hc_ffn down/up as Q8_0
   (`tools/qwen4/make_synthetic.py:172`) - but Avalon says the published GGUFs kept hc_ffn in BF16 until
   Dec 14 (README:387-390). A `tools/gguf_reader.py` type audit of each shipped quant (UD-Q4_K_XL down the
   ladder, ggml-org's Q8_0) settles which files actually take the Q8 hc path; any BF16-held file is a
   conversion job (the load-time quantize path, `native_dense.cpp:481-510`, or a converted file) for
   Avalon's -1.5..-4.8 % step.
9. **The registration-in-place trick** (Avalon's experts read O_DIRECT into owned RAM at registered addresses,
   no staging buffer, `README.md:79-93`): our RAM tier pins complements but the AMD path's staging behaviour
   was not audited here - a micro-gain candidate on mortar, folded into any future AMD expert-kernel work.

## 9. Housekeeping

- **What changed**: this report only. No code, no docs, no tests, no switches touched (the plan: "STUDY,
  ranked list; no engine code"). `PLAN-up-avalon.md` and `ref/avalon/`, `ref/avalon-log.txt` stay untracked
  (the shared `info/exclude` names them; the house way - the plan's ref copies were never tracked in
  int-1310d either). This report is committed force-added past the exclude that names it, the
  REPORT-int-1310d.md precedent (47e250a4d7).
- **Files**: `REPORT-up-avalon.md` (new). Nothing else.
- **Tests run**: none - a study job changes no code, and the plan names no test module. Every file:line cited
  above was read in this tree (or in the named branch / `ref/avalon/`) while writing; the queued branches were
  read via `git log`/`git show` without checking them out.
- **GPU**: none used, none run; no engine built or run; no nvidia-smi. The manager's list is §7.
- **Constraints observed**: worktree-only (no path outside it; `scratch/` empty - nothing needed it); relative
  paths only; no `cd`, no `git stash`, no `git add -A`; one commit for the single deliverable (the plan has no
  numbered steps); no sub-agents; no questions asked; `serve/qfn_engine.py` untouched.