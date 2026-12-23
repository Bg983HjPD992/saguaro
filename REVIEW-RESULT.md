VERDICT: MERGE

# REVIEW-RESULT - nc-speed-gdp-fused, re-review after the M1 fix (local agent, read-only; REVIEW-RESULT.md is the only file written)

Scope: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (base = v1.4.0-beta.16) against
PLAN-nc-speed-gdp-fused.md, REPORT-nc-speed-gdp-fused.md and FIX-REPORT.md. This re-review follows the
FIX-FIRST review (2e7419ce3, finding M1) and the fix it demanded (f7dda2448) plus the FIX-REPORT
(82af83ee2). Since that review the ONLY code change in the tree is the one-line barrier -
`git diff 2e7419ce3..HEAD -- models/ tools/ serve/ engines/ include/` is exactly `gdp.cu | 1 +`, the
`__syncthreads()` at models/nemochonk/kernels/gdp.cu:169 - so every check the prior review passed still
stands, and I re-ran the whole battery first-hand anyway (below). The mmvq merge (70186d142) is unchanged:
mm.cu, mm_il_table.hpp, moe_gpu.cu, both mmvq tests and REPORT-nc-speed-mmvq.md are each
`git diff --quiet ddc76062e HEAD` (its own reviewed MERGE-WITH-NITS tip), re-confirmed here.

## The M1 fix, verified

