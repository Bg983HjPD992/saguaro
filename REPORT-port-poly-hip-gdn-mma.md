# REPORT-port-poly-hip-gdn-mma — HIP chunked GDN MMA prefill for RDNA3/RDNA4 (up-poly-1207 item 4, PR 519)

Task: `PLAN-port-poly-hip-gdn-mma.md`. Base: `saguaro/dev` @ `ec20e9978` (VERSION 1.3.5-dev; the plan
targets 1.3.6). Date: 2026-12-08. Role: coder. Branch: `saguaro/q1-port-poly-hip-gdn-mma`.

## 0. Applicability — answered first (the plan's evaluate/conditional rule)

The report marks item 4 as a port candidate with one conditional fact to verify: "GDN is 30 of 40 Qwen4
layers; on RDNA4 the GDN prompt path currently falls back." **It applies; the fact verifies in this
tree**, so the port proceeded:

- The RDNA3 half is already ours: `SAGUARO_GDN_CHUNKED=1` runs the prompt's gated DeltaNet recurrence in
  16-token chunks on the gfx11 matrix cores (`gdn_wmma_prep_kernel` / `gdn_wmma_scan_kernel` in
  `engines/qfn/src/prefill/kernels.cu`, the port of upstream `1b1bd4b4a` — "prefill: STRATA_GDN_CHUNKED=1
  on gfx11", an ancestor of this tree).
- RDNA4 falls back, exactly as the report says: `gdn_rec_wmma()`'s runtime gate took
  `gfx_arch_is_gfx11_wmma` only ("false (nothing launched) on another part", kernels.cu:1954 pre-port),
  and the WMMA device pass compiles under `#if defined(__gfx1100__) || ... || defined(__gfx1151__)` (the
  section's helpers carry "gfx12 device passes never run these kernels"). On the RX 9070 XT (gfx1201) the
  switch-on call therefore fell through to the FP32 quad/cols kernels.
- The upstream RDNA4 implementation is in this repo's object store: `b5d5ea929`
  ("q4lite HIP: the int8 prefill kernels and the WMMA GDN scan are ON by default on gfx11 / gfx12",
  Niko1221, 2026-12-05) carries `engine/src/prefill/gdn_wmma12.inc` — the gfx12 chunked-GDN WMMA kernels,
  written to be included by `kernels.cu` right after the gfx11 ones (the same file family this tree's
  `engines/qfn/src/prefill/kernels.cu` descends from). The up-strata-1207 survey classified this commit's
  family as its top-10 #1 PORT; the sibling port-hip-int8-prefill task took the int8 half and left the GDN
  WMMA scan unported (that report's words: "its GDN WMMA scan has no counterpart (our HIP GDN is not
  chunked)"); this task ports exactly that scan's gfx12 half — the gfx11 half is the tree's own
  `SAGUARO_GDN_CHUNKED` path).
- **PR 519's own diff is not obtainable inside this worktree** (no network under the run rules; the
  PolyStrata clone the report cites lives outside it). The plan's fallback — re-implement from the
  description — is what happened, grounded in the store's byte-identical Strata code rather than invented:
  the description ("chunked GDN MMA prefill for gfx11/gfx12", opt-in, numerics-changing) matches the
  `gdn_wmma12.inc` + `gdn_rec_wmma` extension ported here. The up-poly report's note that PR 519's
  `gdn_mma.cu` HIP body is "from llama.cpp PR #29353" could not be checked against the PR itself; the
  store's `gdn_wmma12.inc` carries no such header, and it is the implementation that compiles against our
  `kernels.cu` unchanged (open question 1).

## 1. What changed

Two commits on the task branch (named paths, no attribution lines):

**Step 1 — `8393bccb1`** (the port):

