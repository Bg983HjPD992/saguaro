# REVIEW-RESULT - sm61-grp-kl-gap

VERDICT: MERGE-WITH-NITS

Reviewed `git diff fceb529710a22141984b5fcaa10175f8db3470a3..HEAD` (2 commits: 29a2e0e392 the CPU reference test
engines/qfn/tests/core/sm61_grp_math_test.cpp + its engines/qfn/CMakeLists.txt registration, 223abca841
REPORT-sm61-grp-kl-gap.md; 3 files, +796/-0) against PLAN-sm61-grp-kl-gap.md and REPORT-sm61-grp-kl-gap.md. No code was
edited; this file is the only write. No GPU of any kind was touched (no CUDA/HIP test binary, no engine, no
nvidia-smi; no nvcc or ROCm on this box); every check below is CPU-only, run one at a time. The diff is sound: the test
is a faithful transcription of both kernels' math - I re-verified every transcribed expression line for line against
the real sources (below) - it builds warning-free under the project's own flags at both C++17 and C++20, runs with 0
failures, and reproduces all eight of the REPORT's relative-L1 numbers exactly; the feature-OFF path is untouched (the
diff adds no runtime code, serve/qfn_engine.py and every generated file are out of the diff); the REPORT's card
figures trace to ref/kl-compare.txt digit for digit and its citations check out at HEAD. The plan's question ("find
EVERY difference in what is computed") is answered with one difference - the summation order - and the honest caveat
that the amplification story is argued, not measured on the device: the GPU parity test that settles it has never been
run and is listed for the manager below. Five NITs, all documentation-level (stale line anchors in the test's comments,
two overstatements of the test's scope/fidelity, one wrong side-comment, one strict-aliasing note); no correctness
finding, nothing blocking.

## Findings

### NIT-1 - the test's source anchors for iq_kernels.cu are stale at four places (content faithful, line numbers off)

- engines/qfn/tests/core/sm61_grp_math_test.cpp:241 cites "row_dot (iq_kernels.cu:846-855) ... warp_sum
  (:838-844)". At HEAD row_dot is iq_kernels.cu:831-840 and warp_sum :820-828; :846-855 is mmvq_kernel.
- sm61_grp_math_test.cpp:89 cites k_scale_min at "iq_kernels.cu:394-405"; the function is at :392-402.
- sm61_grp_math_test.cpp:135 cites vec_dot_q5_K_q8_1_impl_vmmq at ":369-393"; it ends at :390.
- sm61_grp_math_test.cpp:81 cites get_int_b2/get_int_b4 at ":50-54"; get_int_b2 is :50-55 and get_int_b4 :56.

The transcribed code itself matches the real sources at every one of these (verified expression for expression, below),
so nothing is wrong with the test - only its comments would send a reader to the wrong lines. The other anchors I
checked are exact (vec_dot_q4_K_q8_1_impl_vmmq :352-368, vec_dot_q4_K_q8_1 :403-426, vec_dot_q5_K_q8_1 :427-454,
vec_dot_q6_K :563-594, vec_dot_q8_0 :595-604, Fmt :769-783, kSm61GrpBlk sm61_expert_grp.cuh:32, kernel :35-177,
staging :63-70, reduction :169-170).

### NIT-2 - REPORT §3 overstates the test's scope: output indexing is not in the test

REPORT-sm61-grp-kl-gap.md:55-57 lists among the test's transcriptions "the W-lane xor reduction :170, the gate/up and
down output indexing :171-174". The committed test does not transcribe the output indexing: sm61_grp_row
(sm61_grp_math_test.cpp:266-387) returns the row's dot product and run_type (:528-565) compares per-row values; no
output-array indexing appears anywhere in the file. The source-reading claim in REPORT §4's split row is itself
correct (sm61_expert_grp.cuh:171-174 vs native_gu_kernel's write iq_kernels.cu:2052-2053 and the down write
iq_kernels.cu:2314), but it is reading-level only - the device-level check of output indexing is the parity test,
which has never run. Worth one clause in §3 so the test's coverage is not over-read.

### NIT-3 - the test's "ROW is a 16-byte multiple" side-comment is false for Q6_K down

sm61_grp_math_test.cpp:263-264: "every ROW for these types and shapes is a 16-byte multiple, so the alignment `odd`
sees is the same for every sub". For Q6_K down, ROW = 2 * kSm61GrpBlk<14> = 420, and 420 % 16 = 4 (sm61_expert_grp.cuh:40,
:75, :79). Harmless for the test's result - it models sub = 0, whose `bo`/`odd` the test reproduces exactly
(sm61_grp_math_test.cpp:294, :297) - and the kernel's per-row `odd` varying with sub is correct behaviour (each row is
parsed at its own bit offset; I checked the Q6_K/Q8_0 funnel reads stay inside the row image for every sub of the
covered shapes, including the last row of the image). But the comment's claim is wrong as stated, and a future reader
could lean on it.

