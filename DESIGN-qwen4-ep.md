# DESIGN-qwen4-ep - expert-parallel decode for Qwen4-35B-A3B on engines/qfn (DESIGN ONLY, no code)

PLAN-plan-qwen4-ep.md on the current tree: this is the design, nothing else. No file under `src/`,
`engines/`, `serve/`, `tools/` or `tests/` is touched, and no switch is added. Every claim below carries a
`file:line`; the numbers in §3 are arithmetic on the geometry and the measured figures, labelled as
estimates where they are estimates.

The question: Qwen4-35B-A3B runs today as a **layer split** over mangonel's 4x Tesla T4
(`--layer-split 11,22,33`, docs/TUNING.md:79), so per token one card works and three wait, and decode
uses one card's 320 GB/s (ref/TOPOLOGY.md:3, ref/DESIGN-per-arch-kernels.md:14). DeepSeek's
expert-parallel (`SAGUARO_DS4_EP`, src/ds4/ds4_ep.hpp) gave +92 % decode on the same four cards
(CHANGELOG.md:575-577). Can the QFN engine do the same, and is it worth it?

**The short answer, before the detail (§3.5, §4):** the mechanism exists half-built - the QFN engine
already has a cross-card expert-compute path (`kind == 2`, the peer tier,
engines/qfn/src/core/expert_source.cpp:5683 + engines/qfn/src/core/peer_experts.cpp:248) that is
*refused* beside a layer split (engines/qfn/src/program/generate.cpp:4469-4474). Lifting that refusal
and re-dividing the experts is a real change with a real ceiling - but the ceiling is low, because
**the routed experts are only about 35 % of what a token reads, and the engine's own multi-chat
scaling says decode here is not bandwidth-bound at all.** DS4's +92 % came from moving work *off the
CPU lane onto a GPU*; Qwen4 on 4x T4 has no CPU lane to move work off (every expert is in VRAM,
docs/MODELS.md:421). A Qwen4 EP would move work *between GPUs* and pay PCIe for it.

Recommendation (§4): measure the split first (§5), then build **pair EP, row-level, bit-exact** behind
`SAGUARO_QFN_EP` as a bounded experiment - not 4-way EP across the QPI, and not TP yet.

---

## 1. How the QFN decode step runs a layer today across the split

### 1.1 The stages, and what each one owns

`--layer-split K[,K2..]` (parsed at engines/qfn/src/program/generate.cpp:3617, validated at
:4022-4074) cuts the 40 layers into `n_stages` contiguous ranges. `K` is the FIRST LAYER of each later
card, not a count (:4064-4068), so mangonel's `11,22,33` gives stages `[0,11) [11,22) [22,33) [33,40)`
- the same cut the compiled config ships (docs/TUNING.md:79, tools/test_setup_qwen4.py:269) and the
cut `engines/qfn/src/prefill/tap_split_test.cpp:18-19` pins.

Each stage is a `GpuStage` (engines/qfn/src/program/generate.cpp:1944-1968): its device, its
`WeightTable` (the tensors of ITS layers only), its `SessionState` (the K/V, the GDN recurrence, the
PLE history of its layers), its own `cudaStream_t`, its own `ExpertCache` (the VRAM expert tier) and
its own `Verifier`. Stage 0 is the primary (`dev0`, :12074); stages 1..n-1 are the `--split-device`
cards (:4040-4044).

The verifiers are chained: `stage_ver(st).set_next(&stage_ver(st + 1), &split_drive)`
(engines/qfn/src/program/generate.cpp:12287), and each is told its layer range and its two hand-off
buffers (:12231-12243, `Verifier::set_stage` at engines/qfn/include/strata/core/verify.hpp:202-205).
One `SplitDrive` (generate.cpp:1696-1706) is shared by every stage so the expert counters, the GPU
plan sink, the expert cache and the PCIe share are the ones of the stage that runs the layer
(`drive_pool_split`, :1766-1785, picks the stage by `layer` and re-points the base `Drive` at it).

