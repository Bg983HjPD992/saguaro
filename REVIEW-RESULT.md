VERDICT: MERGE

# REVIEW-RESULT nc-f1 - review of saguaro/q1-nc-f1 (git diff c6823bbd2..HEAD)

Scope: 4 files, +385/-3 - tools/nemochonk/geometry.py (+29), tools/nemochonk/test_fixtures.py (+107/-2),
models/nemochonk/tests/loader_test.cpp (+115/-1), REPORT-nc-f1.md (+134). Three code commits (5549d84d2,
91ef94291, 202f3704f) + the report (bb2503ab7); each touches exactly one named file, plain messages, no
attribution lines, no push (the manager's). Base c6823bbd2 (int-nc0's tip incl. its review) verified an
ancestor of HEAD; linear history.

## Findings

No correctness bugs, no weakened assertions, no out-of-scope work. The diff is purely additive:
FLASH_PARAMS + flash() (geometry.py:190-208), the Flash test class + one extended existing test
(test_fixtures.py:252-353 and :123 - the inversion loop gains flash(), its assertions unchanged), the
C++ flash_meta()/flash() + one main() call (loader_test.cpp:302-413, :445). No loader or writer code
changed, no serve/engines/src surface, no GPU source; serve/qfn_engine.py untouched. No locks, no
threads, no stdout interleaving (single-threaded tests; the C++ test prints once at the end). No paths
outside the repo, no secrets (the diff's only /opt|/tmp string hits are the report's prose).

Verified first-hand, CPU only, no GPU touched:

- The pattern: FLASH_PARAMS's hybrid_layer_pattern (geometry.py:199) parses, by parse_pattern's own
  regex, to exactly the 3F map - DSA at 3,7,11,15,19,23,27,32,36,40,44,48 (every one +MoE), dense at
  0,1,50,51, the 12 GDP-none at 2,6,10,14,18,22,26,31,35,39,43,47, the other 24 GDP+MoE, 92 contiguous
  sublayers, MTP blk.52 covering none. Run independently of the coder's scratch check.
- tools/nemochonk/test_fixtures.py: Ran 23 tests, OK, 2 skipped - the two pre-existing llama.cpp-
  dependent skips (test_fixtures.py:130,240; no llama.cpp checkout in scratch/). The 4 new Flash tests
  pass: the roles are read back from the written file via ref.geometry_from_gguf (never assumed), the
  named slice roles blk.0/3/6/48/52 pinned (test_fixtures.py:270-280), the per-block arrays (13 kv ones
  at the DSA list + blk.52, 4 ff at the dense blocks, 37 fe) and Flash's two config values round-trip
  through the rebuilt geometry (test_fixtures.py:282-303), the contiguous slice harness rides the
  52-block geometry (test_fixtures.py:305-325), and the 53-block forward + MTP head reach finite logits
  (test_fixtures.py:327-338).
- ctest nemochonk_loader_test: fresh CPU configure + build in scratch/build-ncf1-review (Ninja,
  Release, MAYA_BUILD_TESTS=ON; the test is one TU over the header-only nemochonk_ref/maya_artifact,
  built clean), ctest -R '^nemochonk_loader_test$' 2/2 (the nemochonk_fixtures setup + the test), the
  binary reports 1824 checks, 0 failures - the base's 1616 + the 208 the flash() adds (the 208 counted
  independently from the diff: 1+1+12+4+12+24+5 named/map + 52 sublayer-count + 92 sublayer + 5 tail).
