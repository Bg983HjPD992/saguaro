# REPORT-audit-hip-rdna3 — Strata PR #8376 (HIP RDNA3 prefill/verify/MTP speedups)

Run: `saguaro/q1-audit-hip-rdna3`, worktree HEAD `cde67168cb`. Plan: `PLAN-audit-hip-rdna3.md`
(1.3.8, shortlist-138 §3; shortlist line = `REPORT-shortlist-138.md`:402, source survey
`REPORT-up-strata-1213.md`:65, commit `26d04839cd`). Code-only, no GPU, no sub-agents.

## 1. Verdict — DOES NOT APPLY as a port. NO CODE CHANGED.

PR #8376 is a **q4lite** speedup PR against Strata's `engine/src/q4lite` engine, a codebase this
tree does not have. Its 25 files are 24 × `engine/src/q4lite/*` + one shared-lineage kernel
(`engine/src/kernels/cuda/qsa_prompt_attn.cu`) that has diverged here. The survey's structural
fact (REPORT-up-strata-1207, `14085eb518`) governs: *"Strata's current Qwen4 engine is
engine/src/q4lite ... a different codebase from our engines/qfn (our Qwen4 path is our own,
unified by 26a5a741c), so a q4lite commit/PR is a re-implementation onto QFN, not a patch that
applies."* The per-technique audit (§4) finds each technique either already-have in our own
scheme or not-applicable to our int8-KV / gfx1201 path. Nothing applies as a patch, so per the
plan's rule ("if it does not apply, say so in the report and stop") this run changes no code and
owes no NOTICE change (NOTICE.md:3-8 already carries the tree-wide Strata MIT credit).

Precedent: this is the same shape as the dflash2-hip audit (Strata PR #8605, report `1f07793fcb`)
— a Strata PR that does not land on our tree, reported and stopped.

## 2. What the PR is (read via the house way, disclosed)

- **Niko1221/Strata #8376** — "[Engine] hip(q4lite): speed up Qwen4 prefill, verify, and MTP
  decode on RDNA3". Author `abbra` (Alexander Bokovoy), head branch `hip-q4-prefill-speedup`,
  base `main`, state **OPEN** (created 2026-12-06), 25 files, **+2420 / −511**.
- **Measured on `gfx1150`** (AMD Ryzen AI 9 HX 370 / Radeon 890M, integrated APU, DDR5-5600),
  `Qwen4-35B-A3B-Compact`, `--kv fp16`. The PR's own Limits: *"Discrete RDNA3/RDNA4 cards
  (`gfx1100`, `gfx1201`) and CUDA/SYCL backends need verification on target hardware."* (The
  shortlist's "they measured gfx1100/XTX only" is a slight mis-statement of the PR body's
  gfx1150; either way **not gfx1201**, our card.)
