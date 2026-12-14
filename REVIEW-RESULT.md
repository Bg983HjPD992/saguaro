# REVIEW-RESULT - p40-sweep-disk-check (issue #4 follow-up, 1.3.10)

**VERDICT: FIX-FIRST** - one real correctness bug in the new validation/arithmetic (a leading-zero
`DISK_MARGIN` / `--need-gb` is read as octal by bash: silently under-sizes the disk gate, or crashes it
with a confusing `NEED: unbound variable`). The fix is one word (`10#`) plus a test. The core change -
sizing the gate to ONE arm's session folder instead of every arm's - is correct, well-reasoned, and I
reproduced every number in the report off-card. Everything else below is a nit or an informational note.

Reviewed `git diff 482bf006e05f4410fa4501245d7d1528f2b0156d..HEAD` (3 commits: 46bc90041c p40_sweep.sh,
ef2d4e850e test_p40_sweep_disk.py, ea8f62cc03 REPORT) read-only against PLAN-p40-sweep-disk-check.md and
REPORT-p40-sweep-disk-check.md. No code edited; REVIEW-RESULT.md is the only file written.

---

## What the change does (and why the core is sound)

The old disk gate sized `need = TOTAL x PER_SESSION` - every arm's session folder at once. The sweep's own
cleanup makes that state unreachable, so the gate refused a legitimate run (the reporter's 90-run x 4.3 GB =
388 GB plan against 380 GB free). The fix sizes `need = PER_SESSION x DISK_MARGIN` (default 3) - one arm's
folder plus a margin - and adds `--need-gb` / `NEED_GB=` (override) and `DISK_MARGIN=` (multiplier), both
validated, plus a `--dry-run` print of the need.

I verified the load-bearing claim myself - **two arms' session folders never coexist**:

- the sweep loop is strictly sequential (tools/card_tests/p40_sweep.sh:1455-1476, no `&`, no backgrounding);
- `run_one` removes its own folder after the server is stopped (`rm -rf "$sess"` at :1408, after `cleanup`
  :1402 + `sleep 5` :1404); `warm_run` does the same (:1441);
- `finish()` is wired to EXIT/INT/TERM (:1111-1113) and ends with `sessions_cleanup_all` (:1109, :1022-1029),
  so an interrupted run leaves none either.

So the true concurrent peak is one arm's folder, and dropping `TOTAL` from the multiplier is correct. The
`--dry-run` demonstration reproduces the report exactly (I re-ran it off-card under scratch/): a 4.3 GB sparse
stand-in prints `needs 12900000000 bytes ... (one arm's session folder: 4300000000 bytes, ... x 3 margin)`,
`--need-gb 50` prints `53687091200 bytes ... (--need-gb override)`, `DISK_MARGIN=x` is refused rc 1, and
`--dry-run` creates nothing (the cache `--out` stayed empty). The default list here is 13 switches + NOISE,
5 pairs = 140 runs, where the old gate would have asked 140 x 4.3 GB = 602 GB - matching the report.

---

## Findings by severity

### 1. [FIX-FIRST / correctness] Leading-zero `DISK_MARGIN` / `--need-gb` is read as OCTAL - silent under-size, or a crash

tools/card_tests/p40_sweep.sh:927 and :929 validate with `case "$VAR" in (*[!0-9]*|"")`, which accepts any
all-digit string - including leading-zero ones. The arithmetic at :930 (`NEED=$(( NEED_GB * 1024 * 1024 * 1024 ))`)
and :933 (`NEED=$(( PER_SESSION * DISK_MARGIN ))`) then lets bash apply its octal rule to leading zeros.
Reproduced against the shipped script:

- `DISK_MARGIN=010` (operator means 10) -> `needs 34400000000` = 4.3 GB x **8**, not x 10. Silent under-size.
- `--need-gb 050` (operator means 50) -> `42949672960` = **40 GiB**, not 50 GiB. The explicit override is
  silently reduced by 20%.
- `--need-gb 08` / `DISK_MARGIN=08` (or `09`) -> pass validation, then `line 930/933: 08: value too great for
  base`, `NEED` is left unset, and the script dies `line 932/935: NEED: unbound variable` (rc 1) - after the
  first `disk:` line (:936) has already printed, so the operator sees a half-written message and a cryptic
  unbound-variable error instead of the intended `--need-gb wants a whole number` refusal.