- -ffp-contract=off (the plan's bar): the tree's global spelling rides on non-x86 hosts only
  (CMakeLists.txt:96-101, verified), so the test TU was compiled standalone with
  -ffp-contract=off -Wall -Wextra (0 warnings, rc 0) and run: 1824 checks, 0 failures. The C++ side is
  integer/metadata (decay_min -20 is read and compared, never computed) and the Python side numpy, so
  the flag cannot move an answer.
- ref.py really honours Flash's two config values, so the forward test exercises both paths: the decay
  clamp np.clip(gg, dmin, 0) at ref.py:216-218, the router's logit-space branch at ref.py:128-131, both
  read from the file (ref.py:27,42) - not literals.
- The C++ flash_meta's arrays match the writer's output key for key (loader_test.cpp:309-347 vs
  geometry.py:100-115: kv 13 ones at the DSA list + blk.52, ff 256 at 0,1,50,51, fe 96 at the 36 MoE +
  blk.52), and geometry_from_meta rebuilds the same 3F map the Python side pins from the file - the two
  languages agree block by block.
- The fixture: 1375 tensors, 28.9 MB written at test time (the report's figures), both name maps; the
  writer, the numpy reference and the loader all take the geometry as-is, as the report says.

Notes for the manager (correctly scoped out of F1; none is a review finding):

1. The block_count convention (report item 1): the real Flash GGUF carries trunk-only block_count 52;
   this tree counts the MTP block in (53). The fixture follows the tree's, so both existing readers take
   it unchanged; geometry_from_meta as it stands refuses a trunk-only file (it marks the last block MTP
   and requires DSA+MoE, gguf_loader.hpp:262-280). The real file's convention lands in F2's loader work
   (7F: "describe() Flash test vs 3F") - the manager's call there: teach the readers the real convention
   or convert at the boundary. F1's synthetic scope makes this correctly not F1's.
2. The non-contiguous real-file slice blk.0/3/6/48/52 belongs to F-G0 per the plan's own split
   (ref/PLAN-nemochonk.md 7G: that sliced layer set runs on mangonel's CPU against the real ggml-org
   file, ~10-20 h; the real files are not on this box and this plan is synthetic-only). The named roles
   are pinned on the fixture by the role-map test, and goldens.slice_model covers the contiguous case
   (test_fixtures.py:305-325); generalising slice_model to an arbitrary block list is F-G0's run's work.
3. HIP syntax check: this plan names no CUDA/HIP step, and the diff touches no GPU source - the .cu set
   is byte-identical to the base, where the int-nc0 review ran the check clean for gfx1201 (src/ 101 of
   101 + engines/qfn 82 of 82, 0 FAIL). Its toolchain paths (/data/llm/toolchains/...) sit outside this
   run's permitted area (this run's rules refuse and end on any path outside the worktree), so the
   check was not re-run here; there is nothing new in it to compile. Not required work left undone.
4. GPU tests: none run (this run's rule), none owed by this diff (GPU-free). The plan's future GPU/card
   work - F-G0's CPU parity run and the 7G Flash card round on mangonel, after Nano's G2/G3 pass - stands
   as the plan has it: the manager's, not F1's.

## Plan conformance

(binding: PLAN-nc-f1.md, which names ref/PLAN-nemochonk.md row F1 + 3F/4F)

| # | Required item | Status |
|---|---|---|
| 1 | The tiny-GGUF writer for the 52-block Flash geometry (PLAN-nc-f1.md; 7F row F1) | done - 5549d84d2: FLASH_PARAMS + flash() at geometry.py:190-208; the fixture rides the existing tiny.write, which takes the geometry as-is (no writer change needed); verified: the pattern parses to the 3F map, 1375 tensors / 28.9 MB written and read back |
| 2 | The block-role map test - the blk.0/3/6/48/52 roles, roles read from the file not the plan (PLAN-nc-f1.md; 7F row F1; 4F N0.1 row; 3F/4F "no job may assume 40 blocks") | done - 91ef94291 (the Python Flash class: the file-read-back roles, the counts 40/12/36/4/12, the 92 sublayers, the named roles, the per-block arrays, the two config values, the slice, the 53-block forward) + 202f3704f (the C++ side: geometry_from_meta from metadata, the same map block by block, 1824 checks 0 failures) |
| 3 | Synthetic fixtures only - no download, no /opt/llm (PLAN-nc-f1.md) | done - the fixtures are written to a temp dir at test time and removed; the diff carries no download; the 2 skips are the pre-existing llama.cpp-dependent ones, untouched by this diff |
| 4 | Tests pass with -ffp-contract=off (PLAN-nc-f1.md) | done, re-verified first-hand by this review: the standalone -ffp-contract=off -Wall -Wextra compile (0 warnings) + run, 1824 checks 0 failures; the tree's global spelling is non-x86-only (CMakeLists.txt:96-101), which the report states and the tree confirms |
| 5 | Base: saguaro/q1-int-nc0 after it lands (PLAN-nc-f1.md) | done - c6823bbd2 (int-nc0's tip incl. its review) is an ancestor of HEAD; linear history, three code commits + the report |
| 6 | Commits on the local branch, plain messages, no attribution lines; the manager pushes (PLAN-nc-f1.md) | done - each commit touches exactly one named file (named-path adds); no Co-Authored-By / Claude-Session / Assisted-by lines anywhere in the range; no push (the manager's job, 12-20) |

Every item the binding plan requires is done on the branch; the two plan-adjacent items the report
discloses (the real file's block_count convention for F2, the non-contiguous real-file slice for F-G0)
are F2's and F-G0's work per the plan's own split, not F1's.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent from this worktree; no
runtime/engine/spec surface in the diff).