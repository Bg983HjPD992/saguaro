# REVIEW-RESULT - wmma-gfx12-fix

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff aaf9e5805a..HEAD` (5 commits: step 0 c0dbe67a42 the bring-in, step 1 a076794eeb the kernel
off the path, step 2 87b3d2921b the opt-in 128x128 successor, step 3 e6da5b9537 the SETTINGS.md row, 4667a2b881
the REPORT; 6 files +426/-4) read-only against PLAN-wmma-gfx12-fix.md and REPORT-wmma-gfx12-fix.md. No
correctness bug found. Three NITs, three INFOs; nothing blocks.

## Findings

### NIT-1 - REPORT §8's exclude line number is wrong (report doc only)

REPORT-wmma-gfx12-fix.md:206-207 says the report was "force-added past the shared info/exclude that names it at
line 1385". The shared exclude (`git check-ignore -v` resolves it) names `REPORT-*.md` at line 28 and
`REVIEW-RESULT.md` at line 42; there is no line 1385. The substance - force-add past the exclude, the house way -
is correct and matches every prior branch; only the cited number is off.

### NIT-2 - the committed test shapes never exercise the new kernel's column mask

`gemm_wmma_gfx12_128x128`'s `if (n >= N) continue;` (engines/qfn/src/prefill/wmma_gemm.cu:443) is dead for all
six `k_big_shapes` (engines/qfn/tests/hip/prefill_wmma_gemm_parity.cpp:353-355): N is 1024 or 2048, both exact
multiples of BN 128, so every N tile is whole and the mask never fires. The M-side clamp (`m < T`, :447) is
exercised (T 64/65/127/129), the multi-slab path (K 64/128/256) and the multi-tile M path (T 129/256) too. The
ragged-N case was verified only in the coder's uncommitted harness (scratch/gfx12_128_tile_check.py, re-run here,
rc 0). Real Qwen4 dense N values are all multiples of 128 and the same shape set came in with ce3704ed54 (step
0), so practical risk is low - but a ragged-N big shape (e.g. N 1030) would pin the column mask under the
sub-switch. The mask itself is correct by inspection (n0 steps by 128, the store column max n0+127, the gate
N >= 1024 keeps every tile's base in range).

### NIT-3 - the skip/decline conflation gains an edge under the sub-switch (inherited, disclosed)

The parity runner reports a declined shape and a failed launch alike as `CaseStatus::Skipped`
(prefill_wmma_gemm_parity.cpp:170-174), and the suite exits 0 on skips. Under `SAGUARO_WMMA_GFX12_128=1`, a
128x128 launch failure would therefore look exactly like the step 1 decline - Skipped, exit 0. The REPORT
discloses this (REPORT §7 open question 6) and mitigates it procedurally (card arm 2: "watch that they PASS, not
skip"); making the test fail a sub-switch-on decline would be a test change the plan did not ask for. This
inherits the rdna-followup review's medium finding; a one-line hardening (the test reads the sub-switch and fails
a skipped big shape while it is on) would close it if the manager wants.

### INFO-1 - the new kernel has never been compiled or run (the plan's own condition)

No hipcc / ROCm headers / GPU on this box. "Fits the budget, no scratch" is the §1 count (144 VGPR before
addresses and loop state - re-derived below), not a measurement; the host-side tile check covers the index
arithmetic, not the compiler's codegen. The first real execution is the manager's card arm (listed below). The
plan anticipated exactly this ("keep the parity test compiling (read-review)"), and the read-review holds: the
kernel is a line-for-line adaptation of `pfg::kernel_bk64` (wmma_gemm.cu:618-699, proven on gfx1151) with the
column tile halved and the gfx12 frag/mma/store conventions of the file's existing gfx12 kernels
(`gemm_wmma_16x16_1w` :198/:218, `gemm_wmma_64x64_4w` :297/:326, which run on gfx1201 today through the same
`WmmaTraits::mma` and `wmma_out_row`).

### INFO-2 - the launch-error convention can see a stale error (house pattern, not new)

`return hipGetLastError() == hipSuccess;` (wmma_gemm.cu:495) returns the last runtime error, which a stale
failure from an earlier unrelated call could set even after a successful launch - the direction is report-false →
gemm.cu falls through to hipBLASLt, and had the WMMA kernel in fact written Y, a beta=1 fall-through would
double-accumulate. The same convention is the house pattern (strata_pf_hcdown_bf16 :896, strata_pf_gemm_f16_ld
:943, and ce3704ed54's own block at its :474-475), the engine absorbs sticky errors on this path, and the
practical failure it catches - a launch-config error - is implausible here (static LDS 36,864 B, grid well under
2^31). Pre-existing pattern; no action owed.

### INFO-3 - the sub-switch caches per process (matches every other switch)

`static const bool g12_128_on` (wmma_gemm.cu:488-491) reads the env once per template instantiation; a runtime
change is ignored. Same shape as SAGUARO_PF_BK64 (:929) and the gemm.cu master switches (gemm.cu:1383/:1523).
Magic-static init is thread-safe (C++11), no new lock, no nested acquire of a non-reentrant lock, no new thread,
no stdout surface added (the dispatch prints nothing; the parity test's printfs are single-threaded).

## What was verified (re-derived, not taken on trust)

- **Diff scope**: 6 files - wmma_gemm.cu, the parity test, serve/env_switches.py,
  tools/test_repeatable_switches.py, docs/SETTINGS.md, the REPORT. `serve/qfn_engine.py` untouched (not in the
  diff; no server source changed, so no regeneration was owed). `git diff --check` clean; no attribution
  trailers in any of the 5 commits; working tree clean; no scratch/PLAN files tracked (the REPORT is tracked by
  the house force-add); `git ls-files` carries no agent working files.
- **Step 0's bring-in claim**: `git diff c0dbe67a42 ce3704ed54 -- engines/qfn/src/prefill/wmma_gemm.cu` shows
  exactly the two `strata_wmma_gemm_status` blocks from 131c18ae76 (the startup-line commit) dropped and nothing
  else; the parity test against ce3704ed54 is comments-only (17+/9-, every line a comment). Zero references to
  `strata_wmma_gemm_status` anywhere in the tree (grep) - the dropped definition breaks no link.
- **The regime is preserved exactly**: ce3704ed54's dispatch gate `strata_wmma_gfx12_device() && T >= 64 &&
  N >= 1024 && K % 64 == 0` (its wmma_gemm.cu:472) is identical to the new gate (wmma_gemm.cu:482); the new
  block keeps the same `hipGetLastError` convention and launch signature, with the grid recomputed for BN 128
  (:493, `(T+127)/128 * (N+127)/128`). The removed kernel's LDS figure checks out arithmetically (128·72·2 +
  256·72·2 = 55,296 B).
- **Kernel arithmetic** (independently derived, then the coder's harness re-run - scratch/gfx12_128_tile_check.py,
  rc 0): the grouped block order (wmma_gemm.cu:384-385, the same formula as kernel_bk64 :628-629) is a bijection
  over the grid for whole and partial last groups (`gsize = min(GM, num_m - first_m)` >= 1 always - first_m <=
  num_m-1 - so no division by zero); the loads cover rows 0..127 × cols k0..k0+63 exactly once per slab (:390-408,
  256 threads × sr/sq, 4 row passes); the clamped row reads are ternaries in [0, T-1]/[0, N-1] (:391/:395 - T, N
  > 0 gated at :461); the compute reads cover sA/sB rows 0..127 (:417 ar/br, :423-425 the four a- and two b-frag
  rows); the result store is a bijection over the 128×128 block with the gfx12 8·hi+e row map (:442-446 through
  `wmma_out_row` :94-100, which is 8·hi+i on gfx12 and never runs elsewhere - the body is
  `__gfx1200__/__gfx1201__`-guarded :375); 16-byte alignment holds everywhere (row stride 72 elems = 144 B, the
  K % 64 == 0 gate keeps row·K aligned, ks ∈ {0,16,32,48}, 8·sq ≤ 56, the frag's two uint4 reads at p and p+8
  stay inside the 72-wide rows); the two barriers sit under the block-uniform `more` (:419, :432-436 - no
  divergent `__syncthreads`); the single-buffer slab scheme (load under the sums, barrier-store-barrier) is
  kernel_bk64's own (:656-682).
- **The register and LDS counts** (the plan's ask): acc[4][2] = 8 × v8fp32 = 64 VGPR (:409) + 8 staging uint4 =
  32 (:398) + 6 vec16 fragments = 48 (:423-425) = 144 before addresses and loop state, inside 256; LDS
  sA[128][72] + sB[128][72] = 36,864 B (:379-380) inside the 64 KiB. The removed kernel's 240 (128+48+64) is
  what spilled, per the measured rocprofv3 figures the report carries.
- **Feature-OFF is byte-identical**: with SAGUARO_WMMA_GEMM off, gemm.cu:1385/:1527 short-circuit and
  `strata_wmma_gemm_bf16/f16` are never called; the diff adds nothing to any path that runs with the switch off
  - the new dispatch block is under `#if defined(SAGUARO_WMMA_GFX12)` (:473), the kernel template is uninstantiated
  when its launch site compiles out, and the new `frag()` members (:110-114, :142-146) are called by nothing
  else. The fall-through on decline is real: gemm.cu:1386-1388 / :1527-1530 return false into `try_hipblaslt`
  (:1537).
