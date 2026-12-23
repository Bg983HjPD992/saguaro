# FIX-REPORT.md - fixes for REVIEW-RESULT.md (rc2-window-scripts)

Every FIX-FIRST finding and every nit is fixed; each fix is its own commit on top of `da66ea57a6`.
Nothing was deferred. No GPU work was run here (the list left to the manager is at the bottom).

## Finding 1 (FIX-FIRST) - layouts `identical` never true for a 2-chat arm - FIXED

`steps.py`'s `run_layouts` compared each arm's per-run `texts` LIST to the one-element
`[baseline_text]`, so any arm with a `chats` entry of 2 (`texts == [t, t]`) was never identical, and
`verdict = "turn OFF by default"` followed for every shipped layout arm (all three in `layouts.json`
run `"chats": [1, 2]`) whatever it measured - the window's verdict output wrong in the exact
direction the plan's rule forbids.

**Changed (commit `008bc7bebd`):**
- `tools/card_tests/rc2_window/steps.py`: the comparison is now per text - every text of every arm
  must equal the baseline, so a 2-chat arm passes when both chats answer the baseline.
- `tools/card_tests/rc2_window/test_window.py`: the test's layouts table gains the 2-chat arm the
  shipped table actually has (`tp2x2` with `"chats": [1, 2]` - the old table's `chats: [1]` was the
  one shape where the buggy comparison happened to be right), and `TestFullRun` now pins the fixed
  comparison: the arm runs two texts and records `identical: true` (the old comparison failed
  exactly here, so the pin fails on the old code).

**Extra fix in the same commit (found while verifying, not a review finding):** `TestFullRun`'s
switches assertion `verdict == "ON by default"` was flaky - both fakes run at the same speed, so
which side measures faster (`tok_s` = completion_tokens over wall time, no delay knob in play) is
noise; it failed about 1 run in 3 on this box (the review's re-run got lucky). The assertion now
checks the verdict against the recorded numbers (deterministic); the verdict rule itself stays
pinned deterministically by `TestVerdicts` (DIFFERENT -> turn OFF, SLOWER via a real 0.05 s delay ->
turn OFF), which is unchanged.

## Finding 2 (nit) - the baseline layout row renders as Nones in the summary - FIXED

**Changed (commit `bb8b6661a0`):** `run_layouts` filled `off`/`on`/`change_pct`/`verdict` only for
`rows[1:]`, so `summary.md` showed `| nc:default | None | None | None | - | ? |`. The loop now runs
over every row: the baseline carries itself as off (`off` = `on` = its own tok/s, `change_pct` 0.0,
verdict `OK` - it is identical to itself and not slower than itself). `TestFullRun` pins it: the
baseline row's `off == on`, `change_pct == 0.0`, `verdict == "OK"`, and its `summary.md` line
contains no Nones.

## Finding 3 (nit) - "in ONE session" overstates the `reload: false` path - FIXED

**Changed (commit `f607c9a056`):** wording only, in `tools/card_tests/rc2_window/README.md`'s
switches line. The `reload: false` path (`steps.py` `run_switches`) starts two servers (one per
side) and interleaves the requests between them - two sessions, one request stream - which is not
"one session". The README now says it keeps both sides' servers up at once and interleaves the
requests (two servers, one request stream, not one session). No code change; every switch shipped
in `switches.json` is `reload: true`, so nothing measured changes. The `steps.py` module docstring
was checked and does not overstate (it describes the `reload: true` path only).

## Finding 4 (nit) - the tee daemon thread can outlive the log file - FIXED

**Changed (commit `c54728cce2`):** in `window.py`'s `run_step`, if `reader.join(timeout=30)` expired
(a grandchild holding the step's pipe), the `with open(log_path)` block closed the log while the tee
thread might still write it - a `ValueError` inside a daemon thread. `tee()` now guards its writes
with `try/except (ValueError, OSError)` (a log closed under it just stops the teeing) and the
explicit `log.close()` is dropped - the `with` block owns the close. Behavior otherwise unchanged.

## Not changed (observed, out of scope)

- An intermittent `ResourceWarning: unclosed file` during the test run (the step child's
  `proc.stdout` pipe in `run_step` is never explicitly closed). Pre-existing (the original `tee()`
  never closed it either), not a review finding, does not fail any test. Left alone to keep the
  diff to the review's findings.

## Verification (all CPU-only, run here; nothing GPU)

- `python3 -m unittest tools.card_tests.rc2_window.test_window` - the plan's one test module, run
  one at a time: 9/9 OK (last full run on the exact committed tree, after all four fixes; the
  FIX-FIRST pin - the 2-chat arm's `identical: true` - fails on the pre-fix code).
- HIP syntax check, the brief's exact command, never deferred:
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> rc 0, 646/646 sources clean for gfx1201 (output: `scratch/hip_syntax_check_fix.out`). The diff
  adds no CUDA/HIP source (python/json/md only), so no CUDA build is owed.
- No GPU test binary, no engine, no `nvidia-smi`/`rocm-smi` was run.

## GPU work left to the manager (none of it ran here)

The whole rc2 card window itself, per `ref/CARD-WINDOW-2.md` and
`tools/card_tests/rc2_window/README.md`, on cards 0,1,2,3 under the `llm-gpu-clocks` lock and a
`tools/card_hold.py` hold covering them (the runner takes the hold itself or refuses):
1. step 1 device-parity: `glm_model_test` + `nemochonk_model_test` first by name, then the
   `nemochonk-device` / `glimmer` / `gpu` ctest labels;
2. step 2 files-load: the 11 offered GGUFs (5 NemoChonk + 6 Glimmer), one greedy answer each;
3. step 3 switches: the five switches' off/on A/Bs (30 measured loads);
4. step 4 layouts: the three NemoChonk layouts (default, tp2x2, tp2x2-ep) x one/two chats with
   per-card busy at 10 Hz - now with the corrected `identical` verdicts;
5. step 5 glimmer: verify passes at 4/8/16 rows, drafted vs undrafted identity, acceptance, chats.

Also for the manager (not a blocker, outside this worktree so I could not touch it): the stray
`/data/llm/scratch/rc2_window_tests` folder from the first pre-fix test run (the review's note;
only the manager can delete it).

## Commits (on top of `da66ea57a6`)

| commit | what |
|---|---|
| `008bc7bebd` | fix 1 (FIX-FIRST): per-text `identical` + the 2-chat test pin (+ the flaky switches assertion made deterministic) |
| `bb8b6661a0` | fix 2 (nit): the baseline layout row carries itself in the table/summary |
| `f607c9a056` | fix 3 (nit): the README's `reload: false` wording |
| `c54728cce2` | fix 4 (nit): the tee thread no longer writes a closed log |
| (this commit) | `FIX-REPORT.md` |