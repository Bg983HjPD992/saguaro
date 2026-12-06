# FIX-REPORT-bl10 — fixes for REVIEW-RESULT-bl10 (shared background save writer)

All three findings addressed: the blocking one and both cheap nits. One commit per fix, each
verified by building `bg_writer_test` (CPU-only) and running it under ctest plus a 10x repeat;
the blocking fix's regression test was additionally proven to fail without the fix (negative
check, below). No GPU, no CUDA/HIP binary, no engine, no serve code touched; every temp file
and log lives under `scratch/`.

## Finding -> what changed

### 1. BLOCKING — `wait()`'s urge was lost: no notify, so the write still waited out its original delay — FIXED

`include/maya/program/bg_writer.hpp`, `wait()`: added `cv_.notify_all()` after `urge_locked`,
before the `cv_.wait` (notifying under the lock is fine - `cv_.wait` releases it), with a
comment citing QFN's `expedite` ending with `notify_all` (session_dir.cpp:302) and why the
`p.due` rewrite alone never wakes a parked `cv_.wait_until`. Commit `97eabea66`.

**Test gap closed** — `tests/bg_writer_test.cpp` scenario 12: submit under a 5 s delay, sleep
50 ms so the writer parks on the ORIGINAL due, then time `wait(key)` and assert it returns
under 2 s with the write run once and `state == yes`. Commit `97eabea66` (with the fix).

One detail the review did not spell out, found while building the negative check: the bug is
a race. `submit()`'s own notify wakes the writer, and if the main thread reaches `wait()`'s
`urge_locked` BEFORE the writer re-checks `jobs_.front().due`, the writer sees the rewritten
due and writes at once - the missing notify is hidden. My first version of scenario 12 (no
sleep) passed even against a header with the notify removed. The 50 ms sleep makes the writer
park deterministically first, which is the review's stated common path (idle writer). Proven:

- negative build (header copy in `scratch/negcheck/` with only that one `notify_all` removed,
  diff-verified): scenario 12 aborts on `assert (s < 2.0)` - exit 134.
- fixed build: passes; 10/10 repeat runs of `scratch/build/bg_writer_test` pass (0.17-0.25 s).

### 2. NIT — `submit()` tested the held-bytes cap before replacing a same-key queued job — FIXED

`include/maya/program/bg_writer.hpp`, `submit()`: the cap check now sums the bytes of the
key's queued job(s) first and tests `held_ - replaced + job.bytes > max_held_bytes`, so a
re-submit of an already-queued key is refused only when the POST-replacement hold would pass
the cap (the review's example: cap 1000, key queued at 800, re-submit 300 - now accepted,
held becomes 300). The `submit()` doc says the cap is counted after the replacement. Commit
`1a9bb7799`.

**Test** — scenario 13: 800-byte job queued under a 1000 cap, re-submit as 300 accepted
(held 300, no refusal line), then a genuine 300 + 900 > 1000 submit (no replacement) still
refused with one refusal line; urge + completion checked. The old ordering fails the first
assert. Pre-existing scenario 3 (cap refusals, exactly-at-cap fit) still passes unchanged -
its cases have no replacement, so `replaced == 0` and the arithmetic is identical. 10/10
repeat runs pass.

### 3. NIT — the callback lock contract was stated one way only — FIXED (comment only)

`include/maya/program/bg_writer.hpp`, header threading note + `Options::say` doc:

- the symmetric AB-BA hazard is now stated: any engine mutex taken inside `done` deadlocks
  against a serve thread holding that same mutex across ANY BgWriter call (`state`/`claim`/
  `held_bytes`/`flush_until`/`drain_done` all take `mu_`) - the full rule for bl11+
  adopters that set `done` (Ling/MM3/GLM): an engine mutex used in `done` is one the serve
  thread never holds across a BgWriter call; the DS4/IK2/Hy4 prescription (`done` empty,
  poll `drain_done`) sidesteps both hazards and is noted as such.
- the no-throw clause: `say` and `done` must not throw - an exception escaping either on the
  writer thread is `std::terminate` (only the write fn is caught: a throwing write fn is a
  failed write, never a dead writer), with QFN's `log`/`event` carrying the same exposure
  (session_dir.hpp:144,150). The `Options::say` doc gains the same clause.

Commit `cc0af256b`. No behavior change; `bg_writer_test` rebuilt and passes (0.24 s).

### Observations (review: "no action needed") — NOT changed, as the review directed

- `submit()` clearing the key's previous `yes` state: already documented in the code and
  conservative; the review asked only for a sentence in bl11+ adoption notes, which are not
  part of this branch.
- Fixed-delay assert windows in tests 1/4: noted only so a future flake is not a mystery;
  the review judged the window wide enough. Left as is.
- ok-wins-over-cancelled at exit: matches the reference. Left as is.

## What I ran (CPU-only, one at a time, output under scratch/)

```
nice -n 19 cmake --build scratch/build --target bg_writer_test   -> exit 0, no warnings (after each fix)
nice -n 19 ctest --test-dir scratch/build -R '^bg_writer_test$'  -> 1/1 Test #12: bg_writer_test Passed
                                                                     (0.17 s / 0.25 s / 0.24 s per fix)
10x repeat of scratch/build/bg_writer_test after fix 1           -> pass=10 fail=0
10x repeat of scratch/build/bg_writer_test after fix 2           -> pass=10 fail=0
negative check: c++ -std=c++20 -O1 -I scratch/negcheck -Iinclude -pthread tests/bg_writer_test.cpp
                (header copy with ONLY wait()'s notify removed, diff-verified)
              -> scenario 12 aborts on `assert (s < 2.0)`, exit 134: the regression test catches the bug
```

The CMake cache in `scratch/build` is the existing CPU-only configure (`MAYA_BUILD_TESTS=ON`,
CUDA/HIP/Metal OFF, RelWithDebInfo, /usr/bin/c++). Scratch artifacts: `scratch/fix1_ctest.log`,
`scratch/fix2_ctest.log`, `scratch/negcheck/`, `scratch/negcheck_probe*`,
`scratch/bg_writer_negcheck`. No GPU, no CUDA/HIP test binary, no engine, no server was built
or run at any point.

## GPU tests left to the manager

**None.** Pure-host header + pure-C++ unit test, as in the review: GPU/card work arrives with
the engine adoptions (bl11 DS4, bl12 IK2, Hy4 bl13, Ling bl14), not with this step.

## Repo note

`FIX-REPORT.md` is named in the repo's `.git/info/exclude` (the REPORT/PLAN convention the
review cites), but this task explicitly requires committing it, so it is committed with
`git add -f`. The three fix commits touch only `include/maya/program/bg_writer.hpp` and
`tests/bg_writer_test.cpp`; no generated file, no `serve/qfn_engine.py`, no engine code.