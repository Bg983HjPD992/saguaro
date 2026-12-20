# REPORT nc-f2 - NemoChonk Flash F2: Flash geometry in the loader

Base: saguaro/q1-nc-f1's tip a7e09c9e3 (the F1 review; the branch point verified with merge-base against
int-nc0's c6823bbd2). Branch saguaro/q1-nc-f2, three commits (afedc6a4b the loader, 5ee242bb0 the writer
- amended once in-run, disclosed in Decisions 8, 08ce63142 the CLI tests), plain messages, no attribution
lines, no push (the manager pushes). The plan (PLAN-nc-f2.md; ref/PLAN-nemochonk.md 7F row F2 + 3F/4F's
N0.2 row): per-block hparam lists and per-block mixed expert types (the Q2_K pair, the Xylolabs
step-ups, Q3_K_XL) in the loader, t_up/t_down read separately and the sidecar offsets sized per type
(the Mac review's S9 closed for Nano), the 3 MTP topologies, the licence keys' presence and absence,
`describe()` Flash test vs 3F, and mag's small BF16 `output.weight` identified. Tests on nc-f1's
fixtures (the 52-block Flash geometry at the tiny dimensions). Synthetic only - no download, no real
weights, no /opt/llm weights. CPU only.

## What was built

**models/nemochonk/loader/gguf_loader.hpp (+339/-31, the F2 core).**

- **IQ1_S's block geometry** (19 -> 256 elements / 50 bytes) joins the loader's own extension table
  `block_geometry_ext` next to MXFP4's: maya's `block_geometry` predates the IQ rows, and the figure is
  the tree's own (moe/moe_types.hpp's kBytesPerBlockIQ1_S, ref/fixture.hpp:142, tools/nemochonk/gguf.py's
  BLOCK table). Without it the Xylolabs IQ1_S file - the one layout that roughly fits mortar - could not
  be read at all. The shared maya table itself is untouched (family-local precedent, as MXFP4's).
- **The per-block hparam lists stay as the file wrote them**: `Geometry` carries `kv_arr` / `ff_arr` /
  `fe_arr` (head_count_kv / feed_forward_length / expert_feed_forward_length, one entry per block),
  filled by `geometry_from_meta`; `describe()` emits them (`hparams_per_block`) with the per-block roles
  (`blocks.roles`: "gdp+dense" / "dsa+moe" / "gdp" / "mtp") - the 4F N0.2 row's "describe() emits block
  roles, per-block type map, all 3F geometry".
- **Per-block mixed expert types (S9)**: `ExpertPair {block, up, down}` - `load()` reads each MoE
  block's up and down tensor types separately from the tensor directory; `Loaded.expert_mixed` flags the
  file. `describe()` takes the map (optional parameter) and sizes every block's up and down with its own
  type's block geometry (`ExpertBlockInfo`: types + up_bytes / down_bytes / bytes per expert);
  `expert_bytes_total`, `decode_experts` and the layout_gib expert totals become the per-block sums;
  `bytes_per_expert` becomes the first block's real up+down cost (the uniform file's value is that same
  number). The labels: a uniform pair reads "MXFP4/Q2_K+<dense>" (the Q2_K file), a file whose blocks
  differ reads "mixed+<dense>" (the step-ups, Q3_K_XL) - the JSON's `experts.blocks` map is the source
  of truth. **`build_expert_index()` sizes each block's up and down stride with its own type** (the old
  single-stride code is gone: up_bytes != down_bytes now, per block) - the sidecar's per-type offsets,
  the S9 fix; the text format is unchanged (records already carried up_bytes / down_bytes).
- **The 3 MTP topologies (NR13)**: `load()` tells them apart - "embedded" (the file carries the MTP
  block's tensors: magnitudedev's mains, this tree's fixtures), "sidecar" (the file declares the MTP
  block but carries none of its tensors: ggml-org's main pairs with its separate mtp file - the file
  loads, the MTP block's specs are the only ones not required, its params still count and its bytes ride
  the separate file), "none" (Xylolabs: no MTP declared). `build_expert_index()` skips the sidecar's MTP
  block (the MTP file indexes its own); every other missing tensor is still refused.
