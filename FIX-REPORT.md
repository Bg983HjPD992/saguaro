# FIX-REPORT - df2-fuse: the REVIEW-RESULT's findings, fixed

Scope: every FIX-FIRST finding and every cheap nit of REVIEW-RESULT.md (F1-F5), one commit each (F1 in two: the
attach, then the report correction), on `saguaro/q1-df2-fuse` on top of `84e06c255c`. No GPU was touched: no
CUDA/HIP test binary was run, no engine started, no `nvidia-smi` load. What was run is CPU-only or build-only
(syntax checks and compiles - building GPU code does not touch a card); the runs that need a card are listed at
the end for the manager. Relative paths only, worktree-only, no sub-agents, no questions asked.

## F1 (medium) - plan step 1's ref files were never attached; the report's claim about them was false

Fixed, in two commits:

- `4928e72ec7` - `git add -f ref/dflash2-kernels.cu ref/dflash2.cuh` and committed (named paths, the house way -
  the shared `info/exclude:39` `ref/` rule covers them, `git check-ignore -v` confirms; the precedent commits
  2d4465d7d0 / 451e5f39a7 / 7c15ed97c6 all attach past it the same way). The attached
  `ref/dflash2-kernels.cu` (2636 lines) carries the BRIEF 2 source the port cites: `df2_fuse_row` at :2415,
  `df2_fuse_last` at :2465, the three fused launches through :2591, under Avalon's credit comment ("after
  Strata-rdna3's q4dfuse (nicejunjie, 25c78ed, MIT)"). `ref/dflash2.cuh` (21 lines) is the drafter's C API header.
- `ae7386be2e` - `REPORT-df2-fuse.md`'s two false claims corrected (the header paragraph's "needed no commit:
  ... already tracked" and the §2 paragraph's repeat): both now say the files were attached late, at the review's
  F1, force-added past the exclude on named paths, and the §2 file table gains the ref row.

The attach list's third file, `dflash2-kernels.cuh`, was NOT attached - and cannot be from here: it is not on
disk (only `ref/dflash2-kernels.cu` and `ref/dflash2.cuh` exist), `git log --all` has never seen it, and fetching
it would mean reading a path outside this worktree (the Avalon repo / `ref/avalon/`, which does not exist here).
Nothing in this tree's port includes it - `engines/qfn/src/kernels/cuda/dflash2.cu`'s includes are this tree's
own, and the port's declarations went into this tree's `include/strata/kernels/dflash2.hpp` - so its absence
costs the port nothing; the report and this file both record it as unattached, per the review's "either fetch ...
or note" clause. The note went into `REPORT-df2-fuse.md` (header + §2) so the misleading claim is gone either way.

## F2 (low) - `SAGUARO_DF2_SKIP=qkvo` changed default-path behaviour; the report says skips are kept "exactly"

Fixed with the review's preferred option (a) - restore the old semantics, so the report's claim stands as
written and the brief's "behaviour with the feature OFF unchanged" check passes for this combination again:

- `ab0737cd46` - `engines/qfn/src/core/dflash2.cpp:624-639`: the gate now reads
  `if (!skip_part("qkvo") && planar2 && !skip_part("small"))` for the fused `df2_gemm_qkv_norm_rope` launch, and
  the else branch is the pre-fusion code verbatim: the GEMM under its own `qkvo` gate, `stamp("gemm:qp")` and
  `stamp("df2_norm_rope_qk")` unconditional, the unfused `df2_norm_rope_qk` under its own `small` gate (on the
  stale `q_` / `k_`, exactly as the old code ran it). So with `SKIP=qkvo` and no `small`, norm_rope runs and both
  stamps fire again - with the feature off as much as on. The fused branch is unaffected (it never ran under a
  qkvo skip before and still does not); `tiny` / `small` / `mlp` were already correct and are untouched.
  `xq2_` / `xd2_` under a qkvo skip simply go unread (the next fused conv overwrites them; no consumer is skipped
  past), so the overlap discipline is unchanged.

