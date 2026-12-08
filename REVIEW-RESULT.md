# REVIEW-RESULT-port-strata-dflash2-hip

**Verdict: MERGE-WITH-NITS**

Scope reviewed: `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` = one commit (1f07793fc) adding
REPORT-port-strata-dflash2-hip.md (+244) and nothing else — no code, build files, generated files or docs touched.
The deliverable is a verified stop: Strata PR #8605 (top-10 item 7 of the survey) judged not applicable to our tree
per the plan's rule ("If the report marks it 'evaluate' or conditional, answer that first in a REPORT and stop if it
does not apply"). Every load-bearing claim in the report was re-checked independently against the tree, the recovered
source report, the fetched PR diff, the repo's object store, and upstream. Two citation nits; no substantive errors.

## Findings

### Low (2 nits — no action owed)

1. REPORT-port-strata-dflash2-hip.md:166 cites "dflash2_parity.cpp:29 hardcodes H = 2560"; the constant is at
   engines/qfn/src/core/dflash2_parity.cpp:30 (`const int H = 2560, tapn = 5 * H;`). Off-by-one line number;
   substance correct (the parity tooling is Flash-Next-shaped).
2. REPORT-port-strata-dflash2-hip.md:175 cites "engines/qfn/CMakeLists.txt:940-951" for the six EXCLUDE_FROM_ALL
   DFlash2 tools; the targets span engines/qfn/CMakeLists.txt:942-957 (940-941 are the comment) — dflash2_small_bench
   (:954) and dflash2_attn_bench (:957) fall outside the cited range. Substance verified correct: all six are
   `add_executable(... EXCLUDE_FROM_ALL ...)` and GPU-only.

## Verification record (what I re-checked myself, with file:line)

1. **Diff and commit hygiene**: parent of HEAD is exactly ec20e9978; the commit adds only the report (named path,
   `git show --name-only` = the one file); no Co-Authored-By / Claude-Session / Assisted-by lines; worktree clean
   (`git status --porcelain` empty). The report was force-added past the shared info/exclude that names it
   (line 817, re-confirmed with `git check-ignore -v --no-index`; the generic `REPORT-*.md` rule is line 28) — the
   house way per 386ec89a4 / ff2e8b2b7. PLAN-port-strata-dflash2-hip.md stays uncommitted (excluded at
   info/exclude:816), per the plan.
2. **Source-report recovery**: scratch/REPORT-up-strata-1207.md is byte-identical to
   `git show 14085eb51:REPORT-up-strata-1207.md`; item 7 (scratch/REPORT-up-strata-1207.md:113-119) matches the
   report's characterization, including the "Qwen4 geometry on HIP wave32 and the ring-log constants are the gap to
   verify" instruction and the ~12-20h estimate. Both scratch artifacts are untracked under the gitignored
   scratch/ (.gitignore:22).
3. **PR #8605 facts re-verified live** (read-only `gh pr view`, public repo Niko1221/Strata): author MoFaye, branch
   pr/dflash2-q4lite-hip, single commit 5a3a67a62a2465541fcafd251ac6d3b33451184b, state CLOSED, closedAt
   2026-12-08T09:17:50Z, mergedAt null; cross-referenced #7797/#7927 also CLOSED unmerged; benchmark figures
   (95.78 -> 186.88-188.22 tok/s, 3.84 tok/rnd, 64.5% acceptance, 1.56 ms/rnd, RX 7900 XTX gfx1100) match the PR
   body verbatim. The report's snapshot-drift note (REPORT-port-strata-dflash2-hip.md:201-204) stands.
4. **PR diff artifact**: scratch/port-strata-dflash2-hip/pr8605.diff is 3 files, +63/-43 (re-counted); every hunk
   described in the report matches — the gate split into flash_next_shape/q4_lite_shape (HD/rank/L/window checks
   unchanged), `dyn_stride = find(akp).rows` / `dyn_half = dyn_stride / 2`, ring-log `N_` / `N_ / 32`, the
   n_qg/qg_per_kv/kvh/g0 derivations, the `tc_ok && n_head == 32 && n_kv == 8` gate, the `dim3(n_qg, ...)` launches,
   and `NH_, NKV_` passed to df2_attention.
