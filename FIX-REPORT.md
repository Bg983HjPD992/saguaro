# FIX-REPORT - p40-sweep-disk-check (fixes for REVIEW-RESULT.md, issue #4 follow-up, 1.3.10)

One FIX-FIRST finding and three nits/info notes in the review. Fixed: finding 1 (the octal bug), nit 2
(the margin justification wording), nit 3 (zero silently disabling the gate). Not fixed: nit 3's related
overflow sub-note and finding 4 (INFO) - reasons below. No GPU command of any kind was run (no CUDA/HIP
binary, no engine, no nvidia-smi): everything here is host-side bash plus the plan's named CPU-only test.

## Finding 1 [FIX-FIRST / correctness] - leading-zero DISK_MARGIN / --need-gb read as OCTAL - FIXED

Commit b16fc1f880.

- `tools/card_tests/p40_sweep.sh`: the two arithmetic sites now force base 10 -
  `NEED=$(( 10#$NEED_GB * 1024 * 1024 * 1024 ))` and `NEED=$(( PER_SESSION * 10#$DISK_MARGIN ))` (the
  review's own suggested fix). Verified against the shipped script with `--dry-run`:
  `DISK_MARGIN=010` -> x10 (was silently x8), `DISK_MARGIN=08` -> x8 (was "value too great for base" then
  `NEED: unbound variable`), `--need-gb 050` -> 53687091200 bytes = 50 GiB (was silently 40 GiB),
  `--need-gb 08` -> 8589934592 bytes = 8 GiB (was the crash).
- `tools/test_p40_sweep_disk.py`: one new `--dry-run`-driven test,
  `test_leading_zero_margin_and_need_gb_are_read_as_decimal_not_octal`, covering all four cases above
  (the suite previously used 5/50/x/abc - no leading zero anywhere).

## Nit 2 [documentation] - the DISK_MARGIN=3 justification contradicted the number - FIXED

Commit e9911b01d5 (comment/doc-only).

The old wording (header, gate comment, REPORT) claimed the margin covers up to `len(CONTEXTS)+4`
conversations "each up to a slot's size" - at least 5, 7 by default, which a margin of 3 cannot cover. The
corrected wording states the reason the margin IS safe: only the largest context approaches a full slot (the
warm-up, the short contexts and the 32-token probes write far less), so one arm's folder is usually well
under 3x its biggest file, and the margin then also covers the run's logs. Changed in three places:

- `tools/card_tests/p40_sweep.sh` header ("What it touches", the DISK_MARGIN parenthetical);
- `tools/card_tests/p40_sweep.sh` gate comment block (and it now also notes both knobs must be >= 1);
- `REPORT-p40-sweep-disk-check.md`: the fix section item 1, and open question 1 (same overstatement,
  corrected for consistency - the review did not name it, but it repeats the claim).

The review's alternative (scale the default with the conversation count) was NOT taken: the review itself
says the wording fix is sufficient, the margin is a judgement the report already flags, and `--need-gb` is
the operator's escape.

## Nit 3 [robustness] - DISK_MARGIN=0 / --need-gb 0 silently disabled the gate - FIXED

Commit a977f904cd.

- `tools/card_tests/p40_sweep.sh`: after the whole-number validation, both knobs now also require >= 1
  (`DISK_MARGIN wants 1 or more (0 would disable the disk gate)` / `--need-gb wants 1 or more GB ...`,
  rc 1), so a deliberate zero is refused instead of making NEED 0 and `space_gate`'s `avail -lt need` never
  true.
- `tools/test_p40_sweep_disk.py`: one new test, `test_zero_margin_and_need_gb_are_refused_not_silently_off`,
  driving both refusals through `--dry-run`.

NOT fixed within finding 3: the related absurd-upper-bound overflow (an astronomically large `--need-gb`,
e.g. 99999999999, wrapping bash's 64-bit arithmetic to a negative NEED, which also always passes). The
review rates it "related, unreachable in practice" and informational; reaching it needs an exabyte-scale GB
value the operator would have to type deliberately, and the review's own fix list for this finding is the
>= 1 guard. Left as-is deliberately.

## Finding 4 [INFO] - the disk: block prints on every non-dry run - NOT CHANGED (intended)

The review itself marks this "intended and harmless": the two lines tell every operator what the always-on
gate computed, before any server starts, with no interleaving. The cosmetic mkdir-ordering note (the "needs
N under $OUT" line prints before `mkdir -p`) is likewise cosmetic per the review. No change; recorded here
so the manager knows it was read and decided, not missed.

## Tests run (CPU-only, no card, one at a time, the plan's named module only)

- `bash -n tools/card_tests/p40_sweep.sh` - clean after each edit.
- `tools/test_p40_sweep_disk.py` - the plan's named off-card module, re-run after each fix:
  - after finding 1: **19 tests OK** (was 18, +1 leading-zero test);
  - after nit 3: **20 tests OK** (+1 zero-refusal test);
  - after nit 2 (comment-only): **20 tests OK**.
- The review's reproduced demo cases (DISK_MARGIN=010/08, --need-gb 050/08 via `--dry-run`, scratch stand-in
  config under scratch/octal-fix/) - all four behave as the review's verified fix predicted.
- NOT run (not the plan's named module): `tools/test_p40_sweep_report.py`, `tools/test_p40_sweep_split.py` -
  unchanged since the review, which confirmed statically they assert no disk sizing.

## GPU tests owed

None. All three fixes are host-side bash in the sweep's pre-flight (two `10#` tokens, two >= 1 guards,
comment text); they touch no engine, kernel or card path, and nothing in them can only be verified on a
card. The sweep's own card runs exercise the gate for real when the manager runs one.

## Commits (this run)

- b16fc1f880 - finding 1 (10# at both arithmetic sites + leading-zero test; 19 tests OK)
- a977f904cd - nit 3 (both knobs require >= 1 + zero-refusal test; 20 tests OK)
- e9911b01d5 - nit 2 (margin justification wording: header, gate comment, REPORT incl. open question 1)
- (this file, force-added past the shared info/exclude that names FIX-REPORT.md, the house way)

Constraints kept: no GPU, no sub-agents, relative paths only, no cd, no git stash, no git add -A, scratch
only under scratch/, no attribution trailers.