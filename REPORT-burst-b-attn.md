# REPORT-burst-b-attn

Task: `PLAN-burst-b-attn.md` - burst editing step B, INVESTIGATE + DESIGN only: does QFN/Qwen4 decode
attention (the verify window) read K/V once for all rows or once per row (CUDA sm_75/sm_61 + HIP);
measure off-card by reading code the bytes of K/V read per window at 100K context for T=8/16/32/64;
then write `docs/design/burst-b.md` - the wide-window plan (MMVQ column groups of 8, T-sized
GDN/commit storage, split-K slots, graphs per (T, layout), DraftPolicy to 64, AIMD bet), a multi-query
exact attention kernel if the reads are per row, VRAM per T on a 16 GB card, file:line for every
change, effort per piece. Commit the doc only. Base: `saguaro/dev` (`ec20e9978`) with
`saguaro/q1-burst-a` (`96d3d11ec`) merged first - both are ancestors of HEAD. No GPU runs.

## What changed

Two named-path commits on top of the merged base, no attribution lines, the doc alone in each:

1. **`da6425d52` - `docs/design/burst-b.md`, the investigation and the design** (seven sections,
   ~425 lines). The finding, the byte measurement, the wide-window design, the VRAM table, the
   change list with file:line and effort, and the card work the manager runs when step B is
   implemented.
2. **`b39dd6d03` - a geometry correction to the same doc** (49 insertions, 40 deletions). The first
   commit quoted the `ModelGeometry` struct defaults (`geometry.hpp:25-59`) as the model shape, but
   those defaults are Flash-Next's (`n_embd 2560`, 48 layers, `n_head 24`, `n_expert 512`). The
   shipped Qwen4-35B-A3B is `qwen4_35b_a3b()` (`geometry.hpp:86-106`) + the kernels' compile-time
   `geo::Shape<true>` (`kernel_geo.hpp:14-41`): `n_embd 2048`, 40 layers → **10 QSA / 30 GDN**
   (interval 4), `n_head 16` → **G = 8**, `n_expert 256` with **8** used, `ssm_value_dim 4096`,
   `ssm_conv_channels 8192`, `n_ff 512`. The per-row bytes are unaffected - `kNKV 2` / `kHD 256`
   (`compiled_geo.hpp:35-40`) and the selection width 2051 (`idx_top_k 2048` / `idx_block 4`,
   `geometry.hpp:46-47` defaults, which Qwen4 does not override) are shape-shared - so 4.006 MiB
   per row per QSA layer stands, but the whole-window column is ×10: **320.5 MiB / 640.9 MiB /
   1.25 GiB / 2.50 GiB** at T=8/16/32/64 (T=64 exact 2,688,286,720 B), and §4's arena recomputes to
   ≈2.95 MiB/token (≈24/47/94/189 MiB), KV cache ≈1.9 GiB at 100K fp16 + ≈122 MiB fp32 pooled keys.
   **Self-disclosure:** the error was found by this run after the first commit, in the final
   verification pass; the fix commit's message names the superseded figures (da6425d52's message
   keeps its pre-fix numbers - no history rewrite).

