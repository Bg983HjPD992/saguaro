# REVIEW-RESULT-nc-f3-f4 - the GDP / DSA / MQA shapes off the config (F3 + F4)

VERDICT: MERGE-WITH-NITS

Read-only review of `git diff 77b1eb521b2719cd1566d8db6f44f52f16bf6da9..HEAD` (3 code commits
`13a1b6cfc` / `5d498564a` / `4b2c2e2bb` + the report `274bce0c0`; +763 / -6 over 9 files) against
`PLAN-nc-f3-f4.md` and `REPORT-nc-f3-f4.md`. No correctness bug found. Every runnable check re-run
first-hand, CPU only, `TMPDIR=scratch/tmp`, fresh build dirs under `scratch/review-cpu` and
`scratch/review-cu`, logs under `scratch/review/`.

## What the diff does, verified field by field

The new bridge `models/nemochonk/loader/layer_shapes.hpp` maps the loader's `Geometry` onto the kernel
libraries' configs. I checked each read against `models/nemochonk/loader/gguf_loader.hpp`:

- `gdp_shapes()` (layer_shapes.hpp:31) reads `gdp_qk_dim / gdp_qk_heads / gdp_v_dim / num_householder /
  conv_kernel` - the loader fills those from `ssm.state_size / ssm.group_count / ssm.inner_size /
  ssm.time_step_rank` (gguf_loader.hpp:237-240, 273: `gdp_v_dim = inner / gdp_v_heads`, i.e. the plan's
  `inner_size / time_step_rank`), `ssm.conv_kernel` (gguf_loader.hpp:236) and the params.json constant
  (gguf_loader.hpp:355, validated `== 3` at :318). Aggregate order `{d, h, v, r, conv}` matches
  `GdpShapes` (gdp.hpp:37-41). `gdp_channels()` over it is `h*d + r*h*(d + v)` (gdp.hpp:43) - 28,160 at
  Flash's 40 heads, 16,896 at Nano's 24, both re-derived and pinned in the tests.
- `decay_floor()` (layer_shapes.hpp:36) returns `(g.decay_min, has && < 0)` - the loader reads
  `ssm.decay_min` only when present (gguf_loader.hpp:265-268), Nano's files carry no key (loader_test's
  nano block pins `!g.has_decay_min`), so Nano clips nothing and Flash clips at -20. Matches ref.py's
  "clip only when the bound is present and negative" as documented at gdp.hpp:78-81.
- `dsa_config()` (layer_shapes.hpp:44) reads `idx_heads / idx_dim / idx_topk / idx_norm_eps` from
  `attention.indexer.head_count / .key_length / .top_k` and `attention.layer_norm_epsilon`
  (gguf_loader.hpp:233-235, 270). `Config::scale()` (dsa.hpp:48) = `1/sqrt(heads*dim)`: 1/sqrt(512) at
  Nano's 4 x 128, 1/sqrt(1024) at Flash's 8 x 128 - the plan's F4 numbers, computed not spelled.
- `mqa_config()` (layer_shapes.hpp:50) reads `n_heads` (`attention.head_count`), `head_dim`
  (`attention.key_length`) and `idx_topk`, with the scale from `mqa_scale(dim)` (mqa.hpp:36) - 32 query
  heads at Flash, 16 at Nano. Aggregate field order `{heads, dim, scale, topk}` matches mqa.hpp:29-33.

`idx_norm_eps` feeds no sizing row (its only non-test use is the new bridge - grep confirmed), so the
one existing-line change (the three metadata helpers gain `attention.layer_norm_epsilon = 1e-6`,
loader_test.cpp:239 / :334 / :446) moves no existing figure: the loader's count went 1875 -> 1904,
exactly the +29 `layer_shapes()` adds.

## Checks against the brief's list

- **Correctness**: the field mapping above; the f32 `1/sqrt(256) = 0.0625` exactness claim re-derived
  (and `mqa_scale(64) = 0.125`, pinned at mqa_test.cpp:384); the Flash state arithmetic re-derived
  (13 x 528 + 13 x 132 = 8,580 B/token, x 1,048,576 = 8.997 GB, pinned at dsa_index_test.cpp:447-449);
  the GDP state figure 40 x (40*128*64*4 + 3*28160*4) = 65,945,600 B reproduced. No bug.
