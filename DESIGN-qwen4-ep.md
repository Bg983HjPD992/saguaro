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
and re-dividing the experts is a real change with a real ceiling - but the ceiling is low, for two
reasons. **The routed experts and the shared expert together are only about 35 % of what a token
reads** (§3.0), so two thirds stay on one card at a time however the experts are divided. And
**DS4's +92 % came from moving work *off the CPU lane onto a GPU***; Qwen4 on 4x T4 has no CPU lane
to move work off - every expert is in VRAM (docs/MODELS.md:421) - so a Qwen4 EP would move work
*between GPUs* and pay PCIe for it. A third reading of the recorded numbers (§1.7) suggests decode
here may not be bandwidth-bound at all, which would cap the gain near zero; §5 measures which.

Recommendation (§4): **measure the split first (§5) - it gates everything** - and only if the profile
says the experts are a third of the window, build **EP across all four cards, row-level and
bit-exact**, behind `SAGUARO_QFN_EP` as a bounded experiment. Not pair EP (worse than 4-way on bytes,
and it duplicates the dense work on power-capped cards), and not tensor parallel yet (a new kernel
family, a separate job).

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
0.5` (docs/MODELS.md:461-466); ~89 % of drafts accepted (docs/TUNING.md:84-85). On a layer split the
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
2. **The same line's own concurrency row reads "1 / 2 / 4 at once 57.2 / 58.9 / 68.7 total"** - 57.2
   for one chat against the 97.9 headline two numbers above it, and +20 % for four times the load. If
   that row is the same workload as the headline, decode here is **not** bound by memory bandwidth: a
   batch window of 4 reads the same expert weights once (verify.hpp:246-252) and should yield close
   to 4x the tokens for close to the same time. It yields 1.2x, which points at per-window cost -
   kernel launches, the attention/GDN work, the head, the sampling, the MTP draft, the host's
   per-layer doorbell serving. **But the two figures may well be different harnesses** (the row does
   not say), and §3.0 cannot tell them apart from the outside. This is open question 3.

That second reading, if it holds, is the most important fact in this document: an expert-parallel
change is a *bandwidth* lever and cannot fix a cost it does not address. §3 still works every option
through - the plan asks for it, and the arithmetic is worth having on its own - but §3.5 gives the
estimates under **both** readings and §4.1 makes the measurement the gate.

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
(:18555 onward).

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

## 3. The Qwen4 options

### 3.0 The bytes every option is judged on

Geometry (engines/qfn/include/strata/core/geometry.hpp:86-105): `n_embd` 2048, 40 layers, `hc` 4,
256 experts top 8, `n_ff` = `n_ff_shexp` = 512, one MTP block. The pack
(`tools/qwen4/models.json`, `models.35b-a3b`): 24,719,106,144 B of weights + 11,520,258,240 B of
n-gram table; 35 B parameters, 3 B active.

    one expert      3 * 2048 * 512            = 3,145,728 params
    all experts     40 * 256 * that           = 32.21 B params   (92 % of the model)
    shared expert   40 * that                 =  0.126 B
    average bpw     24.72 GB * 8 / 35 B       =  5.65            (docs/MODELS.md:404 says ~5.7)
    expert blob     3,145,728 * 5.65 / 8      =  2.22 MB
    all experts     32.21 B * 5.65 / 8        = 22.75 GB
    not experts     24.72 - 22.75 - 0.09      =  1.88 GB         (attention, GDN, norms, router,
                                                                  hyper-connections, embed + head)

Per token (the weights a window reads once, whatever T is - §1.5):

| | bytes | share | who can split it |
|---|---:|---:|---|
| routed experts, 8 of 256 x 40 layers | 710 MB | 31 % | **EP** |
| shared expert, 40 layers | 89 MB | 4 % | EP or TP |
| output head, 248320 x 2048 | 359 MB | 15 % | TP (vocab) |
| attention / GDN / norms / router / hc | ~1.16 GB | 50 % | TP only |
| **total** | **~2.32 GB** | | |

**The routed experts are about a third of what a token reads.** That single number caps every expert-
parallel option: even a free exchange leaves two thirds of the bytes on one card at a time.

Calibration. The 2x T4 run of this model with every expert in VRAM measures 97.9 tok/s
(docs/BENCHMARKS.md:38) -> 10.21 ms a token -> **227 GB/s effective, 71 % of the T4's 320 GB/s peak**
(ref/DESIGN-per-arch-kernels.md:14). The 4x T4 run at 92 tok/s (CHANGELOG.md:701) -> 10.87 ms ->
213 GB/s, 67 %. Both figures are used below as "the effective bandwidth per card that is working";
they are estimates fitted to two measurements, not measurements of a split.

A second fit, from the 2-cards-against-4 comparison of §1.7: if the 6 % gap between 97.9 and 92 is
real and is per stage boundary, each extra boundary costs ~0.33 ms - 3 % of a 10.87 ms token. The
hand-offs are therefore *not* the problem, and no EP design fixes them. (The gap is within run-to-run
spread; treat 0.33 ms as an upper bound.)

**The unknown that decides everything.** 92 tok/s is consistent with two very different windows:
a window of one token reading 2.32 GB at 213 GB/s (bandwidth-bound), or a window of ~3 tokens
reading the same 2.32 GB at 71 GB/s with the rest spent on launches, attention, the head, the
sampling and the MTP draft (overhead-bound). The available numbers cannot tell them apart, and the
two readings give different answers to this whole plan. **§5 is the measurement that separates
them; §3.5 gives both.**

### 3.1 (a) EP across all four - every card holds a quarter of every layer's experts

**Placement.** A static re-partition at load: each card holds 64 of every layer's 256 experts
(22.75 GB / 4 = 5.69 GB), chosen by the routing profile's heat exactly as DS4's `ep_select` chooses
from the CPU lane (src/ds4/ds4_model.cu:18348-18385) and `ep_select_pool` greedily fills
(src/ds4/ds4_ep.hpp:66-76). The dense stays where the layer split put it. The router is unchanged -
the same top-8 is picked, computed elsewhere.

**The exchange, per layer per window.** The owner publishes `x` (T x 2048 floats); each card computes
its experts' output rows and they are combined. Two forms:

| form | what crosses | per layer, T = 1 | per window (40 layers) | exact? |
|---|---|---:|---:|---|
| partial sum (DS4's) | each card's weighted partial, T x n_embd | 3 x 8 KiB in | 960 KiB | no - the MoE sum's grouping changes |
| **rows** (the peer path's) | each card's experts' output rows, ~2 x T x n_embd | 3 x 16 KiB in | 1.88 MiB | **yes** (§4.2) |

A ring reduce-scatter + all-gather over four cards moves `2 * (N-1)/N * S = 1.5 S` per card per layer
instead - 12 KiB at T = 1, 480 KiB a token - but only in the partial-sum form.

**Sync points.** Two per layer (publish, combine) = **80 per window**, independent of T. On the host
they are DS4's two spins (src/ds4/ds4_model.cu:18448 and :28230); on the QFN side they belong in the
captured window graph, beside `wait_handoff` (engines/qfn/src/core/verify.cpp:1510), so the host does
not pay them.

**P2P vs host on mangonel.** A 4-ring `0->1->2->3->0` crosses the QPI exactly twice - the minimum for
a ring spanning both sockets (ref/TOPOLOGY.md:26-27). Inside a pair P2P works (ref/TOPOLOGY.md:24);
across pairs **QPI cannot route PCIe peer-to-peer TLPs at all** (ref/TOPOLOGY.md:23). So two of the
four hops are host-memory at ~6 GB/s. DS4's answer to this is `SAGUARO_DS4_AR_P2P` - the group's
buffers in its first GPU's memory, reached by peer access - but it refuses unless every member's BAR1
is at least 1 GiB (docs/SETTINGS.md:1593). A T4 has no ReBAR, so its BAR1 is presumably the 256 MiB
window that note records for a card without one - **an inference from another vendor's card, not a
measurement of ours; open question 4.** If it holds, a cross-socket EP exchange on mangonel stays in
host memory. `SAGUARO_DS4_PEER_VMM` (docs/SETTINGS.md:1595, `cuMemCreate` + `cuMemSetAccess` granted
to the partner alone, which sidesteps the BAR1 aperture entirely) is the way round it and does not
exist in engines/qfn yet.

**VRAM / expert room.** None. 5.69 GB of experts per card is what the 11,22,33 split already puts on
cards 0-2 (11 layers x 256 x 2.22 MB = 6.25 GB) and *more* than card 3's 7 layers (3.98 GB). EP is a
re-partition of a fixed room, not an addition - unlike DS4, whose pool is taken out of the owner's own
expert room (src/ds4/ds4_model.cu:18328-18337). **Side benefit: it balances the four cards**, which
today's split does not (11/11/11/7 layers, and the last card also runs the head and the drafter).
The exchange buffers are DS4-sized and tiny: `ep_res` at 64 x 16 x 2048 x 4 = 8 MiB
(src/ds4/ds4_model.cu:18393-18396).

**What it costs.** The adaptive VRAM tier and the RAM tier stop being able to rebalance for the EP'd
layers - the partition is static. On 4x T4 with ~9 GB free a card that is neutral (everything fits);
on a tighter box it is a real loss and the switch must refuse.

**MTP verify and multi-chat.** The sync count is per layer per window, so a T = 4 verify window
amortises it 4x against T = 1, and a `--batch S` window amortises it Sx (§1.6). **EP's relative gain
grows with the window size** - it helps the drafted and the batched cases more than the plain one.
At `kVerifyWideMaxT` = 64 (engines/qfn/include/strata/kernels/verify_kernels.hpp:29) the wire is 64x
but the syncs are not, and the per-token exchange cost collapses.

**Estimate.** Bytes-equivalent 0.66 + 0.34/4 = **0.745** of today's window; exchange ~0.55 ms a
window (80 syncs at 5-7 us, plus 480 KiB of wire at 6-8 GB/s).

### 3.2 (b) Pair EP like DS4 - two pairs, the layer split between them, EP inside a pair

**Placement.** `SAGUARO_DS4_EP_PAIRS`'s shape exactly (src/ds4/ds4_ep.hpp:27-54, default `0:1,2:3`):
pair A (CUDA0, CUDA1) owns layers 0-19, pair B (CUDA2, CUDA3) owns 20-39. Inside a pair each card
holds half of every one of its pair's layers' experts. **No cross-socket traffic per layer** - the
plan's stated reason for this option, and it is real (ref/TOPOLOGY.md:23).

**The exchange.** A 2-way reduce inside a pair: `2 * (1/2) * S = S` per card per layer, 8 KiB at
T = 1, 320 KiB a token - a third of (a)'s wire, and every hop is P2P-able (ref/TOPOLOGY.md:24), so
~3 us a sync instead of ~6.

**The dense.** Both cards of a pair need every layer of the pair's attention, so it is **replicated**:
each card reads its half's 0.76 GB. No wall-time gain, 2x the VRAM, and - the part that matters on
this box - **2x the energy per token on cards that self-limit around 70 W** (ref/TOPOLOGY.md:4-5).
Today three of the four cards are idle during a token; this option puts two to work on the same
bytes.

**VRAM.** 5.69 GB of experts + 0.76 GB of replicated dense = 6.45 GB a card, against today's
6.25/3.98. Fits, barely, on a 16 GB T4 with the K/V and the buffers.

**MTP verify and multi-chat.** Same shape as (a): the syncs are per layer per window, amortised by T
and by S. But there are only 20 layers per half, so half the syncs of (a) - and no cross-socket hops.

**Estimate.** Bytes-equivalent 2 x (0.33 + 0.17/2) = **0.828** of today's window; exchange ~0.27 ms.
**Worse than (a) on bytes**, better on transport. The replicated dense is the reason: (b) pays for
the experts twice and gains nothing on the attention.

### 3.3 (c) TP of the attention and the shared parts

Split the dense across the cards instead of the experts: the QKV/O projections, the GDN recurrence,
the hyper-connection streams, the shared expert and the head, each card holding a slice. The routed
experts stay with the layer-split owner (no EP), or join the same group.

**The exchange.** Two all-reduces per layer - one after the attention block, one after the MoE block -
over the hyper-connection residual, `hc * n_embd` = 8192 floats = **32 KiB a token** (the hand-off's
own payload size, verify.hpp:223). A ring all-reduce over four: `1.5 * 32 KiB` = 48 KiB a card a
layer, **1.88 MiB a token**, and **80 syncs a window** - the same count as (a), at 1.5-4x the bytes.

**Why it is hard here, specifically.** Qwen4's dense is not a plain transformer block:
- 30 of the 40 layers are GDN (engines/qfn/include/strata/core/geometry.hpp:90-93), a *recurrence*
  whose state is per head - splitting it means splitting the state, and ref/DESIGN-per-arch-kernels.md:44
  fixes the recurrence in FP32 everywhere with the tensor-core form only where TCs exist "since it
  changes bits";
- the 10 QSA layers carry an indexer (`idx_q_heads` 4, `idx_key_dim` 128, `idx_top_k` 2048,
  geometry.hpp:96-97) whose selection is a gather over the whole key set;
- `hc` = 4 hyper-connection streams with a low-rank mixer (geometry.hpp:50, :98) mean the residual is
  4x wide and every projection is 4-stream;
- the head is 248320 x 2048 and the sampling, the penalties and the NaN guard all read its rows
  (verify.cpp:4030-4065).

None of this exists in engines/qfn today: there is no `--tp` and no tensor-parallel code path in the
QFN engine (the DS4 engine has one, `SAGUARO_DS4_TP_*`, docs/SETTINGS.md:1552-1571). **This is a new
kernel family, not a change to the split.**

**Estimate.** With the experts left on the owner: bytes-equivalent 0.66/4 + 0.34 = **0.505**;
exchange ~1.03 ms. With the experts in the same group (option (d)): **0.250**.

### 3.4 (d) Hybrid

The hybrid worth building is **(a) now, (c) later**: EP is a re-partition of data that is already on
the cards and reuses the peer path that already exists (§1.3); TP is a new kernel family. They are
also composable - the EP group and the TP group can be the same four cards, and (a)'s exchange
buffers are the right shape for (c)'s all-reduces.

The hybrid *not* worth building is (b): it is worse than (a) on bytes and it duplicates the dense
work on power-capped cards.

### 3.5 The estimates

Normalised to today's window `W` (unknown - §3.0) and the exchange computed absolutely. The two
columns are the two readings of §3.0, and they differ in **the window's token yield Y**, not in
whether the bytes matter: `Y=1` is W = 10.87 ms (92 tok/s, one token a window, the bytes at 213 GB/s);
`Y=3` is W = 32.6 ms (~3 tokens a window, the same bytes at 71 GB/s). Both assume the byte term still
scales when it is divided - which is the assumption §5 tests.

| option | bytes / W | exchange / window | Y=1 window | Y=1 tok/s | Y=3 window | Y=3 tok/s |
|---|---:|---:|---:|---:|---:|---:|
| today (4-way layer split) | 1.000 | - | 10.87 ms | **92** | 32.6 ms | **92** |
| **(a) EP 4-way, dense on owner** | 0.745 | 0.55 ms | 8.65 ms | **116 (+26 %)** | 24.84 ms | **121 (+31 %)** |
| (b) pair EP, dense replicated | 0.828 | 0.27 ms | 9.27 ms | 108 (+17 %) | 27.26 ms | 110 (+20 %) |
| (c) TP dense 4-way, experts on owner | 0.505 | 1.03 ms | 6.56 ms | 152 (+66 %) | 17.62 ms | 170 (+85 %) |
| **(d) EP + TP 4-way** | 0.250 | 1.03 ms | 3.75 ms | **267 (+190 %)** | 9.18 ms | **327 (+255 %)** |

Read the table with §3.0's caveat attached:

- **Neither column is the pessimistic case.** The pessimistic case is not in the table: if the window
  is bound by per-*layer* cost - launches, the attention, the head, the host's doorbell serving - then
  dividing the bytes by four divides nothing, and (a) collapses to roughly its sync saving, a few per
  cent, with (d) collapsing alongside it. That is the reading §1.7's concurrency row hints at and
  §5.1 settles. Everything above assumes the byte term scales.
- **Every number assumes the 67-71 % of peak holds when four cards work at once.** It may not: the
  T4s self-limit around 70 W (ref/TOPOLOGY.md:4), today three of the four are idle during a token,
  and an EP design puts all four to work. If the box is power-limited the gain is below the roofline
  by however much the clocks drop. The 92 tok/s figure is with the clocks locked
  (CHANGELOG.md:701), which helps but does not remove the cap.
- **(a) is the only option in the table that is a data re-partition plus an existing code path.**
  (c) and (d) are new kernels. Their numbers are the ones worth aiming at; (a) is the one worth
  building first, and only if §5 says the experts are a third of the window.

---

## 4. Recommendation

### 4.1 What to do, in order

**0. Measure before building anything (§5).** This is not a formality. §3.0's two readings of the
92 tok/s give (a) a +26 % or a ~0 % payoff, and the difference is one instrumented run on a card the
manager already has. Three free A/Bs come with it: `SAGUARO_VERIFY_PROFILE=1` (the per-layer,
per-stage stamps, verify.cpp:1165), `SAGUARO_SPLIT_OVERLAP=1` (the overlapped hand-off, never
measured on a T4 - generate.cpp:12128-12130 says "measured on 2x RX 7900 XTX only"), and
`SAGUARO_P2P_HANDOFF=1` (generate.cpp:12069-12071). A control worth running at the same time: the
same model on **two** cards of one pair, which measured 97.9 tok/s against the four-card 92
(docs/BENCHMARKS.md:38, CHANGELOG.md:701) - if that holds, the cheapest decode win on this box is
using fewer cards, and no EP design beats it.

**1. If, and only if, the profile says the experts are at least ~30 % of the window: build (a).**
EP across all four, dense where the layer split put it, **rows not partial sums** (§4.2). It is the
only option in §3.5 that is a re-partition of data already on the cards plus a code path that already
exists (`kind == 2`, §1.3), it costs no extra VRAM, it balances the 11/11/11/7 split, and its
estimate (+26 % bandwidth-bound) is the honest one.

**2. Do not build (b).** It is worse than (a) on bytes (§3.2) and it duplicates the dense work on
both cards of a pair - on T4s that self-limit around 70 W with three of four idle today
(ref/TOPOLOGY.md:4-5), spending twice the joules a token for no wall-time gain is the wrong trade on
this box. DS4's pairs exist because DS4's exchange was a round trip through host RAM anyway
(§2.3); Qwen4's would be a few hundred KiB, which the QPI can carry.

**3. Treat (c)/(d) as a separate job, decided by the same measurement.** TP of the attention is worth
+66 % to +85 % (§3.5) and is the only route past the two-thirds that EP cannot touch - but it is a
new kernel family over a GDN recurrence, a QSA indexer and four hyper-connection streams (§3.3), and
engines/qfn has no tensor-parallel path at all today. It should not be bundled with EP.

### 4.2 The switch

`SAGUARO_QFN_EP` (default off), with `SAGUARO_QFN_EP_PAIRS` (default `0:1,2:3` - the P2P pairs, which
set the ring order and the transport of each hop, exactly as `SAGUARO_DS4_EP_PAIRS` does,
src/ds4/ds4_ep.hpp:27-54), `SAGUARO_QFN_EP_SHARE` (the share of a card's expert room the EP group
re-divides; 1.0 for the static re-partition of §3.1, less if a card must keep a hot set) and
`SAGUARO_QFN_EP_DEBUG` (DS4's stall-report shape, src/ds4/ds4_model.cu:18555 onward).

The `SAGUARO_QFN_` prefix is the engine's own convention for a QFN-only switch
(`SAGUARO_QFN_EVEN_CHUNKS`, `SAGUARO_QFN_RESIDENCY`, `SAGUARO_QFN_COLD_QUANT`, `SAGUARO_QFN_PREFETCH`,
docs/SETTINGS.md:2352-2403); the layer-split switches beside it are not prefixed
(`SAGUARO_SPLIT_OVERLAP`, `SAGUARO_P2P_HANDOFF`), so either reading is defensible - the prefixed one
is recommended because the mode is QFN-only and DS4 already owns `SAGUARO_DS4_EP`.

Registration is the generated path, not a hand edit: `python3 tools/gen_env_switch_table.py` writes
`serve/env_switches.py` (`--check` verifies it; `serve/test_legacy_env_warn.py` fails while the two
disagree), and the switch is classified in `tools/test_repeatable_switches.py`. The rows go in
`docs/SETTINGS.md` beside the DS4 EP ones (docs/SETTINGS.md:1053-1056). Nothing in this design touches
the server's engine driver (`serve/qfn_engine.py`) - the mode is an engine-side switch read by
`engines/qfn/src/program/generate.cpp`, and the server only passes the environment through.

### 4.3 What stays exact

**Today's layer split is bit-exact against one GPU** - the hand-off carries the residual, the pending
write and the inject, and "the next stage folds that write into its first read exactly as the unsplit
window does, so the split is bit-exact" (engines/qfn/include/strata/core/verify.hpp:198-200). That is
a property the design should not spend casually.

**DS4's EP does not have it.** Its partner returns a *weighted partial* and the owner adds it after
its own sum (src/ds4/ds4_kernels.cu:3586-3592, src/ds4/ds4_model.cu:28230), so the MoE sum's grouping
changes. DS4's own load check is careful about this: it verifies a window's token 0 against the token
path bit for bit and that `ep_add` is exact (`1.0 + partial`), and stops there
(src/ds4/ds4_model.cu:18590-18593, :18649-18662).

**Qwen4 can keep exactness, and should.** The existing peer path already produces per-expert output
**rows** that are bit-identical to the primary's - "the peer computes with the SAME kernels as the
primary's hit path (q8_1 activations + native_expert_grouped), from the same activation values, so an
expert gives bit-identical rows on either card" (engines/qfn/include/strata/core/peer_experts.hpp:11-12)
- and the combine sums `w[i] * parts[i]` over the k entries in routing order
(engines/qfn/src/core/layer.cpp:567-578, `moe_combine_parts`). If the EP'd cards write their rows
into the same `parts` buffer before that combine runs, **the combine is untouched and the window is
bit-exact against the unsplit run.** The cost is the row form's 1.88 MiB a window against the partial
form's 960 KiB (§3.1) - a few hundred microseconds, against a property worth keeping.

The admission bar for the change is then the one ref/DESIGN-per-arch-kernels.md:56-57 sets: faster or
equal on the card, output within the rounding spread, and - here - *better* than the bar, since the
rows form keeps the split bit-exact. A KL check against the unsplit run is still the witness, because
the re-partition changes which card computes what and the Q8_0 activations are quantised per card.

### 4.4 HIP, Metal and the 2x P40 box

**HIP (mortar, RX 9070 XT).** One card, no split - EP is moot today, and the switch should refuse
with the reason rather than sit unused. A future two-card AMD box has two burned precedents to respect:
`SAGUARO_DS4_AR_P2P` stays host-mapped on AMD because "the peer buffers hung the first request on a
pair of RX 7900 XTX, #809" (docs/SETTINGS.md:1593), and `SAGUARO_DS4_HIP_PEER_AR` is opt-in behind a
startup probe that compares host, AR2 and peer once (docs/SETTINGS.md:1594). So on HIP: the exchange
defaults to host memory, P2P is opt-in behind a probe, and `SAGUARO_DS4_PEER_VMM`'s transport
(docs/SETTINGS.md:1595) is the CUDA-only fix. gfx12's expert kernels are the sdot4 / WMMA family
(ref/DESIGN-per-arch-kernels.md:17,55), and the peer path already requires a native pack
(engines/qfn/src/core/peer_experts.cpp:306) - the same kernels run on both cards of a pair, so the
bit-identical-rows property of §4.3 survives.

**Metal (M2 Max).** Not applicable, and the switch should say so. Unified memory means there is no
PCIe exchange to pay: every device sees every byte, the working set is already shared
(engines/qfn/include/strata/core/uma_cache.hpp), and the M2 Max runs one device
(docs/MODELS.md:415-423, the fit table's last column). An "expert parallel" mode there would be pure
overhead.

**The 2x Tesla P40 box (the #16 reporter).** EP is possible there and is the wrong first lever.

- *Capacity is not the problem.* 2x P40 = 48 GB; UD-Q4_K_XL (24.7 GB) runs at layer split 22 with
  every expert in VRAM (docs/BENCHMARKS.md:39), and so does Q8_0 (37.5 GB). A pair EP is option (a)
  with n = 2.
- *P2P is not guaranteed.* The 2x P40 community box reports "GPU0 on PCIe 3.0 x8, GPU1 on x16, **no
  P2P**" (docs/BENCHMARKS.md:40). The design must therefore treat the host-memory path as the default
  and P2P as the optimisation - the same shape as `p2p_handoff`'s own fallback
  (engines/qfn/src/program/generate.cpp:12085-12110), which already tries peer access and names why
  it fell back.
- *The kernels come first.* ref/DESIGN-per-arch-kernels.md:64-65 puts the P40's decode at ~64 tok/s
  against a ~190 roofline - "the biggest gap, and the reason item 1 comes first" - and item 1
  (:48-50) is turning on the shared staged expert-kernel family on sm_61, which was only ever in the
  T4 table. sm_61 has dp4a and no FP16 arithmetic at all (:12, :51), so an EP design that assumed
  fp16 epilogues would be wrong there; the shared decode family with a per-arch dot primitive
  (:24-27) is what both cards would run, which is also what keeps §4.3's bit-identical rows true.
- *Order:* the sm_61 kernel work first, EP after, and the P40 A/B is the manager's.

### 4.5 Implementation steps for a follow-up job

Each is a commit; the gates are refusals with a reason, as DS4's are
(src/ds4/ds4_model.cu:18276-18285).

0. **The measurement** (§5), and the three free A/Bs. Gate on its result.
1. **Lift the refusal.** `--peer-device` + `--layer-split` is refused at
   engines/qfn/src/program/generate.cpp:4469-4474. Behind `SAGUARO_QFN_EP=1` allow the combination;
   without it, keep the refusal and its words exactly.
2. **The re-partition.** After the expert cache is sized, divide every layer's experts across the EP
   group by the routing profile's heat - `ep_select_pool`'s greedy fill (src/ds4/ds4_ep.hpp:66-76) is
   the shape, and it is already a pure CPU function with a CPU test (tests/ds4_ep_test.cpp). Write
   the residency table so the plan resolves each pick to its card.
3. **The exchange.** Extend the peer tier from "a second card's adaptive cache" to "the group's
   static quarters": the entries whose kind is this card's share (engines/qfn/src/core/
   expert_source.cpp:5670-5690) run through `PeerExperts::launch` (peer_experts.cpp:248-318), and
   their rows land in the owner's `parts` buffer before `moe_combine_parts` (layer.cpp:567). Transport
   per hop: the `p2p_handoff` pattern (generate.cpp:12085-12110) inside a pair, host memory across
   the QPI. A VMM transport (docs/SETTINGS.md:1595's precedent) is a later commit, not this one.
4. **The sync.** In the captured window graph, beside `wait_handoff` (verify.cpp:1510) - not on the
   host. DS4 pays its spins on the host's thread (src/ds4/ds4_model.cu:18448, :28230); Qwen4's graph
   already waits in-graph, and the host must not learn a second way to do it. A failed window releases
   its unanswered takes as `ep_release` does (src/ds4/ds4_model.cu:18532-18550).
5. **The gates.** Refuse with sync-only decode (DS4's rule, src/ds4/ds4_model.cu:18282), with
   `--draft dmtp` unless every boundary is P2P (the precedent at generate.cpp:12174-12182), on Metal,
   and where a card cannot hold its quarter (the fit table, docs/MODELS.md:415-423, is the check).
6. **The counters.** One INFO line at load and one every 16384 requests, in DS4's shape
   (src/ds4/ds4_model.cu:18378-18382, :19010-19022): what share of the picks went to each card, and
   the jobs enqueued and released. Without it the mode cannot be told apart from a silent fallback.
7. **The tests.** The re-partition and the exchange sizing as pure CPU functions with CPU tests (the
   `src/ds4/ds4_ep.hpp` + `tests/ds4_ep_test.cpp` shape); the switch registered by regenerating
   `serve/env_switches.py` and classified in `tools/test_repeatable_switches.py`; a parity test that
   the EP'd window's logits equal the unsplit run's (§4.3), on a CPU-only mock where possible.
8. **The card A/B - the manager's.** Mangonel's 4x T4 (one chat with drafting, 4 chats, a long read)
   and the 2x P40 box, on vs off, clocks locked, with the KL witness. Listed in the REPORT, not run
   here.

---

## 5. What must be measured first

One instrumented run decides whether any of §3 is worth building. On mangonel's 4x T4, the shipped
config (`--layer-split 11,22,33`, UD-Q4_K_XL, clocks locked, `--spec 3 --spec-min-p 0.5`):

1. `SAGUARO_VERIFY_PROFILE=1` (verify.cpp:1165), one chat with drafting and 4 chats at once. The
   stamps are per layer per stage and already separate the expert work from the rest
   (verify.cpp:675-678: `VRAM hits`, `shared`, `combine`, `waitCPU` against `qkv gemv`, `attention`,
   `rec`, `head`). **Read off: what share of a window is expert bytes, what share is attention and
   the head, what share is the host's waits.** That is §3.0's unknown.
2. The same with `SAGUARO_SPLIT_OVERLAP=1` and with `SAGUARO_P2P_HANDOFF=1`, each alone. Neither has
   been measured on a T4 (generate.cpp:12128-12130, :12069-12071).
3. The control: the same model on **two** cards of one pair. 97.9 tok/s is on the record
   (docs/BENCHMARKS.md:38) against the four-card 92 (CHANGELOG.md:701); if it reproduces, the
   cheapest decode win here is fewer cards, and §3's best option still has to beat it.
4. The power question, free with the above: the cards' clocks and power draw during a decode window
   with one card working against four. ref/TOPOLOGY.md:4-5 says they self-limit around 70 W and that
   joules a token decide long reads on a T4 (ref/DESIGN-per-arch-kernels.md:14). §3.5's numbers all
   assume the 67-71 % of peak survives four cards working at once; this checks it.

Nothing in §5 needs a card the manager has not already used for this model, and nothing in it is a
GPU test this job may run.

---

## 6. Open questions for the manager

1. **Is the 92 tok/s bandwidth-bound or overhead-bound?** §3.0 and §5.1. This is the gate on the whole
   design; everything in §3.5 is conditional on it.
2. **Does the 2x T4 figure (97.9) reproduce against the 4x (92)?** If it does, "use two cards" beats
   every option in §3.5 and the question becomes whether the box can serve two models on two pairs
   instead (ref/TOPOLOGY.md:52-55 says two models on disjoint pairs run simultaneously for free, and
   that it is not shipped).
3. **The 57.2 / 58.9 / 68.7 "1 / 2 / 4 at once" row** (docs/BENCHMARKS.md:38) sits oddly against the
    97.9 headline on the same line. If it is the same workload, decode here is not bandwidth-bound and
    §3.5's table overstates every option; if it is a different harness, it says nothing. Worth one
    sentence from whoever ran it.
4. **The T4's BAR1 size.** §3.1's transport choice turns on it: DS4's peer-access path refuses unless
   every member's BAR1 is at least 1 GiB (docs/SETTINGS.md:1593), and a T4 has no ReBAR, so its BAR1
   is presumably the 256 MiB window that note records for such a card - but that is an inference from
   a different vendor's card, not a measurement of ours. `lspci -s <bus> -v` on mangonel settles it,
   and it decides whether a cross-socket EP exchange can ever leave host memory.
5. **Whether the static re-partition's loss of the adaptive tier is acceptable.** §3.1: on 4x T4 with
   ~9 GB free a card it is neutral, but the VRAM/RAM tiers stop rebalancing for the EP'd layers. On a
   tighter box (2x T4, P40) it may not be, and the switch would have to refuse there.
6. **The #16 reporter's box.** §4.4 assumes the 2x P40 of docs/BENCHMARKS.md:40 (no P2P, GPU0 on
   x8). If the #16 reporter is a different box, the P2P assumption in the follow-up job's gates
   changes with it.