- Build/validation are q4lite's: `-DQ4LITE_HIP=ON -DSTRATA_GEOMETRY=q4_lite --target
  strata-q4-lite`, `engine/tests/q4lite/q4_par_kl.py`, switches `STRATA_HIP_WMMA` /
  `STRATA_Q4_D_GRP` / `STRATA_Q4_NOFUSE` / `STRATA_Q4_PF_I8`.
- **File list** (from the diff): 24 files under `engine/src/q4lite/` (q4_attn, q4_engine, q4_gdn,
  q4_gemv, q4_glue, q4_hc, q4_loop, q4_mixers_fn, q4_model, q4_moe + 3 `.inc`, q4_mtp,
  q4_prefill, q4_router) and **one** outside: `engine/src/kernels/cuda/qsa_prompt_attn.cu`.

### Source recovery (disclosed network read)

The PR head is not in this repo's object store and no Strata remote is configured (the dflash2
audit recorded the same for #8605). The plan's instruction — "audit our tree at the cited
file:line" and "a per-technique audit" — requires the PR's actual diff, which is not in the
worktree or its history. I fetched it the established house way for this repo's public-PR
audits: `gh pr view 8376 -R Niko1221/Strata` and `gh pr diff 8376 -R Niko1221/Strata` (the
dflash2-hip task did exactly this for #8605, `1f07793fcb`; the mixed-pack-t4 review,
`290c025fb0`, records that "the run rules forbid filesystem-path reads outside the worktree, not
network fetches"). `gh` is authenticated (account `ksanislo`). Outputs landed under
`scratch/audit-hip-rdna3/` (pr8376.diff 4865 lines, pr8376.body.json), which stays untracked.
This is a public-PR read; no path outside the worktree was read, listed or written.

## 3. Structural fact — verified at this tree AND at the plan's named base

- `engine/src/q4lite/` **does not exist** in this tree (our Qwen4 path is `engines/qfn/`, our
  own). Re-verified at the plan's named base tip `saguaro/q1-int-138b` = `93ab48d277`:
  `git ls-tree 93ab48d277 engine/src/q4lite` is empty; `engines/qfn` present.
- The q4lite kernel vocabulary the PR optimises has **zero** hits in our tree: `k_i8_dir`,
  `k_s8_split`, `k_s8_nt`, `k_hc_up_mix`, `k_router_n`, `k_gemv_i8`, `k_gemv_q4_head`,
  `q4_moe`, `q4_hc`, `q4_router`, `trit_dev`, `fwht128`, `STRATA_Q4_D_GRP`, `STRATA_Q4_NOFUSE`,
  `STRATA_Q4_PF_I8` — all 0 files. (The `k_grouped` / `k_gemv` string hits are false positives:
  `check_grouped` test helpers in `iq_multi_parity.cpp` / `tq_pascal_bench.cpp` and `block_gemv`
  in `src/mm3` / `src/kernels/cuda/exl3*` — not q4lite's kernels.)

## 4. Per-technique audit of our HIP path

### Technique 1 — FP16-KV WMMA prompt attention (prefill)

PR: adds an `FP16_KV` template to `prompt_attn_wmma_kernel` / a new `prompt_attn_wmma_body`,
a templated `SmemWT<..., VElem>`, `f16_to_h`, `STRATA_PA_TRIM` rows-12 and `prompt_attn_wmma_nv<N>`
VGPR-capped copies, and enables `STRATA_HIP_WMMA` by default on gfx11 Linux.

Our tree (`engines/qfn/src/kernels/cuda/qsa_prompt_attn.cu`, **byte-identical at this tree and
at the int-138b tip**, blob `b1a2d16b`):
- The file is **diverged**: we have `prompt_attn_wmma_kernel` (:2222) and `SmemW` (:2188) with
  `uint8_t v[4][WCH][WVS]` — an **int8-KV** design — plus `STRATA_PA_WMMA` for gfx11 *and* gfx12
  (:2164-2174), `PA_KL`/`PA_KOFF`/`PA_ROW` fragment-layout handling (:2176-2183) and `i8_to_h`
  (:2211). We have **no** `prompt_attn_wmma_body`, **no** `SmemWT`, **no** `FP16_KV`, **no**
  `STRATA_HIP_WMMA` (0 hits each). The PR's hunk is written against Strata's refactored
  `SmemWT`/`prompt_attn_wmma_body` and **cannot apply** to our `SmemW`/`prompt_attn_wmma_kernel`.
- Our QSA prompt attention is **int8-KV by design**, not FP16-KV; the PR's FP16-KV path serves
  q4lite's `--kv fp16` prompt attention, which we do not have.
- We **already ship** the matrix-core prompt-attention speedup, and further along than the PR for
  our card: qsa_prompt_attn.cu:2484-2543 — gfx12 (RDNA4) is **on by default on Linux**
  (`SAGUARO_HIP_WMMA=0` turns it off; Windows opt-in until tested), gfx11 (RDNA3) is **opt-in
  only** (`=1`), there is an `auto` mode (`SAGUARO_HIP_WMMA=auto`, `SAGUARO_HIP_WMMA_MIN_Q`=64),
  a launch-failure fallback to the FP32 kernel (:2488-2489, :2536), and the default is set by
  `arch_defaults.cpp:117` (`{"SAGUARO_HIP_WMMA", "1"}`). The comment (:2526) records it was
  **"Measured on the R9700 (gfx1201) only"** — our exact card class.
- Our WMMA is **not bit-identical** and the tree says so honestly (:2486-2488): "The output
  differs from the old kernel's in its last bits (FP32-level accuracy, another summation order):
  teacher-forced KL against the old kernel 0.0003 (28 prompts) / 0.0014 (8 long documents) on an
  R9700." So the PR's "bit-identical" claim does **not** transfer to our path, and enabling gfx11
  by default (the PR's policy change) would be output-changing here — which is exactly why our
  tree keeps gfx11 opt-in. Our fleet's only AMD card is gfx1201 (RDNA4), where WMMA is already
  default-on; gfx11 is moot for us.

**Classification: NOT-APPLICABLE.** Diverged file (patch will not land); our QSA is int8-KV (no
FP16-KV gap); the RDNA4 default-on the PR wants for gfx11 is already default-on for our gfx1201
and deliberately opt-in for gfx11.

### Technique 2 — grouped MoE for verify windows N≥2 (decode/verify)

PR: specialises q4lite's `k_grouped<DN, GNT>` for `GNT`=4/8, precomputes the 2 KiB S1.5 trit LUT
once (`trit_dev()`), drops per-block `s_tab`/`fill_tab`/`__syncthreads()` from `k_gemv`/
`k_grouped`, adds `k_hc_up_mix_mn<8, NT>` and `k_router_n<NT>`, routes large packed S8_K to
`k_s8_nt`, and enables grouped MoE for N≥2 (`STRATA_Q4_D_GRP=0` disables).

Our tree: the q4lite kernels above are absent (§3). We have our **own** grouped-expert path for
verify: `engines/qfn/src/kernels/cuda/s2_expert_grouped.cu` (`native_expert_grouped`,
`moe_grouped_s2`), driven from `engines/qfn/src/core/verify.cpp:2579-2590` (the `grouped` lambda
picks `native_expert_grouped` for GGUF-format layers or `moe_grouped_s2` otherwise) with the
GMAX-8-entries-per-group contract noted at verify.cpp:868-872. This is a different design on a
different codebase; the PR's `k_grouped` hunks have no landing site here.

**Classification: NOT-APPLICABLE as a patch** (q4lite kernel; our verify already runs a grouped
expert path of its own). Whether our grouped path could borrow a GNT-style specialisation is a
calibration question for our own kernel, not a port.

### Technique 3 — MTP drafter int8 + Q4 head (VRAM)

PR: quantises q4lite's 15 2D MTP drafter matrices to row-wise int8 at load (51 MiB) with
`k_gemv_i8` / split-K `k_gemv_i8_w4` / fused `k_gemv_i8_swiglu_w4`, and the first `head_rows`
(64K) of `lm_head` to Q4_0 (68 MiB) with zero-LDS `k_gemv_q4_head` — fixing q4lite's habit of
widening 101 MiB BF16 to 203 MiB FP32 at load.

Our tree (`engines/qfn/src/core/mtp.cpp`, present at this tree and at the int-138b tip):
- Our MTP drafter does **not** widen BF16→FP32: the default path runs BF16 GEMV directly on the
  BF16 weights — `bf16_gemv_fp32_mmvf` / `bf16_gemv_fp32_mmvf_multi` at mtp.cpp:1419/1423 reading
  `bf16(name)` (mtp.cpp:229-230, a `uint16_t*` into `dense_`). q4lite's 203 MiB FP32 problem does
  not exist here.
- We **already ship** the VRAM-reduction feature, opt-in: `--mtp-q4 all|proj|head`
  (generate.cpp:1077-1078 decl, :1344 usage, :3686-3689 parse, :7186 `set_q4(...)` before load;
  mtp.cpp:245-297 `make_q4_dense` = every Q8_0 projection as Q4_0 via ggml's reference quantiser,
  plus the draft-head subset rows as Q4_0). Our scheme is Q4_0 for both projections and head (the
  PR uses int8 projections + Q4_0 head); the goal (fewer MTP bytes) is already met in our own way.
  The q4lite kernels (`k_gemv_i8`, `k_gemv_q4_head`) are absent (§3).

**Classification: NOT-APPLICABLE as a patch** (q4lite MTP; fixes a widening we do not do). We
already have an equivalent opt-in feature (`--mtp-q4`, Q4_0).

## 5. Card class and the "bit-identical" claim

- The PR is measured on an **integrated APU (gfx1150)** and includes APU-specific work (PLE
  embeddings mapped via `hipHostMallocMapped` on integrated APUs). Our fleet's AMD card is a
  **discrete gfx1201** (RX 9070 XT / R9700). The PR's own Limits flag gfx1201 as unverified.
- The "bit-identical" claim is q4lite-internal (golden KL `0.000000`, 0/128 top-1 flips against
  q4lite refs `f800b36fa`/`06d06c724`). Our corresponding shipped feature (gfx12 WMMA prompt
  attention) is **not** bit-identical — our tree documents KL 0.0003/0.0014 and keeps it
  default-on-with-opt-out + FP32-fallback rather than claiming exactness. The claim does not
  transfer, and nothing here would have been behind a default-off switch in any case (no port).

## 6. Base discrepancy (noted; immaterial to the verdict)

The plan names base `saguaro/q1-int-138b` (1.3.8 merge). This worktree is at `cde67168cb`
(VERSION **1.3.7-rc1** + slot-picture-saves), which is an **ancestor** of the int-138b tip
(`93ab48d277`) and **149 commits behind** it. I audited the worktree I am in, then re-checked the
load-bearing facts at the int-138b tip so the verdict holds at the plan's named base too:
- `engine/src/q4lite` absent at both (§3).
- `qsa_prompt_attn.cu` **byte-identical** at both (blob `b1a2d16b`) — technique 1's finding is
  base-independent.
- `--mtp-q4` / `make_q4_dense` / `GGML_Q4_0` present in `mtp.cpp` at both;
  `arch_defaults.cpp:117` `SAGUARO_HIP_WMMA=1` at both; `s2_expert_grouped.cu` present at both.
  (`mtp.cpp`, `arch_defaults.cpp`, `s2_expert_grouped.cu`, `verify.cpp`, `generate.cpp` differ
  over the 149 commits in ways unrelated to the audited features.)
The verdict is unchanged at either base. Flagged as an open question (§9, Q1) in case the manager
expected the worktree to sit at int-138b.

## 7. What changed

**Nothing.** No engine, serve, docs, test, build or NOTICE file was edited; no switch added; no
code ported (none applies). `serve/qfn_engine.py` untouched (the generated-file rule is moot —
the extractor pair is absent in this tree). The only file written is this report.

NOTICE: no change owed — NOTICE.md:3-8 already carries the tree-wide Strata MIT credit
("Saguaro is a fork of Project Maya (itself a fork of Strata) ... Credits: ... Strata (Niko1221
and the Strata contributors) - their MIT License and copyright notices are kept unchanged"). The
plan's "Credit MIT code in NOTICE" is satisfied by the existing credit and vacuous here (no code
ported).

## 8. Tests run and results (off-card, CPU-only, one at a time)

No code changed, so the plan's off-card checks confirm the (clean) base state rather than gate a
port. Run with the house interpreter `/opt/llm/saguaro/.venv/bin/python`:

- `tools/check_non_linux.py` — **30 of 31 sources checked, 1 skipped, rc 0**. The skip is
  pre-existing: `engines/qfn/src/core/mtp.cpp` includes `ggml.h` and no llama.cpp checkout is
  present (`--ggml-dir` / `$SAGUARO_GGML_DIR` / `third_party/llama.cpp` all absent) — the same
  skip the int-137a/138 reviews recorded.
- `tools/check_hip_compat.py` — **rc 0**: "every CUDA name and header the HIP build compiles has a
  mapping, no inline PTX, no void* arithmetic, and no CUDA-only declaration the HIP build uses."
  (One benign `SyntaxWarning` from the tool's own inline string; the check passes.)
- HIP `-fsyntax-only` (ROCm 7.1 clang): **not runnable on this box** — no `nvcc`/`hipcc`/`clang`
  and no ROCm install are present (re-verified: `command -v` empty, `/opt/rocm*` absent), and the
  plan's `/data/llm/toolchains/rocm-7.1-syntax` path is outside this run's worktree boundary.
  Moot anyway: there is no code change to syntax-check. The device compile is the manager's engine
  build if a future port lands.
- No test module was run beyond the two named check tools (the plan names no unit-test module;
  nothing changed to exercise). No GPU, no engine, no `nvidia-smi`, no CUDA/HIP binary.

## 9. Open questions

1. **Base.** The plan names `saguaro/q1-int-138b`; this worktree sits 149 commits behind it at
   1.3.7-rc1 (`cde67168cb`). The audited features are present at both (§6), so the verdict holds —
   but if the manager expected the worktree at int-138b, the checkout is off and worth a look.
2. **gfx11 (RDNA3) WMMA default.** Our tree keeps gfx11 WMMA prompt attention opt-in
   (`SAGUARO_HIP_WMMA=1`), unlike the PR's gfx11 default-on. This is deliberate (our WMMA is not
   bit-identical; KL 0.0003/0.0014) and moot for a gfx1201-only AMD fleet. If a gfx11 card ever
   joins the fleet, that policy is the one decision this PR would prompt — and it would be an
   output-changing one needing its own gate, not a silent port.
3. **PR is OPEN.** #8376 is unmerged (state OPEN, `mergedAt` null). If it later merges or is
   re-diffed, re-run this audit; the q4lite structural verdict would not change, but the
   per-technique "already-have" notes (especially `--mtp-q4` vs int8 projections) are worth
   re-reading against whatever lands.
4. **`--mtp-q4` scheme difference.** Our MTP quantisation is Q4_0 (projections + head); the PR uses
   int8 projections + Q4_0 head. If a future VRAM squeeze wants the PR's exact byte counts
   (51 + 68 MiB), that is a re-implementation choice on our MTP path, not a port of #8376.

## 10. The manager's card test (≤5 min)

**None owed.** Nothing was built or changed and no switch was added, so there is nothing to grade
on a card (the dflash2-hip precedent, `1f07793fcb`, records the same for a does-not-apply verdict).
For context only — not owed by this run — the two existing shipped features this audit surfaced
are already live and need no new work: gfx12/RDNA4 WMMA prompt attention is **default-on** for our
gfx1201 cards (`SAGUARO_HIP_WMMA=0` to opt out, `arch_defaults.cpp:117`), and `--mtp-q4
all|proj|head` is an opt-in MTP VRAM saver. If the manager ever wants a 9070 XT confirmation, a
single `SAGUARO_HIP_WMMA=0`-vs-default prompt-attention A/B on the existing engine would cover it,
but that is calibration of an existing feature, outside this audit's scope.

## 11. Disclosures

- No GPU of any kind: no CUDA/HIP test binary, no engine run, no `nvidia-smi` (not even a query).
- No sub-agents; no questions asked; decided and carried through.
- Relative paths only; no `cd`, no `git stash`, no `pkill -f`/`pgrep -f`, no `git add -A`.
- Temp files under `scratch/audit-hip-rdna3/` (the fetched PR diff + body), untracked.
- One disclosed network operation: `gh pr view`/`gh pr diff -R Niko1221/Strata 8376` (public-PR
  read, the house way per §2). No filesystem path outside the worktree was read, listed or
  written (no `/tmp`, no `/opt/llm` beyond the house interpreter, no other `/data/llm` folder).
- `serve/qfn_engine.py` untouched; the generated-file rule is moot (no generator in this tree).
- This report is committed named-path with `-f` past the shared `info/exclude` that names
  `REPORT-audit-hip-rdna3.md` (line 1207), the house way; `PLAN-audit-hip-rdna3.md` stays
  uncommitted (untracked), per the house convention. No attribution trailers
  (no Co-Authored-By / Claude-Session / Assisted-by).