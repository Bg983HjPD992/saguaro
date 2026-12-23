# REPORT-g1-no-stale-resume

The P3 exit's G1 never resumes runs from another tree or config.  Plan: `PLAN-g1-no-stale-resume.md`.
Base: `saguaro/q1-int-14u` (`712723e10` = v1.4.0-beta.16).  Tools only - no engine, no GPU code touched.

## The incident this fixes

On 12-22, `tools/p3_exit.py`'s G1 check ran `tools/card_tests/p40_repeatability.py` against
`/opt/llm/.cache/saguaro-p3-exit/g1/runs.jsonl`.  That file still held arm A's five runs from 12-19 - beta.10,
built before the PSI fix `594668d2b`.  The batch resumed around them, so only arms B-E ran fresh, and beta.16
was judged FAIL on numbers that were not its own.  A resume that cannot tell whose runs it is looking at is not
a resume.

## What changed

The rule, in one sentence: **every `runs.jsonl` line now records the batch that wrote it - the tree it ran
from, the config's sha256 and the engine build's stamp record - and a resume only reuses the lines of its own
tree, config and build; anything else (including a line with no stamp at all) is moved aside, never reused.**

### New: `tools/card_tests/batch_stamp.py` (the rule's one source)

A resumable card batch's identity and the no-stale-resume rule, pure reading and moving (no server, no card,
no GPU).  Three figures, one source each, never recomputed here:

  * **tree** - the checkout's git-tree hash (`git rev-parse HEAD^{tree}`), the same number
    `tools/gate/run.py`'s `tree_stamp` records in the gate's result JSON.  Uncomputable (no git) is UNKNOWN,
    and unknown refuses: a batch that cannot name its tree vouches for no recorded run.
  * **config** - the config file's sha256, first 16 (`tools/gate/run.py`'s `config_hash`, the gate result's own
    figure).
  * **build** - the engine build's stamp record (`<build>/<target>.stamp`, `tools/build_stamp.read_stamp`),
    first 12 - the number the engine, `/health` and `--update` all carry.  No record is UNKNOWN, and unknown
    matches unknown (a batch whose engine carries no stamp record still resumes on tree + config), while a
    recorded build never resumes onto an unknown one.

Functions: `tree_stamp`, `config_sha`, `resolve_exe` (follows `SAGUARO_TEST_EXE` the way `cardrun.test_exe`
does), `build_id`, `batch_stamp`, `stamp_of`, `same_stamp`, `why_stale`, `stamp_text`, `split_runs`,
`resume_note`.  `split_runs` moves the stale lines and their run folders under `<out>/stale/<time>/` (never
deletes), rewrites `runs.jsonl` with the kept lines only, and `--dry`/`apply=False` classifies without writing.
`resume_note` is the report's one line: `resumed N run(s) from this tree (...)` or `fresh: ...`.  A CLI
(`stamp` / `split`, with `--fresh`, `--run-dir FMT`, `--dry`) so the bash sweeps and a human can call it too.

