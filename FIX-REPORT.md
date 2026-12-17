# FIX-REPORT - update-no-stamp (review findings)

Fixes for `REVIEW-RESULT.md` (verdict FIX-FIRST) against `PLAN-update-no-stamp.md`. Base: the review's
HEAD `98e30dd06c`. CPU only; no GPU, no engine, no `nvidia-smi`; no path outside the worktree; relative
paths only; scratch under `scratch/`.

## Findings fixed

### 1. (High) The win update step's stray `}}` - invalid PowerShell (`76197b0843`)

- `tools/release_gate.py:1509`: `_step_update_win`'s body is a plain (non-f) string closed by
  `.replace(...)`, so the `}}` reached the script literally - PowerShell parses the whole script before
  running any of it, so the win host's update step could never run. One `}` now; the rendered script is
  byte-identical to the base commit's shape (single `}` closing the `if`).
- Brace-balance pin added where the review asked: `WinUpdateStep.test_the_update_report_is_the_verdict_too`
  (`tools/test_release_gate.py`) now asserts the generated step's `{` and `}` counts are equal - every brace
  in the generated text is structural (verified by rendering).
- Verified: rendered `_step_update_win` has 10 `{` / 10 `}` (was 10/11); swept all three win steps
  (`update`, `check`, `setup`): all balanced, no other `}}` anywhere in the generated text; rendered
  `_step_update` still passes `bash -n` (rc 0).

### 2. (High) REPORT-update-no-stamp.md tracked, plan item 4 says untracked (`ad05f37ea5`)

- `git rm --cached REPORT-update-no-stamp.md` - the one-line fix the review and the report's own open
  question 2 give. The file stays on disk, untracked; `git ls-files` now lists no `REPORT-*` (or any
  other task-file pattern) - `tools/test_repo_tidy.py`'s regex has nothing left to match among the
  branch's pre-existing files.
- The review's note about `REVIEW-RESULT.md` itself: it is untracked and named in the shared
  `info/exclude`, so the lint does not see it; nothing to do. `FIX-REPORT.md` is likewise in
  `info/exclude`, but this run's instruction says to write and commit it, so it is committed past the
  exclude (`git add -f`) - the same accepted state the review describes for task files on a task branch
  ("they live on the task branch and drop at the merge"); the tidy lint will flag it until the merge
  drops it, like any other task file.

## Nits fixed

### 3. `note_makefiles_leftover` said "is empty" when the folder is absent at all (`4d9f026c65`)

- `saguaro.py`: the line now reads "is empty or missing" (the migration moves the build folder, so it may
  be absent, not merely empty), and the docstring with it. Wording only, as the review says - the tests
  pin the leftover path and "deleted" in the line, neither touched; both modules pass.

### 4. The duplicated comment fragment (`2bd912e899`)

- `saguaro.py`: dropped the dangling `#  or None: the engine was rebuilt)` from the `else:` line - the
  full comment now lives inside the `elif` body, so the fragment stood there twice. Cosmetic only.

### 5. The item-1 `fail()` printed setup.py's "Setup stopped" footer inside `--update` (`db3499a26a`)

- `saguaro.py`: that one `fail()` call now passes `end="Update stopped. Fix the item above and run it
  again - everything already done is kept and skipped."` - the house `end=` idiom (`NOT_HERE`,
  `INTEL_STOPPED` do the same). The report's open question 6 worried a dedicated footer "would touch
  every fail in the update's path"; only this call site was flagged, and only this call site changed.

## Nits not fixed (and why)

### 6. `_update_report_check` passes a log with neither failing phrase - not fixed

The plan's item 3 pins the step's failure conditions to exactly two phrases: "0/N configs current" or any
"not checked". Tightening the check to "fail when the log holds neither" would also fail a legitimate
install with no configs - `do_update` prints "No installed configs: there is nothing to rebuild" and
exits 0 (`saguaro.py:4673`) - which is the report's open question 5, a judgement call the review
explicitly leaves to the manager (its nit 7). Keeping that case passing while failing everything else
would mean hardcoding a third internal message ("No installed configs") into the gate - new coupling the
plan does not ask for. The reviewer also notes the hole is narrow: `do_update` always prints its summary
before exit 0 (`saguaro.py:4867`), and any non-zero exit is already caught by the `${PIPESTATUS[0]}`
check. No fix is both cheap and inside the plan's wording, so the check stands as the plan specifies.

### 7. The report's open questions 3 and 5 - not fixed

Both are judgement calls the review leaves to the manager, consistent with the plan's wording: a missing
engine on a foreign path still exits 0 from `--update` itself (the gate fails it via "not checked"), and
an install with no configs prints neither failing phrase. Changing either would decide the manager's
questions, not fix a defect.

## Tests run (CPU only, `TMPDIR=$PWD/scratch`, one module at a time, `/opt/llm/saguaro/.venv/bin/python`)

| module | result |
|--------|--------|
| `python -m unittest tools.test_release_gate` | 157 OK (after finding 1, and again on the final tree) |
| `python -m unittest tools.test_update_cli` | 63 OK (after nits 3-5, on the final tree) |
| `python -m unittest tools.test_build_stamp` | 28 OK (after nits 3-5, on the final tree) |

Ad hoc: `python -m py_compile` on every changed file; `bash -n` on the rendered `_step_update` (rc 0);
rendered brace counts for all three win steps (all balanced, no `}}`); `git ls-files` against the tidy
lint's pattern (nothing tracked). `tools/test_repo_tidy.py` was NOT run - the plan names no test module
and the review verified finding 2 statically the same way; the full `tools/` suite and ctest are left to
the manager on the merged tree.

## Left to the manager (GPU / real host) - the review's list, carried over

1. The mortar scenario end to end (empty `build-hip/` + leftover folder): `--update` must exit non-zero,
   name the leftover and `--setup --rebuild`; after a good rebuild, a second `--update` clean, exit 0.
2. A real HIP engine compile through the missing-engine rebuild path on mortar (RX 9070 XT).
3. The gate's update step on a real host (mangonel / mortar / paul / mac) - and the win host's
   PowerShell step on the VM, which finding 1's fix makes parseable (PowerShell itself cannot run here).
4. The full `tools/` suite and ctest on the merged tree - including `tools/test_repo_tidy.py`, which
   fails on the tracked `FIX-REPORT.md` (and any other task file committed on the branch) until the
   merge drops them.

## Files changed by this fix run

- `tools/release_gate.py` - finding 1 (one `}`)
- `tools/test_release_gate.py` - finding 1 (brace-balance pin)
- `REPORT-update-no-stamp.md` - finding 2 (untracked; `git rm --cached`, file kept on disk)
- `saguaro.py` - nits 3, 4, 5

No rule files, no `spec.lock`, no `serve/qfn_engine.py`, no `engines/qfn/serve/server.py`, no `VERSION`
touched (`git diff --stat 98e30dd06c..HEAD` shows only the above plus this report).