- `engines/qfn/src/prefill/gdn_wmma12.inc` (NEW, 324 lines) — byte-identical to
  `b5d5ea929:engine/src/prefill/gdn_wmma12.inc` (verified `git show | diff`, md5
  `301b5a79418952859d8bd9b07dee08d2`). The gfx12 (RDNA4) chunked-GDN WMMA kernels: `gdn_w12_prep_kernel`
  (T and P of every 16-token chunk), `gdn_w12_scan_kernel<LB, H16>` (the chunk walk with the state in the
  waves' accumulators, the output norm and the z gate fused), plus the FP16-conv variant's pieces
  (`gdn_conv_l2_h16_kernel`, `gw12_load16`, `gw12_touch16`, the `H16` path) that the non-fused entry does
  not launch. The gfx12 fragment layout differs from gfx11 (wave32 `v_wmma_f32_16x16x16_f16`: A and B take
  8 halves a lane, lane `l` holding row/column `l & 15` and `k = 8 * (l >> 4) + 0..7`; the accumulator's
  row of element `v` is `8 * hi + v`, gfx11's is `2 * v + hi`) — so an accumulator IS the next product's B
  operand (a plain FP16 conversion, no permlane/byte-permute as on gfx11), and the LDS-only barrier is
  `s_wait_dscnt` + `s_barrier` (gfx11: `s_waitcnt lgkmcnt(0)` + `s_barrier`). Same algorithm, same FP16
  operands / FP32 accumulate-and-state class as the gfx11 path, so the numerics are the same class.
- `engines/qfn/src/prefill/kernels.cu` — the include right after the gfx11 scan kernel (exactly where
  Strata's `kernels.cu` includes it), `kGdnW12MinT = kGdnWmmaMin` (64) with Strata's R9700 measurements
  kept in the comment (layer recurrence 1.7-2.5x; prompt +1.7..+10.1 %; KL 0.0025 mean / 0.0381 max, 55 of
  61 tasks, 30-minute soak clean), and `gdn_rec_wmma()` extended the way Strata's extends it: the gfx12
  device flag cached per thread's last device (`gfx_arch_is_gfx12_wmma`, the header already had it),
  `if (!gfx11 && !gfx12) return false`, the `kGdnW12MinT` floor, and the gfx12 launches
  `gdn_w12_prep_kernel<false>` + `gdn_w12_scan_kernel<LB, false>` (the FP32-h instantiations the non-fused
  entry uses). The barrier A/B rides as `SAGUARO_GDN_W12_LB` (default on; same bits either way — it picks
  the barrier instruction, not arithmetic; upstream's `STRATA_GDN_W12_LB`), classified NEUTRAL in
  `tools/test_repeatable_switches.py`. The dispatch comment at the switch read now says "gfx11 / gfx12".
- `engines/qfn/tests/hip/gdn_chunked.cpp` — the device gate feeding the test's `exact` flag takes gfx12
  too: on a WMMA part the chunked output is bounded against the FP32 reference (`Error::ok`, rms <= 3e-3),
  not bit-identical to it; the off/default arms stay bit-identical (the switch gates everything).
- `tools/test_repeatable_switches.py` — `SAGUARO_GDN_W12_LB` added to the NEUTRAL baseline (the mode does
  not touch it; bl33's rule: a switch the tree starts reading must be classified by its author).

**Step 2 — `7fdb4ff8d`** (the register): `docs/DIVERGENCE.md` QFN item 19 — what/where, switch and default,
the exactness claim, the gain left at "not yet measured - with the card tests" (Strata's own gfx1201
figures cited as upstream's, not invented), the conv-fused entry recorded as the follow-up it is.

**Switch and default**: `SAGUARO_GDN_CHUNKED=1`, **off** — the gfx11 path's own opt-in, unchanged. The
plan's rule (numerics-changing → default OFF) also decided what was NOT taken: Strata's length-gated
ON-by-default for unset + 30K-token chunks (`gdn_chunked_auto` / `STRATA_GDN_CHUNKED_MIN` /
`STRATA_GFX12_DEFAULTS`) stays out; the machinery is described in the `kGdnW12MinT` comment for a future
manager decision after the card tests clear.

**License / provenance**: the ported code is Strata's (MIT). `NOTICE.md` already credits Strata at the
repo level ("engines/qfn, from Strata ... their MIT License and copyright notices are kept unchanged in
LICENSE and engines/qfn/LICENSE"), and the tree's same-lineage GDN code (the gfx11 kernels from
`1b1bd4b4a`) carries no per-file header — so the byte-identical copy follows that convention: no new
attribution lines, the source commit named in the commit message and here. No NOTICE.md change owed
(unlike the X13 PolyStrata ports, which credited a repo the tree did not otherwise carry).

**Not touched**: `serve/` and the engine's serve side (no re-extraction owed); no CUDA/Metal code (the
change is inside the `#if defined(__HIPCC__)` block — the CUDA build never sees the include); the gfx11
path's kernels and launches are byte-for-byte the old ones (only the gate line above them moved).

## 2. Tests run and their results (CPU-only, one at a time; no GPU toolchain on this box)

`which` finds no nvcc/hipcc/clang++/ROCm here — the first real HIP build is the manager's (run.sh phase
1), per the sibling tasks' precedent. What ran:

- `tools/check_hip_compat.py` — **rc 0**: every CUDA name and header the HIP build compiles has a mapping,
  no inline PTX, no void* arithmetic (the new code's runtime names are the file's pre-existing ones).
- `tools/check_pre75.py` — **rc 0** over 181 CUDA sources: the additions sit in the `__HIPCC__` block the
  sm_61 pass does not compile.
- `python -m unittest tools.test_repeatable_switches` — **5 tests OK**: `SAGUARO_GDN_W12_LB` classified,
  no stale entries, no overlap.
- CPU build into the NEW dir `scratch/build-port-poly-hip-gdn-mma-cpu` under `nice -n 19`
  (`cmake -S engines/qfn -DSAGUARO_BUILD_TESTS=ON`, no backends): configure **rc 0**;
  `gdn_chunk_arch_gate_test` and `gdn_chunk_sm75_gate_test` (the GDN chunk gates' CPU tests, G14/X6) built
  clean (no warnings) and **PASS** — the repo's exact tests for the surrounding gate machinery.
- `bash -n scratch/port-poly-hip-gdn-mma/run.sh` — **syntax OK**.

No GPU test was run or is owed by this box: the HIP build, the card tests and the KL gate are the
manager's (§3). The plan names no test module to run beyond the above.

## 3. GPU tests left to the manager — `scratch/port-poly-hip-gdn-mma/run.sh` (gitignored)

Per the plan's per-host-class rule, the script says which classes apply and prints per class
`CLASS=... EXACTNESS=...` / `SPEED=...` / `KL=...` lines for `plans/q1/PORT-RESULTS.md`:

- **RX 9070 XT (gfx1201) — APPLIES** (the new path runs here): phase 1 build (`tools/qfn/build_hip.sh`,
  NEW dir, `nice -n 19`, TESTS=1); phase 2 exactness — `ctest -R hip_gdn_chunked` (the three registered
  targets `hip_gdn_chunked{,_off,_default}`: the on arm bounded vs the FP32 reference over T = 0..16385
  with padding/continuation/weak-decay/beta-zero cases, the off/default arms bit-identical); phase 3
  speed — `hip_gdn_chunked --bench-default` vs `--bench` (the layer's recurrence+norm ms per T, 64..32768,
  on vs off); phase 4 the KL gate — `tools/qfn/kl.py` two arms (`--env SAGUARO_GDN_CHUNKED=0/1`) +
  compare, against the house RULE (mean KL 0.01, top-1 98 % — the bar the other rounding switches clear);
  phase 5 optional end-to-end prompt A/B on the production args.
- **A gfx1100/RDNA3 box — OPTIONAL regression**: phase 1 with `HIP_ARCHS=gfx1100` + phase 2. The shared
  `kernels.cu` compiles for it and the gfx11 path shares `gdn_rec_wmma`; the w12 kernels compile there
  with trapping bodies the gate never launches. Proves the gfx11 path unchanged.
- **T4 (sm_75), P40 (sm_61), Mac Metal — DO NOT APPLY**: HIP-only change, no CUDA/Metal code touched.

Upstream's own expectations to grade against (Strata's R9700 gfx1201, in the `kGdnW12MinT` comment and
`b5d5ea929`): layer recurrence 1.7-2.5x; prompt +1.7..+10.1 % (length-dependent); first-token KL 0.0025
mean / 0.0381 max, "55 of 61 tasks" as recorded; their golden gate top-1 0.97587 / KL 0.014301 4/4
PASS. Our test's bounds (rms <= 3e-3 vs the FP32 reference) are the gfx11 path's — open question 4.

## 4. Open questions

1. **PR 519's literal diff vs this port.** The PolyStrata PR (repo `simplexai-labs/PolyStrata`, branch
   `feat/hip-gdn-mma-rdna3-rdna4`) is not fetchable under the run rules; the port is the store's
   Strata-side implementation of the same feature (`b5d5ea929`), byte-identical and compiling against our
   `kernels.cu` unchanged. If the manager wants the literal PR diff (the report's "gdn_mma.cu from
   llama.cpp PR #29353" note suggests the PolyStrata side may carry a differently-derived body), that is
   a fetch outside this run's constraints — the card results would not change the decision the port
   serves.
2. **The conv-fused gfx12 entry** (Strata's `gdn_fused_impl` + `gdn_wmma12f.inc`, `STRATA_GDN_FUSE`:
   conv + recurrence in three launches, no h buffer, the `H16` path) — the include is NOT in the object
   store and the entry needs prefill plumbing this tree does not have. Recorded in DIVERGENCE item 19 as
   the follow-up; the ported file carries its pieces (`gdn_conv_l2_h16_kernel`, the `H16` template path)
   ready for it.
3. **The length-gated default.** Upstream made the chunked scan the default on gfx12 for unset + 30K-token
   chunks (owner-approved there, 2026-11-06). Not taken (the plan's switch rule). If the manager's card
   run clears the KL bar and the speed A/B is POS, flipping to a length-gated default is a small follow-up
   (the machinery is documented at `kGdnW12MinT`).
4. **The test's bounds on gfx12.** `tests/hip/gdn_chunked.cpp` holds the chunked path to rms <= 3e-3 vs
   the FP32 reference — written and measured for the gfx11 kernels. The w12 kernels are the same algorithm
   and operand class, but the WMMA's internal FP32 accumulation order is hardware-defined per architecture;
   the card run (phase 2) is what confirms the bounds hold. Upstream's own gate was looser (golden top-1 /
   KL, 4/4 PASS). A FAIL there is the report's trigger to revisit, not a silent pass.
5. **`SAGUARO_GDN_W12_LB` spot check.** Same bits either way by design (barrier instruction only); an
   optional two-run bit-compare on the card would pin it. Not tested upstream either (their A/B is timing).
6. **CHANGELOG at merge** (house: the manager's; the sibling ports left theirs the same way).
7. **X13's gdn_mma finding, now half-resolved.** X13 ("compared, not duplicated", `e90cb2478`) ruled the
   CUDA `strata_gdn_mma` library kernel (sm_86/89/120/121) out — its source was never in the snapshot,
   and x6's `SAGUARO_GDN_CHUNKED_SM75` covers our T4 fleet. This port resolves the HIP/RDNA4 half of the
   same feature family; the CUDA library kernel remains absent (the fleet has no sm_80+ card, so nothing
   is owed).
8. **gfx1100 device-pass compile.** The w12 kernels compile for a gfx1100 build with trapping `gw_mma12`
   bodies (the runtime gate never launches them there) — the optional gfx1100 build (run.sh phase 1) is
   what proves that compiles clean on a real ROCm toolchain.

## 5. Boundary disclosure

One redundant command crossed the worktree boundary: after `git check-ignore -v` (the house way — it
located the rule at the shared `info/exclude:801` without opening the file) named `REPORT-*.md`, a second
command in the same call grepped that shared exclude file via `git rev-parse --git-common-dir` (it lives
outside this worktree). Five lines of the repo's own exclude patterns were read; no other path outside
the worktree was read, listed or written; no secrets. The check-ignore result alone was sufficient — the
REPORT commit uses `git add -f` past the shared exclude, the house way the sibling reports used.

## 6. Bottom line

The RDNA4 half of the HIP chunked GDN MMA prefill is ported: Strata's `gdn_wmma12.inc` byte-identical into
`engines/qfn/src/prefill/`, `gdn_rec_wmma` extended the way upstream extends it, the whole feature behind
the existing `SAGUARO_GDN_CHUNKED=1` opt-in (default OFF — numerics-changing), the card test's gate takes
gfx12, the register and the switch list carry their entries, and the manager's card batch (build, exactness,
speed A/B, KL gate — per class, with the classes that apply named) is at
`scratch/port-poly-hip-gdn-mma/run.sh`. The RX 9070 XT's GDN prompt path stops falling back when the
switch goes on; whether it earns its keep (and the default flip in open question 3) is the card run's
answer. No GPU touched, no engine run, no nvidia-smi; nothing outside the worktree read, listed or written
except the disclosed exclude grep; named-path commits, no attribution lines; the PLAN left uncommitted,
the REPORT committed per the run brief.