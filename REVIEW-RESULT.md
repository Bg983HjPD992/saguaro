VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - rc2-picture-cardtest (read-only review)

Scope: `git diff 8487ff353982da845e1e14a5e42df0c0449da889..HEAD` = three NEW files only -
`tools/card_tests/picture_beside.py` (701 lines, commit `55637c26fe`),
`tools/card_tests/test_picture_beside.py` (514 lines, same commit), `REPORT-rc2-picture-cardtest.md`
(commit `0b7bda2cce`). No existing file is touched, so every pre-existing behaviour is byte-identical
(the "feature OFF" rule holds by construction); `serve/qfn_engine.py` and all engine files are untouched,
the generated-file rule is not engaged, and the plan's "no engine build" holds (the diff carries no C++).

## Plan conformance

The plan (PLAN-rc2-picture-cardtest.md) names no PLAN-UPDATE or RCA as binding, and none exists at the
worktree root. Its requirements, item by item:

| item required by the plan | state |
|---|---|
| `tools/card_tests/picture_beside.py --url ... [--key-file f] [--only 35,36,37]` | done (`55637c26fe`; flags at picture_beside.py:630-651) |
| talks to a running Saguaro over HTTP only, stdlib only, works for T4, P40, RX 9070 XT and the Mac | done (`55637c26fe`; imports picture_beside.py:51-61 are all stdlib - urllib/json/zlib/struct - no repo import, no platform-specific code) |
| #35: two text requests answering, a third with a picture arrives; solid colours made in the script (PNG written with zlib); 6 colours; the answer must name the colour; also two picture requests at once | done (`55637c26fe`; run35 picture_beside.py:336-393 - six COLORS (:66-73), solid_png written with struct+zlib (:101-117), the pair-at-once half at :372-393) |
| #36: a ~4K-token picture chat of 4 turns; each turn's re-read prompt tokens (from usage / timings, whatever the server returns) must be the new turn's only; the same history with ANOTHER picture must NOT reuse past the picture and the answer must name the new colour; a text chat beside it keeps its reuse | done (`55637c26fe`; run36 :396-530; read_figures :244-260 reads both spellings the real server emits - `timings.cache_n` serve/server.py:8544 and `usage.prompt_tokens_details.cached_tokens` serve/server.py:8824) |
| #37: one picture, then three long different prompts (~20K tokens each) while the encoder's idle stop comes; all three finish, no "no progress" abort, server still healthy; the setting that shortens the stop printed as a hint, configs never changed | done (`55637c26fe`; run37 :533-584; the hint names `vision.elastic_idle_s`, a real setting - docs/SETTINGS.md:2995, serve/qfn_engine.py:3806 - and the script never writes any config) |
| one line per check PASS / FAIL / SKIP with numbers | done (`55637c26fe`; Run.emit picture_beside.py:285-292, six checks across run35/run36/run37) |
| exit code, a total time limit (default 10 min) and per-request limits | done (`55637c26fe`; main :654-697 - 0 all-PASS / 1 any FAIL / 2 refusal; `--total-timeout` default 600 s, `--request-timeout` default 300 s) |
| asks /health first and refuses if other requests are running | done (`55637c26fe`; wait_ready :597-614 then refuse_if_busy :617-627; against the real server: /status carries `busy`/`queued` serve/server.py:4599, 7581-7582 and /health carries `images`/`max_context`/`model`/`version` serve/server.py:10147-10153) |
| never prints the key | done (`55637c26fe`; the key rides only in the Authorization / x-api-key headers :178-183; unit-tested test_picture_beside.py:484-502) |
| unittest with the fake server, under 30 s | done (`55637c26fe`; reviewer re-ran it fresh: 26 tests in 15.1 s, OK - scratch/review_unit_tests.log) |
| no engine files touched, so no engine build | done (`git show --stat 55637c26fe` lists just the two tool files; the whole diff is three new files) |
| REPORT: the exact commands, incl. how to start a 2-chat test server on another port | done (`0b7bda2cce`; REPORT-rc2-picture-cardtest.md:87-130; its pieces verified real: `serve/server.py --config/--port` serve/server.py:12821, 12832, 13404; `cardrun.test_config` tools/card_tests/cardrun.py:252; a config's `env` keys applied to the engine by `child_env` serve/server.py:4038-4051; top-level `"parallel": N` -> `--batch N` serve/qfn_engine.py:4450) |

No required item was skipped or left for later by the coder.

## Findings by severity

Nits (none blocks the merge; all are in the new tool only):

1. **picture_beside.py:368** (same pattern at :380, :454, :505) - the colour check rebuilds the alias
   tuple as `(name, rgb, (name,))`, so the COLORS table's own "violet" alias for purple (:72) is never
   accepted in a run: a model answering "violet" to the purple picture FAILs that round even though it
   named the colour, against the plan's "the answer must name the colour". The direction is safe (it can
   only fail a round that named the colour, never pass a dropped picture), but on a real card it would
   FAIL a correct run, and the FAIL line prints no answer text to show why (nit 3). The unit tests cannot
   see it: the fake server always answers with the canonical name (test_picture_beside.py:268-270).
   Passing the COLORS entry through instead of rebuilding it fixes all four call sites.
