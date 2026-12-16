# REPORT-hc-fuse-solo-regress-2 - the switch-off diff, walked to its end: what is eliminated, what the -Xptxas -v comparison proved, and the one experiment that is left

## 0. Summary

Plan items 1-4 map to: item 1 (the enumeration) in section 2, item 2 (the cause) in section 3, item 3 (the fix) in
commit **6d64dabcd2** (section 4), item 4 (tests + the card check) in section 5. The honest headline: with the
switch off, the branch diff carries exactly two GPU-visible changes - the unconditional `r_acc_`/`r_cnt_` arena
carve (gated in regress-1, commit 174ca28c24; the manager's re-measurement showed it did **not** recover the 79 ->
39.5 tok/s solo halving) and the +320 B by-value `GrMulti` parameter block (this branch's 6d64dabcd2 removes it).
The new `nvcc -Xptxas -v` comparison in section 3 proves the parameter block changes **no read kernel's registers,
smem or occupancy** - it differs only in the constant-memory parameter block size. So after both commits the
switch-off window is byte-for-byte the base's, and **no mechanism inside the switch-off diff can explain a 2x,
solo-only regression**. The card check at this branch (section 5) is therefore the decisive experiment: if solo is
back to ~79, the cause was one of the two eliminated differences; if it still reads ~39.5, the cause is provably
outside the switch-off code path, and the next step is binary/build verification, not more source forensics.

## 1. What was measured (the plan's premise, and the two ./ref/ logs)

Clean builds, 4x T4 (CARD-BATCHES 12-15 22:24), Qwen4-35B-A3B UD-Q4_K_XL, `--spec 3 --mtp`, `--layer-split
11,22,33`, SAGUARO_HC_FUSE unset (and =1 alike - the fusion never engages on Qwen4 anyway, because `hc_q8` is
always on there, `src/core/native_dense.cpp:66`: `if (::strata::geo::kQwen4) return true;`, and the fused read refuses Q8
weights): base without the merge 79.1 tok/s solo; branch (+ regress-1's carve fix) 39.5 solo - exactly 2.0x, with
2/4-chat and 8K reads unchanged, identical drafting accepts (220 of 420) and identical graph-capture counts (208).
Logs: `ref/server-no-hcfuse-clean-base.log`, `ref/server-hcfuse-branch-clean-base.log` (both gitignored; cited by
path). Normalizing the two logs (`scratch/log-base-norm.txt`, `scratch/log-hcfuse-norm.txt`) and set-diffing them
leaves exactly one behavioral log-line difference: the branch log carries `staged decode: ACTIVE -
SAGUARO_KQL=3`, whose print lives only in the HEAD lineage's rdna-followup - a build-era artifact, not a behavior
change (KQL=3 is the Turing default since 24ee93d3bb, an ancestor of both). The window metric that matters:
launch-to-picks 20.5 -> 41.3 ms solo, but 22.9 -> 23.7 ms at 2-chat - the regression is inside the solo window,
and it is structural in magnitude (exactly 2x), which no sub-millisecond GPU effect can produce.

## 2. Item 1 - the diff, and every piece of it that runs with the switch off

`git diff saguaro/q1-int-1310d...saguaro/q1-qwen4-hc-fuse -- engines/qfn` is eight files: `docs/HC-FUSE-MAP.md`,
`CMakeLists.txt`, `include/strata/core/verify.hpp`, `include/strata/kernels/fused_gr.hpp`, `src/core/verify.cpp`,
`src/kernels/cuda/fused_gr.cu`, `src/kernels/hc_router_fuse_test.cpp`, `serve/env_switches.py`. Walked hunk by
hunk against the two logs:

- **Inert with the switch off (host- or capture-time only, or gated):** the docs file; the CMake changes (build
  ordering only); `env_switches.py` (env parse); `hc_router_fuse_test.cpp` (test-only); the `bf16_gemv.hpp` GEMV
  declarations and `<algorithm>` include (used only by `hc_router_fuse_check`, `fused_gr.cu:2880+`, whose first
  line returns when the switch is off); the moved `w_router` / `has_gate_l` / `nat` capture-time queries
  (`verify.cpp`: `hc_router_fuse_ok()` short-circuits on the env switch before any CUDA call); the KGEO dispatch
  and rdna-mall / sm61-grp / ds4-dspark / p40-sweep hunks in `fused_gr.cu` (their gates - `grp_wins`,
  `sm61_grp_precedence` - are false on this box and untouched by the merge's intent); `evict_batch_graph`
  (runs only on instantiate OOM; capture counts are identical, 208 = 208); `WeightTable::get` (no-op). The arena
  zero-doorbell line is byte-identical (76.2 MiB) and the staged-read lines identical.
- **Runs with the switch off (GPU-visible) - exactly two things, both now eliminated:**
  1. The merge's unconditional `r_acc_`/`r_cnt_` arena carve (`verify.cpp`, between `ids_` and `splitk_`): a
     16640 B shift of every buffer after `ids_` in the replayed window. Gated by regress-1's 174ca28c24
     (`verify.cpp:1118`: `if (strata::kernels::hc_router_fuse_enabled()) { ... }`). The manager's re-measurement
     at that commit still read 39.5 solo - so the arena was not the (whole) cause.
  2. The merge's five router fields at the tail of `FusedGrArgs` (`fused_gr.hpp`), growing the struct 40 B
     (216 -> measured pre-fix, 176 B post-fix) and the by-value `GrMulti` (8 entries) carried into every read
     kernel by 320 B. Removed by this branch's 6d64dabcd2 (section 4).

Everything else in the diff is either off-gated or capture-time host code with no launch or side effect - the
switch-off window's node list, kernel sources and arena were already the base's after 174ca28c24, and after
6d64dabcd2 its parameter block is too.

## 3. Item 2 - the cause: an honest negative result, and the comparison that settles regress-1 section 6.1

The plan asks for the cause with file:line. The enumeration leaves no candidate inside the switch-off path, and
the last one standing - the +320 B parameter block - is now measured to be inert:

- `nvcc -Xptxas -v` (nvcc 13.1, `-arch=sm_75`), `fused_gr_qwen4.cu` compiled pre-fix (`bf6f12b54d`, sources in
  `scratch/oldbuild/`, shadowed via `-I scratch/oldbuild`) vs post-fix (`6d64dabcd2`), compared kernel by kernel
  (`scratch/cmp_ptxas.py`, outputs `scratch/old_ptxas.txt` / `scratch/head_ptxas.txt`): **121 kernels on each
  side; 114 match by name; the 7 that do not are all `gr_up_router_kernel`**, whose signature changed
  (`GrMulti` -> `GrMulti, RouterFuse`) and which never runs with the switch off. Across all 114: **register-count
  differences: 0. smem differences: 0.** The only resource delta is `cmem[0]` (the parameter block): -320 B on
  the 106 `GrMulti`-taking kernels, -40 B on the 4 single-token `FusedGrArgs` kernels - exactly the struct
  shrink, nothing else. The five router fields were trailing members (`r_logits` was last in the struct), so no
  field the read kernels use moved offset: the read kernels touch the same constant-cache addresses either way.
- This settles regress-1's open question 6.1 as it predicted: unused trailing struct fields add no loads or live
  values, and a CUDA graph bakes kernel parameters at `cudaGraphInstantiate` anyway, so a larger block costs
  nothing per replay. There is no codegen, occupancy or constant-cache mechanism by which the parameter block
  could double solo replay time - and none by which it could be solo-only, given 2/4-chat windows barely moved
  (22.9 -> 23.7 ms) while the HIP box was unchanged throughout.
- So the truthful answer to item 2: **after 174ca28c24 and 6d64dabcd2, the switch-off code path contains no
  mechanism that can produce the regression.** The remaining explanations live outside the diff's switch-off
  path: (a) the measured branch build still carried one of the two eliminated differences - the stale-object
  class regress-1 itself hit (7aeacdff52's OBJECT_DEPENDS fix: an updated base `.cu` linked stale geometry
  `.o`s), (b) the two measured builds differ beyond the eight-file diff (the KQL log-line proves they come from
  different code eras), or (c) one of the plan's structural leads outside this diff - a per-window sync, the solo
  drafting path falling back, a graph not captured - though identical capture counts (208) and identical accepts
  (220/420) argue against the graph and drafting variants of it.

## 4. Item 3 - the fix (commit 6d64dabcd2): the router fields ride a side struct, not FusedGrArgs

- `engines/qfn/include/strata/kernels/fused_gr.hpp`: `FusedGrArgs` loses `w_router`/`n_expert`/`r_acc`/`r_cnt`/
  `r_logits` (measured 216 -> 176 B); new `struct RouterFuse` (`:74`) carries exactly those five fields
  (`sizeof` 40, asserted); `fused_gr_read_multi` gains a defaulted 7th parameter `const RouterFuse* fuse =
  nullptr` (`:113`).
- `engines/qfn/src/kernels/cuda/fused_gr.cu`: `gr_up_router_kernel(GrMulti m, RouterFuse rf)` (`:651`) reads
  `rf.*`; `launch_multi` takes `fuse` defaulted-null (`:1373`) and the `r_logits` dispatch passes `(m, *fuse)`
  (`:1451-1460`) only `if (fuse != nullptr && fuse->r_logits != nullptr && !q8w)`; `fused_gr_read_multi`
  (`:2456`) drops `fuse` to nullptr on any refusal (incomplete geometry / Q8 / REQ8, `:2484+`), and the v3 and
  `SAGUARO_GR_SPLIT` split guards (`:2544`, `:2584`) key off `(fuse == nullptr || fuse->r_logits == nullptr)`;
  `hc_router_fuse_check` builds one `RouterFuse` and passes `v == 1 ? &fuse : nullptr` (`:2969`); the KGX entry
  (`:3560`) carries the new parameter. With the switch off every caller passes the default nullptr, so the
  by-value `GrMulti` in every read kernel is the base's byte for byte (the -320 B `cmem[0]` delta above is the
  proof). With the switch on the numbers are untouched: the same five values reach `gr_up_router_kernel`
  through a 40 B side struct instead of the struct tail.
- `engines/qfn/src/core/verify.cpp`: `gr_read_group` no longer sets per-token router fields; after the token loop
  it builds a `RouterFuse` only when `half == 1 && hc_router_fuse` (`:1723-1731`) and passes `fuse_ptr` as the
  7th argument (`:1737`). `fused_gr_check`'s `launch_multi` and every other caller (`mtp.cpp`'s `fa[]`,
  `fused_gr_bench.cpp`, `gr_parity.cpp`, `hc_persist_parity.cpp`, `fused_gr_read_rows`) keep compiling on the
  defaulted nullptr - verified by compiling all of it.
- `hc_router_fuse_test.cpp` needed no change: it mirrors the fused read's numerics against a double-precision
  GEMV and never touches the `fused_gr` API. The persist path is unaffected: persist and fusion are mutually
  exclusive (`fused_gr.cu:3391`).

## 5. Item 4 - tests run, and the exact card check for the manager

Run here (no GPU, no engine, no `nvidia-smi` - compile-only, host-side):

- `nvcc 13.1 -std=c++20 -arch=sm_75 -c` of both geometry copies of `fused_gr.cu` (the base and
  `fused_gr_qwen4.cu`) and of `verify.cpp` (`-DSAGUARO_HAVE_DFLASH2=1`): all rc 0; the flash copy's warnings
  (`Q32_BLOCKS`, `TQ3`, `dot8v`, `qfuse_hc_local` unused) are pre-existing on the base too.
- `hc_router_fuse_test` (CPU, stdlib + `bf16_bits.hpp` only): `g++ -std=c++20 -I engines/qfn/include` ->
  **36 checks OK** (both geometries, T 1..3, apply 0/1, router vs the double dot at ~1e-7/1e-6).
- Structural checks: `sizeof(RouterFuse) == 40` static assert; negative check that `FusedGrArgs` no longer has
  `w_router`; the pre/post struct-size measurement (216 -> 176 B); the `nvcc -Xptxas -v` A/B of section 3.

Owed to the manager (the plan forbids card runs here):

1. **A clean build at 6d64dabcd2 - wipe the build directory first**, so the stale-object class (7aeacdff52's bug)
   cannot contaminate the measurement.
2. 4x T4, SAGUARO_HC_FUSE unset: solo / 2 / 4-chat / 8K. **Expect solo back to ~79 tok/s**, 2/4-chat and 8K
   unchanged (they never regressed).
3. If solo still reads ~39.5: the switch-off code path is now byte-identical to the base's, so the cause is
   provably outside it - verify the binaries, not the source: rebuild the base commit in the same build tree and
   diff the two engine builds (or their captured graph contents / a checksum of the loaded `.so`s) before
   believing any in-tree explanation.
4. One arm with SAGUARO_HC_FUSE=1 while the card is up: the fusion still engages, `hc_router_fuse_check` passes,
   and solo with the switch on behaves as before (the RouterFuse path is numerically the merge's).

## 6. Constraints kept

Relative paths only, no `cd`; no GPU, no engine, no `nvidia-smi` (the compiles are host-side typechecks; the
toolkit at `/usr/local/cuda/bin/nvcc` was invoked only with `-c`); no `git stash`, no `git add -A`, one named
path per commit; scratch (`scratch/oldbuild/`, the `.o`s, the check TUs, `cmp_ptxas.py`, the size A/B, the
normalized logs) stays out and is gitignored; `ref/*.log` is gitignored and is cited by path only; this report is
committed after the fix commit (6d64dabcd2); no attribution lines.