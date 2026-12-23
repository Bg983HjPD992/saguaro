VERDICT: FIX-FIRST

# REVIEW-RESULT - nc-speed-gdp-fused (local agent, read-only; REVIEW-RESULT.md is the only file written)

Scope: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (base = v1.4.0-beta.16) against
PLAN-nc-speed-gdp-fused.md and REPORT-nc-speed-gdp-fused.md. The range carries the
`saguaro/q1-nc-speed-mmvq` merge (70186d142) plus the three gdp-fused commits (825bb430c kernels + unit
test, e83ad25a8 model wiring, b91a1840b report). The mmvq portion is byte-identical to its own reviewed
tip (ddc76062e, MERGE-WITH-NITS): I re-checked every mmvq file in the merge tree (mm.cu, mm_il_table.hpp,
moe_gpu.cu, mm_il_table_test.cpp, mm_gemv_parity_device_test.cpp, both mmvq reports, CMakeLists.txt) and
each is `git diff --quiet` against ddc76062e, and the merge touched nothing outside models/nemochonk +
the two mmvq reports - no evil merge. So this review is about the gdp-fused work.

## What I re-ran first-hand (CPU + build only; no card touched)

- Fresh CPU build `scratch/review-build-cpu` (Release, MAYA_BUILD_TESTS=ON, MAYA_NATIVE_EXPERTS=OFF):
  rc 0, zero warnings.
- `nemochonk_gdp_fused_test`: rc 0, **65 checks, 0 failed** (matches the report).
- `nemochonk_gdp_test`: rc 0, **28 checks, 0 failed**, worst f32-vs-f64 rel 6.27e-07 (matches).
- `nemochonk_model_test`: rc 0, **989 checks, 0 failed** with the switch on (default) AND with
  `NEMOCHONK_GDP_FUSED=0`; the two runs' outputs are byte-identical (my `scratch/review-model-ab.diff`
  is empty - matches the report's model_ab.diff).
- Fresh CUDA build `scratch/review-build-cuda` (CUDA 13.1 nvcc, CMAKE_CUDA_ARCHITECTURES=75, tests ON):
  `nemochonk_kernels` + the three test targets rc 0, **zero warnings** - the fused device kernels compile
  for sm_75. Built, not run (the card rule).