- **gfx11 routing untouched**: the block requires `strata_wmma_gfx12_device()` (:482), false on gfx11, and the
  build macro comes from CMAKE_HIP_ARCHITECTURES (engines/qfn/cmake/hip_backend.cmake:118-120); a gfx11-only
  build compiles the kernel body empty and never launches it. The 64x64_4w / 16x16_1w kernels and the whole
  `pfg::` namespace are byte-identical (not in the diff). On a multi-arch build the runtime device check decides,
  as the file's own comment block (:39-44) documents.
- **The tests exercise the change**: `k_big_shapes` (parity test :353-355) hits the regime's M-clamp, multi-slab
  and multi-tile paths for both dtypes × 4 configs; on gfx12 with the sub-switch off the six shapes report
  Skipped via the runner's declined path (:170-174) and the suite still exits 0 because the regular grid (N ≤ 256
  < 1024) never enters the regime and still passes - the zero-pass guard (:497-500) is satisfied by the grid, so
  REPORT §6 arm 2's "0 passed, all skipped" is about the big-shape block, correctly. The buffers grew to fit the
  shapes (dx 256·256·2, dw 2048·256·2, dy 256·(2048+16)+64 floats ≥ the max y_count 256·2064+16; :298-300,
  :138). Steps 1-2's test edits are comments only (verified against ce3704ed54 above).
