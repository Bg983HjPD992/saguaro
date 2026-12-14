# REVIEW-RESULT - p40-sweep-disk-check (issue #4 follow-up, 1.3.10) - re-review after fixes

**VERDICT: MERGE-WITH-NITS** - the one FIX-FIRST blocker of the prior review (a leading-zero `DISK_MARGIN` /
`--need-gb` read as octal, silently under-sizing the disk-safety gate) is FIXED and I re-verified it off-card,
and both actionable nits (the `DISK_MARGIN=3` justification, and `0` silently disabling the gate) are fixed too.
What remains is one low-severity robustness nit (neither new knob has an upper bound: an exabyte-scale
`--need-gb` wraps bash's 64-bit `NEED` to a negative number and `space_gate` then always passes - unreachable
without a deliberate 10+ digit value, and left as-is deliberately by the coder) and one INFO note (the two new
`disk:` lines print on every non-dry run - intended). Nothing blocks the merge.

This is a re-review. I reviewed `git diff 482bf006e05f4410fa4501245d7d1528f2b0156d..HEAD` (8 commits: the
original 46bc90041c p40_sweep.sh, ef2d4e850e test_p40_sweep_disk.py, ea8f62cc03 REPORT; the prior review
8e3479b968; and the four fix/report commits b16fc1f880 octal, a977f904cd zero-refusal, e9911b01d5 margin
wording, 1fcc2b5d5c FIX-REPORT.md) read-only against PLAN-p40-sweep-disk-check.md, REPORT-p40-sweep-disk-check.md
and FIX-REPORT.md. No code edited; REVIEW-RESULT.md is the only file written. No GPU command of any kind was run.

---

## The prior review's findings, re-verified against the shipped code

### 1. [FIX-FIRST / correctness] Leading-zero `DISK_MARGIN` / `--need-gb` read as OCTAL - FIXED, verified

The fix (b16fc1f880) forces base 10 at every arithmetic site that consumes the two knobs - `tools/card_tests/
p40_sweep.sh:939` (`NEED=$(( 10#$NEED_GB * 1024 * 1024 * 1024 ))`) and `:942` (`NEED=$(( PER_SESSION *
10#$DISK_MARGIN ))`) - and at the two new `>= 1` validation sites `:931` and `:936`. I reproduced all four
prior-review cases against the shipped script through `--dry-run` (a 4.3 GB sparse stand-in save under
scratch/, logical size 4300000000, which `session_size_estimate` reads via `os.path.getsize`):

| input | before the fix | now (verified) |
|---|---|---|
| `DISK_MARGIN=010` | x8 (octal), `needs 34400000000` | x10, `needs 43000000000` |
| `DISK_MARGIN=08` | "value too great for base" then `NEED: unbound variable` | x8, `needs 34400000000` |
| `--need-gb 050` | 40 GiB (octal), `42949672960` | 50 GiB, `53687091200` |
| `--need-gb 08` | the same crash | 8 GiB, `8589934592` |

The dangerous direction (a silent UNDER-size of the gate) is gone. A new test,
`test_leading_zero_margin_and_need_gb_are_read_as_decimal_not_octal` (tools/test_p40_sweep_disk.py:244-253),
drives all four cases through `--dry-run` and asserts the decimal figures, so the gap stays closed. The
validation is also now total: `case "$VAR" in (*[!0-9]*|"")` (:930, :935) rejects any non-digit (whitespace,
sign, decimal point, empty) and the `>= 1` guards reject `0`, `00`, etc. I confirmed `DISK_MARGIN=-1` and
`--need-gb 1.5` are both refused rc 1.

### 2. [NIT / robustness] `DISK_MARGIN=0` / `--need-gb 0` silently disabling the gate - FIXED, verified

The fix (a977f904cd) adds a `>= 1` requirement after the whole-number check: `:931-933` (DISK_MARGIN) and
`:936-938` (NEED_GB), each with a named message and rc 1, so a deliberate zero is refused instead of making
`NEED` 0 and `space_gate`'s `[ "$avail" -lt "$need" ]` (:826) never true. Verified: `DISK_MARGIN=0` and
`--need-gb 0` both print the named refusal and exit rc 1. New test
`test_zero_margin_and_need_gb_are_refused_not_silently_off` (test_p40_sweep_disk.py:263-271) drives both.
The related absurd-upper-bound overflow is NOT fixed here - see the nit below; that is a deliberate, documented
decision (FIX-REPORT.md:52-56), not an oversight.

### 3. [NIT / documentation] The `DISK_MARGIN=3` justification - FIXED, verified

