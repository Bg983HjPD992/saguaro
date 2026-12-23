# REVIEW-RESULT-nc-tp-col-cut - review of `git diff 09c930cde0..HEAD` against PLAN-nc-tp-col-cut.md / REPORT-nc-tp-col-cut.md

MERGE-WITH-NITS

Base 09c930cde0 (saguaro/q1-rc2), 6 commits (five numbered steps + the report), 14 files, +724/-37. Reviewer ran,
in this worktree, CPU-only: the CPU build (scratch/build, `cmake --build` rc 0), `nemochonk_tp_kq_test` (216 checks,
0 failed; the aligned TP2 pair greedy-identical, worst logit drift 8.23 as reported), `nemochonk_place_test`
(169 checks, 0 failed), all 34 registered nemochonk ctests serially (34/34 pass), and the plan's HIP syntax check
(`python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
/data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`, rc 0: app 2/2, engines/qfn 264/264, ggml 56/56,
models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 - 646 compiles clean). The plan
names no CUDA build (its line is "CPU build, nemochonk ctests, HIP syntax check"), so none was run. No GPU was
touched; nothing outside the worktree was read or written.

## Findings

### Correctness

None found. The points I checked in detail:

- The generic `cut_cols` gather (models/nemochonk/model/nc_model.cpp:484-503) is byte-identical to the old switch
  for the five types it knew: for the element-wise types `qk = 1`, `bb = row_bytes(type, 1) = es`, `b0 * bb =
  col0 * es`, `rowb = ncols * es` - the old `qk == 1` branch's arithmetic exactly; Q8_0 / MXFP4 keep their old
  `bb`. New types take `bb = row_bytes(type, qk)` (the block's bytes from the shared table) - no literal per type,
  as the plan's item 2 requires. Both throws stay (nc_model.cpp:486-488 unsupported type, nc_model.cpp:492-495
  not block-aligned), and the alignment throw is now `moe::col_cut_ok` - the planner's own question.
- The planner's check (models/nemochonk/model/nc_place.hpp:617-635) asks `col_cut_ok(type, in, 0, in/w)` with
  `in % w == 0`. The real member range is `o_col0 = rank * (in/w)`, `o_cols = in/w` (models/nemochonk/
  nc_tp_comm.hpp:114-117), so `col0 % qk == 0` for every rank follows from `(in/w) % qk == 0` - checking rank 0's
  range is exact, not an approximation. Same for the FFN down (`f0 = rank * f_n`, nc_tp_comm.hpp:116-117). The
  check runs after the group / P2P validation and before any stage is built, skips the MTP block (runs whole,
  nc_model.cpp:692) and every `w <= 1` group, so a non-tp or single-card plan never sees it.
- The row side: `cut_rows` is guarded by `rows_cut_ok` after the `mat_supported` throw (nc_model.cpp:446-451), so
  the failure order for an unsupported type is unchanged; `head_split_on` (nc_model.cpp:2101-2107) adds
  `rows_cut_ok(head_type, head_in)` beside `mat_supported` and the env switch, and every call site passes the
  head's input width (nc_model.cpp:243 and :592, nc_spec.hpp:251, run_main.cpp:162 - no other callers). Booking
  (`head_on`, nc_place.hpp:167-178) and bind's split (nc_model.cpp:592) now read the same predicate, so they
  cannot disagree.
- Feature OFF is unchanged: `place_tp`'s new loop only runs on a tp plan; `price()` only adds the `tp_o_* / tp_d_*`
  fields (nc_place.hpp:95-98), which nothing but that loop reads; `tp_split` / `head_w` / `head_on` accounting is
  untouched; for every type the card build's `mat_supported` accepts (F32 / BF16 / Q8_0) at the published shapes
  (dim 3072 / 128, both multiples of 1 / 32), `rows_cut_ok` and `col_cut_ok` answer yes, so no path changes.