### NIT-4 - the quantizer transcription is sequential where the device is a butterfly (harmless, comment slightly overstates)

quantize_q8_1_row (sm61_grp_math_test.cpp:391-418) computes amax/sum with a sequential fmax/sum over the 32 values;
the device's q8_1_store (iq_kernels.cu:2911-2923) reduces them with the 32-lane xor butterfly - different rounding of
the block scale/sum. This cannot move the test's conclusion (both kernels consume the identical stored q8_1 blocks,
and the exact reference reads the stored fp16 d and int8 codes, so the quantizer's own rounding is common-mode), and
the clamp/roundf/±127/ds arithmetic does match q8_1_finite.hpp's q8_1_finite/q8_1_quant/q8_1_ds exactly. But the
header comment (sm61_grp_math_test.cpp:6-8, and REPORT §3's "the kernel's own q8_1_store arithmetic") implies a
fidelity the reduction order does not have. One clause would fix it.

### NIT-5 - strict-aliasing reinterpret_casts in the GRP branches (no action)

The GRP branches load uint8_t/uint32 storage through reinterpret_cast (sm61_grp_math_test.cpp:298-299, :317, :321,
:332 and the block_q4_K/q5_K casts at :334, :355), technically UB but the universal CUDA idiom - the kernel itself
does the same on shared memory (sm61_expert_grp.cuh:76, :80-81, :107, :122). GCC -O2 handles it; both my builds are
clean. Recorded so nobody re-litigates it.

### INFO-1 - the REPORT's /tmp disclosure (REPORT:197-200)

An earlier session wrote seven lines of in-repo source to /tmp/x (outside the repo) and left the file in place.
Disclosed, in-repo content only, no secret; I did not touch it and did not verify its presence. Recorded for the
manager's log; the constraints' own remedy (further /tmp contact to delete) was correctly not taken.

### INFO-2 - two unverifiable-from-here / trivial report statements

REPORT:193-194's "force-added past the shared info/exclude" cannot be checked from inside this worktree (the gitdir's
exclude lives outside it; both files are committed and tracked either way, so it is moot). REPORT §2's
"up_off = n_ff * gu_row, down_off = 2 * n_ff * gu_row, iq_kernels.cu:5256" puts up_off one line early (it is at
:5255, down_off at :5256). No impact.

## What I verified (the basis of the verdict)

**The test really exercises the change** - the plan's method ("transcribe both paths' per-row math and compare per
quant type") is implemented faithfully. Line-for-line re-verification at HEAD:

- GRP path vs engines/qfn/src/kernels/cuda/sm61_expert_grp.cuh: staging sm61_grp_math_test.cpp:278-288 vs
  sm61_expert_grp.cuh:63-70 (tid < NH, p = qs + 4*(tid&1), s_d = __low2float(xb->ds) via ds32()'s first-4-bytes read,
  s_b's dp4a-with-0x01010101 chain); Q6_K :296-318 vs :77-102 (h/c/q/odd, base/lp/hp word indices, the 64-bit shift
  funnel in place of __funnelshift_r, the a0/a1 nibble-or-qh masks, `a0 -= s_b[h0] << 5`, sc at bb+192+8h+2c+q with
  sc[0]/sc[4], d at bb+208); Q8_0 :319-332 vs :103-122 (o = bo + 34*(k&7), odd = ((o+2)&2)<<3, the `j == 7 && !odd`
  guard, s_d[2*k]); Q4_K :333-352 vs :123-143 and Q5_K :353-376 vs :144-166 (p/q, lw/hw word indices, the Q5_K
  `(vh << 4) & 0x10101010` / `(vh << 3) & 0x10101010` pair - identical in both files, my first reading conflated the
  Q6_K masks and is corrected here - k_scale_min at 2*p, __half22float2(b->dm) via h22f2(ds32(b)), the dm.x/s_b term);
  the W-lane xor reduction :381-385 vs :169-170; kSm61GrpBlk test:117 vs :32; the launch declines (tail_off, shape,
  cc, down_off % 16) sm61_expert_grp.cuh:208-209 as REPORT §4 states.
