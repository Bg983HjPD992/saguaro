# REPORT-int-140b5 - v1.4.0-beta.4 integration (update-no-stamp, ci-stock-configure)

Base: int-140b4 (b5acf1c121). Two branches merged onto it, in the plan's order, each its own commit.

## What changed

### Merge 1 - 8e87cc7451: saguaro/q1-update-no-stamp (tip f6d1dbb874)

`--update` no longer reports success when an engine's build folder is empty (the 12-17 mortar gate on
v1.4.0-beta.3: an empty `build-hip/` left by the failed Makefiles->Ninja migration made every config
"not checked", the run ended "0/3 configs current" and exited 0, the release gate counted it a PASS and
the served smoke then failed):

- `saguaro.py`: a config whose engine **file is missing** is built (the same clean rebuild a differing
  stamp's engine takes) and the run fails when that build fails - its footer says "Update stopped"; with
  no build record at all there is nothing to build with, so the fail names `--setup --rebuild`; an empty
  folder with the migration's `<tree>-<build-dir>.makefiles-prev` leftover is named in one line.
- `tools/release_gate.py`: the update step (Linux and win) judges the update's **own report** -
  "0/N configs current" or any "not checked" fails the step however it exited; the win step's stray `}}`
  (PowerShell parses the whole script before running it, so the step could never run) is fixed with a
  brace-balance pin.
- Tests: `tools/test_build_stamp.py`, `tools/test_release_gate.py`, `tools/test_update_cli.py` extended.

Conflict (the only one): `CHANGELOG.md` - the branch carried its own "### Saguaro 1.4.0-beta.4
(prerelease)" section, but int-140b4 already has the one beta.4 section (d6172cbaef), and the plan's
condition is "one beta.4 section **if int-140b4 has none yet**". Resolved keeping both intents: the
branch's section header/intro dropped, its bullet folded into the existing beta.4 section as its last
bullet. `FIX-REPORT.md` (the branch's agent working file) dropped per afbbc11d3b's rule; the branch's
REPORT-update-no-stamp.md was untracked on the branch and never entered the tree.

### Merge 2 - 9e3a5f03f4: saguaro/q1-ci-stock-configure (tip 47a1f114cc)

A CPU-only stock-configure pre-check joins the release gate, before any host is touched:

- `tools/check_stock_configure.py` (new): configures the build exactly the way the stock setup shares it
  - one folder, every engine in it (the top project's options plus `-DSAGUARO_QFN=ON`; the option list is
  read from saguaro.py's own builder functions `compile_engine`/`compile_engine_hip` under a patched
  `cmake_steps`, so the check cannot drift from the setup) - and dry-runs ninja over the result (the
  default target, then every target the manifest declares) into a fresh folder under
  `scratch/check-stock-configure/<variant>/`. A configure or ninja error is a FAIL and the gate refuses
  the deployment with exit 2, naming 1.4.0-beta.2's tq.cuh break the check exists for. Backends: CUDA
  sm_75/sm_61 and HIP; a missing compiler or a missing llama.cpp checkout SKIPs (exit 0); Windows SKIPs.
- `tools/release_gate.py`: the check runs beside `check_non_linux.py` in `main()`; the module docstring
  and the exit-code line follow (the two local pre-checks, the SKIP rules, `--dry-run` never reaches
  them).
- `tools/test_check_stock_configure.py` (new): the drift guard - each backend's captured configure line
  is compared against the builder's own output under the test's own monkeypatched `cmake_steps`
  (negative control verified on the branch).

No conflict: `tools/release_gate.py` auto-merged clean over merge 1's changes (disjoint regions - the
docstring/`main()` pre-check block vs the update step's report check); both intents verified present
side by side after the merge. This branch touches no CHANGELOG entry, so none was due.

### CHANGELOG / VERSION

The one "1.4.0-beta.4 (prerelease)" section already existed on int-140b4 (the plan's condition not met,
no new section written); merge 1's bullet joined it. VERSION stays 1.4.0-beta.4 - neither branch moves
it and serve/test_update.py's heading pin is unaffected.

## Files changed (b5acf1c121..HEAD, 8 files, +832/-23)

- CHANGELOG.md (+12: merge 1's bullet in the existing beta.4 section)
- saguaro.py (+71/-... : missing-engine build, fail paths, leftover-folder line)
- tools/release_gate.py (both merges: the update step's report check Linux+win, the stock-configure
  pre-check wiring, the docstring/exit-code text)
- tools/check_stock_configure.py (new, 324 lines)
- tools/test_check_stock_configure.py (new, 143 lines)
- tools/test_build_stamp.py, tools/test_release_gate.py, tools/test_update_cli.py (extended)

## Tests run (CPU only, one module at a time, /opt/llm/saguaro/.venv/bin/python -m unittest)

The plan names no test modules itself; these are the modules the two merged branches' own commits name:

| module | result |
|---|---|
| tools.test_build_stamp (after merge 1) | 28 tests OK |
| tools.test_update_cli (after merge 1) | 63 tests OK |
| tools.test_release_gate (after merge 1) | 157 tests OK |
| tools.test_check_stock_configure (after merge 2) | 4 tests OK |
| tools.test_release_gate (re-run after merge 2) | 157 tests OK |
| tools/check_stock_configure.py run here | SKIP - no llama.cpp checkout on this box (exit 0, as designed) |

py_compile clean on every changed Python file. No conflict resolution touched a check that failed on
int-140b4 - every module named above was green, so the plan's "listed, not fixed" clause had nothing to
list. No GPU built or run; no engine, no nvidia-smi, no CUDA/HIP binary.

## GPU / real-box checks left for the manager

1. `tools/check_stock_configure.py` for real on a box with a llama.cpp checkout and a CUDA 12.x toolkit
   (sm_75 + sm_61 configure + ninja dry-run) and/or ROCm (HIP variant) - here it SKIPs (no checkout).
2. The win host's update step (the stray-`}}` fix and the report check run under PowerShell on a real
   win gate host).
3. A real `saguaro.py --update` run against an install with an empty/migrated build folder (the
   missing-engine build path, the `--setup --rebuild` fail, the leftover-folder line) - the branch's
   FIX-REPORT listed these as its GPU/real-host checks.
4. The full release gate end to end (both local pre-checks plus the hosts) on the rc.

## Open questions

1. The plan says "REPORT-int-140b5.md untracked", but the run's brief says to commit it. Followed the
   brief and the int-140b4 precedent (afa6803da2): force-added past the shared info/exclude's
   `REPORT-int-140b5.md` line (line 1659), flagged here as the deviation. If the manager wants it
   untracked, `git rm --cached REPORT-int-140b5.md` drops it.
2. The interrupted earlier run left MERGE-STATUS.md and .merge-rc in the tree root (untracked); both
   were moved under scratch/ (the house rule for temp files) and not committed.