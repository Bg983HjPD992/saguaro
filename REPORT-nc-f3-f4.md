# REPORT-nc-f3-f4 - NemoChonk Flash steps F3 + F4: the GDP and DSA layers read their shape from the config

Plan: `PLAN-nc-f3-f4.md` (ref/PLAN-nemochonk-flash.md rows F3, F4 = the 4F table's N0.3 / N0.4 / N0.5 / N0.6
rows). Base: `saguaro/q1-nc-f2` at `77b1eb521`. Branch `saguaro/q1-nc-f3-f4`, three code commits, unpushed.

## What the plan asked for, and what was already true

F3: "the GDP layer reads its shape from the config instead of Nano's constants - conv channels = q+k+v widths
(28,160 at Flash), 40 heads, the decay clamp at `ssm.decay_min` (= -20 at Flash; Nano's value unchanged)".
F4: "DSA from the config - indexer 8 x 128 + scale 1/sqrt(1024), MQA with 32 query heads".

The survey first, because it set the size of the job. Most of the arithmetic was already parameterised:

- `kernels/gdp.hpp`'s `GdpShapes` already carried d / h / v / r / conv and `gdp_channels()` already computed
  `h*d + r*h*(d + v)`; `gdp_body.inc`'s per-column body takes d and r as arguments; `gdp_decay_prep` already
  took `lo` / `has_floor`. `tools/nemochonk/ref.py`'s `gdp()` already reads `gdp_h / gdp_d / gdp_v / gdp_r /
  gdp_conv` and clips at `gdp.decay.lower_bound` when it is present and negative.
- `kernels/dsa.cpp` / `dsa.cu`'s score and pick entries already take heads and dim as arguments; `ref.py`'s
  `dsa()` already reads `ih / idim / top` from the file and scales the head weights by `1/sqrt(idim*ih)` and
  the attention by `1/sqrt(hd)`.
- F2's loader already reads every one of these keys off the file (`ssm.group_count`, `ssm.state_size`,
  `ssm.inner_size`, `ssm.time_step_rank`, `ssm.conv_kernel`, `ssm.decay_min`,
  `attention.indexer.head_count / .key_length / .top_k`, `attention.layer_norm_epsilon`,
  `attention.head_count / .key_length`), and F2's `flash_describe()` already pins the real Flash geometry's
  28,160 channels, 8 x 128 indexer and 32 query heads in the sizing.

What was **not** true, and is what F3 / F4 delivered:

1. **No bridge.** Nothing turned a loaded file's hparams into the kernel libraries' shapes. The three
   libraries' `Config` / `GdpShapes` types existed, and the only things that filled them were test literals
   (`GdpShapes sh{128, 2, 64, 3, 4}`, `const Config c = kNano`, `const Config c = kMqaNano`). A caller had to
   know which model it was holding.
2. **The scales were literals.** `mqa::Config::scale` was spelled `0.0625f` and `dsa::Config` had no scale at
   all - the head weights' `1 / sqrt(heads * dim)` lived only in `ref.py` and in the callers' heads. At Flash
   the indexer's scale is `1/sqrt(1024)`, not Nano's `1/sqrt(512)`, and nothing in C++ could tell the two apart.
3. **The named constants were Nano-only.** `dsa::kNano{4, 128, 2048}`, `mqa::kMqaNano{16, 256, ...}`,
   `kAttnDimNano = 256`, `kAttnLayersNano = 9`. There was no Flash pair to compare against, so no test could
   say "this is Flash's number".

## What changed

### `models/nemochonk/loader/layer_shapes.hpp` (new, 54 lines)

The one place a loaded file's hparams become the kernel libraries' shapes. Four inline functions over the
loader's `Geometry`:

| function | reads | gives |
|---|---|---|
| `gdp_shapes(g)` | `ssm.state_size`, `ssm.group_count`, `ssm.inner_size / ssm.time_step_rank`, `ssm.conv_kernel`, `num_householder` | `GdpShapes` |
| `decay_floor(g)` | `ssm.decay_min` | `(lo, has_floor)` for `gdp_decay_prep` |
| `dsa_config(g)` | `attention.indexer.head_count / .key_length / .top_k`, `attention.layer_norm_epsilon` | `dsa::Config` |
| `mqa_config(g)` | `attention.head_count`, `attention.key_length`, `attention.indexer.top_k` | `mqa::Config` |

Header-only and **link-free**: it reads fields and builds value types, so a translation unit that includes it
needs no kernel library linked in. No kernel interface, entry point or signature moved - the plan's "keep to
the N0 kernel interfaces" holds exactly, and `nc-n0-fixes`' kernel internals are untouched.

### `models/nemochonk/kernels/gdp.hpp`

`kGdpNano{128, 24, 64, 3, 4}` and `kGdpFlash{128, 40, 64, 3, 4}` beside the struct, with the doc saying where
each field comes from and that `gdp_channels()` over them is the conv's q + k + v width. `gdp_decay_prep`'s
doc now names `ssm.decay_min` as the source of `lo` / `has_floor`. No function changed.

### `models/nemochonk/kernels/dsa.hpp`

`Config::scale()` - `1 / sqrt(heads * dim)`, computed, `NEMOCHONK_HD` so the device path can use it too.
`kFlash{8, 128, 2048, 1e-6f}` beside `kNano`. `kAttnDimFlash = 256` and `kAttnLayersFlash = 13` (the 12
trunk DSA blocks + the MTP) beside the Nano pair. `Config` stays an aggregate; `kNano`'s value is unchanged.

### `models/nemochonk/kernels/mqa.hpp`

`mqa_scale(dim) = 1 / sqrt(dim)` and `kMqaFlash{32, 256, 0.0625f, 2048}` beside `kMqaNano`. The `scale`
field's comment now points at `mqa_scale`. No function changed.

### Tests (all additive - no existing assertion weakened or removed)

- **`tests/gdp_test.cpp` + `test_flash_shape()` (11 checks).** The same f64 references the tiny half uses, at
  Flash's shape: the conv over the real 28,160 channels (2 rows x 3 tokens, worst rel 8.42e-08, the state
  slide exact), the decay at 40 heads with the -20 floor (34 of 120 values clipped - the check would prove
  nothing if none were) and with no floor (Nano's path clips nothing, not even at 0), and the recurrence at
  40 heads over 3 tokens (core 5.94e-07, state 2.07e-07 against 1e-5). Nano's 16,896 channels pinned in the
  same function so the two cannot be confused.
- **`tests/dsa_index_test.cpp` + `synth_flash()` (14 checks).** 8 x 128 at scale 1/sqrt(1024) against the
  same f64 reference the nano half uses (f32 2.17e-08 of the reference; the int8 path 0.0116 of the largest
  score, inside the family's 1.5e-2), the causal end and the dense rule on the matrix, top-2048 of 4096 in
  position order and equal to the reference's set, and section 3's Flash state (13 x 528 + 13 x 132 = 8,580 B
  a token, 9.00 GB at 1M). It also pins `kNano.scale() == 1/sqrt(512) != kFlash.scale()` - the scale really
  moved with the config.
- **`tests/mqa_test.cpp` + `synth_flash()` (7 sites, 25 checks at run time).** 32 query heads x 256: the
  f64 reference at np 1 / 96 / 2048 (bit-identical, rel 0.00e+00), the split-K merges within 1e-6 of the
  sequential path, and - the check that matters for F4 - reading the same row at Nano's 16 heads gives a
  *different* answer (rel > 1e-3), so the head count is provably the config's and not baked in.
- **`tests/loader_test.cpp` + `layer_shapes()` (29 checks).** The four bridge reads at four geometries: the
  tiny fixture the goldens are cut from (2 heads, 1408 channels, no floor, indexer 4 x 32, 4 query heads),
  Nano's real one (24 heads, 16,896 channels, **no `ssm.decay_min` key at all** - Nano's value unchanged,
  indexer 4 x 128 -> 1/sqrt(512), 16 query heads), Flash's real one (40 heads, 28,160 = q 5120 + k 15360 +
  v 7680, the -20 floor, indexer 8 x 128 -> 1/sqrt(1024), 32 query heads, 13 attention layers) and the F1 /
  F2 Flash-block-map fixture at the tiny dimensions (2 heads and 1408 channels, but the -20 floor - the block
  map and the shapes are read independently, which is the point of that fixture). Each is pinned against the
  plan's numbers *and* against the kernels' named `Config`, and `gdp_channels(sh)` is checked equal to the
  loader's own `Geometry::gdp_channels()` so the two mirrors of the same formula cannot drift apart.

One existing line changed: the three metadata helpers (`nano_meta`, `flash_meta`, `flash_real_meta`) now carry
`nemochonk.attention.layer_norm_epsilon = 1e-6`, the key llama.cpp's converter writes and every published
file carries. Without it the bridge read the DSA norms' epsilon as 0 and the `Config` comparison against
`kNano` / `kFlash` failed - which is the bridge doing its job (it reports what the file says, it does not
invent a default). `idx_norm_eps` feeds no sizing row, so no other figure moves.

## Numbers, re-derived

- Flash conv channels: `40 * (128 + 3 * (128 + 64)) = 40 * 704 = 28,160`; q 40*128 = 5120, k 3*40*128 =
  15360, v 3*40*64 = 7680; 5120 + 15360 + 7680 = 28,160. Nano: `24 * 704 = 16,896`.
- Indexer scales: Nano `1/sqrt(4*128) = 1/sqrt(512)`; Flash `1/sqrt(8*128) = 1/sqrt(1024)`.
- MQA scale: `1/sqrt(256) = 0.0625` exactly in f32 (and `1/sqrt(64) = 0.125`), which is why `ref_attn`'s
  `dot / sqrt(dim)` and the kernel's `dot * scale` agree to the sums' own rounding.
- Flash DSA state a token: 13 layers x 528 B K/V = 6,864, plus 13 x 132 B keys = 1,716, so 8,580 B; x
  1,048,576 = 8,996,782,080 B = 9.00 GB. The same arithmetic at Nano's 9 layers is 4,752 + 1,188 = 5,940 B =
  6.23 GB, the figure `synth_stores` already pins - Flash's is that figure at 13 layers, and F2's
  `flash_describe` splits it the same way (7.20 GB K/V + 1.80 GB keys).
- GDP state at Flash: 40 layers x (40*128*64*4 + 3*28160*4) B = 65,945,600 B = 65.9 MB - F2's `flash_describe`
  figure, reproduced here by the bridge's own shape.

## Tests run and their results

CPU only, `CUDA_VISIBLE_DEVICES=` and `TMPDIR=scratch/tmp`, logs under `scratch/ncf34/`. Nothing on a card:
no GPU test binary, no engine, no `nvidia-smi`.

- **Fresh CPU build** `scratch/build-ncf34` (`cmake -G Ninja -DMAYA_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release`,
  full `ninja`, rc 0): **0 warnings** in any file.
- **`ctest -L nemochonk`: 21 of 21 passed** (69 s). The whole family, one run:

  | module | checks | failures |
  |---|---|---|
  | nemochonk_gdp_test | 39 (base 28, +11) | 0 |
  | nemochonk_dense_test | 345 | 0 |
  | nemochonk_gdp_chunk_test | 21 | 0 |
  | nemochonk_gdp_chunk_gate_test | ok | 0 |
  | nemochonk_fixtures (setup) | - | 0 |
  | nemochonk_ref_test | 122 | 0 |
  | nemochonk_loader_test | 1904 (base 1875, +29) | 0 |
  | nemochonk_loader_py | ok | 0 |
  | nemochonk_gdp_fixture_test | 212 (worst rel 6.63e-07) | 0 |
  | nemochonk_dense_fixture_test | 195 (worst rel 7.39e-03) | 0 |
  | nemochonk_gdp_chunk_fixture_test | 74 (worst rel 7.58e-07) | 0 |
  | nemochonk_dsa_test | 1303 (base 1289, +14) | 0 |
  | nemochonk_mqa_test | 938 (base 913, +25) | 0 |
  | nemochonk_moe_parity_test | 11601 | 0 |
  | nemochonk_moe_fake_test | ok | 0 |
  | nemochonk_moe_ggml_test | ok | 0 |
  | nemochonk_mtp_parity_test | 1374 | 0 |
  | nemochonk_mtp_chain_test | 30515 | 0 |
  | nemochonk_moe_cpu_lane_test | 1055 | 0 |
  | nemochonk_dsa_device_test / nemochonk_mqa_device_test | ok / ok | 0 |

  **Nano is bit-identical**: every golden-driven module (`ref_test`, `gdp_fixture_test`,
  `gdp_chunk_fixture_test`, `dense_fixture_test`, `mtp_parity_test`, `mtp_chain_test`, `moe_parity_test`,
  `moe_cpu_lane_test`, and the fixtures halves of `dsa_test` / `mqa_test`) passes at its base figure with
  every one of the plan's bars, and the base's own test sources - compiled against the new headers - give
  the same counts (gdp 28, dsa 1289, mqa 913, all 0 failures), so the header additions changed no existing
  answer.
- **The base test sources re-run** (`scratch/ncf34/base_*`, the `77b1eb521` versions of `gdp_test.cpp`,
  `dsa_index_test.cpp`, `mqa_test.cpp` compiled against the new library): 28 / 1289 / 913 checks, 0
  failures - the direct evidence that the F3 / F4 header changes are inert for the code that was already there.
- **CUDA sm_75 build** (`scratch/build-cu`, `-DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75
  -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc`, the plan's "CUDA sm_75 build"): **rc 0, no
  compiler warning** for `nemochonk_kernels` (all ten family `.cu` through nvcc 13.1, including `gdp.cu`,
  `dsa.cu`, `mqa.cu`, `gdp_chunk.cu`, the launch files) and for `nemochonk_mtp`, `nemochonk_moe` and every
  nemochonk test target (35 steps). **Nothing was run from it** - the CUDA-backend tests need a card and the
  cards serve other work.
- **The HIP syntax check, the brief's exact command** (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`,
  run per the brief's "never defer"; the toolchain paths are the brief's own exception): **rc 0 - src/ 101 of
  101, engines/qfn 82 of 82 clean for gfx1201** (`scratch/ncf34/hip_syntax_check.log`). The 101 includes all
  ten `models/nemochonk/**/*.cu` (verified by listing the tool's own source set), so `dsa.hpp`'s
  `NEMOCHONK_HD Config::scale()` - the one new device-visible code in this diff - compiles under hipcc.
- **`tools/review_lint.py`: OK.**

## Decisions and disclosures

1. **No kernel internals were touched.** The plan's boundary ("nc-n0-fixes owns the kernel internals; if a
   kernel hard-codes a Nano constant, make it a parameter in the smallest change and say so") held with no
   escape needed: the only Nano-hardcoded things in the family were the *named* `Config` constants and the
   two literal scales, and both are now parameters or computed helpers. `gdp_body.inc`, `gdp_chunk.hpp`'s
   `kGdpChunkD/V/R`, `moe/*`, `mtp/*` and every `.cu` / `.cpp` kernel are byte-identical to the base.
2. **`kGdpChunkD = 128` / `kGdpChunkV = 64` / `kGdpChunkR = 3` were left alone.** They are the chunked
   prefill's compile-time tile constants (the tensor-core tiers' M = r * CH), not a model's shape; N0.4's row
   says "dims parameterised; no new tier" and the dims that vary per model (d, v, r) are already the entry
   points' arguments. Flash changes none of the three. Flagging it so the reviewer can overrule.
