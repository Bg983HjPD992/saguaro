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
## 2. How DS4's expert parallel works

`SAGUARO_DS4_EP=1`, default off, on mangonel's 4x T4 since 12-03: decode solo 12 -> 23 tok/s, 2 chats
15.7 -> 26.4, 4 chats 16.9 -> 31, a 32K read ~5 % slower (CHANGELOG.md:575-577,
docs/SETTINGS.md:1053). The arithmetic that is shared with the tests lives in src/ds4/ds4_ep.hpp
(pairs, the share's limit, the pool's greedy pick, the swappability rule - CPU only,
tests/ds4_ep_test.cpp); the machinery is in src/ds4/ds4_model.cu and src/ds4/ds4_kernels.cu.

### 2.1 What it is, in one sentence

**Each paired card keeps a pool of its partner's layers' hottest CPU-lane experts; in decode the
partner computes those picks on a stream of its own and the owner adds the partial after its own sum**
(src/ds4/ds4_model.cu:2131-2133). The experts stay *the owner's* everywhere else - RAM copy, prompt
path, host-routed path - and only decode's async routing hands them over (ds4_model.cu:18254-18262).

### 2.2 Placement

`ep_reserve` (ds4_model.cu:18265-18345), called at load before the expert placement (:5845):

- **What it refuses** (:18276-18285): the helper GPU, `DS4_TP_GGUF_UNEVEN`, `DS4_RECENT` (or
  `DS4_LAND`'s 32 on a GGUF), a non-GGUF pack, and **sync decode / `DS4_ASYNC_T < 16` - "EP runs on
  async windows only"**. The live features it runs beside (the reader, borrow + lend shadow /
  FAT_LENT, elastic take, prefetch, read help, the expert cache's swaps) are named in one INFO line
  (:18287-18293).
- **The pairs** (`SAGUARO_DS4_EP_PAIRS`, default `0:1,2:3`, CUDA ids): `ep_parse_pairs`
  (ds4_ep.hpp:27-54) - each pair two different layer devices, each device in exactly one pair. The
  pair is the unit of trust: the exchange stays inside a socket pair where P2P works.
- **The pool's room** (`SAGUARO_DS4_EP_SHARE`, default 0.5, allowed 0.05..0.95 - `ep_share_ok`,
  ds4_ep.hpp:17-21): each paired card takes `share * (free - keep_b) * vram_experts` bytes, 256-byte
  aligned, **out of its own expert room** (ds4_model.cu:18328-18337). So the partner's experts
  displace the owner's own - this is a re-partition of a fixed room, not an addition.
- One load-time consequence is recorded as a comment (:18339): `xfer_wait1(true)`, because "a
  partner's 64-block hand-off spin kept its EP kernels off the card: the hang of 11-15".

`ep_select` (ds4_model.cu:18348-18385), after `place_experts`: for each card with an owner, collect
the owner's split layers' experts that are **not in the owner's VRAM** (`l.slot[e] < 0` - the
CPU-lane ones), each with the routing profile's share of its layer and its blob's bytes;
`ep_select_pool` (ds4_ep.hpp:66-76) sorts by share descending (stable, ties in candidate order) and
takes greedily while they fit - one too big for the pool does not stop the scan. Each taken expert is
tagged on the owner's layer (`l.ep_at[e]`, `l.ep_dev`, :18369-18375). The INFO line reports the
outcome in the only terms that matter: of a token's picks in those layers, how many stay in the
owner's VRAM, how many go to the partner, how many are left on the CPU lane (:18378-18382).

`ep_layer` (ds4_model.cu:18263) restricts this to the plain routed layers: not MTP, one module,
MXFP4, one class.

### 2.3 The exchange

`ep_open` (ds4_model.cu:18389-18440) sets up three **host-mapped** buffers - `hmap` is NUMA-aware with
a `cudaHostAllocMapped | cudaHostAllocPortable` fallback (ds4_model.cu:3350-3360):

| buffer | size | carries |
|---|---|---|
| `ep_flags` | `2*kRing + 32` words | `[kRing]` took, `[kRing]` answered (the seq), then quit |
| `ep_res` | `kRing * kWin * dim` floats | **the partner's weighted sum, a token's picks** |
| `ep_abort` | `kRing` words | a take's release (its slot's job will not be published) |

with `kRing = 64`, `kWin = 16`, `kPicks = 8` (ds4_kernels.cuh:398, :22-23). Per holder: a
high-priority non-blocking stream and scratch (`plan`, `w`, `x`, `h`, `hw`, `part`, the group tables,
ds4_model.cu:18401-18410). On the owner's layer, the device table entry of a held expert becomes
`kEpTag = 1` (ds4_model.cu:18428) - "plan entry 0, not the CPU lane's (no answer waited for on its
account), the token's x published for the partner" (ds4_kernels.cuh:427-429) - and the owner's own
`vram_tab` is checked to hold nothing for it (:18420-18427).

One window's hand-off, per split layer:

