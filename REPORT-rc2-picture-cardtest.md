# REPORT - rc2-picture-cardtest: one script that proves GitHub PRs #35, #36, #37 on a real card

Task: `PLAN-rc2-picture-cardtest.md`. Role: coder. No GPU used, no engine files touched, nothing committed
outside this worktree. Branch `saguaro/q1-rc2-picture-cardtest` (base `8487ff3539`).

## What changed

One new card test and its fake-server unit test, plus this report. The test talks to a **running** Saguaro
over HTTP only (stdlib only), so the same file proves the three picture fixes on T4, P40, RX 9070 XT and the
Mac without a rebuild per card.

| file | lines | what it is |
|---|---|---|
| `tools/card_tests/picture_beside.py` | 701 | the card test: 6 checks, one `PASS`/`FAIL`/`SKIP` line each with numbers, exit code, total + per-request time limits |
| `tools/card_tests/test_picture_beside.py` | 514 | unittest against a fake Saguaro on 127.0.0.1 (26 tests, ~16 s, well under the 30 s budget) |
| `REPORT-rc2-picture-cardtest.md` | - | this report |

Commit: `55637c26fe` - "tools/card_tests/picture_beside.py: one HTTP-only card test that proves GitHub PRs
#35, #36, #37 on a real card". The commit is **tool-only** (`git show --stat` lists just the two files above),
so - as the plan requires - no engine file is touched and no engine build is needed for this task.

The three fixes themselves are **not** copied and **not** on this branch. They live on `saguaro/q1-pr-35-37`
and are pure C++ in `engines/qfn`:

