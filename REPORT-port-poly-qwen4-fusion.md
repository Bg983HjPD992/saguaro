# REPORT-port-poly-qwen4-fusion — Qwen4 decode + DFlash2 kernel-fusion set (PolyStrata 316008cc7 + eb5ff835a)

Task: `PLAN-port-poly-qwen4-fusion.md` (top-10 item 1 of `REPORT-up-poly-1207.md`). Date: 2026-12-08.
Role: coder, unattended. Base: `saguaro/dev` @ `ec20e9978` (VERSION 1.3.5-dev). Target: 1.3.6.
Source commits: PolyStrata (simplexai-labs) `316008cc7` "[Engine] Optimize Qwen4 strata-poly decode and
DFlash2 throughput (+19-33%)" and `eb5ff835a` "[Engine] wire DFlash2 drafter and fused GDN/GR/QSA decode into
strata-poly Qwen4" — both present in this repo's git history (the Maya/Strata lineage), studied in full
(`scratch/port-poly-qwen4-fusion/{316008cc7,eb5ff835a}.diff`, 7,964 diff lines).

## 0. Verdict (the answer first)

**Item 1 does not reduce to a portable diff on this tree, and nothing was ported.** Element by element the
fusion set is either **NOT APPLICABLE** or **ALREADY PRESENT and enabled by default**:

- The **whole DFlash2 half** of both commits — `full_snaps_` (the keep()-replay elimination, the source of the
  headline "+33% DFlash2"), the DFlash2 drafter wiring (Phase B: safetensors auto-detect, host-embed callback,
  in-place LM-head slice, tap capture, keep()-replay landing backup), the DFlash2 HC-mean tap, and the `eb5ff835a`
  DFlash2 defect fixes — is **N/A**: our Qwen4-35B-A3B runs **MTP/DMTP, not DFlash2**. `engines/qfn` refuses
  `--draft dflash2` for Qwen4 outright (`engines/qfn/src/program/generate.cpp:3571-3577`, "DFlash2 is
  Flash-Next's"), and the DFlash2 kernels are documented as Qwen3.8-Flash-Next's
  (`engines/qfn/include/strata/kernels/dflash2.hpp:1`). The intake survey itself folds those defect fixes into
  its item 7, not item 1.
- The **pure-decode fusion half** — GR down/up + SiLU/gate/mean + Q8_1, fused GDN decode, MoE combine + shared
  gate, B6 multi-column MMVQ, programmatic dependent launch (PDL), routed/shared-expert SwiGLU+quantize — is
  **already here**, and the `--native` preset — which a Qwen4 native pack requires (`tools/qwen4/crosscheck.py:83-84`,
  "a native pack needs --native SHARD1"; every Qwen4 config and `serve/testdata/load-qfn.log` runs it) — turns it
  on by default (`generate.cpp:4080-4084` force-enables `gr_native_mmvf`, `native_gdn`, `native_moe_combine`,
  `native_router`, `native_qsa*`, …). In several places our implementation is **more advanced** than upstream's
  (multi-token
  `fused_gr_read_multi` for the verify window; `native_moe_combine` `_hits`/`_hits_gated` variants; per-arch B6
  defaults). The intake report anticipated this: "We already have pieces … so this is a diff-and-take, not a
  rewrite." This run is that diff, and the take is empty.
- The one piece that reads as genuinely missing — the **RAM-gated background PLE page warmer** — is also **N/A**:
  our PLE is an on-demand `DirectFile` reader with a set-associative row cache and an IO thread
  (`engines/qfn/src/ngram/ple_reader.cpp`), **not** a RAM-resident table, so there is nothing for upstream's
  warmer (which madvise/page-touches a resident `ple_table_`) to warm. Our design already addresses PLE read
  latency with the row cache + read-ahead prefetch (`g_ple_prefetch`).

Porting redundant kernels, or kernels whose precondition (DFlash2 on Qwen4; a resident PLE table) this tree does
not have, would add dead code and maintenance surface against the plan's correctness priority. The one place a
real (if unproven) optimization might exist — fusing the QSA attention output gate (`qsa_gate_apply`, already
here) with the canonical path's separate `quantize_q8_K` — is a new kernel specific to our structure, not a port
of upstream's, and is left as a measured follow-up (open question 3) rather than speculative code. The honest,
plan-aligned outcome is this mapping plus the card harness below, so the manager can confirm the conclusion on
real hardware and overrule it with data if it disagrees.

**Grading hint:** this is a **NEU** (no change, no gain, no loss) *if* the card harness confirms the fusions are
already live and exact on the fleet; it would be a **POS** only if the harness shows our tree is measurably
slower than upstream's approach on a class — which this run cannot measure (no GPU) and which is exactly what the
card script is for.

## 1. Method and provenance

- The plan names `/data/llm/saguaro-q1-up-poly-1207/REPORT-up-poly-1207.md`, outside this worktree. It is not
  reachable from here, but it **is** in this repo's git history: `24c790e68` "up-poly-1207: PolyStrata upstream
  intake survey report" (branch `saguaro/q1-up-poly-1207`). I copied it to `scratch/REPORT-up-poly-1207.md`
  (402 lines) and read item 1 (`§2.1`) and the classified table (`§3.1`, rows `316008cc7`/`eb5ff835a`).
- Both source commits are in this repo's object history (`git log --all`); I read their complete diffs.
- I mapped every element of the fusion set onto `engines/qfn/` (our Qwen4 decode path: `src/core/layer.cpp`,
  `src/program/generate.cpp`, `src/kernels/cuda/*`, `include/strata/kernels/*`), reading each candidate's
  implementation and its default/enablement. No GPU was used; nothing outside the worktree was read or written.
- `scratch/` is gitignored (`.gitignore:22`); only this report is committed (force-added past the shared exclude
  that names it — the house way; the PLAN is left uncommitted, as the plan requires).

## 2. Why the commits cannot be cherry-picked

The commits edit PolyStrata's own engine: `engine/include/strata/poly/*` and `engine/src/poly/*`
(`qwen4.cpp`, `qwen4.cu`, `qwen4.hpp`, `qwen4_kernels.hpp`, `engine.cpp`, `kernels.cu`, `dflash2_poly.cu`, …),
namespace `strata::poly`. **This tree has none of that**: there is no `engine/src/poly/`, no `strata::poly`
(verified: `find` for `qwen4.{cpp,cu,hpp}` and `grep` for `namespace strata::poly` return nothing outside
`scratch/`). Our Qwen4 lives in `engines/qfn/` — a separate, mature implementation of the same GGUF arch
(`qwen4exp`, `engines/qfn/include/strata/artifact/model_family.hpp:22`) with its own kernel set and a different
decode architecture (a single `generate.cpp` driver + `layer.cpp` per-layer compute, not a per-model `Qwen4`
class with `gr_read`/`gdn`/`attn`/`moe_shared`/`layer_tail` virtuals). So "port exactly what the commits do"
means re-implementing each optimization at the corresponding place here — which is what §3 does, element by
element. The result is that almost nothing corresponds to a *missing* piece.

## 3. Element-by-element mapping

Legend: **N/A** = the precondition does not exist on this tree · **AH** = already present (file:line) ·
**DIFF** = present in a different structure, not a clean 1:1 port.

| Upstream element (commit) | Our tree | Verdict + evidence |
| --- | --- | --- |
| `full_snaps_` — eliminate DFlash2 keep() replays (316008cc7) | no DFlash2 on Qwen4 | **N/A** — `generate.cpp:3571-3577` refuses `--draft dflash2` for Qwen4; `dflash2.hpp:1` "for Qwen3.8-Flash-Next" |
| DFlash2 drafter wiring / Phase B (eb5ff835a) | DFlash2 is Flash-Next's | **N/A** — same refusal; our DFlash2 (`src/core/dflash2.cpp`) serves Flash-Next, not Qwen4 |
| DFlash2 HC-mean tap inside `q4_moe_combine_gr_write` (316008cc7) | no DFlash2 on Qwen4 | **N/A** — the tap has no drafter to feed |
| DFlash2 tag-race / `validate_taps` / `kRing` / `WeightQuant kAuto→Q8_0` fixes (eb5ff835a) | — | **N/A for Qwen4**; the intake report assigns these to its item 7 (defect audit), not item 1 |
| `q4_gr_down_silu_quant` + `q4_gr_up_gate_mean_quant` — GR down/up GEMV + SiLU/gate/mean + Q8_1, Q8_0/Q6_K/BF16, bitwise-exact reduction (316008cc7) | `fused_gr_read` / `fused_gr_read_multi` | **AH** — `include/strata/kernels/fused_gr.hpp`: `fused_gr_down`+`fused_gr_up` fuse norm/down/SiLU/inject and up/gate/mean; `SAGUARO_QFUSE` writes `mixed`'s Q8_1 image (`q8_mixed`/`q8_cnt`, :45-48, "the bytes native_quantize_q8_1 would write"); `fused_gr_read_multi` does up to 8 tokens (the verify window) — **more** than upstream's 1..8-row per-call fusions |
| `q4_gdn_decode_fused` — 8 launches → 3 per GDN layer (eb5ff835a) | fused native-contract GDN | **AH** — `src/core/layer.cpp:302-411`: `fused_gdn_conv_l2` (conv+SiLU+L2), `fused_gdn_ab` (alpha/beta+gate), `fused_gdn_step_norm` (step+out-norm); `fused_gdn.hpp` / `native_gdn.hpp`; gated by `g_fused_gdn` + `native_gdn` (on under `--native`) |
| GDN state kernel → 128 thr/block + `__stcs` streaming snapshot stores (316008cc7) | a different GDN state kernel | **N/A / DIFF** — upstream optimizes its register-resident `q4_gdn_state_reg_kernel`, whose `__stcs` streaming stores keep its state-snapshot writes out of L2. Our GDN state kernel is a different design — one thread per (h,j) column, no register-resident snapshot writes (`gdn.cu:43-95`) — and already reworked for wave occupancy (`gdn.cu:17-32`, `MAX_H=1`, "4 warps on every SM"). There is no counterpart kernel here for the change to modify |
| `q4_moe_combine_gr_write` — shared gate + routed combine + GR tail (+ tap) (316008cc7) | `native_moe_combine` (+ `_hits`, `_hits_gated`) | **AH** (combine + shared-gate) / **N/A** (tap) — `include/strata/kernels/native_moe.hpp`: `native_moe_combine_multi_hits_gated` folds the shared expert's sigmoid gate into the combine, "bitwise what shared_expert_multi's sigmoid + scale gave"; the GR tail write is `fused_gr`/`gr_write`; the tap is N/A |
| `swiglu_clamp_q8_rows` (routed) + `q4_swiglu_clamp_q8_1` (shared) — SwiGLU+clamp+Q8_1 (316008cc7) | routed + shared expert quant fusion | **AH** — routed: `src/kernels/cuda/s2_expert_grouped.cu:185` `swiglu_quantize_q8_0_scaled_kernel`; shared: `shared_expert.hpp` `NativeSharedWeights` carries a Q8_1 path (`q8_1`, `x_q8_1`) for the shared expert's projections |
| `lane_slots_` for Qwen4 + "B6=2 default on CUDA" (316008cc7) | B6 multi-column MMVQ, per-arch default ON | **AH** — `SAGUARO_B6_MMVQ_ROWS` (`native_mmvq.cu:2577`, `native_mmvq.hpp:39-40`), default-on per arch in `src/core/nv_defaults.cpp:34` (sm_86) and `:64` (sm_60); `native_mmvq_pair` (`native_mmvq.hpp:172`) is the 2-projection fusion |
| `whole_pdl()` — strict wait/trigger PDL compliance (316008cc7) | `launch_pdl` / `pdl.hpp` | **AH** — `include/strata/kernels/pdl.hpp:77` `launch_pdl` (used across `native_mmvq.cu`, `native_bf16.cu`); the mechanism upstream's `whole_pdl()` selects is present |
| `lin_mixed` via `native_mmvq_mixed`/`mixed_rows`/`many` (up to 8 projections) (316008cc7) | `native_mmvq_pair` only; projection path differs | **DIFF** — we have the 2-projection `native_mmvq_pair`; our Qwen4 projections go through `gemv_quantized`/`SForm` per-weight dispatch (`layer.cpp`), not a mixed-type many-projection entry point. Not a clean port; value unproven (see open question 2) |
| BF16 router + `sh_gate_inp` gemv_pair fusion (`fuse_sh_gate`/`router_scores`) (316008cc7) | sh_gate lives inside `shared_expert`; router is `moe_route` | **DIFF** — our shared scalar gate (`ffn_gate_inp_shexp`) is computed inside `shared_expert` (`shared_expert.cu:5-7`, `layer.cpp:516-523`), and routing is `moe_route`/`native_router`; there is no separate `sh_gate_inp` projection to pair with the router the way upstream's engine splits them |
| `q4_mul_sigmoid_q8_1` — attention output gate + Q8_1 (316008cc7) | `qsa_gate_apply` (the gate) + the projection's quantization | **AH (gate) / DIFF (the fusion)** — our QSA attention does gate its output: `attn_q` projects to `n_head * 2 * head_dim` and is half-split into q and gate (`layer.cpp:3365-3375`), and step 9 applies `attn * sigmoid(gate)` via `native_qsa_gate_apply` / `qsa_gate_apply_f32` (`layer.cpp:3425-3431`, `qsa.cu:511-812`). The gated output's quantization is already with the projection — canonical: `quantize_q8_K` then `s_gemv_q8k_split` (`layer.cpp:3432-3438`); native (`--native`, the standard): Q8_1 inside `gemv_quantized` — so upstream's gate+Q8_1 kernel has no separate dense-`wo` sequence here to replace. Fusing our gate with the canonical path's `quantize_q8_K` is a possible but unproven follow-up (open question 3), not a direct port |
| RAM-gated background PLE page warmer (316008cc7) | on-demand PLE reader | **N/A** — `src/ngram/ple_reader.cpp` is a `DirectFile` reader with a set-assoc row cache + IO worker thread (reads PLE rows from storage on demand), not a resident `ple_table_`; upstream's warmer madvise/page-touches a resident table. Our latency story is the row cache + `g_ple_prefetch` read-ahead |

Net: **0 elements are a clean, missing, portable win.** The DFlash2 cluster (5 rows) and the PLE warmer are N/A;
the decode fusions (6 rows) are AH — the attention output gate included (`qsa_gate_apply` is already here); the
remaining three (MMVQ mixed/many, sh_gate/router pair, the gate+quant fusion) are structurally different or
unproven and would not land as a direct port.

## 4. Licensing / credit note (corrects the intake report)

PolyStrata is MIT, so its code is portable with NOTICE credit. **But** the intake report's claim that
"`NOTICE.md` already credits PolyStrata … so the credit channel exists" is **false on dev** — the survey's own
review (`8dbf7b10d`, finding M4) caught this, and I confirmed it: dev's `NOTICE.md` credits only Project Maya and
Strata; the PolyStrata credit lives on the **unmerged** X13 branch (`saguaro/q1-x13-qfn-poly-gains`,
`NOTICE.md:12-15`, for the `stage_copy`/`staged_tiles` ports). Had this been a real port, dev's `NOTICE.md` would
need the PolyStrata credit added (the X13 branch's wording is the template). Since nothing is ported, no NOTICE
change is made here. (The survey's review also corrected M1: our `ple_reader.cpp` was ported from Basalt with
NOTICE attribution on 2026-12-06, not "we are the origin" — this does not change the §3 PLE verdict, which turns
on our reader being on-demand, not on its provenance.)

## 5. What changed / files

**No engine, kernel, test, doc, build, or version file changed.** The tree is byte-identical to its HEAD
(`ec20e9978`); no tracked file changed — `git status --short` is empty (this report and `scratch/` sit past the
shared `info/exclude` / gitignored, so they do not show as untracked).

- `REPORT-port-poly-qwen4-fusion.md` — this report (committed, force-added past the shared exclude).
- `scratch/port-poly-qwen4-fusion/run.sh` — the card harness for the manager (§7). In `scratch/`, gitignored, so
  not committed (the plan places the card script under `scratch/<task>/`).
- `scratch/REPORT-up-poly-1207.md` — the intake survey copied out of git history (§1). Not committed.
- `scratch/port-poly-qwen4-fusion/{316008cc7,eb5ff835a}.diff` — the two source commits' diffs, for reference. Not committed.
- `PLAN-port-poly-qwen4-fusion.md` — left uncommitted, as the plan requires.

## 6. Tests run and their results

- **No build and no test of a change**: no code changed, so there was nothing to compile or run. A full CUDA
  build (nvcc 13.1 is present at `/usr/local/cuda`) would only reconfirm the manager's known-good HEAD and was
  not run — recorded here rather than burned as 30+ minutes of vacuous build. The tree was verified clean
  (`git status --short` empty at `ec20e9978`).
- **Card harness syntax**: `bash -n scratch/port-poly-qwen4-fusion/run.sh` → OK. It was **not executed** (no GPU
  on this box, and the run constraints forbid `nvidia-smi` load / any GPU work).
- **No GPU runs** of any kind (no CUDA/HIP test binaries, no engine, no `nvidia-smi` load), per the constraints.

## 7. Card harness for the manager (`scratch/port-poly-qwen4-fusion/run.sh`)

Per the plan's PER HOST CLASS rule, the harness runs on every class the (non-)change touches and prints, per
class, exactness and speed on vs off, for grading into `plans/q1/PORT-RESULTS.md`:

- **Classes that apply:** Tesla T4 (sm_75), Tesla P40 (sm_61), RX 9070 XT (gfx1201, HIP). **Mac Metal: N/A** —
  the upstream fusion set is CUDA/HIP-only (every new kernel is guarded against `STRATA_GPU_METAL`), and our
  Metal engine is a compare-only cluster per the intake report §3.3.
- **What it checks:** (1) the Qwen4 DFlash2 refusal holds (confirms the DFlash2 half is N/A); (2) the `--native`
  fused decode path is live, bit-exact (identity gate) and faster than the unfused path (confirms the fusion half
  is already ours). On a P40 the A/B delegates to the house tool `tools/card_tests/p40_sweep.sh` (interleaved
  on/off, identity gate, card-state pairing) over the fusion-switch members
  (`SAGUARO_B6_MMVQ_ROWS`, `SAGUARO_FUSE_DECODE`, `SAGUARO_GR_UP75`, `SAGUARO_QSA_ROWS`, `SAGUARO_GDN_CHUNK`,
  `SAGUARO_MMQ_DIRECT`); on T4 and the RX 9070 XT — which have no committed sweep tool yet — it prints the exact
  manual A/B. Run: `CFG=/path/to/saguaro-qwen4.json ./scratch/port-poly-qwen4-fusion/run.sh` (`--plan` to print
  without running; `RUN_P40=1` to let the P40 path actually invoke the sweep).

## 8. GPU tests owed by the manager (none run here)

1. **DFlash2 refusal (all classes):** start the Qwen4 engine with `--draft dflash2`; confirm it prints
   "`--draft dflash2 is not available for Qwen4-35B-A3B: the MTP drafts`" and runs without a DFlash2 drafter.
2. **Fusion exactness + speed (the AH claim), per class:** A/B the fusion switches above with the identity gate
   (bit-identical greedy tokens on vs off) and decode tok/s @ 0/8K/30K. P40: `tools/card_tests/p40_sweep.sh`.
   T4 / RX 9070 XT: the manual A/B the harness prints (no sweep tool committed for them yet).
3. **Whole-set A/B (optional, the strongest single check):** `--native` (fused, the default) vs
   `--no-fused-gr --no-fused-gdn` (unfused) on Qwen4 — decode tok/s on vs off, plus the identity gate. This is
   the closest analogue to upstream's "+19-33% decode" and settles whether our fused stack already realizes it.
4. **MTP verify-window parity (the report's item-1 note):** our Qwen4 drafts with MTP/DMTP; confirm the fused
   verify window (`fused_gr_read_multi`, up to 8 tokens) is bit-exact and faster than the per-token path on a
   verify-window workload.
5. **PLE warmer revisit (only if a resident-PLE path is ever added):** measure PLE read latency on a RAM-rich box
   before considering upstream's warmer; today's on-demand reader makes it moot.

## 9. Open questions

1. **Is our fused stack actually as fast as upstream's on our fleet?** This run cannot measure it (no GPU). The
   card harness (§7-8) settles it; if a class shows our tree slower, that is a POS lead worth a follow-up.
2. **`native_mmvq` mixed/many.** We have `native_mmvq_pair`; upstream fuses up to 8 heterogeneous projections via
   `native_mmvq_mixed`/`mixed_rows`/`many`. Our Qwen4 projections dispatch per-weight through `gemv_quantized`/
   `SForm`. Is a mixed-type many-projection entry point worth building for the Qwen4 projection path, or does the
   per-weight dispatch already cover it? (Value unproven; not attempted.)
3. **Attention output gate + quant fusion — the closest candidate.** Our QSA attention gates its output
   (`qsa_gate_apply`, `layer.cpp:3425-3431`) and the canonical path quantizes the gated output in a separate
   `quantize_q8_K` (`layer.cpp:3432`) before `s_gemv_q8k_split`. Fusing gate+quant (upstream's
   `q4_mul_sigmoid_q8_1` idea) could drop one launch + one round-trip on the canonical path — but the standard
   `--native` path already folds Q8_1 into `gemv_quantized`, the value is unproven, and it cannot be measured
   here (no GPU). Not attempted; measure first (open question 1).
4. **sh_gate/router pairing.** Upstream pairs the router's `gate_inp` with the shared expert's `sh_gate_inp` in
   one gemv. Ours computes the shared scalar gate inside `shared_expert`. Would hoisting/pairing them help, or is
   the current split already optimal for our kernel layout? (Structural, not a port.)
5. **X13 merge status** (carried from the intake report §6): X13's q36 target was removed in 1.3.0; its
   staged-tiles/stream-stage ports and its `NOTICE.md` PolyStrata credit are unmerged. Does the manager want the
   credit channel (X13's `NOTICE.md:12-15` wording) landed on dev ahead of any future PolyStrata port?
6. **Item 7 dependency.** The `eb5ff835a` DFlash2 defect fixes (tag race, `validate_taps`, `kRing` bounds) are
   N/A for Qwen4 here but belong to the intake report's item 7 (defect-class audit) for the Flash-Next DFlash2
   path. Flagged so item 7 does not lose them.