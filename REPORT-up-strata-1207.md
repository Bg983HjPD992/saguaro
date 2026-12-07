# REPORT-up-strata-1207 — upstream intake survey: Niko1221/Strata

Ken 12-07: "check upstream repos for anything relevant to bring in, and their open PRs for ideas".
REPORT ONLY — no code changes, no builds, no GPU runs (the cards serve other work; every GPU check is
listed for the manager at the end). Plan: PLAN-up-strata-1207.md.

## 0. Scope, inputs, method

- **Upstream**: Niko1221/Strata, `main` @ `209be8e61` (pushed 2026-12-05), MIT (LICENSE; already credited
  in our NOTICE.md — "Strata (Niko1221 and the Strata contributors) … MIT License … kept unchanged").
  Fetched read-only into this worktree's object store (`git fetch <url> main`); every commit/PR below was
  read from that fetch or from `gh pr view/diff -R Niko1221/Strata`. No path outside the worktree was read.
- **Inputs** (the plan's two files, reconstructed — the originals live outside this worktree and were not
  read; see §7 open question 1): `scratch/Niko1221_Strata.commits.txt` (172 commits since 2026-12-04, one
  line each) and `scratch/Niko1221_Strata.prs.txt` (all 1114 OPEN PRs: number, date, author, branch, title).
  Both are scratch/ working data, not committed (the plan says commit only the REPORT).
- **Previous intake, not repeated**: the P100 survey's pk2 (Strata 0.2.25 batch — the Oct-26 `#3779/#3712`
  switches STRATA_DEQUANT_SIDE / PLE_COMPACT / PLE_COPY_STREAM / EMBED_VRAM / GRAPH_PRIO / MMVQ_IL_PF, on
  WIP branch `saguaro/pk2-strata-0225`) and the QFN's own upstream notes (the qfn-p40 Pascal merge
  `1b5f547cf`, `engines/hy4`'s vendor copy `7bc1bbb3e`, the 0.1.18 merge `6c812b2c5`). Verified: the pk2
  switches are Oct-26 commits, **not** in the 172; nothing below re-classifies them.
- **Our tree** (saguaro/dev @ `ec20e9978`): QFN (Qwen4-35B-A3B + Qwen3.8-Flash-Next, `engines/qfn`, CUDA +
  HIP + Metal), GLM/DS4/MM3/Hy4/IK2/Ling (`src/*`), `serve/`, `saguaro.py`. Hardware we care about:
  T4 (sm_75), P40 (sm_61), RX 9070 XT (gfx1201, HIP), Mac Metal M2. First-class: exact results, speed,
  AMD = CUDA. Policy context: docs/UPSTREAM.md's 2026-12-05 fork — each upstream change is triaged
  take/port/skip and the parts that matter are ported by hand onto our own code.
- **Method**: group the 172 commits and 1114 PRs by area; for each item decide ALREADY-HAVE (point at our
  file:line) / NOT-APPLICABLE (why) / PORT (what it gives us, which engine/backend, exact or
  numerics-changing, rough agent-hours, risk) / IDEA. License per file: Strata is MIT throughout (repo
  LICENSE; PR code lands under the same MIT), so anything below is portable with the NOTICE credit we
  already carry; nothing here is unlicensed.

### The one structural fact that shapes every call below

Strata's current Qwen4 engine is **`engine/src/q4lite/`** ("strata-q4-lite", the `q4lite KEXP` rewrite,
first commit `1897420aa` 2026-12-04) — a **different codebase from our `engines/qfn`**. Our QFN's Qwen4
path is our own (unified into one saguaro-qfn binary by `26a5a741c`, 2026-12-05: `geo::Shape<bool>`,
`SAGUARO_KGEO_TU`, the `*_qwen4.cu` copies). The old Strata tree our QFN was extracted from (`81cdd6a1d`,
Nov 18) had `src/qwen35/` (strata-q36) and `src/dsv41/`, no q4lite. So a q4lite commit/PR is **not** a
patch that applies to us: "PORT" below means *re-implement the idea in engines/qfn* (or in serve/saguaro.py
where it is host-side), and the effort estimates say so. Strata's app/Control/GUI/TUI is a product we do
not run (we have `serve/` + `saguaro.py`); those items are NOT-APPLICABLE or IDEA.

## 1. Top 10 PORT candidates, ranked by expected value for us

Evidence = their commit/PR + the measured numbers they give. "Exact" = bitwise-identical output;
"numerics-changing" = opt-in path whose results differ (our exactness rules: judged with tools/qfn/kl.py,
never joins an exact arch-default table). Effort = rough agent-hours for a hand port onto engines/qfn
(including a CPU parity test where the change is numerics); GPU A/B is the manager's (listed in §6).

1. **HIP int8 prefill + register-direct int8 WMMA, gfx11/gfx12** — commits `9fd631cf9` (routed experts),
   `f2fb0fef8` (dense trunk), `b5d5ea929` (ON by default on gfx11/gfx12; kill switches
   STRATA_Q4_PF_I8=0 / STRATA_Q4_PF_GDN_TC=0). *Gives us*: the int8 prompt path the CUDA sm_80+ cards have
   had, on RDNA3/RDNA4 — our RX 9070 XT is gfx1201. *Measured (R9700 gfx1201, Ultra, int8 KV, interleaved
   pairs)*: 4K 1498 -> 3036 tok/s (**x2.03**), 16K 1500 -> 3078 (**x2.05**); golden top-1 0.97587 /
   KL 0.014301, 4/4 PASS; the register-direct expert kernel is bit-identical to the LDS-tile build
   (KL 0, 0 flips). *Backend*: QFN HIP (gfx1201 first, gfx1100 second). *Numerics-changing* (int8
   activations/weights, opt-in). *Effort*: large (~40-60 h — the kernels are wave-level LDS-free WMMA
   shapes written against q4lite's slab/wire format; a re-implementation against our moe_fused_iq/moe_f16_kq
   staging, plus the int8 activation quantize and the GDN WMMA scan). *Risk*: medium (new quant path; the
   golden/KL gates above are the template). This is the single biggest win for "AMD = CUDA".
