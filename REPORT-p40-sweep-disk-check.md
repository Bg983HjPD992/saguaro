# REPORT-p40-sweep-disk-check (issue #4 follow-up, 1.3.10)

Plan: PLAN-p40-sweep-disk-check.md. Base: saguaro/q1-int-1310b. No card time, no GPU command of any kind
(no engine, no CUDA/HIP binary, no nvidia-smi); everything below ran off-card in this worktree.

## The problem

`tools/card_tests/p40_sweep.sh`'s disk check refused a 15-pair run asking for 388 GB against 380 GB free,
sized from the largest save (4.3 GB) times the run count.

## How the need was sized (before)

The gate (the block after "the plan", before the card guard) computed:

    need = TOTAL x per-arm-session-folder-estimate
    TOTAL = (switches + 1 NOISE) x 2 x PAIRS
    estimate = the config's own session folder's biggest single file (session_size_estimate),
               20 GB when the config names no readable session folder

so the reporter's 90-run plan asked 90 x 4.3 GB = 388 GB and was stopped 8 GB short. The estimate itself was
sound - it reads the config's real session folder - but the multiplier was not: the check demanded the worst
case "EVERY arm's session folder at once", a case the script's own cleanup is built to never reach.

## What the sweep actually keeps on disk at once (verified in the code)

- `run_one` removes the arm's own `sessions.*` folder (`rm -rf "$sess"`) the moment that arm's server is
  stopped (cleanup, serve.pid gone, 5 s settle), and `warm_run` does the same for its throwaway pass.
- The sweep loop is strictly sequential: one server, one session folder, at a time.
- `finish()` - wired to EXIT, INT and TERM - runs `sessions_cleanup_all`, which removes every remaining
  `sessions.*` folder, so an interrupted run (Ctrl-C included) leaves none either.
- What stays: the logs, the test configs and `runs.jsonl` (small), and the run's folder byte count is printed
  at the end.

So the true concurrent peak is ONE arm's session folder. (Pinned by the module's existing tests:
`test_sessions_cleanup_all_keeps_logs_and_report`, `test_ctrl_c_trap_removes_every_session_folder`,
`test_traps_are_wired_and_the_old_mmin_line_is_gone`.)

## The fix (tools/card_tests/p40_sweep.sh)

1. **Sizing**: `need = per-arm-folder-estimate x DISK_MARGIN`, default `DISK_MARGIN=3`. The estimate is
   unchanged (the config's session folder's biggest single file; 20 GB fallback). The arm does write up to
   `len(CONTEXTS)+4` conversations (the warm-up, each measured context, the three identity probes), but only
   the largest context approaches a full slot - the warm-up, the short contexts and the 32-token probes write
   far less - so one arm's folder is usually well under 3x its biggest file, and the margin then also covers
   the run's logs. The old `TOTAL * PER_SESSION` line is gone; the gate-call test now asserts its absence.
2. **Override**: `--need-gb GB` (or `NEED_GB=` env) replaces the whole computed number; `DISK_MARGIN=` changes
   the multiplier. Both are validated (a non-whole-number value is refused with a named message, rc 1) rather
   than trusted into the arithmetic.
3. **--dry-run demonstration**: the disk block now runs before the dry-run exit, so `--dry-run` prints the
   need ("needs N bytes under <out> (<why>)") with no card, no llama-swap and nothing started. The header's
   usage list and the "What it touches" paragraph document the sizing, the margin and the override.
4. `space_gate` itself is unchanged (one STOP line naming free bytes, need and why), and the run still ends by
   printing its folder's byte count.

## Before/after for the reporter's case

| | need | vs 380 GB free |
|---|---|---|
| before | TOTAL x 4.3 GB = 90 x 4.3 GB = **388 GB** (the run's plan: 90 runs) | STOP - 8 GB short |
| after  | 4.3 GB x DISK_MARGIN 3 = **12.9 GB** | passes with ~367 GB to spare |

(388/4.3 = 90 runs, i.e. TOTAL = 90; the issue does not record the switch/pair split that produced it, and
the fix does not depend on it - any plan's need is now one folder x the margin.) The dry-run demo on this
box, with a 4.3 GB sparse stand-in save and the default Flash-Next list (13 switches + NOISE, 5 pairs,
140 runs - where the OLD gate would have asked 140 x 4.3 GB = 602 GB): the new gate prints
`needs 12900000000 bytes ... (one arm's session folder: 4300000000 bytes, ... x 3 margin)`, and
`--need-gb 50` prints `needs 53687091200 bytes ... (--need-gb override)`. Transcript:
`scratch/p40-disk-demo/after.log` (scratch is gitignored; the numbers are above).

## Files changed

- `tools/card_tests/p40_sweep.sh` - the disk gate (sizing, DISK_MARGIN, --need-gb/NEED_GB, validation),
  the disk line in --dry-run, the header's usage list and "What it touches" paragraph. (commit 46bc90041c)
- `tools/test_p40_sweep_disk.py` - the gate-call test re-pinned to `space_gate "$DIR" "$NEED" "$WHY"` plus
  the absence of `TOTAL * PER_SESSION`; five new --dry-run-driven checks (need = biggest file x 3,
  DISK_MARGIN= as the multiplier, --need-gb as the override, the 20 GB fallback x 3, both bad-number
  refusals); the docstring names the 388-vs-380 case. (commit ef2d4e850e)
- `REPORT-p40-sweep-disk-check.md` - this file (force-added past the shared info/exclude that names it,
  line 1293, the house way).

## Tests run and their results (CPU-only, no card)

- `bash -n tools/card_tests/p40_sweep.sh` - clean (also inside the test module).
- `tools/test_p40_sweep_disk.py` - the plan's named off-card test: **18 tests OK** (was 13), 1.7 s, no card,
  no server, no model (the dry-run exits before the card guard).
- The --dry-run demonstrations above (4.3 GB stand-in, --need-gb 50, the 20 GB fallback with a `{}` config
  = 64424509440 bytes = 20 GiB x 3, and `--need-gb abc` / `DISK_MARGIN=x` both refused rc 1).
- NOT run (not the plan's named module): `tools/test_p40_sweep_report.py`, `tools/test_p40_sweep_split.py`.
  Both were checked statically: neither asserts the disk sizing, and the split module's --dry-run checks read
  the plan lines the change does not touch. The manager may re-run them if desired.

## GPU tests owed

None. The change is host-side bash in the sweep's pre-flight; it touches no engine, kernel or card path, and
nothing in it can only be verified on a card. The sweep's own card runs (the next window's sweep) exercise
the gate for real when the manager runs one.

## Open questions

1. **DISK_MARGIN=3 is a judgement, not a measurement.** It rests on only the largest context approaching a
   full slot (the rest of the arm's conversations write far less); a box whose conversations are all near the
   slot maximum could want more. The env var and the run-folder byte count at the end of a real sweep are the tuning data; raising
   the default is a one-line change if a real run shows the margin thin.
2. **The 20 GB fallback** (config names no readable session folder) is unchanged from before, now also x3
   (60 GiB). It is conservative; `--need-gb` is the operator's escape if it ever bites.
3. **A future parallel-arms change** would resurrect the old worst case; the gate's comment block says the
   sizing rests on the sequential loop and the per-arm cleanup, so that change must revisit it.
4. **CHANGELOG**: no entry added - 1.3.10's section is the manager's, and this is a tool-fix; bullet or not
   is the manager's call.