# REPORT-port-hip-v3-attn (1.3.8, shortlist-138 §3) - HIP Wave32 V3 decode attention (Strata #9519)

## 1. What the task was

PLAN-port-hip-v3-attn.md: Strata #9519 "HIP Wave32 V3 decode attention, int8 KV" (open). Our V3 decode
attention (`attn_chunk_q8_v3_kernel`, the reduced-shuffle INT8 kernel behind `SAGUARO_ATTN_V3`) was CUDA-only;
the port = compile it for HIP wave32 + a parity run on AMD (the PR's author did not verify output on AMD).
Code-only, no GPU this run; output-changing parts behind a default-off switch; credit MIT code in NOTICE.

## 2. Audit first (the plan's gate) - IT APPLIES

At the base the plan names (saguaro/q1-int-138b, 93ab48d277 - the worktree was one fast-forward behind it;
`git merge --ff-only saguaro/q1-int-138b`, no new commit, nothing of ours lost):

- `engines/qfn/src/kernels/cuda/qsa_decode_attn.cu:374` - inside the V3 kernel's comment block; the kernel
  `attn_chunk_q8_v3_kernel` (:376) and its selector `attn_v3_on()` (:485-504) sat behind
  `#if !defined(__HIPCC__)` (:364 ... :505): CUDA-only, exactly as the plan says.
- The two launch sites were CUDA-only too: `launch_chunks_batch` (:1094) and `qsa_decode_attn_step` (:1286).
- int-138b's 18+ commits touch no attn/HIP file (`git diff --stat HEAD saguaro/q1-int-138b --` the kernel and
  header: empty), so the cited lines are the same at the plan's base as at the worktree's old tip.

The kernel is wave32-shaped by construction (lane = t & 31, sp[h][lane + 32], warp = t >> 5, full-wave32
`__shfl_xor_sync` masks, 256-thread blocks), so it must NOT be built for the gfx906 wave64 compat backend
(`SAGUARO_HIP_GFX906`); the wave32 RDNA backend (`SAGUARO_ENABLE_HIP`, engines/qfn/cmake/hip_backend.cmake:
gfx1100/gfx1101/gfx1200/gfx1201 + the unvalidated wave32 list) is the target.

## 3. What changed

### Part 1 (commit a036032814) - `engines/qfn/src/kernels/cuda/qsa_decode_attn.cu` (+14/-4)

- The kernel + selector guard `#if !defined(__HIPCC__)` (:364) becomes `#if !defined(SAGUARO_HIP_GFX906)`:
  CUDA and the HIP wave32 backend compile `attn_chunk_q8_v3_kernel` and `attn_v3_on()`; the gfx906 wave64
  compat build does not (its 64-lane wavefronts break the kernel's lane shape). Both launch sites (:1094->:1104,
  :1286->:1296 after the edit) get the same guard.
- `attn_v3_on()`: on HIP the selector is **opt-in only** - `SAGUARO_ATTN_V3=1` takes the kernel (and prints the
  existing `saguaro attn-v3:` line so a run log shows the switch fired), anything unset or `=0` keeps the
  default kernel; the new `#if defined(__HIPCC__) return false;` branch replaces the CUDA device-probe
  (`cudaDeviceGetAttribute` + `strata::sm75_default`, Turing default since K1), which stays exactly as it was
  on CUDA. **This is the plan's default-off switch for the ported path**: the PR's author did not verify output
  on AMD, so HIP gets no default until the parity run below lands. The `static int on[16]` probe table moved
  inside the CUDA branch (unused there otherwise).
- Comments updated at the kernel guard and the selector to say what HIP gets and why it is opt-in.

No arithmetic moved: the kernel body, the reduce-scatter (`reduce12_gfx906`), `load8<1>`, the softmax and the
value fold are the same code CUDA already runs, and they are bit for bit `attn_chunk_kernel<1>`'s (same
operands, same order, the same xor-16/8/4/2/1 butterfly - the file's own claims at :365-375 and :481-484,
re-read here). On CUDA nothing changes at all: the guards were already true there and the selector's CUDA path
is untouched. The gfx906 build compiles exactly what it compiled before.

### Part 2 (commit 77de4e73ac) - docs + credit

- `docs/SETTINGS.md` (:2502): the `SAGUARO_ATTN_V3` row gains the HIP wave32 clause - `1` is the only way on
  there, no default until an AMD parity run; the gfx906 wave64 compat build does not carry the kernel.
- `NOTICE.md`: a credit paragraph for Strata #9519's framing (MIT License, Copyright (c) the Strata
  contributors), following the tree's #9485 precedent: the PR is open and its diff was unreachable from this
  tree, so **no Strata code was copied** - the kernel, its selector and the switch are this tree's own, newly
  built for the wave32 HIP backend.

No serve/ or generated-file surface: `serve/qfn_engine.py` untouched (and this tree has no
`engines/qfn/serve/server.py` + `tools/saguaro/extract_qfn_engine.py` generator pair - the rule is moot).
`serve/env_switches.py` and `tools/test_repeatable_switches.py` already list `SAGUARO_ATTN_V3`; no new switch
name exists, so no registry row is owed. SWITCH-TABLE.md does not carry this switch (checked; unchanged).

## 4. Tests run (off-card, CPU-only, one at a time) and results

