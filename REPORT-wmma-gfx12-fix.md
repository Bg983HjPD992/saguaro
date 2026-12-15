# REPORT-wmma-gfx12-fix - the gfx12 128x256 WMMA kernel off the path; the opt-in 128x128 successor in

PLAN-wmma-gfx12-fix, executed on branch `saguaro/q1-wmma-gfx12-fix` off int-1310d (aaf9e5805a).
No GPU, no engine, no hipcc / nvcc on this box: everything below is either a committed change, an
off-card check that ran here, or an arm listed for the manager (§6). The plan's three items are done
(§2 step 1, §3 step 2 - the optional one, taken - §4 step 3), plus the bring-in the fix's base needed (§2 step 0).

## 1. The finding this branch acts on

mortar's rocprofv3 (12-15, RX 9070 XT = gfx1201, 16K read, `SAGUARO_WMMA_GEMM=1`):
`gemm_wmma_gfx12_128x256<f16>` - 150 launches, 7.54 s, **VGPR 256 + SCRATCH 956 B/lane**, LDS 55,296 B -
against hipBLASLt's `MT128x128x32_MI16x16x1` for the same GEMMs: 0.318 s, scratch 0, LDS 25,600 B.
The read went 3.23 s -> 11.06 s: **-70 %** (3.23/11.06 = 0.29 throughput).

Why it spills - the per-lane live set of the 128x256 kernel (the count the plan asks for):

| per lane            | 128x256 (removed)            | 128x128 (step 2)             |
|---------------------|------------------------------|------------------------------|
| accumulators        | `acc[4][4]` = 16 x v8fp32 = **128 VGPR** | `acc[4][2]` = 8 x v8fp32 = **64 VGPR** |
| staging registers   | 12 uint4 (ra0-3, rb0-7) = **48 VGPR**    | 8 uint4 (ra0-3, rb0-3) = **32 VGPR**  |
| live a / b fragments| 8 vec16 (a0..a3, b0..b3) = **64 VGPR**   | 6 vec16 (a0..a3, b0,b1) = **48 VGPR** |
| subtotal            | **240 VGPR** before addresses / loop state | **144 VGPR** before addresses / loop state |
| budget              | 256 VGPR - addresses, the K loop, the clamped-row ternaries and the mma's 8-value slice do not fit -> the 956 B/lane scratch rocprofv3 measured | fits with ~100 VGPR of room |

The 128x256's LDS was 55,296 B (sA[128][72] + sB[256][72] x 2 B), inside the 64 KiB a wave32 workgroup
may claim - LDS was never the problem; the registers were.

## 2. What changed

### Step 0 (c0dbe67a42) - the bring-in the plan's base names

The plan's base is int-1310d and names the kernel as rdna-followup's ce3704ed54 - but that commit sits on
the sibling branch `saguaro/q1-rdna-followup`, not on this branch (HEAD was aaf9e5805a, the file without
the kernel). `git cherry-pick -n ce3704ed54`, auto-merged clean: `wmma_gemm.cu`'s three-way merge drops
only step 1's (131c18ae76) two `strata_wmma_gemm_status` additions - verified with
`git diff ce3704ed54 -- engines/qfn/src/prefill/wmma_gemm.cu`: exactly those four lines plus blanks, and
nothing else; the startup-line commit is not part of this fix and nothing on this branch reads the symbol.
`prefill_wmma_gemm_parity.cpp` came in byte-identical. The tree then carried the spilling kernel exactly
as ce3704ed54 left it, and step 1 removes it from a state a reviewer can diff against the original.

### Step 1 (a076794eeb) - the 128x256 kernel off gfx12's path

`engines/qfn/src/prefill/wmma_gemm.cu`:
- `gemm_wmma_gfx12_128x256` and its Variant-3 header are out of the file. The measured spill is the
  record: a comment at the removal site carries the rocprofv3 figures and the count above.
- The dispatch's `#if defined(SAGUARO_WMMA_GFX12)` gate keeps its exact shape regime
  (`strata_wmma_gfx12_device() && T >= 64 && N >= 1024 && K % 64 == 0` - the gates the kernel carried)
  but `return false` instead of launching, so `Gemm::bf16` / `Gemm::f16` (gemm.cu:1386 / :1528) fall
  through to `try_hipblaslt`. **A gfx12 card with `SAGUARO_WMMA_GEMM=1` now falls to hipBLASLt for those
  shapes**, as the plan asks.
