# REPORT-port-hip-int8-prefill — the HIP int8 prefill port: register-direct int8 WMMA for the routed experts and the trunk on gfx11 / gfx12 (our RX 9070 XT = gfx1201)

Ken 12-07/08: plan `PLAN-port-hip-int8-prefill.md` — port REPORT-up-strata-1207.md's top-10 item 1 (Strata
`9fd631cf9` + the related commits it lists) onto our tree. DONE, behind two default-OFF switches, built and
source-checked on this host (no GPU here, no ROCm here); the card A/Bs and the first real HIP build are the
manager's (`scratch/port-hip-int8-prefill/run.sh`, §6). No GPU was run; nothing outside the worktree was read,
listed or written (the one allowed exception: `/opt/llm/saguaro/.venv/bin/python` ran the build's tools).

## 0. Source, license, base

- **Upstream**: Niko1221/Strata (MIT; `NOTICE.md:3-7` already credits "Strata (Niko1221 and the Strata
  contributors)", and `engines/qfn/LICENSE` is that MIT license — the report's license check holds, no new
  license work). The five cited commits were read from this worktree's object store (the survey's fetch left them
  here; the upstream clone outside the worktree was not read): `9fd631cf9` (register-direct int8 WMMA for the
  routed experts), `f2fb0fef8` (the same for the dense trunk projections + `k_split_act_i8` + `dir_decode` +
  `k_sum_z`), `b5d5ea929` (the family ON by default on gfx11/gfx12 + kill switches), `2ffda6d9b` (settings
  register entries), `46fb5a663` (single-stage weight staging, CUDA, bit-identical — "rides with it").
- **Base**: `saguaro/dev` @ `ec20e9978`. The structural fact from the survey holds: Strata's q4lite is a
  different codebase from our `engines/qfn`, so every port below is a re-implementation onto QFN's own staging
  (the survey's estimate: ~40-60 h for the family; what this run delivers is the two kernels + their host paths,
  §1, with the rest of the family classified in §2).
- The report's numbers for the family (R9700 gfx1201: experts x2.03/x2.05, trunk 2202 -> 2542 / 2194 -> 2562
  engine tok/s, golden top-1 0.97587 / KL 0.014301 4/4, new-vs-old mean KL 0.0034, iu8 16x16x16 = 2.05x the f16
  WMMA rate) are **theirs, on their engine** — none measured here; §6 is how our cards get our numbers.

## 1. What changed (two commits, one per kernel)

### Step 1 — the routed experts' register-direct kernel (commit `525ee6b7a`; the port of `9fd631cf9`)

`engines/qfn/src/prefill/moe_fused_iq.cu` (+275/-2), `tools/test_repeatable_switches.py` (+1):

- **`native_w11_direct_kernel<WT, GU>`** (:1079, inside the file's existing `#if defined(__HIPCC__)` Aurora
  block, gfx11/gfx12 only — the same arch lists as `STRATA_NAT_W11`/`STRATA_NAT_W12`, the same
  `__builtin_amdgcn_wmma_i32_16x16x16_iu8*` wrappers, the same trapping-stub `#else`): the same arithmetic as
  `native_w11_kernel` — the same `load_unit`/`convert` decode of the GGUF sub-block, the same A/B fragments
  (gfx12: A0 = the lane's k 32h+8hi..+7, A1 = +16; gfx11: the lane's 16 k per step), the same int32 WMMA sums
  (exact) and the same fp32 epilogue order (s, h, mt, nt) — but the A fragments are decoded straight from the
  blob into registers: **no weight tile in LDS** (the 20 KB `wtbuf`/`ws` go away), **no barrier in the stage
  loop** (one per work item for `srow`, one for the H tile). The accumulator row's group scale is computed by
  the lane that holds that row as its A row and moved with a shuffle (source lane `NW_DROW(i, hi)`) — upstream
  `k_i8_dirx`'s trick, verbatim in shape. `w1` (the per-16 scale of the K16 formats, the minimum of the has-min
  formats) shuffles only when read (`if constexpr (K16 || has_min(WT))`).
