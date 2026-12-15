# REVIEW-RESULT.md - review of aaf9e5805a..HEAD (ds4-sm75-expert-mma) against PLAN/REPORT

**VERDICT: FIX-FIRST** - one critical correctness bug in the delivered feature (the mma kernel's int32 accumulators are
never reset per 32-value chunk, so every group the path takes computes wrong sums once the row has more than one
chunk - which is every real geometry); the CPU test that is supposed to pin the arithmetic cannot catch it (it models
the correct per-chunk algorithm, not the kernel's accumulator lifecycle), and the GPU parity test that would catch it
is built but never run (the no-GPU rule). The switch is off by default and the feature-off paths are untouched, so
nothing in the tree regresses as it stands - but the branch's deliverable is broken when enabled. The fix is small and
mirrors the ported reference kernel; details and evidence below.

Reviewed `git diff aaf9e5805a68cb598fca0620db7a5a79ad56b708..HEAD` (10 files, +1873/-1, matching REPORT's counts)
against PLAN-ds4-sm75-expert-mma.md and REPORT-ds4-sm75-expert-mma.md. Read-only review: no code edited, no commit
but this file. CPU-only checks; nothing that touches a GPU was run (the rules); no path outside the worktree was
read, listed or written (the pre-existing scratch/build-sm75-mma cache names an out-of-tree MAYA_GGML_DIR - it was
left untouched; its in-tree artifacts were used read-only).

## CRITICAL

### C1. mma_kernel's `dd` accumulators are never reset per chunk - the float step consumes cumulative dot products

src/ds4/ds4_iq.cu:1240 declares `int dd[2][2][2][2];` with the comment "the mma's int32 D, the two k halves apart,
**reset per chunk**" - but the only zeroing is at src/ds4/ds4_iq.cu:1241-1250, once per wave, BEFORE the chunk loop
(src/ds4/ds4_iq.cu:1251). Inside the chunk loop (src/ds4/ds4_iq.cu:1251-1300) there is no reset: `mma8_s8`
(src/ds4/ds4_iq.cu:1286, defined src/ds4/ds4_iq.cu:1169-1177 with `"+r"` in/out operands, i.e. D = A*B + D) accumulates
into `dd` on every chunk, and `sm75mma::step` (src/ds4/ds4_iq.cu:1294-1295) is then applied PER CHUNK to the
cumulative `dd` with that chunk's scales `sc` (src/ds4/ds4_iq.cu:1289-1291). So for chunk c > 0 the step computes
`d * (s0 * sum_{c'<=c} lo[c'] + s1 * sum_{c'<=c} hi[c'])` - earlier chunks' exact int32 dots, scaled by later
chunks' per-sub-block scales - and `row_sum += dx * v` (src/ds4/ds4_iq.cu:1296) folds that in. The activation sums
(`sad`, src/ds4/ds4_iq.cu:1254, 1261-1271), the scales and `dx` (src/ds4/ds4_iq.cu:1273-1275) ARE per chunk; only the
weight-activation dots wrongly persist, which is exactly the inconsistency that marks it a bug and not a design.

Every statement of intent says per-chunk:

- the ported reference resets `dd` after each chunk's step: engines/qfn/src/kernels/cuda/iq_kernels.cu:4868 ("the
  mma's int32 D, **reset per chunk** (or per group)"), the Q8_0 arm's reset at
  engines/qfn/src/kernels/cuda/iq_kernels.cu:4943-4944, Q4_K/Q5_K at :4954-4955, Q6_K at :4926;
- the header's own EXACTNESS contract (src/ds4/ds4_sm75_mma.hpp:27-34) is "the SAME per-chunk v ... regrouped
  cross-chunk accumulation" - the regrouping is of the per-chunk float steps, not of the int32 dots;
- docs/SETTINGS.md's new row and REPORT §1 both say "every 32-value chunk accumulated in exact int32 with the FP32
  per-block scale step after".

Numeric demonstration (CPU-only, scratch/review-dd-demo.cpp - replicates the repo test's `mma_row` verbatim and a
kernel-style variant whose only change is the persistent `dd`, against the double reference, one row at n_embd 5120,
the test's own random generators): per-chunk matches the reference at |diff|/T = 1.59e-08 (IQ2_XXS) / 3.88e-09
(Q2_K, the min term); kernel-style is off by 0.0377 (IQ2_XXS) / 0.00648 (Q2_K) - six-plus orders of magnitude worse,
and the down check's 1e-3 T bound (tests/ds4_iq_mma_test.cu:423) is exceeded by 1-2 orders on these two sample rows
alone (the deviation grows with the chunk count and scale spread; every real geometry has nsb = K/32 >= 8, since
k_whole - src/ds4/ds4_iq.cu:2262-2264 - forces n_embd / n_ff % 256 == 0 for these types). The gate/up check fails
through the SwiGLU for the same reason; the card test is the arbiter, and it would say so.

Blast radius: any group the mma path takes (>= SAGUARO_DS4_EXPERT_MMA_MIN entries) gets wrong h / part for every
chunk past the first - O(1) relative, the class REPORT §6 item 4 says "investigate before loosening". Latent today
(the switch is off by default; REPORT §4-5 defer all card runs), live the moment anyone sets SAGUARO_DS4_EXPERT_MMA=1
on a 7.5+ card. The 887ba5e648 down input-row fix and everything else around the bug are correct - this is the one
piece the port dropped from the reference.

Suggested fix (the reviewer does not edit code): zero `dd[mi][t8][0][j]` / `dd[mi][t8][1][j]` once per chunk - the
reference's Q8_0 shape, engines/qfn/src/kernels/cuda/iq_kernels.cu:4939-4945, resets right after the step consumes
them (inside the j/mi loops here, src/ds4/ds4_iq.cu:1288-1298), equivalently at the top of the chunk iteration before
the mma calls. Then rebuild, re-run the two CPU tests (they must still pass - they do not touch the kernel), and the
GPU parity test becomes the real gate: its bounds (tests/ds4_iq_mma_test.cu:397, 423) were derived for the
regrouping-only error (~1e-7 T measured) and must NOT be loosened for this.

## MEDIUM

### M1. The CPU test cannot catch C1: its `mma_row` models the correct algorithm, not the kernel's lifecycle

tests/ds4_sm75_mma_test.cpp:253-274 (`mma_row`) recomputes fresh `lo`/`hi`/`sl`/`sh` per 32-value chunk
(tests/ds4_sm75_mma_test.cpp:261-269) - the canonical per-chunk semantics - while the kernel accumulates `dd` across
chunks (C1). The test's header comment (tests/ds4_sm75_mma_test.cpp:18-20) and REPORT §1 ("the mma path's row sum (the
kernel's partition ... verbatim)") describe `mma_row` as "the kernel's partition", but it pins only the shared HEADER
arithmetic (code_at / frag / scales / step) - the kernel's chunk loop, where C1 lives, is exercised off-card by
nothing. The four checks are genuinely strong for what they cover (512000-value memcmp against ggml's
dequantize_row_* per type, fragment packing, the 2^24 exactness bounds, the tolerance walk against the canonical
sub_dot order and a double reference - re-run here, rc 0, 0 differ, worst 8.55e-08, matching REPORT §3), and the
GPU test (tests/ds4_iq_mma_test.cu) is well designed to catch C1 (its 1e-3 T down bound vs the demonstrated 0.0377 T).
The gap is the claim, not the tests: after the C1 fix, consider either (a) a comment in `mma_row` stating it models
the intended per-chunk lifecycle and that the kernel's accumulator handling is pinned only by ds4_iq_mma_test, or
(b) a CPU variant that replicates the kernel's actual `dd` lifecycle so a regression here fails off-card too. Not a
merge blocker by itself - C1 is - but it is why C1 survived a green CPU suite.

## NITS

- N1. src/ds4/ds4_iq.cu:1977-1983 (`mma_min`): a non-numeric or "0" env value becomes 8, not 1 - REPORT §1's "clamped
  >= 1" is loose. The behaviour matches the reference exactly (engines/qfn/src/kernels/cuda/iq_kernels.cu:4706-4709,
  `v >= 1 ? v : 8`), so this is house-consistent; worth a wording fix in the report or a comment, nothing more.
- N2. src/ds4/ds4_iq.cu:2003-2005 (`mma_note`): the one-shot `static bool done` is a plain bool - two host threads
  firing the branch simultaneously could both pass the check and print the line twice (benign: a duplicate stderr
  line, no corruption). Identical to the reference's pattern (engines/qfn/src/kernels/cuda/iq_kernels.cu:4731-4733),
  noted for completeness only.
- N3. src/ds4/ds4_iq.cu:2453, 2477: `g_mma_taken` counts a dispatch that PASSED the gate, even when every group in
  it is below the threshold (the mma kernel then launches and every group returns at src/ds4/ds4_iq.cu:1221). So
  `sm75_mma_taken() > 0` proves the launch, not that a group ran on tensor cores - REPORT §1's "the counter proves the
  mma path took a launch" is accurate as written; the stderr line (src/ds4/ds4_iq.cu:2003-2016) and the GPU test's
  20/8-entry groups are the proof a group fired. The engine A/B's "witness" reading should keep this in mind.
- N4. src/ds4/ds4_iq.cu:1217 (`if ((int) blockIdx.y >= groups) return;`) is dead - both dispatch sites set grid.y =
  groups (src/ds4/ds4_iq.cu:2449, 2473). Harmless; a belt-and-braces check, consistent with the file's style.
- N5. CMakeLists.txt:1251-1259 registers ds4_iq_mma_test inside the `if(MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP)` test
  guard (CMakeLists.txt:1066-1284); under a HIP configure a by-name build would compile a CUDA-specific test
  (cuda_runtime.h, the device probe at tests/ds4_iq_mma_test.cu:453-463) against ds4_iq.cu with the mma branch
  compiled out (src/ds4/ds4_iq.cu:1153). EXCLUDE_FROM_ALL and built by name only, and the neighbouring
  ds4_multi_attn_test has the same shape - noted, not actionable.

## Verified clean (the brief's checklist)

- **Feature OFF unchanged**: `mma_on` (src/ds4/ds4_iq.cu:1967-1975) defaults off - `g_mma_set` starts at -1
  (src/ds4/ds4_iq.cu:65) and the env read is set-and-not-"0"-leading, byte-identical semantics to Qwen4's env_on
  (engines/qfn/include/strata/program/short_reads.hpp:16); `mma_fits` (src/ds4/ds4_iq.cu:2018-2029) returns false at
  its first check with no CUDA call and no side effect; the dp4a skip guards (src/ds4/ds4_iq.cu:994, 1098 - in the
  shared kernel body, persistent variants included) are inert while `Args::mma_min` is 0 (src/ds4/ds4_iq.cuh:79-81),
  and the only Args construction in the tree is `iq::Args{}` (src/ds4/ds4_gguf.cu:1724), so the new field cannot
  disturb any caller. The dp4a kernels, their call sites and their bits are untouched when the switch is off; the
  small-group bit-exactness check in the GPU test (tests/ds4_iq_mma_test.cu:351-368) pins exactly this on the card.
- **Locks / threads / stdout**: no mutexes anywhere in the diff; the switch and counter are atomics with relaxed
  ordering (src/ds4/ds4_iq.cu:65-66, 2511-2512), `mma_device`'s per-device cache is an atomic array
  (src/ds4/ds4_iq.cu:1986-2001), the env-backed statics are function-local (thread-safe init); the only new output is
  the one-shot single-`fprintf` stderr line (src/ds4/ds4_iq.cu:2003-2016) - no line-interleaving window, the kernels
  print nothing (N2's duplicate-line race aside).
- **Generated files**: serve/qfn_engine.py is NOT in the diff (untouched). serve/env_switches.py (+2) is consistent
  with its generator: both names enter through the literal `std::getenv("SAGUARO_DS4_EXPERT_MMA")` /
  `..._MIN` sites added in the same diff (src/ds4/ds4_iq.cu:1970, 1974), which tools/gen_env_switch_table.py:29-30's
  `getenv("SAGUARO_...")` scan over src/ matches; docs/SETTINGS.md carries both names and tools/test_settings_doc.py's
  ENGINE_CHECKED lists them (the file-reading checks were not re-run here - the plan names no python modules - the
  static consistency is what the rule asks).
- **Tests that really exercise the change**: see M1 for the gap; for what they cover, ds4_sm75_mma_test was re-run
  (below) and its structure check is a true oracle (ggml's own dequantize_row_*, memcmp, 512000 values per type).
- **No paths outside the repo, no secrets**: the diff adds no filesystem access beyond the in-tree third_party/ggml
  include; both tests build their data in memory; no credentials, no absolute paths in any changed file.
- **Kernel wiring cross-checked against the staged kernels** (beyond C1): the GU A rows (`e >> 3` window / 0 plan,
  src/ds4/ds4_iq.cu:1236) match gate_up_kernel's `xr` (src/ds4/ds4_iq.cu:1005); the down A rows are the entry's own
  (`e`, src/ds4/ds4_iq.cu:1236) matching down_kernel's per-entry `hq`/`es` contract (src/ds4/ds4_iq.cu:1106,
  1126-1128) - 887ba5e648's fix is correct as described; the store layouts `h[en*n_ff+row]` / `part[en*n_embd+row]`
  (src/ds4/ds4_iq.cu:1312, 1315) match the staged kernels' (src/ds4/ds4_iq.cu:1059, 1135); `act_out<0>(gate, up, ...)`
  argument order (src/ds4/ds4_iq.cu:1313) matches (src/ds4/ds4_iq.cu:1062, with kRole0<0> = 0,
  src/ds4/ds4_iq.cu:851); the lane/fragment wiring is internally consistent (A row = entry via g, B row = the n0+g
  weight row via g, D cols 2t+j the output rows; offB/offS at src/ds4/ds4_iq.cu:1205-1216, stores at 1305-1317); the
  wave tail clones the last entry and masks stores by `e_abs >= m1` (src/ds4/ds4_iq.cu:1230, 1305-1306) with no OOB
  read; the mma PTX is guarded to `__CUDA_ARCH__ >= 750` with `__trap()` below (src/ds4/ds4_iq.cu:1169-1177,
  1321-1323), the host gate requires cc 7.5+ per device (src/ds4/ds4_iq.cu:1986-2001) and the six types / clamped
  SwiGLU / geometry divisibility (src/ds4/ds4_iq.cu:2018-2029 - all subsumed by k_whole's % 256 checks plus the
  stricter % 64 / % 128 here); HIP never takes the branch (compiled out, src/ds4/ds4_iq.cu:1153, 2444, 2469); Q2_K's
  `frag_q2k` `ld4` alignment matches the existing decode()'s contract on the same block bytes (src/ds4/ds4_iq.cu:398,
  142); the mma and dp4a kernels write disjoint entries (>= vs < min_rows) on one stream, so the two-launch mix has
  no overlap.
- **The plan's asks**: the type survey is correct - Qwen4's tiles decode {Q4_K 12, Q5_K 13, Q6_K 14, Q8_0 8}
  (engines/qfn/src/kernels/cuda/iq_kernels.cu:4710; engines/qfn/include/strata/kernels/sm75_mma.hpp:71), none of
  DeepSeek's six, so all six are new code here (REPORT §2); the GSQ scoping (IQ3_S / IQ1_M are qfn-engine quants,
  not this path) is a defensible reading of "GSQ: its types" and is documented; "log a line when it runs" exists
  (mma_note, with the capture state); "integer products exact, only the float scale order differs" is stated exactly
  (the header's EXACTNESS section) and bounded by the test; the expected gain is framed as the card's decision, not
  claimed; the CPU reference test per type and the GPU parity test (not run here) are both present.

## Checks run for this review (CPU-only, nothing that touches a GPU)

- `scratch/build-sm75-mma/ds4_sm75_mma_test` (the plan's CPU reference test; ninja dry-run: "no work to do", the
  binary postdates the last source edit): **rc 0** - structure + fragments + exactness 0 differ everywhere
  (512000 / 128000 / 9280 per type x 6), tolerance 0 of 480 exceed, worst |mma - canon| / T = 8.55e-08 - matching
  REPORT §3 exactly.
- `scratch/build-sm75-mma/ds4_iq_host_test`: **rc 0, ALL OK (0 failed)** - decode() still pinned against ggml after
  the ds4_iq.cu changes (the regression the branch's kernel work could have broken).
- Build state (not re-run - the cache's MAYA_GGML_DIR names an out-of-tree path, left untouched per the rules):
  scratch/build-sm75-mma's maya-ds4 ds4_iq.cu.o (14:23) and ds4_iq_mma_test (14:33) postdate the last source edit
  (src/ds4/ds4_iq.cu, 13:45), consistent with REPORT §3's clean nvcc 13.1 sm_75 build (631/631) and with
  ds4_iq_mma_test "builds and links, not run".
- scratch/review-dd-demo.cpp (this review's demonstration of C1, CPU-only, built against the in-tree header and the
  build tree's libggml-base.a): per-chunk vs kernel-style vs the double reference, numbers under C1.

## The GPU tests owed (NOT run here - the no-GPU rule; the manager's list, per REPORT §4-5)

1. `ds4_iq_mma_test` on a T4 (built by name) - after the C1 fix this is the gate that proves the kernel; as it
   stands it would FAIL on the down (and likely gate/up) checks for the reason in C1 - that failure is the fix's
   acceptance test, not a test bug.
2. The `ds4_gguf_test` suite with the switch on and off (both directions).
3. The engine A/B (2 and 4 chats, drafting on, off/on) with the stderr witness - reading `sm75_mma_taken` per N3.
4. The persistent-grid mix on an 8.x card (the skip guards are compiled, never run), and a graph-capture run.

## Bottom line

The port is careful work - the header's arithmetic is genuinely pinned against ggml, the host gate, the skip guards,
the docs and the switch table are all consistent with the house patterns, and the feature-off paths are provably
untouched. But the one piece of the reference that makes the mma loop correct - the per-chunk `dd` reset - was dropped
in the port, the comment still claims it is there, and the CPU suite's "kernel's partition" modelling cannot see it.
Fix C1 (a two-line reset mirroring engines/qfn/src/kernels/cuda/iq_kernels.cu:4943-4944), re-run the two CPU tests,
and hand the card load to the manager with ds4_iq_mma_test as the acceptance gate.
