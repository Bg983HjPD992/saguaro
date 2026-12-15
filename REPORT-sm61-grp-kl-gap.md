# REPORT-sm61-grp-kl-gap - why SAGUARO_SM61_EXPERT_GRP=1 moves Qwen4's logits, and the one test that settles it

Task: PLAN-sm61-grp-kl-gap.md. Base: `saguaro/q1-port-sm61-expert-grp-v2`. The card result to explain
(ref/kl-compare.txt, tools/qfn/kl.py, UD-Q4_K_XL, 6178 scored positions, a P40): base-vs-base KL 0.000000 / 100 %
top-1 (the path is bit-repeatable); base-vs-GRP mean KL 0.0515, p99 0.98, max 12.47, top-1 94.63 %, confident top-1
98.17 %, PPL -0.18 %, first-token KL 0.036 -> FAIL of kl.py's bar (mean KL < 0.01, top-1 >= 98 %, first-token KL <
0.01). A pure FP32 re-ordering of the same terms should give KL ~1e-6 and ~99.9 % top-1. No GPU was touched for this
report (no CUDA/HIP test binary, no engine, no nvidia-smi); every check below is CPU-only.

## 1. Verdict

The grouped dp4a kernel and the per-entry kernels it replaces compute the **same terms in a different summation
order - and nothing else differs**. A CPU reference test that transcribes both paths line for line and runs them side
by side on Qwen4's expert shape puts every quant type's grp-vs-default, default-vs-exact and grp-vs-exact relative L1
at ~1e-7, with **no type standing out** (§3-§4). An independent cross-check that `#include`s the verbatim line ranges
of both kernels reproduces the same eight numbers bit for bit, so the transcription is faithful. No kernel bug was
found; there is nothing to fix in the kernel.

The card's KL 0.0515 is therefore not a second computational difference. It is the ~1e-7 re-ordering **amplified** by
the fused expert call - the SwiGLU output is re-quantised to q8_1 between the gate/up and the down product, and a
last-bit gate/up difference flips a q8_1 code near a rounding boundary (the GPU parity test's own stated rationale,
sm61_expert_grp_parity.cpp:16-19) - and then compounded over the 41 layers and the teacher-forced tail. The flat PPL
(-0.18 %), the intact top-1 (94.63 %) and the reporter's 620-question set (1834 GRP vs 1830 base) are what subtle
divergence looks like; a gross extraction or indexing error would show as an O(1) relative L1 and would move PPL
(REPORT-port-sm61-expert-grp-v2.md §5.3). **The one measurement that would confirm this - the GPU parity test's
per-case relative L1 - has never been run on a card** (REVIEW-RESULT.md: "no GPU of any kind was touched";
§7 gives the command). Until it is, a GPU-only execution effect cannot be excluded from this box, though source
reading rules out the obvious candidates (§6).

## 2. The two paths, and that the comparison is apples-to-apples

Base arm (switch off) on a P40, for the four Qwen4 expert types (Q4_K 12, Q5_K 13, Q6_K 14, Q8_0 8):
`launch_gu` / `launch_down` take the `split_off` branch because `kq_type<TY> = (TY==12||TY==13||TY==14||TY==8)`
(iq_kernels.cu:872) and `kq_split_on()` reads `SAGUARO_KQ_SPLIT` (iq_kernels.cu:874) - **not** the card config's
`SAGUARO_MMQ_KQ=1`, which is a different switch - so `split_off<T>` is true and both halves run
`native_gu_kernel<T,256>` / `native_down_kernel<T,256>` (iq_kernels.cu:4669-4670, :4759-4760) -> `row_dot` ->
`Fmt<T>::dot` = `vec_dot_q4_K_q8_1` / `vec_dot_q5_K_q8_1` / `vec_dot_q6_K_q8_1` / `vec_dot_q8_0_q8_1`. `gu_nt512()`
is off on sm_61 and the S27 / multi-kernel staged paths are not reached for these types. So the base arm's math is the
`vec_dot_*` family for all four types, Q8_0 included.

