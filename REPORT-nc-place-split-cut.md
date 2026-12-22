# REPORT-nc-place-split-cut - the layer cut prices the pair split (int-nc-14 re-review R2)

Plan: PLAN-nc-place-split-cut.md. Base: saguaro/q1-int-nc-14 (b1de39fc1). CPU only; no GPU touched.

## What changed

The need-based cut (`cut_by_need`) priced every block unsplit - its whole dense + experts + state on its own
card - while `stage_need` books a paired card its blocks' own rows less their far rows plus its partner's far
rows (each part's upload rounding).  A plan that fits with the pair split could therefore be refused by a cut
that overpriced the cards' needs.

1. `models/nemochonk/model/nc_place.hpp` - `cut_by_need` takes an optional `paired` (per stage: the stage is in
   a pair split with its consecutive neighbour over a peer copy).  With `NcCosts::pair_split` on and `paired`
   given, the DP prices each paired card the way `stage_need` books it: own rows (`dense + experts + balance`
   less the range's `split_far`) plus the partner's far rows plus both upload roundings (`split_own_slack` on
   the owner, `split_far_slack` on the partner).  A paired card's need depends on its partner's range, so the
   DP now fills split pairs as one unit, enumerating the pair's inner cut (the single-card path is otherwise
   unchanged: same needs, same minimax objective, same tie-break).  `place()` reads the pairing before the cut
   (`pick_comm` over the consecutive cards - the hand-off depends on the cards, not the cut), so the balance
   route prices the split exactly where bind's split will move rows.  Without `paired` (or with the split off)
   the cut is bit-for-bit the old one.  `stage_need` is untouched - booked == bound stands (the `pair_split`
   test's "stage books X, bind holds X" check).
2. `models/nemochonk/tests/place_test.cpp` - new `need_cut_split()`, the plan's two cases on mangonel's 4
   stages (Nano's shape, blocks 18-21 carrying 80 MB of far rows each plus the two roundings, rooms 15.3 GB a
   card):
   - the old cut (unsplit pricing) is `[10,21,32]`; its worst stage (stage 2, holding block 21's far rows plus
     stage 1's partner far rows) books 15.481 GB - past the 15.3 GB room, refused;
   - the new cut (split-aware) is `[11,22,32]`; every stage books within its room (worst 15.241 GB), and
     `place()`'s own route (balance option, pairing read from the hand-offs) finds the same cut;
   - both agree where the split moves no rows (no `split_far`: the two cuts are equal).
   The test does not compile before the change (the `paired` parameter is new).

## Files

- `models/nemochonk/model/nc_place.hpp` (cut_by_need + place)
- `models/nemochonk/tests/place_test.cpp` (need_cut_split)

Commit: 09266dabf (code + test, as the repo pairs them).

## Tests run (CPU only) and results

- `nemochonk_place_test` (the plan's named module, built CPU-only in scratch/build, ran via
  `ctest -R "nemochonk_place_test|nemochonk_fixtures"`): **2/2 passed** (fixtures setup + the test); run
  directly: **125 checks, 0 failed** (was 112 before; the 13 new checks are need_cut_split's).  The existing
  `need_cut` minimax brute-force check still passes - the no-pairing path is unchanged.
- HIP syntax check (the brief's exact command, `tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`):
  **rc 0, compiles clean for gfx1201** (app 2/2, engines/qfn 264/264, ggml 56/56, models 34/34, runtime 14/14,
  scratch 6/6, src 192/192, tests 75/75, tools 2/2).
- `host_place_test` was **built** (it links the changed header; it is the other consumer of the placement) but
  **not run** - the plan names place_test only, and the run rule is to run only the plan's modules.

## GPU tests left to the manager

None added by this change - it is pure host-side placement arithmetic (no device code, no new GPU test).
Existing card-run modules that exercise the placement end to end, untouched by this diff, remain the manager's
to run if desired: `nemochonk_model_place_fake_test` is CPU/fake-card, but the real-card placement paths
(`host_place_test` on real facts, the 4 x T4 layout runs) are unchanged here.

## Open questions

- The cut prices the split only for pairs over a peer copy (`pick_comm == Peer`), matching `pair_partner` and
  bind's split; a pair without P2P keeps its rows home in both the cut and bind, so they stay consistent.
- `cut_by_bytes` (the no-balance route) still prices blocks unsplit, per the plan's scope ("the need-based
  cut"); with the balance option empty the host does not book state anyway, so the refusal the plan names does
  not arise on that route.  Left as found.
- The scenario's numbers (blocks 18-21, 80 MB, 15.3 GB rooms) are synthetic Nano-shape figures chosen so the
  two cuts straddle the room; they pin the behaviour, not a measured card shape.
- Task papers (this REPORT, the PLAN) stay untracked-at-merge per the repo tidy rule (tools/test_repo_tidy.py);
  committed on the task branch as this run's brief directs.