- `fc1969ef29` (#35) - a picture prompt no longer joins the reads beside the slots where its picture was
  dropped. The bug: `"\x01BGENI "` - the hex escape `\x01B` swallows the `B` (one byte `0x1B`), so the
  `rfind` test never matched and, with other requests running, a picture was read as a queued piece without
  its embeddings/positions/keys. Fixed by splitting the literal `"\x01" "BGENI "`. This is the
  `adm_multi_run` path, i.e. it needs `SAGUARO_SLOT_ADMIT_MULTI=1`.
- `dcd2d80076` (#36) - a picture conversation resumes past its first picture on the slot admission path.
- `7458d3eaa4` (#37) - a `VRECLAIM` no longer holds the reads that hold the loan it waits for.

## What the script checks

Six checks, mapped to the three PRs (`ref/PR35.md`, `ref/PR36.md`, `ref/PR37.md`). Pictures are solid
colours made in the script (PNG written with `struct` + `zlib`, no image library); the answer must name the
colour. Reuse is read from whatever the server returns (`usage.prompt_tokens_details.cached_tokens` /
`timings.cache_n`).

1. `35 picture beside traffic` - two long text requests are answering, a third request with a picture
   arrives; the picture must be answered (colour named), not dropped.
2. `35 two pictures at once` - two picture requests concurrently.
3. `36 picture chat reuse` - a ~4K-token picture chat over 4 turns; each turn's re-read prompt tokens must
   be only the new turn's (the past picture is not re-read).
4. `36 another picture` - the same history with ANOTHER picture must NOT reuse past the picture, and the
   answer must name the new colour.
5. `36 text chat reuse` - a text chat beside it keeps its reuse.
6. `37 encoder idle stop beside long reads` - one picture, then three long (~20K-token) different prompts
   while the picture encoder's idle stop comes; all three finish, no "no progress" abort, server still
   healthy.

Behaviour the plan asked for, all implemented: asks `/health` first (readiness, model, context, whether
pictures are served) and **refuses while another request is running**; one line per check with numbers;
exit code `0` all-PASS / `1` any FAIL / `2` refusal (server busy, not ready, bad arguments); a total time
limit (default 600 s) and per-request limits; **never prints the key** (`--key-file` is sent, not echoed).
For #37 it prints the setting that shortens the encoder's idle stop - the run config's
`vision.elastic_idle_s` (30 s default) - as a **hint** and never changes any config.

## Tests run and results (this coder, no GPU)

- **Unit tests** - `python3 tools/card_tests/test_picture_beside.py`
  -> `Ran 26 tests in 15.948s ... OK` (re-run fresh for this report). Also passes under the repo's discovery
  `python3 -m unittest discover -s tools -p "test_*.py"`. The fake server scripts reuse as fixed / broken /
  none and decodes the script's PNGs, so every branch (including the SKIP and refusal paths) is exercised.
- **Dry run** - the same fake server with all defaults prints the 6 `PASS` lines and exits 0; the picture
  chat reaches ~4K tokens with each turn re-reading only its own, and the `vision.elastic_idle_s` hint is
  printed.
- **HIP syntax check** (standing check; this task adds no C++, so it is not a regression gate for the
  change) -
  `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> `EXIT=0`, "HIP compiles clean for gfx1201" (app 2, engines/qfn 264, ggml 56, models 36, runtime 14,
  scratch 6, src 192, tests 75, tools 2 - 647 files, no fail/error/warning). Log: `scratch/hip_check.log`.

## How to run it on a real card (exact commands)

### Prerequisites

- **Engine built from `saguaro/q1-pr-35-37`.** All three fixes are C++-only in `engines/qfn`, so a PASS is
  only meaningful against that build. Point the test config's `exe` (or `SAGUARO_TEST_EXE`, which
  `cardrun.test_exe` honours) at the fixed binary. Against the unpatched `q1-rc2` build, #35/#36 should
  FAIL and #37 may stall - which is exactly the distinction the test draws.
- **A vision model that serves pictures** (Qwen4 with its `mmproj`). `/health` must report `images: true`;
  the script SKIPs #37 (and cannot run the picture checks) otherwise.
- `picture_beside.py` is standalone (stdlib only, no repo imports) - run it from this worktree, or copy the
  single file to the card box.

### Start a 2-chat test server on another port

The repo's way (`cardrun.CardServer.start`) is `python -m serve.server --config <test-copy> --port <port>`.
For Qwen4/QFN, concurrency is the config's **top-level `"parallel": N`** key, which
`serve/qfn_engine.py:parallel_args` turns into the engine's `--batch N` (the PRs were measured at
`"parallel": 4`; this test's minimum is 2). The test copy gets its own port, log and session folder, no
`api_key`, and the fix's env switches (`serve/server.py:child_env` applies a config's `env` keys to the
engine, overlaying the shell's).

Run from the repo root of the `saguaro/q1-pr-35-37` checkout, with the card's Qwen4 run config to hand
(the fixtures under `tests/fixtures/live_configs/` show the shape, e.g. `mortar-qwen4-hip.json`):

```bash
mkdir -p scratch/picture-beside
python3 - <<'PY'
import sys, json
sys.path.insert(0, "tools/card_tests")          # cardrun resolves its own card_hold from tools/
import cardrun
cfg = json.load(open("saguaro-qwen4-35b-a3b.json"))   # <-- THIS card's Qwen4 run config (yours may differ)
tc = cardrun.test_config(cfg, "scratch/picture-beside", 8099)  # own log/sessions, no api_key, port 8099
tc["parallel"] = 2                              # 2 chats at once  (PRs measured at 4; raise toward 4 if #35 is tight)
env = tc.setdefault("env", {})
env["SAGUARO_SLOT_ADMIT_MULTI"] = "1"           # the #35 read path (adm_multi_run); prerequisite for the two below
env["SAGUARO_BATCH_READS"] = "1"                # the PRs' setting
env["SAGUARO_READ_YIELD"] = "1"                 # the PRs' setting
# #37: to land the encoder's idle stop inside the test's window, lower it on THIS copy (the script only hints):
# tc.setdefault("vision", {})["elastic_idle_s"] = 10
json.dump(tc, open("scratch/picture-beside/config.json", "w"), indent=1)
print("wrote scratch/picture-beside/config.json: port 8099, parallel 2, no api_key")
PY

# start it (the env switches ride in the config's env key; exporting them in the shell works too):
python3 -m serve.server --config scratch/picture-beside/config.json --port 8099

# wait for /health to be ok (the script also waits, up to --ready-timeout 120):
curl -s http://127.0.0.1:8099/health            # until {"status": "ok", ..., "images": true, ...}

# run the card test (no --key-file: the test copy has no api_key):
python3 tools/card_tests/picture_beside.py --url http://127.0.0.1:8099
```

Useful flags: `--only 35` / `--only 36,37` to run a subset; `--key-file F` against a keyed server (the key
is sent, never printed); `--total-timeout`, `--request-timeout`, `--ready-timeout` to bound a slow card.
Stop the test server with Ctrl-C (or kill the pid `cardrun` leaves under `scratch/picture-beside/`).

Exit code: `0` all PASS, `1` any FAIL, `2` refusal (server busy with another request, not ready, no
pictures, bad arguments).

## GPU tests left to the manager (the actual card runs)

This coder used **no GPU** and ran **no real card** - only the fake-server unit test and the HIP syntax
check above. The manager runs `picture_beside.py` against a 2-chat `saguaro/q1-pr-35-37` server on each
card and records the 6 PASS/FAIL/SKIP lines plus the exit code:

- **Tesla T4**
- **Tesla P40** - the PRs' box (2x P40); the only place the fixes were measured before.
- **RX 9070 XT (AMD, gfx1201)** - the PRs tested **no AMD**.
- **Apple Mac (metal)** - the PRs tested **no Mac**.

T4, AMD and Mac are therefore new coverage for these three fixes; a PASS or FAIL there is first evidence.

## Open questions

1. **`parallel` 2 vs 4.** The plan asks for a 2-chat server; the PRs were measured at `"parallel": 4`. At
   2, #35's overlap (the picture admitted while another text is still reading) is timing-tight. The script
   does not set concurrency - the server does - so if #35 is flaky on a card, raise the test copy's
   `"parallel"` toward 4.
2. **#37 idle-stop timing.** The encoder's idle stop is 30 s by default (`vision.elastic_idle_s`). The
   three ~20K reads must span that stop for it to actually fire; on a fast card they may finish first and
   #37 would pass (or SKIP) without exercising the stop. The script prints the key as a hint and never
   changes the config - the manager can lower `vision.elastic_idle_s` on the test copy (snippet above) to
   land the stop inside the window.
3. **Engine provenance.** Confirm the test copy's `exe` / `SAGUARO_TEST_EXE` is the `saguaro/q1-pr-35-37`
   build, not the rc2 build; otherwise a "PASS" would be reading the wrong code.
4. **Reuse telemetry per backend.** #36's reuse assertion reads `usage.prompt_tokens_details.cached_tokens`
   / `timings.cache_n`. If a backend does not report those fields, the reuse check may SKIP or be unable to
   assert - worth confirming each card reports reuse numbers.
5. **`scratch/` is gitignored** (line 25 of `.gitignore`), so the test copy, its logs and
   `scratch/hip_check.log` stay out of the repo; nothing here needs committing except this report.