3. **`kAttnLayersFlash = 13` is derived, not read.** The loader computes the attention-layer count from the
   file's DSA blocks (`n_dsa() + has_mtp`); the named constant exists only so the tests can pin the figure.
   `loader_test`'s `layer_shapes()` checks the two agree at Flash's real geometry.
4. **`num_householder` stays a params.json constant.** The GGUF carries no key for it (F2's review's N2), so
   `Geometry::num_householder` defaults to 3 and `validate_geometry` refuses anything else. The bridge passes
   it through; nothing new is assumed.
5. **The `attention.layer_norm_epsilon` addition to the test metadata** is described above. It is the one
   edit to existing test code, and it makes the metadata more faithful to the published files, not less.
6. **No llama.cpp goldens were generated or needed.** The plan's "Flash's checks on the F1 slices' goldens
   (CPU)" is met on the CPU lane: the Flash-shape checks run against the same f64 transcriptions of
   ref.py's `gdp()` / `dsa()` that the golden-driven tests are held to, and the golden-driven tests themselves
   all pass. Generating Flash goldens needs llama.cpp at the pin (Ken Q9's correctness reference), which this
   worktree does not carry - `test_fixtures.py`'s two llama.cpp tests skip here, as they have since F1.
7. **The real Flash file is still absent.** Every Flash figure here comes from the plan's 3F / 4F numbers and
   the metadata the tree's own writer emits for them; the real GGUF's `describe()` parity is F-G0's, as F2
   recorded. The bridge reads whatever the file carries, so when the file lands the reads are already right.

## GPU / card work owed to the manager (none run here)

- The CUDA sm_75 build's own test binaries (`nemochonk_gdp_test`, `nemochonk_dsa_test`, `nemochonk_mqa_test`,
  the fixture tests) built clean but were **not run** - they need a card.
