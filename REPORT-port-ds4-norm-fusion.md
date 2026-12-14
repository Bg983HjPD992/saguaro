# REPORT-port-ds4-norm-fusion

Task: port-ds4-norm-fusion (1.3.10 follow-up, Ken 12-14). Base: saguaro/q1-int-1310a (= 1.3.10-beta.1).
Item: **I4 - the DS4 HC rms_norm + mixes GEMM fusion** (ik_llama #3088 15145d4fa3d4, #3089 b8ca6dabb7fb,
#3135 a56174ce2ad2), the first and only item of PLAN-port-ds4-norm-fusion.md.
Run date: 2026-12-14. Worktree: saguaro/q1-port-ds4-norm-fusion. CPU-only, no GPU touched.

## Verdict

**DOES-NOT-APPLY - ALREADY-HAVE.** The fusion the item describes - the HC rms_norm folded into the small
mixes GEMM, one pass over the input, a fixed-order deterministic reduce, default-on for the decode/verify
window - is already in the tree, and it is the **default** decode path, not an opt-in. The source report's
"NO counterpart" finding is incorrect: it searched for upstream's function names (`rms_norm_mul` / `rms_mm` /
`norm_mul_mat`), found zero hits, and concluded the fusion was absent - but our counterpart carries the name
`hc_mix`. No code was written (plan: "if we already have it ... no code").

The source report was copied into the worktree first per the plan
(`git show 0a22a7d0aa:REPORT-up-forks-1213.md > scratch/REPORT-up-forks-1213.md`; scratch/ is gitignored, so
the copy is not committed). Its full I4 section is at its lines 207 and 275-281.

## What the item asks for, and where we already have it

Upstream (ik_llama) fuses the HC rms_norm with the small mixes GEMM:
`k_rms_norm_mul_mat_partial` computes split-K partial products + the sum-of-squares in ONE pass over x (the
norm has no weight, so `W*(x/r) = (W*x)/r`); `k_rms_norm_mul_mat_final` does a fixed-order deterministic
reduce + scale; it is used for up to 32 rows (decode and verify batches); #3089 computes the HC pre-Sinkhorn
inside the fused kernel; #3135 makes it default-on; it is not bitwise identical to unfused (summation order).

Our counterpart - the same fusion under our name:

1. **The fused one-pass computation - `hc_mix_value` (src/ds4/ds4_kernels.cu:426-441).** For mix `m` of token
   `t` it accumulates, in ONE pass over `h`: `acc = h_t . fn[m]` (the mixes-GEMM dot product, the "W*x"
   partial) and `ss = sum(h_t^2)` (the sum-of-squares for the rms), reduces both with `block_sum`, and returns
   `acc * rsqrtf(ss/hcdim + eps)` = `(fn[m] . h) / rms(h)` = `fn @ rms_norm(h)`. This is exactly the upstream
   identity `W*(x/r) = (W*x)/r`: the mixes matrix `fn` is applied directly (the norm has no weight), so the rms
   folds out of the GEMM as a division by `rms(h)`. One pass over x, partial products + sum-of-squares together.

2. **The fixed-order deterministic reduce - `block_sum` (src/ds4/ds4_kernels.cu:156-172).** A per-warp
   butterfly (`warp_sum`, fixed `shfl_xor` order) then a fixed-order sum of the per-warp partials - no atomics,
   deterministic; this is upstream's "fixed-order deterministic reduce".

3. **The kernel and launcher - `hc_mix_kernel` / `hc_mix` (src/ds4/ds4_kernels.cu:442-449 and 4473-4475).**
   One block per (mix, token), grid `(n_mix, T)`; `hc_mix()` launches it. The mixes GEMM + rms_norm in a single
   launch.

4. **It is the DEFAULT decode path (src/ds4/ds4_model.cu).** In `layer()`:
   - ds4_model.cu:27885 - the default branch calls `hc_mix(...)` (the fused kernel) when neither extra-fusion
     switch is on;
   - ds4_model.cu:27880 / 27882 - the opt-in `hc_msn` / `hc_mix_split` branches ALSO compute the mixes with the
     same fused `hc_mix_value` (ds4_kernels.cu:544 for `hc_mix_split_kernel`; ds4_kernels.cu:690/:727 for
     `hc_msn_kernel`, "four hc_mix blocks in one ... hc_mix_value's");
   - ds4_model.cu:27808 / 27816 - the ERNIE-5.5 layer path uses `hc_mix`; ds4_model.cu:27484 - the final head
     uses `hc_mix`.

   Every decode-window mixes GEMM is the fused kernel. The defaults take the 27885 branch: `hc_fuse = false`
   (ds4_model.cu:1814), `hc_msn_on = false` (ds4_model.cu:1831), `hc_ms = 0` so `hc_mix_split_on` is false
   (ds4_model.cu:2259, :2262-2264) - fused and default-on, matching #3135's default-on. (The opt-in fusions are
   "off by default ... with them off nothing changes", CHANGELOG.md:340-345; "opt-in until measured",
   ds4_model.cu:2257.)

5. **The row shape matches.** `kWin = 16` (src/ds4/ds4_kernels.cuh:22): decode is T=1 and the DSpark verify
   window is T <= kWin = 16 (ds4_model.cu:1825, "a DSpark verify window's"), inside upstream's "<=32 rows"
   target; the window kernels are written for "a window of T tokens (1 <= T <= kWin)" (ds4_kernels.cuh:1).

