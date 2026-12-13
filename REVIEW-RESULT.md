# REVIEW-RESULT — audit-hip-rdna3 (Strata PR #8376 audit)

**Verdict: MERGE-WITH-NITS** (nits are wording inaccuracies in the report; the verdict and the run's actions are correct).

Reviewed `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` (one commit, `d504906654`:
REPORT-audit-hip-rdna3.md only, +243/−0; no code, build, test, doc or NOTICE file changed) against
PLAN-audit-hip-rdna3.md and REPORT-audit-hip-rdna3.md, read-only. Re-ran the plan's two named check
tools (CPU-only, one at a time) and independently re-verified the report's load-bearing facts.

## 1. The run followed the plan

The plan's rule is "audit our tree at the cited file:line first; if it does not apply, say so in the
report and stop." The coder's verdict is DOES NOT APPLY / NO CODE CHANGED, and that is correct and
now independently confirmed:

- **Diff scope**: `git diff --stat cde67168cb..HEAD` = 1 file, +243 (the report alone). Nothing else
  to review: no correctness bug possible, no feature-OFF path to check, no lock/thread/stdout
  surface, `serve/qfn_engine.py` untouched (and the extractor `tools/saguaro/extract_qfn_engine.py`
  is absent from this tree, so the generated-file rule is moot, as the report states).
- **Structural fact**: `engine/src/q4lite` absent at HEAD and at the plan's named base
  `93ab48d277` (`git ls-tree` empty at both; `engines/qfn` present at both). The q4lite kernel
  vocabulary (`k_i8_dir`, `k_s8_split`, `k_s8_nt`, `k_hc_up_mix`, `k_router_n`, `k_gemv_i8`,
  `k_gemv_q4_head`, `q4_moe`, `q4_hc`, `q4_router`, `trit_dev`, `fwht128`, `STRATA_Q4_D_GRP`,
  `STRATA_Q4_NOFUSE`, `STRATA_Q4_PF_I8`, `prompt_attn_wmma_body`, `SmemWT`, `FP16_KV`) has **zero
  hits in tracked code** (`git grep` over the whole tree; the only hits are the report itself and,
  for `STRATA_HIP_WMMA` alone, vendored reference docs — see NIT-1).
- **Divergence of the one shared-lineage file**: `engines/qfn/src/kernels/cuda/qsa_prompt_attn.cu`
  is byte-identical at both bases (blob `b1a2d16b`, re-hashed here) and every cited line checks out:
  `SmemW` :2188 with `uint8_t v[4][WCH][WVS]` :2193, `i8_to_h` :2211, `prompt_attn_wmma_kernel`
  :2222, `STRATA_PA_WMMA` for gfx11+gfx12 :2164-2174, `PA_KL`/`PA_KOFF`/`PA_ROW` :2176-2183,
  the R9700/gfx1201 measurement comment :2526, the KL 0.0003/0.0014 disclosure :2486-2488, the
  launch-failure fallback :2488-2489/:2536, gfx12 default-on / gfx11 opt-in / `auto` :2484-2543.
  The saved PR diff (`scratch/audit-hip-rdna3/pr8376.diff`) confirms Strata's file is a different
  design (`SmemWT` with `part`/`p`/`lsum` float arrays, `VElem` template added by the PR) — the
  hunk cannot land here.
- **Already-have findings**: `arch_defaults.cpp:117` `{"SAGUARO_HIP_WMMA", "1"}` at both bases;
  `mtp.cpp` `bf16()` :229-230 (uint16_t, no BF16→FP32 widening), `bf16_gemv_fp32_mmvf(_multi)`
  :1419/:1423, `make_q4_dense` :245-297, `--mtp-q4` parse/decl/`set_q4` at
  `engines/qfn/src/program/generate.cpp`:1077-1078/:1344/:3686-3689/:7186 (all line numbers exact);
  `verify.cpp` grouped lambda :2579-2590 (`native_expert_grouped` for GGUF layers else
  `moe_grouped_s2`) and the GMAX-8 note :868-872; `s2_expert_grouped.cu` present at both bases;
  `mtp.cpp` carries 19 `mtp-q4`/`make_q4_dense`/`GGML_Q4_0` hits at `93ab48d277`.
- **NOTICE**: NOTICE.md:3-8 does carry the tree-wide Strata MIT credit, so the plan's credit clause
  is satisfied and vacuous with no port. Correct.
- **Base discrepancy (report §6/Q1) confirmed**: HEAD `cde67168cb` is an ancestor of
  `93ab48d277` and exactly 149 commits behind it (`git rev-list --count` = 149); the load-bearing
  facts were re-checked at the tip by me as well and hold at both, so the verdict is base-independent
  as claimed.

## 2. PR-artifact verification (the fetched diff, in-worktree)

- `scratch/audit-hip-rdna3/pr8376.diff`: 4865 lines, 25 `diff --git` headers = 24 ×
  `engine/src/q4lite/*` + 1 × `engine/src/kernels/cuda/qsa_prompt_attn.cu` — exactly the report's
  file list. The claimed **+2420/−511 recomputes exactly** from the saved diff (2445 `+` lines
  minus 25 `+++` headers; 536 `−` minus 25 `---`).
- `scratch/audit-hip-rdna3/pr8376.body.json` (body text only) contains every quoted PR-body fact:
  gfx1150 / Ryzen AI 9 HX 370 / Radeon 890M, "bit-identical", the Limits naming gfx1201/gfx1100
  unverified, golden KL 0.000000 against refs `f800b36fa`/`06d06c724`, `hipHostMallocMapped`/PLE,
  the 51/68/203/101 MiB numbers, `head_rows`, `STRATA_GEOMETRY=q4_lite`, `q4_par_kl.py`,
  `Qwen4-35B-A3B-Compact`, `--kv fp16`, `STRATA_HIP_WMMA`.
- No Strata remote is configured (`git remote -v`: origin/fork/saguaro only), consistent with the
  disclosed `gh` fetch being necessary; no filesystem path outside the worktree was touched by the
  coder or by this review. Secret scan over `scratch/audit-hip-rdna3/`: clean (the only grep hits
  are benign PR-diff code comments containing the word "tokens"). The disclosed `gh` account name
  `ksanislo` is a public username, not a secret.

## 3. Tests re-run by this review (CPU-only, one at a time, house interpreter)

The plan names no unit-test module (nothing changed to exercise); its named off-card checks:

- `tools/check_non_linux.py` — **rc 0**, 30 of 31 checked, 1 skipped (`engines/qfn/src/core/mtp.cpp`,
  pre-existing: includes `ggml.h`, no llama.cpp checkout present). Reproduces the report §8.
- `tools/check_hip_compat.py` — **rc 0**, with the same benign `SyntaxWarning` from the tool's own
  inline string. Reproduces the report §8.
- HIP `-fsyntax-only`: not runnable on this box and moot (no code change); the report's statement
  stands.

**GPU tests owed by this run: NONE.** No code changed, nothing built, no switch added — there is
nothing to grade on a card, matching the report §10 and the dflash2-hip precedent it cites. The
two shipped features the audit surfaced (gfx12/RDNA4 WMMA prompt attention default-on,
`--mtp-q4 all|proj|head`) are context only; no new card work is required or implied.

## 4. Findings

### NIT-1 — "0 hits each" overstates for `STRATA_HIP_WMMA` (REPORT-audit-hip-rdna3.md:60, :79)

The §3 vocabulary list includes `STRATA_HIP_WMMA` and claims "all 0 files"; §4 Technique 1 repeats
"no ... `STRATA_HIP_WMMA` (0 hits each)". There are in fact 3 hits in tracked vendored reference
docs: `ref/polystrata/docs/AMD_HIP.md`:165, :311, :463 (Strata's own doc, describing this tree's
switch behaviour — `SAGUARO_HIP_WMMA`). Every other listed term is genuinely 0 in tracked code.
Immaterial: the hits are documentation, not q4lite code, and the divergence/NOT-APPLICABLE findings
do not depend on this term. A one-word fix ("0 code hits") would have been exact.

### NIT-2 — incomplete path for `generate.cpp` citations (REPORT-audit-hip-rdna3.md:133)

The §4 Technique 3 citations say "generate.cpp:1077-1078 decl, :1344 usage, :3686-3689 parse,
:7186 `set_q4(...)`" without the directory; the file is
`engines/qfn/src/program/generate.cpp` (all line numbers exact there). Unambiguous in context
(the sibling `engines/qfn/src/core/mtp.cpp` is given in full), but the full path would be better.

### INFO-1 — PR metadata claims not persisted (REPORT-audit-hip-rdna3.md:25-27)

The saved `pr8376.body.json` holds only the body text; the state (OPEN), author (`abbra`), created
date (2026-12-06) and head-branch (`hip-q4-prefill-speedup`) claims came from `gh pr view` output
that was not kept under `scratch/`. Not re-verifiable offline; nothing load-bearing rests on them
(the numbers that do — +2420/−511, 25 files — recompute exactly from the saved diff). For the
record only.

### INFO-2 — extra unlisted scratch files (REPORT-audit-hip-rdna3.md:50, :235)

`scratch/audit-hip-rdna3/` also contains `commit-msg.txt` (the commit message) and empty
`err1.txt`/`err2.txt`, which §2/§11 do not list (they name only pr8376.diff and pr8376.body.json).
Harmless, untracked (`.gitignore`:22 covers `scratch/`); noted for completeness of the disclosure.

### INFO-3 — base checkout question is real and correctly flagged

Report §9 Q1 (worktree 149 commits behind the plan's named base) is confirmed by this review; the
verdict holds at either base, so no action is forced, but the manager may want the checkout
aligned for future runs.

## 5. Hygiene

Single commit `d504906654`, named-path (`-f` past the shared `info/exclude`:1207, the house way),
no attribution trailers (the message ends with the disclosure paragraph; no Co-Authored-By /
Claude-Session / Assisted-by lines), `PLAN-audit-hip-rdna3.md` uncommitted via the shared
`info/exclude`:1206 as stated, working tree clean after the run. This review wrote and committed
REVIEW-RESULT.md only (force-added past `info/exclude`:42), changed no other file, ran no GPU code,
used no sub-agents. The only absolute paths surfaced during this review were the shared git
directory's own `info/exclude` lines, reported by git's plumbing (`git rev-parse
--git-common-dir`, `git check-ignore -v`) — repository metadata, not an external workspace path;
no `/tmp`, no `/opt/llm` beyond the house interpreter, no other `/data/llm` folder was read,
listed or written.