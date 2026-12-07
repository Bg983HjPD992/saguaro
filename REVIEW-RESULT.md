# REVIEW-RESULT-burst-b-attn

MERGE

`git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` (HEAD `6f5f37497`) reviewed against
`PLAN-burst-b-attn.md` and `REPORT-burst-b-attn.md`. Verdict: **MERGE** - no HIGH/MEDIUM/LOW defect;
three immaterial observations below.

## Scope

The range contains two groups:

- **burst-a's commits** (`1cdf7c574`, `4d4a0e9b4`, `3df835f9a`, `9a29e74d1`, `96d3d11ec`) - the code
  diff plus its report and its review result. Already reviewed in the tracked `REVIEW-RESULT.md`
  (commit `96d3d11ec`, verdict MERGE-WITH-NITS on HEAD `9a29e74d1`); not re-reviewed here beyond the
  ancestor check the plan requires ("merge saguaro/q1-burst-a first" - `96d3d11ec` is an ancestor of
  HEAD, confirmed in `git log`).
- **The three new burst-b commits** - the subject of this review:
  - `da6425d52` - `docs/design/burst-b.md` alone (+417),
  - `b39dd6d03` - the same doc's geometry correction (+49 -40),
  - `6f5f37497` - `REPORT-burst-b-attn.md` alone (+162).

The plan is INVESTIGATE + DESIGN, doc-only, "commit the doc only". No code, no build, no engine.

## Checks

### 1. Commit hygiene and the generated-file rule

- `git show --stat` on each new commit: `da6425d52` and `b39dd6d03` touch `docs/design/burst-b.md`
  alone; `6f5f37497` touches `REPORT-burst-b-attn.md` alone. Named-path commits, doc-only, as the
  plan says.
- Author/committer Ken Sanislo only; no Co-Authored-By / Claude-Session / Assisted-by lines in any
  of the three commits.
- `serve/qfn_engine.py`: `git log ec20e9978..HEAD -- serve/qfn_engine.py` is empty - untouched
  anywhere in the range; the generated-file rule is not engaged.