GRP arm (switch on): the same two heads call `sm61_grp_launch<T,true/false>` first (iq_kernels.cu:4654, :4748), which
launches `sm61_grp_kernel<T, GU, W, RB>` (sm61_expert_grp.cuh:35-177) and returns, or declines and falls through to
the native kernel. The switch's only effect is this swap: routing, gating, the activation quantizer, the SwiGLU and
the requantisation are all upstream of it and shared. The launch passes the same `grp_ptr / grp_start / n_groups /
ent / x(hq) / L / output` pointers to both arms, and the group stride (`g = blockIdx.y; g += gridDim.y`), the entry
loop (`grp_start[g] .. grp_start[g+1]`), the row coverage (GRP `rows/RB` == native's `rows`) and the layout offsets
(`up_off = n_ff * gu_row`, `down_off = 2 * n_ff * gu_row`, iq_kernels.cu:5256; the GRP row window `r0 * ROW` with
`ROW == gu_row`) match the native kernels term for term.

## 3. The CPU reference test (the plan's per-type localiser)

`engines/qfn/tests/core/sm61_grp_math_test.cpp` (committed 29a2e0e392, registered in `engines/qfn/CMakeLists.txt`
beside `df2_head_q4_test` / `dequant_q5_1_test`). It transcribes, with the source anchors named in the file:

- the grouped kernel's math (sm61_expert_grp.cuh: the 16-byte staging :63-70, the W-lane k-loop's dp4a chains
  :74-168, the Q6_K `-32` offset `s_b << 5` :98-99, the Q4_K / Q5_K `k_scale_min` / `s_b` min terms :138-143 /
  :161-166, the W-lane xor reduction :170, the gate/up and down output indexing :171-174);
- the per-entry kernels' math it replaces (`native_gu_kernel` / `native_down_kernel` -> `row_dot` -> the `vec_dot_*`
  family, with `row_dot`'s 32-lane xor tree);
- the shared q8_1 activation quantizer (`q8_1_store`: amax/127, the finite clamp, `roundf`, the +-127 clamp,
  `ds = {d, sum}`);
- an exact float64 reference: the weights dequantised by the layout the `vec_dot` extraction implies (the nibble /
  scale / min / qh pairings), the activations the quantizer stores, the dot in double.

Run on Qwen4's expert shape (n_embd 2048, n_ff 512), Q4_K / Q5_K / Q6_K / Q8_0, gate/up and down rows. Both kernels'
float32 operation order is kept (the 32-lane and W-lane xor trees are simulated as they run on the device), so the
noise floor is the re-ordering itself; `-ffp-contract=off` keeps the host's FMA from moving it. Build and run:

    g++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra -Werror -I engines/qfn/include -I engines/qfn/third_party/ggml \
        engines/qfn/tests/core/sm61_grp_math_test.cpp -o scratch/sm61_grp_math_test && ./scratch/sm61_grp_math_test

Result on this box - **0 failures**; relative L1 per type (n = 36 rows each):

| type | half | grp-vs-def | def-vs-exact | grp-vs-exact |
|------|------|-----------:|-------------:|-------------:|
| Q4_K | gate/up | 8.484e-08 | 7.308e-08 | 6.684e-08 |
| Q4_K | down    | 1.236e-07 | 8.326e-08 | 9.802e-08 |
| Q5_K | gate/up | 1.242e-07 | 1.109e-07 | 7.540e-08 |
| Q5_K | down    | 1.154e-07 | 8.908e-08 | 7.253e-08 |
| Q6_K | gate/up | 1.232e-07 | 7.919e-08 | 1.004e-07 |
| Q6_K | down    | 6.087e-08 | 6.335e-08 | 5.641e-08 |
| Q8_0 | gate/up | 1.286e-07 | 8.943e-08 | 7.327e-08 |
| Q8_0 | down    | 1.039e-07 | 9.902e-08 | 6.579e-08 |

Every number is re-ordering noise on a 2048 / 512-term float32 dot (~1e-7); a wrong pairing or a skipped term is
O(0.1..1) and would stand out. None does. The test is self-contained (it links and runs with no library), clean under
the project's `-std=c++20 -Wall -Wextra -Werror`, and its CMake registration sets `-ffp-contract=off` per source and
links `strata_warnings` for the house warning flags.

**Corroboration (scratch, not committed).** `scratch/extract/` rebuilds the same comparison from the *verbatim* source:
sed-extracted line ranges of `iq_kernels.cu` and `sm61_expert_grp.cuh` are `#include`d over stubbed device intrinsics
(`__dp4a`, `__vsubss4`, `__shfl_xor_sync`, the block structs), so no hand transcription is involved. Re-run here, it
reproduces the eight numbers above **bit for bit** (Q4_K GU 8.484e-08 ... Q6_K down 6.087e-08). The hand transcription
is therefore faithful, and the two paths compute the same terms.

## 4. Every difference the plan names - found, and its expected size