6. **The prompt/chunk path is correctly NOT fused.** `hc_mix_chunk` (src/ds4/ds4_model.cu:6976-6986) does
   `cublasSgemm` (the raw mixes GEMM) + a separate `hc_mix_scale` (ds4_kernels.cu:4107-4122), and is used only
   by `layer_chunk` (ds4_model.cu:21972; calls at 22015 / 22264) - the prompt/prefill chunk path. Upstream
   likewise fuses only the small-row (decode+verify) case, not the large-T prompt case, so this matches.

7. **The pre-Sinkhorn / Sinkhorn half (#3089) is also present.** The mixes (the pre-Sinkhorn values) come from
   the fused kernel; the opt-in `hc_mix_split` / `hc_msn` fuse the split (Sinkhorn) and the pre-norm on top
   (ds4_model.cu:1812-1831, 2253-2262). They are byte-compared against the unfused kernels at load
   (`hc_fuse_check`, ds4_model.cu:16127; `hc_msn_check`, ds4_model.cu:6043; the comment at ds4_kernels.cu:611-612
   "hc_fuse_check ... compares the two paths byte for byte"). CHANGELOG.md:342 already lists
   `SAGUARO_DS4_HC_MSN` as an existing DS4 decode-window one-launch fusion.

## Why the source report said "NO counterpart" (and why that is wrong)

REPORT-up-forks-1213.md reasons (its line 207):
- "zero hits for rms_norm_mul/rms_mm/norm_mul_mat in our tree" - true as a NAME search, but our fusion is named
  `hc_mix`, so the search could not find it;
- "our hc_fuse (ds4_model.cu:4581/:16249) fuses the HC combine chain, a different fusion" - true but beside the
  point: `hc_fuse` (DS4_HC_FUSE) fuses the split + pre-norm (`hc_split_pre_norm`), which is indeed a different
  fusion; it is not the mixes-GEMM fusion, and its presence does not bear on I4;
- "the sqrt-softplus router (ds4_model.cu:10) is unfused" - a separate observation about the MoE router, not the
  HC mixes GEMM; out of I4's scope.

The report examined the `ds4_model.cu` anchors (`hc_fuse`) but not the `ds4_kernels.cu` kernels, so it missed
`hc_mix_kernel` / `hc_mix_value`, which are precisely the rms_norm + mixes-GEMM fusion.

## The one real difference, and why it is not a port

Upstream splits the K dimension across blocks (`k_rms_norm_mul_mat_partial` produces split-K partial products,
`k_rms_norm_mul_mat_final` reduces them) to raise parallelism for the skinny `[n_mix x T]` output. Our
`hc_mix_kernel` instead gives each output (mix, token) one block that reduces the whole `hcd` with `block_sum`.
Both are fixed-order deterministic; the difference is the parallelization strategy, not the fusion, the
determinism, or the values' class. Whether the split-K shape is faster on our cards (T4 40 SM / P40 14 SM, where
`n_mix` blocks may under-fill the SMs at T=1) is a THROUGHPUT question only a card A/B can answer - a
performance-tuning follow-up, not the capability this item describes, and out of scope here (the plan's gate for
a port is a parity run, which presumes a missing fusion; there is none to parity-test against).

## What changed / files changed

None. No code was written (verdict DOES-NOT-APPLY; the plan: "if we already have it ... no code"). The only
file this run adds is this report. The copied source report lives in scratch/ (gitignored, not committed).

## Tests run and their results

None. The plan names no test module (run brief: "Run ONLY the test modules the plan names"), the verdict changes
no code, and the run is CPU-only with no GPU use. For reference, the tree's existing parity checks for the DS4 HC
fusions (`hc_fuse_check`, `hc_msn_check`, ds4_model.cu:16127 / 6043) run at model load ON the card, not
off-card, so there is nothing off-card to run here either.

## The card test owed

None for this task: there is no port to gate. The item's parity gate (greedy 8/8 identical) and tok/s A/B were
predicated on a missing fusion; the fusion is present and is the shipped default, so there is nothing new to
parity-test. If the manager later wants the split-K throughput variant (the one real difference above), that is a
separate GPU item, NOT owed by this run: A/B `hc_mix_kernel` vs a split-K mixes kernel on mangonel/paul (DS4),
arms = fused-mixes default vs split-K, shapes = decode T=1 and verify T<=kWin (<=16 rows), bar = greedy 8/8
identical plus a tok/s win; reject if parity fails.

## Open questions

1. Is the split-K parallelization of the mixes GEMM worth a GPU A/B on the <64-SM cards (T4/P40), where one block
   per (mix, token) may under-fill the SMs at T=1? (Performance only; the fusion and its determinism are already
   in place.) - Manager's call; not this task.
2. The source report's I4 verdict ("NO counterpart", "the strongest §3 port candidate") should be corrected in
   whatever tracks it, so the item is not re-queued as a missing-fusion port.
3. (Scope note) The sqrt-softplus MoE router being unfused is a separate observation from the source report,
   outside I4; if router fusion is ever pursued it is its own item.

## Run-brief constraints honored

No GPU used (no CUDA/HIP test binaries, no engine, no nvidia-smi load). Stayed inside the worktree - relative
paths only; the cited source report was read from THIS repo's git history via `git show`, not from the
out-of-tree /data/llm/saguaro-q1-up-forks-1213 path. No sub-agents. No questions asked. Scratch under scratch/.
No `git add -A` (the report is added by named path). No Co-Authored-By / Claude-Session / Assisted-by trailers.