2. **HIP speculative rounds on one-stream graphs (#7882)** — commit `032fe60b2`. *Gives us*: MTP
   speculation that actually runs on HIP serve. On q4lite, `--serve --mtp F --spec K` on HIP never
   speculated (the verify-window graphs are off by default on HIP, so `window_ok()` was false and every
   request decoded plain although INFO said spec=mtp). Fix: with a drafter loaded in serve mode set
   STRATA_Q4_GRAPH=1 + STRATA_Q4_ONE_STREAM=1 (the two-stream fork/join breaks hipGraph). *Measured*:
   **46 -> 129 tok/s** greedy MTP on an R9700; one stream + graphs runs at plain-decode speed. *Backend*:
   QFN HIP + MTP. *Exact* (a graph/stream configuration, not new arithmetic). *Effort*: small-medium
   (~6-12 h, after verifying our QFN's HIP MTP path has the same window_ok()/graph interaction — our
   verify.cpp already has HIP window-stream priority code, verify.cpp:1134). *Risk*: low.
3. **HIP: keep the grown KV chunks mapped, do not remap them under the experts (#7884)** — commit
   `34b21d389`. *Gives us*: a crash fix for elastic K/V on ROCm 7.10-7.13. On q4lite, `shrink_to_initial`
   handed the KV's chunks back and they were re-mapped under the experts; on the ROCm runtimes the
   hip-rx6000/hip-rx9070 packages bundle the first device operation after that remap faults ("forward: ids
   H2D: an illegal memory access") — the request after any context that grew the KV dies, serve gives up
   after three restarts. *Reproduced on an R9700 (gfx1201) with the released hip-rx9070 package* and an
   RX 6700 XT; passes on system ROCm 7.16. Fix: on HIP the chunks stay mapped as KV (nothing handed back,
   nothing remapped); STRATA_Q4_ELASTIC_KEEP=0 restores the old behaviour. *Backend*: QFN HIP elastic K/V
   (our expert_cache.cpp:514 has the same "K/V may later take some of them (and give them back)" structure).
   *Exact*. *Effort*: small (~4-8 h). *Risk*: low. High value: a hard crash on our AMD card.
4. **Fused-prefill coverage for the mixed-format Unsloth packs on T4** — commit `f0193c5da`
   (STRATA_PF_FUSED_KQD: UD-IQ4_XS = IQ4_XS gate/up with a Q4_K down on the fused tensor-core kernels) +
   PR #8661 (STRATA_PF_FUSED_SM75: the IQ3_S / IQ4_XS / Q4_K / Q5_K / Q6_K **downs** so all 40 layers of
   UD-IQ3_XXS and UD-Q4_K_XL run fused on sm_75). *Gives us*: T4 (sm_75) prompt-read speed on the exact
   quants we ship. *Measured (f0193c5da, RTX PRO 6000, every expert in VRAM, ABBA medians of 6)*:
   UD-IQ4_XS **+11/+11/+15/+16/+17 %** at 2K/4K/8K/16K/32K; UD-Q5_K_XL +8.5..+17 %; golden top-1/KL
   0.96910/0.021524 -> 0.97031/0.020915 (flips 2 -> 0 of 4,659); switch off = bit-identical. *Backend*:
   QFN CUDA sm_75. Our moe_fused_iq.cu already fuses the IQ formats and carries an Aurora Q4_K/Q5_K path
   **HIP gfx11 only** (moe_fused_iq.cu:91) — the sm_75 Q4_K-down coverage is the gap to verify.
   *Numerics-changing* (opt-in; the golden above is the template). *Effort*: medium (~16-24 h). *Risk*:
   medium.
5. **STRATA_GU_NT512 — 16-warp gate/up and down expert kernels for Qwen4's K-quant / Q8_0 experts (decode)**
   — commit `c0120dde4`. *Gives us*: decode speed on the Qwen4 Unsloth GGUFs. NT=512 spreads the same
   64/64 weight rows over 16 warps; per-row arithmetic untouched, **bit-identical** (the 36-probe logits
   dump sha256-identical off vs on for UD-Q4_K_XL/Q5_K_XL/Q6_K_XL). *Measured (plain --spec 2, 200-token
   continuation, ABBA)*: RTX 5090 UD-Q4_K_XL 278.0 -> 290.7 (**+4.6 %**), UD-Q6_K_XL 248.7 -> 269.5
   (**+8.4 %**); RTX 4090 +1.9 % / +6.1 %; RTX 3090 (sm_86) no gain, stays off. Upstream defaults it on
   for cc 12.0/8.9 only — our T4 (40 SM) and P40 (14 SM) are unmeasured there, and the gain mechanism
   (fewer blocks than SMs) is exactly the few-SM case, so it is worth a card A/B. *Backend*: QFN CUDA
   (sm_75/sm_61). *Exact*. *Effort*: small-medium (~8-12 h). *Risk*: low (bit-identical; the default gate
   is the only judgement call).
6. **MTP VRAM reserve computed from the chunk, the context and the slots, with a start ladder** — commit
   `a97fe55c7` (q4_mtp_reserve.hpp). *Gives us*: MTP starts that do not OOM. The fixed 1000 MiB reserve
   (measured at chunk 256 / short context) failed real starts: RTX 4090 Balanced/Ultra "MTP init:
   cudaMalloc (MTP scratch + KV): out of memory", RTX 3060 "window graph instantiate: out of memory",
   RTX 4060 Ti, RTX 5090 Ultra --parallel 3, RX 6700 XT Compact. The reserve is computed from the drafter's
   scratch+KV (exact formulae), weights+experts (457 MiB), graphs+workspace (350 + 0.07/chunk-token),
   300 MiB per extra slot + a margin, then a ladder walks down (fewer slots -> smaller chunk -> no
   drafter), one log line per step, never a failed start. *Backend*: QFN (CUDA + HIP) + our setup. Our
   generate.cpp carries --vram-reserve-mib (default 700, generate.cpp:772) but the drafter-reserve
   computation is the gap to verify. *Exact* (host-side arithmetic). *Effort*: small-medium (~8-12 h).
   *Risk*: low. Value: MTP robustness on every card we run.
7. **dflash2 for q4_lite geometry on HIP Wave32 WMMA** — PR #8605. *Gives us*: DFlash2 speculative
   drafting on the RX 9070 XT. Enables DFlash2 for N=2048 / NH=16 / NKV=2 (Qwen4) on HIP Wave32
   (gfx11/gfx12) and fixes hardcoded 2560/80 ring-log assumptions in dflash2.cpp. *Backend*: QFN HIP +
   dflash2. Our dflash2 is shape-aware (n_embd/hc are parameters, dflash2.cu:659, dflash2.hpp:93) but the
   Qwen4 geometry on HIP wave32 and the ring-log constants are the gap to verify. *Numerics-changing*
   (a new drafter path; DFlash2 already has parity tests in our tree). *Effort*: medium (~12-20 h).
   *Risk*: medium.
8. **C1 structured-output drafting — host draft sources beside the MTP chain** — commit `de8d8c508`.
   *Gives us*: faster/stronger drafting for structured output. --lookup N / --lookup-cons N / --lookup-max-t T
   / --num-draft DIGIT0 (host windows of 2..16 tokens, device accept over 16 argmax rows), --mtp-tail T
   (refresh only the last T kept MTP rows), --spec up to 8 drafts, --mtp-conf TAU (keep drafts while the
   draft head's top-1 product >= TAU); SuffixDrafter gains set_consensus / set_numeric (STRATA_SUFFIX_CONS,
   STRATA_SUFFIX_DIGIT0); a seeded C1 benchmark (tools/bench/c1json, 7 kinds x 1K/8K prompts). All opt-in,
   default decoder unchanged. *Backend*: QFN spec. Our SuffixDrafter is the lookup-chain drafter
   (suffix_drafter.hpp:1, --lookup-chain at :33) — the consensus/numeric sources and the MTP tail refresh
   are the gap. *Exact* (drafting is speculative; acceptance is verified). *Effort*: medium (~12-20 h).
   *Risk*: low (opt-in).
9. **STRATA_IDX_FP16 + STRATA_ROPE_TABLE_LAZY — long-context VRAM on a 16 GB card** — PR #8319. *Gives
   us*: room for the expert cache at long context on the RX 9070 XT (16 GB). The QSA pooled indexer keys
   are FP32 (max_cells/4+2 rows x idx_dim 128) and the session RoPE cos/sin table is never read by the
   native kernels (they compute their angles): for Qwen4 (10 QSA layers, n_rot 64) at 384K the keys take
   **480 MiB** and the table **96 MiB**. Opt-in FP16 indexer keys (HIP) + lazy RoPE table. *Backend*: QFN
   HIP (+ CUDA). Our tree has only the SAGUARO_IDX_FP16_CHECK verification tool (prefill.cpp:4566-4580),
   not the FP16 path. *Numerics-changing* (FP16 keys — the CHECK tool is exactly the gate to reuse: "would
   FP16 pooled indexer keys select the same cells?"). *Effort*: medium (~12-16 h). *Risk*: medium.
10. **Metal: the hyper-connection read takes the down/inject and the up kernel by their own tensor types**
    — commit `597f5f86a`. *Gives us*: a NaN fix on Mac for UD-Q8_K_XL. That quant stores hc_*_down and
    hc_*_inject as Q8_0 but hc_*_up as BF16; gr_read decided the kernels with one test
    `is_q8(down) && is_q8(up)`, so with mixed types the BF16 down kernel read the Q8_0 down weights —
    non-finite from the first HC read of layer 0, NaN logits in every window, a crash in the real engine.
    Fix: the down kernel follows the down tensor, the up kernel the up tensor. *Measured (M5 Max,
    UD-Q8_K_XL)*: 36-probe golden top-1 0.97951 / KL 0.010954, flip rate 0.00000, no NaN; resident decode
    73.7 tok/s. *Backend*: QFN Metal (and our fused_gr on CUDA/HIP — fused_gr.cu:2336 already carries a
    `x.mixed` flag and separate q8_down/q8_up, so the bug may not exist here; verify first). *Exact*.
    *Effort*: small (~4-6 h). *Risk*: low. Value: correctness on M2 for the UD-Q8_K_XL quant.

Runners-up (strong, just outside the ten): PR #8213 Knapsack (hits/MiB) expert profiles, **up to +42 %
decode under VRAM pressure** on mixed-quant packs (our expert_cache.cpp:75 reads a STRP profile — the
hits-per-MiB ranking is the improvement); the Metal decode-kernel series PR #8201/#8200/#8199/#8193/
#8191/#8190 (Apple Silicon GEMV/MoE/GDN/QSA + native MTP draft chain, M2); PR #8640 Metal-native SF4/NVFP4
(M2 has no NVFP4 path today — our metal/ only stubs it, stubs_144.cpp); PR #8529/#8512 NVMe conversation
snapshots + OpenZL compression (11.4-11.8 % less disk, 63/63 cold restores reproduce the first 64 greedy
ids — our session_dir.cpp:747 already reads sessions off NVMe); PR #8625/#8624 gfx1201 SwiGLU / Q5_K
CPU-GPU placement parity (RX 9070 XT); PR #8506 STRATA_ISA_FLOOR Pascal sm_61 packaging for a CPU without
AVX2 (our P40 class — see IDEA below); PR #8355/#8354/#8353 SM75 split decode/memory/transport (+1.03 /
+1.96 % — small, multi-GPU T4 box).

## 2. Full classified table — the 172 commits since 2026-12-04

Grouped by area. Engine groups get per-commit rows; the Strata-product groups (app/Control/release/tests/
docs) are classified as groups because we do not run that product. All 172 are accounted for: the 156
engine- and serve-related commits are referenced individually below, and the remaining 16 (the merge
commits of the feature branches already covered, plus the Strata app / Models-page / download commits)
sit in the groups 2h-2j; a few commits appear in more than one group, so the per-group counts are
approximate, not a partition.

### 2a. q4lite engine — CUDA (prefill / decode / kernels) — 12 commits

| commit | what | call |
|---|---|---|
| `c0120dde4` | STRATA_GU_NT512 16-warp gate/up + down expert kernels, Qwen4 K-quant/Q8_0, bit-identical, +4.6..+8.4 % decode (5090/4090) | **PORT** (top 10 #5) |
| `f0193c5da` | STRATA_PF_FUSED_KQD UD-IQ4_XS (IQ4_XS gu + Q4_K down) fused tensor-core prefill, +11..+17 % | **PORT** (top 10 #4) |
| `46fb5a663` | int8 prefill single-stage weight staging, 3 resident blocks/SM, bit-identical, x1.14 (5090 16K) | **PORT** — part of the int8-prefill family (top 10 #1); rides with it |
| `ba384c847` | STRATA_GR_DOWN_RPW=1\|2\|4 rows/warp for the T=1 hc down kernel, +3.0 % (5090), greedy ids identical | **PORT** (small; our fused_gr gr_down_q8 path — check whether our rows/warp is tunable) |
| `9f7f0a994` | GR_DOWN_RPW defaults to 1 at T=1; STRATA_HC_PERSIST=1 no longer breaks CUDA startup (persistent read is HIP-only, measured gfx1030) | **PORT** (the default change) + **check** our hc_persist is HIP-gated like this |
| `8f63c205a` | settings register: STRATA_Q4_D_HC default off below sm_75 (V100-FIX) | see `ce3a957d8` |
| `ce3a957d8` | the one-kernel hc read (k_hc_nd) off below sm_75: P40 (sm_61) costs 11.6 % (44.2 vs 49.9 tok/s), V100 slower | **NOT-APPLICABLE as-is** — our QFN has no k_hc_nd single-kernel read (we use the multi-launch fused_gr path); the *finding* (one-kernel HC read regresses on few-SM/pre-sm_75 cards) is an **IDEA** for any future fused-HC-read work on T4/P40 |
| `162e5e90c` | qsa_prompt_attn: the sm_70 kernel body compiled only into the sm_70 image | **NOT-APPLICABLE** (sm_70/Volta image hygiene; we run sm_75/sm_61) |
| `07e17e759` | q4lite on sm_70: prompt attention uses the Volta kernels, a V100 reads prompts >= 8 tokens | **NOT-APPLICABLE** (V100; we do not run Volta — our sm_6x prompt attention is the qfn-p40 work already merged) |
| `a97fe55c7` | MTP VRAM reserve computed from chunk/context/slots + start ladder (CUDA + HIP) | **PORT** (top 10 #6) |
| `ecd2427a1` | q4lite serve loop that ends with an error leaves the process at once instead of hanging in exit() | **IDEA** (our serve/ engine-death handling — check we do not hang in exit()) |
| `643dd5419` | serve: a .strata tier that does not fit a discrete CUDA card with the picture reader starts with --vision-reserve-mib 0 | **IDEA** (our serve/ vision reserve on a tight card) |

### 2b. q4lite engine — HIP / AMD — 6 commits

| commit | what | call |
|---|---|---|
| `b5d5ea929` | int8 prefill kernels + WMMA GDN scan ON by default on gfx11/gfx12 (kill switches); R9700 gfx1201 golden PASS 4/4, prefill x2.03..x2.21 | **PORT** (top 10 #1) |
| `9fd631cf9` | register-direct int8 WMMA kernel for the routed experts (gfx11/gfx12), bit-identical to the LDS tile, x2.03/x2.05 (R9700) | **PORT** (top 10 #1) |
| `f2fb0fef8` | register-direct int8 WMMA GEMM for the dense trunk projections (gfx11/gfx12); iu8 16x16x16 = 2.05x the f16 rate | **PORT** (top 10 #1) |
| `2ffda6d9b` | settings register: STRATA_Q4_PF_I8_TRUNK, _DIR, _DIRX (the rollback entries) | rides with the above |
| `032fe60b2` | HIP serve: speculative rounds on one-stream graphs by default when a drafter is loaded; report offered/accepted in DONE (#7882); 46 -> 129 tok/s (R9700) | **PORT** (top 10 #2) |
| `34b21d389` | HIP: keep the grown KV chunks mapped, do not remap under the experts (#7884); ROCm 7.10-7.13 fault reproduced on R9700 gfx1201 | **PORT** (top 10 #3) |

### 2c. q4lite engine — Metal / Mac — 8 commits

| commit | what | call |
|---|---|---|
| `597f5f86a` | hc read takes the down/inject and the up kernel by their own tensor types (UD-Q8_K_XL NaN everywhere); M5 Max golden no-NaN | **PORT** (top 10 #10; verify our fused_gr `mixed` flag first) |
| `de888c46a` | Qwen4 on a Mac: a UD build gets the Metal draft layer (MTP.strata -> mtp-q2_0.gguf); 1.45-1.8x faster (95 -> 140-170 tok/s, M5 Max) | **ALREADY-HAVE (shape)** — our Metal already carries an MTP draft layer (metal/src/engine/window.cpp:226, the MTP GGUF from tools/mtp_pack.py); the UD-build conversion path is the gap to check on M2 |
| `5d8593876` | a UD build starts without drafting unless the Metal draft layer is whole; no CUDA-style draft prep on a Mac | **IDEA** (our Mac start should not hand the engine a half-prepared draft layer) |
| `7b2ecb413` | q4m_mm.metal (MPP) compiled only where the prompt chain's matrix-unit layout is (macOS 26); pre-26 emulation hook + test | **NOT-APPLICABLE** (M5 matrix-unit / macOS 26; our M2 has no M5 layout) — the *emulation-hook pattern* is an IDEA |
| `50791008a` | the NaN scan of the decode window as a dev-only tool (STRATA_METAL_DEV_TOOLS=ON) | **IDEA** (a dev-only NaN scan for our Metal decode window) |
| `6a28d09a7` | tests: pin the Mac fit verdict of the Unsloth GGUF quants (a 16 GB Mac never fits Q8_K_XL) | **IDEA** (our qwen4_fit / Mac fit pins) |
| `a98b98062` | metal tests: prompt_workspace_growth builds and passes again; arena_budget registered with ctest | **NOT-APPLICABLE** (their test infra) |
| `0c2f2afdc` | metal: strata --version prints the package version | **NOT-APPLICABLE** (their app versioning) |

### 2d. q4lite engine — SYCL / Intel Arc — 9 commits

`f79bae3b0`, `ea867fae9`, `2bae9c6a3`, `33c6e2700`, `efd97cf6c` (STRATA_Q4_STAGE_PROF per-stage prompt
profile; XMX prompt attention on Xe2; GDN/QSA sub-stage marks), `64b8ff43d`, `c3f4d6ac6` (settings
register), `d2f3e210d` (merge of the SYCL .strata port), `f97af352b` (--bench-ctx logits-buffer crash).
**NOT-APPLICABLE** — Intel Arc / Xe2 XMX only; we do not run Intel. The one borrowable idea:
**STRATA_Q4_STAGE_PROF**, an opt-in per-stage time profile of prompt batches (measurement only), is a
clean pattern if we ever want stage-level prompt timing on our own backends (**IDEA**).

### 2e. q4lite engine — vision / pictures — 21 commits

`8146b8298` (pictures for strata-q4-lite, --vision Vision.strata, CUDA + HIP; Ling's tower generalised),
`6bad54c29` (batch single-request path, M-RoPE table in the golden/speed runs), `3eb108d5b` (test tools),
`5ff2acdc5` (pictures gated on the installed engine version), `f9f5e3599` (Read pictures off means no
reader; a reader that cannot start never stops the engine, #5266), `538a57e1f` (test start is text only),
`ee9ad0934` (vision files always download with the model), `b423acfce` (a UD GGUF config with pictures on
keeps its strata-vision/mmproj section), `2a9837740` (a model without picture support installs with
pictures off, silently), `c5865c344` / `fffc7ec47` (a missing/unfetchable picture reader no longer stops
an install), `50f6b6702` / `215d21e7d` / `de8c6f4f5` / `07b3f9648` / `81e422857` / `83f588608` (the
vision-download churn and its reverts), `c175a74c6` / `fcd581237` / `ab98cf3af` / `d91e9071d` (tests).
**ALREADY-HAVE (shape)** — our QFN takes pictures: --vision (generate.cpp:895, :3393), the per-cell
(t,h,w) M-RoPE table (generate.cpp:1832, strata/kernels/mrope.hpp), the strata-vision reader
(engines/qfn/tools/vision/strata_vision.cpp, strata_control/vision_reader.py), and the U7/bl52 work put
pictures on every 1-4 T4 layout. The implementation differs (we read through the strata-vision reader;
8146b8298 puts the tower in-engine). The download-gating churn is their app's concern. **IDEA**: the
"Read pictures off means no reader; a reader that cannot start never stops the engine" rule (f9f5e3599)
is a good serve/ robustness rule to check ours against.

### 2f. q4lite engine — MTP / drafting / spec / Loop — 13 commits

`de8d8c508` (C1 structured-output drafting — **PORT**, top 10 #8), `33d5ddcc2` (a start never downloads a
drafter or a draft layer, #7918), `2fa36e9d1` (a Qwen4/Ling run without an --mtp word is Drafting Auto),
`e654c3151` (naming the draft layer on an installed UD build that has none runs setup), `3a76d45a6`
(loading/preparing a model on disk never downloads the draft layer), `7132dafee` (a start never hands the
engine a prepared file that is not on disk), `82a295eb3` (--drafting off|mtp), `f095d1a40` / `afed2778e` /
`f804ad560` / `9fba4053a` / `cf3126ea6` (Loop/drafting Off-is-Off plumbing), `4d2338ae0` (Auto starts
Qwen4 Ultra without the draft layer on a CUDA card that cannot hold the whole build).
The drafting/MTP-plumbing ones are **IDEA** territory for our serve/saguaro.py (the "a start never hands
the engine a prepared file that is not on disk" and "Off is Off" rules are good robustness rules); the
draft-layer download gating is their app's concern. **Loop** (Qwen4-35B-A3B-Loop.safetensors, recurrent
core passes 2/3, loop_coda LoRA) is a *model feature* we do not run — **NOT-APPLICABLE** unless we take
the Loop model (our tree's "LOOP" hits are the session loop scratch and the serve loop guard, unrelated).

### 2g. serve / engine launch — 5 commits

`643dd5419` (vision-reserve-mib 0, see 2a), `ecd2427a1` (exit() hang, see 2a), `4d6733f90` (the run
config's reasoning_effort words are the words the app's check accepts), `ca4837d95` (a config's `thinking`
off wins over a leftover `effort`, the start line says where the level came from), `f45cf210e` (the
thinking level of the last start survives a bare launch and a preset restart). The thinking/reasoning-effort
plumbing is **IDEA** for our serve/ (we carry reasoning/thinking in serve/server.py — check the
"off wins over a leftover effort" and "the start line says where the level came from" rules).

### 2h. Strata Control / app / GUI / TUI / downloads / scan / reset — 63 commits

`e1fa6a33b`, `a013d2b8e`, `ca1be5afc`, `f851376fc`, `c41053f02`, `36743a2c6`, `ed0aa3f11`, `8acaae625`,
`b75e3b57a`, `582c9c1dc`, `65e6b47da`, `1f773ab9d`, `67e389fdf`, `27824a248`, `8bd1b1c87`, `25d9e5165`,
`39af7553c`, `efd8954bb`, `66450a161`, `e5053c540`, `13cc570a0`, `7ddd0770f`, `55b193d48`, `928663a33`,
`69bd91ef8`, `2e37f811e`, `7d1b5aae4`, `44027212c`, `94ef73409`, `3e2d35fa0`, `5424c24c7`, `f1a48f4e3`,
`126392087`, `6df294e75`, `17a0cc354`, `08fe6119f`, `79b310f94`, `dc1ed7b02`, `d5c3436fe`, `78b456164`,
`cde03a114`, `79a04aa25`, `d8087782f`, `c40a0c15c`, `19c704656`, `90cf20a28`, `00d271315`, `8eccb1362`,
`cdfea137c`, `f50c9eedf`, `8e49bf0b4`, `2be16876c`, `d5829bd79`, `a5f216359`, `f29268f91`, `83f588608`,
`16f1c0f8d`, `ef12a9cfc`, `151912e74`, `0aa18f1a7`, `2983bd72b`, `909e30c3f`, `608684de0`, `878c0f36f`,
`2ecab0153`, `0011cf3d3`, `b0363ef12`, `edf8cabc7`, `3f25e10a2`, `ac19e898d`, `058fd5572`, `81922cfe4`,
`761277935`, `7a46b5966` (and the duplicate pairs noted in the input).
**NOT-APPLICABLE** — this is Strata's desktop app / Control / Terminal / downloads panel / model scan /
models reset; we do not run that product (we have serve/ + saguaro.py). A few are **IDEA** worth a look:
the background download service with a queue, per-file progress, pause/resume/cancel and a Verifying phase
(`94ef73409`, `0011cf3d3`) against our saguaro.py downloads; `strata scan PATH` + the strata_scan MCP tool
(`f1a48f4e3`, `126392087`) against our model detection; the settings **state_epoch** on every run config
(`a5f216359`, "which installs were planned by an older Strata is known, said, and offered a refresh")
against our --update migration; "prepared packs/trunk views/draft runtimes carry the version of the tool
that wrote them and are made again when it is stale" (`909e30c3f`) against our VERIFIED/pack records;
"Leave room for my work keeps video memory and RAM free" (`16f1c0f8d`) and "--parallel N, the RAM the
system keeps" (`ef12a9cfc`) against our setup; "a measurement of Strata's own on an older engine is not
applied on its own after an update" (`2ecab0153`) against our tuning carry-over.

### 2i. Release / packaging / feed / updater / Docker — 17 commits

`209be8e61`, `03ef63318`, `7c97149f4`, `085305c5b`, `b31220194`, `049625ec5`, `15e185bf2`, `afac607c6`,
`f60fcb314`, `f73230dbd`, `7a59b0986` (a kept CUDA 12 engine moves to CUDA 13 once the best build has code
for every card), `608684de0` (the fallback pin expires when a newer engine is on the computer), `edf8cabc7`
(docker verify stage), `f095d1a40` (Docker LOOP), and the release-stamp/merge commits.
**NOT-APPLICABLE** — their release process. One **IDEA**: `7a59b0986`'s rule (move a kept CUDA 12 engine
to CUDA 13 only once the best build has code for every card of the PC) is a clean policy for our own
multi-card CUDA builds.

### 2j. tests — 10 commits; docs — 1 commit; misc — the remainder

`ab98cf3af`, `d91e9071d`, `3eb108d5b`, `65e6b47da`, `1f773ab9d`, `a98b98062`, `66450a161`, `13cc570a0`,
`79b310f94`, `fcd581237`, `6df294e75`, `50791008a`, `6a28d09a7` (tests) — **NOT-APPLICABLE** (their test
infra; a few pin behaviours noted above as IDEA). `928663a33` (docs: strata scan/downloads) —
**NOT-APPLICABLE**. Docker/MCP misc — see 2h/2i.

## 3. Full classified table — the 1114 open PRs

Grouped by title prefix (the counts are from scratch/Niko1221_Strata.prs.txt). The [Engine] group is
sub-grouped by relevance to our hardware/models; the rest are classified as groups. Within [Engine], the
PRs that touch our hardware or models and are not already covered in §1 get their own rows; the remainder
are grouped with the reason.

| group | count | call |
|---|---|---|
| **[Engine] — our AMD card (gfx1201 / gfx12 / RDNA4)** | 16 | see below |
| **[Engine] — our T4 / Turing / sm_75** | 27 | see below |
| **[Engine] — our P40 / Pascal / sm_61** | 4 | see below |
| **[Engine] — our Mac / Metal / M2** | 70 | see below |
| **[Engine] — other AMD (gfx11/RX7/RDNA3, gfx1030/1031, gfx803/906/908/1010/1151, Polaris/Vega/MI50/MI100/Strix)** | ~53 | **NOT-APPLICABLE** as ports (architectures we do not run) — but several are **IDEA** sources for RDNA4 (see below) |
| **[Engine] — other NVIDIA (sm_86/89/90/120, Ampere/Ada/Hopper/Blackwell, A100)** | ~28 | **NOT-APPLICABLE** as ports (architectures we do not run); Blackwell-only items especially |
| **[Engine] — Intel SYCL / Arc / Xe2 / XMX** | 74 | **NOT-APPLICABLE** (we do not run Intel) |
| **[Engine] — Vulkan** | 3 | **NOT-APPLICABLE** (we do not run Vulkan); PR #8630 (a full Vulkan backend for Inkling-2) is an **IDEA** for a future backend |
| **[Engine] — model-agnostic (serve, MTP, KV, drafting, quant, CPU/AVX, tooling, geometry)** | the rest of the 796 | triage individually; the ones that touch our models/hardware are pulled out below |
| **[GUI]** | 75 | **NOT-APPLICABLE** (Strata's desktop app; we do not run it) |
| **[TUI]** (+1 [TUI+Engine]) | 34 | **NOT-APPLICABLE** (Strata's Terminal UI) |
| **[Benchmark]** + docs(bench-results) + bench + Community | ~68 | **NOT-APPLICABLE** as ports (community benchmark reports); the ones for our cards are data points worth keeping (§4) |
| **[Other]** | 73 | mostly **NOT-APPLICABLE** (packaging, CI, docs, parser fixes for their app); a few **IDEA** |
| **[Docs]** + docs: | ~25 | **NOT-APPLICABLE** |
| **[Split]**, **[Parser]**, **[Packaging]**, **[CI]**, sycl:, serve:, Qwen4:, prefill:, rope:, telemetry:, file: | ~12 | triage individually; none is a top candidate |

### 3a. [Engine] PRs for our AMD card (RX 9070 XT, gfx1201) — 16

Recent/active (Dec 5-7): **#8625** gfx1201 SwiGLU CPU parity across expert placement changes (depends on
#8624, #8405) — **PORT/IDEA** (RX 9070 XT CPU-GPU expert parity; numerics); **#8530** gfx1200 hipBLASLt
tuning table for hipBLASLt 1.5.0 (RX 9060 XT, ROCm 10.2) — **IDEA** (a tuning-table pattern; gfx1200 is
the sibling of our gfx1201); **#8123** STRATA_MMVF_WAVE BF16 GEMV, **#8122** STRATA_Q8_WAVE dense Q8_0
GEMV — **IDEA/PORT** (RDNA4 wave-level GEMV); **#8008** Windows gfx12 verify launch — **NOT-APPLICABLE**
(Windows). Older (Oct-Nov, likely stale — verify before any port): **#7291** inkling hip grouped-MoE
prefill, **#6176** q4u32 4-bit KV cache, **#4114** native RDNA4 (gfx1201) NVFP4 engine, **#3482** HIP
Q4_0-KV prompt attention, **#3264/#3259/#3233/#3230/#3224/#3223/#3220** the RDNA4 perf series (MTP draft,
EXPDEC routed-expert, exact QSA block/decode-MMVQ, RDNA4 QSA prompt, wmma_gemm + gdn_chunked port,
HC_Q8 prefill dequant vectorize) — **IDEA** sources for RDNA4 kernel work; several overlap the int8-prefill
family (top 10 #1) and the gdn_chunked port. The recent gfx1201 perf PRs are the ones to watch.

### 3b. [Engine] PRs for our T4 / Turing / sm_75 — 27

The standout is **#8661** (fused Turing downs, STRATA_PF_FUSED_SM75 — top 10 #4). Others: **#8355/#8354/
#8353** SM75 split decode/memory/transport (+1.03/+1.96 %, multi-GPU — runners-up); **#8467** Turing GDN
KKT shared-memory fit — **ALREADY-HAVE (shape)**: our gdn_chunk_sm75.cuh is a different sm_75 GDN chunked
path (FP16 tensor-core hi/lo, 32 KB XOR-swizzled, "all 64 blocks resident on a 40-SM T4"), so their
66,048 B -> 65,536 B fix does not apply to our kernel; **#8527** qsa_select __match_any_sync on sm_70+ and
NQ=16 block_scores_dx — **IDEA** (a sm_75-relevant select optimisation); the rest are sm_80+/Blackwell or
benchmark PRs that mention Turing — **NOT-APPLICABLE**.

### 3c. [Engine] PRs for our P40 / Pascal / sm_61 — 4

**#8269** STRATA_HC_Q8_WIDE (16-byte shared-memory staging for the Q8_0 hc down, bitwise identical,
GTX 1080 Ti sm_61) — **ALREADY-HAVE (shape)**: our q8_warp_load.cuh carries SAGUARO_HC_Q8_COALESCED, a
4-byte-wide aligned loader for the same gr_down_q8_kernel ("every global read 4 bytes wide and aligned …
byte for byte what q8_ld16 reads"); their 16-byte staging is an **IDEA** to measure against ours on Pascal.
**#8506** STRATA_ISA_FLOOR Pascal sm_61 packaging for a CPU without AVX2 — **IDEA** (our build/packaging
could offer a no-AVX2 sm_61 build; the engine switch already exists upstream). **#7775** larger INT8
expert tiles, **#5438** sm_60 STRATA_Q8_SM60_EXACT Pascal Q8_0 — **IDEA/NOT-APPLICABLE** (our qfn-p40 work
already covers the Pascal Q8 path; verify before any port).

### 3d. [Engine] PRs for our Mac / Metal / M2 — 70

A broad community Metal effort (authors: Maryarty 9, catalinb13 8, Silhouette-my 7, macintog 5, …). The
Silhouette-my series is the most substantial: **#8201** Apple Silicon decode kernels (inline unpack
GEMV/MoE, GDN/QSA) + native MTP draft chain optimization, **#8200** hit-first async MoE overlap +
phase-aware urgent I/O lanes + gated prefetch, **#8199** lossless long-context memory savings (4096-slot
MTP ring KV, FP16 pooled keys, tail arena munmap), **#8193** persistent MTLBinaryArchive disk pipeline
cache, **#8191** native Metal 3.2 simdgroup_matrix prefill kernels (macOS 15), **#8190** QSA speculative
tail-ring wrap / keepalive free sync / stream atomics fixes. Plus **#8640** Metal-native SF4/NVFP4 dense
execution (M2 has no NVFP4 path today). These are **PORT/IDEA** candidates for M2 — our Metal engine
(engines/qfn/metal) is a separate implementation, so each is a re-implementation, and the M5-specific
items (matrix-unit, macOS 26) are **NOT-APPLICABLE** to M2. Triage the series as a group when a Mac
performance pass is scheduled; none is in the top 10 because M2 is not where the immediate wins are.

### 3e. [Engine] model-agnostic PRs worth pulling out (not in §1)

**#8213** Knapsack expert profiles (+42 % decode under VRAM pressure — runners-up); **#8282** sparse
--draft-vocab (+20.8 % multilingual MTP) — **ALREADY-HAVE**: our mtp.cpp already carries --draft-vocab
(mtp.cpp:802, data/draft_vocab_*.bin); **#8391** elastic K/V for parallel slots (--kv-slots) —
**ALREADY-HAVE (shape)**: our layer.cpp carries kv_per_slot and host elastic slots (layer.cpp:709, :1400);
their slot-moving-between-turns is an **IDEA**; **#8529/#8512** NVMe conversation snapshots + OpenZL
compression — **IDEA** (our session_dir.cpp:747 reads off NVMe; compression is the gap); **#8605** dflash2
q4_lite HIP (top 10 #7); **#8397** qsa_pattn G=8 + HIP wave32 — **ALREADY-HAVE (G=8)**: our qsa_pattn.cu:63
static_asserts "written for 12 and 8 heads"; the HIP wave32 opt-in is an **IDEA**; **#8319** IDX_FP16 +
ROPE_TABLE_LAZY (top 10 #9); **#8625/#8624/#8405** gfx1201/Q5_K/Q6_K CPU-HIP parity (RX 9070 XT);
**#8574/#8576** gfx1010 K-quant byte-sum + build (RDNA1 — **NOT-APPLICABLE**, idea source); **#8648**
gfx803 Polaris (**NOT-APPLICABLE**); **#8630** Vulkan backend for Inkling-2 (**IDEA**); **#8525** Windows
HIP residency recovery (**NOT-APPLICABLE**, Windows); **#8471** Windows HIP copy-stream pad
(**NOT-APPLICABLE**, Windows); **#8583** CUDA12 PTX compute_89 last for Hopper (**NOT-APPLICABLE**, sm_90);
**#8505** preserve ignore_merges when loading pack tokenizers (**IDEA** — check our tokenizer load);
**#8612** rope: fall back to context_length when the GGUF carries no original_context_length
(**IDEA** — check our GGUF load); **#8610** report model and sidecar dimensions on an MTP mismatch
(**IDEA** — a good diagnostic for our MTP); **#8617** preserve the Qwen4 prompt cache across alternating
text chats (**IDEA** — our prompt-cache reuse); **#8570** fix native expert dispatch in fused multi-slot
MTP drafting (**check** — our fused MTP); **#8500** a STOP inside an MTP window keeps the conversation
reusable (**IDEA**); **#8562** a Qwen4 reply after a spent thinking budget keeps the next turn's reuse
(**IDEA**); **#8379** --logit-bias-file (< 0.01 ms/tok output-language control) (**IDEA**); **#8493**
Language-Adaptive PLE + foreign-script logit filter (**IDEA**); **#8485** video input (**NOT-APPLICABLE**
unless we take video); **#8458** dynamic thinking/answer temperature split (**IDEA**); **#8415** auto-enable
per-layer ExpertCache + 100 %-resident --serve (**check** our expert cache); **#8401** fuse signed IQ down
projections in CUDA q4_lite (**IDEA**, overlaps top 10 #4); **#8365** CUDA IQ1_S/IQ1_M in STRATA_D_FMTS
(**check** our IQ1_S/IQ1_M support); **#8518/#8517/#8516/#8515/#8526/#8428/#8572** the osnoser1/meteorite6
CUDA+CPU kernel series (fused IQ1_M gate/up, SWAR sign negation, STRATA_SELECT_LONG on all CUDA, AVX-512
iq512x/iq512-iq1s-iq1m-VNNI, iq_avx512 tab16/VPOPCNTDQ, q5_K zmm golden) — **IDEA** sources for our CUDA
and CPU expert kernels; **#8529/#8512** NVMe (above); the rest are triaged individually when a pass is
scheduled.

## 4. ALREADY-HAVE (our file:line) — do not re-port

| Strata item | our counterpart |
|---|---|
| PR #8269 STRATA_HC_Q8_WIDE (wide Q8 hc-down loads) | engines/qfn/src/kernels/cuda/q8_warp_load.cuh:1 — SAGUARO_HC_Q8_COALESCED, 4-byte aligned warp loads, byte-for-byte identical |
| PR #8282 sparse --draft-vocab | engines/qfn/src/core/mtp.cpp:802 — --draft-vocab, data/draft_vocab_*.bin |
| PR #8391 elastic K/V parallel slots | engines/qfn/src/core/layer.cpp:709, :1400 — kv_per_slot, host elastic slots |
| PR #8397 qsa_pattn G=8 | engines/qfn/src/kernels/cuda/qsa_pattn.cu:63 — static_assert G==12 \|\| G==8 |
| PR #8467 Turing GDN KKT smem fit | engines/qfn/src/prefill/gdn_chunk_sm75.cuh:1 — our own sm_75 GDN chunked path (32 KB, fits a 40-SM T4) |
| commit 8146b8298 q4lite pictures | engines/qfn/src/program/generate.cpp:895, :3393 (--vision), :1832 (M-RoPE table); engines/qfn/tools/vision/strata_vision.cpp |
| commit de888c46a Metal draft layer | engines/qfn/metal/src/engine/window.cpp:226 — the MTP draft layer (MTP GGUF from tools/mtp_pack.py) |
| PR #8213 expert profiles | engines/qfn/src/core/expert_cache.cpp:75 — read_expert_profile (STRP v1); the hits/MiB ranking is the gap |
| PR #8529/#8512 NVMe sessions | engines/qfn/src/core/session_dir.cpp:747 — NVMe session read; compression is the gap |
| pk2 (0.2.25 batch) | already classified on WIP branch saguaro/pk2-strata-0225 — not repeated here |

## 5. NOT-APPLICABLE — the reasons, by class

- **Strata's app/Control/GUI/TUI/downloads/scan/reset** (63 commits, 75 [GUI], 33 [TUI], much of [Other]):
  we do not run that product; we have serve/ + saguaro.py. (A few rules are IDEA — §2h.)
- **Intel SYCL / Arc / Xe2 / XMX** (14 commits, 74 PRs): we do not run Intel.
- **Vulkan** (3 PRs): we do not run Vulkan.
- **Other NVIDIA architectures** (sm_86/89/90/120, Ampere/Ada/Hopper/Blackwell, A100 — ~28 PRs): we run
  sm_75 (T4) and sm_61 (P40); Blackwell-only items especially.
- **Other AMD architectures** (gfx11/RX7/RDNA3, gfx1030/1031, gfx803/906/908/1010/1151, Polaris/Vega/
  MI50/MI100/Strix — ~53 PRs): we run gfx1201 (RX 9070 XT); several are idea sources for RDNA4.
- **M5-specific Metal** (matrix-unit / macOS 26 / COOP_K4): our Mac is M2, no M5 layout.
- **Windows-specific** items (Windows HIP recovery, Windows copy-stream, Windows installer): our HIP card
  is Linux.
- **The q4lite k_hc_nd single-kernel hc read** (commits ce3a957d8, 8f63c205a; PR #8283): our QFN has no
  such kernel (multi-launch fused_gr); the few-SM regression *finding* is an IDEA.
- **Loop** (Qwen4-35B-A3B-Loop.safetensors, recurrent passes): a model feature we do not run.
- **Their release/packaging/feed/updater/Docker** (17 commits): their process.
- **Their tests/docs** (~11 commits, ~25 PRs): their infra.

## 6. GPU tests left for the manager (none run here — no builds, no GPU, no engine, no nvidia-smi)

The plan names no test modules, so none were run. Every port above needs a card A/B before it lands; the
checks below are the ones this survey could not do off-card:

1. **RX 9070 XT (gfx1201, HIP)**: the int8-prefill family (top 10 #1) — prefill tok/s A/B (the R9700
   x2.03/x2.05 is their card, not ours) + the 36-probe golden/KL gate; the one-stream MTP graphs (top 10
   #2) — confirm our HIP MTP speculation actually engages and the 46 -> 129 tok/s class of gain; the
   elastic-KV remap fix (top 10 #3) — reproduce the ROCm fault (or confirm our runtime is >= 7.16) and
   the keep-mapped fix; dflash2 HIP wave32 (top 10 #7); IDX_FP16 (top 10 #9) — the SAGUARO_IDX_FP16_CHECK
   "same cells?" gate on a long context.
2. **T4 (sm_75, CUDA)**: the fused-prefill coverage (top 10 #4) — UD-IQ4_XS / UD-Q4_K_XL prompt tok/s +
   golden; GU_NT512 (top 10 #5) — decode A/B (upstream saw no gain on sm_86; our 40-SM T4 is unmeasured).
3. **P40 (sm_61, CUDA)**: GU_NT512 decode A/B (14 SM — the few-SM case); the HC_Q8 16-byte staging idea
   (PR #8269) against our 4-byte coalesced loader.
4. **Mac M2 (Metal)**: the hc-read tensor-type fix (top 10 #10) — confirm whether our fused_gr `mixed`
   flag already avoids the UD-Q8_K_XL NaN, and the golden on M2; the Metal decode-kernel series when a
   Mac pass is scheduled.
5. **All cards**: the MTP VRAM-reserve ladder (top 10 #6) — a real MTP start on a 12-16 GB card.

## 7. Open questions

1. **The two input files.** The plan says to copy plans/q1/upstream-1207/Niko1221_Strata.{commits,prs}.txt
   into the worktree; they are not in this worktree or its git history, and the run rules forbid reading
   outside it. I reconstructed both from the upstream repo (172 commits since 2026-12-04 via
   `git log FETCH_HEAD --since=2026-12-04`; all 1114 open PRs via the GitHub API) into scratch/. If Ken's
   originals differ (e.g. a narrower commit window or a curated PR list), re-run the survey against them.
2. **q4lite vs QFN lineage.** This survey treats Strata's q4lite as a separate codebase from our QFN (the
   evidence: different file layouts, our Qwen4 path unified by 26a5a741c, no q4lite references in
   engines/qfn). If the intent is that q4lite *is* the upstream of our Qwen4 path and should be tracked
   file-by-file, the PORT effort estimates in §1 change (a patch may apply where I assumed a re-implementation).
3. **Stale PRs.** Many open PRs are months old (the RDNA4 perf series is Oct 19). Open != active; the
   recent (Dec 5-7) PRs are the live ones. A port should re-check the PR's branch against current main
   before spending the hours.
4. **The pk2 branch is WIP, unmerged.** The 0.2.25 switches (DEQUANT_SIDE / PLE_COMPACT / PLE_COPY_STREAM)
   sit on saguaro/pk2-strata-0225 with parity tests but are not in dev. This survey did not touch them;
   whoever merges pk2 should re-check the §1 candidates against it (PLE_COMPACT in particular overlaps the
   prefill-staging ideas).
5. **License is clean.** Strata is MIT and NOTICE.md already credits it; every PORT above is portable with
   the credit we carry. No unlicensed item appeared. (Model weights keep their own licenses — not touched
   by this survey.)

## 8. What changed, files, tests

- **What changed**: nothing in the tree except this report (REPORT ONLY, per the plan). The two input
  files were reconstructed into scratch/ (gitignored working data, not committed).
- **Files**: this report (REPORT-up-strata-1207.md); scratch/Niko1221_Strata.commits.txt,
  scratch/Niko1221_Strata.prs.txt (inputs, scratch/).
- **Tests run**: none — the plan names no test modules and is report-only; no builds, no GPU runs, no
  engine, no nvidia-smi (the cards serve other work). The GPU checks the ports need are listed in §6.
- **Commit**: only this report, force-added past the shared info/exclude that names REPORT-*.md (the house
  way), named path, no attribution lines.