- Default path vs engines/qfn/src/kernels/cuda/iq_kernels.cu: FmtT test:111-115 vs Fmt<12/13/14/8> :768-783
  (qk/ipb/step identical); row_dot test:242-260 vs :831-840 + warp_sum :820-828 (32-lane k-stride, kbx/ipb,
  iqs = step*(k%ipb), x + kbx*(qk/32), the 16..1 xor tree simulated with the per-level snapshot the butterfly needs);
  the per-warp-one-row structure of native_gu_kernel :2025-2056 (row_dot called with lane, one row per warp);
  vec_dot_q4_K/q5_K/q6_K/q8_0 test:121-233 vs :352-368/:369-390/:403-426/:427-454/:563-594/:595-604 - every mask,
  shift, dp4a chain order (including Q4_K's u[2i+1]-first vs Q5_K's u[2i]-first dot nesting), k_scale_min
  (test:90-100 vs :392-402 verbatim) and get_int_b2/b4 (test:82-87 vs :50-56, the LE 16-bit-pair load equal to the
  4-byte load) match; the dispatch claims of REPORT §2 check out: kq_type includes 8 (:872), kq_split_on reads
  SAGUARO_KQ_SPLIT not SAGUARO_MMQ_KQ (:874), the split_off branch runs native_gu_kernel/native_down_kernel
  (:4669-4670, :4759-4760), the GRP heads sit ahead of every other gate (:4654, :4748), gu_nt512 is default-off off
  cc 12.0/8.9 hence off on sm_61 (:3975-3990), up_off/down_off at :5255-5256.
- Quantizer vs include/strata/kernels/q8_1_finite.hpp: q8_1_finite's >65504 copysign clamp, q8_1_quant's
  amax == 0 -> 0 / roundf / ±127 clamp, q8_1_ds's both-halves clamp - all matched (test:391-418); the block structs
  and the union-naming note (test:67-75) match third_party/ggml/ggml-common.h:251-269/:327-356/:362-368 and the
  GGML_COMMON_DECL_CPP `data` vs CUDA-anonymous-union macros at :13-22/:35-48.
- The test's exact reference layout agrees with both kernels' extraction layouts at ~1e-7 for all four types - the
  triple agreement (grp ≈ def ≈ exact) is the evidence that no pairing/term differs; a wrong layout would sit at
  O(0.1..1) and fail the 3e-3 bound.

