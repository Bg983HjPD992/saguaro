VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - nc-gl-draft-measure (local agent review, read-only)

Review of `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (four commits: `9ab0eee93` the model host's
per-request draft line + its `host_loop_test` case, `2b6a007cf` `tools/card_tests/draft_measure.py` + its unit
tests, `2c42921f7` the ON-arms-beside-the-OFF-arm comparison follow-up, `c1c1051d9` the REPORT; 6 files,
+1297/-4) against PLAN-nc-gl-draft-measure.md and REPORT-nc-gl-draft-measure.md. Every load-bearing claim was
re-verified first-hand, CPU-only, no GPU of any kind touched (no engine start, no CUDA/HIP binary, no
`nvidia-smi`/`rocm-smi` load).

## What was re-run first-hand (all CPU-only, logs under scratch/nc-gl-draft-measure-review/)

1. **`host_loop_test`** - both build trees current at HEAD (`cmake --build` says "no work to do"), then run
   directly: Release `rc 0` and Debug `rc 0`, both seats (the binary's `main()` runs `cases(false)` host and
   `cases(true)` gpu::fake - host_loop_test.cpp:631-633), each ending `host_loop_test: OK`. The run's own
   stderr carries the new line on every finish path, including a `(stop)` row with `0 solo steps` (the
   zero-denominator guard holds) and the 25-token/9-step/7-solo shared-steps shape.
2. **`tools/card_tests/test_draft_measure.py`** - the plan's named test module: 32 tests, `rc 0`, OK
   (scratch/nc-gl-draft-measure-review/test_dm-rerun.log), matching the report's count.
3. **The HIP syntax check** (the brief's exact command, never deferred): `rc 0`,
   "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6,
   src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" - byte-identical to the
   coder's scratch/hip-check.log. The plan names no CUDA build (this run is the plan's "CPU prep only"; the
   diff carries no CUDA source - the engine change is plain C++ in runtime/sched), so no CUDA build was run
   here; the card-backend builds stay listed for the manager below, per the report's section 6.2.
4. **The fixtures' provenance** - the Python tests' "recorded log text" claim checked against the tree: the
   DONE_SHARED fixture ("900 tokens in 15.9 ms ... 294 solo steps") matches a line actually recorded in the
   coder's scratch logs verbatim (the solo count varies 294/295/296 across runs - the shared-steps divergence
   is real); the DONE_CANCEL fixture matches a recorded `(cancel)` line; the DONE_DRAFTED counts
   (25/9/15/25/1.67, 1:8/9 2:7/8 3:0/8, 7 solo) match recorded lines. All 100 done lines my own re-run of
   `host_loop_test` printed parse cleanly through `DONE_RE` (checked by calling `parse_done_line` on each).
5. **The report's citations** - every one verified in the tree: the host clamps `--draft` to the drafter's
   `max_drafts` (app/model_host/host_main.cpp:598, runtime/sched/src/host_loop.cpp:22); the serve log's
   "drafts N" line is that effective width (serve/server.py:13034-13035 reading the host's info frame);
   NemoChonk's MTP width `max_window - 1` (models/nemochonk/model/nc_model.cpp:120); Glimmer's DFlash-2
   `block - 1` (models/glimmer/glm_model.cpp:237) with `DRAFT = 15` (tools/glimmer/setup.py:50);
   `dflash_vs_mtp.py`'s `run_variant` does start/stop one server per drafter (tools/card_tests/dflash_vs_mtp.py:165-168);
   `serve/test_model_host.py` cannot be tripped by the new line (its only log assertion is the park/restore
   regex at :132, its stderr uses are error-context dumps and the failure-path "tokenizer is missing" at :331);
   open question 1's paths - `engines/qfn/serve/` and `tools/saguaro/extract_qfn_engine.py` - are both absent
   from this tree, and serve/qfn_engine.py's own header says "This file is the source: edit it directly";
   the report's TMPDIR disclosure matches the logs (hpt-ctest.log's one failure is
   "temp_directory_path: No such file or directory [scratch]" - the relative-TMPDIR environment issue the
   report names; hpt-ctest2.log and final-ctest.log pass with the absolute TMPDIR).
6. **Commit hygiene** - four named-path commits (3 engine/test files, 2+2 tool files, 1 report file), author
   Ken Sanislo only, zero Co-Authored-By / Claude-Session / Assisted-by trailers (grepped), the report
   force-added past the shared info/exclude (the house pattern; PLAN left uncommitted/ignored as stated).

## The engine change (9ab0eee93) - correctness

- **Counters in range.** `pos_ok`/`pos_tested` are sized to the CLAMPED `cfg_.max_draft` (host_loop.cpp:26-29,
  after the clamp at :22-23) and indexed by `d < n` where `n = nd[i] <= want[i] <= cfg_.max_draft`
  (host_loop.cpp:426, :508-511). No out-of-range write on any path, drafting on or off (off: zero-size
  vectors, the loop never runs).
- **The row-reset fix is correct and complete.** `admit()`'s `r = Row{}` (host_loop.cpp:198) does wipe the
  vectors - the report's segfault - and both are re-sized with the fresh row immediately after (:199-200). The
  constructor sizes them once at load (:26-29). `fail()` never reuses a row without `admit()`'s reset. The
  `host_loop_test` new case (host_loop_test.cpp:530-627) drives the drafted seat through exactly this path.
- **Solo booking.** Draft time (:417-422) and verify time (:465-475) are booked only when `live.size() == 1`;
  a shared step is never split, and `solo_steps` says how many were booked. The finish() line divides by
  `solo_steps` only under a `> 0` guard (:596-598) - the 0-solo `(stop)` row in my re-run log prints 0.00, no
  division by zero. `steps` counts every step the row took part in (:471), so the shared case reports both.
- **Threads / locks / interleaving.** No lock is added or acquired: every touched Row field is loop-thread
  only (`admit`/`decode_all`/`finish` all run from `step()` on the sched thread; `submit`/`cancel` touch only
  `in_submit_`/`in_cancel_` under `mu_`). The new line is one `fprintf(stderr, ...)` per finished request
  (:590-598) on the same thread as the other `[host]` lines - no interleaving surface.
- **Feature OFF.** The plan explicitly requires the line "behind no switch", so the always-on stderr line
  stands in place of the generic OFF-unchanged rule for that line; everything else on the OFF path is a few
  counter increments and two `Clock::now()` reads per step - tokens, sampling, state and the wire are
  untouched, and the C++ OFF case pins "drafts 0 of 0 accepted" / "accepted by position none"
  (host_loop_test.cpp:617-622). The per-position loop and the draft-timing block are inside the `drafter_`
  guards, so an OFF host pays nothing but the counters and the line.
- **The line is cheap, as the plan asks**: one line per finished request, two clock reads around `propose()`
  and `decode()` per step, per-position increments already made by the verify loop.

## The tool (2b6a007cf + 2c42921f7) - correctness

- **Parsing.** `DONE_RE` (draft_measure.py:76-80) matches the engine's format string exactly (verified
  against 100 real lines, above); `parse_done_line` returns None on anything else, `last_done_line` takes the
  newest (a stale mark can hold more than one); `DRAFTS_RE` (:83) matches serve/server.py:13034's line and
  reads the effective width, last-over-restart, "None" and absent both reading as nothing to learn
  (test_draft_measure.py:128-138).
- **Arms and sweep.** off / shipped / 1..learned-minus-shipped; the learned width comes from the serve log
  (the host's own clamp, host_main.cpp:598), falling back to the asked width with a printed note when the log
  holds no line (draft_measure.py:527-532); `--depths` shapes parsed and bad shapes refused before any server
  starts (:494-506); a sweep depth equal to the learned width is dropped (:191) - tested
  (test_draft_measure.py:337-367 drives `main()` over a fake `run_arm` and pins the exact arm list
  off/shipped(15)/d1/d2 with learned_max 3).
- **One server per arm**, fresh session folder per arm (draft_measure.py:324-335) - the draft width is a
  load-time flag, so this is the only honest comparison; `cardrun.test_config` (cardrun.py:213) keeps the copy
  out of the production var dir and pops `api_key`; the host's `session_dir` config key is set because
  `test_config` only rewrites QFN's `--session-dir` ARGUMENT (verified: model_host.py:61-66 passes the key,
  cardrun.py:233-237 rewrites the argument).
- **Prompts.** code/prose are dflash_vs_mtp's two verbatim; the 32K body is built once per run on the first
  arm's server via `/tokenize` (park_build.build, sized under THIS request's reply cap by the temporary
  MAX_TOKENS override, restored after - draft_measure.py:271-281, pinned by test_draft_measure.py:219-231);
  a prompt that cannot fit the context is a FAIL row with the guard's reason, never silently passed
  (:353-360).
- **The plan's figures, all from the engine's own line**: tok/s (engine's done-line totals + wall), accepted
  per verify, acceptance by position, solo verify/draft ms per step, per-card busy % (nc_parity's rule: rocm
  anchored on "use (%)", nvidia's `utilization.gpu`, >100 not busy, "none" degrades without failing -
  :194-226, tested), and - 2c42921f7 - each ON arm beside the OFF arm's same prompt: speedup, verify ms vs
  the PLAIN step's (the OFF arm's verify ms/step IS the plain step's), draft ms (:412-436, tested
  :311-329). The verdict's every miss is named with arm+prompt, the same reason on every arm said once
  (:439-475, tested :234-283).
- **No paths outside the repo** in the diff (out defaults under scratch/; cardrun's ROOT is the repo root,
  cardrun.py:53; the only absolute-path strings are the sanctioned venv python in a docstring and an exe-name
  parsing fixture at test_draft_measure.py:152); **no secrets** (the test copy drops `api_key`).
- **The 2c42921f7 deletions** (4 lines) are the tool's own docstring rephrase and the results-dict line
  reformat - no pre-existing file or test lost a line; the whole diff is additive against the base.

## Tests that exercise the change

- The C++ case (host_loop_test.cpp:530-627) captures the engine's real stderr over a live single-row run on
  both seats and pins: the line exists, "(length)", the token count, drafts accepted/offered equal to the
  `bdone` frame's own counters, steps > 0, solo == steps for a one-row run, the position pairs summing to
  accepted/offered, and the OFF run's "drafts 0 of 0"/"none"/plain-step time. It found and the fix answers
  the row-reset segfault the report names.
- The Python suite (32 tests) parses RECORDED log text (provenance verified above), the serve log's width,
  the config's shipped width, depth specs and their bad shapes, the sweep de-dup, busy figures (the GPU index
  never read as a busy %), park_build under the reply cap, `compare_over_off`, the verdict's every miss, and
  `main()`'s arm planning over a fake `run_arm`. Nothing answered-by-the-engine was weakened: every test file
  change is additive.

## Findings (by severity - none blocking)

- **N1 (nit, disclosed deviation - the manager's call).** The plan's prompt set names "tool-call JSON"; the
  tool's third prompt is a strict-JSON REPLY ("Reply with ONLY one JSON object ...", draft_measure.py:67-68).
  The deviation is disclosed (the tool's docstring :27-30 and the report both say "a strict-JSON reply"), and
  it follows the tree's card-tool convention (tools/card_tests/spec_pipe_exact.py:74 uses the same shape); no
  card tool carries a tool-call prompt, though tools/quality_score.py:94 keeps a five-task tool-call set the
  manager can draw on. The plan's stated purpose - acceptance differs by token distribution, one prompt
  cannot tell the depths apart - is served by a JSON-shaped prompt; a true tool-call prompt is a small
  PROMPTS addition if the manager wants that exact distribution. Flagged here so it is the manager's decision,
  not a silent substitution.
- **N2 (nit, measurement semantics, disclosed in code).** `draft_us` is booked only on solo steps where the
  drafter actually ran (host_loop.cpp:411-422 - inside `if (!reqs.empty())`), while `solo_steps` counts every
  solo verify step (:474); near a request's end (`left <= 0`, :397-398) the drafter is skipped, so the line's
  "draft ms/step" averages over steps with no draft and reads slightly low. The comment at :417-418 states
  the booking rule, every arm of a run carries the same bias, and depth comparisons are unaffected; the plan's
  "draft step time" is reported. No action owed.
- **INFO 1.** The always-on line stands in place of the generic "feature OFF = unchanged" rule because the
  plan names it: "add a log line where one is missing, behind no switch, cheap" (plan, line 6). The OFF path
  otherwise changes nothing observable but the counters and the line (above).
- **INFO 2.** The report's disclosure: one stray write outside the worktree during the coder's run (an empty
  `/tmp/check_ctor.cpp` from a `cat >` typo, never read or used, left in place). Honest, disclosed, no effect
  on any committed file; the file is outside this worktree, so removing it is the manager's if wanted.
- **INFO 3 (theoretical).** `effective_draft` takes the LAST "[saguaro] model host: ... drafts N" match
  (draft_measure.py:128-137); an engine INFO line printed under that prefix carrying a "drafts N" tail could
  in principle contaminate the learned width. No such emitter exists in the tree today (the prefix carries the
  startup line, the quit notes, and engine INFO msgs); noted only so the manager knows the failure mode if a
  future INFO line ever says it.

## Plan conformance

The plan is one paragraph (no numbered items); its clauses, each checked against the commits:

| # | plan clause | state | where |
|---|---|---|---|
| 1 | `tools/card_tests/draft_measure.py` for one model config | done | 2b6a007cf (tool), 2c42921f7 (comparison follow-up) |
| 2 | fixed prompt set: code, prose, tool-call JSON, 32K context | done - code/prose/JSON/32K all in the set; the JSON prompt is a strict-JSON reply where the plan's shorthand says tool-call JSON (disclosed in tool + report; nit N1, the manager's call) | 2b6a007cf (draft_measure.py:64-71, 271-281) |
| 3 | solo decode, drafting OFF and ON, depth/block as shipped then sweep 1..max | done - off / shipped / sweep arms, effective width learned from the serve log, sweep depth equal to shipped dropped | 2b6a007cf (draft_measure.py:478-538) |
| 4 | per prompt: tok/s, accepted per verify, acceptance by draft position, verify step time vs a plain step, draft step time, per-card busy % | done - all six off the engine's own line (busy % wherever the box's tool answers, report open Q3); the plain-step comparison made explicit in the follow-up | 2b6a007cf + 2c42921f7 (draft_measure.py:369-436) |
| 5 | numbers read from the engine's own log/metrics lines; add a log line where none exists, behind no switch, cheap | done - the host had no per-request draft figures (only the bdone counters and exit totals); HostLoop's finish() now prints one always-on line | 9ab0eee93 (host_loop.cpp:578-598) |
| 6 | unit tests on recorded log text | done - 32 tests, fixtures verified as lines the engine really printed (above) | 2b6a007cf (test_draft_measure.py) |
| 7 | commit | done - four named-path commits, no attribution lines | 9ab0eee93, 2b6a007cf, 2c42921f7, c1c1051d9 |
| 8 | REPORT (how to run it) | done - section 2 carries the run commands for both families | c1c1051d9 (REPORT section 2) |

No clause was skipped or deferred by the coder; the card run itself is the plan's own "post-rc1 card window
(manager)" (plan line 2), not a coder item.

Rules checked: VER-6 (spec.lock:168 - the review conformance rule this file carries: the conformance table and
the rules-checked line, enforced by tools/review_lint.py on this file). plans/arch-next/SPEC-saguaro.md is
absent from this worktree (verified); no other SPEC rule governs this change (no spec file in the tree; the
change touches the model host's log line and a card tool).

## Left for the manager (GPU / card window - nothing here ran a GPU)

1. The measurement itself (the plan's numbers): `draft_measure.py` on a Glimmer config (off/shipped 15/
   d1..d14 x code/prose/json/ctx32k) and a NemoChonk config (off/shipped 3/d1/d2), per REPORT section 6.1.
2. The CUDA / HIP builds of `saguaro-model` and the host tests on the card backends (REPORT section 6.2 -
   the plan names no CUDA build this run and the diff carries no CUDA source; the HIP syntax check was re-run
   clean here, above).
3. `host_e2e_py` / `host_fake_cards_py` - the `host` label's Python entries (CMakeLists.txt:3529-3538), which
   start the engine (CPU-only gpu::fake but engines start, outside this run's rules); `serve/test_model_host.py`
   was checked against the new line, not run (REPORT sections 4, 6.3).
4. The engine's own ctest under a tests-on build (REPORT section 6.4).
5. N1's decision: whether the prompt set should carry a true tool-call prompt (one PROMPTS addition).
6. INFO 2's stray `/tmp/check_ctor.cpp` - removable by the manager if wanted (outside this worktree).

## Hygiene

REVIEW-RESULT.md the only file written and committed (named-path `git add -f` past the shared info/exclude,
the house pattern); no code, plan, config, test or fixture edited; no BLOCKED.md (every step this review owes
was doable here and was done); relative paths only (the one exception: the brief's HIP toolchain arguments and
the sanctioned venv python); scratch/nc-gl-draft-measure-review/ for every log; the plan's test modules run one
at a time; no GPU/engine/nvidia-smi/rocm-smi load; no cd, no cd .., no git stash, no pkill -f/pgrep -f; no
sub-agents; no questions asked; no Co-Authored-By / Claude-Session / Assisted-by lines; no `git add -A`;
nothing pushed (the manager's job).