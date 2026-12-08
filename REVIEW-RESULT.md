Verdict: MERGE-WITH-NITS

# Review - REPORT-port-poly-qwen4-fusion.md (port-poly-qwen4-fusion, PolyStrata 316008cc7 + eb5ff835a, top-10 item 1 of REPORT-up-poly-1207)

Reviewed `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` (= one commit `1bd6798b2`, one file
`REPORT-port-poly-qwen4-fusion.md`, +196 lines) against `PLAN-port-poly-qwen4-fusion.md`,
`REPORT-port-poly-qwen4-fusion.md` and `REVIEW-BRIEF.md`.

The diff is report-only. The coder's verdict: item 1 does not reduce to a portable diff on this tree - the
DFlash2 half is N/A (our Qwen4 runs MTP/DMTP; `--draft dflash2` is refused for Qwen4) and the pure-decode
fusion half is ALREADY PRESENT and on by default under `--native` - so nothing was ported. I independently
re-verified the verdict's evidence: ~30 file:line anchors across `engines/qfn/`, `tools/`, `saguaro.py`,
`NOTICE.md`, the git object DB and the intake survey copied out of git history. Every load-bearing anchor
checks out (list below). The tree is otherwise byte-identical to its base (`git diff --name-status` over the
range = the report alone; `git status` clean), so the code criteria are vacuous and pass: behaviour with the
feature OFF is byte-identical by construction (no code, no switch), no locks/threads/stdout touched,
`serve/qfn_engine.py` untouched and the generated-file rule moot (and on this base neither
`engines/qfn/serve/server.py` nor `tools/saguaro/extract_qfn_engine.py` exists - `qfn_engine.py` is the
source, cf. `591e41cda` on `3b064de7d`), no test module is plan-named and none ran (nothing changed, so
nothing to build or test - the same shape as the N/A precedents `ff2e8b2b7` and `fc0dcca19`; the report
discloses this in §6 rather than burning a vacuous 30-minute build), no GPU used in this review. Commit
hygiene is clean: named-path commit of the report alone (`git show --name-status 1bd6798b2` = `A
REPORT-port-poly-qwen4-fusion.md`), no attribution trailers (grep over the message: none), the PLAN left
uncommitted (the plan's own rule), `scratch/` stays out of git (`.gitignore:22` = `scratch/`, verified), no
secrets, no repo-external path opened - the intake survey was recovered from this repo's git history
(`24c790e68`), not read from the plan's `/data/llm/...` citation, exactly as the report says.

The plan's evaluate/conditional gate does not bind: item 1 is a plain **P1** port class in the intake
table (`scratch/REPORT-up-poly-1207.md:203` `eb5ff835a` row, `:220` `316008cc7` row), not "evaluate" or
conditional, so answering applicability by full mapping was the correct response - and the intake itself
frames the item as "a **diff-and-take** of the fusion set, not a rewrite" (`scratch/REPORT-up-poly-1207.md:75-76`),
quoted verbatim in the report §3. The element-by-element N/A/AH/DIFF mapping is the deliverable, and it
holds. The per-host-class card rule is served: `scratch/port-poly-qwen4-fusion/run.sh` names the classes
(T4 sm_75 applies, P40 sm_61 applies, RX 9070 XT gfx1201 applies, Mac Metal N/A - the set is CUDA/HIP-only;
the `STRATA_GPU_METAL` guards verify: 22 hits in the `316008cc7` diff, 9 in `eb5ff835a`), prints per class
the exactness (bit-identical / KL for GDN_CHUNK) and speed on-vs-off lines, and the grading summary prints
the POS/NEU/NEG verdict for `plans/q1/PORT-RESULTS.md` (`run.sh:144-152`).

## Findings by severity

### HIGH

None.

### MEDIUM

None.

### NITS

**N1. "more than upstream's 1..8-row per-call fusions" is contradicted by the upstream diff itself - our
multi-token read is the same 1..8 range, not more.** `REPORT-port-poly-qwen4-fusion.md:89` (the GR row of
§3): "`fused_gr_read_multi` does up to 8 tokens (the verify window) — **more** than upstream's 1..8-row
per-call fusions". Upstream's own commit does 1..8 rows per call at the engine level and validates the same
bound in the kernels: `scratch/port-poly-qwen4-fusion/316008cc7.diff:276` (`if (n >= 1 && n <= 8 &&
gr_q8_cnt_)` gates the fused `q4_gr_down_silu_quant` call), `:309` (the same `n >= 1 && n <= 8` gate for
`q4_gr_up_gate_mean_quant`), and the kernel guards `rows < 1 || rows > 8` at `:1542` and `:1579`. Our
`fused_gr_read_multi` (`engines/qfn/include/strata/kernels/fused_gr.hpp:65,71` - "the same read for up to 8
tokens that share the weights (a verify window)") is an equivalent capability, so the comparison overstates
it - and the clause is self-contradicting as written (1..8 rows per call == up to 8 tokens). §0's "In
several places our implementation is **more advanced** than upstream's (multi-token `fused_gr_read_multi`
for the verify window; ...)" (`REPORT:28-32`) inherits the overstatement for this one item; the other two
examples there hold - the `native_moe_combine` `_hits`/`_hits_gated` variants have no upstream counterpart
(zero `hits` occurrences in either diff; ours at
`engines/qfn/include/strata/kernels/native_moe.hpp:30,33-34`), and per-arch B6 defaults
(`engines/qfn/src/core/nv_defaults.cpp:34` sm_86, `:64` sm_60) are finer-grained than upstream's blanket
"B6=2 default on CUDA" (`316008cc7.diff:192-197`). The AH classification, the N/A verdict, the NEU grading
hint and the manager's owed list are all unaffected - reword to "the same 1..8-token range" or drop the
comparison.

**N2 (observation, informational). §4's M1 parenthetical repeats the survey review's round-1 provenance
wording, which the survey's own round-2 review refined.** `REPORT:114-116`: "(The survey's review also
corrected M1: our `ple_reader.cpp` was ported from Basalt with NOTICE attribution on 2026-12-06, not 'we
are the origin' ...)". That is verbatim what the round-1 survey review (`8dbf7b10d` - the same commit whose
M4 finding the report correctly cites in §4) said, but round 2 (`163400f8c`, on `saguaro/q1-up-poly-1207`)
refined the detail: `ple_reader.cpp`/`ngram.cpp` were **added** by the Strata subtree import `4f780fe71`,
`2f623acc5` only modified `ple_reader.cpp`, and the Basalt port `e1fbec213` is not an ancestor of this
branch. The report explicitly decouples this from the PLE verdict ("which turns on our reader being
on-demand, not on its provenance"), and the verdict itself verifies independently -
`engines/qfn/src/ngram/ple_reader.cpp:18` (`DirectFile`), `:35` (set-associative row cache, 8 ways),
`:95-98,129,365-367` (IO worker thread), read-ahead `g_ple_prefetch` in
`engines/qfn/src/kernels/ngram.cpp` - so there is no impact. Noting it only so a future touch does not
re-cite the round-1 wording as current.

## What checked out (spot-verified, not exhaustive)

- **Scope/hygiene:** diff = the report alone; commit `1bd6798b2` named-path, no attribution trailers;
  working tree clean; base `ec20e9978` ("Merge Saguaro 1.3.4 back into dev"), VERSION `1.3.5-dev`, branch
  `saguaro/q1-port-poly-qwen4-fusion`; PLAN uncommitted; `scratch/` gitignored at `.gitignore:22`.
- **Provenance:** `316008cc7` and `eb5ff835a` are commits in this repo's object DB (`git cat-file -t` =
  commit for both); subjects match the report's quotes verbatim ("[Engine] Optimize Qwen4 strata-poly decode
  and DFlash2 throughput (+19-33%)" / "[Engine] wire DFlash2 drafter and fused GDN/GR/QSA decode into
  strata-poly Qwen4"); both edit `engine/src/poly/*` + `engine/include/strata/poly/*` (the file lists match
  the report §2, incl. `qwen4.cpp/cu/hpp`, `qwen4_kernels.hpp`, `dflash2_poly.cu` in `eb5ff835a`); the
  diffs carry `strata::poly` and the upstream per-model class virtuals (`gr_read`/`moe_shared`/`layer_tail`:
  15 hits in the `eb5ff835a` diff); the `scratch/port-poly-qwen4-fusion/{316008cc7,eb5ff835a}.diff` copies
  are byte-identical to `git show` output and total exactly 7,964 lines (the report's number).
- **Source recovery:** `24c790e68` ("up-poly-1207: PolyStrata upstream intake survey report") exists, the
  branch `saguaro/q1-up-poly-1207` exists, and `scratch/REPORT-up-poly-1207.md` is 402 lines and
  byte-identical to `git show 24c790e68:REPORT-up-poly-1207.md`. Item 1's text (`§2.1`, `:66-81`) and the
  classified table rows (`:203,220`) match the report's characterisation, incl. the intake folding the
  `eb5ff835a` DFlash2 defect fixes into item 7 (`:78-79`, `:203`).
- **The DFlash2 half is N/A:** `engines/qfn/src/program/generate.cpp:3571-3577` refuses `--draft dflash2`
  for Qwen4 (message at `:3574-3575` = the report §8.1 quote verbatim; "DFlash2 is Flash-Next's" comment at
  `:3572`); `--draft dmtp` is Qwen4's drafter (`:3578-3582`); `engines/qfn/include/strata/kernels/dflash2.hpp:1`
  ("the small kernels of the DFlash2 drafter ... for Qwen3.8-Flash-Next") and
  `engines/qfn/include/strata/core/dflash2.hpp:1` ("the DFlash2 drafter for Qwen3.8-Flash-Next on the GPU")
  - so the `full_snaps_`/drafter-wiring/HC-tap/defect-fix cluster has no Qwen4 landing site here.
- **The fusion half is already here and on under `--native`:** `generate.cpp:4080-4084` force-enables
  `stream_token`, `gr_native_mmvf`, `native_bf16(+extra)`, `native_ple_key`, `native_moe_combine`,
  `native_gdn`, `native_router`, `native_qsa(+indexer)`, `native_rope`, `native_ple_postops` in the
  `--native` preset path (the `:4072` error context confirms the path). A native pack requires it
  (`tools/qwen4/crosscheck.py:83-84` "a native pack needs --native SHARD1"); `serve/testdata/load-qfn.log:1`
  runs `--serve --native pack/full --spec 3`; the setup writes `--native` for Qwen4 (`saguaro.py:10600,
  11274, 11741, 11990`). Element anchors, all verified: fused GR - `fused_gr.hpp:8,12` (`fused_gr_down`/
  `fused_gr_up` fuse norm/down/SiLU/inject and up/gate/mean), `:45-48` (`SAGUARO_QFUSE` writes `q8_mixed`/
  `q8_cnt`, "the bytes native_quantize_q8_1 would write"), `:65,71` (`fused_gr_read_multi`, per-token output
  bitwise the single read); fused GDN - `layer.cpp:302-411` (`fused_pre` gate `:302`, `fused_gdn_conv_l2`
  `:323`, `fused_gdn_ab` `:364`, `fused_gdn_step_norm` `:391,407`; `g_fused_gdn` default true `:70`), the
  state-kernel rework `gdn.cu:16-32` (`MAX_H = 1`, "4 warps on every SM") and the one-thread-per-(h,j)-column
  `gdn_step_kernel` `gdn.cu:43-95` (a different design from upstream's register-resident snapshot kernel -
  the report's N/A/DIFF call is fair); MoE combine + shared gate - `native_moe.hpp:30,33-34`
  (`native_moe_combine_multi_hits_gated`, "bitwise what shared_expert_multi's sigmoid + scale gave");
  routed/shared SwiGLU+quant - `s2_expert_grouped.cu:185` (`swiglu_quantize_q8_0_scaled_kernel`),
  `shared_expert.hpp:35,40-41,76-82` (`NativeSharedWeights` `q8_1`/`x_q8_1`); B6 MMVQ -
  `native_mmvq.cu:1163` (env read), `:2577` (setter), `native_mmvq.hpp:39-40` (API), `nv_defaults.cpp:34`
  (sm_86) / `:64` (sm_60) default ON, `native_mmvq.hpp:172` (`native_mmvq_pair`); PDL - `pdl.hpp:77`
  (`launch_pdl`), used in `native_mmvq.cu` and `native_bf16.cu`; shared scalar gate - `shared_expert.cu:5-7`
  + `layer.cpp:516-523` (`moe_shared` reads `ffn_gate_inp_shexp.weight` inside the shared expert); QSA
  output gate - `layer.cpp:3365-3375` (`attn_q` projects to `n_head * 2 * head_dim`, half-split via
  `cudaMemcpy2D`), `:3425-3431` (step 9: `native_qsa_gate_apply` `:3429` / `qsa_gate_apply_f32` `:3430`),
  `:3432-3438` (canonical `quantize_q8_K` `:3432` then `s_gemv_q8k_split` `:3437`; native folds Q8_1 into
  `gemv_quantized`), `qsa.cu:511,513,793-812`; the `--no-fused-gr`/`--no-fused-gdn` A/B flags the report
  §8.3 owes exist (`generate.cpp:3557,3560`).
- **The PLE warmer is N/A:** `engines/qfn/src/ngram/ple_reader.cpp` is an on-demand `DirectFile` reader with
  a set-associative row cache and an IO worker thread (anchors above), not a RAM-resident `ple_table_`, so
  there is nothing for upstream's madvise/page-touch warmer to warm; our latency story is the row cache +
  `g_ple_prefetch` read-ahead (`engines/qfn/src/kernels/ngram.cpp`).
- **Structural claims:** no `engine/src/poly/`, no `qwen4.{cpp,cu,hpp}` anywhere outside `scratch/`, no
  `strata::poly` in `engines/`, `src/` or `include/` - the commits cannot be cherry-picked, as §2 says.
- **Licensing §4:** dev's `NOTICE.md` credits only Project Maya and Strata (zero PolyStrata mentions - read
  the file); the PolyStrata credit lives on the unmerged X13 branch `saguaro/q1-x13-qfn-poly-gains`
  (its `NOTICE.md` PolyStrata paragraph for the `stage_copy`/`staged_tiles` ports sits at `:12-16`; the
  report's `:12-15` anchor is the house one, matching `8dbf7b10d`'s M4); `8dbf7b10d` exists and its M4
  finding is exactly as the report describes. No port, so no NOTICE change owed here - correct.
- **Card harness:** `scratch/port-poly-qwen4-fusion/run.sh` (152 lines) - `bash -n` clean (re-verified
  here); `--plan` prints and exits before requiring `CFG` (`:102-103`); class detection maps 7.5→T4,
  6.1→P40, 6.0→P100, 8.6→sm_86, ROCm→gfx1201 (`:77-99`); the six `FUSION_SWITCHES` (`:68`) are exactly the
  report §7's list and all six have documented off values in the house sweep's `switch_off_value()`
  (`tools/card_tests/p40_sweep.sh:287` GDN_CHUNK→1, `:288-291` B6_MMVQ_ROWS/FUSE_DECODE/GR_UP75/QSA_ROWS/
  MMQ_DIRECT→0) and `--only NAME[=value](,...)` is supported (`:206`), with the Qwen4 list carrying
  `SAGUARO_GDN_CHUNK=2` (`:263`); the P40 path delegates to `p40_sweep.sh` only under `RUN_P40=1`
  (`run.sh:126-131`); T4/RX 9070 XT print the manual A/B (`:132-141`) - and indeed no committed T4/9070 XT
  sweep tool exists (`tools/card_tests/` carries only the `p40_*` family); the KL gate it names
  (`tools/qfn/kl.py`) exists; `SAGUARO_GDN_CHUNK` is a real switch (`gdn_chunk.cu:600`, `kernels.cu:2719`).
  Not executed here (its class-detection arm queries `nvidia-smi`/`rocm-smi`; per the run constraint
  anything card-facing is left to the manager).

## Tests / GPU

The plan names no test module for this task (an N/A verdict ports nothing), and none was run by the coder -
correct per the brief and the N/A precedents. This review ran only read-only git/grep/find over the
worktree and `scratch/`, plus `bash -n` on the harness: no GPU, no build, no engine, no `nvidia-smi` (not
even a query), nothing outside the worktree read, listed or written; temp diff copies for the byte-compare
went under `scratch/` and were removed. No secrets on any line; the `/data/llm/...` strings in the report
are prose documenting the plan's off-limits citations, and the report verifiably did not open them.

GPU tests left to the manager (from report §8, all confirmed actionable against the tree; host classes:
T4 sm_75, P40 sm_61, RX 9070 XT gfx1201 apply - Mac Metal N/A, the set is CUDA/HIP-only):

1. **DFlash2 refusal (all classes):** start the Qwen4 engine with `--draft dflash2`; confirm it prints
   "--draft dflash2 is not available for Qwen4-35B-A3B: the MTP drafts" and runs without a DFlash2 drafter.
2. **Fusion exactness + speed (the AH claim), per class:** A/B the six fusion switches with the identity
   gate (bit-identical greedy tokens on vs off; GDN_CHUNK's exactness is a KL gate, `tools/qfn/kl.py`) and
   decode tok/s @ 0/8K/30K. P40: `tools/card_tests/p40_sweep.sh`; T4 / RX 9070 XT: the manual A/B the
   harness prints.
3. **Whole-set A/B (optional, strongest single check):** `--native` vs `--no-fused-gr --no-fused-gdn`
   (both flags exist, `generate.cpp:3557,3560`) - the closest analogue to upstream's "+19-33% decode".
4. **MTP verify-window parity:** `fused_gr_read_multi` (up to 8 tokens) bit-exact and faster than the
   per-token path on a verify-window workload.
5. (Report §8.5's PLE-warmer revisit is conditional on a future resident-PLE path - not owed today.)

Grading: NEU if the harness confirms the fusions are already live and exact on the fleet (the report's own
hint); POS only if a class shows our tree measurably slower than upstream's approach - which is exactly
what runs 2-3 settle. The one nit above (N1) is a wording fix in the report's comparative claim; it changes
no classification, no verdict and no owed test.