- The booking exactness (item 5) holds arithmetically: with `in % tp == 0` and `in/tp` a whole number of blocks,
  `row_bytes(type, in/tp) * out == row_bytes(type, in) * out / tp` (the block count divides), which test arm 4
  (models/nemochonk/tests/tp_kq_test.cpp:298-334) pins per tensor (`member * tp == whole`, `whole % tp == 0`,
  `tp_split % tp == 0`) rather than assuming.
- Nano's real shapes in the REPORT table check out against tools/nemochonk/geometry.py's NANO_PARAMS: GDP
  `attn_output` in = 24 v-heads x 64 = 1536 (TP2 member 768 = 3x256 yes; TP4 member 384 = 1.5x256 refused by
  name), DSA 16 x 256 = 4096 and dense down 12288 whole at both, row-cut width dim = 3072 = 12x256.

### Nits (no action needed to merge)

- N1. `moe::col_cut_ok` (models/nemochonk/moe/moe_types.hpp:117-121) does not check that the row width `in`
  itself is a whole number of blocks; `cut_cols`'s `src_row = row_bytes(type, in)` truncates for a malformed
  `in` (say 300 with Q6_K). Unreachable from the planner's path (`in % w == 0` and `(in/w) % qk == 0` imply
  `in % qk == 0`) and GGUF quantized tensors always carry whole blocks, and the row side does check it
  (`rows_cut_ok`, moe_types.hpp:125-128) - but a defensive `in % qk == 0` in `col_cut_ok` would make the one
  question whole. Pre-existing shape in the old switch, so not a regression.
- N2. The `ends` lambda in `price()` (models/nemochonk/model/nc_place.hpp:231-234) duplicates `tp_split_tensor`'s
  `suffix` lambda (nc_place.hpp:148-151); one shared helper would do.
- N3. The `cut_ok` lambda is rebuilt per block inside the loop (models/nemochonk/model/nc_place.hpp:620-622);
  hoisting it above the block loop is cosmetic.