### 1.2 One window, layer by layer

`Verifier::run(T, tokens, pos0, pool, user, out, err)` (engines/qfn/src/core/verify.cpp:3658) is the
whole decode step. It:

1. captures (or reuses) a CUDA graph for this `T` on this stage's device (:3693-3704);
2. stages the inputs - and for a stage that does not start at layer 0, **takes the previous stage's
   residual instead of the embeddings** (:1506-1513, `hand_in_`);
3. launches the graph (:3755-3785);
4. serves the layers whose doorbells have rung, calling the CPU expert pool per layer
   (:3920-3925, `pool(user, h_x_ + tb*n_embd, h_ids_ + tb*k, n, k, h_ymiss_ + ..., l)`);
5. for the last stage, runs the head and samples (:4030-4065); for an earlier stage, **writes the
   hand-off and recurses into the next stage** (:2807-2817 writes it, :4026-4029 calls
   `next_->run(...)`).

The window graph itself runs the stage's layers in order; the per-layer stages are stamped for
profiling under `SAGUARO_VERIFY_PROFILE=1` (verify.cpp:1165, the names at :675-678: `pre`,
`hc-read0`, `qkv gemv`, `conv`, `ab`, `z`, `rec`, `kv-idx`, `k/v rope`, `kv append`, `q`,
`scores+topk`, `kv-resolve`, `attention`, `gate`, `out-proj`, `router+ring`, `shared`, `waitA`,
`VRAM hits`, `waitB`, `PCIe grp`, `waitCPU`, `combine`, `head`). **That is the instrument §5 asks
for** - it already separates the expert work (`VRAM hits`, `shared`, `combine`, `waitCPU`) from the
attention/dense work and from the host waits, per layer, per stage.

### 1.3 Who computes each routed pick

`expert_pool_dispatch_multi` (engines/qfn/src/core/expert_source.cpp:5537) decides, per window per
layer, and publishes a plan the graph reads. Each entry gets a `kind` (:5603):

| `kind` | meaning | where |
|---|---|---|
| `0` | the expert is in this card's VRAM tier | the GPU's grouped kernel |
| `1` | a miss the PCIe lane fetches | DMA into a staging slot, then the GPU |
| `2` | **the peer card computes it** | `PeerExperts::launch` (peer_experts.cpp:248) |
| `-1` | the CPU lane (RAM tier / the pack) | the CPU expert pool |
| `-2` / `-3` | tail-skipped / a dropped repeat | nothing |

`kind == 2` is set at expert_source.cpp:5683 when `d.peer->has(layer, expert)`. The peer
(engines/qfn/include/strata/core/peer_experts.hpp:1-17, engines/qfn/src/core/peer_experts.cpp:248-338)
is a **second card holding an adaptive expert tier**: it computes the entries with `kind == 2` with
the same kernels as the primary's hit path, from the same activations, and writes the per-expert
output ROWS back into the same mapped rows the primary's own hits fill - "an expert gives
bit-identical rows on either card" (peer_experts.hpp:11-12). The exchange is: `x` (n_tok x n_embd)
and the plan copied to the peer, `native_expert_grouped` run there, the rows scattered straight into
the host `out` rows (`SAGUARO_PEER_DIRECT`, peer_experts.cpp:300-312) or copied back and memcpy'd
(:316-337).

**This is the hook an EP design would use, and it is already refused beside a layer split:**

```
engines/qfn/src/program/generate.cpp:4469-4474
    if (o.peer_device >= 1 && (!o.layer_split.empty() || o.expert_cache_remote[0] > 0)) {
        "saguaro generate: --peer-device cannot be combined with --layer-split (use one or the other)"
```

