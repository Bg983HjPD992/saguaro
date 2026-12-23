# REVIEW-RESULT.md - rc2-window-scripts re-review (diff 09c930c..HEAD at 026909249c)

MERGE

The prior round's one FIX-FIRST (finding 1, the layouts `identical` never true for a 2-chat arm) and all
three nits are fixed at the source and verified first-hand below; no new blocking finding, no new nit.
The full five-step walk re-ran green here (9/9), the mandated HIP syntax check re-ran here rc 0 646/646.

## The fix pass, verified

Fix-pass diff `da66ea57a6..HEAD`: 5 files (steps.py, window.py, test_window.py, README.md, FIX-REPORT.md),
+134/-10. Every claim in FIX-REPORT.md checked against the tree and re-run:

1. **FIX-FIRST (finding 1) - FIXED, verified.** steps.py:399-401 now compares per text
   (`all(t == baseline_text for x in entry["arms"] if x.get("texts") for t in x["texts"])`) instead of
   list-to-list, so a 2-chat arm's `texts == [t, t]` passes when both chats answer the baseline - the
   shipped layouts.json arms (all `"chats": [1, 2]`, layouts.json:4,10,17) can now earn a true verdict.
   The test's layouts table gained the 2-chat arm the shipped table actually has (test_window.py:85,
   `tp2x2` with `"chats": [1, 2]`), and TestFullRun pins the fixed comparison (test_window.py:156-158:
   the arm runs two texts and records `identical: true`). The pin fails on the pre-fix code by
   construction: the old `x.get("texts") == [baseline_text]` is False for `[t, t]` - the exact failure
   the first review demonstrated with the real runner + real fakes (first REVIEW-RESULT.md, finding 1).
   The `verdict = "turn OFF by default"` trigger at steps.py:411-413 is unchanged and now receives a
   correct `identical`.