- **Feature OFF unchanged**: the diff is additive - new named constants (`kGdpNano/kGdpFlash`,
  `kFlash`, `kAttnDimFlash/kAttnLayersFlash`, `kMqaFlash`), one new computed member (`dsa::Config::scale()`),
  one new header, comments. `kNano` / `kMqaNano` values byte-identical; no `.cu`, `.inc`, `src/`, `serve/`,
  `engines/`, `tools/` file touched. The single existing-line change is the metadata addition above, which
  changes no answer (counts at base + additions exactly).
- **Locks / threads / stdout**: none - all new code is inline value-type construction and single-threaded
  test code; printf lines are per-check summaries on the test's own stdout, no interleaving surface.
- **Generated file**: `serve/qfn_engine.py` untouched (no Python change at all in the diff).
- **Tests exercise the change**: yes, with pins that would fail on a baked-in constant - mqa's
  "16 heads give a different answer than 32" (mqa_test.cpp:437-440), dsa's "the scale did not move with
  the config" (dsa_index_test.cpp:439), gdp's "nothing reached the -20 floor - the check would prove
  nothing" (gdp_test.cpp:381), and loader_test's bridge-vs-named-Config equality at all four geometries
  plus `gdp_channels(sh) == g.gdp_channels()` (the two mirrors of the formula cannot drift).
- **No outside-repo paths or secrets in code**: includes are repo-relative; the two toolchain paths and
  the venv python appear only in the report, as the brief's own exceptions.

## Plan conformance

| # | Plan item | Status |
|---|---|---|
| 1 | F3: GDP shape off the config - conv channels = q+k+v widths (28,160 at Flash), 40 heads, decay clamp at `ssm.decay_min` (-20 at Flash; Nano's value unchanged) | done (`13a1b6cfc`: `gdp_shapes()` / `decay_floor()` in layer_shapes.hpp, `kGdpFlash`, `gdp_test.cpp`'s `test_flash_shape()` 11 checks; loader_test pins 28,160 = 5120+15360+7680, 40 heads, the -20 floor, and Nano's no-key path) |
| 2 | F4: DSA off the config - indexer 8 x 128 + scale 1/sqrt(1024), MQA with 32 query heads | done (`5d498564a`: `dsa_config()` / `mqa_config()`, `Config::scale()`, `mqa_scale()`, `kFlash` / `kMqaFlash`; `dsa_index_test.cpp`'s `synth_flash()` and `mqa_test.cpp`'s `synth_flash()` pin the scales and head counts against the f64 references) |
| 3 | Nano bit-identical (its goldens through the existing tests) | done - re-run first-hand: `nemochonk_gdp_fixture_test` 212/0 (worst 6.63e-07), `nemochonk_ref_test` 122/0, `nemochonk_gdp_chunk_fixture_test` 74/0 (7.58e-07), `nemochonk_dense_fixture_test` 195/0 (7.39e-03), plus `nemochonk_gdp_test` 39/0, `nemochonk_dsa_test` 1303/0, `nemochonk_mqa_test` 938/0, `nemochonk_loader_test` 1904/0 - every count exactly the report's, 0 failures |
| 4 | Flash's checks on the F1 slices' goldens (CPU) | done on the CPU lane per the report's disclosure 6 - no llama.cpp goldens for the F1 slices exist in the tree (the tree's goldens are the tiny ref.py cuts; the two `test_fixtures.py` llama.cpp tests are pre-existing skips since F1, and the pinned llama.cpp is not in this worktree, so generating them is not a coder-fixable gap here); the Flash-shape checks run against the same f64 transcriptions of ref.py's `gdp()` / `dsa()` the golden-driven tests are held to, and every golden-driven test passes at its base figure. F2's review passed the identical situation |
| 5 | Keep to the N0 kernel interfaces; a hard-coded Nano constant becomes a parameter in the smallest change, said so | done - no kernel interface, entry point or signature moved; the only Nano-hardcoded things were the named constants and the two literal scales, now named pairs / computed helpers; disclosures 1-2 say so (kernel internals byte-identical, `nc-n0-fixes`' boundary held with no escape) |
| 6 | CUDA sm_75 build + CPU tests, no card | done - verified first-hand (see below); nothing run on a card |
| 7 | Commits on the local branch, plain messages, no attribution | done - 3 code commits + the report, no Co-Authored-By / Claude-Session / Assisted-by trailers (grep clean); push is the manager's per the brief |

Nothing missing or deferred by the coder.

## Checks I ran first-hand (this review)

- Fresh CPU build `scratch/review-cpu` (Release, tests on): `nemochonk_gdp_test` 39/0,
  `nemochonk_dsa_test` 1303/0, `nemochonk_mqa_test` 938/0, `nemochonk_loader_test` 1904/0,
  `nemochonk_gdp_fixture_test` 212/0, `nemochonk_ref_test` 122/0,
  `nemochonk_gdp_chunk_fixture_test` 74/0, `nemochonk_dense_fixture_test` 195/0 - all rc 0, all at the
  report's figures. (The dsa/mqa/loader binaries need the `nemochonk_fixtures` setup step first -
  `tools/nemochonk/goldens.py check`, rc 0 here.)