- N0.11's gfx1201 tuning pass over the GDP chunk / MQA-256 kernels at Flash's shapes (40 heads, 28,160
  channels, 32 query heads): the shapes now exist in the library, the tile table does not know them.
- F-G0's real-file CPU parity run, and the 7G card round, as F2 recorded.

## Open questions

1. Should `mqa::Config::scale` become a computed member (as `dsa::Config::scale()` is) instead of a field the
   caller fills? I left it a field so `kMqaNano` / `kMqaFlash` stay aggregates and no existing construction
   site moves; `mqa_scale()` is the single source for the value. A reviewer may prefer the member.
2. `dsa::Config::scale()` returns f32; `ref.py` multiplies in f64. The bars (1e-5 f32 / 1.5e-2 for the int8
   path) absorb it and the nano half's existing numbers did not move, but if a future seam is tighter than
   1e-5 the two should agree on one precision.
3. Whether the runtime (N0.9 / N1) should call the bridge from its own layer setup, or whether the bridge is
   meant to stay a test-and-tooling seam until the runtime exists. It is header-only and dependency-free
   either way.

## Files

Changed (3 commits, `13a1b6cfc` / `5d498564a` / `4b2c2e2bb`):

- `models/nemochonk/loader/layer_shapes.hpp` (new)
- `models/nemochonk/kernels/gdp.hpp`, `dsa.hpp`, `mqa.hpp`
- `models/nemochonk/tests/gdp_test.cpp`, `dsa_index_test.cpp`, `mqa_test.cpp`, `loader_test.cpp`

`+522 / -6` over the base. No `.cu`, no `.inc`, no `src/`, no `serve/`, no `engines/`, no `tools/` change;
`serve/qfn_engine.py` untouched; no Python change.

## Rules

Relative paths only (the two toolchain paths and the venv python are the brief's own exceptions); no `cd`, no
`git stash`, no `pkill -f` / `pgrep -f`; scratch under `./scratch/`; no sub-agents; no questions asked; no
`Co-Authored-By` / `Claude-Session` / `Assisted-by` lines; no push; no GPU work of any kind.