2. **Nit (finding 2) - FIXED, verified.** steps.py:404 runs over every row including the baseline:
   `off == on == its own tok/s`,    `change_pct` 0.0, verdict `OK` (steps.py:407-413); pinned by
   test_window.py:159-161 (baseline row's off == on, change_pct 0.0, verdict OK) and test_window.py:162-164
   (the summary's baseline line contains no "None").
3. **Nit (finding 3) - FIXED, verified.** README.md:32 now says a `"reload": false` entry keeps both
   sides' servers up at once and interleaves the requests (two servers, one request stream, not one
   session) - which is what steps.py:333-347 actually does (one Server per side started before the round
   loop, requests alternating between them). Wording only; every shipped switch is `reload: true`.
4. **Nit (finding 4) - FIXED, verified.** window.py:261-270: the tee thread's writes are guarded with
   `except (ValueError, OSError)` and the explicit `log.close()` is dropped - a log closed under the
   thread (join timeout, grandchild holding the pipe) stops the teeing instead of raising inside the
   daemon. The `with` block (window.py:256) still owns the close.
5. **The extra fix in 008bc7bebd - verified, not a weakening.** TestFullRun's switches verdict
   assertion (test_window.py:143-148) now checks the verdict against the recorded numbers instead of a
   fixed `"ON by default"`: with both fakes at the same speed, which side measures faster is wall-time
   noise (the coder's ~1-in-3 flake). The rule itself stays pinned deterministically by TestVerdicts
   (test_window.py:256-275: DIFFERENT -> identical false + turn OFF; SLOWER via a real 0.05 s delay ->
   on < off + turn OFF), re-run green here. This is a de-flake of an over-specific assertion, not a
   loosened one: the verdict-vs-numbers consistency is still asserted every run.
6. **Not changed (FIX-REPORT's disclosure) - concurred.** The intermittent ResourceWarning
   (run_step's child `proc.stdout` never closed) re-appeared in my run (scratch/review2_test_window.out,
   TestRestart); pre-existing, disclosed, fails nothing - correctly left out of scope.

## Re-verified from the first review (unchanged by the fix pass)

- **Scope**: the whole diff `09c930c..HEAD` adds only tools/card_tests/rc2_window/* + the plan's
  REPORT + FIX-REPORT (python/json/md). serve/qfn_engine.py, engines/, serve/ untouched - the generated
  file's rule not engaged; no "feature off" behaviour exists (new tooling nothing else imports).
- **Switch names** read off the tree (first review's citations re-spot-checked): NEMOCHONK_MMVQ_IL
  models/nemochonk/kernels/mm_il_table.hpp:155; NEMOCHONK_GDP_FUSED nc_model.cpp:1114;
  NEMOCHONK_GDP_ROLLBACK nc_model.cpp:2082; NEMOCHONK_EP nc_model.cpp:2069; SAGUARO_GLM_MMVQ
  serve/env_switches.py:677; SAGUARO_GLM_TP_FUSE models/glimmer/glm_model.cpp:233.
- **Helper reuse real**: cardrun's test copy / HTTP shapes / port-owner stop, draft_measure's
  BusySampler(interval=0.1) / DONE_RE reading / prompts, card_hold.ProcessHold - all present with
  matching signatures (first review's citations stand).
- **Locks/threads/stdout**: steps.py's `_LOCK` guards only the `_SERVERS` list ops, `stop()` called
  outside it (no nested acquire); the five steps run strictly sequentially, each step's output teed
  line-by-line - no interleaved stdout lines.
- **Own pids only**: one step per child of its own session (window.py:257-258), the limit stops the
  child's whole group (window.py:278-295), TestTimeout verifies the fake servers' pids dead - re-run
  green here.
- **Paths/secrets**: test scratch under ROOT/scratch/rc2_window_tests, runner default out under
  scratch/; no api_key, no secrets, nothing outside the repo in the committed code.

## Checks run here (CPU only, one at a time)

- `python3 -m unittest tools.card_tests.rc2_window.test_window -v` - 9/9 OK in 69.7 s
  (scratch/review2_test_window.out): the whole five-step walk on this box, the failing step, the timeout
  with the group stopped, the restart skipping the finished step, both guard refusals, the verdict rule,
  and the new 2-chat/baseline pins. The plan names this one test module.
- HIP syntax check, the brief's exact command, never deferred:
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> rc 0, "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201",
  stderr empty (scratch/review2_hip_syntax_check.{out,err}) - 646/646, matching the coder's and the
  first review's runs. Compile-only, no card touched.
- No CUDA build owed: the plan names no CUDA target and the diff carries no CUDA/HIP source (the new
  folder is python/json/md; the fix pass touches none either).

## Plan conformance

Every item PLAN-rc2-window-scripts.md requires (no PLAN-UPDATE / RCA names further binding items), and
the prior review's FIX-FIRST now closed:

| plan item | state |
|---|---|
| one runner, resumable (finished step skipped, one JSON line per finished step, logs per step) | done - d338322493 (window.py) |
| 1. device parity: glm_model_test + nemochonk_model_test first by name, then nemochonk-device / glimmer / gpu labels | done - d338322493 (steps.py:257-259) |
| 2. every offered file (5 nc + 6 gl, paths as arguments) loads and answers; file off disk is "not here"; one greedy answer kept | done - d338322493 (steps.py:265-295) |
| 3. the five switches off/on: greedy identical?, tokens/s of 3x512 a side, sides rotated, alternating loads where the switch is read at load | done - d338322493 (switches.json; steps.py:304-366) |
| 4. NemoChonk layouts on 4 cards (default, TP2 x 2 stages, + expert parallel), one and two chats, per-card busy at 10 Hz | done - d338322493 + the fix 008bc7bebd (layouts.json; steps.py:370-415; busy_around steps.py:223-233) - the first review's finding 1 fixed and pinned |
| 5. Glimmer: verify pass timed at 4/8/16 rows, drafted vs undrafted greedy identical, draft acceptance, one and two chats | done - d338322493 (steps.py:419-483) |
| summary table (item \| off \| on \| change % \| identical? \| verdict; slower or not identical = "turn OFF by default") | done - d338322493 + bb8b6661a0 (window.py:320-366; steps.py:404-413) - the baseline row now carries itself |
| time limit per step with a clean stop of what the script itself started (own pids only) | done - d338322493 (window.py:245-316; steps.py:62-71) |
| clocks: measured runs under the llm-gpu-clocks lock; refuse to start unless the cards are held by us (card_hold check) | done - d338322493 (window.py:128-158) |
| test: fake server / fake ctest so the whole runner goes through without cards, incl. a failing step, a timeout, a restart in the middle | done - e5dd6accff + 008bc7bebd (fakes.py, test_window.py; 9/9 green, re-run in this review) |
| README with the one command | done - 0893f1e52c + f607c9a056 (README.md) |
| REPORT with expected minutes per step | done - da66ea57a6 (REPORT-rc2-window-scripts.md:69-77) |

Nothing was skipped or deferred by the coder; the prior round's FIX-FIRST is closed by 008bc7bebd.
Pushing is the manager's job - the branch's commits stand as the work.

## GPU work left to the manager (nothing GPU was run here)

The whole window is the GPU work, listed in tools/card_tests/rc2_window/README.md and FIX-REPORT.md:
step 1's ctest device-parity runs, step 2's 11 offered-file loads, step 3's five switches' A/Bs (30
loads), step 4's three NemoChonk layouts x one/two chats with per-card busy at 10 Hz, step 5's Glimmer
verify/identity/acceptance/chats - run with `card_hold.py take --cards 0,1,2,3` (or let the runner take
the hold) and the llm-gpu-clocks lock, per ref/CARD-WINDOW-2.md. None of it ran on this box: no GPU test
binary, no engine, no nvidia-smi/rocm-smi load. Also for the manager (not a blocker, outside this
worktree): the stray /data/llm/scratch/rc2_window_tests folder from the first pre-fix test run
(coder's open question 4; only the manager can delete it).

Rules checked: none touched (the diff is new test tooling under tools/card_tests/rc2_window/; no engine,
switch or SPEC rule behaviour changes - plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md both
absent from this worktree, re-verified)

Observations (no action): the baseline row's `identical` would read false if the default arm's own
chat-1 load failed (baseline_text stays None) - but the step's status is fail there anyway and the
summary's verdict column is informational, so no wrong "turn OFF" can ship from a passing run; the
conditional switches assertion in TestFullRun exercises the ON branch only on runs where `on >= off`
(~half, wall-time noise), the OFF branch being pinned deterministically by TestVerdicts either way.