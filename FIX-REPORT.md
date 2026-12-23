# FIX-REPORT - nc-speed-gdp-fused (response to REVIEW-RESULT.md)

Verdict acted on: **FIX-FIRST**. The review carried exactly one finding - **M1 (HIGH)**, a data race in
`gdp_prep_fused_kernel` - and **no nits**. (The "four nits" in `ddc76062e`'s commit message belong to the
already-merged, already-reviewed `saguaro/q1-nc-speed-mmvq` branch; this review scoped that portion out as
byte-identical to its reviewed tip and said so - "this review is about the gdp-fused work." Nothing in this
review asks for a nit fix.) Every finding is addressed below; the one code change is committed as `f7dda2448`.

Constraint honored throughout: no GPU touched. CPU-only tests and build-only device compiles here; the
on-card runs are listed for the manager at the end and were **not** run.

## Finding -> what changed (or why not)

### M1 - HIGH - data race in `gdp_prep_fused_kernel`: window conv-copy not separated from the next position's conv

**Fixed.** `models/nemochonk/kernels/gdp.cu`, one line added at `gdp.cu:169`, inside the
`if (win != nullptr)` block, immediately after the window conv-copy loop:

```cuda
if (win != nullptr) {   // the position's conv state into slot j + 1's conv half (the d2d replaced)
    float* wconv = win + (size_t) (j + 1) * win_slot + (size_t) d * h * v;
    for (int64_t i = threadIdx.x; i < ce; i += blockDim.x) wconv[i] = cstate[i];
    __syncthreads();   // this copy's reads of cstate finish before the next position's conv slides it
}
```

Why this is the right and complete fix, per the review's own analysis:

- The race was position `j`'s window-copy **read** of `cstate[0, ce)` (`gdp.cu:168`) against position
  `j+1`'s conv **write** of the same range (`gdp.cu:159-164`), with no barrier between them. The copy reads
  `cstate[e]` on thread `(e mod 256)`; the conv slide writes `cstate[e]` on thread `((e mod C) mod 256)`.
  When `C mod 256 != 0` those differ over part of the range - a plain read-write race on global memory.
- `win` is a uniform kernel parameter, so **every** thread of the block reaches the new `__syncthreads()`;
  it is not a divergent barrier. It orders position `j`'s window-copy reads before position `j+1`'s conv
  writes, which is exactly the ordering the review's fix specifies.
- Placed inside the `win` block (not unconditionally at the loop tail) so the no-window path - the decode
  step and every shape that declines the window - pays no extra barrier. The review noted an unconditional
  end-of-loop barrier would be equivalent at a small decode-step cost; the in-block placement is the
  cheaper of the two and is what the review's "Fix" paragraph directs.
- **The CPU twin needs no change** (`models/nemochonk/kernels/gdp_cpu.cpp:165-168`): it is single-threaded
  and its window copy is a `std::memcpy` that completes before the next position's conv, sequentially - the
  review confirms this and I verified it at HEAD. Left untouched.

Reachability the fix closes (from the review, re-stated for the record): production / nano
(`C = gdp_channels = 16896`, `mod 256 = 0`) was always immune - reader thread == writer thread for every
element. The tiny test geometry (`C = 1408`, `mod 256 = 128`) raced, and `nemochonk_model_test`'s single-
conversation R=1 verify steps (`tests/model_test.cpp:246` w=2, `:253` w=3, switch ON) run exactly that shape
on the device kernel. With the barrier, the device prep is now race-free for **all** geometries, which is
what the switch's "default ON only if greedy-identical" gate required for the device path.

### Everything else in the review

The review's remaining sections are "Checks that are clean (with the evidence)" and the plan-conformance
table - no findings, no requested changes. The generated-file rule is vacuous here: `serve/qfn_engine.py`,
`engines/qfn/serve/server.py` and `tools/saguaro/extract_qfn_engine.py` are not in the diff and I did not
touch them. No `BLOCKED.md` is warranted: the one blocking finding was a code change in my hands, with no
missing tool, file, access, model, or manager-only decision.

## What I re-ran after the fix (CPU + build only; no card touched)