2. **picture_beside.py:185-194 with :674-686** - `Client._open` catches `HTTPError` only; a server that
   is not listening (connection refused / socket timeout - `URLError`) escapes `wait_ready`,
   `refuse_if_busy` and `model_id` as an unhandled traceback and exit 1, while the script's own contract
   reserves 1 for "a check FAILed" and 2 for a refusal. The documented runbook (curl /health until ok
   before running) keeps the intended flow off this path, but catching `URLError` would complete the
   plan's "asks /health first and refuses".
3. **picture_beside.py:388-391** - the #35 PASS/FAIL line prints counts but not the model's answers, so
   a card FAIL carries no evidence of what was answered (relevant to nit 1: "violet" and a dropped
   picture are indistinguishable from the line). The #36 lines do print `answer[:20]` (:457, :511).
4. **Observation, test coverage** - the "36 another picture" FAIL arm has no unit test: the fake
   server's "was replaced" branch (test_picture_beside.py:229-231) hardcodes `reused=0` and the correct
   colour, so no knob fails that arm. Its PASS arm and semantic check are covered (:450-457), and the
   chat-reuse FAIL arm is covered via `reuse_mode="broken"` (:436-441), which really fails for the right
   reason (the broken server's small `reused` cannot satisfy `read <= growth + margin` at turn 2).

Brief's checklist, each item checked against the diff:

- **Correctness**: the PNG builder is a valid 8-bit truecolour PNG (verified by the test's independent
  decoder, test_picture_beside.py:51-72); the reuse arithmetic (`read <= growth + margin`,
  `reused >= prev_prompt - margin`, picture_beside.py:462, 528) matches the plan's "the new turn's
  only"; `_take`'s join is bounded by the run's time left (picture_beside.py:320), so a hung server
   cannot wedge the script; the findings above are the only correctness blemishes found.
- **Behaviour with the feature OFF**: unchanged - the diff adds three new files and touches no existing
  path, so nothing that runs today changes.
- **Locks**: picture_beside.py uses no locks (threads plus GIL-safe dicts); the fake server's single
  `threading.Lock` is never nested - `do_POST` releases it before `_chat` and the `chat_delay` sleep
  (test_picture_beside.py:204-211), `/status` holds it only for the two reads (:183-186).
- **Threads and stdout**: only the main thread prints (`Run.emit`, `flush=True`, picture_beside.py:285-286);
  the `_fire` / text-chat threads never print; the fake server silences its request log
  (test_picture_beside.py:150-151), so no line interleaving is possible.
- **Generated file**: `serve/qfn_engine.py` untouched; no source+generator question arises.
- **Tests really exercise the change**: the plan-named module re-run by this reviewer - `python3
  tools/card_tests/test_picture_beside.py` -> `Ran 26 tests in 15.133s ... OK`
  (scratch/review_unit_tests.log). The fake server decodes the script's own PNGs back to their colour,
  scripts reuse fixed/broken/none, decodes the stall watch's "no progress" words, and drives every
  PASS/FAIL/SKIP and refusal branch (busy, queued, not-ready, no-model, bad `--only`, key handling,
  zero time limit); the only untested arm is observation 4.
- **Paths and secrets**: the script touches only `--url` and `--key-file`; the tests write only under
  `scratch/` (gitignored, .gitignore:25); no path outside the repo; no secret in the diff; the key is
  sent, never printed (tested).

## Reviewer runs (no GPU touched)

- `python3 tools/card_tests/test_picture_beside.py` -> Ran 26 tests in 15.133s, OK (log:
  scratch/review_unit_tests.log).
- `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -> `EXIT=0`, "HIP compiles clean for
  gfx1201", 647 files (app 2, engines/qfn 264, ggml 56, models 36, runtime 14, scratch 6, src 192,
  tests 75, tools 2) - the report's figures exactly (REPORT-rc2-picture-cardtest.md:70-72). Compile
  only, nothing executed on a GPU. Log: scratch/review_hip_check.log.
- CUDA build: the plan names none - "No engine files touched, so no engine build"
  (PLAN-rc2-picture-cardtest.md:9) - and the diff adds no C++, so there is nothing to build.

## GPU tests left to the manager (none run here, by design)

The real-card runs of `picture_beside.py` against a 2-chat `saguaro/q1-pr-35-37` server, per
REPORT-rc2-picture-cardtest.md:135-146: **Tesla T4**, **Tesla P40** (the PRs' box), **RX 9070 XT
(gfx1201)** and **Apple Mac (metal)** - record the six PASS/FAIL/SKIP lines and the exit code on each.
T4, AMD and Mac are new coverage for these three fixes.

Rules checked: none touched (the diff adds two standalone tool files and a report; no engine, serve,
config or generated-file behaviour is changed; plans/arch-next/SPEC-saguaro.md is not present in this
worktree, and nothing in the diff engages a SPEC rule)