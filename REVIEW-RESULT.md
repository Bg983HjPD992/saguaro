# REVIEW-RESULT - hc-fuse-solo-regress-2 (range bf6f12b54d..HEAD: 6d64dabcd2 the fix, eceb540452 the REPORT)

**Verdict: MERGE-WITH-NITS** - no correctness bug found; the switch-off path is independently verified byte-identical
to the base's; the one honest caveat is that the regression's true cause is still unconfirmed (the report's deliverable
for plan item 2 is a proven negative result inside the diff), which the manager's clean-build card check resolves.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree).

## What the range carries

`git diff bf6f12b54d12e8653333d0a1151fdf1bec34c93c..HEAD` is exactly four files: the fix
(6d64dabcd2: `engines/qfn/include/strata/kernels/fused_gr.hpp`, `engines/qfn/src/core/verify.cpp`,
`engines/qfn/src/kernels/cuda/fused_gr.cu`) and the report (eceb540452: `REPORT-hc-fuse-solo-regress-2.md`).
`serve/qfn_engine.py` (generated) is untouched; no test file changed; no weakened assertion anywhere in the range
(`hc_router_fuse_test.cpp` is unchanged - it was added by the merge and is in the base).

## Findings

### Correctness - none found; the claims I re-verified myself

- **The switch-off path is the base's, byte for byte.** With the switch off, `fuse` is the defaulted `nullptr` at
  every caller (`verify.cpp:1734-1737` passes `fuse_ptr`, null unless `half == 1 && hc_router_fuse`, and
  `hc_router_fuse` requires `hc_router_fuse_ok()` -> the env switch, `fused_gr.cu:2866-2871`); `launch_multi`'s
  router dispatch keys off `fuse != nullptr && fuse->r_logits != nullptr && !q8w` (`fused_gr.cu:1451`), the v3 and
  `SAGUARO_GR_SPLIT` guards off `(fuse == nullptr || fuse->r_logits == nullptr)` (`fused_gr.cu:2544`, `:2584`), and
  the refusal path drops the local `fuse` (`fused_gr.cu:2494`) - equivalent to the old per-token field clearing.
  The `r_acc_`/`r_cnt_` arena carve stays gated behind the switch (`verify.cpp:1118`, regress-1, in the base).
- **Independent `-Xptxas -v` A/B reproduction** (the report's central measurement): I recompiled the pre-fix source
  (`scratch/oldbuild/`, shadowed headers) and HEAD's `fused_gr_qwen4.cu` with nvcc 13.1 `-arch=sm_75 -Xptxas -v`
  and ran the report's own `scratch/cmp_ptxas.py` on my fresh outputs: **121 kernels each side, 114 matched, the 7
  unmatched all `gr_up_router_kernel` (signature `GrMulti` -> `GrMulti, RouterFuse`, never runs with the switch
  off); register-count differences 0; smem differences 0; cmem[0] deltas exactly {-320 B: 106 GrMulti kernels,
  -40 B: 4 single-token kernels}** - matching REPORT section 3 line for line. The parameter-block shrink is inert
  for every read kernel; no codegen, occupancy or constant-cache mechanism for a 2x regression remains in the diff.
- **Struct claims verified by compile:** `sizeof(FusedGrArgs) == 176` (was 216 pre-fix), `sizeof(RouterFuse) == 40`
  static-asserts; a negative TU confirms `FusedGrArgs` has no `w_router` member.
- **All callers keep the default:** every `fused_gr_read_multi` caller outside the fusion (mtp.cpp x7, prefill.cpp,
  fused_gr_bench.cpp, gr_parity.cpp, hc_persist_parity.cpp, `verify.cpp:1365`) compiles on the defaulted nullptr;
  all three `launch_multi` call sites (`fused_gr.cu:2604`, `:2787` fused_gr_check, `:2977` hc_router_fuse_check)
  were read and are consistent. No stale reference to a removed field remains in the tree.
- **Persist/fusion mutual exclusion intact:** `fused_gr_persist_init` refuses persist when `hc_router_fuse_enabled()`
  (`fused_gr.cu:3389-3396`), so the persist-then-skip-router-GEMV ordering in `verify.cpp:1733` cannot lose the
  logits; pre-existing design, unchanged by this range.
- **The fused check's assertions are unchanged:** `hc_router_fuse_check` still requires mixed/R_out/lo/rs/inject
  bitwise and logits within 1e-4 of max(1, |logit|) of the GEMV's (`fused_gr.cu:3014-3039`); only the plumbing of
  the router fields into set B changed (`:2969-2977`).
- **Locks / threads / stdout:** no new lock (the refusal message keeps its one-shot atomic CAS, `fused_gr.cu:2487-2492`),
  no new thread, no new stdout on any launch path; the new prints are init-time only. The stack-local `RouterFuse`
  in `verify.cpp:1723` is copied by value into the launch at call time (and baked at graph instantiate) - no
  lifetime hazard under capture.
- **Repo hygiene:** no paths outside the repo and no secrets in the diff or the report (the report cites only
  gitignored `ref/*.log` / `scratch/*` by path and the `/usr/local/cuda/bin/nvcc` toolkit); both commit messages
  carry no attribution lines; `ref/` and `scratch/` are gitignored (verified with `git check-ignore`).

### Nits (non-blocking)

1. `engines/qfn/include/strata/kernels/fused_gr.hpp:64-65` - "the kernel reads it from a[0]'s place" is confusing
   wording for what is now a separate trailing kernel parameter; a one-word fix would do.
2. `engines/qfn/src/core/verify.cpp:1723` - `RouterFuse fuse;` is default-constructed per chunk even with the
   switch off (half == 0 or fusion refused). Trivial host-side cost, capture-time only; noted for completeness.
3. No CPU test exercises the new RouterFuse plumbing itself: `hc_router_fuse_test` is the numeric mirror and never
   touches the `fused_gr` API (confirmed by reading its includes). Runtime coverage of the plumbing is the card-side
   `hc_router_fuse_check` at `Verifier::init` plus the manager's SAGUARO_HC_FUSE=1 arm; host-side coverage is the
   compile set below. This matches the plan's "CPU tests where possible" - the change is a GPU-path signature change
   with a compile-provable off path - but it is why the card check, not the CPU test, is the real gate.

## Plan conformance (binding list)

PLAN-hc-fuse-solo-regress-2.md items, each with its commit:

1. **Diff the branch against its base; list every change that runs with SAGUARO_HC_FUSE off on the solo path** -
   **done** (eceb540452, REPORT section 2): all eight feature-diff files walked hunk by hunk against the two ./ref/
   logs; exactly two GPU-visible switch-off changes identified (the arena carve - gated in regress-1's 174ca28c24,
   in the base - and the +320 B by-value GrMulti parameter block), everything else classified inert with file:line.
2. **Find the cause with file:line; explain why only solo is hit** - **done, as an evidence-backed negative
   result** (eceb540452, REPORT section 3): after 174ca28c24 and 6d64dabcd2 the switch-off path contains no
   mechanism that can produce the regression - proven for the parameter block by the `-Xptxas -v` A/B I
   independently reproduced above, and for the arena by the manager's re-measurement at 174ca28c24 (still 39.5
   solo). The solo-only localization is quantified (launch-to-picks 20.5 -> 41.3 ms solo vs 22.9 -> 23.7 ms at
   2-chat; identical capture counts 208 and identical accepts 220/420 argue against the graph-capture and drafting
   variants the plan names). The report names the remaining explanations - (a) a stale-object build, (b) two builds
   from different code eras (the KQL log-line), (c) a structural lead outside this diff - and hands the decisive
   experiment to the manager. I judge this item completed, not skipped or deferred: the plan scoped the search to
   the branch-vs-base diff, the diff is now provably exhausted, and the plan's own item 4 assigns the final
   resolution to the manager's card check. **The true cause is nonetheless still unconfirmed** - if the manager's
   clean-build check still reads ~39.5 solo, item 2's "find the cause" is answered only by the binary/build
   verification the report specifies (REPORT section 5.3), not by anything in this branch.
