VERDICT: MERGE

# REVIEW-RESULT nc-f2 - review of saguaro/q1-nc-f2 (git diff a7e09c9e3..HEAD)

Scope: 8 files, +1062/-39 - the F2 core models/nemochonk/loader/gguf_loader.hpp (+339/-31),
loader/describe_main.cpp (+22/-3), tests/loader_test.cpp (+174/-1), tools/nemochonk/tiny.py
(+34/-2), tools/nemochonk/gguf.py (+15), test_fixtures.py (+86), test_loader.py (+199/-2),
REPORT-nc-f2.md (+193). Three code commits - afedc6a4b (the loader: gguf_loader.hpp +
describe_main.cpp + loader_test.cpp), 5ee242bb0 (the writer: tiny.py + gguf.py + test_fixtures.py,
amended once in-run, disclosed Decision 8), 08ce63142 (the CLI tests: test_loader.py) - + the
report (f1d1c5afe); plain messages, no attribution lines, no push (the manager's). Base a7e09c9e3
(the F1 review) verified an ancestor of HEAD; linear history. CPU only, synthetic (no download, no
real weights, no /opt/llm weights).

## Findings

No correctness bugs, no weakened assertions, no out-of-scope work. The diff adds the Flash geometry
to the loader: the per-block hparam lists kept as written and emitted with the block roles, the
expert types read per block and per half, the sidecar expert index sized per type (the Mac review's
S9 closed), IQ1_S's 256/50 in the loader's extension table, the 3 MTP topologies, the licence keys'
presence/absence, and magnitudedev's small BF16 output.weight identified-unresolved-warned-never-
refused (NR12 / D-041, QF4 open). No serve/engines/src surface; serve/qfn_engine.py and engines/qfn
untouched (the generated-file rule: nothing changed, so nothing to regenerate). No locks, no
threads, no stdout interleaving (single-threaded; the unresolved warning goes to stderr, the JSON /
summary to stdout). No paths outside the repo, no secrets (the diff's only /data|/opt strings are
the report's prose naming the brief's own HIP-toolchain and venv exceptions).

Verified first-hand, CPU only, no GPU touched:

- The block geometries. IQ1_S (type 19, 256 elems / 50 B) joins block_geometry_ext
  (gguf_loader.hpp:58-68) and matches the tree's own figures - moe/moe_types.hpp:25,35,38
  (kTypeIQ1_S=19, kQK_IQ1_S=256, kBytesPerBlockIQ1_S=50), ref/fixture.hpp:142, tools' gguf.py:15,21.
  The F2 formats the tests pin (Q2_K 256/84, Q3_K 256/110, IQ2_XXS 256/66, Q5_K 256/176, Q6_K
  256/210, IQ4_NL 32/18, Q8_0 32/34) all match maya's block_geometry table
  (include/maya/artifact/gguf_reader.hpp:118-209) and gguf.py's BLOCK table; MXFP4 (39, 32/17) is
  unchanged. The extension adds only 19, which maya's table lacks (it jumps 18 -> 20), so no
  collision.
- The plan's 3F numbers, re-derived independently of the coder: expert 11,698,176 B = MXFP4 up+down
  at 1536x7168 (22,020,096 el, /32 x 17); 22,020,096 params an expert; routed 405,874,409,472 =
  36 x 512 x 22,020,096; trunk experts 215,620,780,032 = 36 x 512 x 11,698,176 (215.6 GB); the
  Q2_K pair 5,849,088 (MXFP4 up) + 3,612,672 (Q2_K down) = 9,461,760 (5.85 + 3.61 MB); K/V
  13 x 528 = 6,864 B a cell = 7.20 GB at 1,048,576; indexer 13 x 132 = 1,716 = 1.80 GB; GDP
  65,945,600 = 52,428,800 state + 13,516,800 conv history (65.9 MB); decode 36 x 10 x 11,698,176.
  The tiny-geometry figures too (expert half 6144 el: MXFP4 3264, Q2_K 2016, Q3_K 2640, IQ1_S 1200,
  IQ2_XXS 1584; per-tensor x16 = 52224 / 32256 / 42240 / 19200 / 25344). All match the report and
  the tests; trunk params sit within the test's 1.5 B of the card's 422.1 B.
- S9 - the sidecar's per-type strides. build_expert_index sizes each block's up and down with its
  own type (gguf_loader.hpp:1200-1219, stride_up / stride_down separate; the old single-stride code
  is gone, so up_bytes != down_bytes per block and a file's blocks differ). The CLI test pins block
  3 and block 52's records on the file's own tensor offsets - up stepping 3264 B, down 2016 B -
  with verify passing and a tampered down_bytes refused (test_loader.py
  FlashF2.test_q2k_pair_sidecar_index, 592 records = 37 blocks x 16).
- Per-block hparam lists. Geometry carries kv_arr / ff_arr / fe_arr (gguf_loader.hpp:140),
  geometry_from_meta fills them as written (:310-312), describe() emits hparams_per_block +
  blocks.roles (:686-696). The 13 kv ones / 4 ff / 37 fe counts and the roles (gdp+dense /
  dsa+moe / gdp / mtp) are pinned in both the C++ (flash_describe) and Python (test_q2k_pair) tests.
- The 3 MTP topologies. load() tells embedded / sidecar / none apart (gguf_loader.hpp:1046-1094):
  embedded carries blk.52; sidecar declares the MTP block but carries none of its tensors (loads,
  params_mtp counts, dense_mtp 0, 36 pairs, the decode read unchanged); none declares no MTP (52
  blocks, 36 groups, 12 kv layers). Every other missing tensor is still refused. test_topologies
  covers all three.
- The licence keys. Every general.license* metadata key is recorded as written
  (gguf_loader.hpp:1011-1017); describe() emits license:{present,keys} - present for ggml-org's
  three, absent (present false, keys empty) for Xylolabs / magnitudedev. Tested (test_q2k_pair +
  test_license_absent).
- NR12 / D-041. A tensor the maps know but whose shape the file does not match is recorded
  UnresolvedTensor (name / blk / kind / type / shape), warned on stderr, dropped from the mapped
  set, takes no part in the sizing, and the file loads - never refused (gguf_loader.hpp:1063-1090);
  tensors:{mapped,unresolved} tallies every one. Tested (test_mag_small_output_weight: a [128,64]
  BF16 against the [128,256] spec, head bytes 0, trunk params down by exactly 32768, rc 0, the
  summary carrying the warning).
- The writer's knobs default to no-op. tiny.write's expert_types / drop_mtp / tensor_overrides /
  license_kv all default None/False (tiny.py:78-93), so the committed fixtures' bytes do not move -
  test_fixtures.py's Tiny class (incl. test_deterministic_bytes / test_check_passes) passes
  unchanged. The expert-type selection keys on the spec kind (tiny.py:119: ffn_up_exps.weight ->
  index 0, else 1) and only those two kinds are expert=True (names.py:165-166), so the mixing
  touches the routed experts only - shared experts (ffn_up/down_shexp) and every dense tensor keep
  the mx layout's types, pinned byte-identical across the three mixed files
  (test_the_mixing_touches_experts_only). fake_quant_bytes (gguf.py:297-307) is crc32-seeded
  (stable across runs, not Python's per-process hash), a type/shape/offset filler of a type's exact
  byte size - value parity for the K-quant / IQ formats is F5's, against ggml's own rows.
- The tests are purely additive. The three test files gain new classes / functions and one main()
  call; no existing assertion is weakened or removed (the only '-' line in the whole range is a
  docstring reflow in test_loader.py). The C++ count 1875 = the base's 1824 + the 51 flash_describe
  adds; the two test_fixtures skips are the pre-existing llama.cpp-dependent ones.
- Feature-OFF preserved. describe()'s two new inputs default to null (gguf_loader.hpp:671-673); the
  one touched existing line (types->at -> types->find + continue, :787-792) only changes the
  missing-key path the sidecar / NR12 need - the normal path (every spec tensor present) is
  byte-identical, and the metadata-only / nano callers pass nullptr for both, so the uniform estimate
  is untouched. The new JSON fields are additive; the two exact-dict assertions in the existing
  tests (s["quant"] for a uniform file, s["state"]["kv"]) are unaffected (a uniform file emits no
  "mixed" key).

Re-run first-hand (the plan's modules, one at a time, CPU only, TMPDIR under scratch/):

- ctest nemochonk_fixtures + nemochonk_loader_test: 2/2 passed; the binary reports 1875 checks,
  0 failures. (scratch/build-ncf2 - the coder's fresh CPU configure: Ninja, Release,
  MAYA_ENABLE_CUDA/HIP=OFF, MAYA_BUILD_TESTS=ON; ninja confirms the two targets current, the
  binaries newer than their sources.)
- tools/nemochonk/test_fixtures.py: 26 OK / 2 skipped - the 2 skips are the pre-existing
  llama.cpp-dependent ones (no llama.cpp checkout in scratch/), untouched by this diff - on the
  venv python and the system python3.
- tools/nemochonk/test_loader.py --describe-bin: 20 OK (the 8 FlashF2 + the 12 pre-existing) on the
  venv python and the system python3. (Run alone without --describe-bin the CLI tests skip, so the
  binary path was passed, as ctest does.)
- -ffp-contract=off (nc-f1's bar): the loader-test TU standalone-compiled with
  -ffp-contract=off -Wall -Wextra (0 warnings, rc 0) and run: 1875 checks, 0 failures. The tree's
  global spelling rides on non-x86 hosts only (CMakeLists.txt:96-101), so the standalone check is
  the real bar; the F2 code is metadata / integer / byte-size arithmetic, so the flag cannot move an
  answer.
- The HIP syntax check, the brief's exact command (python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch
  gfx1201 -j 16): rc 0 - src/ 101 of 101 + engines/qfn 82 of 82 clean for gfx1201. The diff touches
  no GPU source (the .cu set is byte-identical to the base), which the check confirms.

Notes for the manager (none is a review finding against the coder):

1. The block_count convention (report Decision 1, F1's item 1). The real Flash GGUF carries
   trunk-only nemochonk.block_count = 52; this tree counts the MTP block in (53). geometry_from_meta
   rebuilds the block list from the per-block arrays, requires block_count entries each
   (gguf_loader.hpp:282-283) and sets trunk = block_count - nextn_predict_layers (:284), so it reads
   the tree's 53 convention. F2 kept it (the fixtures, the C++ real-geometry test and every reader
   follow it) and the sidecar topology covers the real files' "declares MTP, carries none of it"
   shape. Teaching the readers the real file's trunk-only encoding, or converting at the boundary,
   is the manager's call, as REPORT-nc-f1 left it - and it needs the real file, which is not on this
   box (F-G0's run on mangonel). Correctly scoped out of F2's synthetic scope.
2. QF4 (report Decision 3). mag's small BF16 output.weight is identified (recorded, warned, loaded,
   never refused) but its role stays open - 8192 x 5632 reads like a draft head over a
   likely-vocab subset, but the real file is not here. The plan (NR12) keeps it open by design; the
   identification belongs to F-G0's real-file run, where the loader enumerates every tensor of every
   file before a layout ships.
3. Sidecar JSON clarity (a low-severity observation, benign - no code change owed). For a sidecar
   file describe() reports experts.groups = 37 (the geometry's MoE-group count, MTP included) while
   the file carries 36 expert blocks and bytes_total correctly sums the 36 (verified on a written
   sidecar fixture: 3,760,128 = 36 x 16 x 6528, while groups x per_group x bytes_per_expert =
   3,864,576 overshoots by exactly the MTP group). groups is the model's count, not the file's;
   N1.7 should read bytes_total / experts.blocks for a file's own sizes rather than recompute from
   groups. The plan does not pin the field and bytes_total is right, so this is a heads-up, not a
   defect.
4. GPU / card work owed to the manager (the plan's own split; none owed by this GPU-free diff).
   F-G0's llama.cpp CPU parity run on mangonel (where the real files' per-block type maps get
   enumerated tensor by tensor and the block_count / QF4 questions land), the Flash card round (7G)
   after Nano's G2/G3 pass, and N0.11's mortar batch. No CUDA build is owed here: the plan names
   none, the diff is GPU-free, and the base's GPU sources were already nvcc-clean (the int-nc0
   review's 249-file sm_75 build); the HIP syntax check above is the GPU-compile confirmation this
   run's brief requires. No GPU test binary, engine or nvidia-smi was run.

## Plan conformance

(binding: PLAN-nc-f2.md, which names ref/PLAN-nemochonk.md 7F row F2 + 3F/4F's N0.2 row)

| # | Required item | Status |
|---|---|---|
| 1 | Per-block hparam lists in the loader, kept as written and emitted with the block roles (PLAN-nc-f2.md; 7F row F2; 4F N0.2) | done - afedc6a4b: Geometry carries kv_arr/ff_arr/fe_arr (gguf_loader.hpp:140), geometry_from_meta fills them (:310-312), describe() emits hparams_per_block + blocks.roles (:686-696); pinned in loader_test flash_describe and test_loader test_q2k_pair (13 kv / 4 ff / 37 fe; the roles gdp+dense / dsa+moe / gdp / mtp) |
| 2 | Per-block mixed expert types - the Q2_K pair, the Xylolabs step-ups, Q3_K_XL (PLAN-nc-f2.md; 7F row F2) | done - afedc6a4b: ExpertPair read per block and per half from the tensor directory (gguf_loader.hpp:593,1097-1107), describe()'s per-block map sizes each half with its own type (:730-779); 5ee242bb0: the writer's expert_types knob writes the three published maps on nc-f1's Flash fixture; all three round-trip and are pinned at hand-computed sizes (test_fixtures MixedExpertTypes; test_loader test_q2k_pair / test_step_ups / test_q3_k_xl) |
| 3 | Close the Mac review's S9 - read t_up/t_down separately and size the sidecar offsets per type (PLAN-nc-f2.md) | done - afedc6a4b: build_expert_index uses stride_up/stride_down from each block's own types (gguf_loader.hpp:1200-1219), the single-stride code gone; test_loader test_q2k_pair_sidecar_index pins block 3 / 52's records on the file's own offsets (up 3264, down 2016), verify passing, a tampered down_bytes refused |
| 4 | The 3 MTP topologies (7F row F2; NR13) | done - afedc6a4b: load() tells embedded / sidecar / none apart (gguf_loader.hpp:1046-1094); the sidecar loads (params_mtp counts, dense_mtp 0, 36 pairs, the decode read unchanged); test_loader test_topologies covers all three |
| 5 | Licence-key presence (ggml-org) and absence (Xylolabs/mag) (7F row F2; plan section 2) | done - afedc6a4b: every general.license* recorded as written (gguf_loader.hpp:1011-1017), describe() emits license:{present,keys}; 5ee242bb0: the license_kv knob; test_loader test_q2k_pair (present, the three keys as written) + test_license_absent (absent) |
| 6 | describe() Flash test vs 3F - all 3F geometry, block roles, per-block type map (7F row F2; 4F N0.2) | done - afedc6a4b: loader_test flash_describe() pins describe() against the plan's 3F at the real geometry (expert 11,698,176 B, routed 405.9 B, trunk within 1.5 B of the card's 422.1 B, K/V 7.20 GB, indexer 1.80 GB, GDP 65.9 MB, 215.6 GB of trunk experts) and the three per-block maps at those sizes; 1875 checks 0 failures, re-run first-hand |
| 7 | Identify mag's small BF16 output.weight (7F row F2; NR12; D-041) | done - afedc6a4b: UnresolvedTensor recorded (name/blk/kind/type/shape), warned on stderr, dropped from the mapped set, no part in the sizing, never refused (gguf_loader.hpp:1063-1090); 5ee242bb0: the tensor_overrides knob; test_loader test_mag_small_output_weight (identified, warned, rc 0, head bytes 0, trunk params down by 32768). Its role stays open as QF4 - the plan keeps it open and the identification needs the real file (F-G0) |
| 8 | Tests on nc-f1's fixtures (PLAN-nc-f2.md) | done - the MixedExpertTypes / FlashF2 tests ride geometry.flash() (nc-f1's 52-block Flash geometry at the tiny dimensions); the committed fixtures' bytes do not move (the writer's knobs default to no-op), re-verified first-hand |
| 9 | Base saguaro/q1-nc-f1; commits on the local branch, plain messages, no attribution lines; the manager pushes (PLAN-nc-f2.md) | done - base a7e09c9e3 (the F1 review) is an ancestor of HEAD, linear history; afedc6a4b / 5ee242bb0 / 08ce63142 + the report f1d1c5afe on saguaro/q1-nc-f2; named-path adds; no Co-Authored-By / Claude-Session / Assisted-by lines in the range; no push (the manager's job, 12-20) |

Every item the binding plan requires is done on the branch. The plan-adjacent items the report
discloses (the real file's trunk-only block_count, mag output.weight's role / QF4) are the
manager's / F-G0's per the plan's own split and the real file's absence, not F2's.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent from this worktree; no
runtime/engine/spec surface in the diff). tools/review_lint.py OK.