- N4 (note, pre-existing, out of this plan's scope): the planner's new check covers type/alignment only. Head
  divisibility (`g.h % tp`, `g.ff % tp`, models/nemochonk/model/nc_tp_comm.hpp:93-99) can still pass the new
  check and fail at bind's `nc_tp_plan` - which refuses cleanly with a named line (nc_model.cpp:685-688), the
  plan's own refusal shape. No published shape hits it; noted so the manager knows the boundary of the new
  guarantee.
- N5 (disclosure, matches the REPORT's open questions): `choose_plan` still hardcodes `allow_tp = false`
  (nc_place.hpp:784, unchanged); the refusal path serves `--layout tp/tp-stages` and exec plans, which is what
  the plan's item 3 names ("allow_tp off").

### Brief's other checks

- Behaviour with the feature OFF: unchanged (above); the two new derived fixtures are written, not
  manifest-pinned, and `nemochonk_fixtures` still sha256-checks every manifest fixture (passes).
- Locks / threads / stdout: the diff adds no lock, thread or stdout write; the refusal is a returned string
  surfaced through bind's Status, no new logging channel.
- Generated files: `serve/qfn_engine.py` untouched (not in the diff); `kernels/` untouched, per the plan.
- Tests really exercise the change: step 1's arm pinned the fault as it was (the step-1 test asserted the planner
  picks the pair and bind refuses "no host gather ... ggml type 14" - the base code's own throw, verified against
  the diff); the final arms pin the fix from both sides (refusal by name for the uncuttable stock tiny / TP4-Nano,
  greedy-identical pair runs for the aligned tiny across Q4_K / Q5_K / Q6_K / IQ4_XS, bit-identical Q6_K split
  head, exact booking). No test went from "answered" to "refused/fails"; no assertion weakened - arm 1's rewrite
  replaces the fault pin with the fixed-behaviour pin the plan's item 3 asks for, and arms 2-4 are positive
  assertions.
- No paths outside the repo in code (the REPORT's HIP command names the manager's own toolchain paths, as given);
  no secrets; `tools/nemochonk` changes stay inside the fixture family's existing patterns (random super-blocks
  with finite f16 scales, `moe_cpu_lane_test`'s precedent).

## Plan conformance

| # | PLAN item | Status |
|---|---|---|
| 1 | Card-free test showing the fault (gpu::fake, tiny Q6_K attn_output / ffn_down, TP2 plan) | done (3983941356): `nemochonk_tp_kq_test` arm 1 + `tiny-mx-kq.blk.gguf` / `tiny-tp-kq.blk.gguf` fixtures; re-run here, 216 checks 0 failed |
| 2 | cut_cols gathers whole blocks for every type the dense path reads, from the shared type table, no new literal per type | done (d3e88becc8): `moe::block_width` + `moe::row_bytes` (moe_types.hpp:62-83, nc_model.cpp:484-503); both throws stay |
| 3 | Planner must not choose a pair it cannot cut: one "can this tensor be cut for tp=N" function used by nc_place (one line naming the tensor) and cut_cols (throw stays); Nano's real shapes written in the REPORT | done (c47e389510): `moe::col_cut_ok` asked by `place_tp`'s refusal (nc_place.hpp:617-635) and by `cut_cols`'s last guard (nc_model.cpp:492); shapes table in the REPORT, verified against NANO_PARAMS |
| 4 | cut_rows the same question; Q4_K / Q5_K / Q6_K / IQ4_XS checked and tested there; same for the split head (output.weight rows) | done (9acb0d3b26): `rows_cut_ok` guards `cut_rows` (nc_model.cpp:446-451) and `head_split_on` (nc_model.cpp:2101-2107); the aligned fixture's Q4_K attn_q / Q5_K ffn_up / IQ4_XS attn_gate row cuts run in arm 2, the Q6_K head's layer-split rows run bit-identical in arm 3 |
| 5 | The booking (tp_split_tensor / head_on) counts the cut bytes exactly as cut_* uploads them, for these types | done (7fd912bbcc): arm 4 pins `member * tp == whole` per column-cut tensor, `whole % tp == 0` per split tensor, `tp_split % tp == 0` per block, and the Q6_K head's `head_w % head_rows == 0` |
| + | Greedy output of a pair = the single card's on the tiny model, for one K-quant type at least | done (arm 2, all four types): greedy-identical incl. drafted tokens, re-run here (drift 8.23 reported, not pinned - random super-block fixtures) |
| + | CPU build, nemochonk ctests, HIP syntax check, REPORT-nc-tp-col-cut.md | done, re-verified here: CPU build rc 0; 34/34 nemochonk ctests pass; HIP syntax check clean (rc 0, 646 compiles); the REPORT exists and its numbers match my runs |

No required item is missing or deferred. The plan names no CUDA build and no GPU test; the GPU-side items are the
REPORT's "left to the manager" list, which is the plan's own scoping (kernels/ belong to saguaro/q1-nc-dense-k-types),
not a deferral of a plan item.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not in this worktree; the diff touches no SPEC rule).

## GPU tests left to the manager (never run here, per the run's constraint)

- The nemochonk suite on a card build (CUDA or HIP on): until saguaro/q1-nc-dense-k-types lands, `mat_supported`
  accepts only F32 / BF16 / Q8_0 there, so a K-quant pair fails at bind with "has no dense matmul on this backend"
  (nc_ops_gpu.cu's `mm_type`) - a clear failure; `head_split_on` says no to a K-quant head, so the head stays whole
  on the last card.
- `nemochonk_mm_gemv_parity_device_test` (label `nemochonk-device`; a CPU-only build never registers it).
- The real UD-Q2_K_XL / UD-Q3_K_XL pair loads: TP2 expected to cut whole and run; TP4 expected to refuse with one
  line naming `blk.N.attn_output.weight` (GDP's 384-column member is not a whole 256-block), per the REPORT's
  table.