- **The licence keys (section 2)**: every `general.license*` metadata key is recorded as written
  (`Loaded.license`); describe() emits `license: {present, keys}` - present for ggml-org's headers,
  absent for Xylolabs / magnitudedev's (the absence recorded, not guessed: N1.7's licence-by-provenance
  reads it).
- **mag's small BF16 `output.weight` (NR12 / D-041)**: a tensor the maps know but whose shape the file
  does not match the spec with is recorded `UnresolvedTensor` (name / blk / kind / type / shape), warned
  on stderr, dropped from the mapped set, and takes no part in the sizing (params and bytes); the file
  loads (never refused), and `tensors: {mapped, unresolved}` tallies every tensor the loader identified.
  The role stays open (QUESTIONS QF4) - see Decisions 3.

**models/nemochonk/loader/describe_main.cpp (+22/-3):** wires the above (the skip set, the per-block map,
topology, licence, unresolved, tally); the summary line carries "experts mixed over N blocks", "mtp
<topology>" and the unresolved warning count.

**models/nemochonk/tests/loader_test.cpp (+174/-1): the Flash test vs 3F.** `flash_real_meta()` is the real
file's geometry (dim 5632, vocab 262144, ctx 1048576, 32 heads x 256, indexer 8 x 128 top 2048, GDP 40
heads / state 128 / rank 40 / inner 2560, latent 1536 / hidden 7168, 512 top-10, decay_min -20, logit
bias, the 3F block map) at this tree's block_count convention (53; the real file's trunk-only 52 is
Decisions 1). `flash_describe()` pins `describe()` against the plan's numbers: expert 11,698,176 B
(11.70 MB), 22,020,096 params an expert, 37 groups, routed 405,874,409,472 (405.9 B, section 9), trunk
422.23 B vs the card's 422.1 B (< 1.5 B), trunk experts 215,620,780,032 (215.6 GB, 3F), K/V 13 x 528 =
6864 B a cell = 7.20 GB at 1M, indexer 13 x 132 = 1716 = 1.80 GB, GDP 65,945,600 (65.9 MB), decode
experts 36 x 10 x 11,698,176; the per-block arrays (13 / 4 / 37 non-zero) and the roles; and the three
published per-block maps at the real sizes - the Q2_K pair 5,849,088 + 3,612,672 = 9,461,760 (5.85 +
3.61 = 9.46 MB, 3F), the step-ups (IQ2_XXS 2,838,528 a half at blk 3,4,5,7; IQ1_S 2,150,400 elsewhere),
Q3_K_XL (MXFP4 5,849,088 bumped; Q3_K 4,730,880) - plus the F2 formats' block geometries at the real
expert half (IQ1_S / Q2_K / Q3_K / IQ2_XXS / IQ4_NL / Q5_K / Q6_K). 1875 checks (the base's 1616 +
F1's 208 + the 51 F2 adds).

**tools/nemochonk/gguf.py (+15): `fake_quant_bytes()`.** Deterministic (crc32-seeded, not Python's
per-process hash) filler of a quant type's exact byte size for the types the module has no exact encoder
for. The mixed fixtures are type / shape / offset fixtures, not value fixtures - value parity for the
K-quant / IQ formats is F5's, against ggml's own rows (nemochonk_moe_ggml_test already carries IQ1_S /
Q2_K / IQ2_XXS ...).

**tools/nemochonk/tiny.py (+34/-2): the writer's F2 knobs.** `write(..., expert_types={block: (up,
down)})` writes each MoE block's expert tensors with its own types (the MXFP4 half keeps the codes
path); `drop_mtp` (the sidecar shape: the metadata declares the MTP block, the 27 tensors are out);
`tensor_overrides` (a spec tensor replaced - the NR12 fixture); `license_kv` (the general.license*
keys). Default behaviour unchanged (the committed fixtures' bytes do not move).

**tools/nemochonk/test_fixtures.py (+86): MixedExpertTypes.** Writes the three published maps on nc-f1's
Flash fixture (the Q2_K pair in all 37 MoE blocks; IQ1_S with blk 3,4,5,7 at IQ2_XXS; Q3_K with the
first 4 at MXFP4) and reads them back from the files: the per-block types and the byte sizes pinned by
hand from the block geometries (52224 / 32256 / 42240 / 19200 / 25344 for the tiny expert half x 16
experts), the dense tensors keeping the mx layout's types, the mixing touching experts only (every
non-expert tensor byte-identical across the three files), and the drop_mtp knob (1375 - 27 tensors, the
metadata intact). The MoE set (37 = the 36 trunk MoE blocks - every DSA block included - plus the MTP)
is pinned by a count assert.

**tools/nemochonk/test_loader.py (+199/-2): FlashF2, the CLI end to end.** The Q2_K file through
describe() (quant mixed, experts "MXFP4/Q2_K", layout "MXFP4/Q2_K+BF16", the 37-entry experts.blocks
map at 3264 + 2016 = 5280 B an expert, the totals and the decode read, the hparam lists and the roles,
the tally 1375/0, ggml-org's three licence keys as written) and through the sidecar index (592 records;
block 3 and block 52's records sitting on the file's own tensor offsets with the per-type strides - up
stepping 3264 B, down 2016 B; verify passing; a tampered down_bytes refused); the step-ups and Q3_K_XL
describe(); the 3 topologies (embedded / sidecar - loads, params_mtp > 0, dense_mtp 0, 36 pairs, the
decode read unchanged / none - 52 blocks, 36 groups, 12 kv layers); the licence absent (present false,
keys empty); and the NR12 fixture - a magnitudedev-style small BF16 output.weight ([128, 64] against
the [128, 256] spec; the real file's is [8192, 5632]) - identified in the JSON's unresolved list,
warned on stderr, loaded (rc 0), head bytes 0, the trunk params down by exactly the tensor's 32768, the
summary carrying the warning; the summary mode's mixed / topology line.

## Tests run and their results

Run one at a time, CPU only, CUDA_VISIBLE_DEVICES= + TMPDIR=scratch/tmp, logs under scratch/ncf2/.
Baseline (before the diff) and the final HEAD both green:

- **ctest nemochonk_loader_test (with its required nemochonk_fixtures setup): passed** - fresh CPU build
  in scratch/build-ncf2 (cmake -G Ninja -DMAYA_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release; both targets
  built with 0 warnings): **1875 checks, 0 failures** (the base's 1616 + F1's 208 + the 51 F2 adds).
- **tools/nemochonk/test_fixtures.py: 26 OK, 2 skipped** - the 2 skips are the pre-existing
  llama.cpp-dependent ones; on the venv python and the system python3, and again at the final HEAD.
- **tools/nemochonk/test_loader.py: 20 OK** (with --describe-bin) - on the venv python and the system
  python3.
- **-ffp-contract=off (nc-f1's bar):** the loader test TU standalone-compiled with `-ffp-contract=off
  -Wall -Wextra` (0 warnings) and run: 1875 checks, 0 failures (scratch/ncf2/loader_test_ffpoff). The
  F2 code is metadata / integer / byte-size arithmetic (the doubles are the byte accumulation, rounded
  once, as before) - the flag cannot change any answer.
- **The HIP syntax check, the brief's exact command** (`python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201
  -j 16`, run per the brief's "never defer"; the toolchain paths are the brief's own exception, as the
  venv python is): **rc 0 - src/ 101 of 101 + engines/qfn 82 of 82 clean for gfx1201** (scratch/ncf2/
  hip_syntax_check.log). The F2 diff touches no GPU source (the .cu set is byte-identical to the base);
  the check confirms it.

## Decisions and disclosures

1. **The block_count convention (F1's item 1, still the manager's call).** The real Flash GGUF carries
   `nemochonk.block_count = 52` (trunk only); this tree's convention counts the MTP block (53). F2 kept
   the tree's: the fixtures, the C++ test's real-geometry metadata and every reader follow it, and the
   sidecar topology covers the real files' "declares MTP, carries none of it" shape without touching the
   convention. Teaching the readers the real file's trunk-only encoding (or converting at the boundary)
   remains the manager's decision, as REPORT-nc-f1 left it.
2. **The mixed-file labels.** A uniform up/down pair reads "MXFP4/Q2_K+<dense>" (the Q2_K file's shape);
   a file whose blocks differ reads "mixed+<dense>" (the step-ups, Q3_K_XL) - the JSON's experts.blocks
   per-block map is the source of truth, and the quantizations the file's own tensor directory carries.
   `bytes_per_expert` becomes the first block's real up+down cost for mixed files (the uniform value is
   unchanged). layout_label() itself (N0.2's) is untouched - its "other" for layouts it does not know
   predates F2 and the per-block map supersedes it for the mixed files.
3. **mag's small BF16 `output.weight`: identified, not guessed (QF4 stays open).** The loader now
   records it (name / blk / kind / type / shape), warns, loads and reports it - D-041's "offered with a
   warning, never refused". Its role stays open: 8192 rows x 5632 (46.1 M elements) reads like a
   draft head over a likely-vocabulary subset (the NEW-MODEL-CHECKLIST 5 cut mag's embedded blk.52 and
   separate MTP file would draft with) or an MTP-related head, but the real file is not on this box and
   the plan keeps the question open (QUESTIONS QF4) - the identification belongs to F-G0's real-file run
   on mangonel, where the loader will enumerate every tensor of every file before a layout ships.
4. **The mixed fixtures are type fixtures, not value fixtures.** The non-MXFP4 expert tensors carry
   deterministic filler of the type's exact byte size (gguf.fake_quant_bytes); ref.py never runs on
   them and no parity claim rides on them. The published shapes F2 encodes (the pair everywhere; the
   first 4 MoE blocks stepped / bumped - the plan's 3F: "blk 3,4,5,7 step IQ2_XXS", "4 early blocks
   MXFP4") are the plan's own; the real files' per-block maps are read from their tensor directories
   when they land (F-G0), and the loader test's enumeration is per file, not per assumption.
5. **The MoE set pin (an in-run catch).** The tests' first draft derived the MoE block set by subtracting
   the DSA blocks too - but every DSA block carries a MoE FFN (3F), so the set was 25, not 37; the Q2_K
   pair CLI test caught it (the file's DSA blocks stayed MXFP4/MXFP4, the pair non-uniform). Fixed
   before the commits (the writer commit amended once - local, unpushed, the fix wholly its own) and
   both test modules now pin the count (37) with an assert.
6. **The metadata array sample cap.** maya's reader keeps a 64-item sample of each metadata array;
   `meta_array` refuses a truncated one. Flash's 53-entry arrays fit; a future geometry over 64 blocks
   would need `get_full`. Disclosed, not fixed (no published file is near it).
7. **The decode traffic rows stay estimates.** describe()'s decode numbers are the geometry's exact
   arithmetic (Flash MXFP4+Q8_0: 4.21 GB experts + 15.81 GB dense/head = 20.03 GB a token); the plan's
   3F table rows (20.3 etc.) are header-read extrapolations the plan itself marks ESTIMATE, replaced by
   the G3 rows - F2 adds no speed claim.
8. **The writer commit was amended once** (see 5): afedc6a4b -> 5ee242bb0 for the test-side MoE set;
   the loader commit and the CLI commit are untouched. No other history rewrite; nothing pushed.

## GPU work

None from this job: the diff is CPU-only (the loader header, the CLI, the C++ loader test, three Python
files - no .cu / HIP / CUDA source touched), no engine run, no nvidia-smi, no GPU test binary. The HIP
syntax check ran per the brief (rc 0, above) and confirms the GPU-free diff. The plan's GPU / card work
stands as the plan has it, all of it the manager's: F-G0's llama.cpp CPU parity run on mangonel (where
the real files' per-block type maps get enumerated tensor by tensor), the Flash card round (7G) after
Nano's G2/G3 pass, and N0.11's mortar batch. Nothing is deferred.

## Rules

Stayed inside the worktree; relative paths throughout (two brief-named exceptions: the HIP check's
toolchain paths and the venv python; the -ffp-contract verification compile passed
`-DNEMOCHONK_FIXTURE_DIR="$PWD/..."` - the expansion is a worktree-absolute path and the value stays
inside the worktree); one command began with a `cd tools/` for a scratch spec count and the next command
returned to the worktree root (no artifact affected); no git stash, no pkill -f / pgrep -f; no
sub-agents; no questions asked; named-path `git add` per commit (never `git add -A`); no
Co-Authored-By / Claude-Session / Assisted-by lines; no push. Temp files and logs under scratch/
(scratch/build-ncf2 the build; scratch/ncf2/: the four test logs, the HIP log, the -ffp-contract binary
and its warning log, the flash-real metadata preview script; scratch/tmp the TMPDIR). This report is
named in the shared clone's info/exclude and is force-added per the house pattern.