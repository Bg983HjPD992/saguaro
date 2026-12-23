# REPORT-nc-tp-col-cut - NemoChonk card pairs (tensor parallel) with K-quant dense weights

Base: `saguaro/q1-nc-tp-col-cut` off `saguaro/q1-rc2` at 09c930cde0. Plan: `PLAN-nc-tp-col-cut.md` (5 items, all done,
one commit each: 3983941356, d3e88becc8, c47e389510, 9acb0d3b26, 7fd912bbcc). Read for the plan:
`models/nemochonk/model/nc_model.cpp` (cut_rows / cut_cols / mat / head_split_on), `models/nemochonk/model/nc_place.hpp`
(price / tp_split_tensor / head_on / place_tp / choose_plan), `models/nemochonk/moe/moe_types.hpp` (the shared type
table), `models/nemochonk/model/nc_ops_cpu.cpp` + `nc_ops_gpu.cu` (mat_supported per backend),
`models/nemochonk/tests/model_place_fake_test.cpp` (the tp-stages pattern), `tools/nemochonk/` (the fixture family).

The fault: `cut_cols` cut `attn_output.weight` (GDP and DSA blocks) and `ffn_down.weight` by column for a pair member
and knew only F32 / F16 / BF16 / Q8_0 / MXFP4 - any other type threw at bind - while the planner picked pairs without
looking at the types. unsloth's UD-Q2_K_XL / UD-Q3_K_XL (Q5_K / Q6_K dense weights, on the setup's menu) would refuse
to load on any PC where the planner picks a pair.

## What changed

1. **The fault, pinned card-free** (3983941356). `tools/nemochonk/geometry.py` gains `TINY_TP_PARAMS` / `tiny_tp()` -
   a TP-aligned tiny (dim 256, hidden 512, n_heads 8, gdp 8/8) whose cut widths are whole 256-blocks at tp=2.
   `tools/nemochonk/gguf.py` gains `KQ_SCALE_AT` and `kq_blocks()`: K-quant fixtures are random super-blocks with
   small finite f16 scales at the type's scale offsets (the house precedent is `moe_cpu_lane_test`'s `kq_weights` -
   not real quantizations; the greedy-identity contract is what gets pinned, drift is reported).
   `tools/nemochonk/tiny.py`'s `write(..., kq=...)` quantizes the named types' tensors whose row width is a whole
   256-block (experts stay out). `tools/nemochonk/goldens.py`'s `check()` writes two derived fixtures (like
   `tiny-mx-mixed`, not manifest-pinned): `tiny-mx-kq.blk.gguf` (Q6_K on the 5 column-cut tensors whose rows are
   whole) and `tiny-tp-kq.blk.gguf` (26 K-quant tensors: attn_q Q4_K, ffn_up Q5_K, attn_output / ffn_down /
   output.weight Q6_K, attn_gate IQ4_XS). New `models/nemochonk/tests/tp_kq_test.cpp` + CMake target
   `nemochonk_tp_kq_test` (gpu::fake, CPU build only, `nemochonk_fixtures` required): the stock tiny's Q6_K pack -
   the planner refuses the pair (one line naming the tensor), bind refuses with the planner's line, the pack still
   runs on one card.
2. **cut_cols gathers whole blocks for every type** (d3e88becc8). `moe::block_width(type)` joins the shared type
   table (`moe_types.hpp`: 1 for the element-wise types, 32 for Q8_0 / MXFP4, 256 for the K-quants and IQ); the
   per-type switch in `cut_cols` is replaced by one gather over `qk = block_width`, `bb = row_bytes(type, qk)`,
   `src_row = row_bytes(type, in)` - no new literal per type. Both throws stay.