The plan says "never commit REPORT/PLAN files"; the run brief says commit this report. The house way
(burst-a's report and its REVIEW-RESULT-burst-a both record it) is to force-add past the ambient
exclude (`/data/llm/maya/.git/info/exclude:673` names this file; `:672` names the plan).

## The finding

**Once per row.** `qsa_decode_attn_batch`'s chunk pass launches `grid = (n_chunks, n_head_kv, n_q)`
with `blockIdx.z` the query row (`engines/qfn/src/kernels/cuda/qsa_decode_attn.cu:1034`); the body
offsets every per-row argument by it - query, selection, step record, partials (`:163-168`) - and
each row reads the K of **its own** selected cells for scoring (`load8`, `:247`/`:265`) and V for the
value fold (`:299-312`, `:758-767`). The rows' selections are genuinely independent per-row indexer
top-k's (`idx_select`, `verify.cpp:1882-1886`), overlapping but never deduped; there is no
cross-`blockIdx.z` reuse. The CUDA pre-sm_75 body, the Turing INT8 `q8_v3` kernel (`:374`), the
gfx906 swizzle/reduce12 variants and the HIP paths are rearrangements of the same per-row body, so
the finding holds across sm_75/sm_61 and HIP. The **indexer** is a separate, partly-shared cost:
`qsa_block_scores` is a tiled GEMM that reuses pooled-key reads across the queries it tiles
(`qsa_select.cu:734-779`) and reads the pooled keys (`idx_pooled`, fp32, `layer.hpp:269`), not the
K/V cache.

Measured from the code at 100K context: QSA's selection width saturates at **2051 cells**
(`qsa_selection_width`, `qsa.hpp:133-136`), fp16 K/V is **2048 B/cell** (2 KV heads × (256 K +
256 V) × 2 B), so **4.006 MiB per row per QSA layer** and the window reads `10 × T × 4,200,448 B`:
320.5 / 640.9 MiB / 1.25 / 2.50 GiB at T=8/16/32/64. **Linear in T, flat in context** (any context
≥ 2051), ~48× under a dense counterfactual. Quantized KV shrinks bytes/cell proportionally
(int8 ≈0.53×, q4_0 ≈0.28×, k8v4 816 B/cell ≈0.40×, `generate.cpp:1062`); the linear-in-T shape is
unchanged.

## The design (doc sections, all file:line cited)

- **§3.1 MMVQ column groups of 8** - the multi-column kernels cover ncols 2..8 only
  (`native_mmvq.cu:823`, contract `native_mmvq.hpp:15-19`) and the exact multi-column layout is
  per-column bitwise equal to single-column calls (`native_mmvq.hpp:29-34`, default on); activations
  and outputs are column-contiguous and `xq_` is already T-column (`verify.cpp:1030-1031`), so the
  fix is a chunking loop around each call - bitwise the n single-column calls, greedy output
  unchanged for any T.
- **§3.2 T-sized GDN/commit storage** - buffers are already `MT = max_t_` strided (`verify.cpp:873`,
  `:1278`, `:1642-1645`); the ≤8-row pieces are `gdn_ab_body`'s `MAX_T = kVerifyMaxT`
  (`verify_kernels.cu:93-142`) and the CPU expert's `MAXT = 8` (`expert.hpp:137-160`), both fixed by
  row-chunking or a raised template.
- **§3.3 split-K slots** - `kPartK = 8` is explicitly tied to the window cap (`splitk.hpp:41-43`);
  split-K is opt-in and off by default, so chunking wide windows through it is the cheaper option.
- **§3.4 graphs per (T, layout)** - `exec_[2][9]` today (`verify.hpp:678-679`), `capture(T)`
  (`verify.cpp:2748`); the VRAM machinery exists (`batch_graph_bytes()` `verify.hpp:252-254`,
  `instantiate_evicting` `:518-521`); lazy capture-on-first-use should stay the default.
- **§3.5 DraftPolicy to 64** - `kMaxT = 8` (`draft_policy.hpp:25`), tables `[kMaxT+1]`
  (`:100-110`), three engine caps (`generate.cpp:4021`, `:4029`, `verify.cpp:837`); the suffix
  drafter already proposes up to `max_match = 64` (`generate.cpp:14578`), so only the policy's and
  the verifier's acceptance changes.
- **§3.6 the AIMD bet** - a new component (`BurstWindowBet` or fields on `DraftPolicy`): additive
  increase on profitable rounds, multiplicative decrease + cooldown on misses, gated by burst-a's
  `burst_active()` (`draft_policy.hpp:91`), hooked at `observe`/`observe_chain`
  (`draft_policy.cpp:154-176`, `:261-281`) or the `policy.choose` call sites (`generate.cpp:25095`,
  `:25566`); needs its own switch classified in `tools/test_repeatable_switches.py`. Changes only
  speed, never output.
- **§3.7 the multi-query exact attention kernel** (the read fix, the one L piece) - union build over
  the T ascending selection lists, then a chunk kernel where each block reads each union cell's K/V
  **once** and scores/folds every row that selected it; exact by construction (same `load8`-dot
  expressions in the same order, same ascending per-row value fold, unchanged merge `:774-877`), so
  the contract is bitwise parity against `qsa_decode_attn_batch` on the same inputs. The query tile
  is 8 KB on Qwen4 (G=8 × HD=256 floats), fitting several rows' queries in T4's 64 KB/SM shared.
  A shared-selection variant is **rejected** - it changes what rows attend to; the plan asks for
  exact.
- **§4 VRAM per T on a 16 GB card** - arena ≈2.95 MiB/token (dominant term: GDN `qkv_L_`+`h_L_`
  2 × 30 × 8192 × 4 = 1.875 MiB), ≈24/47/94/189 MiB at T=8/16/32/64; against a ≈1.9 GiB fp16 KV
  cache at 100K + ≈122 MiB pooled keys, the arena fits - the graphs and the per-row reads are the
  real constraints.
- **§5 the invariant** - every piece preserves the greedy output; only bitwise parity harnesses and
  the existing greedy-identity A/B are needed, no model re-validation.
- **§6 change list** - eight pieces with primary file:line sites and effort (S/M/L), sequencing
  1 → (2,3,4,5,6 any order) → 7 → 8; the wide window is usable after 1-6 and *fast* at T=64 only
  after 8.

## Tests run

**None - the plan names no test module, and the task is doc-only** (no code, no build, nothing to
regress). What was done instead, all off-card:

- Every design claim is cited to a `file:line` in this tree and was read there directly.
- The byte arithmetic was verified with inline `python3 -c` computations: per-row 4,200,448 B;
  per-layer and whole-window figures for T=8/16/32/64; the arena's per-token sum (3,093,420 B ≈
  2.95 MiB); KV cache 1.907 GiB; pooled keys 122.1 MiB; arena delta 165.2 MiB. All match the doc.
