# REPORT-up-strata-1209 — upstream intake survey: Niko1221/Strata

Ken 12-09: "check our regular upstream sources for things which might be relevant to bring in".
REPORT ONLY — no code changes, no builds, no GPU runs (the cards serve other work; every GPU check is
listed for the manager at the end). Plan: PLAN-up-strata-1209.md. This is the second intake; the first is
REPORT-up-strata-1207.md (branch saguaro/q1-up-strata-1207) and its top 10 / runners-up are **not repeated**
here — items still open upstream are marked "carried" and pointed at, not re-classified.

## 0. Scope, inputs, method

- **Upstream**: Niko1221/Strata, `main` @ `3c18849d1` (fetched read-only into this worktree's object store,
  `git fetch https://github.com/Niko1221/Strata.git main`; the plan's local clone at /data/llm/ref/strata-upstream
  was **not** read — outside the worktree). MIT (LICENSE; already credited in our NOTICE.md — "Strata (Niko1221
  and the Strata contributors) … MIT … kept unchanged"). PRs read with `gh pr view/diff -R Niko1221/Strata`
  (gh works here). No path outside the worktree was read.
- **Inputs** (the plan's two files, reconstructed the same way the 12-07 intake did — the originals under
  plans/q1/upstream-1209/ are not in this worktree or its git history and the run rules forbid reading outside
  it; see §8 open question 1): `scratch/Niko1221_Strata.commits.txt` (**218 commits** since 2026-12-07, one
  line each, `git log FETCH_HEAD --since=2026-12-07`) and `scratch/Niko1221_Strata.prs.txt` (**252 OPEN PRs
  opened since 2026-12-07**: number, date, author, branch, title, via the GitHub API). Both are scratch/
  working data, not committed (the plan says commit only the REPORT).
