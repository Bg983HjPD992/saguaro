# REPORT-nc-gl-draft-measure - the drafter's worth figured out: the model host's per-request draft line, tools/card_tests/draft_measure.py (how to run it in section 2), and the card run left to the manager

Task: execute `PLAN-nc-gl-draft-measure.md` - for one model config, decode a fixed prompt set (code, prose,
tool-call JSON, 32K context) solo with drafting OFF and ON (depth/block as shipped, then depth sweep
1..max), and report per prompt: tok/s, accepted tokens per verify, acceptance by draft position, verify step
time vs a plain step, draft step time, per-card busy % - read from the engine's own log/metrics lines (adding
a log line where one is missing, behind no switch, cheap), with unit tests on recorded log text; commit;
REPORT (how to run it).  Base: `saguaro/q1-int-14u` @ `712723e10` (1.4.0-beta.16).  Branch:
`saguaro/q1-nc-gl-draft-measure`.  Four commits, each named-path, no attribution lines:

| commit | what |
|---|---|
| `9ab0eee93` | the engine: the host loop's per-request draft line (always on, cheap) + `host_loop_test`'s case on it (step 1) |
| `2b6a007cf` | the tool: `tools/card_tests/draft_measure.py` + its unit tests on recorded log text (step 2) |
| `2c42921f7` | the tool's follow-up: each ON arm set beside the OFF arm's same prompt - "verify step time vs a plain step" made explicit |
| (this file) | the report, force-added past the shared `info/exclude` that names `REPORT-*.md` (the house way; the exclude was queried only through git, never read); the PLAN left uncommitted |

No GPU of any kind was touched: no CUDA/HIP binary built or run, no engine started, no `nvidia-smi` or
`rocm-smi` run.  Every test below is CPU-only.  The card run - the numbers themselves - is the manager's
(section 6).

---

## 1. What the engine gained (`9ab0eee93`)

NemoChonk and Glimmer are served by the model host (`saguaro-model`; driver `serve/model_host.py`,
`"engine": "model-host"`), not QFN - and the host had no per-request draft figures: the exit line's
totals and the `bdone` frame's two counters.  The plan needs, per request: tokens, decode wall time, verify
steps, drafts offered/accepted, acceptance by draft position, and the drafter's / verify step's time.

`runtime/sched`'s `HostLoop` now carries them per row (`host_loop.hpp`: `steps`, `solo_steps`, `draft_us`,
`decode_us`, `pos_ok`/`pos_tested` sized to the drafter's width) and prints one line per finished request
from `finish()` - always on, no switch, one line and a few increments per step (two clock reads around the
drafter's `propose()` and the model's `decode()`, per-position counts as the verify accepts its prefix):

```
[host] slot 0 done (length): 25 tokens in 3.1 ms, 9 steps; drafts 15 of 25 accepted (1.67 per step); accepted by position 1:8/9 2:7/8 3:0/8; 7 solo steps: verify 0.01 ms/step, draft 0.00 ms/step
```

That line is recorded from `host_loop_test`'s own run on this card, not hand-written - the unit tests parse
recorded lines of exactly this shape (drafted, OFF, cancelled, shared steps).

Booking rule: the drafter's and verify step's times are booked only on the steps the row ran ALONE on - a
step shared with other rows is never split, and `solo_steps` says how many were booked.  For solo
measurement (the tool asks one request at a time) `solo_steps == steps`; the field exists so a future
concurrent measurement can say how much of a row's time was exclusive (`host_loop_test` covers the
divergence: the 900-token case's 300 steps / 294 solo).

The new case found and fixed the one bug it hit: `admit()`'s `r = Row{}` reset wiped the per-position
counters (the first build segfaulted on the drafted seat's first case); the counters are re-sized with the
fresh row.  `host_loop_test`'s new case drives the toy family with drafting on and off and parses the
captured line: the fields equal the loop's own counters (the `bdone`'s offered/accepted, the position sums),
every step of a single-row run is solo, the timing fields are there, and the OFF run says "drafts 0 of 0"
with "accepted by position none".

---

## 2. The tool (`2b6a007cf` + `2c42921f7`)

