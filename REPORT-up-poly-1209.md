# REPORT-up-poly-1209 — upstream intake survey: simplexai-labs/PolyStrata

Task: `PLAN-up-poly-1209.md` (report only, no code changes). Date: 2026-12-09.
Role: coder. Base: `saguaro/q1-up-poly-1209` @ `39e2655b4` (VERSION 1.3.6-dev).

## 0. Method, provenance, and the one deviation

The plan names two input files (`plans/q1/upstream-1209/simplexai-labs_PolyStrata.{commits,prs}.txt`)
and a local clone at `/data/llm/ref/polystrata`. **Neither exists inside this worktree**, and the ref
path is outside the worktree (reading it would violate the run's stay-inside constraint), so the inputs
were regenerated locally and the deviation is recorded here - the same deviation the 1207 survey
recorded (its §0) and the `port-poly-basinkv` run recorded (its report's provenance section):

- Fresh clone of `https://github.com/simplexai-labs/PolyStrata` into `scratch/polystrata`
  (main at `3649b66fa`, pushed 2026-12-09T07:11Z). All upstream hashes/subjects/diffs below come
  from this clone (`git log` / `git show`).
- `scratch/simplexai-labs_PolyStrata.commits.txt` — **49 commits** with commit date >= 2026-12-07
  (`hash|date|author|subject`, `git log --since=2026-12-07`). Four of them (the SYCL cluster,
  §4.1 rows `a1d82b8eb`/`3b0a7c0c7`/`37185eed1`/`db6bd2cca`) carry author dates of 12-01/12-04 but
  were merged into main on 12-07, so commit date puts them in this window.
- `scratch/simplexai-labs_PolyStrata.prs.txt` — **24 open PRs opened >= 2026-12-07**
  (`gh pr list -R simplexai-labs/PolyStrata --state open --limit 500 --json ...`, filtered on
  `createdAt`). `gh` works here (authenticated read), so every PR body was read with
  `gh pr view N` for the 18 PRs new since the 1207 survey; the other 6 (570/569/564/545/541/536,
  all opened 12-07) were already classified by REPORT-up-poly-1207.md and are referenced, not
  repeated (the plan's "do not repeat" line).
- `scratch/commit-bodies.txt` (424 lines, all commit bodies), `scratch/diffstats.txt` (196 lines,
  per-commit file stats), `scratch/prs-batch1.txt` (1212 lines, the 18 new PR bodies), and
  `scratch/REPORT-up-poly-1207.md` (the previous intake, recovered from
  `git show saguaro/q1-up-poly-1207:REPORT-up-poly-1207.md`).

No builds, no GPU runs, no CUDA/HIP tests, no `nvidia-smi`. Nothing outside the worktree was read
or written; the only network operations were the clone and the `gh` reads (public-repo reads, the
same two the 1207 and basalt surveys used). `scratch/` is gitignored (`.gitignore:22`); only this
report is committed (force-added past the shared exclude that names it at `info/exclude:953`, the
house way; the PLAN stays uncommitted, excluded at `:952`).

**Scale of the upstream window.** PolyStrata's `strata-poly` engine is the same family our QFN
engine descends from (GGUF arch `qwen4exp`, `engines/qfn/include/strata/artifact/model_family.hpp:22`;
our Qwen4-35B-A3B and Qwen3.8-Flash-Next both run on it, `docs/MODELS.md:42-43`), with CUDA, HIP
(gfx1201) and Metal. This window is dominated by one author's (VecSzn) **Phase-2 batch**: ~20 new
opt-in `STRATA_POLY_*` switches (fused kernels, TC attention, whole-model graphs, doorbells, VRAM
reclamation), then `94c421f4c` promoting the evidence-backed ones to hardware-gated defaults with
`=0` rollback, then `becd21d0f` red-team-fixing them. Most of the new kernels are **SM80+/Blackwell
or Windows-WDDM specific** - our fleet (T4 sm_75, P40 sm_61, RX 9070 XT gfx1201, Mac Metal M2) has
no Ampere-or-newer card, so those rows are NOT-APPLICABLE. The portable value is smaller than 1207's
window but real: a NUMA affinity fix with measurements on dual-socket hardware (PR 607), the Turing
int8 prompt unlock (`097a4628a`, T4 is sm_75), a fence-free GR/MoE-combine pair claimed 0-ULP
(`1103eadce`), DFlash2 early-commit + fused Q4 top-K (`3e96449f7`), the fused MoE grouped kernels
that run on wave32 HIP (`4b6b7aa0b`), two serve-layer Qwen4 correctness fixes (PR 598, and the
parser lesson inside `becd21d0f`), and the Windows memory guards (`30a998176`, PR 614) that land
squarely on four of our 1.3.5 bug classes (§2). BasinKV moved upstream again (summary-index skip
`4f87d8031`, batch PRs 585/586/569) - follow-ups to the snapshot our queued
`saguaro/q1-port-poly-basinkv` port took (`refs/poly/pr557`).

## 1. License

PolyStrata is **MIT** (`gh api repos/simplexai-labs/PolyStrata` → `license.spdx_id: MIT`; the
`LICENSE` carries "Copyright (c) 2026 Niko1221 and the Strata contributors / VecSzn and the
PolyStrata contributors", as 1207 §1 recorded). MIT is portable with NOTICE credit. Per-file notes
for this window:

- Everything in the window is inside the MIT repo - the SYCL cluster (glorysdj), the community
  benchmarks, the BasinKV follow-ups, the VecSzn Phase-2 batch, the serve/setup ports. **Nothing in
  this window is unlicensed or ideas-only**; no file had to be downgraded for license reasons.
- Our `NOTICE.md` on dev still does **not** credit PolyStrata (0 matches on HEAD; the credit lives
  on the queued 1.3.6 branch - `f7377e596` "NOTICE.md: credit the 1.3.6 port batch's two external
  sources - PolyStrata and Basalt", not an ancestor of HEAD, verified with
  `git merge-base --is-ancestor`). The same is true of the 1207 report's §1 note; a port from this
  window adds the credit the house way (NOTICE.md entry + file header, as the X13 and basinkv ports
  did).
- `4c80d3949` ports two Strata-server fixes (EMPTY-0229, #8183) into their `terminal/serve/` -
  still MIT in-repo. The Looped-Qwen4 reference-repo license question (1207 Q3) is untouched by
  this window.

## 2. First flags: the four 1.3.5 bug classes (the plan's "flag those first")

The plan asks for anything that fixes a bug class we hit in 1.3.5 - low-RAM OOM at start, building
for the wrong GPU arch, small-card VRAM reserve, Windows build/setup - flagged first. Four items
match; none is a port we would start today, but all four are reference material for the manager's
Windows/small-card days and two are small PORT candidates (§3 #6/#7).

### 2.1 Low-RAM OOM at start (our 1.3.5 release blocker: `--ple-io auto` OOM-kill, CHANGELOG.md:48)

- **`30a998176`** (port of Strata #8413, §3 #7): a Windows Qwen4 **RAM-keep floor** - the server
  asks the engine to keep `STRATA_RAM_KEEP_GIB` = 1/5 of the PC's RAM rounded up, clamped to
  [5, 8] GiB (7 on a 31 GB PC), via `qwen4_ram_keep_for` / `qwen4_with_ram_keep_env`
  (their `terminal/serve/server.py:4458+`) plus `--conversation-cache-min-free-mib` matched to the
  same floor, and it yields to any explicit RAM flag the config carries (`QWEN4_RAM_OWN_FLAGS`).
  Our 1.3.5 fix (`expert_tier_want`, expert_source.hpp) counts the expert tier's real size for the
  PLE decision on **every** platform and downgrades an unlockable table to `direct`; theirs is an
  additional Windows-Qwen4 floor on top of the same idea - complementary, not a duplicate. The
  yield-to-explicit-flags rule and the "announce the floor in one line" pattern are both worth
  borrowing if we ever add a RAM floor.
- **PR 603** (Windows mapped cold experts): the ordering lesson - `maybe_shrink_host_ram()`
  re-reads `available_host_bytes()` **after** the reclaim so returned Standby pages avoid
  unnecessary conversation-cache evictions. Our shrink path (`serve/` park budget,
  `SAGUARO_PARK_*`) reclaims before deciding; the re-read-after-reclaim order is a one-line class
  we could carry.
- **PR 613** (host KV in RAM) keeps 2.85 GB of pinned RAM at 262K on an 8 GB card and documents
  the 3 GiB soft floor vs `--ram-experts-mib` / `--conversation-cache-mib` - the same budget
  arithmetic our 1.3.5 fix now does in one function.

### 2.2 Building for the wrong GPU arch (our 1.3.5 fix: the hardcoded sm_75 list + the JIT-PTX
tensor-core trap, CHANGELOG.md:30, `strata/core/image_arch.hpp`)

- **`9c6d72f6f`**: a different subclass of the same family - not a wrong arch list but a
  **compiler miscompile**: nvcc 13.0 CSE-hoists `(tid>>5)*4` as `(tid>>3)` from a `lane==0` branch
  into `lane==31` in QSA `block_excl_scan_256` on sm_120, fixed with an `asm("" : "+r"(warp))`
  barrier and by separating the scan array from the temp union. Our tree carries the same
  `block_excl_scan` family (`engines/qfn/src/kernels/cuda/qsa_select.cu`) - the class says: any
  nvcc-13.x-built image for a new arch owes a parity re-run of the scan kernels, and the fix shape
  (opaque barrier + no union aliasing across a lane branch) is the known workaround. sm_120 is not
  in our fleet, so this is an audit note for the manager's list, not a port.
- **`24d8dc793`**'s build half: `build_vision_hip` stopped setting the ROCm environment when a
  system `hipconfig` of an older ROCm than `ROCM_SYSTEM_MIN` existed while `rocm_root` picked the
  wheels - cmake then died with `Unexpected HIP_PLATFORM:`. Class: build-environment detection
  keyed on a probe's presence instead of the build's own choice. **We are covered on this one**:
  our HIP build sets the environment unconditionally (`saguaro.py:3526`
  `HIP_PLATFORM="amd", HIP_COMPILER="clang", HIP_RUNTIME="rocclr"`), which is exactly the shape
  their fix moves toward. Noted as a confirmed-AH, not a port.
- **`1385941bb`**: cmake `string(CONCAT)` generation of the kernel-stack header + a stale lib list
  + a missing `STRATA_POLY_GDN_MMA` define - class: generated-build-file correctness. Our generated
  files are `serve/qfn_engine.py` (extractor rule) and `cmake/build_id.cmake`; nothing to take,
  the class is noted.

### 2.3 Small-card VRAM reserve (our 12-09 fix: reserve-small-card, `tools/test_setup_qfn.py:1561`)

- **`30a998176`** again: the Windows WDDM safety floor **by card size** - 1280 MiB from 15 GiB,
  960 from 9.5, 640 from 5.5 (their `qwen4_wddm_reserve_floor_mib`, mirroring Strata's
  `low_vram_rules.hpp`), raising a Linux-tuned `--vram-reserve-mib 512` to the floor and supplying
  it when absent on strata-poly. Our rule is the same shape for Linux (3072 where a desktop may
  run or the display is unknown, 1536 on every card of 12 GB or less, 512 headless, 1024 on the
  measured P40 host - `test_setup_qfn.py:1523-1573`); theirs is the Windows-WDDM twin. When the
  first Windows card run is graded, the two rules should be reconciled into one table.
- **PR 614** (`--vram-physical`): on WDDM, `cudaMemGetInfo`'s free figure is the OS's DXGI budget
  left over, not the card's - on an RTX 4060 Laptop 8 GB with the display on the iGPU about 1 GB
  of the card sat unused (experts 1,278 → 1,612 with `--kv-whole`, 2,262 → 2,733 with `--vram-pool`;
  peak 7,127 → 7,773 MiB; llama.cpp fills ~7.7 GB on the same card). Their fix reads the card's
  free VRAM from NVML behind a function-pointer hook (`vram_physical.hpp`, `sizing_free_bytes`)
  with the `--vram-reserve-mib` floor kept. We size from DXGI on Windows AMD
  (`serve/telemetry.py`'s `_WinGpu`, `serve/test_telemetry.py:358+`) - if we ever size a cache
  from a Windows free-VRAM figure, the "read the card, not the budget" lesson and the
  handle-re-make discovery (Windows refuses `cuMemSetAccess` on handles created over budget; fresh
  handles never fail, they just spill at 27 GB/s past the card) apply. Windows + NVIDIA only, so
  NA for the Linux fleet today.
- **PR 611** (elastic GPU vision on demand): the encoder holds ~1.5 GiB from the first second on
  their side; on ours the elastic encoder already starts on demand and lends via VLEND/VRECLAIM
  (`serve/server.py:4496-4506`, `serve/test_vision_elastic.py`, the T4 configs'
  `SAGUARO_ELASTIC_SLOTS_GIVE=1`) - **ALREADY-HAVE**, their launch-time-gate removal is the same
  move our 1.2.x lending made.
- **`cec9a59e1`** (#534 `--vram-pool-physical`), **`834beb162`** (#549 Windows HIP pool),
  **`d963e99dd`** (#584 DXGI double-counting in `ensure_vram_for_kv`): all inside their
  `--vram-pool` subsystem, which we do not have - class notes only (a claimed pool's handles are
  already charged whether mapped or not; unmapped handles freed without `cuMemRelease` are
  double-counted against DXGI).
- Evidence rows for 8 GB cards: **`249bea89b`** (RTX 5060 Laptop 8 GB, `--cold-q2-lut` +
  `--ram-experts-mib 2048` A/B) and **PR 616** (RTX 2060 Super 8 GB, Turing: UD-IQ2_XS + BasinKV +
  `--draft-vocab-file` + `--draft-head-q4`, decode 75.2 tok/s, 32K prompt 679.2 tok/s, VRAM flat
  7,321 MiB, 69% session-cache hit) - the second is a community run of almost exactly the 1207
  top-10 flag set on a Turing card.

### 2.4 Windows build/setup (our 1.3.5: the Windows source builds, "written for Windows, not yet
built or run on a Windows PC", CHANGELOG.md:36-37, MODELS.md:43)

- **`30a998176`** (§2.1/§2.3 above) - the setup writes the WDDM floor on Windows discrete cards
  (`terminal/setup.py:11615+`, UMA/iGPU excluded) and the server guards every Qwen4 start.
- **PR 594** (read the VRAM experts ahead of their uploads): on Windows a cold load faults mapped
  GGUF pages in a few at a time - ~350 MB/s off the drive where the same drive reads cached at
  3.3 GB/s; cold load 47.9/45.6 s → **14.5/13.9 s** on an RX 7900 XTX, 11.5 → 6.4/6.5 s on an RTX
  4070 box with 4 GiB of RAM free, same tokens (frozen experts, 3/3 + 4/4). Their two-thread 8 MiB
  `ReadFile` read-ahead, per layer, card-taken experts only, no `FILE_FLAG_SEQUENTIAL_SCAN`
  (those pages land low-priority and get reused before the copy - measured 11.9 s, no faster).
  Same root cause as Strata #2672 in the classic engine. NA for our Linux fleet (the kernel's
  read-ahead serves a mapping's faults in large reads - they say so), but it is the reference
  shape for our first Windows cold-load measurements, and our Windows load path faults mapped pages
  the same way.
- **PR 603** (zero-copy mapped cold experts + `VirtualUnlock` trimming): `ZwReadFile` was ~29.7%
  of CPU and 8 pool threads busy-spinned ~18.5%; the mmap path takes 2-way decode from 21.6 to
  **37.4 tok/s/slot (+73.3%)** on an RTX 5060 Laptop 8 GB with 0 MB/s of read traffic. Windows-only
  pool path; class note (busy-spin → backoff-park, batched demand reads, trim cold-tail pages
  first) for when a Windows cold-pool run is graded.
- **`24d8dc793`**: pictures on AMD on Linux became possible (their poly had turned them off on
  every HIP card although the tower compiles under HIP); measured on an RX 7900 XTX: HIP reader
  0.26-0.40 s a picture vs 2.1-3.2 s on the CPU, 791 MiB at 1,024 image tokens, tower cosine
  0.999998. Ours: the vision tower's reader is built for the customer's cards and "no AMD picture
  run measured yet" (`docs/MODELS.md:43`) - their measurement is the missing data point's shape,
  and their `build_vision_hip` ROCm-env fix is §2.2's confirmed-AH.
- **`491871330`** (macOS conftest `_SysView` platform patch) - their test infrastructure; NA.

## 3. Top 10 PORT candidates, ranked by expected value

Expected value = (our fleet exposure) × (their measured gain) × (confidence) ÷ (effort × risk).
"exact" = bit-identical / answer-preserving; "numerics-changing" = output may differ, so opt-in +
KL/NIAH gate per house precedent. Effort is rough agent-hours. The 1207 top-10 all have queued port
branches (§5); this list is **this window's new items only**, ranked fresh.

### 1. NUMA: bind engine threads to the active GPU's NUMA node — PR `607`
What it gives: `stay_near()` bound CPU affinity only when >= 60% of sampled GGUF pages were hot on
one node; PR 607 binds to the GPU's own node in the four cases where page-cache locality does not
apply (all experts in VRAM; self-allocated pinned mirrors; cold files; split caches), probes
residency with `mincore()` before touching pages so cold files are never faulted onto an arbitrary
node, looks the node up via `cudaDeviceGetPCIBusId`/`hipDeviceGetPCIBusId` +
`/sys/bus/pci/devices/<bdf>/numa_node`, runs the bind **before** the cold pool / cold LUT / mirror
/ workers are created, and honors every opt-out (`--any-node`, `STRATA_NUMA_CARD=0`, explicit
`--pin-workers`, external taskset, cross-NUMA multi-GPU stays unbound). **Exact** (thread placement
only: 64/64 and 32/32 bit-exact greedy parity in their matrix). Engine: QFN host side, CUDA + HIP
(both PCI-bus lookups are in their code), Linux.
Evidence (dual-socket Xeon 8473C, 208 CPUs, 2 nodes, 4x RTX PRO 6000): Qwen4-35B-A3B UD-Q4_K_XL
decode **145.4 vs 161.3 ms (+10.9%)**; Inkling-2-Mini UD-Q3_K_XL decode **+27.3%**, prefill
**+18.7%**; pinned-mirror placement 98.2% / 100.0% of anon pages on the GPU's node.
Why: our tree has the memory half (`SAGUARO_NUMA_PLACE` per-stage host memory,
`engines/qfn/src/core/numa_place.cpp`, `park_numa.cpp`, `generate.cpp:6213-6223`,
`expert_source.cpp:6578`) and explicit
worker pinning (`pool_affinity_linux.hpp`, `--pool-workers`, `generate.cpp:735`) but **no automatic
GPU-node thread bind** - 1207's open question Q6 asked exactly this about `1baa58433` (the thread
cap, whose follow-up this PR is). Our multi-socket exposure is unverified (open question Q1), which
is the main risk on the ranking.
Risk/effort: **M, 8-16 h**; low (pure decision/parsing helpers + one ordering move; their 21-scenario
matrix is the test plan; opt-outs already have house analogues).

### 2. Turing int8 prompt products for Qwen4 — `097a4628a` (#340)
What it gives: `--prompt-int8` (the int8 tensor-core prompt GEMM, `gemm_iq_i8_turing`, the kernel
Ampere+ takes by default) unlocked for Qwen4 and Gemma 4 (Inkling 2's only before), with the
Turing expert-tiles launch grouping alongside. **Numerics-changing**: their own data - same
most-likely token as the FP16 halves at **560 of 576 steps (97.2%)**, under the 97.8% a default
change needs, so it stays opt-in; on AMD RDNA3/4 it is the default; GTX 16 / MX450 / MX550 (sm_75
without TCs) get a warning that emulated m8n8k16 may be slower. Engine: QFN, CUDA sm_75 (T4!) and
HIP-default-on.
Evidence: no tok/s number in the commit; the 97.2% top-1 figure and the expert-tiles coupling are
the evidence; the kernel family is the one Ampere+ already defaults to upstream.
Why: **T4 is sm_75 and is our served card**. Our own sm_75 int8 fused prompt path exists but covers
only the Q2_0 pack - "the codebook formats' do not fit 64 KB at 4 warps a row"
(`engines/qfn/src/prefill/moe_fused_iq.cu:1198`, `:1306-1311`, `SAGUARO_PF_FUSED_SM75`) - so Qwen4
UD-pack prompts on a T4 run FP16 today. The port question is whether their i8_mma Turing tiling
fits the codebook formats in our 64 KB budget (theirs evidently does) and which quants our T4 hosts
serve (open question Q3: the default is UD-Q4_K_XL - Q4_K is not an IQ codebook format, and their
commit does not say whether `gemm_iq_i8_turing` covers it).
Risk/effort: **M, 12-20 h**; medium (numerics-changing → opt-in + KL gate + top-1 disclosure per
house precedent; the 97.2% figure must be re-measured on our packs, not inherited).

### 3. Fence-free GR up + float4 MoE combine — `1103eadce` (STRATA_POLY_GR_FAST)
What it gives: a fence-free 32-column single-launch GR up kernel - each CTA owns a whole 32-column
Q8_1 block, 512 threads staging `lo` once, quantizing from shared memory with **zero
`__threadfence()`, zero global atomicAdd, zero volatile DRAM readback** - plus a vectorized 128-bit
float4 MoE combine + GR tail write + optional DFlash2 tap. **Exact**: "bit-for-bit identical to
`q4_moe_combine_gr_write_kernel` (0-ULP)" (their claim against their stock kernel; our parity
contract is G-C-judged - open question Q6). Engine: QFN, CUDA (DP4A-based; DP4A is sm_61+, so T4
and P40 are in scope) - the commit does not gate on arch beyond the DP4A floor.
Evidence: no tok/s number in the commit; the 0-ULP claim + their `qwen4_test.cu` additions (+421
lines) are the evidence.
Why: GR is the hottest non-MoE path - our own header counts "96 + 96 times per token" for the
native shape (`engines/qfn/include/strata/kernels/fused_gr.hpp:3-5`) - and our fused GR still uses
`__threadfence()` + `atomicAdd` for the stream reduction (`engines/qfn/src/kernels/cuda/fused_gr.cu:235-244`).
Removing the fence/atomic pair from a per-token kernel is a launch-and-stall win on every card,
largest where launches are expensive (T4 staging, MTP verify windows). Diff-and-take against our
`fused_gr.cu` + the s2 combine, not a rewrite.
Risk/effort: **M, 8-16 h**; medium (kernel restructure; the 0-ULP claim is against their kernel -
ours needs the parity test first; their own `becd21d0f` had to fix a GR_FUSED parity bug the same
day, §4.3's lesson list).

### 4. DFlash2 early commit + fused Q4 top-K — `3e96449f7` (PDL half is NA)
What it gives: (a) **early commit** - the DFlash2 context commit warms its graphs on an idle device
at load (clean fallback on error so a lazy CUDA load cannot wedge the first window) and then commits
on a dedicated stream **overlapped with the target LM head**; (b) **fused Q4 top-K** - with
`--draft-head-q4` active, a fused Q4_0 draft-LM-head GEMV + per-CTA top-16 extraction
(n_in <= 2048) eliminating the full `[ndraft][n_dvocab]` FP32 logit DRAM writes/reads and the draft
logits buffer; (c) PDL for the DFlash2 graph kernels - **sm_90+ only, safe no-op on sm_89/HIP** →
NOT-APPLICABLE for our fleet; (d) hardening (the `becd21d0f` race fix - `wait_early_commit` before
the pending flush - belongs to this take). **Exact-or-near**: (a) is an overlap (answers unchanged);
(b) changes where the logits are computed - the top-16 extraction must preserve selection, their
`dflash2_poly_test.cu` (+310 lines) is the reference. Engine: QFN, CUDA + HIP (the commit's
dflash2_poly.cu is shared CUDA/HIP).
Evidence: no measured number in the commit or the settings-register note; the test suite + the
register notes (quoted in §4.1) are the evidence. 1207 §2's item 6 flagged our `df2_head_q4`
default with their Q8_0-vs-Q4_0 drafter-AL data (open question Q5, carried) - (b) touches the same
head, so the two should be graded together.
Why: our DFlash2/MTP path (`engines/qfn/src/core/dflash2.cpp`, `kernels/cuda/dflash2.cu`,
`df2_head_q4`, `mtp.cpp`/`dmtp.cpp`) has neither the commit overlap nor the fused top-K; draft
latency is on the critical path of every drafted token on every card.
Risk/effort: **M, 8-16 h** after diffing our df2 head against their `draft_head_q4.cuh`; low-med
(verify-window parity is the gate; the lazy-load fallback pattern is a known class - our engine
already prints arch/refusal lines at load, `engines/qfn/src/core/device.cu:53-62`).

### 5. Fused MoE grouped kernels — `4b6b7aa0b` (STRATA_POLY_MOE_FUSED)
What it gives: two-launch fused MoE - gate + up + SwiGLU + clamp + Q8_1 quantization in one kernel
(no global gate/up round-trip), then a Mode-8 LDS-staged down kernel. "Ported cleanly from upstream
Strata (`iq_kernels.cu`)" - **the same ancestor as our `iq_kernels.cu`** - with: split-bank u32 LDS
grid staging + branchless SWAR sign negation for IQ2_XXS/XS/S, staged grids for IQ3_XXS/S and
IQ1_S/M, "full support for IQ4_XS, Q2_K, Q3_K, Q4_K, Q5_K, Q6_K, Q8_0 at n >= 1 on ALL cards
(CUDA & wave32 HIP)", a 16-warp NT=512 specialization for Qwen4 2048x512 on sm_89/sm_120 (NA for
us), and a 16-lane sub-warp down path at n_items == 16 claimed "100% active lanes, 0-ULP".
Engine: QFN, CUDA **and wave32 HIP** (the RX 9070 XT is in scope - the only window item besides the
NUMA bind and the GDN scan family that touches gfx1201).
Evidence: no tok/s number in the commit; `moe_grouped_test.cu` (+468 lines) + the 94c421f4c
promotion (it became a CUDA default) are the evidence.
Why: our grouped expert path is `s2_expert_grouped.cu` (+ the `_qwen4` shape compile) - dp4a, one
warp per output row, gate-major layout with the swiglu in a separate pass
(`engines/qfn/src/kernels/cuda/s2_expert_grouped.cu:150-185`). Theirs fuses the whole gate/up/swiglu/
quantize chain into the expert kernel and stages down through LDS. Diff-and-take is possible because
both descend from the same `iq_kernels.cu`, but the summation contracts differ (ours is
G-C-judged, their header says so) - Q6's gate shape applies.
Risk/effort: **L, 16-32 h**; medium (large new kernel file, per-format parity, the wave32 HIP build
on gfx1201 is a compile gate before anything else).

### 6. Drop a dead tool-markup block beside a real structured call — PR `598`
What it gives: a serve-layer Qwen4 correctness fix. A reply can carry the same call twice - once as
a real `tool_call`, once written as markup the parser cannot read (Qwen4 writes `<function>` without
the `=`, so the block stays text while the template parse still yields a valid call). Their
`ToolMarkupHold.push()` held the block and released it into `content` when the call event arrived,
so the client rendered the XML beside a call it had already made; the fix drops a held block that
is nothing but dead markup when the call arrives (prose after it still goes out; a block with no
call still takes the retry path). **Exact** (only dead text is dropped). Engine: `serve/` (Python),
every backend.
Evidence: seen on Qwen4-35B-A3B-Unbound v1.1 IQ4_XS, Windows, 10 GB card: **1 leaking turn in 8**
fresh chats, **0 in 6** after the change; tool round-trip 3/3 with empty content; repro needs no
model (two pushes into their hold class); 27 tests OK.
Why: our parser has the same exposure in a different shape - `FUNC_START` is `"<function="`
(`serve/frontend.py:859`), so a `<function>` block without `=` is plain text and flows out as
content, while a real call in the same reply parses and emits `tool_call`: the client sees both. We
run Qwen4 with tool calls on every host class. The fix pattern (hold the block; drop it when a real
call parses; keep the prose) maps onto our `_TOOL_PROTOCOL_MARKUP` check (`serve/frontend.py:862`,
`:1803`) and the malformed-call path (#613, `serve/frontend.py:2160-2172`,
`serve/server.py:6900-6905`).
Risk/effort: **S, 2-4 h**; low (serve-layer, unit-testable without a model, their repro is the test).

### 7. Windows WDDM VRAM floor + RAM-keep guard — `30a998176` (#8413)
What it gives: §2.1/§2.3's item, as a port: the setup writes the card-size WDDM reserve floor
(1280/960/640 MiB) on Windows discrete cards, and the server adds `STRATA_RAM_KEEP_GIB`
(RAM/5, clamped [5, 8] GiB) + `--conversation-cache-min-free-mib` to every Qwen4 start, yielding
to any explicit RAM flag, announcing both in one line, off via
`STRATA_NO_QWEN4_MEMORY_GUARD=1` / `"memory_guard": false`, opt-in on Linux. **Exact** (argument
injection; the engine's own behavior is theirs). Engine: `saguaro.py` setup + `serve/` (Python).
Evidence: their `test_qwen4_windows_memory_guard.py` (+243 lines) + the Strata #8413 origin (a
Windows Qwen4 display-paging incident in the classic engine).
Why: §2's four-class flag. Our Linux reserve rule is done (12-09); the Windows side is "written for
Windows, not yet built or run" (MODELS.md:43) - when the manager's first Windows card run happens,
this is the reference implementation for both the VRAM floor and the RAM floor, and the
yield-to-explicit-flags + announce-once patterns are worth carrying regardless.
Risk/effort: **S-M, 4-8 h**; low (Python, testable with faked card/RAM reads the way
`test_setup_qfn.py`'s ReserveRule does).

### 8. Multi-sequence fused GDN decode — PR `586`'s `q4_gdn_decode_fused_seqs` (the BasinKV halves
are follow-ups to our queued port)
What it gives: inside `Engine::step()`'s `rows_of_` (multi-sequence) path, one kernel per GDN layer
instead of eight - conv4 + SiLU + L2 norm + decay/update gates + register recurrent-state update
across sequences + sigmoid output gate + fused Q8_1 quantization - plus `lin_mixed` fusing the
(wq, wk, wv[, idx projections]) launches and `head_norm_rope_rows` batching Q/K RMSNorm + IMRoPE
across sequences. Requires s_dim == 128 (Qwen4's). "Portable CUDA/HIP C++ kernels without inline
PTX" → gfx1201 in scope. **Exact-or-near**: their regression suite pins graph-vs-eager and
multi-seq parity (114 checks, 0 failed); the fused state update is per-sequence register-resident.
Engine: QFN, CUDA + HIP.
Evidence: measured inside PR 586's stack (RTX 5060 Laptop 8 GB): with the BasinKV halves and #578,
4-phase replay 42.44 → 36.11 s (-14.9%), 2-way BGEN 50.20 tok/s (+42.2%), 40-turn session 517 →
368 s (-28.8%), 32/32 exact tokens; the GDN fusion's share is not isolated (open - the PR is one
stack).
Why: GDN is 30 of Qwen4's 40 layers; our `fused_gdn.cu` is solo-shaped (three kernels:
`gdn_conv_l2_kernel`, `gdn_ab_kernel`, `gdn_step_norm_kernel`,
`engines/qfn/src/kernels/cuda/fused_gdn.cu:21/:79/:101`) - a batched step runs it per row. The
multi-seq fused variant is the batch/MTP decode shape. Caveat: the PR is stacked on #585 (BasinKV
batch) and the fusion's landing site is their `rows_of_` scheduler - ours is the batch-slot verify
path; diff first (this is an evaluate-then-port, like 1207's item 10).
Risk/effort: **M, 8-16 h** after the diff; medium (batch parity gate on 9070 XT + T4).

### 9. Exact long-context attention cache in RAM — PR `613` (`--kv-block-cache`, `--kv-stage-above`)
What it gives: the whole attention cache in pinned RAM after the prompt; VRAM keeps a ring of the
newest cells + a 32-way set-associative cache of 4-cell blocks; QSA reads its best 512 blocks per
layer per token and a kernel copies the misses (~165 of 512 at 252K) from RAM inside the decode
step, so the attention kernels run unchanged - **bit-identical to plain `--kv q8_0`** (their
`hk_translate_bits` test: 524,288 outputs; 118 regression checks, 11 new). `--kv-stage-above N`
reads the prompt with the whole cache in VRAM at full speed, then demotes at N tokens and hands the
VRAM to the expert cache. Scope: Qwen4, `--kv q8_0` only, one sequence, CUDA + HIP (RX 5700 XT
verified); fp16/nvfp4/q4_0 need a follow-up.
Evidence (RTX 4060 8 GB, UD-IQ4_XS, q8_0): 252K decode **62.3 → 74.2 tok/s** (4K blocks; experts
in VRAM 940 → 2,366); 512K: default **stops out of VRAM**, this runs at 61.6 (BasinKV 61.0);
prompt reads 1,512-1,955 tok/s equal to default up to 252K where BasinKV falls to 486; RX 5700 XT
160K decode 27.9 → 33.2. Pinned RAM 10.9 KB a token (2.85 GB at 262K).
Why it is not higher: **we already ship the host-KV story** - Qwen4's K/V is int8 with
`--kv-resident 32768` (newest positions in VRAM, 0.3 GB) and the whole cache pinned in RAM
(`docs/MODELS.md:439-441`: ~2.6 GB at 256K, 10.3 GB at 1M, 1M on one T4 with 64 GB), built on
`kv_stream.cu`'s host copies. Theirs is bit-exact-vs-q8_0 where ours is int8-by-design, and their
new parts over ours are (a) the **QSA-selected block cache** - a VRAM hot set of the blocks the
indexer actually picks, vs our positional resident window - and (b) the stage-above demotion that
keeps prompt reads at full speed. Both are real wins for decode past the window on 16 GB cards, but
the landing site is the same obstacle the basinkv port hit: "this tree's KV is the cell/page QSA
arena, not upstream's monolithic NHD cache, so the wiring is the report's own L-sized redesign"
(port-poly-basinkv REPORT). Borrow the ideas into `--kv-resident`; do not port the cache.
Risk/effort: **L, 40-80 h** as a port; **S-M** as an idea-shaping input to the resident-window work;
medium (answer-preserving only against q8_0; our int8 arena changes the exactness claim).

### 10. The VRAM-reclamation / stack-limit idea cluster — `69f80359c` + `28dfb0226` + `1385941bb`
What it gives (ideas, not one port): (a) **cuBLAS workspace cap** - `CUBLAS_WORKSPACE_CONFIG=:16:8`
before any handle is created (4 MiB total vs the driver default pool); we already cap it in MM3
(`src/mm3/mm3_main.cpp:2505-2509`, `:4096:8`) but QFN leaves it unset although QFN calls cuBLAS
(`engines/qfn/src/prefill/prefill.cpp`, `kernels/cuda/iq_kernels.cu`) - a VRAM item on small cards;
(b) **stack-limit trim** - `cudaLimitStackSize` down to the cuobjdump-measured per-kernel maximum,
with the ordering rule from `28dfb0226`: on CUDA 12.x changing the limit **after** a `cudaGraphExec_t`
is instantiated invalidates the graph's stack backing and causes unspecified launch failure on
launch - we capture 48 layer graphs (`engines/qfn/src/program/generate.cpp:17`), so any future trim
must precede capture (we set no limit today, so the class cannot arise yet); (c) **PCIe H2D swap
probe** - measure H2D bandwidth at startup and scale the default swap count below 50 GB/s (we tune
the PCIe share offline with `--calibrate`; a startup probe is the online twin); (d) **async loan
return** - unmap prompt/stage scratch once in end_read, grow the expert cache in usage-sorted order,
stream returned experts in throttled 64-expert batches overlapped with initial decode (compare our
post-prompt cache growth); (e) **graph LRU cap** (16 passes) and the **WDDM pinned-host tax probe**
(Windows). Engine: host side + cmake; all cards.
Evidence: their register notes (quoted §4.1) + the 94c421f4c promotion of TRIM_STACK to a CUDA
default; no standalone numbers.
Risk/effort: **S each, 2-6 h**; low (env/cmake/startup-order changes; (a) and (b) are the ones with
a measured VRAM story on 8-16 GB cards).

### Cheap docs-evidence intake (not a code port — fold into SPEEDS.md / MODELS.md / fit tables)
`3649b66fa` (Radeon 780M 32 GB UMA: Qwen4 IQ4_XS 256K + PLE Direct - the closest thing to a Mac
UMA data point in the repo), `0189f457b` (RX 7600 XT IQ2_S censorbench/QA, base vs abliterated),
`d867d11b9` (RTX 4080 Laptop 12 GB Q3/Q4_K_XL poly.10-12 + ISTA IQ3_XXS), `f68a76266` (RX 5700 XT
8 GB Windows HIP UD-Q4_K_XL - 1207's PR 521 row, now merged), `249bea89b` (RTX 5060 8 GB
cold-q2-lut), PR `616` (RTX 2060 Super 8 GB Turing - §2.3), PR `595` (RTX 3060 12 GB: Unsloth's
grafted MTP layer drafts more - 2.07 vs 1.81 tokens/round - but accepts less - 68.9% vs 75.3% -
and is **not measurably faster**: median 51.25 vs 53.05 tok/s, +1.0% paired; needle 9/9 + ladder
27/27 both arms - a data point against grafting the new MTP layer onto our pins). Effort **S, 2-4 h**,
no risk. PR 595 in particular answers a question our MTP pin could raise (do we want Unsloth's new
MTP layer? their measurement says the graft does not pay on a 12 GB card).

## 4. Full classified table

Legend: **AH** = ALREADY-HAVE (our file:line) · **NA** = NOT-APPLICABLE (reason) · **P** = PORT
(§3 number) · **I** = IDEA (borrow the approach even if not portable as-is). Every one of the 49
commits and 24 PRs is in exactly one row.

### 4.1 Commits (49, commit date >= 2026-12-07)

| Hash | Subject (short) | Area | Class | Note / our anchor |
| --- | --- | --- | --- | --- |
| `097a4628a` | --prompt-int8 unlocked on Turing for Gemma 4 + Qwen4 (#340) | prefill | **P2** | T4 sm_75; ours Q2_0-only on sm_75 (`moe_fused_iq.cu:1198/:1306-1311`); 97.2% top-1 → opt-in + KL |
| `1103eadce` | float4 MoE combine + fence-free GR (GR_FAST) | decode kernels | **P3** | 0-ULP claim; ours fences+atomics at `fused_gr.cu:235-244` |
| `3e96449f7` | DFlash2 PDL, early commit, fused Q4 top-K, hardening | drafting | **P4** | PDL half NA (sm_90+); early-commit race fix is `becd21d0f` |
| `4b6b7aa0b` | fused MoE grouped kernels (MOE_FUSED) | decode kernels | **P5** | wave32 HIP → gfx1201; same `iq_kernels.cu` ancestor as ours; diff vs `s2_expert_grouped.cu` |
| `fa26b7ac0` | opt-in sm_120 NVFP4 mul_at + 32B-coalesced prefill (NVFP4_FAST) | prefill | NA | sm_120 opt-in (`STRATA_POLY_NVFP4_FAST=1`); fleet is pre-Blackwell; same family as `277fe5483` |
| `97f5f2cd9` | opt-in sm_120 4-bit bit-plane LM head + batched FP16 KV append | decode/LM-head | NA/I | head: `STRATA_POLY_LM_HEAD_SM120=1`, sm_120-gated → NA; append half (`STRATA_POLY_BATCH_KV_F16=1`, their comment: ported from upstream `744b5d74b`) is a 2-D-grid multi-token append with ring wrap → **I**: our append is per-token (`kv_append_step`/`kv_append_q8_step`/`kv_append_q4_step`, `layer.cpp:3835-3846`) amortized by the 48 captured layer graphs (`generate.cpp:17`); a batched launch only pays if MTP/PIPED decode grows tokens-per-step |
| `fa05124fb` | fix native_mmvq call + LLM-peaked inputs in bitplane LM-head bench | test | NA | bench-file-only (`qwen4_lm_head_sm120_test.cu`); sm_120 harness fix, no production code |
| `69f80359c` | VRAM reclamation pack, PCIe swap probe, async loan return | VRAM/memory | **P10** | cuBLAS `:16:8` (ours MM3-only, `mm3_main.cpp:2505-2509`); stack trim ordering = `28dfb0226` |
| `28dfb0226` | stack limit before drafter graph capture; Q4 top-K wave tune | build/VRAM | **P10** | CUDA 12.x class: limit change after graph instantiate → unspecified launch failure; we capture 48 graphs (`generate.cpp:17`) |
| `1385941bb` | strata_poly_kernels linkage, stack-limit generation, bell smem | build | NA/§2.2 | their cmake; class note only (generated-build-file correctness) |
| `762a86dc7` | multi-row GPU doorbell, early ring, pool wait | experts/staging | AH+I | ours: `SAGUARO_DOORBELL_STORE` (`verify.cpp:271`), zero-doorbell window graph (`verify.cpp:317`), ring publish (`expert_source.cpp:5211`); I: multi-row verify windows (n>1) on the doorbell - compare our batch-mtp verify shape |
| `6acc9b4da` | single whole-model CUDA graph, full-VRAM decode (FULL_GRAPH) | decode | AH+I | ours: 48 captured layer graphs (`generate.cpp:17`, `session_capture`, `graph.cpp`); theirs is one whole-model graph - a compare, not a gap |
| `a964020c0` | fused HC/GR kernels (GR_FUSED) | decode kernels | AH+I | ours: `fused_gr.cu` + `fused_gr_qwen4.cu`, two-launch read with the write folded in (`fused_gr.hpp:1-18`); theirs adds Q8_1 tail + Q8_0/Q6_K types + PDL/graph; parity lessons in `becd21d0f` (§4.3) |
| `28450f27a` | BF16 TC dense GEMM (DENSE_TC) + Windows pinned-mirror (PREFILL_FAST) | prefill | NA | DENSE_TC: cuBLAS BF16, SM80+ (`__CUDA_ARCH__ >= 800`) - fleet is pre-Ampere; PREFILL_FAST: Windows pinned mirror - §2.4 note |
| `aa9fda408` | QSA Select V2 TC scoring, partitioned prompt top-k, cluster/regs decode top-k | QSA | NA | SM80+ (BF16/3xTF32 TC), CUDA-only (`!STRATA_USE_HIP`); revisit if the fleet gains Ampere+ (1207's standing note) |
| `71ceb110f` | QSA v3 warp TC attention + TC verify_attn | QSA | NA | SM80+ object lib (cmake note: "Opt-in Qwen4 CUDA SM80+ kernels"); CUDA-only |
| `15ad37264` | NInfer-style fused chunk-16 GDN prompt recurrence | GDN | NA | SM80+ (joined `strata_poly_qwen4_opt`, the SM80+ lib), CUDA-only; our Turing twin is `gdn_chunk_sm75.cuh` (`SAGUARO_GDN_CHUNKED_SM75`, `:1-2/:494+`) |
| `289781b27` | XOR-swizzled HD256 NTL=2 decode attention (FDEC_XOR) | attention | NA | sm_89/sm_120, `__CUDA_ARCH__ >= 800`, 49,408 B dynamic SMEM (2 CTAs/SM on sm_89/sm_120) |
| `9c6d72f6f` | nvcc 13.0 sm_120 LEA.HI CSE misalignment in block_excl_scan_256 | QSA/build | NA/§2.2 | sm_120 Blackwell; audit note: our `qsa_select.cu` carries the same scan family - compiler×arch parity class |
| `b218be3bb` | GDN chunk mbarrier synccheck ordering; QSA select_topk_exact barrier/alignment | GDN/QSA | NA/audit | their SM80+ code (mbarrier); racecheck/alignment class → manager's list with `9c6d72f6f` |
| `74a8c8da9` | 8-row AVX2/AVX-VNNI IQ CPU expert kernels (CPU_IQ8) | CPU experts | AH | ours: `iq_avx2_rows.inl` - `gu_rows_nt`/`dot_rows_nt` NT=1..8 (`:591-631`), type 17 IQ2_XS (`:637`), wide prompt form (`:425+`), VNNI copy (`:1-10`), gather variant (`iq_avx2.cpp:490+`) |
| `94c421f4c` | promote evidence-backed opts to hardware-gated defaults, =0 rollback | process | I | CUDA default-ON: BELL_MULTI, ASYNC_RETURN, TRIM_STACK, FULL_GRAPH, DF2_EARLY_COMMIT, QWEN4_BELL; HIP/SYCL/Metal stay opt-in; the pattern (promote only measured switches, gate by hardware, keep =0) is worth borrowing for our SAGUARO_* ladder |
| `becd21d0f` | red-team fixes: FULL_GRAPH+DF2 early-commit race, PDL ld.global.nc, GR_FUSED parity, WDDM tax | audit | I | lessons: no `__ldg` under PDL (stale read-only cache); `expf` not `__expf` for parity; Q8_1 stores round through half; early commit must wait before the pending flush; mirror default couples to PREFILL_FAST - audit list for any P3/P4/P5 take |
| `35bb9a752` | Phase 2 cross-track composition, Metal guard, P2-E register | meta | NA | their integration + settings register |
| `665ac2dc1` | register attention/GDN settings + GPU parity test suite | test | I | `qsa_gdn_opt_test.cu` (976 lines): one suite grading every opt-in TC switch against the stock path - the pattern our per-kernel parity tests (`gr_parity.cpp`, `qsa_parity.cpp`, ...) could consolidate into |
| `a99985243` | register doorbell, VRAM reclamation, DFlash2 settings | docs | NA | their register (the notes quoted in §3 P4/P10) |
| `8bb5537ac` | register MOE_FUSED, GR_FAST, CPU_IQ8 | docs | NA | their register |
| `a9896285e` | register new opts, regenerate SETTINGS.md, fix setup/naming checks | docs | NA | their register |
| `30a998176` | port #8413 Windows Qwen4 WDDM VRAM + RAM reserve guard | serve/setup | **P7**/§2 | floor 1280/960/640 by card size; RAM keep RAM/5 clamp [5,8] GiB; yield to explicit flags; ours: reserve rule `test_setup_qfn.py:1523-1573`, tier counting CHANGELOG.md:48 |
| `4c80d3949` | port EMPTY-0229 glued-fence `</think>` + #8183 resolve_prefix fallback | serve | NA | their OutputParser's #6218 backtick-parity rule caused EMPTY-0229; our quoted-tag rule is different and GLM-only (`serve/frontend.py:2046-2056`, `:1690` #1407, wired at `server.py:7618`) - the glued-fence class cannot arise; `resolve_prefix` was deleted from our server (`3b064de7d`) and its consumer is dormant (`serve/qfn_engine.py:1771-1777`, the batchmtp-prefix report's open question) - no landing site |
| `491871330` | patch setup.sys.platform in test_setup_qwen4 for macOS conftest (#577) | test | NA | their test infra (macOS `_SysView`); we have no such conftest |
| `24d8dc793` | opt-in Inkling 2 pictures on AMD on Linux (--vision) (#582) | vision/setup | AH/§2.2/§2.4 | build half confirmed-AH: we set `HIP_PLATFORM="amd"` unconditionally (`saguaro.py:3526`); vision half: our tower reader is built for the cards, "no AMD picture run measured yet" (`MODELS.md:43`) - their 7900 XTX numbers are the shape of the missing measurement |
| `4f87d8031` | stop allocating the block summary index on externally scored BasinKV layers (#591) | BasinKV | P-followup | 178.8 → 16.3 MiB idx at 262K, routed experts 5,668 → 5,811; NIAH 12/12, three-hop 10/10, accept 67.2% unchanged; feeds the queued basinkv port's wiring step (§5) |
| `d963e99dd` | fix WDDM --vram-pool DXGI double-counting in ensure_vram_for_kv (#584) | Windows/VRAM | NA/§2.3 | their `--vram-pool` subsystem (we have none); class note: unmapped handles freed without cuMemRelease are double-charged |
| `db6bd2cca` | SYCL: faster Inkling 2 Mini decode, same bits | SYCL | NA/I | no Intel Arc; I: verify-window experts read once an expert (`STRATA_IDS_GROUP`), dp4a via `__spirv_SDotKHR` - the grouping idea is backend-free |
| `37185eed1` | SYCL: Inkling 2 Mini with the DFlash2 drafter (Arc B390) | SYCL | NA | no Intel Arc; their NLL-vs-llama.cpp discipline (|t| <= 1.04) is the gate shape we already use |
| `3b0a7c0c7` | SYCL: faster decode attention over long contexts | SYCL | NA/I | no Intel Arc; +38-40% at 32K on Arc B390; I: read each key once for its whole head-group × MTP-window instead of once per head/row - compare our GLM `SAGUARO_GLM_ROWS_ATTN` shape (TC 8.0+-only, `docs/SETTINGS.md:128`) |
| `a1d82b8eb` | SYCL: Qwen3.6-35B-A3B on Intel GPUs (experimental) | SYCL | NA | no Intel Arc; qwen35moe path removed from us in 1.3.0 (1207 §4); I: the signal-settle rule (queued work + settle before exit, else the next start hits DEVICE_LOST) - our shutdown paths already settle (`qfn_engine.py` ENGINE_SHUTDOWN/FATAL_EXIT), noted only |
| `8d2447f7f` | land --stage-next without --stage-ring (#538) | staging | P9-update | 1207's P9, now **merged upstream** with its full P0/P1 review-fix list (drop_ring_next ordering before vmm_unmap, next_copy OOB bounds, up_ drain, ~Engine teardown order after bell_unwind, RAII join+catch, exception-safe pin realloc) - our queued `saguaro/q1-port-poly-stage-next` branch should take the fix list with the feature (§5) |
| `64f058a71` | land --basinkv-qsa QSA indexer selection (#557) | BasinKV | P3-update | 1207's P3 sub-item, merged; our queued port took `refs/poly/pr557` (the PR tip) so the ported snapshot includes it (basinkv REPORT §"fidelity") |
| `cec9a59e1` | --vram-pool-physical for display-less Windows dGPUs (#534) | Windows/VRAM | NA/§2.3 | their pool subsystem, Windows-only; default path byte-identical; class note for §2.3 |
| `834beb162` | --vram-pool on Windows HIP: grow KV from pool, counters together (#549) | Windows | NA | 1207 classified PR 549 NA (Windows HIP); merged; class note only |
| `012d84d31` | document the 0-byte upstream Strata core diff rule | docs | NA | their governance (keep Niko1221/Strata core byte-identical); no bearing on our tree |
| `f68a76266` | bench Qwen4 UD-Q4_K_XL RX 5700 XT 8 GB Windows HIP (#521) | bench | I | 1207's PR 521 evidence row, now merged |
| `249bea89b` | bench RTX 5060 Laptop 8 GB UD-IQ4_XS --cold-q2-lut (#576) | bench | I | §2.3 small-card evidence (capped 2 GiB resident window A/B) |
| `277fe5483` | setup: --kv nvfp4 (alias fp4) for Qwen4 on CUDA SM80+ (#577) | setup | NA | SM80+ gate - fleet is pre-Ampere; 1207's `25c777690` row same verdict |
| `3649b66fa` | bench Radeon 780M 32 GB UMA Qwen4 IQ4_XS 256K + PLE Direct (#593) | bench | I | UMA data point closest to a Mac in the repo |
| `0189f457b` | bench RX 7600 XT IQ2_S censorbench + QA (base vs abliterated) (#580) | bench | I | RDNA3 evidence; abliterated-vs-base QA comparison is new upstream content |
| `d867d11b9` | bench RTX 4080 Laptop 12 GB Q3/Q4_K_XL poly.10-12 + ISTA IQ3_XXS (#581) | bench | I | 12 GB card evidence incl. nvfp4 + embedded MTP ISTA |

### 4.2 Open PRs (24, opened >= 2026-12-07)

| PR | Branch / subject (short) | Area | Class | Note |
| --- | --- | --- | --- | --- |
| 607 | fix/poly-numa-gpu-affinity | host/NUMA | **P1** | §3 #1; +10.9%/+27.3% decode dual-socket, bit-exact parity; follow-up to #428 (= 1207's `1baa58433` cap) |
| 598 | fix/tool-markup-beside-call | serve | **P6** | §3 #6; Qwen4 `<function>`-without-`=` leak, 1-in-8 turns → 0-in-6; repro needs no model |
| 613 | feat/qwen4-qsa-host-kv | KV/memory | **P9**/I | §3 #9; bit-identical vs q8_0; we ship --kv-resident int8 + pinned RAM (`MODELS.md:439-441`) - borrow the QSA block-cache hot set + stage-above, do not port the cache |
| 586 | feat/qwen4-basinkv-gdn-opt | decode/BasinKV | **P8**/followup | §3 #8 (the GDN fusion); BasinKV halves feed the queued port's wiring |
| 585 | feat/basinkv-batch-pr | BasinKV | P-followup | --batch>0 multi-seq pools (copy_from/pad_zeros_to); 68.3 MiB/seq GPU + 726 MiB/seq pinned at 131K; our port is single-seq pr557 - wiring-step material |
| 587 | feat/poly-inkling2-batch-doorbell-vmm | ik2/VRAM | I | 8 GB Windows ik2: lazy prompt_map_ (652→88-172 MiB), reclaim headroom hysteresis, multi-row doorbell, whole-step graphs, bit-identical tile streaming; 50-turn session -22%, 2-way BGEN +34.7%; classes overlap our VMM/elastic work (`SAGUARO_ELASTIC_SLOTS*`, prompt loans) |
| 578 | feat/qwen4-batch-mtp | drafting/batch | AH | 1207 P8: we have --batch-mtp (`generate.cpp:893`, `:1240-1242`; PIPED `:6271,6275` per 1207's N5); sizing bug classes audited ABSENT by `saguaro/q1-port-poly-batchmtp-prefix` (REPORT `591e41cdad`); I: their `store_only` draft-KV fast path (keep_step skips query/QSA/attn work when storing accepted rows) - compare our mtp.cpp |
| 606 | fix/poly-slot-cache-info | serve/batch | AH/audit | slot_cache=1 + batch→solo handoff sanitize + bin_tok framing; ours: slot_cache=1 + `SAGUARO_SLOT_SOLO`/`_KEEP` (`serve/test_slot_solo.py`), `copy_from_slot` (`generate.cpp:12187`); **no bin_tok in our tree** (grep empty); their 3 latent bugs live in their copy_seq/from_slot - our sizing class audited absent (591e41cdad); I: their `likeliest` sum<=0/non-finite guard + the BCO draft_pos tail advance - audit our equivalents |
| 605 | fix/poly-fatal-gpu-recovery | serve/robustness | AH/I | #4350 parity: sticky-fault classify (`is_fatal_gpu_error_text`, "uncorrectable ecc" not bare "uncorrectable"; NON_GPU_ERR_PREFIXES reject host paths) → `ERR fatal GPU error:` + _Exit(3) → server 503 + restart + circuit breaker; ours: P124s protocol (`serve/qfn_engine.py:61-72`, `:706-733`: engine _Exit after the fatal ERR, pump waits ENGINE_FATAL_EXIT_S then kills, reload follows) + fixed-prefix FATAL list - I: their prefix-rejection guard against false positives on user paths |
| 611 | feat/poly-elastic-gpu-vision | vision/VRAM | AH | §2.3: encoder on demand + VRAM returned when idle; ours: VLEND/VRECLAIM lending (`serve/server.py:4496-4506`), `test_vision_elastic.py`, T4 configs' ELASTIC_SLOTS_GIVE=1 |
| 609 | feat/qwen4-cvec | serve/features | AH | cvec on their poly; ours: `engines/qfn/src/kernels/cuda/cvec.cu` + `experimental_speed_projection` per-request key (`serve/qfn_engine.py:1786-1790`, cvec=0\|1 in the cache key); I: their batch admission by cvec value (one device-wide flag serializes differing values) - our keying already separates them |
| 604 | feat/iq2xs-avx2-rows | CPU experts | AH | IQ2_XS multi-row AVX2 R=2..4, 1.63-2.47x single-core DRAM streaming, end-to-end +1.0-1.1%, 12/12 bit-exact; ours: type 17 in `gu_type`/`dot_type` NT=1..8 + wide + VNNI (`iq_avx2_rows.inl:633-646`, `:356-361`, `:425+`) - covered, incl. their -128-code edge class |
| 602 | fix/whi-1405-p4-bgen-ttrace | observability | I | TTRACE decode_window events for multi-slot BGEN/--batch-mtp (aggregate tokens/slots/drafts, 250 ms flush, prefill-interleave isolation, zero off-cost, /v1/trace); ours: `/metrics` + `serve/engine_stats.py` + read-beat lines (`test_read_beats.py`) - I: the batch-window event shape for slot/draft accounting |
| 614 | engine/vram-physical-579 | Windows/VRAM | NA/§2.3 | NVML free-VRAM sizing behind a function-pointer hook; Windows+NVIDIA only; +334-471 experts on a 4060 Laptop; the handle-re-make discovery (§2.3); reference for our first Windows sizing work |
| 594 | engine-read-ahead | Windows/load | NA/§2.4 | cold load 46→14 s (7900 XTX), 11.5→6.4 s (4070); two-thread 8 MiB ReadFile, per layer, no SEQUENTIAL_SCAN; same tokens; Linux/most untouched - reference shape for Windows cold loads |
| 603 | feat/whi-1411-win-mapped-cold-experts | Windows/pool | NA/§2.4 | zero-copy mmap + VirtualUnlock trimming; 2-way 21.6→37.4 tok/s/slot; ZwReadFile 29.7%→0; Windows-only pool path; classes (backoff-park, batched reads, trim-cold-first, re-read-available-after-reclaim) noted |
| 616 | bench/qwen4-rtx2060s | bench | I | §2.3: Turing 8 GB running the 1207 flag stack (BasinKV + draft-vocab + draft-head-q4): 75.2 tok/s, 7,321 MiB flat at 32K |
| 595 | bench-rtx3060-mtp-graft | bench | I | §3's cheap row: the grafted MTP layer is not measurably faster (+1.0% paired) - against grafting Unsloth's new MTP onto our pins |
| 570 | feat/qwen4-batch-mtp (NightRain233) | drafting/batch | 1207: P8+AH | classified 1207 §3.2; re-audited by `saguaro/q1-port-poly-batchmtp-prefix` (`591e41cdad`): sizing bug classes NOT PRESENT in our tree - nothing to port |
| 545 | feat/batch-shared-prefix | serve | 1207: P8+I | classified 1207; re-audited (591e41cdad): `_system_turn_end`/warm_start have NO landing site here (resolve_prefix deleted in `3b064de7d`); auto-prefix LRU remains the survey's I row, covered by pin=N + ConversationCache |
| 569 | feat/basinkv-batch (Metal+CUDA/HIP) | BasinKV | 1207: P3 | classified 1207; superseded in part by 585 (CUDA/HIP batch) + 500 (Metal); our port has no Metal path (PR 500 a follow-up, per the basinkv REPORT) |
| 564 | feat/qwen4-lora-setup | TUI/setup | 1207: NA | classified 1207 (we offer no LoRA; depends on 523) |
| 541 | feat/metal-flash256-mma-stage-shrink | Metal | 1207: I | classified 1207 §3.3 (Metal compare cluster - generation gap) |
| 536 | feat/qwen4-metal-fused-gdn-seqs | Metal | 1207: I | classified 1207 §3.3; note it is the Metal twin of 586's fused GDN - the Metal door for the same idea |

### 4.3 The parity-lesson list (from `becd21d0f` + `9c6d72f6f` + `b218be3bb`, for any P3/P4/P5 take)

Their red-team round fixed, in code shipped days earlier: (1) an early-commit race - the DF2 early
commit must `wait_early_commit` before the pending flush under FULL_GRAPH; (2) `__ldg`/`__restrict__`
loads under PDL reading stale data (the read-only cache is not coherent across a PDL overlap) -
fixed by dropping them from the PDL kernels; (3) GR_FUSED parity - `__expf` → `expf` and Q8_1
partials rounded through half (`__half2float(__float2half(dq))`) before store; (4) the WDDM tax
estimator's mirror-default coupling. For us: any kernel take from this window carries the same four
checks (PDL coherence, precise-vs-fast math, half-rounding at quantize stores, commit/wait ordering)
plus the two compiler-class checks (§2.2: scan-kernel parity under nvcc 13.x; barrier/alignment
review on any mbarrier/scan code).

## 5. Prior-intake cross-reference (not repeated here)

- **REPORT-up-poly-1207.md** (branch `saguaro/q1-up-poly-1207`, recovered to
  `scratch/REPORT-up-poly-1207.md`): its top-10 all have **queued** port branches on this repo
  (verified: `git merge-base --is-ancestor` fails for each against HEAD, all ten exist as local
  branches): `port-poly-qwen4-fusion` (P1), `port-poly-indexer-tiled` (P2), `port-poly-basinkv`
  (P3), `port-poly-hip-gdn-mma` (P4), `port-poly-hip-gdn-scan` (P5), `port-poly-draft-head` (P6),
  `port-poly-defect-audit` (P7), `port-poly-batchmtp-prefix` (P8), `port-poly-stage-next` (P9),
  `port-poly-looped-sidecar` (P10). This window's updates to those items:
  - **P3 (BasinKV)**: the port landed the pr557 snapshot standalone and inert
    (`engines/qfn/src/basinkv/` on the branch, review `aca74fd8c1` MERGE-WITH-NITS); upstream moved
    on with `4f87d8031` (summary-index skip, 162 MiB at 262K) + PRs 585/586/569/500 - the wiring
    step should decide between folding these in and re-porting from a newer tip (open question Q4).
    1207's Q2 (BasinKV appetite) is answered by the port's existence.
  - **P8 (batch-mtp / shared-prefix)**: `port-poly-batchmtp-prefix` (REPORT `591e41cdad`) already
    audited PRs 570+545 to a NO-CODE-CHANGED verdict (sizing classes absent; `_system_turn_end`
    no landing site). PR 578/606 add nothing new for us (§4.2 rows).
  - **P9 (stage-next)**: upstream merged #538 (`8d2447f7f`) with its full P0/P1 review-fix list -
    the queued port branch should take the fixes with the feature (drop_ring_next ordering, OOB
    bounds, teardown order, exception safety).
  - 1207's open questions Q1 (X13 merge status), Q3 (looped reference license), Q4 (HF pin), Q5
    (df2_head_q4 A/B - now coupled to §3 P4's fused top-K), Q6 (NUMA thread cap - now coupled to
    §3 #1) are untouched or carried by this window; Q3/Q4 saw no upstream movement.
- **The 1.3.6 port batch** (queued on `saguaro/q1-int-136`, incl. the basinkv merge `f8de1bb425`
  and the NOTICE credit `f7377e596`): none of it is an ancestor of HEAD - this report cites branch
  state where it does, as 1207 did.
- **`ROADMAP-polystrata.md` / X13** (1207 §4): unchanged by this window; the SM80+ NA rows here
  stand under the same "revisit if the fleet gains Ampere+" note.

## 6. Tests run / GPU tests

**None run; none owed.** This is a report-only intake task: the plan names no test module, and the
run constraints forbid builds, GPU use, CUDA/HIP test binaries, the engine, and `nvidia-smi`. What
did run: the clone + `git log`/`git show` reads of the cited upstream commits, the `gh pr
list`/`gh pr view` reads of the 24 PRs (18 bodies), the file:line reads/greps of this tree behind
every ALREADY-HAVE claim, and `git merge-base --is-ancestor` checks for the branch statuses.

When any §3 item is implemented, the manager-side card verification it would owe (listed now so
nothing is forgotten):

- **P1 (NUMA bind)**: on a multi-socket host (if the fleet has one - Q1): the `Cpus_allowed_list` /
  `numa_maps` inspection matrix (their 21 scenarios are the plan), greedy token parity vs
  `--any-node`, decode-latency A/B; the decision helpers are CPU-testable anywhere.
- **P2 (Turing int8 prompt)**: T4 sm_75 - top-1 agreement vs the FP16 path re-measured on our packs
  (their 97.2% is their data), KL gate, prompt tok/s A/B; P40 sm_61 N/A (no int8 TC there - the
  kernel is Turing+); gfx1201 N/A for this item (their AMD default-on is their RDNA3/4 path).
- **P3 (GR_FAST)**: bit-parity vs the current `fused_gr` on T4 (sm_75), P40 (sm_61), RX 9070 XT
  (gfx1201) + decode tok/s; the four-check list (§4.3).
- **P4 (DF2 early commit + fused top-K)**: verify-window parity (drafted tokens identical) + decode
  tok/s on 9070 XT and T4; early-commit race stress (their `becd21d0f` fix is the reference);
  graded together with 1207's Q5 (`df2_head_q4` A/B).
- **P5 (MOE_FUSED)**: per-format 0-ULP parity vs `s2_expert_grouped`/`iq_kernels` on every card
  class; the wave32 HIP compile on gfx1201 is the first gate; decode tok/s after.
- **P6 (markup drop)**: frontend unit tests (their two-push repro, no model) + a Qwen4 tool-call
  A/B through the server on any host class.
- **P7 (Windows guards)**: the manager's Windows VM - setup writes the floor on a discrete card,
  guard on/off A/B, the RAM-keep line announced once; faked card/RAM reads for the unit half.
- **P8 (fused GDN multi-seq)**: batch parity (their `--check-batch` shape) + decode tok/s on
  9070 XT and T4; the s_dim==128 guard means Qwen4 only.
- **P9 (host-KV ideas)**: only if the resident-window work picks them up - KL/NIAH vs the current
  `--kv-resident` at 128K/256K/505K on the 9070 XT + decode A/B.
- **P10 (reclamation cluster)**: cuBLAS workspace cap - VRAM measured at start on an 8-16 GB card +
  startup time; stack trim - only ever before graph capture (the §3 P10 rule), then a launch-parity
  re-run.

## 7. Open questions

1. **Multi-socket exposure.** Are any served hosts (the 4x T4 box, the P40 host, the 9070 XT host)
   multi-socket? PR 607's value scales with it; 1207's Q6 (thread cap) is the same exposure.
2. **First Windows card run.** When does it happen? It gates §2.4 and §3 P7 (and PRs 614/594/603's
   relevance). Until then the Windows items stay reference material.
3. **T4-served Qwen4 quants.** The setup default is UD-Q4_K_XL; `097a4628a`'s `gemm_iq_i8_turing`
   coverage of Q4_K (vs the IQ codebook formats) is not stated in the commit - check their
   `i8_mma.cuh`/`iq_kernels` before any P2 port, and confirm which quants the T4 hosts actually run.
4. **BasinKV follow-ups.** Fold `4f87d8031` + PRs 585/586/569/500 into the queued port's wiring
   step, or re-port the pool from a newer upstream tip? (The port is byte-faithful to pr557; the
   follow-ups are newer.)
5. **X13 merge status** (1207 Q1, carried): its q36 target was removed in 1.3.0; do the staged-tiles/
   stream-stage ports re-base onto Qwen4 or are they moot?
6. **Parity contract for P3/P5.** Their 0-ULP claims are against their stock kernels; our fused GR /
   grouped expert summation is G-C-judged (`fused_gr.hpp:14-16`, `s2_expert_grouped.cu:12-16`). What
   gate shape do we want for a "bit-identical" claim that crosses engines - KL only, or KL + token
   identity + a float64 reference?
7. **df2_head_q4 A/B** (1207 Q5, carried, now coupled): §3 P4's fused top-K touches the same head -
   grade the two together on the 9070 XT.
8. **The promotion pattern.** 1207-style opt-in switches became hardware-gated defaults upstream
   (`94c421f4c`) with =0 rollback. Do we want the same ladder discipline for our SAGUARO_* switches
   (promote only measured ones, gate by hardware, keep an explicit off)? A manager/process call,
   not a code one.

## 8. Bottom line

The window is one big Phase-2 push by upstream, and most of it is built for cards we do not run
(SM80+/Blackwell TC kernels, Windows-WDDM pools) - the classified table is accordingly heavy on NA,
with the reasons pinned per row. The genuinely portable value is **narrower but concrete**: the NUMA
GPU-node bind (PR 607, measured, exact, and the direct answer to 1207's Q6), the Turing int8 prompt
unlock (`097a4628a`, the only item that lands on our T4 fleet's prefill), the fence-free GR/MoE
combine (`1103eadce`, 0-ULP-claimed on our hottest non-MoE path), the DFlash2 early-commit + fused
top-K (`3e96449f7`), the wave32-HIP fused MoE grouped kernels (`4b6b7aa0b`), the serve-layer Qwen4
markup fix (PR 598, small and testable), and the Windows memory guards (`30a998176`, PR 614) that
match three of our four 1.3.5 bug classes and will matter at the first Windows card run. BasinKV
kept moving upstream (`4f87d8031`, PRs 585/586) while our port waits queued - the wiring step should
decide whether to fold the follow-ups in. Nothing in the window is license-blocked (all MIT, the
NOTICE credit pattern already exists on the queued 1.3.6 branches); the four-check parity list
(§4.3) is the price of admission for any kernel take.