# FIX-REPORT.md - the REVIEW-RESULT.md findings, fixed

Scope: every FIX-FIRST (CRITICAL) finding and the cheap nits of REVIEW-RESULT.md (review of aaf9e5805a..HEAD against
PLAN-ds4-sm75-expert-mma.md), one commit per fix. CPU-only throughout - nothing that touches a GPU was run or built
beyond compiling the GPU code (the no-GPU rule); no path outside the worktree was read, listed or written (the
pre-existing scratch/build-sm75-mma cache's out-of-tree MAYA_GGML_DIR was left untouched; only its in-tree artifacts
were used, read-only, and every rebuild went to scratch/fix-c1/). Three commits:

- `368fac8ae2` - C1 (critical): the per-chunk `dd` reset in mma_kernel
- `1b411f8e12` - M1 (medium): the CPU test's "kernel's partition" claim made precise
- `282381133c` - N1 (nit): mma_min's clamp documented

## C1 (CRITICAL) - FIXED, commit 368fac8ae2

**Finding**: mma_kernel's int32 accumulators `dd` were never reset per 32-value chunk - zeroed once per wave before
the chunk loop (src/ds4/ds4_iq.cu:1241-1250) while `mma8_s8` accumulates D = A*B + D every chunk and the header's
per-chunk float step consumed the CUMULATIVE dots with each chunk's own scales, so every group past its first chunk
computed wrong sums (the review's CPU demo: 0.0377 T IQ2_XXS / 0.00648 T Q2_K at n_embd 5120, against the GPU test's
1e-3 T down bound; the port dropped the reference's reset).

**What changed**: src/ds4/ds4_iq.cu, inside mma_kernel's chunk loop - `dd[mi][t8][0][j] = 0; dd[mi][t8][1][j] = 0;`
right after each chunk's step consumes them, in the j/mi loops (src/ds4/ds4_iq.cu:1297-1298 after the fix) - exactly
the reference's Q8_0 arm's shape (engines/qfn/src/kernels/cuda/iq_kernels.cu:4943-4944, as the review suggested).
The next chunk's dots now start fresh; only the float step carries over, which is what the declaration's "reset per
chunk" comment, the header's EXACTNESS contract and the docs' row always claimed. The per-wave zeroing stays (the
first chunk still needs it). Two lines plus a comment; nothing else touched.

**Verification (CPU-only)**:

- Both nvcc flavors of src/ds4/ds4_iq.cu compile clean, sm_75, rc 0, zero warnings (nvcc 13.1): the maya-ds4 target's
  flags and the ds4_iq_mma_test target's MAYA_DS4_IQ_ONLY flags, with in-tree includes only (the build rules'
  out-of-tree ggml include dir turned out not to be needed by this file; objects under scratch/fix-c1/).
- ds4_sm75_mma_test (the plan's CPU reference test): rc 0 - 0 differ everywhere (512000 / 128000 / 9280 per type
  x 6), tolerance 0 of 480 exceed, worst |mma - canon| / T = 8.55e-08, matching REPORT §3. (It does not compile
  ds4_iq.cu, so the pre-built binary is a valid re-run; see M1 for the rebuilt-from-source run.)
- ds4_iq_host_test: rc 0, ALL OK (0 failed).
- The numeric proof of the fixed algorithm already exists in-tree twice over: the CPU test's per-chunk `mma_row`
  (8.55e-08 T) and the review's own demo (scratch/review-dd-demo.cpp: the per-chunk variant matches the double
  reference at 1.59e-08 / 3.88e-09 T where the persistent-dd variant was 0.0377 / 0.00648 T off).

**The card gate is owed, not run here** (the no-GPU rule): ds4_iq_mma_test on a T4, built by name. Its bounds
(tests/ds4_iq_mma_test.cu:397, 423 - 1e-2 T gate/up through SwiGLU, 1e-3 T down) were derived for the
regrouping-only error (~1e-7 T measured on the card-less CPU side) and **must NOT be loosened**: pre-fix the test
would fail the down check at ~0.04 T, post-fix it must pass at ~1e-7 T. That pass is this fix's acceptance test.

## M1 (MEDIUM) - FIXED (option a, the cheap one), commit 1b411f8e12

**Finding**: the CPU test's `mma_row` models the correct per-chunk algorithm, not the kernel's accumulator
lifecycle, so C1 survived a green CPU suite; the "the kernel's partition ... verbatim" claim (the test's header
comment, REPORT §1) overstates what the test pins.