3. **The planner does not choose a pair it cannot cut** (c47e389510). `moe::col_cut_ok(type, in, col0, ncols)` and
   `moe::rows_cut_ok(type, in)` are the one question ("can this tensor be cut for tp=N", range-based so both the
   planner's member range and the cut's own range ask it). `NcBlockCost` records `tp_o_type / tp_o_in / tp_d_type /
   tp_d_in` (price() reads the block's attn_output / ffn_down types); `place_tp` refuses the pair with one line
   naming the tensor (the MTP block, which runs whole, is skipped); `cut_cols` asks `col_cut_ok` as its last guard -
   the throw stays. `place_test.cpp` gains a pure arm on Nano's real shapes: Q6_K cuts whole over TP2, TP4 refuses
   `blk.0.attn_output.weight` by name.
4. **cut_rows and the split head ask the same question** (9acb0d3b26). `cut_rows` is guarded by `rows_cut_ok`
   (the rows go whole for every type the dense path reads at the published shapes; the throw names tensor, type,
   width). `head_split_on(type, in)` adds `rows_cut_ok` beside `mat_supported` and the env switch, so the booking
   (`head_on` from `costs_.head_split`) and the bind's split agree for every type: a K-quant head's rows gather
   whole by `row_bytes` on the CPU build, and a malformed head (rows not whole blocks) stays whole instead of
   splitting on a truncated stride. Callers pass the head's input width: `nc_model.cpp` (bind, the split build),
   `nc_model.hpp`, `nc_spec.hpp` (describe), `run_main.cpp`. Test arm 3: the aligned pack's Q6_K `output.weight`
   under the layer split - `head_split` on, both cards hold weights + scratch, the run is bit-identical to the
   single card's (the layer split moves bytes; the head's parts compute their vocab rows row-exactly).
5. **The booking counts the cut bytes exactly as cut_* uploads them** (7fd912bbcc; the comment in `nc_place.hpp`
   went in with step 3). Test arm 4 (pure): every block's `tp_split` divides by tp (stage_need's member share -
   its ceil - is exact); each column-cut tensor's member gather - cut_cols's own formula, `row_bytes(type, in/tp)
   * out` - times tp equals the tensor's whole bytes, with `col_cut_ok` saying yes for the member's range; the Q6_K
   head's `head_w` is `row_bytes * rows`, so `head_on`'s per-stage part is exact too.

## Shapes and alignment (plan item 3)

The cut widths that must be whole 256-blocks (K-quants / IQ; Q8_0 / MXFP4 need 32, the element-wise types 1):

| model | tensor | in | TP2 member | TP4 member | verdict |
|---|---|---|---|---|---|
| Nano | GDP `attn_output.weight` | 24 v-heads x 64 = 1536 | 768 = 3x256 | 384 = 1.5x256 | TP2 yes, **TP4 refused by name** |
| Nano | DSA `attn_output.weight` | 16 x 256 = 4096 | 2048 | 1024 | yes |
| Nano | dense `ffn_down.weight` | 12288 | 6144 | 3072 | yes |
| Nano | row-cut (`attn_q`, `ffn_up`, `attn_gate`, `output.weight`) | dim = 3072 = 12x256 | rows cut, width whole | - | yes at any tp |
| stock tiny | GDP `attn_output.weight` | 2 x 64 = 128 | 64 | - | **never whole** (fixture keeps it BF16) |
| stock tiny | DSA `attn_output.weight` / `ffn_down.weight` | 256 | 128 | - | **refused** (arm 1) |
| aligned tiny | `attn_output.weight` / `ffn_down.weight` | 512 | 256 | - | yes (arm 2) |