- The geometry constants were re-verified from source before the fix commit: `qwen4_35b_a3b()`
  (`geometry.hpp:86-106`), `Shape<true>` (`kernel_geo.hpp:14-41`), `kHC 4 / kNKV 2 / kHD 256 /
  kRot 64 / kS 128 / kHK 16 / kVocab 248320` (`compiled_geo.hpp:35-42`), and the `idx_top_k 2048` /
  `idx_block 4` defaults Qwen4 does not override (`geometry.hpp:46-47`).
- No GPU anything: no CUDA/HIP test binary, no engine, no `nvidia-smi`. The only outside paths
  touched are the system toolchain the shell uses (git, grep, python3); the brief's venv-python
  exception was not needed (no suites run).

## GPU tests left to the manager (doc §7; none runnable until step B is implemented)

1. **Bitwise parity** of the multi-query attention kernel against `qsa_decode_attn_batch` on the
   same inputs - all four KV modes (fp16/int8/q4_0/k8v4), default and pre-sm_75 bodies - following
   the existing parity-harness pattern (`verify_parity.cpp`, `qsa_merge_daily_parity.cpp`,
   `spec_verify_parity.cpp`).
2. **Greedy identity** wide-window vs today's 8-row on a fixed prompt set - output must be
   byte-identical (§5's invariant).
3. **Speed A/B** of the AIMD bet on vs off over a copy-burst corpus and an ordinary-text corpus
   (`SAGUARO_SPEC_TRACE`-style per-round timing), plus the union-savings measurement (§2's issued
   reads vs `|union|`).
4. **VRAM** of the T=64 arena + graphs on a 16 GB card at the production context, checked against
   the runtime `batch_graph_bytes()` measurement - and the doc's computed arena figures confirmed
   at `init`.

## Open questions

1. **The survey was not readable.** The plan says "copy it in" for
   `/data/llm/logs/opencode-dev/plans/later/burst-edit/SURVEY-QFN.md` section 6 item 2, but that
   path is outside the worktree (refused by the run rules) and the file is **not in this repo's
   history either** - verified with `git log --all -S "SURVEY-QFN"` and `--diff-filter=A`; burst-a
   and burst-replay recorded the same absence. The design is written from the plan's own enumeration
   of the pieces plus the code; if the survey pinned more, the doc's citations are the check.
2. **The economics hinge on `|union|`**, the actual overlap of consecutive rows' selections -
   unmeasured (needs a card or a trace). The doc bounds it only as ≪ T × 2051 for copy bursts; the
   multi-query kernel's payoff scales with it.
3. **The VRAM figures are computed from the carve list, not measured.** They should be confirmed
   against `init`'s actual arena size and `batch_graph_bytes()` when the work lands.
4. **Effort figures are rough** - one familiar engineer's S/M/L, not a schedule.
5. **The batch/slot path is untouched by burst editing** (burst-a left the same open): the doc's
   §3.4 covers batch graphs keyed by row layout, but whether batched deployments get burst windows
   is a later step's question.
6. **`kShape` past 8** (`draft_policy.cpp:13`): the cost table's prior needs entries for wide
   windows or must fall back to `cost_ms`'s existing scaling from measured widths - an
   implementation-time decision the doc flags but does not make.
7. **The geometry error disclosure** stands as written above: the first doc commit quoted
   Flash-Next's defaults; the correction is `b39dd6d03`, and `da6425d52`'s message keeps its
   pre-fix numbers rather than rewriting history.