Why (a) and not (b): the review prefers (a) if the report's claim is to stand, and the claim is the branch's
documented contract (REPORT-df2-fuse.md:69-70 and its open question 5, plus step 3's commit message); (a) makes
all of them true without touching any of them. Verified: `g++ -std=c++17 -fsyntax-only -I engines/qfn/include -I
/usr/local/cuda-13.1/include engines/qfn/src/core/dflash2.cpp` rc 0 (the review's own CPU-only check, re-run
after the edit). The parity test does not exercise the skip paths, so nothing owed to the manager changes because
of this fix - the GPU list at the end is the review's list plus the rebuild note.

## F3 (nit) - unrelated CHANGELOG reformat

Fixed:

- `52d78137ce` - `CHANGELOG.md`: the existing `POST /v1/cache/clear` bullet's three continuation lines are back
  to the base's 2-space indent (the branch had re-indented them to 3, disagreeing with the sibling bullets above
  it, e.g. the `SAGUARO_ARENA_PREFAULT` bullet). The new `SAGUARO_DF2_FUSE` bullet stays as is, per the review.
  `git diff aaf9e5805a -- CHANGELOG.md` is now the bullet addition only.

## F4 (nit) - parity test: one stale comment, one buffer reuse

Fixed, both halves (`c0deed7d17`, `engines/qfn/tests/core/df2_fuse_parity.cu`):