`tools/card_tests/draft_measure.py` - one test copy of the config per arm (cardrun: own log, session folder
and out folder, no api_key, the TEST build's exe when `SAGUARO_TEST_EXE` names one; the host's `session_dir`
is a config key `test_config` does not know - it rewrites QFN's `--session-dir` argument - so the tool sets
it to the arm's own folder, fresh per run), the prompts asked solo, and every figure read off the engine's
own line (section 1) - never the tool's estimate.

**Arms.** `off` (`--draft 0`), `shipped` (the config's own `draft` width), then a depth sweep 1..max.  Max
is the shipped arm's EFFECTIVE width, learned from the serve log's `[saguaro] model host: ... drafts N`
line: the host clamps `--draft` to the drafter's own `max_drafts` - NemoChonk's MTP block `max_window - 1`
(`models/nemochonk/model/nc_model.cpp:120`; the plan's depth 3), Glimmer's DFlash-2 block less one 15
(`models/glimmer/glm_model.cpp:237`; `tools/glimmer/setup.py` `DRAFT = 15`) - so the config's raw width may
overstate it.  `--depths` ('3' / '1-3' / '1,3,5') when the config ships no width to learn from; a sweep
depth equal to the shipped width is skipped - that arm already ran at it.  The draft width is a load-time
flag, so one server per arm is the only honest comparison (`dflash_vs_mtp.py`'s `run_variant` does the same
per drafter).

**Prompts.** code, prose and a strict-JSON reply (dflash_vs_mtp's two plus JSON - acceptance differs by
token distribution and one prompt cannot tell the depths apart), plus a 32K-context body built once per run
on the first arm's server via `/tokenize` (park_build, sized under THIS request's reply cap) and reused by
every arm; `--ctx-tokens 0` skips it.  A prompt that cannot fit the config's context is a FAIL with the
guard's reason - never silently passed.

**Per prompt** (`row_line`, and `results.json`): tok/s (engine and wall), steps, accepted per verify,
acceptance by draft position, solo steps with verify/draft ms per step, per-card busy % (nc_parity's
`busy_sample` rule: rocm anchored on "use (%)", nvidia's `utilization.gpu`; `--vendor auto|nvidia|amd|none`,
"none" when the box has neither tool), and - `2c42921f7` - each ON arm set beside the OFF arm's same prompt:
the tok/s speedup, its verify step time against the PLAIN step's (the OFF arm's verify ms/step IS the plain
step's), its draft step time.

**PASS**: every arm started, every prompt that fits answered, the API's `completion_tokens` equal the line's
tokens, an ON arm offered drafts, the OFF arm offered none.  The numbers ride along as the evidence - a depth
that is correct but SLOWER is still a PASS here: this check produces the numbers the manager reads, it does
not pick the winner.

### How to run it (the plan's ask)

CPU unit tests (no card, no GPU; pass on this box):

```
/opt/llm/saguaro/.venv/bin/python tools/card_tests/test_draft_measure.py
```

The card run (the manager's, on a card box, from the repo root, with a NemoChonk or Glimmer model-host
config):

```
./tools/card_tests/draft_measure.py CONFIG --port 8099 [--max-tokens 256] [--ctx-tokens 32768] \
    [--depths auto|N|N-M|N,M,...] [--vendor auto|nvidia|amd|none] [--timeout 1800] \
    [--out scratch/draft_measure]
```

- Glimmer (config ships `draft: 15`): arms `off`, `shipped` (15), `d1`..`d14` x code/prose/json/ctx.
- NemoChonk (config ships `draft: 3`): arms `off`, `shipped` (3), `d1`, `d2` x the same prompts.
- A config shipping no draft width: pass `--depths` (e.g. `--depths 1-3`); `auto` has nothing to learn from.
- Everything lands under `--out`: per-arm folders (`config.json`, `engine.log`, `serve.log`),
  `results.json` (every row, the done lines verbatim, the comparison over off), and the one PASS/FAIL line.

---

## 3. Tests run and their results (all CPU-only)

1. **`host_loop_test`** - Debug and Release builds (`scratch/build-dm-dbg`, `scratch/build-dm`): OK on both
   seats (host and `gpu::fake`), and via its registered ctest entry (rc 0).  The case's recorded lines are
   the Python unit tests' fixtures (section 3.4).
2. **`host_place_test`** - the sibling host CPU test (same `HostLoop`): OK via ctest with its fixtures
   (`nemochonk_fixtures`, `glimmer_fixtures` build; rc 0).  Note: run directly - without ctest's fixture
   setup and an absolute `TMPDIR` - it fails on missing fixtures and a relative `$TMPDIR`; that is
   environmental, not the change (the suite's convention is ctest with `TMPDIR=scratch` from the source
   root; an absolute `TMPDIR=<worktree>/scratch` was used here to stay inside the worktree).
3. **The HIP syntax check** (the required one): rc 0 - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56,
   models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP
   compiles clean for gfx1201" (`scratch/hip-check.log`).
4. **`test_draft_measure.py`** - 32 tests OK (`scratch/test_dm.log`): the done-line parsing on RECORDED log
   text (drafted, OFF, cancelled, shared steps), the serve log's effective width (last over a restart,
   "None" and absent), the config's shipped width, the depth specs and their bad shapes, the sweep's
   de-dup, the busy figures (the GPU index never read as a busy %), park_build under the reply cap,
   `compare_over_off`, the verdict's every miss (the same reason on every arm said once), and `main()`'s
   arm planning over a fake `run_arm` (off, shipped, the learned sweep minus the shipped width,
   `results.json`, exit 0).
5. **CLI smoke**: a non-model-host config, `auto` with no width to learn from, and a bad depth all FAIL with
   their reason before any server starts.

Builds: cmake configure + the `host_loop_test` / `host_place_test` targets (Release and Debug).  The full
tree was not built here - the HIP syntax check covers every TU's compile.

## 4. `serve/test_model_host.py` - checked, not run

The new line is always on, so: what could it break?  `serve/test_model_host.py` was checked - it asserts no
host-stderr pattern the new line could trip (its only log assertion is a search-pattern regex for the
park/restore line, `test_model_host.py:132`; its stderr uses are error-context dumps and one "tokenizer is
missing" assertion on a failure path).  It was NOT run here: it starts the engine, which is outside this
run's rules.  `host_e2e_py` and `host_fake_cards_py` (the same module's ctest entries) are likewise unrun -
they too start engines, though they are CPU-only (`gpu::fake`).  They are the manager's to run (section 6).

---

## 5. Open questions (for the manager)

1. **The `qfn_engine.py` rule does not bind here.**  The run rule says never hand-edit
   `serve/qfn_engine.py` (edit `engines/qfn/serve/server.py` + run `tools/saguaro/extract_qfn_engine.py`) -
   NEITHER of those paths exists in this tree, and `serve/qfn_engine.py`'s own header says "This file is the
   source: edit it directly".  No QFN file was touched anyway (0-line diff): the change is in
   `runtime/sched`'s `HostLoop`, which serves the model host.
2. **NemoChonk's host config is the manager's.**  `tools/nemochonk/setup.py` is catalog-only (no
   `host_config`).  The tool learns the drafter's width from the serve log, so it works with any config
   shipping a draft width; one shipping none needs `--depths`.
3. **Busy % needs the box's tool.**  On a box with neither `rocm-smi` nor `nvidia-smi` (`--vendor none`) the
   rows record no busy figure and the verdict does not fail on it.  The plan asks busy % per card; it is
   reported wherever the box's tool answers.
4. **The 32K body is built once per run** (the first arm's `/tokenize`) and reused; its size is
   `--ctx-tokens` (default 32768).  If a config's context cannot hold it plus the reply cap, every arm
   reports the guard's reason for that prompt - a FAIL by design, never silently passed.
5. **`solo_steps == steps` for every arm of this tool** (requests are asked one at a time); the field only
   diverges under concurrent rows - a future measurement.  The toy test covers the divergence case.
6. **The engine's own full ctest** (the `host` label's Python entries included) was not run here - sections
   3-4.

---

## 6. What the manager must do on cards

1. **The measurement itself** - the plan's numbers:
   - Glimmer (DFlash-2): `./tools/card_tests/draft_measure.py <glimmer-config> --port 8099` ->
     `off`, `shipped` (15), `d1`..`d14` x code/prose/json/ctx32k.
   - NemoChonk (MTP depth 3): `./tools/card_tests/draft_measure.py <nemochonk-config> --port 8099` ->
     `off`, `shipped` (3), `d1`, `d2` x the same prompts.

   Read `results.json` (or the stdout lines): per prompt, tok/s, accepted per verify, acceptance by
   position, verify vs the plain step, draft ms/step, busy %.
2. **The builds on the card backends** (CUDA / HIP): the change is in `runtime/sched` (`host_loop.cpp`),
   compiled into `saguaro-model` and the host tests; syntax-checked for gfx1201 here, never built or run on
   a card.
3. **The `host` label's Python entries** (`host_e2e_py`, `host_fake_cards_py`) in a tests-on build -
   CPU-only (`gpu::fake`) but engine starts, unrun here (section 4).
4. **The engine's own ctest** under a tests-on build.

---

**Disclosure.**  One stray write outside the worktree happened early in the run, before the rule was
re-read: an empty scratch file at `/tmp/check_ctor.cpp` (a `cat >` typo).  It was never read or used, and it
is left in place because removing it would mean writing outside the worktree.  Nothing else outside the
worktree was read, listed or written.

*Four named-path commits (`9ab0eee93`, `2b6a007cf`, `2c42921f7`, this report force-added past the shared
`info/exclude` that names `REPORT-*.md` - queried only through git, never read), no attribution lines, the
PLAN left uncommitted; no GPU of any kind - no CUDA/HIP binary, no engine build or run, no `nvidia-smi` or
`rocm-smi`; every test CPU-only; nothing outside the worktree read, listed or written (the one stray `/tmp`
write disclosed above); relative paths only (the one exception: the venv's python); `scratch/` for every
build log and test output; named-path commits, no `git add -A`; no stash, no `pkill -f`/`pgrep -f`; the
plan's module one at a time; no sub-agents; no questions asked; no attribution lines.*