3. **Fix it so SAGUARO_HC_FUSE off is exactly the base's code path** - **done** (6d64dabcd2): the five router
   fields ride a side `RouterFuse` (`fused_gr.hpp:74-80`), passed as a defaulted trailing parameter
   (`fused_gr.hpp:111-113`); `FusedGrArgs` is back to 176 B; off, every read kernel's by-value GrMulti is the
   base's (the reproduced ptxas A/B is the proof). Verified above.
4. **CPU tests where possible + the exact card check for the manager** - **done** (eceb540452, REPORT section 5):
   I re-ran the CPU test here (`hc_router_fuse_test`: **36 checks OK**) and re-ran the compile set (below). The
   card check is specified exactly (clean build with the build directory wiped first, 4x T4, switch unset,
   solo/2/4/8K, expect solo back to ~79; the fallback binary-verification arm; one SAGUARO_HC_FUSE=1 arm).

No required item is missing or deferred; no test was changed from answered to refused/fails; no assertion weakened.

## What I ran here (no GPU, no engine, no nvidia-smi - compile-only and CPU-only)

- `g++ -std=c++20 -I engines/qfn/include` build + run of `engines/qfn/src/kernels/hc_router_fuse_test.cpp`:
  36 checks OK (both geometries, T 1..3, apply 0/1, router vs the double dot ~1e-7/1e-6) - matches the report.
- `nvcc 13.1 -std=c++20 -arch=sm_75 -c` of `fused_gr.cu`, `fused_gr_qwen4.cu` and `verify.cpp`
  (`-DSAGUARO_HAVE_DFLASH2=1`): all rc 0; the only warnings are the pre-existing unused-symbol ones the report
  names (Q32_BLOCKS / TQ3 / dot8v / qfuse_hc_local on the flash copy).
- The independent `-Xptxas -v` A/B described above (outputs under `scratch/review2/`).
- The sizeof / negative-compile checks described above.

## GPU tests owed to the manager (none run here, per the brief and the plan)

1. **Clean build at 6d64dabcd2 with the build directory wiped first** (the stale-object class 7aeacdff52's
   OBJECT_DEPENDS fix addressed), then 4x T4, SAGUARO_HC_FUSE unset: solo / 2-chat / 4-chat / 8K. Expect solo back
   to ~79 tok/s; 2/4-chat and 8K unchanged.
2. If solo still reads ~39.5: the switch-off path is now byte-identical to the base's, so verify the binaries, not
   the source - rebuild the base commit in the same build tree and diff the two engine builds (or their captured
   graph contents / a checksum of the loaded .so files) before believing any in-tree explanation (REPORT 5.3).
3. One arm with SAGUARO_HC_FUSE=1 while the card is up: the fusion engages, `hc_router_fuse_check` passes at
   Verifier::init, and solo with the switch on behaves as before (the RouterFuse path is numerically the merge's).

## Reviewer constraints kept

Read-only on the code: the only file written is this REVIEW-RESULT.md (committed alone); no `cd`, no `git stash`,
no `git add -A`; relative paths only; nothing outside the worktree read, listed or written; all scratch under
`scratch/review2/` (gitignored); no GPU, engine or nvidia-smi use - the nvcc invocations are `-c` compiles only.