1. **The owner publishes the request.** The router writes the window's `Req` slot in host-mapped
   memory - `seq`, `T`, `ids[kWin][kPicks]`, `w[kWin][kPicks]`, and `x[kWin][kMaxDim]`
   (ds4_kernels.cuh:401-413) - and raises `seq`.
2. **The partner's take** (`helper_take_kernel`, ds4_kernels.cu:3605-3638, launched by `ep_enqueue`
   at ds4_model.cu:18448): one block of 256 threads on the holder's stream. Thread 0 spins on the
   host-mapped `req->seq` until it reaches this window's `sq` (or `quit`), then `__threadfence_system`;
   the block reads `r->ids[t][i]`, `r->w[t][i]` and `r->x[j]` **from host-mapped memory**, resolves
   each pick through its own table (`plan[j] = tab[e]`, `w[j]`), copies `x`, and raises `ack = seq`.
3. **The partner computes.** `gf::moe_win_group` + `gg::win_experts` for the grouped window path, or
   `moe_gate_up` / `moe_down` per token for T == 1 (ds4_model.cu:18455-18490), writing the weighted
   sum into `ep_res + slot*kWin*dim` - host-mapped memory the owner will read over PCIe.
4. **The partner answers.** `signal_seq(ep_flags + kRing + slot, sq, P.st)` - always, "the owner waits
   for it" (ds4_model.cu:18496; ds4_kernels.cu:3641-3644, :4428-4431).
5. **The owner adds.** In the layer step, after `win_experts` has summed the owner's own picks:
   `ep_add(d.moe_out, ep_res + slot*kWin*D, T*D, ep_flags + kRing + slot, sq, s)`
   (ds4_model.cu:28229-28230) - spin on the answered word, then `out[i] += add[i]`
   (ds4_kernels.cu:3586-3592, :4432-4435).

### 2.4 Scheduling, sync, and what it costs per token

`ep_window(T, wplan)` (ds4_model.cu:18516-18528) is called once per window from `forward`
(**:25449**) and from the pipelined path (**:28805**), *before* the window's layers run: every split
layer's job is pushed onto `ep_q` in layer order under `ep_mu`, and `ep_loop`'s thread (:18499-18514)
pops them in order and enqueues them on the holder's stream. **The partner runs ahead of the owner,
layer by layer, on its own stream; the owner only blocks at `ep_add`.** A window that fails after
`ep_window` releases its unreached layers' takes (`ep_abort`, waited for up to 2 s) so the next
window's takes are not queued behind a take that waits for good (:18532-18550, called at :25457,
:25461, :28812). `SAGUARO_DS4_EP_DEBUG=1` adds a stall watcher naming the oldest unanswered job
(:18553 onward).

Per split layer per window the sync points are therefore **two host round trips, both through system
RAM**: the partner's spin on `req->seq`, and the owner's spin on `ep_flags[kRing + slot]`. Per token:

| what transfers | bytes |
|---|---|
| owner -> partner: the window's `x` for the split layers | `2 * T * dim * 4` (write + read, host-mapped) |
| partner -> owner: the weighted partial | (in the row above) |
| the flags | 2 words per layer |

The counters prove it was used: every 16384 requests of the split layers, the INFO line says what
share of their picks went to the partner, to the CPU lane, stayed in the owner's VRAM, plus the jobs
enqueued and the takes released (ds4_model.cu:19010-19022).

### 2.5 What transfers, and why it won +92 % there - and what does not carry over

**What transfers is small and the saving is large, because the thing moved was not a GPU read.**
DS4's experts are MXFP4 and mostly *not* in VRAM: they are CPU-lane experts, read from RAM or the
pack and computed by the AVX pool. EP moved the hottest of them onto the partner's GPU, so a pick
that cost a CPU-lane row cost a 320 GB/s GPU read instead. The exchange - `2 * T * dim * 4` bytes per
split layer through host RAM, plus two spins - is cheap next to that. Hence 12 -> 23 tok/s solo.

**The premise does not hold for Qwen4 on mangonel.** On 4x T4 with UD-Q4_K_XL every expert is in
VRAM (docs/MODELS.md:421 - the fit table's 4x T4 column says `VRAM`; docs/BENCHMARKS.md:38 says
"every expert in VRAM" for the 2x T4 run of the same model). There is no CPU lane to move work off.
A Qwen4 EP would move work *between GPUs*, and the exchange would be paid against a saving that is
only the expert share of the bytes - about a third (§3.0). That is the whole difference between the
two engines, and it is why §3's estimates are modest where DS4's was +92 %.

Two more DS4 facts worth carrying:

- **EP is a decode-only, async-window-only mode.** It refuses sync decode and short async windows
  (ds4_model.cu:18282). Qwen4's equivalent gate would be the same: a window of one token pays the
  exchange per token with no amortisation.
- **Its exactness claim is narrow.** `ep_check` (ds4_model.cu:18594-18670) verifies that a window's
  token 0 equals the token path's bit for bit, and that `ep_add` is exact (`1.0 + partial`); it does
  not claim the whole window equals the unsplit run's, and it cannot - the partner's picks form their
  own group, added after the owner's sum, so the MoE sum's *grouping* changes. §4.2 says what Qwen4
  can do better than that.

---