- **CUDA sm_75 build** (the plan names it; per the run rules I ran it myself):
  `-DCMAKE_CUDA_ARCHITECTURES=75 -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc`,
  `scratch/review-cu` - `nemochonk_kernels` (all ten family `.cu` through nvcc 13.1) and the test / mtp /
  moe targets: rc 0, **0 compiler warnings**. Nothing run from it.
- **HIP syntax check** (the brief's exact command, "never defer"):
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` - rc 0, **src/ 101 of 101, engines/qfn
  82 of 82 clean for gfx1201** (`scratch/review/hip_syntax_check.log`), matching the report; the one new
  device-visible code (`dsa.hpp`'s `NEMOCHONK_HD Config::scale()`) compiles under hipcc.
- `tools/review_lint.py`: run on this file (below).

## Findings by severity

**Nits**

1. `models/nemochonk/loader/layer_shapes.hpp` has no trailing newline at EOF (git reports "\ No newline
   at end of file"). Cosmetic; worth fixing when the file is next touched.

**Notes (none a finding against the coder; the report discloses all three)**

1. `mqa::Config::scale` stays a caller-filled field (the report's open question 1) - `kMqaFlash` spells
   `0.0625f`, but the test pins `c.scale == mqa_scale(256)` (mqa_test.cpp:383) and the loader bridge
   computes it, so the value cannot drift. Acceptable as-is.
2. `dsa::Config::scale()` is f32 while ref.py multiplies in f64 (open question 2) - the bars absorb it
   and no nano figure moved; fine for now.
3. `kAttnLayersFlash = 13` is a test-facing derived constant (open question 3 / disclosure 3) -
   loader_test.cpp pins it against the loader's own `n_dsa() + has_mtp` at the real geometry, so it
   cannot silently disagree.

## GPU tests owed to the manager (none run here, per the run rule)

- The CUDA sm_75 build's test binaries (`nemochonk_gdp_test`, `nemochonk_dsa_test`, `nemochonk_mqa_test`,
  the fixture tests on the CUDA backend): built clean in `scratch/review-cu`, not run - they need a card.
- N0.11's gfx1201 tuning pass over the GDP chunk / MQA-256 kernels at Flash's shapes (the report's list).
- F-G0's real-file CPU parity run and the 7G card round, as F2 recorded.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is absent from this worktree; the diff
touches no runtime / engine / spec surface - headers, a new bridge header and tests only).

REVIEW-RESULT.md the only file written and committed; no code edited; relative paths only (the two
toolchain paths are the brief's own exceptions); no `cd`, no `git stash`, no `pkill -f` / `pgrep -f`;
scratch under `./scratch/`; no sub-agents; no GPU work of any kind (the CUDA build compiles only, the
HIP check is a syntax compile); no push.