| check | command / target | result |
|---|---|---|
| CPU build | `ninja` in `scratch/build-cpu` (Release, `MAYA_ENABLE_CUDA=OFF`, tests ON) | rc 0, "no work to do" - `gdp.cu` is not in the CPU backend (`NEMOCHONK_BACKEND_CPU` compiles `gdp_cpu.cpp`), so the fix does not reach this build; the CPU twins are unchanged and still correct |
| fused unit test | `nemochonk_gdp_fused_test` | rc 0, **65 checks, 0 failed** |
| plain gdp test | `nemochonk_gdp_test` | rc 0, **28 checks, 0 failed**, worst f32-vs-f64 rel 6.27e-07 |
| model test, switch ON (default) | `nemochonk_model_test` | rc 0, **989 checks, 0 failed** |
| model test, switch OFF | `NEMOCHONK_GDP_FUSED=0 nemochonk_model_test` | rc 0, **989 checks, 0 failed** |
| model A/B | `diff` of the two arms' outputs (`scratch/fix-model-ab.diff`) | **empty** - the two arms are byte-identical |
| CUDA build (sm_75) | `ninja nemochonk_kernels nemochonk_gdp_fused_test nemochonk_gdp_test nemochonk_model_test` in `scratch/build-cuda` (CUDA 13.1 nvcc, `CMAKE_CUDA_ARCHITECTURES=75`) | rc 0, `gdp.cu.o` recompiled, **zero warnings** - built, **not run** (the card's rule) |
| HIP syntax check | `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16 --build-dir scratch/hip-syntax-fix` | rc 0 - **models/ 35 of 35** clean (and app, engines/qfn, ggml, runtime, scratch, src, tests, tools all clean) for gfx1201 |
| env ban gate | `python3 tools/check_env_ban.py` | rc 0 - 3139 reads, all in the allowlist |
| env switch gate | `python3 tools/gen_env_switch_table.py --check` | rc 0 |

These reproduce the review's own numbers exactly (65/65, 28/28 at 6.27e-07, 989/989 both arms, sm_75 build
rc 0 zero warnings, HIP 35/35), confirming the one-line barrier regressed nothing on the paths testable
here. The device kernels are built but not run in this environment, so the on-card parity below is what
exercises the fixed kernel for real.

## GPU work left to the manager (none runnable here; listed per the brief)

These are the review's owed card items, now that M1's barrier is in. None were run here - the cards serve
other work.

1. **On-card bit parity, each card** (T4, 9070 XT; P40 via the CUDA 12.x host): `nemochonk_gdp_fused_test`
   65/65 under a GPU build, and `nemochonk_model_test` + `nemochonk_gdp_test` + the nemochonk-labelled suite
   with the switch on **and** with `NEMOCHONK_GDP_FUSED=0`. This is the run that exercises the fixed device
   prep on the tiny geometry's R=1 verify window - the shape M1's race lived in. (REPORT 5.1.)
2. **The decode A/B**: per card, decode tok/s solo + 2 chats, fused vs `NEMOCHONK_GDP_FUSED=0`, the same
   greedy walk (outputs identical), per-card idle sampled at 10 Hz before and during, samples kept with the
   numbers. (REPORT 5.2; the plan's 5-8 %.)
3. **The register-pressure check**: `nvcc -Xptxas -v` on `gdp.cu` - the step kernel's `float s[128]` must
   stay in registers; a spill is the signal to revisit the column's shape, not its order. (REPORT 5.3.)
4. **The P40 (sm_61) build** on the CUDA 12.x host + the same parity test there. (REPORT 5.4; CUDA 13
   dropped sm_6x, so this needs the manager's CUDA 12.x host.)

## Rules honored

- No GPU touched: no CUDA/HIP test binary run, no engine, no `nvidia-smi` load. Device code was built
  (CUDA sm_75, HIP syntax check) but never executed.
- Stayed inside the worktree: every path relative; the only absolute paths are the two the brief itself
  names for the HIP toolchain (`/data/llm/toolchains/rocm-7.1-syntax`,
  `/data/llm/toolchains/llama.cpp-3cf03257`) and the CUDA compiler the build already used
  (`/usr/local/cuda-13.1/bin/nvcc`). Temp files and logs are under `scratch/` (`scratch/fix-*.log`,
  `scratch/fix-*.out`, `scratch/fix-model-ab.diff`, `scratch/hip-syntax-fix/`).
- Ran only the test modules the plan / review name, one at a time.
- Did not edit `serve/qfn_engine.py` by hand (it is not in the diff; the generator rule is vacuous).
- Committed the fix with `git add` of the one changed file (never `git add -A`); no Co-Authored-By /
  Claude-Session / Assisted-by trailers.
- Worked alone: no sub-agents.

## Commit

- `f7dda2448` - nc-speed-gdp-fused review fix M1: the one `__syncthreads` in `gdp_prep_fused_kernel`
  (`models/nemochonk/kernels/gdp.cu`, +1 line) plus the re-run evidence in its message.