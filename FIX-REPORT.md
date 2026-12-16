# FIX-REPORT - mem-tune (the fixes for REVIEW-RESULT.md, against PLAN-mem-tune.md)

Scope: the review's findings on the `--tune-memory` kernel-memory tune (base: the feature commits
`4a4c9a86fd`..`ef8b068945`, reported in REPORT-mem-tune.md). Each fix is its own commit; the plan's one named
module (`tools/test_setup_memlock.py`) was run after every edit. No GPU, no engine, no `nvidia-smi` load -
CPU-only, with `nvidia-smi` stubbed in `scratch/bin` so no card is touched and tempdirs kept under `scratch/`.
Relative paths only; named-path commits (no `git add -A`); no attribution lines.

## Findings -> what changed (or why not)

### 1. FIX-FIRST - `mem_tune_current` read a `/proc` path that never exists  ->  fixed, `a737abd6fe`

The read path is `Path(sysdir, key.replace(".", "/"))`, but the default `sysdir` was `/proc/sys/vm`, so each knob
was read from `/proc/sys/vm/vm/<knob>` (a doubled `vm/`) - a directory that does not exist. Every read raised
`OSError` -> `None` -> all three counted as missing on every real Linux host: a false warning even after the tune
was applied, the "already at the recommended values" branch unreachable, and `--tune-memory` rewriting the file on
every run. No caller passes a `sysdir`, so the default is what runs.

Changed: the default `sysdir` is now `/proc/sys` in `mem_tune_current`, `mem_tune_missing` and `mem_tune_check`
(saguaro.py), so `vm/<knob>` is the correct real path. The read mapping and the write half are unchanged; the
docstring already said "read from /proc/sys". The review's alternative - strip the `vm.` prefix and keep
`/proc/sys/vm` - was not taken: changing the one default value is smaller and leaves the `key.replace(".", "/")`
mapping untouched.

### 2. FIX-FIRST - the tests mirrored the bug, so they passed against the wrong layout  ->  fixed, `ae245b6921`

The fake-`/proc` helper built its file tree with the code's own mapping, and `check()` always passed an explicit
`sysdir`, so the default - where the bug lived - was never exercised by any test.

Changed: `MemTune.test_the_default_sysdir_is_the_proc_sys_root` pins the default. It asserts that all three
functions default to `/proc/sys` and that `Path(default, key.replace(".", "/"))` resolves to the real
`/proc/sys/vm/<key>` for each of the three knobs; a regression to `/proc/sys/vm` fails it. The review's other
option - calling `mem_tune_check` with the default over a fake tree - was not taken because the default cannot be
pointed at a tempdir without a source change, and the parameter's value is exactly what regressed.

### 3. Minor - the write truncated the file to only the missing lines  ->  fixed, `69c4b19f95`

`body` held only the missing pairs and the shell line truncates (`> MEM_TUNE_FILE`), so a rewrite would drop the
file's other lines and they would silently revert at the next boot (e.g. one knob set with `sysctl -w` or via
another drop-in, then a later run dropping the two the file already carried). This was masked by finding 1 - on
real Linux all three always looked missing, so the file always got all three lines - and surfaces the moment
finding 1 is fixed.

Changed: `body` is now built from all of `MEM_TUNE_SYSCTLS`, so all three `key = wanted` lines are written (the
file is ours, `99-saguaro-mem.conf`; Avalon's installer shape, `ref/install.sh:385-388` applied whole at `:397`).
Already-set values are rewritten identically, and the "nothing missing" path still returns before any write. The
matching test (`test_tune_memory_writes_with_sudo_and_applies_the_file`) now pins all three lines present (it had
asserted only the missing one). The review's merge-with-what-is-there alternative was not taken - writing all three
is Avalon's shape and needs no read-back of a root-owned file.

### 4. Nit - unrelated whitespace change in `--ram-budget-gib`'s help  ->  reverted, `010968c53f`

The help's continuation line had gained one leading space (25 -> 26) in the same hunk that added `--tune-memory`.
The indent sits between the two implicitly-concatenated string literals, so the string value is unchanged -
cosmetic only, unrelated to the feature.

Changed: restored to the original 25-space alignment (verified byte-identical to `4a4c9a86fd2^`). Reverted rather
than kept because it is unrelated to the feature and cheap to undo.

### 5. Note - plain setups now warn  ->  not changed (by design)

A plain `--setup` saying one warning when the knobs are unset is the plan's explicit ask ("Missing without the
flag: ONE warning ... nothing is touched"), not a regression of the OFF path. The only harm the review flagged was
the false positive on already-tuned machines - that was finding 1's broken path, now fixed. No change.

Docs (`docs/SETUP.md`, `docs/TROUBLESHOOTING.md`) and the CHANGELOG 1.3.10 bullet needed no edit: they say the
tune "writes the three ... settings", which the fixes make true; none claimed "only the missing" lines.

## Tests

The plan's one named module, run after each edit, `/opt/llm/saguaro/.venv/bin/python` (CPU-only; `nvidia-smi`
stubbed in `scratch/bin`, tempdirs under `scratch/`):

| Run | Command | Result |
|---|---|---|
| after fix 1 | `python -m unittest tools.test_setup_memlock -v` | 19 tests OK (count unchanged - the default was never exercised before) |
| after fix 2 | `python -m unittest tools.test_setup_memlock -v` | 20 tests OK (+ the default-pin case) |
| after fix 3 | `python -m unittest tools.test_setup_memlock` | 20 tests OK |
| after fix 4 | `python -m unittest tools.test_setup_memlock` and `python -m py_compile saguaro.py` | 20 tests OK, py_compile OK |

## GPU / manager-owed

None of this run's work needs a card (system config; no tokens move). The one manager item stands, now unblocked -
findings 1-3 are fixed, so the "already at the recommended values" line can appear and the file is no longer
rewritten on every run:

1. **On mortar, a long-session look for the stall symptom with the tune on** (reproduction is not guaranteed -
   Avalon's stalls are rare). Run `./saguaro.sh --setup --tune-memory` once, verify with
   `sysctl vm.compaction_proactiveness vm.watermark_boost_factor vm.watermark_scale_factor` that `0 / 0 / 30`
   stuck, and watch a long session for the 0.5-2.5 s stall.

## Commits

| Finding | Commit | Files |
|---|---|---|
| 1 (FIX-FIRST) | `a737abd6fe` | `saguaro.py` |
| 2 (FIX-FIRST) | `ae245b6921` | `tools/test_setup_memlock.py` |
| 3 (Minor) | `69c4b19f95` | `saguaro.py`, `tools/test_setup_memlock.py` |
| 4 (Nit) | `010968c53f` | `saguaro.py` |
| this report | this commit | `FIX-REPORT.md` |

`serve/qfn_engine.py` untouched (never edited by hand); no new `SAGUARO_*` name, so no env-switch regeneration.
The PLAN file stays untracked; `FIX-REPORT.md` is force-added past the shared exclude that names it, the house way.