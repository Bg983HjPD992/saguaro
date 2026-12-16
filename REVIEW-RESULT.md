# REVIEW-RESULT.md - re-review of aaf9e5805a..HEAD (ds4-sm75-expert-mma) after the fix commits

**VERDICT: MERGE** - the one critical bug this review raised (C1, the mma kernel's int32 accumulators never reset per
32-value chunk) is fixed correctly and in the reference's own shape; the medium finding (M1, the CPU test's claim) and
nit N1 are fixed; N2/N4/N5 are deliberately unchanged with reasons I accept; N3 needs no code change and is carried
into the manager's card list. The feature is off by default and the feature-off paths are untouched, so nothing in the
tree regresses either way. What remains is card time, not code: `ds4_iq_mma_test` is the acceptance gate for C1 and
its bounds must not be loosened.

Re-reviewed `git diff aaf9e5805a68cb598fca0620db7a5a79ad56b708..HEAD` (12 files, +2209/-1) against
PLAN-ds4-sm75-expert-mma.md, REPORT-ds4-sm75-expert-mma.md and FIX-REPORT.md. Read-only review: no code edited, no
commit but this file. CPU-only checks; nothing that touches a GPU was run (the rules); no path outside the worktree was
read, listed or written (the pre-existing scratch/build-sm75-mma cache names an out-of-tree MAYA_GGML_DIR - left
untouched; its in-tree artifacts were used read-only).

The fix commits since the first review (`0e5c106ecc`): `368fac8ae2` (C1), `1b411f8e12` (M1), `282381133c` (N1),
`97fabf7ebc` (FIX-REPORT.md). `git diff 0e5c106ecc..HEAD` is 3 files, +155/-3: FIX-REPORT.md (new), src/ds4/ds4_iq.cu
(+6/-1, the C1 reset and the mma_min comment), tests/ds4_sm75_mma_test.cpp (+12/-2, comment-only). No other file moved.

## C1 (CRITICAL) - FIXED, verified

src/ds4/ds4_iq.cu:1297-1298 now zeroes `dd[mi][t8][0][j]` and `dd[mi][t8][1][j]` immediately after
`sm75mma::step` consumes them (src/ds4/ds4_iq.cu:1294-1296), inside the `j` and `mi` loops of the chunk body.

Traced the lifecycle end to end, which is what the finding was about:

- the per-wave zeroing at src/ds4/ds4_iq.cu:1241-1250 still initialises all 8 `dd[mi][t8][ks][j]` before the chunk
  loop (src/ds4/ds4_iq.cu:1251), so chunk 0 starts from zero as before;
- inside the chunk loop, `mma8_s8` (src/ds4/ds4_iq.cu:1286) accumulates `D = A*B + D` into `dd[mi][t8][ks][0/1]`,
  `step` reads both k halves (src/ds4/ds4_iq.cu:1295), and the reset then clears both `ks` for that `(mi, t8, j)`;
- the `(mi, t8, j)` triple is visited exactly once per chunk (the `t8` loop at :1277, the `j` loop at :1288, the `mi`
  loop at :1293), so every one of the 8 accumulators is reset exactly once per chunk - no accumulator is left
  carrying, and none is reset twice;
- the float carry-over is untouched: `row_sum[mi][t8][j]` (src/ds4/ds4_iq.cu:1296) still folds each chunk's step in
  per lane in order, which is the header's EXACTNESS contract (src/ds4/ds4_sm75_mma.hpp:27-34) and what the CPU test's
  `mma_row` models.

This is the reference's Q8_0 arm's shape - engines/qfn/src/kernels/cuda/iq_kernels.cu:4943-4944 resets right after
`step_q8` at :4941, and the same pattern appears at :4878-4879 and :4954-4955 - so the port is now consistent with the
kernel it was ported from, and the declaration's "reset per chunk" comment (src/ds4/ds4_iq.cu:1240) is finally true.

The fix is inside the `#if defined(__CUDA_ARCH__) && __CUDA_ARCH__ >= 750` kernel body, so the host path and the
feature-off paths are unaffected by construction.

## M1 (MEDIUM) - FIXED (option a, the cheap one), verified

Comment-only, and it is the right option: the finding was that the claim was wrong, not that the test was weak.