- Unchanged, per the plan: `gemm_wmma_64x64_4w` and `gemm_wmma_16x16_1w` and every other shape's routing;
  gfx11's path (the gate is under `SAGUARO_WMMA_GFX12` and the gfx12 device check); the `WmmaTraits`
  `frag()` helpers stay (step 2's kernel uses them; unused static members warn nothing).

`engines/qfn/tests/hip/prefill_wmma_gemm_parity.cpp`: comments only. `k_big_shapes` (the regime's six
shapes) now note that on gfx12 the dispatch declines them - the runner's existing declined-shape path
reports Skipped, exit stays 0 - while gfx11 still runs them through 64x64_4w to the same 4-ULP bar. The
device buffers stay at the grown maxima (the shapes are still exercised, and step 2 puts a kernel back on
them under the sub-switch).

### Step 2 (87b3d2921b) - the opt-in 128x128 successor (the plan's optional item, taken)

`engines/qfn/src/prefill/wmma_gemm.cu` - `gemm_wmma_gfx12_128x128`, the removed kernel's design with the
column tile halved (a line-for-line port of the same ce3704ed54 code, which the review of rdna-followup
had verified as a faithful `pfg::kernel_bk64` port with the gfx12 lane layout):
- 128 x 128 blocks, BK 64 in one LDS tile - sA[128][72] + sB[128][72] = **36,864 B** of the 64 KiB a
  wave32 workgroup may claim - the next slab in **8** named staging registers (the 128x256's 12 were four
  too many: rb4..rb7 are gone with the halved B tile), 2 barriers a slab, the loads in flight under the sums.
- 8 waves of 64 x 32 (`WN = 32`, `TN = 2`), GM 8 grouped tile order, the `_gfx12` intrinsics through
  `WmmaTraits` (`frag()` / `mma()` as brought in), the result rows through `wmma_out_row` (8 hi + i), the
  clamped ternary row reads, `__launch_bounds__(256)`, and the launch's error through `hipGetLastError`
  (the PF dispatch's convention) so a failed launch reports false rather than returning garbage.
- **The plan's "128x128x32" deviation, disclosed:** the plan's x32 names hipBLASLt's tile
  (MT128x128x32_MI16x16x1). The register budget does not depend on BK (the staging registers hold row
  passes, BK-independent), and BK 64 halves the barriers per k - it is `kernel_bk64`'s own slab and
  `kernel_hcdown`'s proven 128 x 128 shape in this same file (that kernel measured 3.60 / 3.77 ms on
  gfx1151 where the engine's hipBLASLt path took 6.78 + 1.81). BK 64 is what ships; the K gate stays
  `K % 64 == 0` (the regime's own gate; every dense projection shape qualifies).
- The dispatch's gfx12 gate now reads **`SAGUARO_WMMA_GFX12_128`** (default off, the plan's "opt-in
  sub-switch only"): off - the regime declines to hipBLASLt exactly as step 1 left it; on - the kernel
  takes the shapes (same gates). The file header's tile-variant list carries the kernel.
- The register count (§1's table): **accumulators 64 + staging 32 + fragments 48 = 144 VGPR** before the
  addresses and the loop state, inside the 256-VGPR budget with room - the plan's "provably fits" bar,
  counted, no scratch by construction (the compiler has no reason to spill; the card arm §6 confirms).

`engines/qfn/tests/hip/prefill_wmma_gemm_parity.cpp`: comments only - `k_big_shapes` note that
`SAGUARO_WMMA_GFX12_128=1` puts the step 2 kernel back on them on gfx12 (the shapes span its BM 128 /
BN 128 tiles and one to four BK 64 slabs; the same 4-ULP bar).

`serve/env_switches.py`: regenerated (`python3 tools/gen_env_switch_table.py`; the scan picks up the
`std::getenv("SAGUARO_WMMA_GFX12_128")` read; one name added, `--check` rc 0).
`tools/test_repeatable_switches.py`: the switch classified **NEUTRAL** beside `SAGUARO_WMMA_GEMM`
(--repeatable does not touch the WMMA dispatch; the module's own test fails on an unclassified read).

### Step 3 (e6da5b9537) - SETTINGS.md

`docs/SETTINGS.md` carries the row the tree never had for `SAGUARO_WMMA_GEMM` (after
`SAGUARO_GEMM_AUTOTUNE` in the settings table): what the switch does, the plan's measured figure -
**-70 % on an RX 9070 XT before this fix** (rocprofv3 on mortar, 12-15, with the VGPR / scratch /
launch-time figures) - that the 128x256 kernel is off the path and hipBLASLt answers the large regime on
gfx12 now, `SAGUARO_WMMA_GFX12_128=1` named as the opt-in successor (fits the budget, unmeasured,
awaiting the card A/B), and **RDNA3 (gfx1100 / gfx1151) and the 128x128 kernel: unmeasured**, per the plan.

## 3. Files changed (this branch, aaf9e5805a..HEAD)

| file | steps | what |
|------|-------|------|
| `engines/qfn/src/prefill/wmma_gemm.cu` | 0, 1, 2 | kernel brought in then removed; the dispatch's gfx12 gate declines the regime (step 2: sub-switch launch); `gemm_wmma_gfx12_128x128` added; header's variant list |
| `engines/qfn/tests/hip/prefill_wmma_gemm_parity.cpp` | 0, 1, 2 | k_big_shapes brought in; comments only in steps 1-2 (the routing notes) |
| `serve/env_switches.py` | 2 | regenerated: +`SAGUARO_WMMA_GFX12_128` |
| `tools/test_repeatable_switches.py` | 2 | the switch classified NEUTRAL |
| `docs/SETTINGS.md` | 3 | the `SAGUARO_WMMA_GEMM` row with the measured -70 % and the unmeasured marks |

`git ls-files` carries zero REPORT*/PLAN*/scratch/ files; `serve/qfn_engine.py` untouched (not in the
diff; the extractor was never needed - no engine change).

## 4. Off-card checks run here (one at a time; no GPU, no engine)

The plan names no test module; these are the checkers the diff touches, each run once:

| check | result |
|-------|--------|
| `python3 scratch/ifcheck.py` (the plan's "close every #if brace"): preprocessor depth at EOF and brace balance of `wmma_gemm.cu` and the parity test, after steps 1 and 2 | depth 0 (min 0), braces 0, both files |
| `scratch/gfx12_128_tile_check.py` - the step 2 kernel's index arithmetic host-side, the rdna-followup `gfx12_tile_check` pattern in Python: the grouped block order's bijection (whole and partial tiles, incl. 16384x2560, 384x1024 and a ragged 100x130), the LDS load coverage (rows 0..127 x cols 0..63 exactly once per slab; LDK64 72's padding), the compute reads (a / b fragments covering sA / sB rows 0..127), the result store (each of the 128 x 128 outputs exactly once, gfx12 rows 8 hi + e), the register and LDS counts | all OK; counts as §1 |
| `python3 tools/gen_env_switch_table.py` then `--check` | wrote +1 name; `--check` rc 0 |
| `python3 -m unittest tools.test_repeatable_switches` | Ran 5 tests, OK |
| `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_legacy_env_warn` | Ran 13 tests, OK |
| `python3 tools/test_settings_doc.py` | Ran 5 tests, OK |
| `python3 tools/check_hip_compat.py` | rc 0 (the .cu edits keep the HIP-compat invariants) |

The parity test could not be compiled here (no hipcc / ROCm headers - the rdna-followup and
arch-rdna-kernels reports' §2 pattern): it was read-reviewed instead, per the plan ("keep the parity test
compiling (read-review)") - the steps 1-2 edits to it are comments only, and the preprocessor / brace
balance above covers the structural claim.

## 5. What the fix does NOT change

- `SAGUARO_WMMA_GEMM` stays opt-in and off by default (Ken 12-15, the plan's title): every card without
  the switch on runs exactly what int-1310d ran.
- The 64x64 / 16x16 kernels, their gates, and every shape outside the large regime: untouched.
- gfx11 (RDNA3 / RDNA3.5) routing: untouched - the changed block is under `SAGUARO_WMMA_GFX12` and the
  gfx12 device check. On a gfx11 card `k_big_shapes` still falls through to 64x64_4w and checks it.
- The S23 / pf / hcdown kernels (`pfg::` namespace) and `strata_pf_padded_gemm_available`: untouched.
- The rdna-followup branch itself: not merged, not modified. When it lands, this branch's merge sees the
  kernel added (step 0, identical patch) and then removed / succeeded (steps 1-2) - a clean history, but
  see open question 5.

## 6. The mortar card arms - the manager's (none run here)

One visit to mortar's RX 9070 XT (gfx1201), ROCm 7.x, Qwen4-35B-A3B UD-Q4_K_XL, greedy - the plan's
"mortar card arm (off / on, 8K + 16K read, rocprofv3 kernel trace)":

1. **Builds** (the plan's compile check, owed since no hipcc is on this box): the engine + the test
   targets for gfx1201 and for a gfx1100;gfx1201 multi-arch build; clean compiles, -Wall -Wextra, no new
   warnings in `wmma_gemm.cu` / `prefill_wmma_gemm_parity.cpp`.
2. **`hip_prefill_wmma_gemm_parity` on gfx1201**, sub-switch OFF (the default): exit 0, not 77; the grid
   shapes pass through 64x64_4w / 16x16_1w; `k_big_shapes` report **Skipped** with the new count
   (0 passed, all skipped - the dispatch's decline is the expected result, §2 step 1). Then
   **`SAGUARO_WMMA_GFX12_128=1`**: the six big shapes pass through `gemm_wmma_gfx12_128x128` to the
   4-ULP bar - watch that they PASS, not skip (a skip under the sub-switch means the launch failed and
   the dispatch reported false - the rdna-followup review's medium finding still stands: the runner
   counts a declined shape and a failed launch alike), then `SAGUARO_WMMA_PARITY_EXACT=1` for the raw
   deltas. A failure's suspects, in order: the ported index arithmetic (the host-side tile check §4
   covers the mapping, not the compiler's codegen) and the `wmma_out_row` / `frag` carries.
3. **The engine A/B - off / on, 8K + 16K read, rocprofv3 kernel trace** (the plan's arm):
   - `SAGUARO_WMMA_GEMM=0` (control) then `=1`, each at 8K and 16K reads, rocprofv3 kernel trace on.
   - The `=1` arm's trace must show **no `gemm_wmma_gfx12_128x256`** (gone) and the large-regime GEMMs
     on hipBLASLt's `MT128x128x32_MI16x16x1` (or the table's pick) with **scratch 0**; the read should
     return toward the 3.23 s control figure from the 11.06 s the spilled kernel cost. Any WMMA kernel
     that does run (the 64x64 / 16x16 shapes) must show SCRATCH 0.
   - `SAGUARO_WMMA_GEMM=1` + **`SAGUARO_WMMA_GFX12_128=1`**: the trace must show
     `gemm_wmma_gfx12_128x128` with **SCRATCH 0 / no scratch allocation** (the plan's "no scratch" bar -
     the §1 count's card confirmation) and VGPR <= 256; the read time against the hipBLASLt arm decides
     the sub-switch's fate (the plan: opt-in only until a measured A/B; the KL gate, `tools/qfn/kl.py`,
     before any default move - the k order rounds differently than hipBLASLt's).
4. **A gfx11 card** (if the visit reaches one): `hip_prefill_wmma_gemm_parity` unchanged from its
   rdna-followup run - the big shapes fall through to 64x64_4w and pass; nothing on this branch moves
   gfx11.

## 7. Open questions

1. **The 128x128 kernel has never been compiled or run** (no hipcc / GPU here, the plan's own condition).
   Its first execution is arm 2 above; until then "no scratch" is the §1 count's claim, not a measurement.
2. **BK 64 vs the plan's "128x128x32"** (§2 step 2's disclosure): the register budget is BK-independent
   and BK 64 halves the barriers per k, but if the manager's trace shows the barrier count matters on
   gfx12, a BK 32 variant is a small edit (the staging registers and the acc count do not move).
3. **Whether the 128x128 kernel beats hipBLASLt at all** - the plan offered it as a candidate, not a
   fix; arm 3's third bullet decides, and the sub-switch stays opt-in either way.
4. **RDNA3 / gfx1151 remain unmeasured** for `SAGUARO_WMMA_GEMM`'s 64x64 path (pre-existing; the new
   SETTINGS.md row says so). The -70 % figure is the RX 9070 XT's alone.
5. **The merge with `saguaro/q1-rdna-followup`**: this branch carries ce3704ed54's patch (step 0) and
   then removes the kernel. If rdna-followup merges first, the integration sees an add-then-remove -
   clean, but the reviewer should read steps 1-2 as superseding that branch's step 2, not conflicting
   with it.
6. **The parity runner's skip/decline conflation** (the rdna-followup review's medium finding) now has
   one more edge: under the sub-switch, a 128x128 launch failure also reports Skipped (the dispatch's
   `hipGetLastError` path returns false). Arm 2's "watch that they PASS, not skip" is the mitigation;
   making the test fail on a sub-switch-on decline is a test change this plan did not ask for.
7. **The 128x256 kernel's remains in git history** (ce3704ed54 and this branch's step 0) - deliberate
   (the REPORT and the commit messages cite its measured figures), but anyone bisecting a scratch
   regression on a pre-fix build will meet it.

## 8. Run record

- Steps and commits: step 0 `c0dbe67a42` (the bring-in, verified against ce3704ed54), step 1
  `a076794eeb`, step 2 `87b3d2921b`, step 3 `e6da5b9537`, this report (force-added past the shared
  info/exclude that names it at line 1385, the house way; the PLAN file and ref/ stay untracked).
- Tests run: §4's table, one at a time, all green. The plan named no test module; the modules run are
  the checkers the diff touches (the branch pattern: rdna-followup and rdna-mall-residency ran the same
  set). No GPU, no engine, no nvidia-smi / rocm-smi (this host has neither), no sub-agents, no questions
  asked; relative paths only, no cd, no git stash, no pkill -f / pgrep -f; scratch/ (the two check
  harnesses and the commit-message files) stays out (gitignored); named-path commits; no attribution
  lines.