- The comment at :305 claimed the pos values were "two past the slot count" but with `kSlots = 100` only 101
  exceeded it. Rather than weaken the comment (or the map's coverage), the array now carries 112 in place of 12:
  112 % 100 = 12, so the eight ring slots stay exactly as distinct as before and the `pos[r] % slots` map's
  coverage is unchanged - and two positions (101 -> 1, 112 -> 12) are genuinely past the slot count, making the
  comment true as written.
- The wrong-input control's refilled V ring went into `vr_b` - the buffer the parity phase compared against
  (the K ring got a fresh `kr_c`). A third buffer `vr_c` is now allocated and zeroed with the others and written
  by the control, and the control gains the matching `differs("kv vring (refilled)", vr_b, vr_c)` check beside
  the kring's: a later edit comparing `vr_b` after this point cannot silently misbehave, and both rings'
  input-dependence is pinned (before, only the K ring's was).

Verified by building, not running (GPU - owed to the manager): `nvcc 13.1 -std=c++17 -arch=sm_75` compile of the
edited test rc 0, zero warnings, and a link against `scratch/df2_fuse_dflash2.o` rc 0 (every symbol resolves).
Note for the record: the review said "no nvcc here"; there is one - `/usr/local/cuda-13.1/bin/nvcc` (release
13.1, V13.1.115), just not on `PATH`. It was used for compile/link checks only; no binary was run.

## F5 (nit) - no NOTICE.md entry for the Avalon port

Fixed:

- `2b6127a839` - `NOTICE.md` gains the credit-ledger paragraph beside the PolyStrata mtp_head2 entry: the three
  fused launches and their helpers in `engines/qfn/src/kernels/cuda/dflash2.cu` (declared in
  `include/strata/kernels/dflash2.hpp`, wired in `src/core/dflash2.cpp`, pinned by
  `tests/core/df2_fuse_parity.cu`), adapted from Avalon's `dflash2-kernels.cu:2403-2591` (freriadoc/Avalon, MIT
  - the ref source now attached as `ref/dflash2-kernels.cu` and `ref/dflash2.cuh` per F1), after Strata-rdna3's
  q4dfuse (nicejunjie 25c78ed, MIT - Avalon's own credit line, carried in the port's comments and the header);
  and it says plainly that the port is adapted rather than verbatim (this tree's GEMM rows and epilogue code
  kept, Avalon's tag/epoch ring write dropped, the completing-block counter Avalon's `df2_fuse_last` verbatim -
  the `hc_mix_split_kernel` pattern the tree already runs), so each fused launch is bitwise the unfused pair.

## Not changed, deliberately

- The plan-interpretation note (the plan says "CPU parity test"; the delivered test is GPU-run with the unfused
  pair as the mirror): the review itself calls it "a defensible reading of an ambiguous plan line, disclosed in
  the report - noted here only so the manager sees the interpretation", no action required. Left as is.
- The review's "Checked, no finding" sections: nothing to fix.
- `serve/qfn_engine.py`: untouched (generated file; the rule is to edit `engines/qfn/serve/server.py` and run
  `tools/saguaro/extract_qfn_engine.py` - no engine-server change was owed by any finding, so no regeneration).

## Tests

Run here (CPU-only / build-only, per the no-GPU rule):

- `g++ -std=c++17 -fsyntax-only -I engines/qfn/include -I /usr/local/cuda-13.1/include
  engines/qfn/src/core/dflash2.cpp` - rc 0, after the F2 edit.
- `/usr/local/cuda-13.1/bin/nvcc -std=c++17 -arch=sm_75 -I engines/qfn/include -c
  engines/qfn/tests/core/df2_fuse_parity.cu` - rc 0, zero warnings; linked against `scratch/df2_fuse_dflash2.o`
  into `scratch/df2_fuse_parity_fix_link` - rc 0. (Compile and link only; no binary run.)
- `git` state checks: `git check-ignore -v` on the ref files and on FIX-REPORT.md, `git ls-files` / `git log
  --all` / `git ls-tree` confirming the ref files were never tracked (the review's F1 evidence, re-verified),
  `git diff aaf9e5805a -- CHANGELOG.md` clean but for the new bullet.

Owed to the manager (GPU - the cards serve other work; none of these was touched here):

1. **`df2_fuse_parity`** - build `engines/qfn` with SAGUARO_BUILD_TESTS on and run `ctest -R df2_fuse_parity`
   (or the binary) on a card. Unchanged from the review's list, with one addition: the test source changed at
   F4 (the pos array and the `vr_c` buffer + the new vring differs check), so the manager's build must be of the
   post-F4 tree - and the new `differs("kv vring (refilled)")` assertion is one the test has never executed
   (it shares the control's refill path with the kring check that was already there, so it should pass, but it
   is new). It must PASS before the switch moves anywhere (REPORT-df2-fuse.md §4.1).
2. **The card A/B** (the plan's step 5): the DFlash2 Qwen4 run it rides (the pending acceptance/VRAM A/B,
   CHANGELOG.md:353-354) with `SAGUARO_DF2_FUSE=1` vs the default, plus a draft-round-ms figure
   (`SAGUARO_DF2_TIMING=1` or `SAGUARO_DF2_PROFILE=1`); the plan's bar: default on only if bitwise AND faster.
   Unchanged by these fixes (F2 touches only a skip combination the A/B does not set).
3. **The HIP compile** of the fused kernels (no HIP toolchain in this worktree; REPORT-df2-fuse.md §4.3 - the
   kernels use only constructs the tree's HIP path already runs). Unchanged.
4. **A full-tree build** (the production cmake line; only the touched TUs were compiled here). Unchanged, but
   note F2 touched `engines/qfn/src/core/dflash2.cpp` and F4 the test TU - both were syntax/compile-checked
   above, the full build is still owed.

## The commits (newest last)

| commit | finding | files |
|---|---|---|
| `4928e72ec7` | F1 (a) - attach the ref files | `ref/dflash2-kernels.cu`, `ref/dflash2.cuh` (force-added past `info/exclude`) |
| `ae7386be2e` | F1 (b) - correct the report's claims | `REPORT-df2-fuse.md` |
| `ab0737cd46` | F2 - restore the old `qkvo`-skip semantics | `engines/qfn/src/core/dflash2.cpp` |
| `52d78137ce` | F3 - revert the CHANGELOG reformat | `CHANGELOG.md` |
| `c0deed7d17` | F4 - the parity test's comment + `vr_c` | `engines/qfn/tests/core/df2_fuse_parity.cu` |
| `2b6127a839` | F5 - the NOTICE.md Avalon entry | `NOTICE.md` |

This report is force-added past the shared `info/exclude:43` `FIX-REPORT.md` rule, the house way (the same rule
kept REPORT-df2-fuse.md out until its commit force-added it). `PLAN-df2-fuse.md` and `REVIEW-RESULT.md` stay
untracked; `scratch/` (the build checks' outputs: `df2_fuse_parity_fix.o`, `df2_fuse_parity_fix_link`, the two
logs) stays out per the gitignore.

(End of fix report.)