Why this is the blocker: this change IS the disk-safety gate, and the bug's failure direction is the dangerous
one - the gate silently requiring LESS than the operator asked for (the 12-02 incident was the gate's whole
reason to exist). It is also newly introduced code, it is not covered by any test (the suite uses `5`, `50`,
`x`, `abc` - no leading zeros), and the fix is trivial. Verified fix: force base 10 at :930 and :933
(`$(( 10#$NEED_GB * 1024 * 1024 * 1024 ))`, `$(( PER_SESSION * 10#$DISK_MARGIN ))`) - `10#08`=8, `10#010`=10,
`10#050`=50, `10#0`=0, all rc 0 - or reject a leading zero in the :927/:929 validation. Add a leading-zero
case to test_p40_sweep_disk.py (e.g. `DISK_MARGIN=010` -> x10, `--need-gb 08` refused or read as 8) so the
gap stays closed.

### 2. [NIT / documentation] The `DISK_MARGIN=3` justification is internally inconsistent

The header (tools/card_tests/p40_sweep.sh:150-152) and the gate comment (:917-919), and REPORT:40-44, justify
the default margin of 3 as covering "up to `len(CONTEXTS)+4` conversations - the warm-up, each context, the
three identity probes - each up to a slot's size". But `len(CONTEXTS)+4` is at least 5 for any non-empty
`CONTEXTS` (the default `0 8192 30720` makes it 7), so a margin of 3 cannot cover 5-7 full-slot conversations.
The margin is safe in practice for a different reason the comment does not state: only the LARGEST context
approaches a full slot (the warm-up, the short `ctx0`, and the 32-token probes write far less), so one arm's
folder is roughly 1.3x the biggest file, not 7x - and 3x is then comfortable. As written, the justification
overstates what the margin covers and contradicts the number 3. Either scale the default with the conversation
count, or correct the wording to "only the largest context approaches a full slot; the rest are much smaller".
Mitigating: the report itself flags `DISK_MARGIN=3` as "a judgement, not a measurement" (REPORT:99-102, open
question 1) and `--need-gb` is the operator's escape, so this is a wording/robustness nit, not a new
under-sizing path. (The residual under-sizing risk - the config's session folder not containing a conversation
as large as the sweep's largest context - is a property of `session_size_estimate`, unchanged by this fix.)

### 3. [NIT / robustness] `DISK_MARGIN=0` or `--need-gb 0` silently disables the gate

The :927/:929 validation accepts `0` (all digits), so `NEED` becomes 0 (:930/:933) and `space_gate`'s
`[ "$avail" -lt "$need" ]` (:824) is never true (free space is non-negative) - the check always passes with no
warning. A deliberate `DISK_MARGIN=0` / `--need-gb 0` therefore turns off the disk safety check. Low severity
(it takes a deliberate act), but for a gate whose purpose is to never be bypassed unknowingly, requiring `>= 1`
would be safer. (Related, unreachable in practice: an absurdly large `--need-gb` overflows bash's 64-bit
arithmetic to a negative `NEED` - `99999999999` GB gave `-3306282043331051520` - which also always passes;
there is no upper bound on either knob.)

### 4. [INFO] The new `disk:` block is a visible stdout addition on every non-dry run

tools/card_tests/p40_sweep.sh:936-937 print two new lines ("disk: the sweep keeps ONE arm's session folder ...
needs N bytes under ...") unconditionally, in the normal path too - operators who never use the new knobs will
now see them. Intended and harmless, but worth noting for anyone diffing or parsing script output. The first
line (:936) prints before `mkdir -p "$DIR"` (:939), so a `mkdir` failure shows "needs N under $OUT" then
"FAIL: cannot write $OUT" - cosmetic. **No interleaving concern:** the two `printf`s are consecutive and run
before any server is started (the disk block :910-940 precedes the card guard :942+ and the loop :1455+), so
the main script is the only stdout writer at that point.

---

## Checks that passed (no finding)

- **The plan's named off-card test, run CPU-only:** `/opt/llm/saguaro/.venv/bin/python
  tools/test_p40_sweep_disk.py` -> **18 tests OK** (was 13), 1.7 s, no card, no server, no model (the
  `--dry-run` exits before the card guard). The five new sizing tests (test_p40_sweep_disk.py:220-250) genuinely
  exercise the change - they drive `--dry-run` and assert the computed need, the `DISK_MARGIN=` multiplier, the
  `--need-gb` override, the 20 GB fallback x 3, and both bad-number refusals - and
  test_the_end_print_and_the_gate_call_are_in_the_script (:205-209) now pins `space_gate "$DIR" "$NEED" "$WHY"`
  and the absence of `TOTAL * PER_SESSION`. The only gap is the leading-zero case (finding 1).
- **Generated file:** serve/qfn_engine.py is NOT in the diff (the change is 3 files: p40_sweep.sh,
  test_p40_sweep_disk.py, REPORT-p40-sweep-disk-check.md). The edit is host-side bash in the sweep's pre-flight;
  it touches no engine, kernel or card path, so the source+generator rule does not apply and nothing was
  regenerated.
- **Behaviour with the feature "off":** there is no feature flag - the disk gate is always on. The change is
  confined to the disk gate and the two new opt-in knobs (`--need-gb`, `DISK_MARGIN`); for an operator who uses
  neither, the only differences are the intended re-sizing (`TOTAL x folder` -> `3 x folder`), the two new
  `disk:` lines, and the `WHY` wording. No unrelated code path is touched (the diff is surgical; the only
  structural move is `[ "$DRY" = 1 ] && exit 0`, :938, which moved from before to after the disk block so
  `--dry-run` now shows the need - and it still exits before `mkdir`/`space_gate`/the card guard).
- **Locks / threads / stdout:** no lock, no thread, no background process is introduced; the disk gate is
  sequential bash plus one read-only Python subprocess (`session_size_estimate`). See finding 4 for the stdout
  note; there is no interleaving.
- **Paths / secrets:** the change adds no absolute path and no secret. The script's only interpreter default is
  the house `/opt/llm/saguaro/.venv/bin/python` (:202). The tests write only under `scratch/` (ROOT/scratch,
  test_p40_sweep_disk.py:35) and, being `--dry-run`, create nothing else (I confirmed the `--out` cache stayed
  empty). `write_cfg` still strips `api_key` from the test copy (:1202).
- **Sibling sweep modules (not run - not the plan's named module):** I confirmed the report's static claim by
  reading them. Neither test_p40_sweep_report.py nor test_p40_sweep_split.py asserts any disk sizing, and their
  `--dry-run` tests (test_p40_sweep_split.py:286-307) check only returncode and `assertIn`/`assertNotIn`
  substrings that the two added `disk:` lines cannot disturb (nor does any new line contain "a SPLIT"), so the
  change cannot break them. Their fake configs name no session folder, so the gate's 20 GB fallback applies and
  `session_size_estimate` exits cleanly. The report's decision not to run them is sound.
- **Report accuracy:** the before/after table (388 GB -> 12.9 GB, REPORT:56-59), the 602 GB old-gate figure for
  the 140-run default list, the 20 GiB x 3 = 64424509440-byte fallback, and both bad-number refusals all
  reproduce. The report's "388/4.3 = 90 runs" reconstruction is transparently labelled as such (REPORT:61-62).

---

## GPU tests owed

None. The change is host-side bash in the sweep's pre-flight; it touches no engine, kernel or card path, and
nothing in it can only be verified on a card. This review ran no GPU command of any kind (no CUDA/HIP binary, no
engine, no nvidia-smi): the plan's named test module is `--dry-run`/CPU-only, and my demo used a sparse
stand-in file and `--dry-run`. The sweep's own card runs (the next window's sweep) will exercise the gate for
real when the manager runs one.

---

REVIEW-RESULT.md the only file written and committed (force-added past the shared info/exclude that names it at
line 42, the house way); no code edited; no GPU; no sub-agents; no questions asked; relative paths only; no cd;
no git stash; no git add -A; scratch under scratch/; no attribution trailers.