- **Previous intake, not repeated**: REPORT-up-strata-1207.md's top 10 (HIP int8-prefill family; HIP
  one-stream speculative graphs; the HIP elastic-KV remap crash fix; fused-prefill coverage for the mixed-format
  Unsloth packs on T4 — PF_FUSED_KQD/SM75; STRATA_GU_NT512; the MTP VRAM-reserve ladder; dflash2 for q4_lite
  geometry on HIP Wave32 (#8605); C1 structured-output drafting; IDX_FP16 + ROPE_TABLE_LAZY (#8319); the Metal
  hc-read tensor-type fix) and its runners-up (Knapsack #8213, the Metal decode series #8201/#8200/#8199/#8193/
  #8191/#8190, Metal SF4/NVFP4 #8640, NVMe+OpenZL #8529/#8512, gfx1201 parity #8625/#8624, ISA_FLOOR Pascal
  #8506, SM75 split #8355/#8354/#8353), and its ALREADY-HAVE table. Nothing below re-classifies those; the few
  that are still open upstream are marked **carried**. The 12-07 survey's window ended at main `209be8e61`
  (12-05); this one starts at 12-07, so the two windows do not overlap.
- **Our tree** (saguaro/dev @ `39e2655b4`, 1.3.6-dev): QFN (Qwen4-35B-A3B + Qwen3.8-Flash-Next, `engines/qfn`,
  CUDA + HIP + Metal), GLM/DS4/MM3/Hy4/IK2/Ling (`src/*`), `serve/`, `saguaro.py`. Hardware we care about:
  T4 (sm_75), P40 (sm_61), RX 9070 XT (gfx1201, HIP, Linux), Mac Metal M2. First-class: exact results, speed,
  AMD = CUDA.
- **Method**: group the 218 commits and 252 PRs by area; for each decide ALREADY-HAVE (our file:line) /
  NOT-APPLICABLE (why) / PORT (what it gives us, which engine/backend, exact or numerics-changing, rough
  agent-hours, risk) / IDEA. License per file: Strata is MIT throughout, so anything below is portable with the
  NOTICE credit we already carry; nothing here is unlicensed.

### The structural fact that still shapes every call

Strata's current Qwen4 engine is **`engine/src/q4lite/`** ("strata-q4-lite") — a **different codebase from our
`engines/qfn`** (the 12-07 survey's §0 finding holds). So "PORT" below means *re-implement the idea in
engines/qfn* (or host-side in serve/saguaro.py), not a patch that applies; the effort estimates say so. Strata's
app/Control/GUI/TUI/downloads/Models-page is a product we do not run (we have `serve/` + `saguaro.py`).

### What is genuinely new in this window (the shape of the 218)

Three themes dominate, and they are the reason this intake has more to offer than a maintenance pass:

1. **Qwen4 DFlash2 drafting landed** — upstream brought the DFlash2 block drafter to Qwen4-35B-A3B on NVIDIA
   (sm_75+), HIP (gfx1201/gfx1100) and Metal, with measured numbers. **Our tree refuses `--draft dflash2` for
   Qwen4** (`engines/qfn/src/program/generate.cpp:3636-3640`, "not available for Qwen4-35B-A3B: the MTP
   drafts"). This is the single biggest new opportunity (top 10 #1).
2. **A small-card / low-VRAM / low-RAM effort** (the zacharyblasczyk "track3-vram" and "opt-s*" series, the
   nentor `--batch` fixes, the PcieAuto fast-link rule) — several items map straight onto the 1.3.5/1.3.6 bug
   classes (§1 below).
3. **A large Intel SYCL / Arc push** (~58 commits) and the **GSQ-RCO (ISTA-DASLab) quant catalog** — almost all
   NOT-APPLICABLE to us (we do not run Intel; we ship Unsloth UD quants), but a few carry exactness findings.

## 1. Bug-class fixes — flagged first (the plan's ask: the four 1.3.5 classes)

The plan asks to flag anything that fixes a bug class we hit in 1.3.5. These come before the ranked top 10.

### 1a. Building for the wrong GPU arch (1.3.5: the RTX 3070 sm_86 "unspecified launch failure"; fixed by the
###    `_qfn_archs` 75-hardcode fix + `strata/core/image_arch.hpp` image guard)

| upstream | what | call for us |
|---|---|---|
| `4c896a10e4` | engine choice: pick the CUDA build by the cards that run the model (#8520, #8209) | **IDEA / check** — their build-*selection* rule (choose the installed CUDA build by the card that runs the model) is the complement of our build-*for-the-card's-arch* fix. We build for the 75+ archs of the list and guard the loaded image; they pick among built engines. Worth a look for our multi-engine selection (saguaro.py), not a code port. |
| `f0ba0f79a3` | q4lite cuda12: no `__grid_constant__` in sm_60/61 device passes (Windows nvcc rejects it; #7879's macro only dropped it for HIP / STRATA_EXPERIMENTAL_SM60) | **check** — our P40 is sm_61. If we ever build QFN for sm_60/61 with Windows CUDA 12, a `__grid_constant__` in a device pass is rejected by nvcc. Verify our sm_61 device code has no bare `__grid_constant__` (this is a Windows-build + wrong-arch overlap). |
| `8583` (PR) | Keep compute_89 PTX last in cuda12 arch lists for q4_lite and ling32 (Hopper sm_90 compatibility) | **NOT-APPLICABLE** (sm_90) — but the *ordering* principle (the newest arch's PTX last so older cards JIT from a compatible image) is the same family as our wrong-arch bug; an **IDEA** to check our arch-list ordering. |
| `9043` (PR, C1-12) | Run strata-q4-lite on the Main card, not the Helper card | **check** — multi-GPU card selection (which card the engine picks). Our multi-card paths pick by index/role; worth confirming we do not land Qwen4 on a helper/display card. |

### 1b. Small-card VRAM reserve (1.3.6: `--vram-reserve-mib` left the expert pool nothing on a ≤12 GB card;
###    fixed by the 1536 MiB rule + the auto-sizing shrink)

| upstream | what | call for us |
|---|---|---|
| `97ef5ded8b` | Qwen4 on Windows: keep video memory and RAM free for the system (#8413) | **IDEA / check** — the Windows analogue of our reserve rule (keep room for the desktop/system beside the reserve). Our 1.3.6 fix writes 1536 MiB on ≤12 GB cards; #8413 is their "leave room for the system" policy. Their app-side, but the *rule* belongs in our reserve sizing. |
| `8765` (PR) | `--batch`: fix a crash, a failed start and **3 GiB of lost VRAM** (256K, 3090 at 12 GB: 65 → 122 tok/s); the expert cache reclaims the slot's 3 GiB when batching turns off (2251 experts in VRAM, not 502) | **PORT** (top 10 #2) — see §2. |
| `9092` (PR) | opt-in `STRATA_CUDA_STACK_BYTES` device stack limit (+190..222 MiB VRAM, 0-ULP, #8973) | **PORT** (top 10 #6) — see §2. |
| `9037` (PR) | Low-VRAM Elastic VMM KV (+ #8782 borrow/return), Slim Slots & Shared Paged KV Pool (0-ULP) | **PORT** (top 10 #5) — see §2. |
| `9013` / `8604` (PRs) | HIP: opt-in `STRATA_Q8_INPLACE=1` packs the dense Q8_0 matrices in place (+0 MiB VRAM); `STRATA_Q8_PACKED_BUDGET_MIB` | **PORT/IDEA** — dense Q8_0 in-place on HIP (our gfx1201). +0 MiB is the point. We carry dense Q8 (hc down); check whether an in-place pack saves us VRAM on the 9070 XT. |
| `9106` (PR, DRAFT) | q4-lite: use Q8_G64 trunk in `Q4Mtp::load` and budget gdn_chunk prefill workspace | **carried / check** — extends the 12-07 top 10 #6 (MTP VRAM-reserve ladder). We have `MtpDrafter::reserve_prefill` (mtp.cpp:1574); the Q8_G64 trunk + gdn_chunk workspace budget is the gap. |
| `9040` (PR) | Opt-in `STRATA_NATIVE_DENSE_ARENA` contiguous slab for NativeDense projections | **IDEA** — a contiguous slab for the dense trunk (VRAM locality). We have native_dense.cpp; check whether a slab helps our 16 GB cards. |
| `8919` (PR) | AUTO NO-BORROW for one request, Windows, an explicit chunk and per-layer sized slots | **IDEA** — a "do not borrow for a single request" VRAM policy. |
| `9096` (PR) | keep larger prefill chunks when an explicit request exceeds the cache loan | **check** — prefill chunk vs cache loan (VRAM). |

### 1c. Low-RAM OOM at start (1.3.5: `--ple-io auto` OOM-killed Qwen4 on a small-RAM PC; fixed by `expert_tier_want`
###    counting the tier for every config shape + the mlock-failure downgrade)

| upstream | what | call for us |
|---|---|---|
| `9093` (PR) | Linux: opt-in `STRATA_EVICT_VRAM_PAGE_CACHE` host page-cache eviction for VRAM-resident experts (0-ULP, #9059) | **PORT** (top 10 #9) — see §2. |
| `8985` (PR, DRAFT) | arena: opt-in `STRATA_ARENA_CACHE_DROP` and GGUF drop-behind on Linux | **PORT** (rides with #9093, top 10 #9) — see §2. |
| `9087` (PR) | Opt-in low-priority CPU pool & prefill stager governor (`STRATA_CPU_GOVERNOR`) | **IDEA** — a CPU/stager governor for low-RAM hosts (keep the stager off the critical pool). |
| `8847` (PR) | core: join started threads if `q8_0_of_bf16` cannot spawn the rest | **PORT** (top 10 #10) — see §2; a confirmed terminate risk in *our* `native_dense.cpp:144-147`. |
| `97ef5ded8b` (#8413) | keep video memory **and RAM** free for the system (Windows) | **IDEA** — also a RAM-side rule (see 1b). |

Our 1.3.5 `--ple-io auto` fix already covers the start-time OOM we hit; the items above are *additional* RAM /
page-cache relief valves for the VRAM-resident-expert and arena shapes, not a redo of our fix.

### 1d. Windows build / setup (1.3.5: the engine probe ran without the CUDA folder; the first Windows source
###    builds — MSVC + CUDA 13.5, clang-cl)

| upstream | what | call for us |
|---|---|---|
| `f0ba0f79a3` | no `__grid_constant__` in sm_60/61 device passes (Windows nvcc rejects) | **check** (also 1a — our P40 sm_61). |
| `9823fc9832` | q4lite: `q4_elastic.cu` builds for Windows HIP (no `std::min<int64_t>`) | **check** — a Windows HIP build fix (the `std::min<int64_t>` template-argument idiom). Our HIP card is Linux, but if we ever build QFN HIP on Windows, the elastic path needs the same portability. |
| `e5e06725c7` | DirectFile: open an ANSI-code-page path on Windows (#8132) | **check** — Windows path encoding (a non-UTF-8 / ANSI code-page model path). Our file opens assume UTF-8; a code-page path would fail. Low priority (our Windows users are source-build), but a real setup fix. |
| `fab640f3d2` | split: build for Windows CUDA too (MSVC 19.44 + CUDA 12.4, verified on 3x V100-32GB) | **IDEA / reference** — a Windows CUDA build recipe; we did the first Windows source builds in 1.3.5 (CHANGELOG). Cross-check our MSVC/CUDA toolchain notes against theirs. |
| `8767` (PR) | split: the MSVC checked-arithmetic shims define reserved identifiers | **check** — an MSVC build fix (checked-arithmetic shims colliding with reserved identifiers). If our Windows build uses similar shims, the same collision. |
| `8720` (PR) | vmm: disable HIP virtual memory by default on Windows (WDDM corrupts mapped ranges) | **check / IDEA** — a *finding*: WDDM corrupts HIP VMM mapped ranges on Windows. Our HIP card is Linux (no WDDM), but our elastic K/V uses VMM; if we ever run HIP on Windows, VMM must default off. |
| `8688` (PR) | peer_experts: flush the peer's queue after a direct-signal launch (Windows: decode stalls without it) | **NOT-APPLICABLE** (Windows peer_experts) — idea source only. |
| `c2ad66d28b` / `7e5c253c9c` / `b1e4fe1db0` | Windows Radeon RX 9000: launch the verify window from a helper thread by default for Qwen4 (#7967, #7915); honour `STRATA_GFX12_DEFAULTS=0` (#7967) | **check / IDEA** — RX 9000 is our RX 9070 XT family (gfx12). "Launch the verify window from a helper thread by default" on Windows RX 9000 + a `STRATA_GFX12_DEFAULTS=0` rollback. Our HIP card is Linux, so this is for a future Windows AMD path; the helper-thread verify-window idea is worth noting. |

## 2. Top 10 PORT candidates, ranked by expected value for us

Evidence = their commit/PR + the measured numbers they give. "Exact" = bitwise-identical output;
"numerics-changing" = an opt-in path whose results differ (our exactness rules: judged with tools/qfn/kl.py,
never joins an exact arch-default table). Effort = rough agent-hours for a hand port onto engines/qfn (or
host-side); GPU A/B is the manager's (§7). Items marked **carried** were 12-07 candidates still open — they
are listed so the manager sees the live set, but they are not re-ranked here.

1. **Qwen4 DFlash2 drafting — NVIDIA sm_75+, HIP gfx1201/gfx1100, Metal.** Commits `086fbb763c` (Q4Dflash2
   runs on sm_75+ without STRATA_NV_Q4, checks pack bounds, defaults causal attention), `58f233989f` (stream
   DFlash2 tokens per round, honour STOP, draft sampled chat requests), `15eedcdc56` (accept Control draft
   flags, size DFlash2 VRAM reserve, fall back cleanly), `0ea01660ba` (retry narrower DFlash2 verify windows on
   out-of-memory in serve), `261a0a034e` (measured window/confidence/tested cards). PRs **#8809** (Qwen4 DFlash2
   by name on R9700 gfx1201 + RX 7900 XTX gfx1100, GGUF: **decode +26-30 % after long prompts**; the engine has
   run Qwen4 DF2P on HIP since `61c21fece` but the server turned it off on every AMD card), **#8806** (auto
   `--draft-tap block-input` for Qwen4/cfg tap packs, **+113 % struct decode**), **#8807** (Metal: DFlash2 runs
   the Qwen4-35B-A3B drafter pack, 16:2 heads, causal block), **#8777** (RTX 3090, Qwen4 GSQ IQ3_S, **265 tok/s
   decode with DFlash2**), **#8805** (RTX 3090, 1207 MTP vs DFlash2), **#9076** (batch-aware DFlash2
   auto-backoff `STRATA_DF2_BATCH_AUTO`, **+56.6 % agg / +102 % dec @ B=32, 0-ULP**), **#9067** (read gathered
   taps in the deferred draft and `--draft auto` paths), **#8854** (DRAFT: HIP DFlash2 fast kernels — FP16 KV,
   SoA Q4 repack, fused head top-k, full LSE). *Gives us*: a second drafter for Qwen4-35B-A3B on **all three of
   our GPU backends** — T4 (sm_75+), RX 9070 XT (gfx1201, +26-30 % after long prompts), M2 (Metal). *Our gap*:
   we **refuse** `--draft dflash2` for Qwen4 (generate.cpp:3636-3640) and route to MTP; our DFlash2 is
   Flash-Next-only (dflash2.hpp:37 kRing 2064, the Flash-Next window). *Backend*: QFN (CUDA sm_75 + HIP + Metal)
   + spec. *Numerics-changing* in the sense of a new drafter path, but DFlash2 is speculative — acceptance is
   verified, so the committed tokens are exact (the #9076 0-ULP and the golden/KL gates are the template).
   *Effort*: large (~40-60 h — the Qwen4 geometry (n_embd 2048, n_ff 512, compiled_geo.hpp:54-61) through the
   DFlash2 pack + the gfx11/gfx12 attention kernels + the Metal drafter pack, against our dflash2.cpp/dflash2.cu).
   *Risk*: medium (new drafter; the #8809 "Auto stays MTP, DFlash2 by name only" opt-in shape is the safe
   landing). **This is the biggest new win of the window and it spans AMD = CUDA = Metal.**

2. **`--batch` VRAM reclaim + crash fixes — #8765** (nentor `main1208/server-fixes`). *Gives us*: the 3 GiB
   the expert cache got back when batching turns off (256K, 3090 at 12 GB: **65 → 122 tok/s**, 2251 experts in
   VRAM instead of 502), plus two crash fixes — "batch MTP slot 0: mtp: max_t out of range" (a failed start)
   and **"verify: window size out of range" during long rewrites** — which is **our exact error string**
   (engines/qfn/src/core/verify.cpp:3331, :5303, :5316), and a stopped-reply-resume fix (42/50 → 0/50). *Our
   gap*: we have `--batch` slots + expert_cache.cpp (`--vram-elastic`) + verify.cpp; the "batching off → the
   expert cache reclaims the slot's VRAM" reclaim and the two range guards are the gap. *Backend*: QFN serve
   (CUDA + HIP). *Exact* (VRAM accounting + range guards; no new arithmetic). *Effort*: small-medium (~8-14 h).
   *Risk*: low. **High value: a 1.9x batch win on a 12 GB card and a crash we can reproduce by string.**

3. **PcieAuto fast-link — #8859** (`STRATA_PCIE_FAST_LINK=1`, **+18..57 % UD-Q4_K_XL, +36..47 % IQ3_S** on a
   16 GB PCIe x16 card at ≥ 20 GB/s). *Gives us*: on partial-VRAM MoE packs, let `pcie_frac = 1.0` (GPU reads
   100 % of the misses over PCIe, 0 CPU-expert wakeups) when the measured link is fast, instead of the 0.95
   ceiling that wakes the CPU pool for 1-2 missed experts (1.82 ms/round IQ3_S, 6.47 ms/round UD-Q4_K_XL).
   *Our gap*: we **already have PcieAuto** (generate.cpp:907-911: `pcie_frac`, `pcie_frac_auto` "single-GPU
   serve (CUDA + HIP/gfx1100) … refined in the first decode windows", `pcie_probe_gbps` the start-up probe) —
   the fast-link rule (gate on link_gbps ≥ 20 and ≥ 0.75·pool_rate, bypass the ceiling) is a small opt-in
   addition. *Caveat*: our PcieAuto is "CUDA + HIP/gfx1100" — confirm it engages on gfx1201 (the 9070 XT) and
   that T4's PCIe Gen3 x16 (~15.75 GB/s) stays below the gate (it should — T4 is not a fast-link card). *Backend*:
   QFN (CUDA + HIP). *Numerics-changing only if the CPU and GPU expert paths differ* — the GPU expert path is
   canonical, so treat as exact-pending-the-KL-gate. *Effort*: small-medium (~6-10 h). *Risk*: low (bandwidth-
   gated, opt-in). **Value: the UD-Q4_K_XL quant we ship, on our 16 GB cards.**

4. **HIP Q4_K down + gfx12 fused int8 down — #8795** (enable Q4_K down-projection in moe_fused_iq) **+ #8791**
   (HIP gfx12: opt-in fused int8 down for i-quant / IQ4_XS / Q4_K, `STRATA_PF_FUSED_IQD`). *Gives us*: the
   fused Q4_K-down / int8-down prompt path on **gfx12** (our RX 9070 XT). *Our gap*: our Aurora Q4_K/Q5_K fused
   path is **HIP gfx11 only** (engines/qfn/src/prefill/moe_fused_iq.cu:91, :735-756 — gfx12 has "the same
   instruction with another layout, checked on gfx1201, R9700" for the int8 prompt experts, and
   gfx12_platform_defaults.hpp turns `SAGUARO_PF_FUSED` on by default for gfx12 on Linux, but the **Q4_K down**
   is gfx11-gated). UD-Q4_K_XL's experts are Q4_K gate/up + Q5_1/Q8_0 down — the down is the gap on gfx12.
   *Carried relation*: this is the HIP sibling of the 12-07 top 10 #1 (int8 prefill) and #4 (fused-prefill
   Q4_K-down on T4); those are not repeated, this gfx12-down piece is new. *Backend*: QFN HIP (gfx1201).
   *Numerics-changing* (int8/fused, opt-in; the golden/KL gate is the template). *Effort*: medium (~12-20 h).
   *Risk*: medium. **AMD = CUDA on the quant we ship.**

5. **Low-VRAM elastic K/V — #9037** (track3-vram-s9: Elastic VMM KV + #8782 borrow/return, Slim Slots & Shared
   Paged KV Pool, **0-ULP**) **+ #9107** (lazy partial-VRAM elastic-KV eviction segments on demand) **+ #8908**
   (`--kv-pool` shared VRAM/host KV pool for `--batch`, +26 % 4-client throughput, +16-18 % decode). *Gives
   us*: room for long-context K/V on a 16 GB card without OOM, and a shared pool for `--batch`. *Our gap*: we
   have elastic K/V (layer.cpp:712 page_size 4 cells, :1538 kv_pool_bytes, "kv pools (vram-elastic arrays)",
   the 1.3.5/1.3.6 resident-elastic grow/give-back) — the Slim Slots / Shared Paged KV Pool / lazy-evict
   segment shape and the `--batch` shared pool are the gap. *Backend*: QFN (CUDA + HIP). *Exact* (0-ULP; KV
   placement, not arithmetic). *Effort*: medium-large (~16-28 h). *Risk*: medium. **Value: 1M-context on 16 GB.**

6. **`STRATA_CUDA_STACK_BYTES` — #9092** (opt-in device stack limit, **+190..222 MiB VRAM, 0-ULP**, #8973).
   *Gives us*: a straight VRAM saving on every CUDA card by capping the device stack. *Our gap*: we have no
   device-stack-limit switch (checked). *Backend*: QFN CUDA (T4, P40). *Exact* (0-ULP). *Effort*: small (~4-6 h).
   *Risk*: low. **A quick small-card win — the easiest item in the top 10.**

7. **fused_gr fmaf parity fix — #9069** (the 1-line `fmaf` accumulation-order mismatch in
   `gr_down_q8_q4_kernel` that kept the zero-repack `STRATA_HC_Q8_Q4=1, STRATA_HC_Q8_FAST=1` fast path out of
   strict 0-ULP parity; the PR's HC SoA128 / GDN Pipe T8 kernels are **+26.8..27.2 % 0-ULP** on RTX 5090
   sm_120). *Gives us*: **exactness** — if our fused_gr `gr_down_q8` path carries the same fmaf accumulation
   order, our HC Q8/Q4 fast path is not bit-exact. *Our gap*: our fused_gr.cu is full of `fmaf` (e.g.
   :72-79, :97-99, :139-140) and carries a `gr_down_q8` path (the 12-07 survey noted our fused_gr `mixed`
   flag + separate q8_down/q8_up); we do **not** carry `HC_SOA128` / `GDN_PIPE_T8` / `HC_Q8_Q4` / `HC_Q8_FAST`
   (their sm_80+/sm_120 q4lite kernels — those perf kernels are NOT-APPLICABLE to T4/P40), but the **1-line
   fmaf parity fix is an exactness check that applies to any arch**. *Backend*: QFN CUDA (+ HIP). *Exact* (the
   point). *Effort*: small (~4-8 h to audit + fix). *Risk*: low. **Exactness is our first class — audit this
   first even though the perf kernels are for cards we do not run.**

8. **Host page-cache + arena cache eviction — #9093** (`STRATA_EVICT_VRAM_PAGE_CACHE`, Linux host page-cache
   eviction for VRAM-resident experts, 0-ULP, #9059) **+ #8985** (`STRATA_ARENA_CACHE_DROP` + GGUF drop-behind
   on Linux). *Gives us*: RAM relief on a low-RAM host whose experts are VRAM-resident — the host page cache
   grows around the pinned expert/arena load and can OOM the process (the family of our 1.3.5 `--ple-io auto`
   OOM). Evicting the page cache / dropping the arena cache gives the RAM back. *Our gap*: our 1.3.5 fix
   counts the tier at the *decision*; these are *runtime* relief valves (evict what the OS/cache holds after
   start). *Backend*: QFN host-side (Linux). *Exact* (0-ULP; cache eviction, no arithmetic). *Effort*:
   small-medium (~6-12 h). *Risk*: low. **Value: the low-RAM P40/T4 hosts we run.**

9. **Bit-exact IQ expert rows for Qwen4 geometry — #8945** (`STRATA_IQ_SUB64`: bit-exact 16-lane / 8-lane IQ
   expert rows for n_embd=2048 / n_ff=512) **+ #8950** (bit-exact SWAR sign negation for IQ3_XXS / IQ3_S on
   < sm_120). *Gives us*: faster **bit-exact** Qwen4 IQ-expert decode rows on our T4/P40 (sm_75/sm_61 — "< sm_120"
   means they run on our cards). *Our gap*: we have Qwen4 (H 2048, FF 512) gate/up expert kernels covering
   "every expert type unsloth's quant ladder uses" (iq_kernels.cu:798) and IQ2_XXS/IQ2_XS/IQ2_S/IQ3_XXS/IQ3_S
   dots (:112-230), and native_grouped_parity tests IQ2 at 2048×512 (native_grouped_parity.cpp:361) — but our
   8-/16-lane *sub-warp* row dots are written for n_embd 2560 / n_ff 640 (Flash-Next; iq_kernels.cu:1530-1708),
   and we have no `STRATA_IQ_SUB64` / SWAR-sign-negation path. **Check first**: whether our Qwen4 2048×512
   path is already bit-exact sub-warp (then ALREADY-HAVE) or whether the #8945/#8950 SWAR rows are a speed win
   on top. *Backend*: QFN CUDA (sm_75/sm_61). *Exact* (bit-exact). *Effort*: medium (~10-16 h, gated on the
   check). *Risk*: low (bit-exact).

10. **`q8_0_of_bf16` join-on-spawn-failure — #8847** (core: join started threads if `q8_0_of_bf16` cannot spawn
    the rest). *Gives us*: a robustness fix for a **confirmed terminate risk in our code** — our
    `engines/qfn/src/core/native_dense.cpp:144-147` builds a `std::vector<std::thread> pool` with
    `emplace_back` in a loop and joins after; if thread creation throws part-way (a host that cannot spawn 8
    threads — a low-RAM/low-thread box, the 1.3.5 bug-class family), the already-joinable threads' destructor
    calls `std::terminate`. #8847 is exactly the join-on-failure fix. *Backend*: QFN host-side (all). *Exact*
    (no arithmetic). *Effort*: small (~2-4 h). *Risk*: low. **Small, but a real bug in our tree, tied to the
    low-RAM class.**

**Runners-up (strong, just outside the ten):** #9021 (invalidate multi-row CUDA graphs on scratch realloc,
#8955 — a UAF; we have multi-row graphs in verify.cpp `exec_nr_`/`exec_[lv()][T]`, check), #8916 (`STRATA_HC_FAST`
faster bit-exact hyper-connection read for decode — "numbers from other cards wanted", i.e. our T4/P40/gfx1201
are exactly the A/B they ask for), #9106 (MTP GDN VRAM reserve — carried, see 1b), #9013/#8604 (HIP Q8 in-place
+0 MiB — see 1b), #9040 (NativeDense arena slab), #9134 (`--cvec-combine` separate rank-2 control vector — we
have cvec, generate.cpp:1037-1041, the q4lite package + combine is the gap), #9065 (LoRA `--lora`/`--lora-scaled`
on attention/mixer/head — new for QFN; relevant to our lp1-loop-adapter work), #8977 (serve `any_model`), #8860
(the consolidated 8-PR opt-in stack, up to +30.6 % T1 / +43.8 % T2 dec, 31.7K @ 32K, 15.4K @ 1M, 1:1 Basalt
v0.7.2 H2H — an **IDEA**: their Tier-1 0-ULP / Tier-2 performance tiering is the exactness-first philosophy
made into a product; the kernels are sm_80+/Blackwell, NOT-APPLICABLE as ports). **Carried from 12-07, still
open:** #8988 (IDX_FP16 + ROPE_TABLE_LAZY — 12-07 top 10 #9, re-filed DRAFT), #8625/#8624 (gfx1201 SwiGLU / Q5_K
CPU-HIP parity — 12-07 runners-up), #8640 (Metal SF4/NVFP4 — 12-07 runners-up), the Metal decode series
(#8201/#8200/#8199/#8193/#8191/#8190 — 12-07 runners-up), #8529/#8512 (NVMe + OpenZL — 12-07 runners-up),
#8213 (Knapsack expert profiles — 12-07 runners-up), #8605 (dflash2 HIP wave32 — 12-07 top 10 #7).

## 3. Full classified table — the 218 commits since 2026-12-07

Grouped by area. The engine/serve groups get per-commit rows where they matter; the Strata-product groups
(app/Control/GUI/TUI/Models-page/downloads/release/Intel-SYCL) are classified as groups because we do not run
that product / that backend. All 218 are accounted for; a few appear in more than one group, so the per-group
counts are approximate, not a partition.

### 3a. Qwen4 DFlash2 (the new feature) — 9 commits → **PORT** (top 10 #1)

`086fbb763c` (Q4Dflash2 on sm_75+ without STRATA_NV_Q4, pack bounds, causal attention default), `58f233989f`
(stream DFlash2 tokens per round, honour STOP, draft sampled chat), `15eedcdc56` (Control draft flags, DFlash2
VRAM reserve size, clean fallback), `0ea01660ba` (retry narrower verify windows on OOM in serve), `261a0a034e`
(measured window/confidence/tested cards), `4eb20011c3` (app: opt-in DFlash2 for Qwen4 on NVIDIA), `a2234385e9`
(control: pin Qwen4 DFlash2 drafter, wire opt-in NVIDIA for both engines), `79d4c64f2f` (docs + STRATA_BW_Q4_DF2),
`84b1e8307f` (merge owner/gpu-dflash2). See §2 #1.

### 3b. Qwen4 MTP draft layer (Dec-7) + sidecar — 8 commits → **ALREADY-HAVE (graft) / IDEA (sidecar rules)**

`0645bcfe19` (Qwen's 2026-12-07 MTP draft layer for the Unsloth and GSQ-RCO GGUF builds), `7b0dae064f` (the new
MTP.strata sidecar for the .strata tiers + the switch rules: no leftovers, room first, failures keep the old
one, visible, never under a running engine), `4e6fd4ad3d` (tools: `qwen4_mtp_patch` converter for the Dec-7 MTP
head across GGUF and .strata), `bd36db2e13` (app: Load updates an old Qwen4 draft layer to the new version
first), `65edd19ec7` (an installed GSQ-RCO-IQ3_S config is a Qwen4 build), `3517c74add`/`883c9427b3`/`7804fc58fc`
(merges). **ALREADY-HAVE (shape)**: we ported the Dec-7 MTP graft in 1.3.5 (CHANGELOG: "Qwen4-35B-A3B uses the
MTP draft layer Unsloth updated on Dec 7 … a port of Unsloth's own `MTP/graft_mtp.py`, Apache-2.0, credited in
NOTICE.md"; RX 9070 XT median decode 105.0 → 113.0 tok/s). **IDEA**: `7b0dae064f`'s sidecar switch rules (no
leftovers, room first, failures keep the old one, never under a running engine) are a clean robustness pattern
for our draft-layer updates; `4e6fd4ad3d`'s converter is a reference for the GGUF/.strata MTP-head patch.

### 3c. GSQ-RCO (ISTA-DASLab) quant catalog — ~20 commits → **NOT-APPLICABLE (their catalog) / ALREADY-HAVE (formats)**

`0045d6443e`/`22e14549ae`/`72c9c1143d`/`1060ea2a35`/`c105e30774`/`5221944871`/`479f6c31d5`/`40ce101379`/
`f080e78d3b`/`b7286efe8b`/`8ac5606dce`/`7de51d6db0`/`c763f68dbf`/`1344cae5ef`/`f21a30cd38`/`6470d01035`/`77508b35ea`/
`34023badec` (the GSQ-RCO IQ2_S/IQ3_XXS/IQ3_S Control builds, install, scan, run configs, STRATA_SPEC_COST,
docs, tests), `46317ec2f5`/`be46c597ea`/`69318a4df9`/`54b6ae4be1` (native_grouped_parity IQ2 pairs at Qwen4's
2048×512 + native_expert_down_ref_test against ggml's dequantization), `d36fd12bf0` (qwen4_split_gguf: opt-in
`--iq1s-as-iq1m`). **NOT-APPLICABLE**: the GSQ-RCO *builds* are their Control catalog; we ship the Unsloth UD
quants. **ALREADY-HAVE (shape)**: the underlying IQ2_XXS/IQ2_XS/IQ2_S/IQ3_XXS/IQ3_S formats are supported in our
iq_kernels.cu:112-230 and our native_grouped_parity.cpp already tests IQ2 at 2048×512 (:361) — their
native_expert_down_ref_test (the expert *down* formats against ggml's reference) is a test pattern worth borrowing
(**IDEA**). `d36fd12bf0`'s `--iq1s-as-iq1m` is an **IDEA** for our split tool.

### 3d. Intel SYCL / Arc / Xe2 / XMX — ~58 commits → **NOT-APPLICABLE**

`c5b43d08a5`, `f51c0b4f48`, `708f480a19`, `8bd14dcab7`, `3bb88a5aee`, `474d7dc54d`, `62261f0d17`, `ab71b1e49c`,
`f6a3e244a2`, `ae0ba54f21`, `3c17965b4a`, `fcfdffaf14`, `80660181ee`, `ab06bb8473`, `c73dfd4249`, `cee6c552da`,
`d086997d77`, `936178e2a7`, `e657550b28`, `91b7f1adb2`, `2da6177ddc`, `b2efe8825c`, `71e109b844`, `c7ae8583c2`,
`2f48dc4c57`, `983b9d7a20`, `a8fadb672b`, `97d1aa08e3`, `ddc4e2f188`, `33ff874450`, `02c02d3c22`, `b8fb3fec66`,
`ef1b7cea97`, `1d7addffed`, `2c98986769`, `5f1acce518`, `e3e6248598`, `70f5248141`, `cfe3077c71`, `8ab67163f4`,
`a95b143616`, `acb0614218`, `5f96175274`, `8ddaf6b02e`, `28f64c8033`, `e31c7808ba`, `d080809d13`, `2c2e7d522d`,
`dbbf3469ed`, `891d9bfde9`, `48db640ebb`, `ef30701b37`, `eccbb7f242`, `d0974216df`, `18d5ac66fb`, `3c18849d1e`,
`1d604a3e28`, `2221a2725e`, `1b11ee7b25`, `969fdaa19c`. **NOT-APPLICABLE** — Intel Arc / SYCL / Xe2 / XMX /
Level Zero only; we do not run Intel. One **exactness finding** worth noting: `48db640ebb` (GATE-INTEL: 128K with
`--kv-resident 32768` changes the answer from the first token and is 15 % slower on a B70) — a data point that
`--kv-resident` can change the answer; **check** our `--kv-resident` exactness (we carry it; the 1.3.5
resident-elastic work assumes it). `891d9bfde9`'s rule (a drafter picked by name is not started for a build that
does not fit the card) is an **IDEA** for our drafter sizing.

### 3e. Strix Halo (gfx1151) / RDNA23 exact — 5 commits → **NOT-APPLICABLE / IDEA source**

`3d0533f4b5` (merge f-strix-fixed), `5ce05eef12` (q4_hc.cu: include q4_gemv.hpp — the halo dense Q8 GEMV falls
back to gemv_s8f; found by the Windows HIP build of the merge), `f5f11e0b36` (Control: the .strata builds start
with the engine's EXACT form on a matched Strix Halo and on a gfx1100), `f342347a7a` (STRATA_RDNA23_EXACT takes
the fused hyper-connection read only for N = 1), `03eb05d066` (STRATA_HALO_Q4_EXACT: say that --spec 4-8 is a
capability of the switch, not plain-identical). **NOT-APPLICABLE** — Strix Halo is gfx1151 and gfx1100 is RDNA3;
we run gfx1201 (RDNA4). **IDEA source**: `f342347a7a` (the fused HC read only for N = 1 under an EXACT switch)
and `03eb05d066` (saying --spec N>1 is a capability of an exact switch, not plain-identical) are exactness-honesty
patterns for our RDNA4 HC-read / spec work.

### 3f. Windows fixes — 8 commits → **flagged in §1 (bug classes)**

`e5e06725c7` (#8132 ANSI code-page path), `97ef5ded8b` (#8413 keep VRAM+RAM free), `c2ad66d28b`/`7e5c253c9c`/
`b1e4fe1db0` (Windows RX 9000 verify-window helper thread + STRATA_GFX12_DEFAULTS=0), `f0ba0f79a3`
(`__grid_constant__` sm_60/61 Windows nvcc), `9823fc9832` (q4_elastic.cu Windows HIP), `fab640f3d2` (split:
Windows CUDA MSVC 19.44 + CUDA 12.4, 3x V100). See §1a/1b/1d.

### 3g. Engine choice / arch / multi-GPU — 4 commits → **IDEA / check**

`4c896a10e4` (pick the CUDA build by the cards that run the model — §1a), `f272a235fc` (a start hashes the
engine it picks, not every installed copy, #7622), `718afa8f9f` (update: one engine decision per run, the full
hash of every installed engine copy read once, #7614), `226809ffb5` (route replicas by capacity and observed
speed, #7825). **IDEA / check**: `4c896a10e4` (build selection by card, §1a); `f272a235fc`/`718afa8f9f` (hash
the engine you pick, not every copy — a clean rule for our --update engine selection); `226809ffb5` (replica
routing by capacity + observed speed — multi-GPU, IDEA).

### 3h. serve / engine robustness — 7 commits → **IDEA**

`1a8001cf76` (a STOP sent right after a GEN line is not lost, #8275), `7904b010ef` (a line handled before a
queued GEN does not clear its STOP), `0bf690c8ba` (a prefix the chat template will not render alone no longer
refuses the request, #8183/#8370/#8420), `a16119dac5` (a code fence glued to `</think>` ends the thinking — empty
answers with GSQ-RCO-IQ3_XXS), `be5cfe6511` + `aa611eaf72` (scan prompt_cache_root past a short Qwen4
reasoning-effort turn, #7919 — **reverted**: the root-checkpoint split costs 16-38 % of 4K prompt speed on cards
where the model spills; back to 0.1.75.1 behaviour, returns next update with a rule that doesn't cost single
chats), `2e2190a2e7` (a borrow that finds its donor gone prefills plainly — a cache miss never ends the process,
#7648/#7699). **IDEA**: `be5cfe6511`/`aa611eaf72` are a **measured negative result** on prompt_cache_root — we
carry `--prompt-cache-root` (generate.cpp:993, default 2048); the revert's lesson (a root-checkpoint split costs
16-38 % of 4K prompt speed on spill cards) is a warning for any prompt-cache-root work, and #9088 (below) is the
re-landing with a "skip turns shorter than prompt_cache_root" rule. `2e2190a2e7` (a cache miss never ends the
process) is a rule to check our conversation cache against. `0bf690c8ba`/`a16119dac5` are serve chat-template /
thinking robustness rules for our serve/.

### 3i. Qwen4 model / serve config robustness — 8 commits → **NOT-APPLICABLE (their app) / a few IDEA**

`7716e82cb4` (Loop stays on when a run config's model_name is changed, #8403), `01ac83cada` (a GGUF of the
person's own keeps its draft layer and Loop, #8472/#8092), `5179f838f3` (a thinking level saved in the installed
config is not replaced by the level of that start), `789db5979d` (a value a person set by hand is never
overwritten by a launch, #8489), `dbba221fbc` (agent prompt: ask for a written answer at the end of tool work,
#8170/#8141/#8109), `2bc34b1bb1` (a Qwen4 install uses the PLE table already on disk, #8196), `8a25bfefd7` (a
prepared Qwen4 trunk is current by what it was made from, not by file times, #8476), `611dcf068a` (the trunk
stamp covers the split arguments, the pack follows its trunk). **NOT-APPLICABLE** (their app/config). **IDEA**:
`8a25bfefd7` ("current by what it was made from, not file times") and `789db5979d` ("a hand-set value is never
overwritten") are state_epoch-style rules for our --update / config migration; `2bc34b1bb1` (use the PLE table
already on disk) relates to our pk2 PLE work.

### 3j. Benchmarks / docs (community) — ~21 commits → **NOT-APPLICABLE as ports / data points (§5)**

`6ba60632dd` (3x RTX 2080 Ti layer split auto vs tuned), `104571a3f1` + `c89209899a` (**RX 9070 XT 16 GB Linux
HIP** benchmark + context sweeps — our card), `559c5cb952` (RX 6900 XT / Q6_K 384K, custom gfx1030), `994efaab13`
(RTX 4070 Ti UD-IQ4_XS), `a2bf0724a6` (Q4_K_M on 2 consumer GPUs, split PLE + MTP out), `ec394a6442`/`ece35a3db9`
(RTX 4070 12 GB UD-Q4_K_XL + a vLLM version correction), `4ece090be1` (MI50 32 GB gfx906 Q8_0 + MTP),
`76ce666d84` (GTX 1080 Ti + Quadro P6000 — **sm_61**), `d787fe94de` (Quadro P6000 + SSE4.2 Xeon X5670),
`c783ad08ee`/`7b5a7bbbfa` (bench index + structured issue reports), `fbd2b8b0ba`/`04b96bfaac` (R9700 gfx1201
ISTA-DASLab GSQ-RCO IQ2_S/IQ3_XXS + MTP), `77508b35ea`/`46317ec2f5`/`be46c597ea`/`69318a4df9`/`54b6ae4be1`/
`34023badec` (docs + parity tests, see 3c). **NOT-APPLICABLE as ports** (community benchmark reports); the ones
for our cards (RX 9070 XT, sm_61 1080 Ti/P6000) are data points worth keeping (§5).

### 3k. Release / packaging / feed / updater — ~9 commits → **NOT-APPLICABLE**

`1bc51639e9` (build the CUDA 13 strata-q4-lite with -DQ4LITE_BW_Q4=ON), `93ee5f2665` (an attach may hold a
platform back), `4b368bb35d` (a release that ships no Mac app), `a12a15cdd4` (held_installers), `cf2cee1d66`
(assemble_release --app-url-base), `a6d6902876` (check_release.py reads held_feed_controls), `3c18849d1e` (Linux
SYCL AOT min_runtime), `e31c7808ba`/`2c98986769` (release.json / Control 0.1.78). **NOT-APPLICABLE** — their
release process.

### 3l. Telemetry / Monitor — 4 commits → **NOT-APPLICABLE / IDEA**

`47e6609e33` (no drive-temperature probe on Windows unless STRATA_DRIVE_TEMP=1, #7682), `d570eaad2b` (an AMD
card's temperature is the junction/hotspot, edge only when there is none, #7198), `2da6177ddc`/`b2efe8825c`
(SYCL per-PCI gpustat / telemetry). **NOT-APPLICABLE** (their app Monitor). **IDEA**: `d570eaad2b` (AMD
junction/hotspot temperature, edge only when there is none) if we ever read card temperature.

### 3m. Strata app / Control / GUI / TUI / Models-page / downloads / scan / reset — ~60 commits → **NOT-APPLICABLE**

`e1fa6a33b`-class app/host/Control/GUI/TUI/Models-page/downloads/scan/reset commits (the GUI-0229 / GUI-B /
TUI-0177 merge tips, the Models-page custom-build rows, the first-run wizard, the progress panel, the Linux glass
blur, the AppImage builder, the French strings, the scan/download churn, the A9/A14/A19/A20/A21 handlers, the
settings state_epoch, the LAN sharing switch, etc. — lines 89-151 and their merges). **NOT-APPLICABLE** — this
is Strata's desktop app / Control / Terminal / Models page; we do not run that product (we have serve/ +
saguaro.py). A few rules are **IDEA** (the background download service with a queue / pause / resume / Verifying
phase, the `strata scan` model discovery, the settings **state_epoch** on every run config, "prepared packs carry
the version of the tool that wrote them and are made again when stale") — the same IDEA set the 12-07 survey
noted (§2h there); not re-listed commit by commit.

### 3n. Metal build hygiene — 2 commits → **check / IDEA**

`d726d0f419` (metal stubs: kq512_rows / kq512_gu_rows take the `direct` flag — Metal link), `be803c2e05`
(verify.cpp: nv8211_batch_wide outside `#ifdef STRATA_Q4_OPT` — Metal and non-q4_lite builds). **check / IDEA**:
our Metal engine (engines/qfn/metal) is a separate implementation; these are their build/link hygiene fixes (a
stub taking a flag so the link resolves; a kernel moved outside an ifdef so non-q4_lite builds compile). The
*pattern* (a stub that says so by name, a kernel gated so every build compiles) is the same family as our 1.3.5
"Metal now has the stub that says so by name" fix (CHANGELOG:33).

### 3o. Misc engine / multi-GPU / PLE — 3 commits → **check / IDEA**

`3d1403a3e7` (peer experts: order the P2P test memset before the test copy, #7843), `188b6b1f0b` (ngram: skip
the PLE read-ahead hints only for a locked table, #7930), `2e2190a2e7` (see 3h). **check / IDEA**: `3d1403a3e7`
(a P2P test ordering fix — multi-GPU peer experts); `188b6b1f0b` (PLE read-ahead hints for a locked table —
relates to our pk2 PLE work and `--ple-io`).

## 4. Full classified table — the 252 open PRs since 2026-12-07

Grouped by title prefix and relevance. The [Engine] group is sub-grouped by relevance to our hardware/models;
the rest are classified as groups. Within [Engine], the PRs that touch our hardware or models and are not
already in §2 get their own rows; the remainder are grouped with the reason. Counts are from
scratch/Niko1221_Strata.prs.txt.

| group | count | call |
|---|---|---|
| **[Engine] — Qwen4 DFlash2 / drafting / spec / MTP** | ~16 | see §2 #1 + below |
| **[Engine] — our AMD card (gfx1201 / gfx12 / RDNA4)** | ~12 | see below |
| **[Engine] — our T4 / Turing / sm_75 and P40 / Pascal / sm_61** | ~8 | see below |
| **[Engine] — small-card / low-VRAM / low-RAM / batch / KV** | ~14 | see §1b/§1c + §2 |
| **[Engine] — serve / streaming / tools / chat-template** | ~16 | see below |
| **[Engine] — CPU / AVX / quant kernels (osnoser1 + series)** | ~10 | IDEA sources |
| **[Engine] — other NVIDIA (sm_80/86/89/90/120, Ampere/Ada/Hopper/Blackwell)** | ~14 | **NOT-APPLICABLE** as ports; idea sources |
| **[Engine] — other AMD (gfx1010/1030/1100/1102/906/908, RDNA1/2/3, Polaris/Vega/MI50)** | ~14 | **NOT-APPLICABLE**; idea sources |
| **[Engine] — Intel SYCL / Arc** | ~12 | **NOT-APPLICABLE** |
| **[Engine] — Metal / Mac / M5** | ~8 | **NOT-APPLICABLE** (M5-specific) / carried |
| **[Engine] — Vulkan** | 1 | **NOT-APPLICABLE** (#8630 Vulkan backend for Inkling-2 — IDEA for a future backend) |
| **[Engine] — model-agnostic / geometry / tooling / loop** | the rest of [Engine] | triaged individually below |
| **[GUI]** | ~40 | **NOT-APPLICABLE** (Strata's desktop app) |
| **[TUI]** | ~22 | **NOT-APPLICABLE** (Strata's Terminal UI) |
| **[Benchmark]** + docs(bench) + Community | ~40 | **NOT-APPLICABLE** as ports; the ones for our cards are data points (§5) |
| **[Docs]** + docs: | ~8 | **NOT-APPLICABLE** |
| **[Other]** (packaging, CI, scan, Docker, parser) | ~20 | mostly **NOT-APPLICABLE**; a few IDEA |

### 4a. [Engine] Qwen4 DFlash2 / drafting / spec / MTP — see §2 #1, plus:

`#8806` (auto block-input, +113 % struct — §2 #1), `#9076` (batch auto-backoff — §2 #1), `#8807` (Metal DFlash2
— §2 #1), `#8809` (gfx1201/gfx1100 — §2 #1), `#8854` (HIP DFlash2 fast kernels, DRAFT — §2 #1), `#9067`
(deferred taps — §2 #1), `#8777`/`#8805` (3090 DFlash2 numbers — §2 #1), `#9029` (LoopMax recurrent speculative
verification + 2-block DFlash2 chaining, DRAFT — **NOT-APPLICABLE**, Loop is a model feature we do not run),
`#8528` (apply fuse_head_gr in the mix_q8 branch + deduplicate the MTP Q8_1 quantize — **check** our verify/mtp
fuse_head_gr + MTP Q8_1), `#8570` (fix native expert dispatch in fused multi-slot MTP drafting — **carried**,
12-07 §3e "check our fused MTP"), `#8683` (honor explicit MTP confidence for Qwen4 GGUF — **check** our
`--spec-min-p`/`--mtp-conf`), `#8610` (report model and sidecar dimensions on an MTP mismatch — **carried IDEA**,
12-07 §3e), `#8979` (clear only the used suffix index slots on reset — **check** our suffix drafter reset),
`#9072` (probe unmeasured wider lookup sizes when a shorter lookup beats MTP — **IDEA** for our draft policy),
`#9018` (setup: give the Qwen4 GGUF drafter runtime the chosen draft vocabulary — DRAFT, **IDEA**; we have
`--draft-vocab`, ALREADY-HAVE shape per 12-07 §4).

### 4b. [Engine] our AMD card (gfx1201 / gfx12 / RDNA4) — ~12:

`#8791` (HIP gfx12 fused int8 down, STRATA_PF_FUSED_IQD — **PORT** §2 #4), `#8795` (HIP Q4_K down in
moe_fused_iq — **PORT** §2 #4), `#9013` (HIP Q8_INPLACE +0 MiB, DRAFT — §1b), `#8604` (dense Q8 budget + HIP
INPLACE — §1b), `#8530` (gfx1200 hipBLASLt tuning table for hipBLASLt 1.5.0, RX 9060 XT, ROCm 10.2, DRAFT —
**carried IDEA**, 12-07 §3a: a tuning-table pattern; gfx1200 is the sibling of our gfx1201), `#9012` (HIP int8 KV
decode attention without the FP8 branch, no register spill on gfx1100, DRAFT — **IDEA** source; gfx1100 is RDNA3,
not ours, but the int8-KV-decode-attention pattern is relevant), `#8877` (STRATA_RDNA23: take the RX 6700 /
6750 XT, the other desktop Navi 22 cards — **NOT-APPLICABLE**, RDNA2), `#8889`/`#8893`/`#8894`/`#8987` (tuandat3019
HIP RDNA Wave32 dense MMVQ / repacked MoE / verify-window kernels / gfx1030 bitwise Q6_K, DRAFT — **NOT-APPLICABLE**
as ports, gfx1030/gfx1100; **idea sources** for RDNA4 kernel work), `#9016` (gfx1100 Wave32 kernels + launcher
fixes — **NOT-APPLICABLE**, idea source), `#8878` (strata-inkling HIP: drop captured graphs before the picture
reader regrows sc_x_bf16_ — **check** our Inkling HIP graph invalidation; we run IK2), `#9101` (Inkling HIP linking
on Linux with PIE — **check** our ik2 HIP build; §1d-adjacent).

### 4c. [Engine] our T4 / Turing / sm_75 and P40 / Pascal / sm_61 — ~8:

`#8965` (fused_gr: support LR=256 in gr_up75_kernel (sm_75) and sm_75 T=8 down_tg=4 — **ALREADY-HAVE (shape)**:
our gr_up75_kernel already carries LR=256 for Qwen4 (fused_gr.cu:451, "TAIL … 0 (Qwen4, LR 256)") and has
down_tg (fused_gr.cu:1230, SAGUARO_GR_DOWN_TG, capped at 3); the T=8 down_tg=4 is a small addition to verify),
`#8945`/`#8950` (bit-exact IQ expert rows Qwen4 2048×512 + SWAR sign negation IQ3 < sm_120 — **PORT** §2 #9),
`#8990` (volta sm_70: faster qwen4 prompt reading, tensor-core expert tiles for iq3_s/iq4_xs, STRATA_PF_HMMA —
**NOT-APPLICABLE** as-is (Volta sm_70; we run sm_75/sm_61), **idea source** for sm_75 HMMA expert tiles),
`#8916` (STRATA_HC_FAST faster bit-exact HC read — runner-up), `#9128` (CUDA dense_i8_tc_mmvq: handle T=33..64
with dim3(grid, 2u) in STRATA_WINDOW_MAX_T=8 builds — **check** arch; int8 TC is sm_75+-relevant, our T4 has
int8 tensor cores; a batch-window range fix), `#8717` (2x GTX 1080 Ti sm_61 layer split UD-IQ4_XS — benchmark,
§5), `#8527` (qsa_select __match_any_sync histogram on sm_70+ and NQ=16 block_scores_dx — **carried IDEA**,
12-07 §3b), `#8722` (qsa_select_bench_f16 CUDA CTest for STRATA_SELECT_F16=3 — **NOT-APPLICABLE**, their test infra).

### 4d. [Engine] small-card / low-VRAM / low-RAM / batch / KV — see §1b/§1c + §2 #2/#5/#6/#8/#10:

`#8765` (--batch VRAM/crash — §2 #2), `#9037` (Low-VRAM Elastic VMM KV — §2 #5), `#9107` (lazy elastic evict —
§2 #5), `#8908` (--kv-pool — §2 #5), `#9092` (CUDA_STACK_BYTES — §2 #6), `#9093` (EVICT_VRAM_PAGE_CACHE — §2 #8),
`#8985` (ARENA_CACHE_DROP — §2 #8), `#8847` (q8_0_of_bf16 join — §2 #10), `#9040` (NativeDense arena), `#9013`/
`#8604` (HIP Q8 inplace), `#9106` (MTP GDN VRAM reserve), `#8919` (AUTO NO-BORROW), `#9096` (explicit-prefill-step),
`#8740` (UMA auto expert cache clamp — **NOT-APPLICABLE**, UMA/iGPU/Strix), `#9063` (log effective cap and source
in pin-by-need arena — **IDEA**, a diagnostic), `#9099` (iGPU prompt chunk from OS-giveback memory —
**NOT-APPLICABLE**, iGPU SYCL).

### 4e. [Engine] serve / streaming / tools / chat-template — ~16:

`#9105` (serve: set TCP_NODELAY and drain queued token bursts on SSE — **ALREADY-HAVE (TCP_NODELAY)**:
serve/test_server.py:3606 NoDelayStreaming / test_sse_sets_tcp_nodelay; the "drain queued token bursts" half is
a **check**), `#9051` (a reply that ends on the first characters of a closing tag does not show them as text —
**check** our serve streaming close; we carry SAGUARO_LATE_CLOSE for GLM's second `</think>`, serve/server.py:981,
a different case), `#9052` (opt-in `tool_name_case: fold` takes a declared tool written in another case, #5904 —
**check** our tool-name handling; 12-07 noted d13958857 collapsed mcp__a__b spelling), `#8691` (give each
thinking block on /v1/messages a signature that is not empty — **check**; we have /v1/messages Anthropic,
serve/server.py:1/8), `#8675` (MCP: read a picture a tool left as base64 in its text — **check**; we have base64
image handling, serve/server.py:3197, and tool-result pictures as a text note for no-vision Hy4, :177), `#8679`
(drop an empty `<tool_call></tool_call>` held beside a real tool call — **check** our tool-call parsing; 12-07
noted ed6c43953 damaged-args), `#8563` (an echoed tool call renders in the order the model wrote its arguments —
**IDEA**), `#8562` (a Qwen4 reply after a spent thinking budget keeps the next turn's reuse — **carried IDEA**,
12-07 §3e), `#9103` (opt-in reasoning_loop_recovery "wrap" mode — **IDEA** for our serve reasoning-loop
handling), `#9104` (expose the last prompt token's hidden state during generation, DRAFT — **IDEA**), `#8977`
(serve any_model: every model name gets the loaded model — **IDEA**), `#8662` (opt-in token-savings ledger —
**IDEA**), `#8787` (render Qwen4 tool history on older Jinja versions — **check** our Jinja version floor),
`#8840` (a model of the person's own keeps its picture reader when the engine reads pictures — **IDEA**),
`#8655` (honor --ple-io for standalone Qwen4 on CUDA and HIP — **check** our --ple-io; relates to pk2),
`#8847` (see §2 #10).

### 4f. [Engine] CPU / AVX / quant kernels (osnoser1 + the community series) — ~10 → **IDEA sources**:

`#8526` (cpu/iq_avx512: VPOPCNTDQ sign decode for 2+ token IQ2_XXS/IQ2_XS/IQ3_XXS gate/up on Zen 5 — **IDEA**;
Zen 5-specific, but our CPU lane carries AVX-512 IQ work), `#8572` (restore the dot_q5_K_q8_K_zmm body that
passes the golden reference — **IDEA**, a q5_K zmm golden), `#8945`/`#8950` (see §2 #9), `#8738` (int8 prompt
kernels for i-quant downs IQ2_XXS..IQ3_S/IQ4_XS on top of 0.1.76 — **NOT-APPLICABLE** as-is if sm_80+; **check**
arch; idea source for the int8-prefill family carried from 12-07 #1), `#9073` (moe_fused_iq: register-lean
cur_slot loop on sm_80+, reduces sm_86/sm_89 spills — **NOT-APPLICABLE** (sm_80+), **idea source** for our
moe_fused_iq), `#8753` (the golden compare's name match uses \w, not a literal w — **NOT-APPLICABLE**, their test),
`#8635` (cover the SwiGLU Q8_0 rounding boundary in fusion tests, DRAFT — **IDEA** test pattern for our fused
SwiGLU exactness), `#8864`/`#8865` (build the Arm quant tier without i8mm — SIGILL on M1; NEON q8_0 dot:
accumulate with vmla to match the oracle under GCC — **NOT-APPLICABLE** (Arm/M1; our Mac is Metal, not Arm-CPU
quant), idea source), `#8863` (release mapped pages at the kernel's page size, 16 KiB-page kernels — **check**
our page-size handling on a 16 KiB-page host).

### 4g. [Engine] other NVIDIA (sm_80/86/89/90/120) — ~14 → **NOT-APPLICABLE** as ports, idea sources:

`#8778` (bit-exact Qwen4 kernels for sm_86, opt-in, 3090 decode +8 % / Q4_K_M prompts +12 % — **NOT-APPLICABLE**
(sm_86), idea source), `#8804` (sm_86 q4_lite: enable bit-exact PF_HC_REGION and PF_FUSE_COMBINE_WRITE by
default — **NOT-APPLICABLE** (sm_86)), `#8860`/`#8948`/`#9141` (the consolidated CUDA stack + recommended
Blackwell/Ampere Tier-1/Tier-2 defaults + the mega VRAM-serving stack — **IDEA** (0-ULP tiering), §2 runners-up),
`#9069` (HC SoA128 / fused_gr fmaf parity / GDN Pipe T8 — **PORT** the fmaf fix, §2 #7; the kernels sm_80+/sm_120),
`#9082` (Busy-Aware Prefill Cap + CUDA Green Contexts — **check** arch; green contexts are CUDA 12.x sm_70+? a
serving-concurrency idea), `#9090` (hoist RMSNorm weight loads above reductions — **IDEA** micro-opt), `#8583`
(compute_89 PTX last for Hopper — §1a), `#8717`/`#8871`/`#8884`/`#8946`/`#8953`/`#8981`/`#8842`/`#8896`/`#8925`
(benchmarks for 3060/5070 Ti/5060 Ti/3090/5070 Laptop/5060 Laptop — §5 data points), `#8698`/`#8704`/`#8805`/
`#8837`/`#8857` (5080/5090/3090 benchmarks — §5), `#8688`/`#8694` (peer_experts Windows / --peer-device 0 —
§1d / NOT-APPLICABLE), `#9043`/`#9044`/`#9046` (C1-12 Main card / C1-21 trellis stream floor / C1-15 batched-slot
drafts 0 0 diagnostic — §1a / NOT-APPLICABLE / IDEA).

### 4h. [Engine] other AMD (gfx1010/1030/1100/1102/906/908, RDNA1/2/3) — ~14 → **NOT-APPLICABLE**, idea sources:

`#8575`/`#8576` (gfx1010 RDNA1 build + K-quant byte-sums with v_sad_u8 — **NOT-APPLICABLE** (RDNA1), idea source;
12-07 §3e noted these), `#8877` (RX 6700/6750 XT RDNA23 — §4b), `#8987` (gfx1030 bitwise Q6_K Wave32 — §4b),
`#9012`/`#9016` (gfx1100 — §4b), `#8886`/`#8897`/`#9119`/`#9120` (Windows gfx906 / gfx906 mi50 bringup,
heterogeneous Wave64/Wave32 HIP 5.7 — **NOT-APPLICABLE** (gfx906/MI50, Windows)), `#8889`/`#8893`/`#8894`
(RDNA Wave32 — §4b), `#8760` (Qwen4 GSQ-RCO IQ2_S on RX 7600 XT gfx1102, standalone speeds to 90K — §5 data
point), `#8638` (4x MI100 gfx908 Q8_0 — §5), `#8537` (Strix Halo gfx1151 Windows docs — NOT-APPLICABLE),
`#9121`/`#9122` (TUI: the AMD card HIP_VISIBLE_DEVICES chose / HIP on an RX 6000 with a generic-kernel rocBLAS —
**NOT-APPLICABLE** (TUI; RX 6000), the rocBLAS-generic fallback is an idea source).

### 4i. [Engine] Intel SYCL / Arc — ~12 → **NOT-APPLICABLE**:

`#8568`, `#8633`, `#8639`, `#8763`, `#8920`, `#8930`, `#8984`, `#8986` (KV streaming bounds + STRATA_KV_SHORT_FAST
— the graph-eviction-across-variants half is an idea source), `#9075`, `#9083`, `#9099`, `#9135`, plus the
sycl: commits' PRs. **NOT-APPLICABLE** (Intel). `#8986`'s "evict window graphs across variants" is an **IDEA**
for our verify-graph eviction.

### 4j. [Engine] Metal / Mac / M5 — ~8 → **NOT-APPLICABLE (M5) / carried**:

`#8640` (Metal-native SF4/NVFP4 — **carried** 12-07 runner-up), `#8844` (route native .strata experts in Metal
streaming prefill, DRAFT — **carried/IDEA**), `#8808` (Metal --loop-adapter loads Looped-Qwen4 — **NOT-APPLICABLE**,
Loop), `#8870` (reuse installed Qwen4 Metal files when applying settings, DRAFT — NOT-APPLICABLE, app), `#9079`
(fix Qwen4 Metal reload doubling the metal/<build> gguf-dir path, DRAFT — **check** our Metal path handling),
`#9014` (forward Qwen4 Loop and PLE setup options on macOS, DRAFT — **check** our Mac PLE setup), the Metal decode
series (#8201 et al — **carried** 12-07 runner-up). M5-specific items (matrix-unit, macOS 26, COOP_K4) are
**NOT-APPLICABLE** to our M2 (12-07 §5).

### 4k. [Engine] model-agnostic / geometry / tooling / loop — the rest:

`#9036` (round the elastic KV cells up to a 4-cell page, C1-04 — **ALREADY-HAVE**: layer.cpp:712 page_size 4,
:816 rounds cells up to pages), `#9062` (keep the chunk-512 prompt tail when --chunk is above 512, Inkling,
DRAFT — **check** our IK2 prefill chunk; we run Inkling), `#9065` (LoRA --lora/--lora-scaled — runner-up),
`#9134` (q4lite cvec + --cvec-combine — runner-up; we have cvec), `#8764` (accept a pack whose expert table
carries the MTP layer — **check** our pack handling), `#8976` (the native dense loader keeps the first of the
splitter's duplicate tensors and skips the ones the canonical table lacks — **check** our native_dense loader;
ties to #8847), `#8873`/`#8875`/`#8612` (the trained context is the model file's context_length, not the
compiled 262144 — false warning at 1M; fall back to GGUF context_length for rope_cfg.orig_ctx — **carried IDEA**,
12-07 §3e #8612, **check** our GGUF rope load), `#8876` (share the stage RoPE table across batch slot sessions —
**IDEA** for our batch RoPE), `#8847` (§2 #10), `#8976`/`#8977`/`#8978`/`#8979`/`#8981` (serve/tooling misc —
see 4e), `#8863` (16 KiB-page kernels — 4f), `#9034` (skip the ggml GPU reference test in release builds —
**NOT-APPLICABLE**, their test), `#9025` (keep engine-exit tests independent of the Linux realtime limit —
**NOT-APPLICABLE**, their test), `#9021` (CUDA graph UAF — runner-up), `#9022` (fix =0 env-flag polarity
conflicts across 7 switches — **check** our STRATA_/SAGUARO_ switch polarity; a real bug class), `#9023`/`#9024`
(profile environment for slot drafting diagnostics / drop stale cache affinity for single-slot Qwen4 replicas,
DRAFT — NOT-APPLICABLE, app), `#9118` (show the compiled geometry when a native expert blob size mismatches —
**IDEA** diagnostic), `#8856` (serve e2e tests: start with no installed engine — **NOT-APPLICABLE**, their test),
`#8847` (§2 #10), `#8767` (§1d), the `[TUI]`/`[GUI]`-tagged MarrasFederico fixes (NOT-APPLICABLE).

### 4l. [GUI] / [TUI] / [Benchmark] / [Docs] / [Other] — **NOT-APPLICABLE** as groups:

~40 [GUI], ~22 [TUI], ~40 [Benchmark]/docs(bench)/Community, ~8 [Docs], ~20 [Other] (packaging, CI, scan,
Docker, parser fixes for their app). We do not run Strata's app/TUI; the benchmark reports for our cards are
data points (§5); the [Other] packaging/CI/scan/Docker items are their process. A few **IDEA** (the #8630 Vulkan
backend for Inkling-2 as a future-backend idea; #8587 continue model discovery when the parent contains only
companions; #8790 accept Unsloth Dec-7 (9bf1758) shard 1 hashes — **check** our Unsloth hash pins, since 1.3.5
grafted the Dec-7 MTP block and the shard bytes changed).

## 5. ALREADY-HAVE (our file:line) — do not re-port

| upstream item | our counterpart |
|---|---|
| #9105 SSE TCP_NODELAY | serve/test_server.py:3606 NoDelayStreaming / test_sse_sets_tcp_nodelay (the "drain bursts" half is a check) |
| #9036 elastic KV 4-cell page | engines/qfn/src/core/layer.cpp:712 (page_size 4), :816 (rounds cells up to pages) |
| #8965 fused_gr LR=256 sm_75 | engines/qfn/src/kernels/cuda/fused_gr.cu:451 (gr_up75_kernel TAIL "0 (Qwen4, LR 256)"), :1230 (down_tg) |
| #8859 PcieAuto (the mechanism) | engines/qfn/src/program/generate.cpp:907-911 (pcie_frac, pcie_frac_auto, pcie_probe_gbps) — the fast-link *rule* is the gap |
| #8908 --kv-pool (shape) | engines/qfn/src/core/layer.cpp:1538 (kv_pool_bytes), :3260 ("kv pools (vram-elastic arrays)") |
| Dec-7 MTP graft | CHANGELOG.md 1.3.5 (Unsloth MTP graft, port of graft_mtp.py; 9070 XT 105→113 tok/s) |
| GSQ-RCO IQ2/IQ3 formats | engines/qfn/src/kernels/cuda/iq_kernels.cu:112-230 (IQ2_XXS/XS/S, IQ3_XXS/S dots), :798 (Qwen4 2048×512 gate/up); native_grouped_parity.cpp:361 (IQ2 at 2048×512) |
| #9134 cvec (shape) | engines/qfn/src/program/generate.cpp:1037-1041 (cvec_files, --cvec-mode/--cvec-dir); the --cvec-combine rank-2 is the gap |
| #8977 any_model / #9065 LoRA / #9103 reasoning-loop-wrap | not present (new) — listed as IDEA/PORT, not ALREADY-HAVE |
| gfx12 fused int8 prompt experts | engines/qfn/include/strata/core/gfx12_platform_defaults.hpp (SAGUARO_PF_FUSED on by default for gfx12, Linux) — the Q4_K *down* is gfx11-only (moe_fused_iq.cu:91), the gap |

## 6. NOT-APPLICABLE — the reasons, by class

- **Strata's app/Control/GUI/TUI/Models-page/downloads/scan/reset** (~60 commits, ~40 [GUI], ~22 [TUI], much of
  [Other]): we do not run that product; we have serve/ + saguaro.py. (A few rules are IDEA — §3m.)
- **Intel SYCL / Arc / Xe2 / XMX / Level Zero** (~58 commits, ~12 PRs): we do not run Intel. (One exactness
  finding carried — §3d `--kv-resident`.)
- **Vulkan** (#8630): we do not run Vulkan; an IDEA for a future backend.
- **Other NVIDIA architectures** (sm_80/86/89/90/120, Ampere/Ada/Hopper/Blackwell — ~14 PRs): we run sm_75 (T4)
  and sm_61 (P40); Blackwell-only items especially. Idea sources noted.
- **Other AMD architectures** (gfx1010/1030/1100/1102/906/908, RDNA1/2/3, Polaris/Vega/MI50 — ~14 PRs): we run
  gfx1201 (RX 9070 XT); several are idea sources for RDNA4.
- **Strix Halo / gfx1151 / gfx1100 / M5-specific Metal** (matrix-unit, macOS 26, COOP_K4): our AMD is gfx1201,
  our Mac is M2.
- **Windows-specific runtime items** (Windows HIP VMM/WDDM, Windows peer_experts, Windows RX 9000 verify-window):
  our HIP card is Linux. The Windows *build/setup* items are flagged in §1d (they bear on our source builds).
- **Loop** (Qwen4-35B-A3B-Loop, LoopMax, --loop-adapter): a model feature we do not run (our lp1-loop-adapter
  branch is separate WIP; not this survey's concern).
- **Their release/packaging/feed/updater/Docker/tests** (~9 commits, ~20 [Other], several test PRs): their process.
- **The q4lite k_hc_nd / HC_SOA128 / GDN_PIPE_T8 sm_80+/sm_120 perf kernels**: our cards are sm_75/sm_61 (the
  *fmaf parity fix* in #9069 is the exactness exception — §2 #7).

## 7. GPU tests left for the manager (none run here — no builds, no GPU, no engine, no nvidia-smi/rocm-smi)

The plan names no test modules, so none were run. Every port above needs a card A/B or a build before it lands;
the checks below are the ones this survey could not do off-card:

1. **RX 9070 XT (gfx1201, HIP, Linux)**: Qwen4 DFlash2 by name (§2 #1, #8809) — confirm our QFN's Qwen4 geometry
   runs the DF2P pack and the +26-30 %-after-long-prompts class of gain, with the golden/KL gate; the gfx12
   Q4_K-down / fused-int8-down (§2 #4, #8795/#8791) on UD-Q4_K_XL; the HIP Q8 in-place +0 MiB (§1b, #9013);
   PcieAuto on gfx1201 (§2 #3 — confirm it engages on gfx1201, not just gfx1100).
2. **T4 (sm_75, CUDA)**: Qwen4 DFlash2 on sm_75+ (§2 #1, 086fbb763c); the bit-exact IQ expert rows / SWAR sign
   negation (§2 #9, #8945/#8950) decode A/B on UD-IQ4_XS / IQ3 quants; CUDA_STACK_BYTES (§2 #6, #9092) VRAM
   saving + 0-ULP; the fused_gr fmaf parity audit (§2 #7, #9069) — confirm whether our gr_down_q8 fast path is
   bit-exact; dense_i8_tc_mmvq T=33..64 (§4c, #9128) on a batch window.
3. **P40 (sm_61, CUDA)**: the `__grid_constant__` sm_60/61 Windows-nvcc check (§1a, f0ba0f79a3) — only if we
   build sm_61 on Windows; the bit-exact IQ rows on sm_61 (§2 #9).
4. **Mac M2 (Metal)**: Qwen4 DFlash2 Metal drafter pack (§2 #1, #8807) — confirm our Metal engine runs the
   16:2-head causal-block drafter; the Metal NVFP4 / decode-series when a Mac pass is scheduled (carried).
5. **All cards / host-side**: the `--batch` VRAM reclaim + the "verify: window size out of range" crash repro
   (§2 #2, #8765 — reproduce the crash by string first); the Low-VRAM elastic K/V + shared pool (§2 #5, #9037)
   on a 16 GB card at long context; the host page-cache / arena eviction (§2 #8, #9093/#8985) on a low-RAM host;
   the q8_0_of_bf16 join-on-spawn-failure (§2 #10, #8847) under a thread-starved host; the CUDA graph UAF
   (runner-up, #9021) under scratch realloc.

## 8. Open questions

1. **The two input files.** The plan says to copy plans/q1/upstream-1209/Niko1221_Strata.{commits,prs}.txt into
   the worktree; they are not in this worktree or its git history, and the run rules forbid reading outside it
   (the plan's /data/llm/ref/strata-upstream clone was not read). I reconstructed both from the upstream repo
   (218 commits since 2026-12-07 via `git log FETCH_HEAD --since=2026-12-07`; 252 open PRs opened since
   2026-12-07 via the GitHub API) into scratch/. If Ken's originals differ (a narrower window, a curated PR
   list, or the local clone's exact HEAD), re-run the survey against them. Note: 6 PRs in the list carry
   2026-12-10 UTC timestamps (the repo's clock is ahead of the 12-09 local date) — they are included.
2. **q4lite vs QFN lineage.** This survey carries the 12-07 finding that Strata's q4lite is a separate codebase
   from our QFN, so every PORT is a re-implementation, not a patch. If the intent is that q4lite *is* the
   upstream of our Qwen4 path and should be tracked file-by-file, the effort estimates in §2 change.
3. **The DFlash2 Qwen4 refusal is deliberate?** Our generate.cpp:3636 refuses `--draft dflash2` for Qwen4 with
   "the MTP drafts". Upstream now runs DFlash2 for Qwen4 and is faster after long prompts (#8809). Before the
   §2 #1 port, confirm Ken wants DFlash2-for-Qwen4 at all (it is a new drafter path, and our MTP was just
   updated to the Dec-7 layer in 1.3.5) — the port is large and the refusal may be a considered choice.
4. **Stale PRs.** Many open PRs are old (the 12-07 survey noted the RDNA4 perf series is Oct 19). Open != active;
   the 12-07..12-09 PRs are the live ones. A port should re-check the PR's branch against current main
   (`3c18849d1`) before spending the hours. The DRAFT flags (e.g. #8988, #9013, #9037-adjacent, #9141) mark
   unfinished work.
5. **License is clean.** Strata is MIT and NOTICE.md already credits it; every PORT above is portable with the
   credit we carry. No unlicensed item appeared. (Model weights keep their own licenses — the GSQ-RCO/ISTA-DASLab
   and Unsloth GGUFs are not touched by this survey; the Dec-7 MTP graft we already ported is Apache-2.0,
   credited in NOTICE.md.)
6. **The pk2 branch is WIP, unmerged** (carried from 12-07 §7.4): the 0.2.25 PLE switches sit on
   saguaro/pk2-strata-0225. This survey's PLE items (#8655 --ple-io, #188b6b1f0b read-ahead hints, the GSQ-RCO
   n-gram shard) overlap pk2; whoever merges pk2 should re-check them against it.

## 9. What changed, files, tests, commit

- **What changed**: nothing in the tree except this report (REPORT ONLY, per the plan). The two input files were
  reconstructed into scratch/ (gitignored working data, not committed). No code, no build, no GPU.
- **Files**: this report (REPORT-up-strata-1209.md); scratch/Niko1221_Strata.commits.txt,
  scratch/Niko1221_Strata.prs.txt, scratch/prs_raw.json, scratch/prev_report.md (inputs / working data, scratch/).
- **Tests run**: none — the plan names no test modules and is report-only; no builds, no GPU runs, no engine, no
  nvidia-smi/rocm-smi (the cards serve other work). The GPU checks the ports need are listed in §7. The CPU-only
  verifications this survey *did* run were `git log`/`git show`/`git fetch` of the upstream repo into the
  worktree's object store, `gh pr view` for the PR bodies, and grep/sed of our own tree to confirm the
  ALREADY-HAVE / gap citations (file:line in §2/§5) — no test module was executed.
- **Commit**: only this report, force-added past the shared exclude that names REPORT-up-strata-1209.md (the
  house way; `git check-ignore` confirms it is excluded), named path, no attribution lines.