- **Generated file**: env_switches.py +1 name in sorted position (SAGUARO_WMMA_GEMM < WMMA_GFX12_128 <
  WMMA_PARITY_EXACT, :1899); `gen_env_switch_table.py --check` rc 0 re-run.
- **The switch classification is real, not silencing**: tools/test_repeatable_switches.py scans every SAGUARO_*
  getenv read under engines/qfn/src (module docstring :5-12); the new read (wmma_gemm.cu:489) is in scope; NEUTRAL
  is the right call (--repeatable does not touch the WMMA dispatch). The 7-space indent on the SAGUARO_XCACHE_VERIFY
  line beside it is pre-existing (a context line, not this branch's).
- **SETTINGS.md**: the row sits after SAGUARO_GEMM_AUTOTUNE (docs/SETTINGS.md:2473), carries the measured -70 %
  with the rocprofv3 figures, names the opt-in successor, and marks RDNA3 / gfx1151 and the 128x128 kernel
  unmeasured as the plan asks; the cited KL gate tools/qfn/kl.py exists.
- **`#if` / brace balance** (the plan's ask): my independent checker (scratch/review_ifcheck.py - strips
  comments and string/char literals before counting, unlike a raw line count) reports preprocessor depth 0 (min
  0) and brace balance 0 at EOF for both edited files.
- **No paths outside the repo, no secrets**: the only absolute path in the diff is the venv python in the
  REPORT's check record (the sanctioned interpreter); no tokens or keys.

## Checks run here (CPU-only, one at a time; the plan names no test module)

| check | result |
|-------|--------|
| `python3 scratch/review_ifcheck.py` (my own, comment/string-stripping) on both edited files | depth 0 (min 0), braces 0 |
| `python3 scratch/gfx12_128_tile_check.py` (the coder's harness, re-run to confirm) | all OK, counts as above |
| `python3 tools/gen_env_switch_table.py --check` | rc 0 |
| `python3 tools/test_settings_doc.py` | Ran 5 tests, OK |
| `python3 -m unittest tools.test_repeatable_switches` | Ran 5 tests, OK |
| `python3 tools/check_hip_compat.py` | rc 0 (the tool's own pre-existing SyntaxWarning aside) |
| `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_legacy_env_warn` | Ran 13 tests, OK |

The parity test could not be compiled here (no hipcc / ROCm headers) - read-reviewed per the plan, and its
steps 1-2 edits are comments only with the balance check above covering the structural claim.

## GPU tests owed to the manager (none run here; REPORT §6 stands)

1. **Builds**: the engine + the test targets for gfx1201 and for a gfx1100;gfx1201 multi-arch build; clean
   compiles under -Wall -Wextra, no new warnings in wmma_gemm.cu / prefill_wmma_gemm_parity.cpp.
2. **`hip_prefill_wmma_gemm_parity` on gfx1201**: sub-switch OFF (default) - exit 0, the grid shapes pass
   through 64x64_4w / 16x16_1w, the six big shapes Skipped; then `SAGUARO_WMMA_GFX12_128=1` - the six big shapes
   must PASS (not skip; a skip under the sub-switch means the launch failed - NIT-3) through
   `gemm_wmma_gfx12_128x128` to the 4-ULP bar, then `SAGUARO_WMMA_PARITY_EXACT=1` for the raw deltas.
3. **The engine A/B** (mortar's RX 9070 XT, the plan's arm): `SAGUARO_WMMA_GEMM=0` control then `=1`, each at 8K
   and 16K reads with rocprofv3 kernel trace - the `=1` arm must show no `gemm_wmma_gfx12_128x256`, the regime on
   hipBLASLt with scratch 0, and the read back toward the 3.23 s control from the 11.06 s; then `=1` +
   `SAGUARO_WMMA_GFX12_128=1` - the trace must show `gemm_wmma_gfx12_128x128` with SCRATCH 0 and VGPR ≤ 256 (the
   plan's no-scratch bar - INFO-1's measurement), priced against the hipBLASLt arm, with the KL gate
   (tools/qfn/kl.py) before any default move.
4. **A gfx11 card** (if the visit reaches one): parity unchanged from its rdna-followup run - the big shapes fall
   through to 64x64_4w and pass.

## Housekeeping

REVIEW-RESULT.md the only file written and committed (named path, force-added past the shared info/exclude that
names it at :42, the house way); no code edited, nothing else committed; no GPU of any kind (no CUDA/HIP test
binary, no engine, no nvidia-smi / rocm-smi); no sub-agents; no questions asked; relative paths only; no cd, no
git stash, no git add -A; scratch/ (my ifcheck) stays out (gitignored); no attribution lines.