| Check | Result |
|---|---|
| `tools/check_hip_compat.py` (after the code edit) | rc 0 - every CUDA name/header the HIP build compiles has a mapping, no inline PTX, no void* arithmetic (log: scratch/check_hip_compat.log) |
| `tools/check_non_linux.py` | rc 0 - 30 of 31 sources checked, 1 skipped (mtp.cpp, no llama.cpp checkout - pre-existing, the tool names it) (log: scratch/check_non_linux.log) |
| `tools/test_settings_doc.py` | Ran 5 tests, OK |
| `tools/test_repeatable_switches.py` | Ran 5 tests, OK |

Not run, and why:

- `hipcc`/`nvcc` are absent from this box (`command -v` finds neither; the int-138b review re-verified the
  same). The plan's ROCm 7.1 clang at `/data/llm/toolchains/rocm-7.1-syntax` is a path outside this worktree,
  which the run brief forbids opening (the port-strata-dflash2-hip report set the same precedent: "the plan's
  /data/llm paths not opened"). So the `-fsyntax-only` pass over the edited file is **owed to the manager's
  build** (section 5, item 1) - the source gates above parse the file's `#if` chains for gfx1201/gfx1100 and
  pass, but only a compiler sees what the compiler sees.
- The GPU parity runs (section 5, items 2-3) - the card gate the plan requires.

## 5. The manager's card list (the parity run the plan gates on)

1. **Compile gate** (no card needed, but a GPU box's toolchain): build engines/qfn twice -
   `-DSAGUARO_ENABLE_HIP=ON` (wave32, e.g. gfx1201) and `-DSAGUARO_HIP_GFX906=ON` - both must compile
   `qsa_decode_attn.cu` + `qsa_decode_attn_qwen4.cu` clean (the first now carries the v3 kernel; the second
   must not). A CUDA build must also stay clean (its code path is untouched, but the guards moved).
2. **AMD parity run (<=5 min on the card)** - on a wave32 card (RX 9070 XT / gfx1201 or RX 7900 / gfx1100),
   an int8-KV Qwen4 decode, greedy, fixed prompt, twice:
   - run A: `SAGUARO_ATTN_V3=0` (or unset - unset and 0 take the same default kernel on HIP),
   - run B: `SAGUARO_ATTN_V3=1` - its stderr must carry `saguaro attn-v3: int8 decode attention on the v3
     kernel (SAGUARO_ATTN_V3=1)` (the switch fired),
   - the two token streams must be **byte-identical** (the kernel is bit for bit the default's by construction;
     this is the author-unverified-on-AMD check the plan gates on). If they match, a follow-up (not this port)
     may decide whether HIP gets a default; if they do not, `SAGUARO_ATTN_V3=0` stays the only safe setting and
     the kernel needs an AMD-side audit before any default.
3. Optional speed A/B on the same card (the kernel's point is speed): run B's tok/s vs run A's.

## 6. Open questions

1. The HIP wave32 build's compile of the v3 kernel is unverified off-card (no hipcc here; section 5 item 1).
   The kernel's intrinsics are all ones this file's HIP-compiled kernels already use (`__shfl_xor_sync` with
   full masks, `__ldg`, `__expf`, `__half2float`/`__ushort_as_half`, float4/uint2/uint4 reads, `__syncthreads`,
   `__launch_bounds__`), and check_hip_compat's chain evaluation passes - but clang-only failures are exactly
   what a syntax check catches.
2. FMA contraction: HIP's clang may contract `mul+add` differently than nvcc within one expression. Both
   kernels here compute the *same* expressions in the *same* file, so a contraction difference moves the v3 and
   default kernels together (the A/B stays bit-identical); what it could move is v3-on-HIP vs v3-on-CUDA bits,
   which no gate in this tree pins across vendors anyway. The AMD parity run (section 5 item 2) is the gate
   that matters.
3. `qsa_decode_attn_slots` / `qsa_decode_attn_batch_rows` have no v3 path (they never did, on CUDA either);
   unchanged, noted so the parity run's model path is the one that reaches `launch_chunks_batch` /
   `qsa_decode_attn_step`.
4. The pre75 interaction on HIP wave32: with `SAGUARO_ATTN_V3=1` on a gfx103x card (where `pre75_attn()`
   defaults on), v3 now wins the int8 dispatch, mirroring CUDA's "below Turing, =1 replaces the pre75 kernel".
   gfx103x is on the unvalidated list; no action, recorded.

## 7. Disclosures

- No GPU touched: no engine, no test binary, no nvidia-smi; nothing built that needs a device.
- No paths outside the worktree were read, listed or written (the plan's `/data/llm/toolchains/rocm-7.1-syntax`
  deliberately not opened - section 4); the house Python interpreter `/opt/llm/saguaro/.venv/bin/python` ran
  the four checks above; scratch files under `scratch/` only (the two check logs).
- No sub-agents, no questions asked, relative paths only, no `cd`, no `git stash`, no `git add -A`.
- The base fast-forward to saguaro/q1-int-138b (section 2) created no commit of its own.
- Two commits, each naming its files; no Co-Authored-By / Claude-Session / Assisted-by lines. This REPORT is
  committed with `git add -f` past the shared info/exclude (line 1213 names it) - the house way.
- PLAN-port-hip-v3-attn.md left uncommitted (the exclude names PLAN files; the run brief asks only for the
  REPORT to be committed).