- tests/ds4_sm75_mma_test.cpp:18-22 (the header's check-4 blurb) now says `mma_row` models the INTENDED per-chunk
  lifecycle and that the kernel's own accumulator handling / chunk loop is pinned only by
  tests/ds4_iq_mma_test.cu's card check;
- tests/ds4_sm75_mma_test.cpp:254-260 (`mma_row`'s doc comment) says the same, names the reset as the thing under test
  off-card, and records the persistent-dd regression's magnitude (~0.04 T at n_embd 5120) so the gap is on the record
  rather than implied away.

The test's arithmetic is unchanged, so its oracle value is unchanged: re-run below, rc 0, 0 differ everywhere, worst
8.55e-08.

## N1 (nit) - FIXED, verified

Comment-only, src/ds4/ds4_iq.cu:1979-1981: the clamp is now documented as the reference's (`v >= 1 ? v : 8`,
engines/qfn/src/kernels/cuda/iq_kernels.cu:4706-4709) with the behaviour spelled out - an unset, empty, non-numeric or
sub-1 `SAGUARO_DS4_EXPERT_MMA_MIN`, "0" included (which `atoi` reads as 0), falls back to the default 8, it does not
mean 1. The code is unchanged and correct; only REPORT's loose "clamped >= 1" wording was at fault, and FIX-REPORT.md
carries the correction.

## N2 / N4 / N5 - deliberately unchanged, accepted

- N2 (`mma_note`'s one-shot `static bool`, src/ds4/ds4_iq.cu:2003-2005): unchanged. The reference uses the same
  pattern (engines/qfn/src/kernels/cuda/iq_kernels.cu:4731-4733); the worst case is a duplicate stderr line, and the
  engine A/B reads that line as a witness, so matching the reference is worth more than the tidiness.
- N4 (the dead `blockIdx.y >= groups` check, src/ds4/ds4_iq.cu:1217): unchanged. Harmless belt-and-braces, consistent
  with the file's style; removing it would be churn.
- N5 (ds4_iq_mma_test registered inside the CUDA-or-HIP test guard, CMakeLists.txt:1251-1259): unchanged.
  EXCLUDE_FROM_ALL and built by name only, and the neighbouring ds4_multi_attn_test has the same shape.

## N3 - no code change, carried into the manager's list

`g_mma_taken` (src/ds4/ds4_iq.cu:2453, 2477) counts a dispatch that passed the gate even when every group in it is
below the threshold, so `sm75_mma_taken() > 0` proves the launch, not that a group ran on tensor cores. REPORT §1's
wording is accurate as written; the caveat is FIX-REPORT.md's and belongs on the manager's card list next to the
engine A/B, where the stderr witness is read.

## Re-verified clean (the brief's checklist, re-checked against the fix commits)

- **Feature OFF unchanged**: `mma_on` (src/ds4/ds4_iq.cu:1967-1975) still defaults off - `g_mma_set` starts at -1
  (src/ds4/ds4_iq.cu:65), the env read is set-and-not-"0"-leading, byte-identical semantics to Qwen4's env_on
  (engines/qfn/include/strata/program/short_reads.hpp:16); `mma_fits` (src/ds4/ds4_iq.cu:2018-2029) returns false at
  its first check with no CUDA call and no side effect; the dp4a skip guards (src/ds4/ds4_iq.cu:994, 1098) are inert
  while `Args::mma_min` is 0 (src/ds4/ds4_iq.cuh:79-81) and the only Args construction in the tree is `iq::Args{}`
  (src/ds4/ds4_gguf.cu:1724). The C1 fix is inside the mma kernel body, which the off path never launches.
- **Locks / threads / stdout**: the fix commits add no mutex, no lock and no atomic - `git diff 0e5c106ecc..HEAD`
  touches no synchronisation primitive at all. The atomics `g_mma_set` / `g_mma_taken` / `known[64]`
  (src/ds4/ds4_iq.cu:65-66, 1986-2001, 2511-2512) are from the original branch and were reviewed there; the only new
  output remains the one-shot single-`fprintf` stderr line (src/ds4/ds4_iq.cu:2003-2016), no interleaving window.
- **Generated files**: `serve/qfn_engine.py` is NOT in the diff at either review - untouched, as required.
  `serve/env_switches.py` (+2) is still consistent with its generator: both names enter through the literal
  `std::getenv("SAGUARO_DS4_EXPERT_MMA")` / `..._MIN` sites (src/ds4/ds4_iq.cu:1974, 1983), which
  tools/gen_env_switch_table.py's `getenv("SAGUARO_...")` scan over src/ matches; docs/SETTINGS.md carries both names
  and tools/test_settings_doc.py:85 lists them. The N1 commit changed only a comment above the getenv, so the scan is
  unaffected.
- **No paths outside the repo, no secrets**: the fix commits add no filesystem access, no credentials, no absolute
  paths; the only new files are FIX-REPORT.md and this review's scratch artifacts under scratch/.
- **The plan's asks**: unchanged from the first review and still met - the Qwen4 type survey (it decoded Q4_K / Q5_K /
  Q6_K / Q8_0, none of DeepSeek's six, all new here), the log line, the exactness statement, the gain framed as the
  card's decision, the CPU reference test per type and the GPU parity test both present.

## Checks run for this re-review (CPU-only, nothing that touches a GPU)

- `scratch/fix-c1/ds4_sm75_mma_test` (the plan's CPU reference test, rebuilt from source after the M1 comment change):
  **rc 0** - structure + fragments + exactness 0 differ everywhere (512000 / 128000 / 9280 per type x 6), tolerance 0
  of 480 exceed, worst |mma - canon| / T = 8.55e-08 - matching REPORT §3 and the first review's run. Log:
  scratch/review-rerun-ds4_sm75_mma_test.log.
- Compile evidence for the C1 fix, taken from the coder's artifacts rather than re-derived: scratch/fix-c1/ds4_iq.cu.o
  (maya-ds4's flags) and scratch/fix-c1/ds4_iq_mma_flavor.cu.o (ds4_iq_mma_test's MAYA_DS4_IQ_ONLY flags), both sm_75,
  rc 0, zero warnings, plus scratch/fix-c1/ds4_iq_n1.cu.o after the N1 comment. I did not re-run nvcc: the build tree's
  compile_commands.json has no ds4_iq entry (the rule lives in scratch/build-sm75-mma/build.ninja:4414) and its cache
  names an out-of-tree MAYA_GGML_DIR that the rules put off limits. The change is two integer stores in an existing
  loop body, so the compile risk is nil and the artifacts corroborate it.
- `ds4_iq_host_test` was NOT re-run: the plan names no such module, and the C1 fix sits inside a
  `#if defined(__CUDA_ARCH__) && __CUDA_ARCH__ >= 750` kernel body, so the host decode path it pins cannot be affected.
  The coder re-ran it (ALL OK) after the C1 commit.

## The GPU tests owed (NOT run here - the no-GPU rule; the manager's list)

1. `ds4_iq_mma_test` on a T4 (built by name) - **the acceptance gate for C1**. Its 1e-3 T down bound
   (tests/ds4_iq_mma_test.cu:423) and the gate/up bound (:397) were derived for the regrouping-only error (~1e-7 T
   measured) and must NOT be loosened: pre-fix the persistent-dd regression reads ~0.04 T off the reference at
   n_embd 5120, so a failure there is the bug, not the test. The small-group bit-exactness check
   (tests/ds4_iq_mma_test.cu:351-368) is what pins the feature-off path on the card.
2. The `ds4_gguf_test` suite with the switch on and off (both directions).
3. The engine A/B (2 and 4 chats, drafting on, off/on) with the stderr witness - reading `sm75_mma_taken` per N3.
4. The persistent-grid mix on an 8.x card (the skip guards are compiled, never run), and a graph-capture run.

## Bottom line

The critical finding was real and the fix is right: the two-line reset at src/ds4/ds4_iq.cu:1297-1298 restores the
reference's per-chunk accumulator lifecycle, every accumulator is reset exactly once per chunk, the float carry-over
and the feature-off paths are untouched, and the CPU suite still passes at 8.55e-08. The remaining risk is entirely
on-card and is exactly what the manager's list is for - run `ds4_iq_mma_test` first, with its bounds intact.