The reason given (:4467-4468) is that the peer tier is "the second card's only user: a layer split or
a remote expert cache would put a second engine part (and a second copy of the same experts) on it".
That reason is about *capacity*, not about the arithmetic - and it is exactly the collision §3 has to
resolve.

Note also what the peer path does NOT do: it only runs on a native pack (peer_experts.cpp:306,
"only native packs are supported"), and its tier is filled from the routing profile at open and
swapped by `adapt` (peer_experts.hpp:69-73) - it is a *cache*, not a static re-partition.

### 1.4 The cross-card hand-off: where the per-token cost is

There is exactly one hand-off per stage boundary per window (the INFO line says so,
generate.cpp:12291-12293: "layers ..., one hand-off per window").

**What it holds.** `Verifier::handoff_floats(g) = hc*n_embd + n_embd + hc`
(engines/qfn/include/strata/core/verify.hpp:223). For Qwen4 (hc = 4, n_embd = 2048,
engines/qfn/include/strata/core/geometry.hpp:88-101 and the `hc = 4` default at geometry.hpp:50):

    4*2048 + 2048 + 4 = 10244 floats = 40976 B = 40.0 KiB per token per boundary

- the residual `R` (hc x n_embd), the last layer's pending write `bo` (n_embd) and the inject `hc`
  (verify.hpp:198-201);
- the next stage folds that write into its first read "exactly as the unsplit window does, **so the
  split is bit-exact**" (verify.hpp:199-200). **This is a property worth protecting** - §4.2.

**Where it lives.** generate.cpp:12140-12152: with `SAGUARO_SPLIT_OVERLAP=1` the buffers stay mapped
pinned host memory; otherwise `p2p_handoff` (:12085-12110) tries to put the buffer in the READER's
VRAM and have the writer copy over the peer link, falling back to host memory when
`cudaDeviceCanAccessPeer` says no. `SAGUARO_P2P_HANDOFF=1` is opt-in (:12069-12071). On mangonel the
topology decides: within a socket pair P2P reports OK, across pairs **QPI cannot route PCIe peer-to-peer
TLPs at all** (ref/TOPOLOGY.md:23-24). With the split on CUDA0/1/2/3 the three boundaries are
0->1 (P2P-able), 1->2 (host only), 2->3 (P2P-able).

**How it is ordered.** Two modes:

- *serial* (the default): the writing stage's stream is synchronised, then the next stage's graph is
  launched - verify.cpp:4005 (`cudaStreamSynchronize(cs_)`) then :4026-4029 (`next_->run`). One host
  sync per boundary per window.
- *overlapped* (`SAGUARO_SPLIT_OVERLAP=1`, generate.cpp:12128-12139, opt-in, "measured on 2x RX 7900
  XTX only"): the hand-off carries a ready word raised from the GPU (`handoff_publish`,
  verify.cpp:2809-2811) and the next stage's graph waits on it in-graph (`wait_handoff`,
  verify.cpp:1510); the next stage is staged and launched on a helper thread while this thread serves
  this stage's layers (verify.cpp:3814-3817, :3966-3977). `chain_overlap()` at verify.cpp:3466-3469
  is the gate. **Never measured on a T4** - that is a free A/B (§5).

**What it costs today.** 3 boundaries x 40.0 KiB = **120 KiB per token** of hand-off payload, plus 3
host syncs (or 3 flag waits) per window, plus the per-stage graph launch. At 92 tok/s that is 10.87 ms
per token for the whole 40-layer window, so the hand-off payload is ~1 % of the budget at PCIe 3.0
speeds - the hand-off is not the problem. The *syncs and launches* are, and §5 measures them.

### 1.5 MTP verify windows

