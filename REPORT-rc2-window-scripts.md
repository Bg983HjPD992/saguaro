# REPORT-rc2-window-scripts.md - the scripts for the rc2 card window on mangonel, written and dry-run WITHOUT cards

PLAN-rc2-window-scripts.md carried out step by step; ref/CARD-WINDOW-2.md is the list it implements. No card
touched on this box: no GPU test binary, no engine, no nvidia-smi/rocm-smi run (the test's PATH names
neither, so the busy sampler reads "none"); the manager runs the window later. Everything lives under
tools/card_tests/rc2_window/ (python, stdlib + the project's own helpers: cardrun's test copy / HTTP shapes
/ port-owner stop, draft_measure's BusySampler, DONE_RE done-line reading and its prompts). serve/qfn_engine.py
and engines/ untouched - no code outside the new folder.

## What changed (3 commits + this report)

1. d338322493 - the runner (window.py + steps.py + switches.json + layouts.json):
   - window.py: the one command. The guard refuses to start unless the cards are held by us (card_hold
     ProcessHold: our SAGUARO_HOLD_TOKEN inherited, or a hold this run takes itself; a foreign live hold is
     a HeldError -> refusal, exit 3) and unless the llm-gpu-clocks lock takes (--clocks-cmd, default
     `sudo -n llm-gpu-clocks lock`; refusal unless --allow-unlocked-clocks). One step per child process of
     its OWN process group (start_new_session), a per-step time limit (--limit NAME=SEC / --limit-all;
     defaults 45 min / 4 h / 3 h / 1.5 h / 1.25 h): on the limit the child's whole group gets SIGTERM then
     SIGKILL - only pids the script itself started - and the step is recorded "timeout". stdout+stderr tee
     to <out>/logs/<step>.log; each finished step is one JSON line in <out>/results.jsonl; a PASSed step is
     skipped on restart (fail/timeout run again); --force, --steps, --summary-only. The summary table
     (item | off | on | change % | identical? | verdict) into <out>/summary.md - slower or not identical
     ships "turn OFF by default".
   - steps.py, the five steps in the plan's order:
     1. device-parity: `glm_model_test` + `nemochonk_model_test` FIRST by name (`ctest -R`), then the
        `nemochonk-device`, `glimmer` and `gpu` labels (`ctest -L`), through --ctest-bin on --build-dir;
     2. files-load: every offered GGUF (paths as arguments: --nc-files x5, --gl-files x6) loads on a test
        copy of its family's config (--model-flag, default --model) and answers one greedy prompt, the
        answer kept under <out>/answers/; a file not on disk is "not here", not a failure;
     3. switches: switches.json's arms - NEMOCHONK_MMVQ_IL (0/1), NEMOCHONK_GDP_FUSED (0/1),
        NEMOCHONK_GDP_ROLLBACK (snapshot/replay), SAGUARO_GLM_MMVQ (0/1), SAGUARO_GLM_TP_FUSE (0/1) -
        greedy output identical?, tokens/s of 3 answers of 512 tokens a side (--measure-rounds /
        --measure-tokens), sides rotated per round; every switch here is read with getenv at load (the
        names and arms read off the tree: nc_model.cpp:1114/2082, mm_il_table.hpp:155, glm_model.cpp:233,
        env_switches.py), so the sides alternate loads - one server per answer; a "reload": false entry
        instead runs its sides interleaved in ONE session;
     4. layouts: layouts.json's NemoChonk arms on the window's cards - today's default (the config's own
        layout), TP2 x 2 stages (top-level `layout: tp-stages`, the model host's --layout), + expert
        parallel (NEMOCHONK_EP=1, nc_model.cpp:2069); one chat and two chats per arm; the per-card busy %
        sampled at 10 Hz beside each run (draft_measure.BusySampler at interval 0.1);
     5. glimmer: one verify pass timed at 4 / 8 / 16 rows (--verify-rows; the draft width is rows minus
        --rows-offset, default 1) read off the engine's own done line, drafted vs undrafted greedy
        identical, the draft acceptance (offered/accepted/acc per step/acceptance by position) off the same
        line, and one and two chats.
2. e5dd6accff - the card-less walk: fakes.py (fake_server: the HTTP shapes cardrun speaks - /health,
   /v1/models, /tokenize, /v1/chat/completions streamed and not - plus the host loop's done line in
   DONE_RE's shape written to the engine log, with knobs for a differing answer, a slower arm, a hang, a
   failed load, a ready delay and a self-ended lifetime; fake_ctest: ctest's output shape) and
   test_window.py.
3. 0893f1e52c - the README with the one command.

## Tests run and their results (CPU only, one at a time)

- `python3 -m unittest tools.card_tests.rc2_window.test_window -v` - 9 tests, ALL GREEN (61 s):
  the whole five-step runner goes through on this box (results.jsonl, per-step logs, answers kept, "not
  here" for a GGUF off disk, summary.md's table), a failing ctest step is recorded and the run goes on, a
  hanging step ends at its limit with its process group stopped (the fake servers' pids verified dead), a
  restart in the middle skips the finished step and finishes the rest, the guard refuses when the cards are
  held by someone else (a foreign live hold in the test's SAGUARO_HOLD_DIR) or when the clock lock does not
  take (and starts when the hold is ours / --allow-unlocked-clocks), and the summary's verdict rule ships
  "turn OFF by default" for a switch that answers differently or is slower.
- The HIP syntax check, never deferred, the brief's exact command:
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  - rc 0: app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192,
  tests/ 75/75, tools/ 2/2 - 646 sources clean for gfx1201 (scratch/hip_syntax_check.out). The run adds no
  HIP/CUDA source; the check is the tree's baseline, re-verified here.
- No CUDA build owed: the plan names no CUDA target and the diff touches no CUDA/HIP source.

## Expected minutes per step (the REPORT line the plan asks for; the defaults are these + slack)

| step | expected on mangonel's 4xT4 | default limit |
|---|---|---|
| 1 device-parity (4 ctest invocations) | 20-45 min | 45 min |
| 2 files-load (11 files: load 5-15 min each + one short greedy answer) | 1.5-3 h | 4 h |
| 3 switches (5 switches x 2 sides x 3 answers of 512 tok, alternating loads = 30 loads) | 2-3 h | 3 h |
| 4 layouts (3 arms x 1+2 chats = 6 loads, busy at 10 Hz beside each) | 1-1.5 h | 1.5 h |
| 5 glimmer (3 verify loads + 2 identity loads + 2 chat loads) | 45-75 min | 1.25 h |

## GPU work left to the manager (none run here)

The whole window IS the GPU work, listed in the README: the device-parity ctests on the card build, the 11
offered-file loads, the five switches' A/Bs, the three NemoChonk layouts x one/two chats, and the Glimmer
verify/acceptance/identity/chats - run with `card_hold.py take --cards 0,1,2,3` (or let the runner take the
hold) and the llm-gpu-clocks lock, per ref/CARD-WINDOW-2.md.

## Open questions

1. The verify-row widths (step 5) assume rows = draft width + 1 (--rows-offset 1, Glimmer's DFlash-2 max
   15 drafts = 16 rows); if the frozen rc2's verify window counts differently, the flag says so.
2. Step 4's "today's default" is whatever the mangonel NemoChonk config's own layout is; the tp2x2 arm
   assumes the config's devices are the window's 4 cards and that `layout: tp-stages` reaches the engine
   (serve/model_host.py passes --layout). The EP arm assumes NEMOCHONK_EP=1 is the switch's on-arm.
3. tokens/s in steps 3/4 is completion_tokens over the request's wall (prefill included); the glimmer step
   also carries the engine's own decode figures off the done line. If the manager wants decode-only tok/s
   for the switches, the done line is the place to read it from (the fake proves the reading).
4. The first (buggy) test run wrote its scratch under /data/llm/scratch/rc2_window_tests before the test
   module's ROOT was fixed to the worktree; the fix is committed and current runs stay inside scratch/,
   but removing that stray folder needs a path outside the worktree, which this run's rules refuse - the
   manager can delete /data/llm/scratch/rc2_window_tests.
5. GDP_FUSED / GDP_ROLLBACK / MMVQ_IL's arms are the env names the merged tree reads today; if the frozen
   rc2 renames or adds flag-based switches, switches.json's per-side "args" key carries them without a
   code change.