| candidate (PLAN-sm61-grp-kl-gap.md) | verdict | expected size |
|---|---|---|
| activation quantisation (per-32 vs per-row scale, rounding) | identical - both arms read the same `block_q8_1` (per-32 scale `d`, int8 codes); the quantizer (`quantize_q8_1_rows` -> `q8_1_store`) is shared and upstream of the switch; each kernel reads the fp16 `d` and forms the activation sum from the int8 codes (GRP: `s_b` via dp4a :69; native: inside `vec_dot`) | 0 |
| skipped / merged terms | none - the test verifies all 2048 / 512 terms per row | 0 |
| a min / dmin term (Q4_K / Q5_K `k_scale_min`, Q6_K `-32` offset) | identical - `s_b` and the `aux` scale/min decode match `vec_dot` term for term | 0 |
| FP16 intermediates | none - both convert the fp16 `d` / `dm` to fp32 before accumulating; the accumulation is fp32 | 0 |
| a different expert routing / gating path | none - the switch swaps only the two kernels; routing / gating is upstream and shared | 0 |
| a wrong stride for one quant type | none - group stride, entry loop, row coverage and layout offsets (`up_off = n_ff*gu_row`, `down_off = 2*n_ff*gu_row`, `gu_row == ROW`) match the native kernels for all four types | 0 |
| the down-proj vs gate/up split | identical - GU input `x[ent[e]]`, output `o[e]`; down input `x[e]`, output `o[ent[e]]`, matching `native_gu_kernel` / `native_down_kernel` | 0 |
| the NVFP4 tail scale | native applies `s_gate / s_up / s_down` when `L.tail_off`; the GRP kernel does not - but `sm61_grp_launch` declines any `tail_off` layer (sm61_expert_grp.cuh:208), so the GRP kernel never runs where the scale would apply | 0 for covered shapes |
| **the summation order** | **different - the GRP kernel uses W-lane dp4a chains and a W-lane xor reduction; the native path uses `row_dot`'s 32-lane xor tree and a different term grouping** | **~1e-7 relative per row (measured, §3); ~1e-6 KL if it reached the logits unamplified** |

So the only computational difference is the summation order, and it is ~1e-7 per row.

## 5. Why the card's KL is 0.0515 and not ~1e-6 - and the caveat