5. **The stop's core reasoning, point by point**:
   - Qwen4 refuses DFlash2 by design: engines/qfn/src/program/generate.cpp:3571-3577.
   - The only QFN DFlash2 pack pinned is Flash-Next's: engines/qfn/strata_control/drafting.py:88-89 (REPO/REVISION);
     served only through the CLI opt-in: generate.cpp:6613-6617 ("one card and the CLI run (not --serve, --batch or
     a layer split)"). Extra support the report does not cite: engines/qfn/strata_control/drafting.py:147
     `ENGINE_SERVES_DFLASH2 = False` and :102-110 `supported_model` (Qwen3.8-Flash-Next/Gyro only) — the app/Terminal
     shows a DFlash2 toggle but `decide()` can never return the flags in this release, so §0's "the setup surface
     never offers QFN's DFlash2 ... besides the CLI opt-in" holds.
   - Load gate and kernels hardcode the Flash-Next shape: engines/qfn/src/core/dflash2.cpp:170; kDf2Kv=8 /
     kDf2Gqa=4 engines/qfn/include/strata/kernels/dflash2.hpp:14-15; grids/indexing
     engines/qfn/src/kernels/cuda/dflash2.cu:110/116/125/144/253-268/691/693; the dyn 640/320
     engines/qfn/src/core/dflash2.cpp:245/451/462/466/476. The only `2560` in dflash2.cpp is the gate's (re-grepped).
   - The algebraic-identity claim for the Flash-Next pack holds: with n_head=32/n_kv=8 the PR's expressions reduce to
     n_qg=8, gqa=4, qg_per_kv=1, kvh=qg, g0=0 — identical partials indexing, Q loads, block loads and merge grid
     (kDf2Kv*32 = n_qg*32); checked hunk-by-hunk against pr8605.diff. `dyn_stride = find(akp).rows = 640` is
     consistent with the tree's hardcoded 640 (the engine runs on the Flash-Next pack, and the gemm fills the B*640
     dyn_).
   - Ring-log mechanism absent: zero hits tree-wide in engines/qfn for LogChunk / log_flush / flush_slot / h_logq /
     h_logd / rb_q_ / rb_d_ / a rebuild path (the async_log_flush hits are the engine's async logging facility,
     engines/qfn/include/strata/core/async_log.hpp:302); the ring holds only committed rows
     (engines/qfn/include/strata/core/dflash2.hpp:14-16); our dflash2.cpp is 616 lines while Strata's hunks sit at
     ~885-1080 of a >1100-line file.
   - WMMA kernel absent: zero wmma / gfx11 / gfx12 / tc_kernel hits in engines/qfn/src/kernels/cuda/dflash2.cu and
     engines/qfn/include/strata/kernels/dflash2.hpp (re-grepped); DFlash2 compiles for HIP
     (engines/qfn/CMakeLists.txt:519-524, comment at :523 "the Metal and SYCL builds compile without it").
   - Wave32 safety of the scalar kernel verified independently: engines/qfn/src/kernels/cuda/dflash2.cu:102-249
     contains exactly four cross-lane operations — `__shfl_xor_sync` offsets 1 and 2 at :198-199 and :210-211 (no
     atomics, ballots or other shuffles in the kernel body) — xor never crosses a 4-lane boundary, so semantics are
     identical on wave32 and wave64. The report's conclusion stands.
   - Pack tool pruned: f5ec61040 deleted engines/qfn/tools/dflash2_pack.py; the stale references
     (generate.cpp:976/:1225/:6617, engines/qfn/include/strata/core/dflash2.hpp:6,
     engines/qfn/strata_control/drafting.py:84) all confirmed present and correctly flagged pre-existing.
   - Setup/docs surface: tools/qfn_calibrate.py:1-2 (Lamina MTP), saguaro.py:593-597 (the `--dflash` offer is GLM's
     Anbeeld pack, CC BY-NC-ND 4.0, a different engine's src/core/glm_dflash.cu — file exists), docs/MODELS.md:364-370
     (kernels compiled for Qwen4's and Flash-Next's sizes alone) and :381-392 (Qwen4's opt-in drafter is DMTP).
   - gfx1201 measurement gap: zero dflash hits in docs/SPEEDS.md and docs/AMD_SAGUARO.md (re-grepped);
     dflash2_auto_cap at generate.cpp:6636-6641. Correctly classed as a calibration question, not a code gap.
6. **Precedents exist with the cited content**: d6a57cf0d ("would be dead code, which the plan's 'port EXACTLY what
   the upstream PR does' rule does not license", its report :128-129), ff2e8b2b7 (card-script rule "presupposes a
   ported change with a switch", its report :207-208), 9a1dfef07 (the mtp_loads wording, verbatim in its commit
   message), 1bd6798b2, ff0e6c4fa, 386ec89a4. Strata objects e360d16c5 / 2452819c6 / 7afa6a77b are in this repo's
   object store with the matching subjects ("q4lite: Q4LITE_HIP builds strata-q4-lite for AMD wave32" etc.).
7. **Survey nuance worth recording** (not a report error): the source report's "our dflash2 is shape-aware (n_embd/hc
   are parameters, dflash2.cu:659, dflash2.hpp:93)" refers to the tap kernels df2_tap_gr / df2_tap_rows
   (engines/qfn/src/kernels/cuda/dflash2.cu:659, engines/qfn/include/strata/kernels/dflash2.hpp:93), which are
   parameterized; the attention path and load gate are not. The report verifies the two gaps the survey named; a
   future reader should not read "shape-aware" as covering the drafter geometry.

## The brief's checklist

- **Correctness bugs**: none — no code changed. The stop is justified by the plan's rule and the no-code precedent
  (d6a57cf0d etc.); the gate-widening-alone would indeed be harmful (the gate is the hardcoded kernels'
  precondition), as the report argues.
- **Behaviour with the feature OFF unchanged**: N/A — the diff touches only the report; every code path is
  byte-identical to the base by construction.
- **Locks / threads / stdout interleaving**: N/A — no code.
- **Generated file**: serve/qfn_engine.py untouched (not in the diff); the source + generator rule not engaged. OK.
- **Tests that really exercise the change**: the plan names no test module; no code changed, so nothing to build or
  test. The repo's DFlash2 tools are GPU-only EXCLUDE_FROM_ALL (engines/qfn/CMakeLists.txt:942-957) and GPU runs are
  forbidden this run — correctly not run. None owed.
- **No paths outside the repo, no secrets**: none. The report discloses the plan's /data/llm paths were NOT opened
  (recovery from the repo's own history instead). No secrets; the pack hashes in drafting.py are public model
  metadata, pre-existing.
- **Version**: stays 1.3.5-dev (VERSION); the plan's 1.3.6 target is the release process's — consistent with the
  no-code precedent (ff2e8b2b7 left VERSION/CHANGELOG untouched).

## Manager's GPU list

None owed — nothing built or changed, no switch to grade POS/NEU/NEG (matches REPORT-port-strata-dflash2-hip.md §5).
Host classes a future live port would touch are recorded there: RX 9070 XT gfx1201 primary, T4 sm_75 / P40 sm_61
compile-only, Mac Metal N/A (engines/qfn/CMakeLists.txt:523).

## Reviewer disclosures

- Read-only review: wrote REVIEW-RESULT.md only, and committed that one file named-path with `git add -f` past the
  shared info/exclude line 42 that names this exact file (the house way, as with the REPORT files); nothing else was
  edited, added or committed.
- Three read-only `gh pr view` queries (Niko1221/Strata #8605, #7797, #7927 — public PRs) to re-verify the report's
  upstream-state claims; network reads only, no GPU.
- No GPU/CUDA/HIP binary run, no engine, no nvidia-smi, no builds, no tests (the plan names none; no code changed).
- Relative paths only; no cd outside the worktree; no git stash; no pkill/pgrep; no sub-agents; scratch/ untouched.