So: Nano loads UD-Q2_K_XL / UD-Q3_K_XL on a TP2 pair; a TP4 plan is refused with one line naming
`blk.N.attn_output.weight` (GDP's 384-column member is not a whole block) instead of refusing at load - never a
load that refuses because of our own plan. The stock tiny's TP2 member ranges (64 / 128 / 128) are never whole, so
its K-quant pack always stays single-card (arm 1 pins the refusal and that the pack still runs on one card).

## Tests and results

- `nemochonk_tp_kq_test`: **216 checks, 0 failed** (4 arms; the aligned TP2 pair is greedy-identical to the single
  card's - drafted tokens included; worst logit drift 8.23, reported not pinned - the fixture weights are random
  super-blocks, not a real quantization).
- `nemochonk_place_test`: **169 checks, 0 failed** (incl. the new Nano-shape refusal arm).
- CPU build (`scratch/build`, Ninja, `MAYA_BUILD_TESTS=ON`, CUDA/HIP off): all 32 nemochonk test executables +
  `nemochonk_describe` built rc 0; the one warning in the log is the pre-existing `s_remaining` may-be-uninitialized
  at `kernels/dsa.cu:158` (which `nemochonk_dsa_device_test` compiles as C++) - a file this plan does not touch.
- All 34 registered nemochonk ctests run one at a time, **all pass**: fixtures, loader_py, ref_test, loader_test,
  vision_test, gdp_test, gdp_fused_test, dense_test, gdp_chunk_test, gdp_chunk_gate_test, gdp_chunk_fixture_test,
  gdp_fixture_test, dense_fixture_test, dsa_test, mqa_test, mm_il_table_test, nc_tp_comm_test, nc_ep_test,
  moe_cpu_lane_test, moe_fake_test, moe_ggml_test, moe_parity_test, mtp_chain_test, mtp_parity_test, model_test,
  model_place_fake_test, model_state_fake_test, model_mtp_split_test, gdp_replay_test, gdp_replay_tp_test,
  place_test, tp_kq_test, dsa_device_test, mqa_device_test.
- HIP syntax check: **clean** - `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax
  --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` rc 0: app 2/2, engines/qfn 264/264,
  ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2.
- No GPU was used for this run (CPU-only, per the plan's constraints).

## Files

- `models/nemochonk/moe/moe_types.hpp` - `block_width`, `col_cut_ok`, `rows_cut_ok` (the one question).
- `models/nemochonk/model/nc_model.cpp` / `.hpp` - generic `cut_cols`, guarded `cut_rows`, `head_split_on(type, in)`.
- `models/nemochonk/model/nc_place.hpp` - `NcBlockCost` tp_o/tp_d type+in, `place_tp` refusal, `tp_split` comment.
- `models/nemochonk/model/nc_spec.hpp`, `run_main.cpp` - `head_split_on` call sites.
- `models/nemochonk/tests/tp_kq_test.cpp` (new, 4 arms), `place_test.cpp` (Nano refusal arm), `CMakeLists.txt`
  (target).
- `tools/nemochonk/geometry.py`, `gguf.py`, `tiny.py`, `goldens.py` - the aligned tiny and the two K-quant fixtures.

## GPU side (left to the manager)

- `kernels/` untouched, per the plan. On a card build `ops::mat_supported` accepts only F32 / BF16 / Q8_0
  (`nc_ops_gpu.cu`'s `mm_type`); the K-quants' GPU matmul is `saguaro/q1-nc-dense-k-types` (running).
- Until that branch lands, a card build's K-quant pair passes the planner (`col_cut_ok` is the type table's answer,
  not the backend's) and fails at bind in `mat()` / `cut_rows` / `cut_cols` with "has no dense matmul on this
  backend" - a clear failure, not a silent one. `head_split_on` still says no to a K-quant head there
  (`mat_supported` false), so the head stays whole on the last card.
- The CPU build's `mat_supported` is `mm_type(...) || moe::type_supported(...)`, so the fake-backend tests run all
  four K-quant types (the plan's "if mat_supported() says no on the fake backend for a type, test with a type it
  accepts and say so" does not bite: the fake accepts them all).
- Left to the manager after `saguaro/q1-nc-dense-k-types` lands: the nemochonk suite on a card build,
  `nemochonk_mm_gemv_parity_device_test` (label `nemochonk-device`, a CPU-only build never registers it), and the
  real UD-Q2_K_XL / UD-Q3_K_XL pair loads (TP2; TP4 refuses by name per the table above).

## Open questions

- TP4 on Nano is refused only by GDP `attn_output` (384 = 1.5x256). If TP4-Nano is ever wanted: pad the GDP v
  width, or leave GDP's o_proj whole on the members (a mixed cut) - both out of scope here.
- `choose_plan` still hardcodes `allow_tp = false` (unchanged): TP rows arrive only via `--layout tp/tp-stages` or
  an exec plan. The refusal path is what serves those.
- The fixture K-quant weights are random super-blocks with f16 scales (house precedent), so "greedy-identical" is
  the contract and the drift number (8.23 worst, aligned TP2) is a smoke figure, not a quality claim.
- The stock tiny's GDP `attn_output` (in 128) and its row-cut tensors (in 128) stay BF16 in `tiny-mx-kq.blk.gguf`
  (the 256-row filter) - the stock tiny never exercises a K-quant cut on a pair, by design: its TP2 ranges cannot
  cut.