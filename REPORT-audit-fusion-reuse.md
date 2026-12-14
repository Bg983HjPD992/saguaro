# REPORT-audit-fusion-reuse — C5, the fusion-reuse audit (1.3.10 fix check)

Base: saguaro/q1-rel-139 (= v1.3.9), worktree commit 29b4387f77. Plan: PLAN-audit-fusion-reuse.md (§2 C5 of
REPORT-up-forks-1213.md, extracted from git branch saguaro/q1-up-forks-1213 into scratch/ — the run brief
forbids reading outside the worktree, and the brief itself says the git history carries what is needed).

## Verdict

**DOES-NOT-APPLY.** The wrong-output class — a fusion that fires across a REUSED/aliased intermediate tensor
and writes the wrong value (llama.cpp #34108 a420321aa41a, #34163 5feeada592b0, #34089 7b9a6d7ec0d2) — does
not exist at any fusion site the plan names. Every fusion input/output pair in the tree is either disjoint by
arena/dalloc construction, or in-place by design with a per-element same-thread read-before-write structure,
or guarded by a documented rule that every call site upholds (traced per site below). No code change was made
(the plan: "no code change until a gap is found"; no gap found).

## The checklist (the three upstream fixes) and the verdict per item

1. **#34108 (metal: NORM fusion rejected when the intermediate is reused)** — DOES-NOT-APPLY. No fusion in
   this tree fires across a reused intermediate: see the per-site evidence below. The single-token GR entry
   even carries the check as a runtime guard: `fused_gr.cu:2513` rejects `a.apply && a.inj_prev ==
   a.inject_out` (fail-fast, exit) — the exact shape of the upstream fix, already present.
2. **#34163 (cuda: do not fuse rms_norm_mul_rope when norm or mul is reused)** — DOES-NOT-APPLY. The closest
   counterpart is ik2's FUSED_RMS (`attn_res_rms_f16`), whose scalar kernel re-reads each state row per query
   after the previous query's output write (`src/ik2/ik2_kernels.cu:825-837`) — the wrong-output shape IF an
   output aliased a state. It never does: all ~20 call sites write disjoint buffers (evidence below).
3. **#34089 (accept fully-read sources in the fusion overlap check — the too-strict direction)** —
   DOES-NOT-APPLY for correctness. There is no automatic overlap-check scheduler in this tree to be too
   strict: fusions are hand-written with explicit contract checks that DECLINE to fire and fall back to the
   unfused sequence (`engines/qfn/src/kernels/cuda/gdn_conv_fuse.cu:107-152` returns false -> the caller runs
   the three-kernel sequence, `engines/qfn/src/core/layer.cpp:319-336`; the verify-window conv+ab fusion
   requires `n <= kVerifyMaxT`, `engines/qfn/src/core/verify.cpp:1865`). The "too strict -> missed speedups"
   direction is a performance matter, not wrong output; nothing to fix here.

## Evidence, per anchor (file:line, the reasoning)

### fused_gr — the GR/hc read with the sigmoid fused in (anchor fused_gr.cu:64/:140/:211)

The anchors: `sigmoidf_` at `engines/qfn/src/kernels/cuda/fused_gr.cu:64`, the gate `gw[c] = 2*sigmoid(inj_prev/HC)`
inside `gr_down_kernel` at :140, and the pending-write fold `rv = fmaf(bo_prev, 2*sigmoid(inj_prev/HC), rv)`
inside `gr_up_kernel` at :211. The fusion reads `inj_prev`, `bo_prev`, `R` and writes `R_out`, `inject_out`,
`rs`, `lo`, `mixed`, `q8_mixed`.

- **The documented rule**: `engines/qfn/include/strata/kernels/fused_gr.hpp:16-17` — "`inj_prev` and
  `inject_out` must be different buffers (every block reads the former while one block writes the latter)."
  The hazard is real (the down kernels read `inj_prev` in every block while the inject block writes
  `inject_out`), and the rule HOLDS at every call site:
  - `engines/qfn/src/core/verify.cpp:1707` `gr_read_group(0, pending, inj2_, inj_)` and :2352
    `gr_read_group(1, true, inj_, inj2_)` — the two are separate arena takes (`verify.cpp:1090`).
  - `engines/qfn/src/core/mtp.cpp:1368-1375` and :1975-1982 — `apply = true`, `inj_prev = inj_ + t*HC`,
    `inject_out = inj2_ + t*HC`; `inj_`/`inj2_` are separate takes (`mtp.cpp:593`).
  - `engines/qfn/src/core/mtp.cpp:1243-1245` — `apply = false` (so `inj_prev` is never read; the kernels
    guard on `a.apply`, e.g. `fused_gr.cu:146/:210`), `inject_out = inj_ + t*HC` per token.
  - `engines/qfn/src/core/layer.cpp:4263` (`inj_prev = bb.inject2`, `inject_out = bb.inject`) and :4286 (the
    mirror) — `BlockBuffers.inject`/`.inject2` are separate bump-arena takes (`layer.cpp:4154`).
  - Where `inject_out` is a SHARED single-HC dummy across tokens — `verify.cpp:2854` (`head_inj_`),
    `mtp.cpp:1494` (`dummy_inj_`) — `w_inject` is nullptr at the same site (`verify.cpp:2850`,
    `mtp.cpp:1492`), and EVERY kernel variant guards the `inject_out` write on `w_inject`
    (`fused_gr.cu:175`, :329, :756, :1572, :1613, :1819, :1936), so the dummy is never written. The
    understanding is documented at `mtp.cpp:2094-2096`.
- **In-place `R_out == R`** (`fused_gr.hpp:25-26`, "in place when apply"): safe by construction. Each up
  kernel block owns columns `[d0, d0+UPM_COLS)` of every stream (`fused_gr.cu:212` comment; `d0 =
  blockIdx.x * UPM_COLS` at :388/:466/:564), so element `i` is read (:408) and written (:432) by the SAME
  lane, read before write; no other block or launch touches it while the kernel runs (the norm/down kernels
  are separate launches that only read `R`).
- **SAGUARO_QFUSE** (the up kernel also writes `mixed`'s q8_1 image): the destination `q8_mixed` (`xq_`
  `verify.cpp:1095`, `nat_xq_` :1120) is disjoint from `mixed` (`mixed_` :1089) — all separate bump-arena
  takes (`verify.cpp:1077-1133`). The cross-block counter tail (`gr_q8_tail`, `fused_gr.cu:242-268`) is the
  fenced threadFenceReduction shape; the in-block q32 variants read `mixed` back only after their own
  `__syncthreads` (`fused_gr.cu:2010-2015`).
- **Entry validation**: `fused_gr_read_multi` checks every required pointer and the weight-pointer agreement
  across tokens (`fused_gr.cu:2345-2351`); `fused_gr_read` additionally rejects the `inj_prev == inject_out`
  alias (:2513). See Open questions for the one asymmetry found.

### verify.cpp:838 — the HC-Q8 coalesced read (anchor)

`verify.cpp:838` is `Verifier::init`, which pushes the `SAGUARO_HC_Q8_COALESCED` switch into the card's
device symbol at :850 (`q8_coal_init`, once per card, OUTSIDE any graph capture — the bl38 HIP fix,
`fused_gr.hpp:76-81`, `fused_gr.cu:1647-1651`). The loader itself (`engines/qfn/src/kernels/cuda/q8_warp_load.cuh`)
is a pure WEIGHT-load path: a warp reads the same 136-byte Q8_0 window as aligned u32 words and redistributes
the bytes by shuffles — "The outputs are byte for byte what q8_ld16 reads" (`q8_warp_load.cuh:9-10`). No
intermediate tensor is involved, fused or otherwise, so the #34108/#34163 class cannot arise here. The
preconditions are enforced: 4-byte-aligned window bases by `static_assert` (`fused_gr.cu:1657`), the
wave64 gate `warpSize == 32` (`fused_gr.cu:1678`, :1806), and the dot/sum orders untouched.

### ik2 — conv4_fused and FUSED_RMS (anchors ik2_kernels.cu:501-505, :609, :709, :763)

- **conv4_fused** (`src/ik2/ik2_kernels.cu:505`), rule "y must not alias x" at :504. The rule holds at every
  call site:
  - `conv4_res` (`ik2_kernels.cu:7980-7993`) launches it with `x = W.tmp` and `y = r_out`/`h_out`; every
    caller passes `W.r`/`W.h` (`src/ik2/ik2_main.cu:3224`, :3226, :3917, :10163, :10166, :10254, :10567,
    :10657, :10723, :10924 — `r_out`/`h_out` arrive as `W.r`/`W.h` from :10150, :10244, :10420, :10929,
    :11152-11153, :11182). `W.h`, `W.r`, `W.tmp` are disjoint `dalloc`s (`ik2_main.cu:13906`) or disjoint
    256-aligned `big_carve` takes (`ik2_main.cu:10963-10965`).
  - The non-fused `mv1c` epilogue (`ik2_main.cu:1281`, :1290) passes `x = y + cv->r0` with the conv output
    at `cv->y`; every `mv1c` site sets `cv->y` to `W.kconv`/`W.vconv` (`ik2_main.cu:13909-13910`) or `W.r`
    (:5509) — disjoint from the product's `y` (`W.qkv`/`W.kk`/`W.vv`/`k_p`/`v_p`/`W.tmp`) and from `x`.
  - The fused `mv_q8p_kernel` epilogue (`mv_conv_row`, `ik2_kernels.cu:5253-5270`): same disjointness; the
    conv history is read (:5256) and written (:5266-5268) by the same warp that owns the row.
  - The large-T path (`conv4_tiled_kernel` + `conv4_hist_kernel`, `ik2_kernels.cu:539-579`): the hist
    kernel's "in place: it reads rows past the ones written" (:575) is safe because `x` (`k_p`/`v_p`) and
    `hist` (`Ly.h_k`/`Ly.sc_k`) are separate buffers at every site (`ik2_main.cu:2942-2997`).
- **FUSED_RMS** (`attn_res_vec4_kernel` template at `ik2_kernels.cu:609`, output branch :709, scalar kernel
  :763): the scalar kernel reads each state row TWICE — pass 1 for the sums (:772-792), pass 2 per query
  interleaved with the output writes (:806-837). Had an output (`outs.y32[qi]`/`outs.y16[qi]`) aliased a
  state, query 1 would read query 0's output: the #34163 shape exactly. It never does — the ~20 call sites
  (`ik2_main.cu:2880`, :2887, :3935, :5369, :5524, :5727, :8161, :8425, :8550, :8870, :8978, :9009, :9874,
  :9965, :10012, :10031, :10179, :10438, :11163, :11201) write `W.xq`/`W.xk`/`W.xv` (the `x3` triple,
  :8139), `W.x16`/`W.xk16`/`W.xv16` or `W.xq16_sup`, while the states are `W.blocks`/`W.h`/`W.r`/`W.lp_bank`
  — all disjoint `dalloc`s (`ik2_main.cu:13906-13920`). The vec4 kernel (:709-759) reads every state value
  into registers before its first output write.
- **In-place RMS uses** (`rms_f16_jobs` with `x3` as both input and `y32`, `ik2_main.cu:8155-8156`; `W.xq`
  in place at :5523): safe per element — `rms_impl_row` (`ik2_kernels.cu:232-269`) gives each `d` to exactly
  one thread (`d = tid; d += kBlk`), pass 1 completes under the block barrier before pass 2 writes, and the
  write follows the read of the same element in the same thread.

### GDN conv fusion (anchor gdn_conv_fuse_test.cpp)

- **qe5's fused epilogue** (`engines/qfn/src/kernels/cuda/gdn_conv_fuse.cu`): the conv + SiLU ride in the
  qkv GEMV's epilogue and the intermediates (`b.qkv`, `b.conv_out`) are NEVER materialised (:4-11) — the
  value flows through a register, so there is no intermediate to reuse. The per-channel state slide is lane 0
  of the owning warp only (:90-95, "The slid state and `out[o]` are both lane 0's"). The call site
  (`engines/qfn/src/core/layer.cpp:314-318`) passes `out = b.h`, inputs `b.x_q8_0`/`b.x_q8k`, state
  `b.conv_state` — disjoint slices of the 16-part GdnBuffers arena (`layer.cpp:273`). Out-of-contract forms
  are DECLINED (return false -> the unfused sequence runs, :107, :129-152, `layer.cpp:319`).
- **fused_pre's conv+L2** (`engines/qfn/src/kernels/cuda/fused_gdn.cu:79-99`): `hist` is read before it is
  written per channel by the single thread owning that channel (:84-88); call site `layer.cpp:328`
  (`b.conv_state`/`b.qkv`/`b.h` disjoint). `gdn_step_norm_kernel` (:21-77) updates the state in place with
  one thread per element (:39-58); call site `layer.cpp:412` (`q`/`k`/`v` are views of `b.h`, output `b.y`
  — a disjoint take).
- **SAGUARO_FUSE_CONVAB** (the verify window's conv+ab fusion, `engines/qfn/src/kernels/cuda/verify_kernels.cu:210-226`):
  a launch-level fusion only — the two bodies "read different inputs (the qkv projection and the layer
  input) and write different outputs" (:210-212); no dataflow crosses between them. Call site
  `verify.cpp:1883-1887` passes `qkv`/`hb`/`conv`/`xm`/`gate`/`beta` from disjoint window-arena takes
  (`verify.cpp:1089-1099`), and the fusion declines a wide window (`n <= kVerifyMaxT`, :1865).
- **The plan-named test**: `engines/qfn/src/kernels/gdn_conv_fuse_test.cpp` pins the shared expressions
  (`gdn_conv_dev.cuh`) against transcriptions of the two standalone kernels, bitwise, multi-step, every
  d_conv — the CPU half of the GDN fusion's discipline. Built and run (see Tests).

### Graph capture (anchor generate.cpp:17)

`engines/qfn/src/program/generate.cpp:17` is the driver's "48 captured layer graphs" line. The capture path
adds no fusion decision of its own: `Verifier::capture` (`engines/qfn/src/core/verify.cpp:3057-3088`) wraps
`record_window` — the same host code that issues the fused launches above, with the same fixed, disjoint
arena pointers (`verify.cpp:1077-1133`) — between `begin_capture`/`end_capture`; `GraphRegistry`
(`engines/qfn/src/core/graph.cpp:105-127`) records a body once and replays it; `session_capture`
(`engines/qfn/src/core/session.cpp:584+`) does the same per layer. There is no capture-time scheduler that
could misjudge reuse; the disjointness verified above is a property of the arena allocation and persists
across replays. The one capture-specific hazard on record — a `cudaMemcpyToSymbol` inside a capture failing
on HIP — is already fixed by pushing `q8_coal_init` out of the launch path into `Verifier::init`
(`verify.cpp:850`, `fused_gr.hpp:76-81`, `fused_gr.cu:1647-1651`).

## What changed

Nothing. No source, test, build or doc file was changed; the verdict is DOES-NOT-APPLY and the plan forbids
a code change until a gap is found. No NOTICE.md credit is owed (no upstream fix was ported). This report is
the only file written and committed.

## Tests run

- `gdn_conv_fuse_test` (the plan-named module, CPU only): built with
  `g++ -O2 -std=c++17 -I engines/qfn/include -o scratch/gdn_conv_fuse_test engines/qfn/src/kernels/gdn_conv_fuse_test.cpp`
  and run. Result: **OK, exit 0** — dc=2/3/4/5, 8 steps x 512 channels, output + slid state bitwise
  identical at every step; tap order + slide direction pinned; the SiLU double-vs-float sample set is
  non-vacuous (230,313 of 1,000,000 samples differ in the last bits).
- No other test module was run (the plan names none; the verdict needs no fix test). No GPU was touched: no
  CUDA/HIP binary built or run, no engine, no nvidia-smi.

## Card tests owed (shape, arms, bar)

NONE owed by this verdict — there is no code change and no gap. For the record, the existing GPU-side tests
that already back the audited claims (the manager's call whether to run any; none were run here):
`fusions_parity` (the GDN conv fusion bitwise vs the standalone sequence, `gdn_conv_fuse.cu:19-20`),
`gr_parity` (the fused_gr variants bitwise vs the plain read, `fused_gr.hpp:82-93`), `hc_q8_load_bench
--check` (the coalesced loader bitwise, `q8_warp_load.cuh:24-25`), `gdn_parity` (fused_gdn vs the standalone
kernels). The up-forks report's §9 item "C5/I12/I8 static-first ... runtime parity tests on the affected
kernels only after a gap is found" resolves to: no gap, no runtime test required.

## Open questions

1. **The one asymmetry found (latent hardening, NOT a live bug).** `fused_gr_read` rejects the
   `apply && inj_prev == inject_out` alias at runtime (`fused_gr.cu:2513`); `fused_gr_read_multi`'s entry
   check (`fused_gr.cu:2345-2348`) does not carry the same clause. Every multi-path call site was traced and
   upholds the invariant (verify.cpp:1707/:2352 via disjoint inj_/inj2_; mtp.cpp:1247/:1377/:1496/:1984/
   :2099/:2109 via disjoint buffers, apply=false, or w_inject=nullptr; prefill.cpp:6275 via
   w_inject=nullptr; the parity/bench harnesses allocate their own disjoint buffers), so the bug does not
   exist here — but if the manager wants the belt-and-suspenders shape upstream took, the smallest fix is one
   clause in the multi entry's rejection list: `(x.apply && x.inj_prev == x.inject_out)`, same fail-fast as
   :2513. Left uncommitted per the plan's "no code change until a gap is found".
2. Nothing else. The #34089 direction (a check too strict -> missed speedups) has no counterpart here: there
   is no automatic overlap-check scheduler, and the contract-based declines fall back to the unfused
   reference sequence, so a declined fusion costs launches, never correctness.

## Run-brief compliance

No GPU use of any kind. No path outside the worktree was read, listed or written (the reference report came
from this repo's own git history, branch saguaro/q1-up-forks-1213, into scratch/ — gitignored, uncommitted).
Only the plan-named test module was run, once. Relative paths only. No cd, no git stash, no pkill/pgrep, no
sub-agents, no questions asked. scratch/ holds the working files (the extracted reference report, the test
binary) and stays uncommitted per the brief.