**Run results (the plan's named module, CPU-only, one at a time).** Built with the project's own flags -
`g++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra -Werror` and the same at `-std=c++20` (the project standard,
engines/qfn/CMakeLists.txt:72) - zero warnings, both binaries (scratch/review_grp_math17, scratch/review_grp_math20);
both run exit 0, "0 failures". All eight relative-L1 numbers reproduce the REPORT §3 table exactly (Q4_K GU
8.484e-08 / down 1.236e-07, Q5_K GU 1.242e-07 / down 1.154e-07, Q6_K GU 1.232e-07 / down 6.087e-08, Q8_0 GU
1.286e-07 / down 1.039e-07; n = 36 = 12 rows x 3 tokens per type/half). The REPORT's scratch/extract corroboration
artifacts are present and consistent (grp_kloop.inc carries the verbatim `(vh << 3) & 0x10101010u` line); uncommitted
as stated - my verdict does not rest on them, since I verified the transcription directly.

**CMake registration.** engines/qfn/CMakeLists.txt:2292-2305: under SAGUARO_NATIVE_EXPERTS -> SAGUARO_BUILD_TESTS
(:2277) beside df2_head_q4_test/dequant_q5_1_test, include dirs engines/qfn/include + engines/qfn/third_party/ggml
(both exist, header-only), strata_warnings (:401-415, -Wall -Wextra, -Werror under SAGUARO_WERROR), -ffp-contract=off
per source, add_test name unique in the tree, no GPU/runtime dependency - it runs anywhere the suite builds.

**Feature OFF unchanged / locks / threads / stdout / generated files.** The diff adds no runtime code: no engine
path, no switch, no log line. serve/qfn_engine.py and every generated file are out of the diff (name-only list: the
REPORT, CMakeLists.txt, the test). The test is single-threaded, takes no locks, prints only its own lines from its own
process - no interleaving surface. git diff --check clean. Commits 29a2e0e392 / 223abca841 each name their files,
carry no Co-Authored-By/Claude-Session/Assisted-by trailers (grep count 0), and their messages match the content.

**The REPORT's card-side citations.** ref/kl-compare.txt matches REPORT §1 digit for digit (base-vs-base KL 0.000000 /
top-1 100.00% / 0 flips; base-vs-GRP mean KL 0.051477, p99 0.98145, max 12.4722, top-1 94.63%, 332 flips, confident
98.17%, PPL -0.18%, first-token KL 0.035887, 6178 positions, FAIL). ref/cfg-grp1.json carries
SAGUARO_SM61_EXPERT_GRP=1 (:54). tools/qfn/kl.py:26's RULE is the pass rule §7.2 states (mean KL 0.01 / top-1 0.98 /
confident 0.995 / conf_gap 0.5 / PPL +0.5% / first-token 0.01) and --env is applied last (:195-199), so the base arm's
override works as described. The parity-test citations hold: sm61_expert_grp_parity.cpp:16-19's requantisation
rationale quoted verbatim; the ctest fixtures at CMakeLists.txt:1496-1501 order the dump arm (env =0) before the check
arm (env =1); "32 tolerance cases, 14 exercising Q8_0 in at least one half" is right for the default build
(SAGUARO_Q6K_EXPERTS ON, CMakeLists.txt:105 - the types list sm61_expert_grp_parity.cpp:351-355 carries 14 under that
define: 4x4x2 = 32, and 16 - 3x3 = 7 per plan carry type 8). The §5 decision rule and the §6 source-level exclusions
(sync structure at sm61_expert_grp.cuh:52/:62/:71, the Q8_0 guard at :115, the ~37 KB shared estimate for Q8_0 GU)
are consistent with the sources as read; §5's honesty about what a CPU mirror cannot exclude (a GPU-only execution
effect) is the right caveat and the parity run is correctly named as the decider.

## GPU tests owed to the manager (none run here)

1. **The settling test - REPORT §7.1**: `ctest --test-dir <build> -R sm61_expert_grp -V` on the P40 (cc 6.1), both
   arms (the fixtures order them). Read the per-case relative L1 against REPORT §5's decision rule: ~1e-7..1e-3
   confirms amplified re-ordering (no bug); O(1) names a GPU-only extraction bug (first suspects per v2 REPORT §5.3:
   the Q8_0 `(o + 2) >> 2` / `odd` block indexing and the `s_d[2 * k]` scale). 32 tolerance cases + 2 bitwise cases
   under the default SAGUARO_Q6K_EXPERTS=ON.
2. **The KL confirmation flow - REPORT §7.2** (kl.py build once, the two run arms with the session-folder caveat,
   compare), if card-level KL evidence is wanted beyond the parity test.
3. Carried over from the v2 review, unchanged: the sm_61 CUDA compile of the kernel (no nvcc on this box) and the
   P40 load matrix.

## Constraints observed

No GPU of any kind was touched (no CUDA/HIP test binary, no engine, no nvidia-smi; no nvcc or ROCm on this box). The
plan's named test module built and ran CPU-only, one at a time, under scratch/ (scratch/review_grp_math17,
scratch/review_grp_math20; the coder's scratch/extract and prior binaries left in place). Relative paths only; no cd,
no git stash, no pkill/pgrep; no sub-agents; no questions asked. REVIEW-RESULT.md the only file written and committed
(named path, the house way); no code edited; no GPU tests run.