### `tools/card_tests/p40_repeatability.py` (the G1 batch)

  * Every `runs.jsonl` line now carries `"stamp": {tree, config, build}` (`run_one` takes the batch's stamp).
  * On start the batch computes its stamp and splits the folder's `runs.jsonl`: another tree's / config's /
    build's lines, and their `arm<arm>-run<run>` folders, move under `<out>/stale/<time>/` and are never reused;
    a line with no stamp is set aside too.  `--fresh` moves every recorded run aside whatever its stamp.
    `--dry-run` classifies and prints, moves nothing.
  * The batch prints what it did (`resumed N run(s) from this tree (...)` / `fresh: ...`) and the per-line
    reasons, and the final table carries the same note.

### `tools/card_tests/p40_repeatability_report.py`

`render()` takes an optional `resume` string and prints it above the table, so a table built on runs another
tree recorded never reads as this batch's own.  The module never computes the stamp (it has no config / tree).

### `tools/gate/g1.py`

`--g1-fresh`: the G1 gate can ask its batch to start over instead of resuming.  It reaches the batch as
`--fresh` (in `plan`), and the run's measure records `"fresh"`.

### `tools/p3_exit.py`

G1 runs **fresh by default** - the check passes `--g1-fresh` - so the P3 exit never judges a build on another
tree's resumed runs.  `--resume-g1` opts back in for a manager resuming an interrupted batch on purpose.  No
other check picks the flag up (G1's batch is the one that resumes `runs.jsonl`).

### The other resumable `runs.jsonl` batches (the plan's "same rule")

`grep runs.jsonl` finds exactly two other tools that resume from a `runs.jsonl`, and both get the same rule:

  * `tools/card_tests/p40_sweep.sh` and `tools/card_tests/minp_sweep.sh` stamp every line with the sweep's
    tree / config / build, move the lines of another tree / config / build - and every line under `FRESH=1` -
    under `<out>/stale/<time>/` before the first run, and only skip a run whose line is the sweep's own
    (`already_ran` now compares the identity).  `FRESH=1` moves aside instead of the old `rm -f`.  A tree
    without `tools/card_tests/batch_stamp.py` leaves the sweep unstamped and prints a NOTE rather than
    resuming blind.

These two are tuning sweeps, not P3-exit batches (`p3_exit` does not call them); they are named here because
the plan asked for the rule on any other resumable batch.

## Files

New:
  * `tools/card_tests/batch_stamp.py` - the identity and the split (the rule's one source) + CLI
  * `tools/card_tests/test_batch_stamp.py` - the rule's unit tests (temp folders under `scratch/`)
  * `tools/test_p40_sweep_stamp.py` - the two bash sweeps' resume, pinned on the shipped functions

Changed:
  * `tools/card_tests/p40_repeatability.py` - stamp the line, split on resume, `--fresh`, the report's note
  * `tools/card_tests/p40_repeatability_report.py` - `render(..., resume=...)`
  * `tools/card_tests/p40_sweep.sh`, `tools/card_tests/minp_sweep.sh` - the same rule on their resume
  * `tools/gate/g1.py` - `--g1-fresh`
  * `tools/p3_exit.py` - G1 fresh by default, `--resume-g1`
  * `tools/gate/test_gate_run.py`, `tools/gate/test_gate_fold.py`, `tools/test_p3_exit.py`,
    `tools/card_tests/test_p40_repeatability.py` - the new behaviour pinned

Commits (one per numbered step, `git add` of the changed files only, no Co-Authored-By / session lines):
  * `c8b4ea819` step 1 - `tools/card_tests/batch_stamp.py`
  * `61b7b0953` step 2 - `p40_repeatability.py` + the report's resume line
  * `8e51aad1a` step 3 - `tools/gate/g1.py --g1-fresh`
  * `ca1942b50` step 4 - `tools/p3_exit.py` G1 fresh by default, `--resume-g1`
  * `3e7600ad7` step 5 - `p40_sweep.sh` + `minp_sweep.sh` the same rule
  * `1eff5d245` step 6 - the unit tests
  * (this report) step 7-9

## Tests run (CPU only, one module at a time, on `/opt/llm/saguaro/.venv/bin/python`)

No GPU, no engine, no `nvidia-smi` load: every module below is pure reading / comparison / a bash harness on
temp folders under `scratch/`.

| module | tests | result |
| --- | --- | --- |
| `tools.card_tests.test_batch_stamp` (new) | 27 | OK |
| `tools.card_tests.test_p40_repeatability` | 21 | OK |
| `tools.card_tests.test_p40_repeatability_report` | 15 | OK |
| `tools.gate.test_gate_run` | 77 | OK |
| `tools.gate.test_gate_fold` | 43 | OK |
| `tools.test_p3_exit` | 70 | OK |
| `tools.test_p40_sweep_stamp` (new) | 5 | OK |
| `tools.test_p40_sweep_disk` | 13 | OK |
| `tools.test_p40_sweep_report` | 5 | OK |
| `tools.test_p40_sweep_split` | 13 | OK |
| `tools.test_p40_sweep_summary` | 15 | OK |

The last five re-run the shipped `p40_sweep.sh` functions (disk / report / split / summary) because that
script changed; they pass unchanged.

## HIP syntax check (never deferred)

```
python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax \
    --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16
```
-> `app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6,
src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201`.  (No GPU code changed; this
is the standing check, run as instructed.)

## GPU tests left to the manager

Nothing in this plan runs a GPU, and the fix is only provable on a card box.  Left to the manager:

  * Re-run the P3 exit's G1 check on a card box and confirm it now starts fresh:
    `python tools/p3_exit.py <host>` (G1 passes `--g1-fresh` by default).  The batch's first line should read
    `fresh: ...` (or `resumed N run(s) from this tree (...)` if the folder already holds this tree's runs), and
    each `runs.jsonl` line should carry a `"stamp"` field.
  * Or the G1 gate alone: `tools/gate/run.py --gate G1 --host <host> --config <cfg>` (add `--g1-fresh` to force
    a fresh start; without it the batch resumes only this tree's / config's / build's runs).
  * The two bash sweeps, if a night's sweep is due: `CFG=... tools/card_tests/p40_sweep.sh` and
    `CFG=... tools/card_tests/minp_sweep.sh` - watch for the `resumed ... / fresh: ...` note at start and the
    `"stamp"` field on each line.

## Open questions

  1. **Version skew between `p3_exit` and the beta install.**  `p3_exit` passes `--g1-fresh` to
     `tools/gate/run.py` **inside the beta install** (`cd "$BETA"`).  If the install is older than this tree -
     its `g1.py` has no `--g1-fresh` - `run.py`'s argparse rejects the flag and the g1 check is recorded FAIL
     (fail-closed: a refusal is never a false pass, and the FAIL tail shows `unrecognized arguments`).  The
     manager should update the beta install from this tree before running the P3 exit.  Not deferred: the fix
     is in this tree and the plan's mechanism is the flag; this is an operational note about keeping the install
     current, not a gap in the change.

  2. **Engine build identity when there is no stamp record.**  `build_id` is UNKNOWN (`""`) when the engine
     carries no `<target>.stamp` record, and unknown matches unknown - so on an install whose engine is not
     stamp-recorded, the build figure adds no protection and a resume leans on tree + config alone.  This is
     deliberate (a missing record must not force every resume fresh), but it means the build column is only as
     strong as the install's stamp records.  Worth a glance if a host's engine has no stamp file.

  3. **The bash sweeps move stale lines, not their per-run files.**  `p40_sweep.sh` / `minp_sweep.sh` move the
     stale `runs.jsonl` lines aside, but their per-run serve / engine logs and test configs are named with a run
     index the line does not carry, so those files stay in `<out>` (harmless: a resume reads `runs.jsonl`, not
     the logs).  The G1 batch (`p40_repeatability.py`) does move its `arm<arm>-run<run>` folders, because its
     lines carry `arm` and `run`.

  4. **`--report-only` and the standalone report CLI print no resume note.**  They have no config / tree to
     compute a stamp from, so they render the table without the `resumed ... / fresh ...` line.  The batch's
     own run mode and its final table do carry it.  A re-judgement of a recorded `runs.jsonl` therefore cannot
     tell from the table alone whether those runs were this tree's - the `stamp` field on each line is the
     record of that.