- HIP syntax check (the plan's gate, run first-hand): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201
  -j 16` rc 0 - **models/ 35 of 35 clean** (matches the report).
- Env gates: `tools/check_env_ban.py` rc 0 (3139 reads, all in the allowlist);
  `tools/gen_env_switch_table.py --check` rc 0. `NEMOCHONK_GDP_FUSED` rides the family's `NEMOCHONK_*`
  idiom; the ban's allowlist is SAGUARO_-scoped, as mmvq's switch was.
- QFN citations spot-checked at HEAD (the plan's "quote it"): `native_gdn.cu:55-62` (`s_shard[4]` /
  `k_reg[4]` / `q_reg[4]` loaded once) and `:77-81` (state written back once), `fused_gdn.cu:38-58`
  (`s[RPG]` held in registers across step+norm+gate), `verify_kernels.cu:301-305` (load) / `:306-321`
  (replay n tokens inside) / `:322-323` (write back once) - all accurate; REPORT section 1 quotes them.

## Findings, by severity

### M1 - HIGH - data race in `gdp_prep_fused_kernel`: the window conv-copy is not separated from the next position's conv (one `__syncthreads` short)

`models/nemochonk/kernels/gdp.cu`, `gdp_prep_fused_kernel` (:138-191).

The per-position loop does, in order: the conv+silu+split loop that SLIDES the conv state in place
(:159-164 - `gdp_conv_elem(cstate + c, C, ...)` writes `cstate[c + i*C]`), then ONE `__syncthreads()`
(:165), then - only when `win != nullptr` - the window conv-copy that READS the whole conv state
(:166-169, `for (i = threadIdx.x; i < ce; i += blockDim.x) wconv[i] = cstate[i]`), then the L2 / beta /
decay loops (no barrier among them), then the next position's conv loop.

There is **no barrier between position j's window-copy READ of `cstate` (:168) and position j+1's conv
WRITE of `cstate` (:160)**. The two cover the same range `[0, ce)`, `ce = (dc-1)*C`:

- the window copy reads `cstate[e]` on thread `(e mod 256)` (`blockDim.x = kPrepThreads = 256`);
- the conv slide writes `cstate[e]` on the thread owning channel `e mod C`, i.e. thread
  `((e mod C) mod 256)`.

When `C mod 256 == 0` those threads coincide and program order saves it. When `C mod 256 != 0` they
differ over part of the range, and with no barrier between them this is a plain read-write data race on
global memory - undefined behaviour, and a direct threat to the bit-identity the whole feature is gated
on.

Reachability (`win != nullptr` AND `w >= 2` AND `C mod 256 != 0`), with `C = gdp_channels(s) =
h*d + r*h*(d+v)`:

- **nano / production** (d=128, h=24, v=64, r=3, conv=4): C = 16896, `16896 mod 256 = 0` -> reader
  thread == writer thread for every element -> **no race**. Production decode and verify are immune.
- **tiny / the test model** (d=128, h=2, v=64, r=3, conv=4; `num_householder` is fixed 3,
  `models/nemochonk/loader/gguf_loader.hpp:113`): C = 1408, `1408 mod 256 = 128 != 0` -> the tap row
  `[C, 2C) = [1408, 2816)` is read on thread `(e mod 256)` and written on thread `((e-1408) mod 256)` -
  different threads, no barrier. CONCRETE: element 1408 is read by thread 128 in the window copy and
  written by thread 0 in the next position's conv.
- The model test's single-conversation verify steps (`tests/model_test.cpp:246` `[t20 t21]` w=2 and
  `:253` w=3, both R=1, switch ON) run exactly this shape on the device kernel, so the race is live in
  `nemochonk_model_test` under a GPU build. The unit test does not catch it: its windowed prep cases are
  nano (immune) and the small geometry at w=1 (no next position), and it runs the CPU twin anyway.

Why nothing runnable here catches it: the CPU twin (`models/nemochonk/kernels/gdp_cpu.cpp:138-188`) is
single-threaded - its window copy is a `memcpy` that completes before the next position's conv,
sequentially - so the CPU unit test and the CPU model test pass regardless. The device kernels are built
but not run in this environment (the card rule). So the race is unexercised by every test I can run, and
the report's "the device kernels are bit-identical by construction" does NOT hold for `C mod 256 != 0`
geometries.

Why it blocks: the manager's first owed card item (REPORT section 5.1) is `nemochonk_model_test` under a
GPU build with the switch on - the tiny geometry, the R=1 verify window, the race. If it manifests on a
card, the window's conv slot receives a half-slid state and the verify output misses the golden bar - a
non-deterministic false failure attributed to the fused path. Merging a known data race in the kernel
whose entire claim is bit-identity is not safe, and the fix is one line.

Fix: add `__syncthreads();` after the window-copy loop (`gdp.cu:168`), inside the `if (win != nullptr)`
block. `win` is a uniform kernel parameter, so every thread of the block reaches the barrier; it orders
position j's window-copy reads before position j+1's conv writes. (An unconditional barrier at the end of
the per-position loop body is equivalent, at a small decode-step cost.) The CPU twin needs no change.
After the fix: rebuild and re-run the CPU tests (they must stay 65/65, 28/28, 989/989), rebuild the
device targets, and the on-card parity run then exercises the fixed kernel. This is the only blocking
finding and it is a code change in the coder's hands - no manager action, no missing tool, no scope call.

## Checks that are clean (with the evidence)

- **Feature OFF is unchanged.** With `NEMOCHONK_GDP_FUSED=0` (or `NcOptions::gdp_fused=false`) `fused` is
  false and `gdp_layer` runs the plain chain verbatim - the conv loop / `seq_conv`, `gdp_silu_inplace`,
  the three split `copy2d`, the two `gdp_l2_norm`, `gdp_beta_gate`, `gdp_decay_prep`, the per-position
  `gdp_step` loop with its window `dev::d2d`, and `gdp_silu_inplace` + `gdp_out_norm`
  (`models/nemochonk/model/nc_model.cpp:829-855, :871-881, :891-894`) are the base's code, only wrapped
  in the `if (!prep_done)` / `if (!step_done)` / `else` arms. The OFF-arm model test is 989/989 and
  byte-identical to the ON arm (my A/B diff empty).
- **No new locks, no nested acquire, no stdout interleaving.** The change adds no mutex; the only
  synchronisation is the kernels' `__syncthreads` (block barriers, reached uniformly - the prep's
  position loop and its `win` block are uniform across the block, the step kernel has none, the
  out-norm's is copied from the plain kernel). No `printf`/stdout in the kernels or the wiring; the
  tests' stdout is single-threaded test code.
- **Generated file untouched.** `serve/qfn_engine.py` (and `engines/qfn/serve/server.py`,
  `tools/saguaro/extract_qfn_engine.py`) are not in the diff - the generator rule is vacuous here.
- **Tests exercise the change.** `gdp_fused_test` pins every fused entry byte-identical to the chain it
  replaces: prep vs the conv/silu/split/l2/beta/decay sequence at four shapes, step vs the per-position
  `gdp_step` loop plus its checkpoint and window slots at five shapes, out-norm vs silu +
  `gdp_out_norm`, every decline writing nothing, and the NR2 draft/rollback identity through the fused
  step's in-kernel slots. The checkpoint slot arithmetic (`slot0 + t*r + u + 1`) and the window slot
  layout (state at +0, conv at +`gdp_elems` = +`d*h*v`; `models/nemochonk/model/nc_state.cpp:25`) match
  `gdp.hpp`'s contracts and the model's `dev::d2d` replacements. The step and out-norm kernels are
  race-free (each thread owns a disjoint `(row, head, j)` column; the out-norm reduction is the plain
  kernel's). GAP, folded into M1: no runnable test exercises the device prep's concurrency.
- **No paths outside the repo, no secrets.** The code reads only env vars and adds no file paths. The
  only absolute paths in the diff are the HIP-check toolchain command quoted in
  REPORT-nc-speed-gdp-fused.md (the brief's own command) - documentation, not a runtime path; the code
  tree has zero. The secrets scan hits are the word "token" in kernel comments and the report's own
  no-secrets claim.
- **Commits** are per part (kernels+test, model wiring, report) plus the merge; author Ken Sanislo, no
  Co-Authored-By / session / assisted-by trailers.

## Plan conformance

| item (PLAN-nc-speed-gdp-fused.md) | status |
|---|---|
| Merge saguaro/q1-nc-speed-mmvq first (passed review) | done - 70186d142, clean, every mmvq file byte-identical to the reviewed tip ddc76062e |
| Port R2's design (state in registers, snapshots written from inside), quoting the QFN reference | done - `gdp_step_fused` holds the column in registers across the positions and writes the checkpoint + window slots from inside (`gdp.cu:198-231`, `gdp_body.inc` `gdp_step_col_s`); the QFN citations are quoted in REPORT section 1 and accurate at HEAD. The port is three launches (prep / step / out-norm-silu), not upstream's one, because the warp-sharded state changes the contract-sum order and would break this tree's bit-identity gate - the report justifies this, and the plan's gate is bit-identity, so the register-resident column is the right reading. |
| sm_75 / sm_61 / HIP / Metal-safe, no warp-size assumptions (HIP wave64 included) | done - plain FP32, `__shfl_*_sync` via the hip_compat width-32 layer (`include/maya/hip_compat/intrinsics.hpp:20-23,288-290`; wave64 maps each 32-lane subgroup separately), `__syncthreads`, no WMMA / no arch feature. sm_75 build rc 0 (mine); HIP syntax check rc 0, models/ 35/35 (mine). The sm_61 build needs the manager's CUDA 12.x host (CUDA 13 dropped sm_6x) - disclosed in REPORT section 4, the same hand-off the mmvq review took; the design constraint itself is met. |
| Behind a switch, defaulting ON only if greedy-identical to the old path | done in form, NOT yet earned in substance - `NEMOCHONK_GDP_FUSED=0` and `NcOptions::gdp_fused=false` both force the plain chain (`nc_model.cpp:739-744, :816`), default ON. Greedy-identity is proven on the backends testable here (unit test byte-identical; model test's two arms byte-identical) and the device kernels share `gdp_body.inc`'s column body - BUT M1's race means the device prep is NOT bit-identical for `C mod 256 != 0` geometries, so the "only if greedy-identical" gate is not robustly met for the device path until M1 is fixed and the on-card parity passes. |
| Unit test: fused vs unfused state + output bit-identical on random inputs (CPU reference where one exists) | done - `nemochonk_gdp_fused_test`, 65/65 (re-run); the plain chain it compares against is itself pinned against f64 by `gdp_test`. |
| CPU build + tests | done - fresh CPU build rc 0; gdp_fused 65/65, gdp 28/28, model 989/989 both arms (re-run). |
| Card A/B owed - write what it must show (decode tok/s solo + 2 chats, per-card idle at 10 Hz) | done as a written obligation - REPORT section 5.2 names exactly that, fused vs `NEMOCHONK_GDP_FUSED=0`, the same greedy walk, per-card idle sampled at 10 Hz before and during. The run itself is the manager's (no card here). |
| Commit per part; REPORT-nc-speed-gdp-fused.md | done - 825bb430c / e83ad25a8 / b91a1840b + the merge; the report exists and is tracked. |

Every plan item is accounted for; no item is skipped. The FIX-FIRST is M1's data race, not a conformance
gap - but M1 does undercut the switch row's "greedy-identical" claim for the device path, which is why
the verdict is FIX-FIRST rather than a merge.

Rules checked: none touched - plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from
this worktree and its history (as in the two prior reviews), spec.lock carries no GDP/nemochonk/kernel
rule, and the diff changes no spec-locked behaviour (a kernel fusion behind a switch; the feature-OFF
path is byte-identical).

## GPU work left to the manager (none runnable here; listed per the brief)

1. On-card bit parity, each card (T4, 9070 XT; P40 via the CUDA 12.x host): `nemochonk_gdp_fused_test`
   65/65 under a GPU build, and `nemochonk_model_test` + `nemochonk_gdp_test` + the nemochonk-labelled
   suite with the switch on AND with `NEMOCHONK_GDP_FUSED=0` - AFTER M1's barrier fix, so the
   tiny-geometry R=1 verify window is not a race. (REPORT 5.1.)
2. The decode A/B: per card, decode tok/s solo + 2 chats, fused vs `NEMOCHONK_GDP_FUSED=0`, the same
   greedy walk (outputs identical), per-card idle at 10 Hz sampled before and during, samples kept with
   the numbers. (REPORT 5.2; the plan's 5-8 %.)
3. The register-pressure check: `nvcc -Xptxas -v` on gdp.cu - the step kernel's `float s[128]` must stay
   in registers; a spill is the signal to revisit the column's shape, not its order. (REPORT 5.3.)
4. The P40 (sm_61) build on the CUDA 12.x host + the same parity test there. (REPORT 5.4.)

REVIEW-RESULT.md is the only file written and committed; no code edited, no GPU touched, nothing outside
the worktree.