The fix (e9911b01d5, comment/doc-only) corrects the overstatement in all three places. The header
(p40_sweep.sh:148-153) and the gate comment (:919-922) now say the margin is safe because *only the largest
context approaches a full slot* - the warm-up, the short contexts and the 32-token probes write far less - so
one arm's folder is usually well under 3x its biggest file, and the margin then also covers the run's logs;
REPORT-p40-sweep-disk-check.md's fix section (:40-45) and open question 1 (:100-103) carry the same corrected
wording. The contradiction with the number 3 (the old text implied the margin covered `len(CONTEXTS)+4` >= 5
full-slot conversations) is gone. The prior review's alternative (scale the default with the conversation
count) was not taken, which is fine: the review itself said the wording fix suffices, the report already flags
the margin as a judgement, and `--need-gb` is the operator's escape.

---

## Remaining findings (none block the merge)

### NIT / robustness (low) - neither knob has an upper bound; an absurd value still bypasses the gate

`tools/card_tests/p40_sweep.sh:934-944`. The `>= 1` guards bound the knobs from below only. An exabyte-scale
`--need-gb` passes validation (the GB figure itself is a fine integer) and then `:939`
(`10#$NEED_GB * 1024 * 1024 * 1024`) overflows bash's 64-bit signed arithmetic to a negative `NEED`, which
`space_gate`'s `[ "$avail" -lt "$need" ]` (:826) never trips - the gate always passes. Reproduced:
`--need-gb 99999999999` prints `needs -3306282043331051520 bytes`. The same applies to `DISK_MARGIN` at :942
(a 10-digit margin over a multi-GB folder). This is the prior review's "related, unreachable in practice"
sub-note, and FIX-REPORT.md:52-56 leaves it deliberately: reaching it takes a value the operator would have to
type on purpose (overflow needs `NEED_GB > 2^33`, ~8.6 exabytes, i.e. 10+ digits), and the prior review's own
fix list for that finding was the `>= 1` guard, which was implemented. I agree it is not worth blocking on, but
flagging it so it is on the record: a one-line upper bound (e.g. refuse `--need-gb` above 1000000 GB = 1 PB,
far beyond any real save) or a post-multiplication wrap check (`[ "$NEED" -lt "$(( 10#$NEED_GB ))" ]` -> refuse)
would close it completely if the manager ever wants belt-and-suspenders. Severity: low, non-blocking.

### INFO - the two `disk:` lines print on every non-dry run

`tools/card_tests/p40_sweep.sh:945-946` print unconditionally (normal path included), so operators who never
touch the new knobs now see "disk: the sweep keeps ONE arm's session folder ... needs N bytes under ...".
Intended and harmless - it is the always-on gate telling the operator what it computed, before any server
starts. The first line prints before `mkdir -p "$DIR"` (:948), so a `mkdir` failure shows "needs N under $OUT"
then "FAIL: cannot write $OUT" - cosmetic ordering only. **No stdout interleaving concern:** the two `printf`s
are consecutive and run before the card guard (:951+) and the sweep loop (:1464+), when the main script is the
only writer; no lock, thread or background process is involved (the gate is sequential bash plus one read-only
Python subprocess, `session_size_estimate`). No caller in the repo parses the script's stdout in a way these
lines could disturb (the only executors are the three test modules; the two siblings assert no disk output -
see below).

---

## Checks that passed (no finding)