- **The staging difference, stated plainly**: upstream's slab format decodes one 8-weight chunk per fragment
  (`unpack8`), so their register-direct kernel had zero decode redundancy. Ours decodes the 32-value GGUF
  sub-block, so a sub-block is decoded by up to four lanes (the hi pair of its row, the two wn waves) — four
  times the LDS tile's decode ALU, against no LDS round trip and no per-stage barriers. Whether the trade pays
  on our cards is the manager's A/B (§6 phase 3); the kill switch is the fallback.
- **Bit-identity**: by construction (same integer sums, same fma order). The gate is the repo's exact test —
  `hip_prefill_fused_iq`'s "fused output bits hash" run twice (DIR 0 vs 1) — which needs a card, so **the
  default stays 0** per the plan's rule ("ON only if bit-identical, proven by the repo's exact tests"): §6
  phase 2 is that proof, and flipping the default is then a one-line change (`dir_kernel_on`, :1597).
- **Switch**: `SAGUARO_PF_FUSED_DIR=1` (on top of `SAGUARO_PF_FUSED=1`; `=0`/unset = today's LDS tile). Read
  **per call** (`getenv` in `dir_kernel_on`, :1597 — the parity test flips it between launches, as
  `SAGUARO_GDN_CHUNK` does in `gdn_chunk.cu:597-600`). `dev_info` probes the kernel into `DevInfo::dir_ok`
  (:1448, :1550: `hipFuncGetAttributes` — at least the H tile's LDS; the trap stub of a build without this
  arch's code declares none, the same test as `native_w11_kernel` above it); `experts_native`'s
  `STRATA_NW_GU`/`STRATA_NW_D` launch it in place of the LDS tile and its occupancy variants when the switch
  and the probe both say so (:1748). The CUDA build never sees the kernel; its only additions are the `dir_ok`
  field and `dir_kernel_on()` — the same defined-but-HIP-only shape as `kq_on()` beside it.
- `tools/test_repeatable_switches.py`: `SAGUARO_PF_FUSED_DIR` classified **NEUTRAL** (:410 — bit-identical
  kernel selection; `--repeatable` does not touch it, as the other `SAGUARO_PF_*` opt-ins).

### Step 2 — the trunk's register-direct int8 WMMA GEMM (commit `71dd6c82e`; the port of `f2fb0fef8`)

New `engines/qfn/src/prefill/i8_dir.cu` + `engines/qfn/include/strata/prefill/i8_dir.hpp`, hook in
`engines/qfn/src/prefill/gemm.cu` (+10), CMake (+3/-1), switch classification (+1):

- **`k_i8_dir<NQ, MIN>`** (i8_dir.cu:251): one wave = 32 weight rows x NQ*16 tokens, **no LDS and no barrier**
  (upstream `k_i8_dir`'s shape); the A fragments come straight from a planar int8 copy of the weights, the B
  fragments straight from the int8 activation slices. Split-K over the 256-value units when the grid is small
  (upstream's z loop, :464), `k_sum_z` reduces the partials (upstream's, verbatim arithmetic, :377).
- **`k_split_act_i8<SUMS>`** (:133): upstream's activation split — per 64-group, `u = x*127/amax`,
  `q1 = rint(u)`, `q2 = rint((u-q1)*254)`, `x ~ sc*(254 q1 + q2)`, `sc = amax/(127*254)` — with two changes:
  X is read **FP16** exactly (Gemm::native's activation, fp16 -> fp32 loses nothing) instead of FP32, and for
  the has-min weight types it also writes the **sum of the activation codes per 32**
  (`sum_a = sc*(254 sum q1 + sum q2)`, 16-lane-half reductions, :155-165) — the minimum correction `c * sum_a`
  needs it, the same role the expert path's `bsum` spare bytes play.
- **`k_i8_decq<T>`** (:176): the planar int8 copy of one GGUF tensor, decoded per call (upstream's
  `dir_decode`): Q8_0's bytes as they are (`g = d`, `c = 0`), Q4_K/Q5_K's 4/5-bit codes with the affine minimum
  (`g = d*sc`, `c = -(dmin*mn)`), Q5_1 likewise (`g = d`, `c = m`) — **the tree's own verified int8 decode,
  `moe_fused_iq.cu`'s `load_unit`/`convert` transcribed** (:298-470 there), with the block sizes static_asserted
  against ggml-common.h (:76). `Q6_K` and every other type **decline** (§2).
- **The k-permutation change, and why**: upstream walks a 64-group's k as `k = 32h + 8j + i` — one WMMA step's
  16 k straddle two halves of the group, because its slab group scale is per 64. The GGUF formats scale **per
  32**, so every WMMA step here contracts 16 k inside ONE 32-value sub-block (step (s, m) of group g =
  k 64g+32s+16m..+15, :246-248). The integer sums are the same products regrouped — exact in int32 either way
  (`|cg| <= 32*128*32385 < 2^31`, the x254 intermediate included, :17) — and the fp32 epilogue is one add
  per (group, sub-block): `tot += (g*sc)*cg`, plus `c*sum_a` for the has-min types, in a fixed order (g, s, j,
  t, i). The per-accumulator-row scale gather is the decode's `(g, c)` float2 per 32, through `i8_row_of`
  (:119 — the tree's `NW_DROW`; upstream's `dk::wmma_row_of`, verified equal at `ling32_dev.cuh:297` of
  `f2fb0fef8`).
- **Host** (`gemm`, :440): the type/shape gates (Q8_0/Q4_K/Q5_K/Q5_1; K a multiple of 64, Q4_K/Q5_K of 256;
  T, N >= 1), the per-stream workspaces (q4lite's `DenseWsH` pattern; the lock spans the grows **and** the
  launches — a concurrent grow on the same stream must not free a buffer mid-use), the decode -> quantize ->
  product -> reduce launch order, and a refusal everywhere returning false (the caller's own path runs; beta 0
  rewrites Y). `available()` (:421) gates on the gfx11/gfx12 arch lists (wmma_gemm.cu's per-device cache
  shape); the kernel bodies carry the trapping-stub `#else`. One log line on first use, as `native_mmq`'s.
- **Hook** (`gemm.cu:1602-1610`): top of `Gemm::native`, gated like `native_mmq`'s
  (`SAGUARO_PREFILL_MMQ && __HIPCC__`), `beta == 0` and unpadded X only; when on it takes the call **before**
  the FP16 WMMA/BLAS products and before dense MMQ. The CUDA builds never compile the file (the HIP branch's
  `strata_mmq` list, CMakeLists.txt:2360 + the compat-includes line :2381) and `i8_dir.hpp`'s stubs cover
  every other build.
- **Switch**: `SAGUARO_PF_I8=1`, **default 0** — a new numerics arm against the FP16 dequantize + BLAS/WMMA
  product (int8 activations ~15 bits of the group maximum, int8 weights exact for the decoded formats), so the
  plan's rule puts it default-OFF and the golden/KL gate (§6 phase 4) is what would let the manager turn it on.
  `tools/test_repeatable_switches.py`: **NEUTRAL** (:417 — `--repeatable` does not touch it, as the other
  `SAGUARO_PF_*` opt-ins; the module itself was not run — the plan names no test modules, §5).

## 2. What the cited family does here, and what was not ported

- **`b5d5ea929` (ON by default on gfx11/gfx12 + kill switches)**: NOT ported as a default change — the plan's
  switch rule governs: the trunk kernel changes numerics (default OFF, §1 step 2), the expert kernel is
  bit-identical but its proof is a card run this host cannot do (default OFF until §6 phase 2 passes). The kill
  switches are the same shape upstream landed: `SAGUARO_PF_FUSED_DIR=0` (expert kernel -> LDS tile; upstream
  `STRATA_Q4_PF_I8_DIRX=0`), `SAGUARO_PF_I8=0` (trunk -> the FP16 path; upstream `STRATA_Q4_PF_I8_TRUNK=0` /
  `STRATA_Q4_PF_I8=0`). The family's expert side already has our own on-by-default formats on gfx12
  (`native_supported`, IQ3_S/IQ3_XXS/Q2_0-gu, 148-amd) — untouched here: the DIR switch only chooses which
  kernel computes the same int8 path.
- **`b5d5ea929`'s "WMMA GDN scan ON by default"**: **no counterpart** — our HIP GDN is not chunked
  (`gdn_chunk_recurrence` is "not built for HIP", `gdn_chunk.cu:590`; the chunked/WMMA path is CUDA sm_70+
  only, `gdn_chunk_sm75.cuh`). A chunked or WMMA GDN for HIP would be a new port, not a toggle; recorded as a
  follow-up (§7).
- **`2ffda6d9b` (settings register entries)**: adapted to our tree's gate — `tools/test_repeatable_switches.py`
  is the register here (every `SAGUARO_*` read by engines/qfn/src must be classified); both switches are in
  (§1). There is no `settings-register.json`/`docs/SETTINGS.md` obligation for engine-internal prefill switches
  (`test_settings_doc.py` covers serve/saguaro.py reads only; `SAGUARO_PF_FUSED` and friends are not in
  SETTINGS.md either).
- **`46fb5a663` (single-stage weight staging, CUDA, bit-identical, x1.14 on the 5090)**: NOT ported — it
  reworks q4lite's `tc8` tile, whose cp.async-staged weight superblocks our tree does not have. The idea could
  apply to the Aurora kernel's `wt[2]` double buffer (and the HIP direct kernel has no staging at all), but that
  is a separate CUDA experiment needing its own bit-identity proof, and the plan's title is the HIP int8 prefill;
  recorded as a follow-up (§7).
- **`f2fb0fef8`'s `Q4I8_SKIP` timing switches** on the HIP tile body: not ported — development-only
  (results wrong by design) for a tile body we do not have.
- **Q6_K trunk coverage**: declined in v1 (§1 step 2) — its int8 form is not one of the tree's decoded formats,
  and inventing one would be a new quantization with no card to verify it on this host. Dense MMQ
  (`SAGUARO_DENSE_MMQ`) keeps covering Q6_K today; recorded as a follow-up (§7).

## 3. Files

- Step 1 (`525ee6b7a`): `engines/qfn/src/prefill/moe_fused_iq.cu`, `tools/test_repeatable_switches.py`.
- Step 2 (`71dd6c82e`): `engines/qfn/src/prefill/i8_dir.cu` (new),
  `engines/qfn/include/strata/prefill/i8_dir.hpp` (new), `engines/qfn/src/prefill/gemm.cu`,
  `engines/qfn/CMakeLists.txt`, `tools/test_repeatable_switches.py`.
- Step 3: no file changes (build + checkers only). Step 4: `scratch/port-hip-int8-prefill/run.sh` (scratch is
  gitignored — the manager's copy lives in this worktree's scratch/, as the plan names it). Step 5: this report
  (force-added past the shared `info/exclude` that names `REPORT-*.md`, the house way); the PLAN stays
  uncommitted per the plan's rule.
- `serve/qfn_engine.py` untouched (generated-file rule not engaged). No CHANGELOG/DIVERGENCE line: the house
  convention puts those at merge time (bl37b/bl5 precedent: "the switch's home in docs/DIVERGENCE.md if the
  manager wants it (the plan does not ask)"), and the plan does not ask.

## 4. Switches and defaults (the plan's rule, applied)

| switch | what it selects | default | why |
| --- | --- | --- | --- |
| `SAGUARO_PF_FUSED_DIR` | the experts' register-direct kernel vs the LDS tile (`native_w11_direct_kernel` vs `native_w11_kernel`) | **0** | bit-identical by construction, but "ON only if bit-identical, **proven by the repo's exact tests**" — the proof is a card run (§6 phase 2); until it passes the default stays 0 |
| `SAGUARO_PF_I8` | the trunk's int8 WMMA GEMM vs the FP16 dequantize + BLAS/WMMA product | **0** | changes numerics (a new int8 arm) → default OFF; §6 phase 4's KL is its gate |

Both are read only on the HIP builds' paths; with them off, every code path is today's (step 1's additions are
inside the existing HIP guards + one unused-field/unused-function pair in shared code; step 2's hook is
compile-excluded and its runtime gate is the switch).

## 5. Tests run, and their results

The plan names no test modules, so none were run (the run rule: only plan-named ones, one at a time). What ran:

- **CUDA build** (the gate's "build all engines" half, into a NEW dir under `nice -n 19`):
  `tools/build.py scratch/build-port-hip-int8-cuda --backend cuda` via
  `/opt/llm/saguaro/.venv/bin/python` → **rc 0**, engine 14:14 min, `saguaro-qfn` 108,634,008 B (sm_75; the
  log's compilers' output: `build-engine.log`, gitignored). The touched files compile clean on the CUDA side:
  the only new diagnostic is one `#177-D` "declared but never referenced" for `dir_kernel_on`
  (`moe_fused_iq.cu:1597`) — the same pre-existing class as `has_min`/`kq_on`/`f16_gu`/`f16_d` in the same
  file (HIP-only helpers defined in shared code; the CUDA build excludes their call sites), disclosed here
  rather than suppressed, since the siblings are not suppressed either.
- **`tools/check_hip_compat.py`** → rc 0 ("every CUDA name and header the HIP build compiles has a mapping, no
  inline PTX, and no void* arithmetic"; its `<string>:1` SyntaxWarning is the checker's own, pre-existing).
- **`tools/check_pre75.py`** → rc 0 over 182 Pascal-tier sources (engines/qfn included).
- **`scratch/port-hip-int8-prefill/run.sh`** → `bash -n` clean (not run here — it is the card batch, §6).
- **No HIP compile was possible on this host** (no ROCm: no `hipcc`, no `/opt/rocm` — the same blockage the
  int-135b integration recorded): the ported kernels' first real compile is §6 phase 1. What stands in for it
  here: the kernels mirror compiled patterns in the same tree line for line (the Aurora kernel's fragments and
  epilogues, `wmma_gemm.cu`'s device gate, `moe_mmq.cu`'s `dim3`/launch shapes, every runtime name already
  used by engines/qfn's HIP-compiled sources), brace-balance-checked, and `check_hip_compat`/`check_pre75`
  pass. The CUDA build proves the CUDA side is untouched.

## 6. The manager's card batch — `scratch/port-hip-int8-prefill/run.sh <server-config.json> [build-dir]`

On the AMD box (RX 9070 XT / gfx1201; `HIP_ARCHS=gfx1100;gfx1201` for both), on a free card, inside this
worktree. Phases (the script prints what to look at; logs land under `scratch/port-hip-int8-prefill/`):

1. **build** — `TESTS=1 tools/qfn/build_hip.sh` into a NEW dir: the first real HIP build of `i8_dir.cu` and
   the new kernels (every test target, so a HIP compile break shows here).
2. **exact-dir** — `hip_prefill_fused_iq` run twice, `SAGUARO_PF_FUSED_DIR=0` vs `=1`, over the default pairs
   **and** `--only=Q4_K`/`--only=Q5_K` (the has-min scale-shuffle path): the "fused output bits hash" lines
   must match one for one. **This is the bit-identity proof**; when it passes, flipping `SAGUARO_PF_FUSED_DIR`'s
   default (`dir_kernel_on`, `moe_fused_iq.cu:1597`) is a one-line change. Upstream's equivalent claim: their
   register-direct expert kernel was "bit-identical to the LDS tile build (KL 0, 0 flips)".
3. **speed-dir** — engine prompt read tok/s, `SAGUARO_PF_FUSED=1` with DIR 0 vs 1 (`speed.py`, depths
   4096/16384 by default, `DEPTHS=` overrides): our number for the experts' trade (§1 step 1's redundancy
   note is what this measures). Upstream's class: x2.03/x2.05 (theirs).
4. **exact-i8** — `kl.py` base (`SAGUARO_PF_I8=0`) vs `=1`, teacher-forced, per `kl.py`'s RULE (kl 0.01,
   top1 0.98, top1_conf 0.995, ...): the trunk arm's golden gate. Upstream's family golden: top-1 0.97587 /
   KL 0.014301, 4/4; new-vs-old mean KL 0.0034 (theirs).
5. **speed-i8** — engine prompt read tok/s, PF_I8 0 vs 1. Upstream's class: 4K 2202 -> 2542, 16K 2194 -> 2562
   engine tok/s with the experts also on (theirs).
6. **ctest** (optional, `CT=1`) — the whole HIP parity suite on the card (`hip_prefill_fused_iq`,
   `hip_prefill_mmq_parity`, ...; SKIP 77 off gfx11/gfx12).

Also owed on any box (CPU, cheap, not run here — the plan names no test modules):
`python -m unittest tools.test_repeatable_switches` (both new switches are in the NEUTRAL lists; the module
verifies the classification against the tree's reads).

The exactness verdicts are the manager's: phase 2's hashes identical = the expert kernel ships (default flip
optional); phase 4's RULE pass = the trunk arm is acceptable as an opt-in (it stays opt-in either way unless
the manager decides otherwise — it is a numerics arm, and the house rule for those is opt-in, docs/UPSTREAM.md
§5: "Exact gains taken, inexact ones opt-in").

## 7. Open questions

1. **Does the experts' 4x decode redundancy pay?** Upstream's fragment-aligned slab made their register-direct
   kernel redundancy-free; ours decodes the 32-value GGUF sub-block (up to 4 lanes per sub-block). Phase 3's
   A/B decides; `SAGUARO_PF_FUSED_DIR=0` is the fallback. A shuffle-share variant (one lane of each hi pair
   decodes, the other shuffles) is the obvious next experiment if it loses.
2. **Q6_K (and the other declining trunk types)**: a new int8 representation + card verification would extend
   `i8_dir`'s coverage; until then dense MMQ keeps them.
3. **The trunk's per-call weight decode**: upstream had packed s8 copies for its trunk matrices; ours decodes
   the GGUF tensor per call into the per-stream workspace (the workspace is reused, the decode is not). If
   phase 5 shows the decode dominating, a packed-copy cache keyed by the tensor pointer is the follow-up.
4. **Register pressure / occupancy of both new kernels**: no `waves_per_eu` variants were added (upstream's
   register-direct kernels had none either); the manager's build log (clang's resource usage) and phase 3 will
   say whether a cap variant is worth it.
5. **The GDN WMMA scan for HIP** (`b5d5ea929`'s other half): no counterpart in our tree (§2) — a chunked or
   WMMA GDN for HIP is a new port, not part of this one.
6. **`46fb5a663`'s single-stage staging idea** for the Aurora kernel's `wt[2]` double buffer (CUDA side):
   recorded, not done (§2).
7. **gfx1100**: upstream compiled their gfx11 branch but never ran it ("not yet run"); ours carries the same
   caveat — `HIP_ARCHS=gfx1100;gfx1201` builds both, and phases 2-5 on a 7900 XT would be the first gfx11 run.
8. **The two switch defaults**: both stay 0 until §6's proofs land; whoever flips them should say so in the
   CHANGELOG at merge (the house place for user-visible defaults).

## 8. Run-rule compliance

No GPU runs (no CUDA/HIP test binaries, no engine, no nvidia-smi load — the cards serve other work; there is
also no GPU and no ROCm on this host). Nothing outside the worktree read, listed or written (relative paths
only; the build's Python is `/opt/llm/saguaro/.venv/bin/python`, the allowed exception; the build fetched
llama.cpp into the gitignored `third_party/llama.cpp` inside the worktree, as the setup's own getter does).
Temp files and logs under `scratch/` (gitignored). Named-path commits (`525ee6b7a`, `71dd6c82e`), no
Co-Authored-By / Claude-Session / Assisted-by lines. This report force-added past the shared `info/exclude`
that names `REPORT-*.md` (the house way); the PLAN left uncommitted. No sub-agents; one request at a time.