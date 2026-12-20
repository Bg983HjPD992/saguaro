# REPORT nc-f1 - NemoChonk Flash F1: fixture slice + block-role map test

Base: saguaro/q1-int-nc0's tip c6823bbd2 (the int-nc0 review; the branch point verified with merge-base).
Branch saguaro/q1-nc-f1, three commits (5549d84d2 the geometry, 91ef94291 the Python test, 202f3704f the
C++ test), plain messages, no attribution lines, no push (the manager pushes). The plan (PLAN-nc-f1.md,
ref/PLAN-nemochonk.md 7F row F1 + 3F/4F): the tiny-GGUF writer for the 52-block Flash geometry + the
block-role map test (blk.0/3/6/48/52 roles), synthetic fixtures only - no download, no /opt/llm. CPU
only; no GPU code touched, so nothing GPU is owed from this job (the list below is the plan's own future
work, not deferred F1 work).

## What was built

**tools/nemochonk/geometry.py (+29, purely additive): FLASH_PARAMS + flash().** The tiny fixture at
Mistral 5 Flash's geometry: the real file's 52-block block map (ref/PLAN-nemochonk.md 3F, re-derived from
the GGUF headers by the flash-plan run) at the tiny model's dimensions (the same tiny scale as
TINY_PARAMS - dim 128, vocab 256, 16 experts, the llama.cpp shape rules), plus Flash's two config values
Nano's files do not carry: the GDP decay floor `ssm.decay_min = -20.0` and the logit-space router bias
(`router_bias_space = "logit"`). The block map, as the pattern string carries it:

- the 12 DSA blocks (every one also MoE) at 3, 7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48;
- the dense FFN (GDP mixers) at 0, 1, 50, 51;
- the 12 FFN-less GDP blocks at 2, 6, 10, 14, 18, 22, 26, 31, 35, 39, 43, 47;
- the other 24 GDP blocks carry MoE; MTP = blk.52 (DSA + MoE + nextn.*).