The prior review's single blocking finding: `gdp_prep_fused_kernel`'s window conv-copy read the whole
`cstate` range with no barrier before the next position's conv slide wrote it - a read-write race over
`[0, ce)` whenever `C mod 256 != 0` (the tiny test geometry, C = 1408; production's C = 16896 immune).

The fix is exactly the one the review prescribed, and it is correct:

- **Placement** (gdp.cu:166-170): the `__syncthreads()` sits inside the `if (win != nullptr)` block,
  immediately after the window-copy loop (`wconv[i] = cstate[i]`, :168) and before the next position's
  conv slide (:159-164 of iteration j+1). `__syncthreads()` is both an execution barrier and a block-wide
  memory fence, so position j's reads of `cstate` complete before any thread's position j+1 write. The
  race is closed for every `C`, not just the immune production one.
- **No divergent-barrier hazard**: `win` is a single kernel parameter (passed once at the launch,
  gdp.cu:365-367), hence uniform across the block; the `w` loop bound is likewise a kernel parameter.
  Every thread takes the same branch on every iteration and reaches the barrier together. No deadlock.
- **The no-window decode path pays nothing**: the barrier is inside the `win` block, so the w == 1
  decode launch (win == nullptr) is untouched - and needs no barrier: without the window copy there is
  no cross-thread read of `cstate` anywhere in the kernel (each thread owns its own channel's elements
  in the conv slide).
- **The step and out-norm kernels are unchanged** and were race-free before (disjoint `(row, head, j)`
  columns; the out-norm reduction is the plain kernel's) - the diff does not touch them.
- **The CPU twin needs no change, confirmed**: `gdp_cpu.cpp`'s `gdp_prep_fused` is single-threaded and
  its window copy is a `std::memcpy` (gdp_cpu.cpp:165-168) that completes before the next position's
  conv loop - sequentially ordered by construction. The FIX-REPORT's claim is accurate.

With M1 fixed, the prior review's one undercut - the switch row's "greedy-identical" gate not robustly
met for the device path - no longer applies: the device prep is now race-free for all geometries, and
the bit-identity claim rests on the shared `gdp_body.inc` column body plus the on-card parity run the
manager owns (listed below, as always).

## What I re-ran first-hand (CPU + build only; no card touched)

- Fresh CPU build `scratch/review2-build-cpu` (Release, MAYA_BUILD_TESTS=ON, MAYA_NATIVE_EXPERTS=OFF):
  rc 0, zero warnings/errors (scratch/review2-build-cpu.log).
- `nemochonk_gdp_fused_test`: rc 0, **65 checks, 0 failed** (scratch/review2-gdp-fused-test.out) -
  prep / step / out-norm byte-identical to the chains they replace, declines writing nothing, the NR2
  draft/rollback identity through the fused step's in-kernel slots.
- `nemochonk_gdp_test`: rc 0, **28 checks, 0 failed**, worst f32-vs-f64 rel 6.27e-07
  (scratch/review2-gdp-test.out) - the plain chain unregressed.
- `nemochonk_model_test` (fixtures regenerated first-hand, `tools/nemochonk/goldens.py check` rc 0,
  scratch/review2-goldens.log): rc 0, **989 checks, 0 failed** with the switch on (default) AND with
  `NEMOCHONK_GDP_FUSED=0`; the two runs' outputs byte-identical - my
  `scratch/review2-model-ab.diff` is **0 bytes** (scratch/review2-model-test-{fused,plain}.out).
- Fresh CUDA build `scratch/review2-build-cuda` (CUDA 13.1 nvcc, CMAKE_CUDA_ARCHITECTURES=75, tests ON):
  `nemochonk_kernels` + the three test targets rc 0, **zero warnings** (scratch/review2-build-cuda.log).
  Built, not run - the card rule.
- **HIP syntax check, run first-hand as the plan's gate**: `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201
  -j 16` rc 0 - **models/ 35 of 35 clean** (scratch/review2-hip-check.log).
- Env gates: `tools/check_env_ban.py` rc 0 (3139 reads, all in the allowlist);
  `tools/gen_env_switch_table.py --check` rc 0. `NEMOCHONK_GDP_FUSED` rides the family's `NEMOCHONK_*`
  idiom; the ban's allowlist is SAGUARO_-scoped, as mmvq's switch was.
- QFN citations re-spot-checked at HEAD (the plan's "quote it"): `native_gdn.cu:55-62` (`s_shard[4]` /
  `k_reg[4]` / `q_reg[4]` loaded once), `verify_kernels.cu:301-323` (load `s[RPG]` once, replay n tokens
  inside, write the state back once) - accurate; the report's port description matches the quoted shape.

## Findings

**None.** The single prior finding (M1) is fixed exactly as prescribed and verified above; the fix
introduces no new locks, no stdout, no paths, no generated-file touch, no weakened test (the one-line
diff is a barrier inside a device kernel; every test it could affect re-ran green and the model test's
two arms remain byte-identical). No nits: the mmvq branch's four nits belong to that branch's own
reviewed tip and are out of this plan's scope, as the FIX-REPORT says.

Checks that remain clean from the prior review (the diff since cannot affect them, and the key ones
were re-confirmed):

- **Feature OFF unchanged**: with `NEMOCHONK_GDP_FUSED=0` / `NcOptions::gdp_fused=false` the plain chain
  runs verbatim; the OFF-arm model test is 989/989 and byte-identical to the ON arm (my A/B diff empty).
- **Generated file untouched**: `serve/qfn_engine.py`, `engines/qfn/serve/server.py` and
  `tools/saguaro/extract_qfn_engine.py` are not in the diff - the generator rule is vacuous here.
- **No new locks, no nested acquire, no stdout interleaving** in the change (the fix adds a block
  barrier reached uniformly).
- **No paths outside the repo, no secrets**: the one-line diff is a barrier plus a comment; the only
  absolute paths in the range are the HIP-check toolchain arguments the brief itself names (a command
  invocation, not a runtime path).
- **Commits** are per part with no Co-Authored-By / session / assisted-by trailers; the fix commit is
  one line of code plus the FIX-REPORT.

## Plan conformance

| item (PLAN-nc-speed-gdp-fused.md) | status |
|---|---|
| Merge saguaro/q1-nc-speed-mmvq first (passed review) | done - 70186d142; every mmvq file byte-identical to its reviewed tip ddc76062e (re-confirmed) |
| Port R2's design (state in registers, snapshots written from inside), quoting the QFN reference | done - `gdp_step_fused` holds the column in registers across the positions and writes the checkpoint + window slots from inside (gdp.cu:199-232, `gdp_body.inc`'s `gdp_step_col_s`); QFN citations quoted in REPORT section 1 and accurate at HEAD (re-spot-checked). Three launches rather than upstream's one: the warp-sharded state would change the contract-sum order and break the plan's own bit-identity gate - the report justifies this and the register-resident column is the right reading |
| sm_75 / sm_61 / HIP / Metal-safe, no warp-size assumptions (HIP wave64 included) | done - plain FP32, `__shfl_*_sync` via the hip_compat width-32 layer, `__syncthreads` (the new one included, uniform), no WMMA / no arch feature. sm_75 build rc 0 (mine); HIP syntax check rc 0, models/ 35/35 (mine). The sm_61 *build* needs the manager's CUDA 12.x host (CUDA 13 dropped sm_6x) - disclosed in REPORT section 4, the same hand-off the mmvq review took; the design constraint itself is met |
| Behind a switch, defaulting ON only if greedy-identical to the old path | done - `NEMOCHONK_GDP_FUSED=0` / `NcOptions::gdp_fused=false` force the plain chain, default ON. Greedy-identity proven on every backend testable here (unit test byte-identical; model test's two arms byte-identical, re-run); the device path's one gap - M1's race - is fixed, and the on-card parity run is the manager's first owed item with `=0` as the documented escape hatch |
| Unit test: fused vs unfused state + output bit-identical on random inputs (CPU reference where one exists) | done - `nemochonk_gdp_fused_test` 65/65 (re-run); the plain chain it compares against is itself pinned against f64 by `gdp_test` (28/28) |
| CPU build + tests | done - fresh CPU build rc 0; gdp_fused 65/65, gdp 28/28, model 989/989 both arms byte-identical (all re-run) |
| Card A/B owed - write what it must show (decode tok/s solo + 2 chats, per-card idle at 10 Hz) | done as a written obligation - REPORT section 5.2 names exactly that, fused vs `NEMOCHONK_GDP_FUSED=0`, the same greedy walk, per-card idle sampled at 10 Hz before and during, samples kept. The run itself is the manager's (no card here) |
| Commit per part; REPORT-nc-speed-gdp-fused.md | done - 70186d142 / 825bb430c / e83ad25a8 / b91a1840b + the fix f7dda2448 + FIX-REPORT 82af83ee2; both records exist and are tracked |

Every plan item is accounted for; nothing is missing or deferred by the coder. The sm_61 build and the
four on-card items need tooling or cards this worktree does not have - they are the manager's, disclosed
in both records, and per the brief the local branch's commits satisfy the plan (pushing is the
manager's job).

Rules checked: none touched - plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from
this worktree and its history (as in the three prior reviews), spec.lock carries no GDP/nemochonk/kernel
rule, and the diff changes no spec-locked behaviour (a kernel fusion behind a switch; the feature-OFF
path is byte-identical).

## GPU work left to the manager (none runnable here; listed per the brief)

1. On-card bit parity, each card (T4, 9070 XT; P40 via the CUDA 12.x host): `nemochonk_gdp_fused_test`
   65/65 under a GPU build, and `nemochonk_model_test` + `nemochonk_gdp_test` + the nemochonk-labelled
   suite with the switch on AND with `NEMOCHONK_GDP_FUSED=0` - now with M1's barrier in, so the
   tiny-geometry R=1 verify window (model_test.cpp:246, :253) is race-free. (REPORT 5.1.)
2. The decode A/B: per card, decode tok/s solo + 2 chats, fused vs `NEMOCHONK_GDP_FUSED=0`, the same
   greedy walk (outputs identical), per-card idle at 10 Hz sampled before and during, samples kept with
   the numbers. (REPORT 5.2; the plan's 5-8 %.)
3. The register-pressure check: `nvcc -Xptxas -v` on gdp.cu - the step kernel's `float s[128]` must stay
   in registers; a spill is the signal to revisit the column's shape, not its order. (REPORT 5.3.)
4. The P40 (sm_61) build on the CUDA 12.x host + the same parity test there. (REPORT 5.4.)

REVIEW-RESULT.md is the only file written and committed; no code edited, no GPU touched, nothing outside
the worktree.