**What changed**: tests/ds4_sm75_mma_test.cpp, comment-only, the review's option (a): `mma_row`'s doc comment now
states it models the INTENDED per-chunk lifecycle (fresh lo / hi / sl / sh per chunk, the step consuming only that
chunk's dots) and NOT the kernel's accumulator storage - the kernel's chunk loop and its per-chunk `dd` reset are
exercised off-card by nothing in this test and are pinned only by tests/ds4_iq_mma_test.cu's card check, with the
persistent-dd regression's magnitude (~0.04 T at n_embd 5120) on the record. The header's check-4 blurb carries the
same qualifier. Option (b) - a CPU variant replicating the kernel's `dd` lifecycle - was not taken: after C1 the
kernel's lifecycle IS the per-chunk lifecycle `mma_row` already models, so a second model would pin the same
arithmetic twice; what only the card can pin is the kernel's register/loop handling itself, and the review's own
word is that (a) closes the claim gap ("the gap is the claim, not the tests").

**Verification**: comment-only, but the test was rebuilt from source anyway (g++, the rule's flags, in-tree includes
only, linked against the build tree's in-tree libmaya_kernels_cpu.a / libggml-*.a, binary under scratch/fix-c1/)
and re-run: rc 0, 0 differ, worst 8.55e-08 - identical to the pre-built binary's run.

## N1 (nit) - FIXED, commit 282381133c

**Finding**: a non-numeric or "0" SAGUARO_DS4_EXPERT_MMA_MIN becomes 8, not 1 (atoi reads "0"/junk as 0; the clamp
`n >= 1 ? n : 8` maps it to the default); REPORT §1's "clamped >= 1" is loose wording.

**What changed**: src/ds4/ds4_iq.cu, mma_min's comment now says the clamp is the reference's
(engines/qfn/src/kernels/cuda/iq_kernels.cu:4706-4709, `v >= 1 ? v : 8`) and that an unset, empty, non-numeric or
sub-1 value - "0" included - falls back to 8, it does not mean 1. The code is unchanged: the behaviour matches the
reference exactly (the review: "house-consistent ... worth a wording fix ... nothing more"). This file is the
wording-fix record for REPORT §1's loose sentence (REPORT-ds4-sm75-expert-mma.md itself is left as written - it is
the branch's delivered report; the correction lives here and in the code comment).

**Verification**: comment-only; src/ds4/ds4_iq.cu recompiles clean sm_75 rc 0 (maya-ds4's flags).

## N2 (nit) - NOT changed, deliberately

**Finding**: mma_note's one-shot `static bool done` is a plain bool - two host threads firing the branch
simultaneously could print the stderr line twice (benign: a duplicate line, no corruption).

**Why not**: identical to the reference's pattern (engines/qfn/src/kernels/cuda/iq_kernels.cu:4731-4733) - the
review marks it "noted for completeness only". Diverging here (an atomic exchange) would buy nothing the reference
does not also tolerate, and the house rule on this branch has been to mirror the reference. Left as is.

## N3 (nit) - NO code change; carried into the manager's list

**Finding**: `g_mma_taken` counts a dispatch that PASSED the gate even when every group in it is below the
threshold, so `sm75_mma_taken() > 0` proves the launch, not that a group ran on tensor cores.

**Why not**: the review says REPORT §1's wording is "accurate as written" and the stderr line plus the GPU test's
20/8-entry groups are the proof a group fired - there is nothing to fix in the code, only a reading caveat for the
engine A/B's witness. The caveat is carried into the manager's list below (item 3).

## N4 (nit) - NOT changed, deliberately

**Finding**: `if ((int) blockIdx.y >= groups) return;` (src/ds4/ds4_iq.cu:1217-ish) is dead - both dispatch sites
set grid.y = groups.

**Why not**: the review calls it "harmless; a belt-and-braces check, consistent with the file's style" - removing
it would be a change with no benefit in a kernel the card test has not yet run. Left as is.

## N5 (nit) - NOT changed, deliberately

**Finding**: the ds4_iq_mma_test CMake block sits inside the CUDA-or-HIP test guard, so a HIP configure's
by-name build would compile a CUDA-specific test against a kernel with the mma branch compiled out.

**Why not**: the review says "noted, not actionable" - EXCLUDE_FROM_ALL and built by name only (the manager builds
it on the T4 with the CUDA toolkit, as REPORT §3-4 describe), and the neighbouring ds4_multi_attn_test has the
same shape. Changing the guard would diverge from the house pattern for no gain on this branch.

## Checks run for this fix (CPU-only; nothing that touches a GPU)

- nvcc 13.1 compile of src/ds4/ds4_iq.cu, sm_75, both flavors (maya-ds4's flags; ds4_iq_mma_test's
  MAYA_DS4_IQ_ONLY flags), in-tree includes only: rc 0, zero warnings, three times (post-C1, post-N1 twice).
  Objects under scratch/fix-c1/. No binary that runs on a card was built or run.
- scratch/build-sm75-mma/ds4_sm75_mma_test (pre-built): rc 0, 0 differ everywhere, 0 of 480 tolerance exceed,
  worst 8.55e-08 - matching REPORT §3 and the review's re-run.
- scratch/fix-c1/ds4_sm75_mma_test (rebuilt from source post-M1, in-tree includes only): rc 0, same numbers.
- scratch/build-sm75-mma/ds4_iq_host_test (pre-built): rc 0, ALL OK (0 failed).
- The build tree's cache (MAYA_GGML_DIR naming an out-of-tree path) was not re-configured and not used for any
  compile; no path outside the worktree was read, listed or written.

## The GPU tests owed to the manager (NOT run here - the no-GPU rule)

1. **ds4_iq_mma_test on a T4** (built by name, MAYA_DS4_IQ_ONLY) - THE acceptance gate for the C1 fix: post-fix
   the down check must pass within 1e-3 T and gate/up within 1e-2 T; pre-fix it would fail the down check at
   ~0.04 T. The bounds must NOT be loosened. Expect the one-shot stderr line on the first fire.
2. The ds4_gguf_test suite with SAGUARO_DS4_EXPERT_MMA on and off (both directions).
3. The engine A/B (2 and 4 chats, drafting on, off/on) with the stderr witness - reading `sm75_mma_taken` per N3:
   the counter proves the LAUNCH; the stderr line (and the test's 20/8-entry groups) are the proof a GROUP fired
   on tensor cores.
4. The persistent-grid mix on an 8.x card (the skip guards are compiled, never run), and a graph-capture run.

Nothing else in the tree changed: serve/qfn_engine.py untouched, the switch table and docs consistent (the review
verified them clean), the feature-off paths untouched (the C1 fix is inside the mma kernel's chunk loop, which only
runs with the switch on and a 7.5+ card).