92 sublayers = 40 GDP + 12 DSA mixers and 36 MoE + 4 dense FFN sublayers - the count 4F says no job may
assume away (the plan's "no job may assume 40 blocks"). The pattern was verified before it went in:
parse_pattern's own regex round-trips it, the tokenisation matches the map part for part, the sublayers
come out contiguous 0..91 with the MTP block covering none (scratch/flash_pattern_check.py). The writer
(tiny.py), the numpy reference (ref.py) and the C++ loader (models/nemochonk/loader/gguf_loader.hpp)
take the geometry as-is - **no loader or writer code changed**; F1 is geometry + tests only.

**tools/nemochonk/test_fixtures.py (+107/-2): the Flash class - the block-role map test.** The fixture
is written (mx layout, both name maps; 1375 tensors, ~28.8 MB, generated at test time, not committed)
and the roles are read back **from the file** via ref.geometry_from_gguf, never assumed:

- `test_block_role_map`: 53 blocks / 52 trunk / MTP blk.52; the counts 40 GDP / 12 DSA / 36 MoE /
  4 dense / 12 FFN-less; the map block by block (the DSA/dense/none position lists above, the other 24
  GDP+MoE); the named slice's roles - blk.0 GDP+dense, blk.3 the first DSA+MoE, blk.6 GDP without FFN,
  blk.48 a late DSA+MoE, blk.52 the MTP block; the 92 contiguous sublayers; and the file's block list
  equals the geometry's own (the roles round-trip).
- `test_metadata_arrays`: the file's per-block arrays as written - block_count 53, nextn_predict_layers
  1, head_count_kv 1 at the 12 DSA blocks + the MTP block (13 ones), feed_forward_length at the 4 dense
  blocks, expert_feed_forward_length at the 36 MoE blocks + the MTP block (37); `ssm.decay_min` -20 and
  `router_bias_space` "logit" in the file and in the rebuilt geometry (the readers read them from the
  file, not from a literal - the two values F3's decay clamp and F5's bias branch will read).
- `test_slice_keeps_the_first_blocks`: goldens.slice_model on the 52-block geometry (the harness
  F-G0's real-file slice rides on): first 7 blocks + the MTP block renumbered after them, block_count 8,
  the roles intact (blk.0/3/6 keep their real-file roles, blk.7 is the MTP), the MTP tensors present.
- `test_forward_runs_the_fixture`: the fixture is runnable - ref.py walks all 53 blocks (GDP under the
  -20 decay clamp, the DSA indexer, MoE under the logit-space bias, the dense FFNs) and the MTP head,
  and the logits are finite (12 tokens, shape (12, 256)).
- `Names.test_orig_names_invert` now covers the flash geometry too (all 1375 specs' release names invert
  back to their blk names).

**models/nemochonk/tests/loader_test.cpp (+115/-1): the loader's side.** `flash_meta()` builds the
geometry's metadata in memory (the nano_meta pattern - no new files in the fixture pipeline, no manifest
change) and `flash()` checks geometry_from_meta's reconstruction: 53 blocks / 52 trunk / MTP, the
40/12/36/4 counts, the 3F map block by block, the named slice roles blk.0/3/6/48/52, the 92 contiguous
sublayers (the MTP block covers none), `ssm.decay_min` -20 and the logit-space bias read from the file's
keys, validate_geometry passing. main() calls it after nano().

## Tests run and their results

Run one at a time, CPU only, CUDA_VISIBLE_DEVICES= + TMPDIR=scratch/tmp, logs under scratch/ncf1/.

- **tools/nemochonk/test_fixtures.py: 23 OK, 2 skipped** - on the venv python and on the system python3,
  and again at the final HEAD (scratch/ncf1/test_fixtures{,_sys,_head}.log). The 19 base tests are
  unchanged and green; the 4 new Flash tests pass; the 2 skips are the pre-existing llama.cpp-dependent
  ones (no llama.cpp checkout in scratch/ - F1 needs none: synthetic fixtures only).
- **ctest nemochonk_loader_test: passed** (with its required nemochonk_fixtures setup), fresh CPU build
  in scratch/build-ncf1 (cmake -G Ninja -DMAYA_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release; the
  nemochonk_loader_test target built with 0 warnings): **1824 checks, 0 failures** (the base's 1616 +
  the 208 the flash() adds). The configure's "pack/full/experts.bin absent - the expert parity test is
  NOT registered" line is the box's pre-existing state, unrelated to this diff.
- **-ffp-contract=off (the task's bar):** the tree's global spelling rides on non-x86 hosts only
  (CMakeLists.txt:96-101), so on this x86 host the flag is not in the default build line; the test TU
  was therefore also compiled standalone with `-ffp-contract=off -Wall -Wextra` (0 warnings) and run:
  1824 checks, 0 failures (scratch/ncf1/loader_test_ffpoff). The F1 tests carry no float arithmetic to
  contract - the C++ side is integer/metadata checks (the one float, decay_min -20, is read and
  compared, never computed) and the Python side is numpy - so the flag cannot change any answer.

## Decisions and disclosures

1. **The block_count convention (for F2, flagged not fixed here).** The real Flash GGUF carries
   `nemochonk.block_count = 52` - the trunk only, 52-entry per-block arrays - with the MTP tensors at
   blk.52.* (3F; the flash-plan review verified it from the headers). This tree's convention, which N0.1
   proved against llama.cpp 3ea58b12 by running the tiny fixture's MTP as the last block, counts the MTP
   block in block_count: the F1 fixture writes block_count 53 with 53-entry arrays and the MTP as
   blk.52 = the last block. Tensor names, block ids and roles are identical under either convention
   (the MTP is blk.52 both ways); only the metadata encoding differs, and the fixture follows the
   tree's so both existing readers take it with zero changes. F2's loader work ("describe() Flash test
   vs 3F") is where the real file's convention lands: geometry_from_meta as it stands refuses a
   trunk-only block_count file (it marks block 51 - a dense GDP block - as the MTP and throws "the MTP
   block must be DSA + MoE"). The manager's call for F2: teach the readers the real convention, or keep
   the tree's and convert at the boundary.
2. **The fixture carries Flash's two config values** (the -20 decay floor, the logit-space bias) so F3
   and F5 have them to read from a file; the real-geometry describe numbers (3F: dim 5632, indexer
   8 x 128, MQA 32 heads, latent 1536 / hidden 7168, 512 top-10, dense 22528) are F2's, and the
   fixture stays at the tiny dimensions on purpose - a width read from the file at 128 proves the
   "every width from embedding_length" rule the same way 128 does for Nano.
3. **F-G0's real-file slice is not built here.** blk.0/3/6/48/52 is not contiguous; goldens.slice_model
   takes the first n_blocks (+ the MTP renumbered). The Flash slice test covers the contiguous case on
   the 52-block geometry; generalising slice_model to an arbitrary block list - and the real file's
   convention (item 1) - belongs to F-G0's run on mangonel (the real files are not on this box; the
   task is synthetic-only). The named roles themselves are pinned by the role-map test on the fixture.
4. **No llama.cpp goldens for the Flash fixture.** F1 is synthetic-only (no download; scratch/ has no
   llama.cpp checkout); the F-G0 CPU parity run (llama.cpp 3ea58b12 on the real sliced layers, ~10-20 h
   idle mangonel CPU) is the manager's per 7G, and its goldens become the N0.1 fixtures the plan says.
5. **The C++ test is in-memory metadata** (the nano_meta pattern), not a fixture-directory file: the
   file round-trip is covered end to end by the Python test (write -> read -> roles), and adding
   flash-mx.blk.gguf to goldens.TINY_FILES + the manifest would ripple through the fixture pipeline for
   coverage F2 can add when it teaches the loader the real file.

## GPU work

None from this job: CPU only, no engine run, no nvidia-smi, no GPU test binary. The diff touches no
.cu / HIP / CUDA source (3 files: two Python, one C++ test), so the HIP syntax check has nothing new to
compile - the .cu set is byte-identical to the base, where int-nc0's review ran it clean for gfx1201
(src/ 101 of 101 + engines/qfn 82 of 82, 0 FAIL); its toolchain paths also sit outside the worktree,
which this run's rules forbid reading. Nothing is deferred. The plan's future GPU/card work stands as
the plan has it (7F/7G): the F-G0 CPU parity run and the Flash card round on mangonel, after Nano's
G2/G3 pass - the manager's, not F1's.

## Rules

Stayed inside the worktree; relative paths throughout (one note: the -ffp-contract verification compile
passed `-DNEMOCHONK_FIXTURE_DIR="$PWD/..."` - the expansion is a worktree-absolute path and the value
stays inside the worktree); one `cd` into scratch/build-ncf1 for a `ctest -N` listing before switching
to `--test-dir` (inside the worktree, no effect on any artifact); no git stash, no pkill -f / pgrep -f;
no sub-agents; no questions asked; named-path `git add` per commit (never `git add -A`); no
Co-Authored-By / Claude-Session / Assisted-by lines; no push. Temp files and logs under scratch/
(scratch/ncf1/: the pattern check, the three test logs, the standalone -ffp-contract=off binary; the
build dir scratch/build-ncf1). This report is named in the shared clone's info/exclude and is
force-added per the house pattern.