Drafting is the model file's own MTP block (blk.40), built at load in ~5 s, `--spec 3 --spec-min-p
0.5` (docs/MODELS.md:459-466); ~89 % of drafts accepted (docs/TUNING.md:82). On a layer split the
drafter is bound to the LAST stage's weights and head (generate.cpp:12372,
`mtp.bind(..., last_st->wt, last_st ? &last_st->head : &native_head, ...)`), so the drafter's card is
also the stage that runs the head - which is why the shipped split gives the last card 7 layers and
not 11 (tools/test_setup_qwen4.py:269, "the head on the last card").

The window size: `int T = use_mtp ? S_mtp : 1` (generate.cpp:27963), cut down by `--spec-min-p`
(:27967-27970) - so **T is 1..4 on the shipped config**, and `kVerifyMaxT = 8`
(engines/qfn/include/strata/kernels/verify_kernels.hpp:22) is the hard cap (64 with
`SAGUARO_BURST_WIDE`, :29). The DMTP alternative (`--draft dmtp`) needs peer access on every boundary
and is refused without it (generate.cpp:12174-12182) - a second precedent that this box's QPI boundary
is a real constraint on cross-card designs.

**Why T matters for any EP design:** the expert weights are read ONCE per window whatever T is, so a
window's byte cost is T-independent while its token yield is ~1 + acceptance. Anything that costs per
*LAYER PER WINDOW* (a sync, a flag round trip, a launch) is amortised over T; anything that costs per
*token* is not. §3.1 carries this through.

### 1.6 Batched chats

A batch window holds S independent sequences, one token each: row s is slot s at its own position,
reading and writing slot s's own state, and "everything that is per row already (hyper-connections,
dense projections, router, shared expert, the routed experts on the GPU and the CPU, the head) runs
once over the S rows, **so the weights are read once per window for all the sequences**"
(engines/qfn/include/strata/core/verify.hpp:246-252). Launched per stage with
`batch_launch_rows(rows, S, hbase, tokens, pos, defer, err)` (generate.cpp:19389, declared at
verify.hpp:266-268), served per layer with the same pool callback (verify.cpp:5225), and polled by
`batch_poll` (:5257) so stage k can run group g while stage k+1 runs group g-1 (verify.hpp:259-261).
On a split the hand-off holds one row per slot (`set_handoff_rows`, generate.cpp:12234-12235,
verify.hpp:207).

So a batch window is arithmetically the same as a T = S verify window for every cost below: the same
weights once, the same per-layer syncs, S rows of payload.

### 1.7 What the 4x T4 run looks like today - and the one number that reframes the plan

Measured, 4x Tesla T4, UD-Q4_K_XL, clocks locked (CHANGELOG.md:701-703, docs/TUNING.md:81-83):

| | tokens/s |
|---|---|
| one chat, with drafting | **92** |
| 4 chats | +30 % over the earlier engine |
| 8 chats | +64 % over the earlier engine |

And on the same model, 2x T4 of the same machine, every expert in VRAM, MTP 90 % accepted
(docs/BENCHMARKS.md:38): **97.9 tok/s** one chat, and **"1 / 2 / 4 at once 57.2 / 58.9 / 68.7 total"**.

Two observations the design has to face:

1. **Four cards are slower than two** (92 against 97.9). A layer split buys capacity, not bandwidth -
   the cards run one after another - so going 2 -> 4 should be neutral at worst and is 6 % worse. The
   extra stage boundaries, graph launches and host syncs cost more than the extra cards gain.
2. **Four chats at once barely move the total** (57.2 -> 68.7, +20 %, on 2x T4). If decode were
   bandwidth-bound, a batch window of 4 would read the same expert weights once and yield ~4x the
   tokens for ~the same time. It yields 1.2x. **The 4x T4 decode is not bound by memory bandwidth.**
   It is bound by per-window cost: kernel launches, the attention/GDN work, the head, the sampling,
   the MTP draft, and the host's per-layer doorbell serving.

That second number is the most important fact in this document. An expert-parallel change is a
*bandwidth* lever. It cannot fix a cost it does not address. §3 still works every option through -
the plan asks for it, and the arithmetic is worth having - but §3.5 and §4.1 weight the estimates by
this.

---