The plan's ~1e-6 estimate assumes the re-ordering reaches the logits unamplified. It does not. The fused expert call
re-quantises the SwiGLU output to q8_1 between the two products (sm61_expert_grp_parity.cpp:16-19: "the fused call
requantizes the SwiGLU output to q8_1 between the two products, so a last-bit gate/up difference can flip a code").
A ~1e-7 gate/up difference flips a q8_1 code only where the value sits within ~1e-7 x 127 of a rounding boundary, but
each flip moves `hq` by a whole q8_1 step (~1/256 of the block range) and propagates through the down product. Over
41 layers, and over the teacher-forced tail, those amplified differences compound into the observed divergence:
first-token KL 0.036 (the whole 41-layer prompt pass), growing to p99 0.98 / max 12.47 in the tail, with 332 top-1
flips. The mean is dominated by that tail; most positions are far closer.

This is consistent with every other number on the card: PPL -0.18 % (the model's perplexity is untouched), top-1
94.63 % (the model still answers), confident top-1 98.17 %, and the reporter's 620-question set at 1834 GRP vs 1830
base (no degradation). A gross bug would not leave those intact.

**The caveat, stated plainly.** The parity test is the one instrument that measures the per-call expert-output
difference (GRP vs native) directly on the card, and it has never been run (REVIEW-RESULT.md; §5.3 of the v2 REPORT
lists `ctest -R sm61_expert_grp` on a P40 as owed). So this report can prove the math is identical and can argue the
gap is amplified re-ordering, but it cannot *measure* the amplification on the device, and it cannot exclude a
GPU-only execution effect (a race, an out-of-bounds read, an sm_61 codegen difference) that a CPU mirror is blind to.
§6 rules out the obvious candidates by source reading; §7 is the test that settles it. The decision rule:

- per-case relative L1 ~1e-7 .. 1e-3 -> the gap is amplified re-ordering. Expected for a non-bitwise switch; not a
  bug. The plan's ~1e-6 underestimates it because it does not carry the requantisation and 41-layer amplification, and
  the manager weighs it against the +15..+24 % decode gain (the sm_61 defaults table's own entry rule excludes a
  non-bitwise switch - v2 REPORT §6.5 - so `SAGUARO_SM61_EXPERT_GRP` stays opt-in either way).
- per-case relative L1 O(1) -> a GPU-only extraction / indexing bug. First suspects, per v2 REPORT §5.3: the Q8_0
  `(o + 2) >> 2` / `odd` block indexing and the `s_d[2 * k]` scale (the 14 Q8_0 tolerance cases gate that branch);
  the test prints the measured relative L1/L2 and the hq byte differences per case, so the failing type names itself.

## 6. GPU-only candidates ruled out by source reading (not by measurement)

- **Races.** The `__syncthreads` structure is correct: the group-stride sync (sm61_expert_grp.cuh:52) precedes the
  `s_w` overwrite, the entry sync (:62) precedes the `s_q / s_d / s_b` overwrite, and the sync at :71 precedes the
  compute. Every sync is reached uniformly by all threads of the block - `g`, `e`, `e0`, `e1` are block-uniform, and
  the `tid < NH` staging guard (:63) skips only the staging, never a sync - so there is no divergent `__syncthreads`.
- **Out-of-bounds shared reads.** All reads stay inside the RB-row image (`s_w` is `ROW * RB` bytes; the
  `static_assert ROW * RB % 16 == 0` holds). The Q8_0 `j == 7 && !odd ? 0u : lp[j+1]` guard (:115) bounds the
  last-word read; REVIEW-RESULT's q80_check confirmed no read past the image on exactly-sized 16-byte-aligned
  allocations for both shapes.
- **Codegen.** The 64-bit shift form (the port's HIP-safe replacement for `__funnelshift_r`) is exact for
  `odd in {0, 16}` (200000 cases, 0 fails, REVIEW-RESULT); `__dp4a` is exact integer arithmetic; every shared array
  is initialised before use (`s_w` by the copy, `s_q / s_d / s_b` by the staging), so there is no uninitialised read.
- **Launch.** `sm61_grp_launch`'s guards (shape, cc 6.1, `down_off % 16`) decline cleanly and fall through to the
  native kernel; the largest instantiation's static shared (~37 KB, Q8_0 gate/up) is inside the 48 KB limit; the grid
  covers every row exactly (`rows / RB` with `rows` a multiple of `RB` for the covered shape).

These are reading-level exclusions. The parity test is the measurement-level confirmation §7 asks for.

## 7. Card rerun commands (for the manager; none run here)

1. **The settling test - GPU parity on the P40 (cc 6.1), both arms.** This is the measurement that decides §5:

       ctest --test-dir <build> -R sm61_expert_grp -V

   It runs `sm61_expert_grp_parity_ref` (the dump arm, `SAGUARO_SM61_EXPERT_GRP=0`, written by the binary itself) then
   `sm61_expert_grp_parity` (the check arm, `=1`), the ctest fixtures ordering them (CMakeLists.txt:1496-1500). The
   check arm prints, per case, the measured relative L1 / L2 and the hq byte differences against the house 3e-2 bound.
   Read the per-case relative L1 against §5's decision rule. (The 32 tolerance cases are the 4 types x 4 types x 2
   plans; 14 exercise Q8_0 in at least one half. The declined-shape, uncovered-type and unaligned-base cases stay
   bitwise / zero-written.)

2. **KL confirmation - the existing flow** (`ref/cfg-grp1.json` already carries `SAGUARO_SM61_EXPERT_GRP=1`; kl.py
   applies `--env` last, so it overrides the config for the base arm - kl.py:195-199):

       python3 tools/qfn/kl.py build --out kl-set.json                                                  # once, CPU
       python3 tools/qfn/kl.py run --config ref/cfg-grp1.json --set kl-set.json --out run-grp0 --env SAGUARO_SM61_EXPERT_GRP=0
       python3 tools/qfn/kl.py run --config ref/cfg-grp1.json --set kl-set.json --out run-grp1
       python3 tools/qfn/kl.py compare run-grp0 run-grp1

   Caveat (v2 REPORT §5.5, the reporter's session-folder trap): empty the `--session-dir` before each load so neither
   arm reads the other's prompt state back. kl.py's `DROP_VALUE` / `FIXED` / `FIXED_ENV` already pin the
   determinism-sensitive arguments. The pass rule (kl.py:26) is mean KL < 0.01, top-1 >= 98 %, confident top-1 >=
   99.5 %, PPL <= base +0.5 %, first-token KL < 0.01; the current GRP arm fails all of them (ref/kl-compare.txt). If
   §7.1 confirms amplification, these failures are the expected cost of a non-bitwise switch, and §5's decision rule
   is the manager's to weigh.

## 8. Constraints observed, and one disclosure

No GPU of any kind was touched (no CUDA/HIP test binary, no engine, no nvidia-smi); no nvcc or ROCm on this box. No
sub-agents; no questions asked; relative paths only; no `git stash`, no `git add -A` (the test and its registration
were added by named path; this report is force-added past the shared `info/exclude`, the house way as the v1/v2
REPORTs were). The only files changed are `engines/qfn/tests/core/sm61_grp_math_test.cpp` (new),
`engines/qfn/CMakeLists.txt` (its registration) and this report.

**Disclosure.** During an earlier session's kernel-source reading, a malformed command wrote seven lines of in-repo
source to `/tmp/x` (`sed -n '50,56p' ... > /tmp/x`). The file was left in place - deleting it would mean further
contact with `/tmp`, which the constraints forbid - and is not touched again. It holds seven lines of this repository's
own CUDA source and no secret.