- **The plan's named off-card test, run CPU-only:** `/opt/llm/saguaro/.venv/bin/python
  tools/test_p40_sweep_disk.py` -> **20 tests OK** (was 18 at the prior review, +1 leading-zero, +1
  zero-refusal), 2.8 s, no card, no server, no model (every `--dry-run` exits at :947, before the card guard at
  :951+). The new sizing tests genuinely exercise the change - they drive `--dry-run` and assert the computed
  need, the `DISK_MARGIN=` multiplier, the `--need-gb` override, the 20 GB fallback x 3, both bad-number
  refusals, both zero refusals, and all four leading-zero figures (test_p40_sweep_disk.py:212-271); none is
  vacuous - each pins a number only the new code produces. `test_the_end_print_and_the_gate_call_are_in_the_
  script` (:205-209) pins `space_gate "$DIR" "$NEED" "$WHY"` and the absence of `TOTAL * PER_SESSION`.
- **The load-bearing claim re-verified at current line numbers - two arms' session folders never coexist:** the
  sweep loop is strictly sequential (p40_sweep.sh:1464-1485, no `&`, no backgrounding); `run_one` removes its
  own folder the moment its server is stopped (`cleanup` :1411, `rm -f serve.pid` :1412, `sleep 5` :1413,
  `rm -rf "$sess"` :1417) and `warm_run` does the same (:1447-1450); `finish()` is wired to EXIT/INT/TERM
  (:1120-1122) and ends with `sessions_cleanup_all` (:1031-1038, `rm -rf "$DIR"/sessions.*`). So the true
  concurrent peak is one arm's folder and dropping `TOTAL` from the multiplier is correct.
- **Report accuracy - every figure reproduces off-card:** the 4.3 GB stand-in prints `needs 12900000000 bytes`
  (= 4300000000 x 3, REPORT:60); the default list is 13 switches + NOISE, 5 pairs = **140 runs**, where the old
  gate would have asked 140 x 4.3 GB = 602 GB (REPORT:64-66); the `{}`-config fallback prints `64424509440`
  (= 20 GiB x 3, REPORT:86-87); `--need-gb 50` prints `53687091200`; and `DISK_MARGIN=x` / `--need-gb abc` /
  `DISK_MARGIN=0` / `--need-gb 0` are all refused rc 1. `--dry-run` creates nothing (the `--out` folder was
  never made) and `scratch/` is gitignored.
- **Generated file:** serve/qfn_engine.py is NOT in the diff. The full range touches 5 files - p40_sweep.sh,
  test_p40_sweep_disk.py, REPORT-p40-sweep-disk-check.md, FIX-REPORT.md, REVIEW-RESULT.md - all host-side bash,
  tests and docs. The change touches no engine, kernel or card path, so the source+generator rule does not apply
  and nothing was regenerated.
- **Behaviour with the feature "off":** there is no feature flag - the disk gate is always on. For an operator
  who uses neither new knob, the only differences are the intended re-sizing (`TOTAL x folder` -> `3 x folder`),
  the two `disk:` lines, and the `WHY` wording; no unrelated code path is touched. The diff is surgical (the gate
  block, the header's usage list and "What it touches" paragraph, two variable defaults at :219-220, one arg-parse
  line at :231). The only structural move is `[ "$DRY" = 1 ] && exit 0` (:947), which moved from before to after
  the disk block so `--dry-run` now shows the need - and it still exits before `mkdir` (:948), `space_gate` (:949)
  and the card guard (:951+). The fix commits are correspondingly small (b16fc1f880: 2 arithmetic lines;
  a977f904cd: 2 guards; e9911b01d5: comments only).
- **Locks / threads / stdout:** no lock, no thread, no background process introduced; the gate is sequential bash
  plus one read-only Python subprocess. See the INFO note for the stdout observation; there is no interleaving.
- **Paths / secrets:** the change adds no absolute path and no secret. The script's only interpreter default is
  the house `/opt/llm/saguaro/.venv/bin/python` (:204). The tests write only under `scratch/` (ROOT/scratch,
  test_p40_sweep_disk.py:35, gitignored) and, being `--dry-run`, create nothing else. `write_cfg` still strips
  `api_key` from the test copy (:1211).
- **Sibling sweep modules (not run - not the plan's named module; confirmed by reading):** neither
  test_p40_sweep_report.py nor test_p40_sweep_split.py references any disk sizing (no `TOTAL * PER_SESSION`,
  `space_gate`, `DISK_MARGIN`, `NEED_GB`, `needs N`), and the split module's `--dry-run` tests
  (test_p40_sweep_split.py:286-307) assert only returncode plus substrings ("the Qwen4/Flash-Next list",
  "switches: N + NOISE", "a SPLIT" present/absent, the cards line) that the two new `disk:` lines cannot contain.
  Their fake configs name no session folder, so the 20 GB fallback applies and `--dry-run` still exits rc 0. The
  report's "not run, checked statically" decision is sound.
- **`bash -n`:** clean (asserted inside the module by test_sweep_script_is_bash_clean).

---

## GPU tests owed

None. The change and all three fixes are host-side bash in the sweep's pre-flight (two `10#` tokens, two `>= 1`
guards, comment text); they touch no engine, kernel or card path, and nothing in them can only be verified on a
card. This review ran no GPU command of any kind (no CUDA/HIP binary, no engine, no nvidia-smi): the plan's named
test module is `--dry-run`/CPU-only and my reproductions used a sparse stand-in file and `--dry-run`, which exits
before the card guard. The sweep's own card runs (the next window's sweep) will exercise the gate for real when
the manager runs one.

---

REVIEW-RESULT.md the only file written and committed (force-added past the shared info/exclude that names it, the
house way); no code edited; no GPU; no sub-agents; no questions asked; relative paths only; no cd; no git stash;
no git add -A; scratch under scratch/; no attribution trailers.