- The report-vs-plan tension ("never commit REPORT/PLAN files" vs the run brief's "until the report
  is committed") is disclosed at REPORT:36-38 and follows the house pattern recorded in
  `96d3d11ec` and `005f6d00f` (force-add past the ambient exclude). Accepted.

### 2. Feature-OFF behaviour, locks, threads, stdout

No code changed in the reviewed commits, so every runtime path is byte-identical by construction -
trivially satisfied. No locks, threads or stdout writes introduced (there is no code).

### 3. The investigation's citations - all verified in this tree

Every load-bearing `file:line` in the doc and report was read at the cited location:

- **The per-row finding (§1)**: `grid = dim3(n_chunks, n_head_kv, n_q)` at
  `engines/qfn/src/kernels/cuda/qsa_decode_attn.cu:1034`; the per-row argument offsets (q/ids/step/
  part_acc/part_m/part_l) at `:163-168`; `load8` K scoring at `:247`/`:265`; `qsa_decode_attn_batch`
  defined at `:1129`; the Turing `attn_chunk_q8_v3_kernel` at `:374`; `qsa_decode_attn_batch_rows` at
  `:1205` with its per-row loop at `:1234-1240` (the doc's "removes launch overhead but still reads
  per row" is exact - the rows form calls the same batch kernel per row). The per-row independence of
  selections: `idx_select` at `engines/qfn/src/core/verify.cpp:1882-1886` (`qsa_block_scores` +
  `qsa_block_topk` writing `sel_` strided by `cap_` per row); the shared pooled-key tiled GEMM
  (`block_scores_simt_kernel`, `qsa_select.cu:734`) reading `idx_pooled` (`layer.hpp:269`), not the
  K/V cache - the doc's two clarifications are correct and keep the finding from being over-read.
- **Geometry (post-fix)**: `qwen4_35b_a3b()` at `geometry.hpp:86-106` (n_embd 2048, 40 layers,
  n_head 16, n_head_kv 2, n_expert 256, 8 used, n_ff 512); `geo::Shape<true>` at
  `kernel_geo.hpp:14-41` with `kQsaLayers = kLayers / 4` → **10 QSA / 30 GDN** and `kG = 16/2 = 8`;
  the shape-shared `kHC 4 / kNKV 2 / kHD 256` at `compiled_geo.hpp:35-40`; the `idx_block 4` /
  `idx_top_k 2048` defaults at `geometry.hpp:46-47` that Qwen4 does not override. The Flash-Next
  struct defaults (`geometry.hpp:25-59`, 2560/48/24/512) are correctly identified as *not* the
  shipped shape - the `b39dd6d03` correction is real and its new figures are the ones the source
  supports.
- **Selection width (§2)**: `qsa_selection_width` at `qsa.hpp:133-136` = `min(n_kv, idx_top_k +
  idx_block - 1)` = 2051 for any n_kv ≥ 2051; `max_blocks_ = max_cells/idx_block + 2` at
  `verify.cpp:870`.
- **The design's change sites (§3, §6)**: `kVerifyMaxT = 8` (`verify_kernels.hpp:21`) and the
  `Verifier::init` check (`verify.cpp:837`, which also checks `cpu::MAXT`); `MAX_T = kVerifyMaxT`
  template (`verify_kernels.cu:93`); `MAXT = 8` (`cpu/expert.hpp:142`); `kPartK = 8` with the
  "window holds at most kVerifyMaxT (8) rows" comment (`splitk.hpp:41-43`); the multi-column banner
  "ncols = 2..8" (`native_mmvq.cu:823`) and the exact-multi contract (`native_mmvq.hpp:29-34`,
  default on) and the il 2..4 cap (`:186-190`); `exec_[2][9]`/`exec_nr_[2][9]` (`verify.hpp:678-679`),
  `batch_graph_bytes()` (`:252-254`), `instantiate_evicting` (`:518-521`), the capture-all comment
  (`:348`); `capture(int T)` (`verify.cpp:2748`); `kMaxT = 8` (`draft_policy.hpp:25`), `burst_active()`
  (`:91`), `kShape` (`draft_policy.cpp:13`), the ctor clamp (`:29-30`), `observe` (`:154`),
  `observe_chain` (`:261`); the engine caps `o.spec = std::min(o.spec + 2, 8)` and the chain cap
  (`generate.cpp:4021`, `:4029`), `SuffixDrafter(..., 64, ...)` (`:14578`), `policy(S)` (`:14579`);
  the T-strided buffers and the carve list (`verify.cpp:873`, `:1023-1052`, `:1278`), `xq_`/`sh_xq_`
  already T-column (`:1030-1031`), the `nm`/`mm` multi-column lambdas (`:1589-1606`), the
  `qsa_decode_attn_batch` call sites (`:2114` solo). Every citation landed.

### 4. The measurement - arithmetic re-derived independently

Recomputed with `python3 -c` in this worktree; all figures in doc §2/§4 and the report match:

- per row per QSA layer: 2051 × 2048 B = 4,200,448 B = 4.006 MiB;
- whole window (10 layers): T=8/16/32/64 → 320.47 / 640.94 MiB / 1.25 / 2.50 GiB, T=64 exact
  2,688,286,720 B - the doc's table and its "exact bytes" line are right;
- arena per-token sum of the doc's own table terms: 3,093,448 B ≈ 2.95 MiB (the report's
  3,093,420 differs by 28 B inside the table's rounded "~18,432"/"~29,600" terms - immaterial);
  T=8/16/32/64 → 23.6 / 47.2 / 94.4 / 188.8 MiB ≈ the doc's 24/47/94/189; delta T=8→64 = 165.2 MiB;
- `attn_scratch_` term: (33×16×258 + 64) × 4 = 545,152 B, matching `verify.cpp:871`'s
  `qsa_decode_attn_scratch_floats(cap_, s)` at cap 2051;
- KV cache 10 × 100000 × 2048 B = 1.907 GiB; pooled keys 10 layers × 25002 × 128 × 4 B = 122.1 MiB;
- dense contrast: 100000 × 2048 / 4,200,448 ≈ 48.8 ≈ the doc's "~48×";
- the 8 KB query tile (G=8 × HD=256 floats) in §3.7 is right for Qwen4.

### 5. The geometry-error disclosure

The report's self-disclosure (REPORT:31-34, open question 7) is accurate: `da6425d52`'s message
carries the pre-fix Flash-Next-derived figures (12 QSA layers, 385 MiB…), the fix commit `b39dd6d03`
supersedes them, and no history was rewritten. Honest and complete.

### 6. The unread survey

Verified independently: `git log --all -S "SURVEY-QFN"` matches only commit messages that mention it,
and `git log --all --diff-filter=A` shows no `SURVEY-QFN*` file was ever added to this repo. The
plan's "copy it in" was impossible under the run rules and the absence is real, not an excuse -
consistent with the burst-a and burst-replay records. The design proceeding from the plan's own
enumeration plus the code is the right call, and it is flagged (REPORT open question 1).

### 7. Outside paths and secrets

The only outside path referenced anywhere in the new files is the plan's own `/data/llm/logs/...`
citation (not accessed) and the report's description of the ambient git exclude (a description of
house practice, not a read). No secrets, no keys, no tokens in the diff.

### 8. Tests

The plan names no test module ("Commit the doc only") and the reviewed commits change no code, so
there was nothing to run - the coder ran none, which is correct. I ran none either. No GPU, no engine,
no build, nothing outside this worktree read, listed or written.

## Findings by severity

**HIGH / MEDIUM / LOW: none.**

Observations (immaterial, no action required):

1. `docs/design/burst-b.md:154-155` cites `native_mmvq.hpp:15-19` for "ncols 2..8", but that contract
   line reads "1..8"; the 2..8 bound is the kernel banner at `native_mmvq.cu:823` (also cited). The
   claim is right (multi-column implies ≥2, and the kernels cover up to 8); only the citation pairing
   is loose.
2. `REPORT-burst-b-attn.md:116`'s "3,093,420 B" per-token arena vs the doc table's terms summing to
   ≈3,093,448 B - both round to 2.95 MiB and the gap sits inside the table's own "~" terms.
3. `docs/design/burst-b.md:373`'s "≈ 122 MiB" pooled keys is the ×10-QSA-layer figure
   (12.2 MiB/layer × 10); the doc does not spell the ×10 out, though the number is correct.

Note, not a defect: the review range's code content (burst-a's `generate.cpp`, `draft_policy*`,
`suffix_drafter*`, tests, `tools/test_repeatable_switches.py`) was reviewed and accepted in
`96d3d11ec`; this review's subject is the three new doc/report commits.

## GPU tests left to the manager

**None for this step** - the change is documentation only; nothing on a card can regress. The card
work the doc itself lists for *when step B is implemented* (doc §7; REPORT:125-138): bitwise parity
of the future multi-query kernel across all four KV modes and both bodies, wide-window greedy
identity, the AIMD speed A/B plus the union-savings measurement, and the T=64 VRAM check against
`batch_graph_bytes()`. None is runnable today.