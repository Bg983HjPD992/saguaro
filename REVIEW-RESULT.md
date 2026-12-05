# REVIEW-RESULT - F11: a request naming another model must never be answered by the loaded one

**Verdict: MERGE-WITH-NITS** - the rule is correct, complete on every answer path, tested (all 28 modules re-run
green here, counts matching the report), and the 12-04 fault is fixed; `serve/qfn_engine.py` and its source are
untouched; no locks/threads/stdout regressions; no secrets or outside paths. One MEDIUM: the report's open
question 5 contradicts the code (the `/models/load` unknown-name 404 does name the loaded model, and its error
shape changed) - the owner must correct the report or decide the shape. Four LOW nits and four observations below.

Reviewed: `git diff e2ff075270997e1586dcbaec0ed759bab61c4ea8..HEAD` (3 commits: `2b46080d0` the rule,
`6720b0d2a` the tests, `5811e7c61` the report), against `PLAN-f11-wrong-model-answers.md` and
`REPORT-f11-wrong-model-answers.md`. Read-only review: no code edited; the only files written are this file and
the gitignored probe `scratch/review_f11_probe.py` (its output is quoted below).

## What was verified

**Tests - every module the plan names ("run the serve tests you touched"), re-run one at a time, CPU only,
against the mock engine; all green, all counts matching the report's table:**

| Module | Result | Module | Result | Module | Result |
|---|---|---|---|---|---|
| serve.test_wrong_model (new) | 12 OK | serve.test_server | 222 OK | serve.test_priority | 101 OK |
| serve.test_dashboard | 102 OK | serve.test_models | 65 OK | serve.test_loop_guard | 67 OK |
| serve.test_tools | 29 OK | serve.test_hy4_frontend | 34 OK (3 skip) | serve.test_inkling2_frontend | 45 OK (1 skip) |
| serve.test_inkling2_nothink | 17 OK | serve.test_model_api | 28 OK | serve.test_switch_who | 14 OK |
| serve.test_starting | 24 OK | serve.test_responses | 25 OK (2 skip) | serve.test_turbo_live | 16 OK |
| serve.test_savings | 42 OK | serve.test_logprobs | 19 OK | serve.test_mcp | 24 OK |
| serve.test_response_jobs | 21 OK (1 skip) | serve.test_read_rate | 35 OK | serve.test_conversations | 14 OK |
| serve.test_q36_read_beats | 2 OK | serve.test_security | 6 OK | serve.test_restart_recovery | 5 OK |
| serve.test_switch | 13 OK | serve.test_load_by_name | 9 OK | tools.test_settings_doc | 6 OK |
| tools.test_api_doc | 4 OK | | | | |

The `test_priority` hang the report mentions does not reproduce (101 OK in 121 s). No GPU anything: no engine
binaries, no nvidia-smi, no CUDA/HIP code - the change is server-side request handling and every test runs on
the mock engine.

**The rule's coverage (the plan's step 2) - checked path by path against the code, not just the report:**

- The gate `_model_gate` (serve/server.py:8709) is on every answer path: the three OpenAI routes in do_POST
  (serve/server.py:9483), `/api/chat` + `/api/generate` via `_mapi_chat` (serve/server.py:8801), and
  `/models/load` / `/models/unload` via `_llamacpp_model` (serve/server.py:8514-8522). The full do_POST route
  list (serve/server.py:9325-9496) has no other path that answers as a model: `/api/tokens` and `/tokenize`
  never read a request's `"model"` (serve/server.py:6233-6249, 6259-6249), and `/api/show`, `/api/delete`,
  `/api/pull`, `/api/savings/*` are management - the report's step-1 table is accurate.
- The gate runs after authentication (do_POST's `_authorized()`/`_foreign_page()`, serve/server.py:9321) - no
  unauthenticated caller learns the loaded model's name from a refusal, and the refusal log line carries the
  caller's address + User-Agent exactly like F6's switch line (serve/server.py:8685 vs 8403).
- Name resolution (serve/server.py:8690-8707): the served id + aliases first via `name_key` against
  `model_names()` (in-memory, no config read - serve/server.py:8700-8701), then the listing via
  `match_name` (config stem with `:latest`/`.json`/leading-family spellings, or the config's `model_name`,
  serve/model_api.py:64-81). The loaded model's own names are served; unknown -> 404 naming the loaded model;
  another installed -> the switch or a 409 naming it (pinned :8734, supervisor :8740, load-by-name off on the
  chat routes :8746, not started by saguaro.sh :8755) - in the plan's order, each logged once.
- Replies' `"model"` field = the model that answered: every emit site uses `svc.model`
  (serve/server.py:7869, 8108, 9876; the Ollama routes answer `<stem>:latest` as before), asserted per case in
  serve/test_wrong_model.py:70-82.
- Aliases are a faithful port of the QFN reference (engines/qfn/serve/server.py:5166-5182 vs
  serve/server.py:4535-4553 - identical logic), listed under their own ids in `/v1/models`
  (serve/server.py:9274-9277, matching QFN's :7965-7967), accepted by `/props` (serve/server.py:9518-9522) and
  the gate; a bad `"aliases"` value stops the start with a clear line (serve/server.py:11671-11673).
- The generated file: `serve/qfn_engine.py`, `engines/qfn/serve/server.py` and
  `tools/saguaro/extract_qfn_engine.py` are all byte-identical to the base (empty diff) - nothing to
  re-extract, and the rule lands in the shared server that drives every engine, once.

**Behaviour with the feature OFF / unchanged paths:** F11 has no off switch by design - the fault happened with
default settings, and the plan's rule is unconditional. What must stay byte-identical does: a request with no
`"model"` and one naming the served id or an alias take the same fast path and the same answer as before (the
old `_load_by_name` returned True for both without reading anything; so does the new gate -
serve/server.py:8698-8701), verified by serve/test_wrong_model.py:84-103 and by probe. The existing switch
mechanics are unchanged in content: the chat 503 body (`overloaded_error`, `Retry-After: 30`), the Ollama 503
(with `loading`), the `/models/load` 200 + loading body, the pinned 409's message (`p.name` == `hit['file']`,
`run['file']` == the new `loaded`), and the switch log line's three arguments all render the same strings as
before (serve/server.py:8764-8795 vs the removed `_load_by_name`/`_mapi_target`). The intended changes are the
rule itself and the documented new 409s (report open question 3). The loading handler during a start/switch
(serve/server.py:10562-10570) answers 503 "loading" whatever the name - no wrong-model answer is possible
there, and the gate takes over after the hand-over (test_switch/test_starting pass with the real names).

**Locks, threads, stdout:** the gate acquires no lock and is called from the request thread before any answer
byte goes out; `svc.fifo` is untouched by it (the `_llamacpp_model` acquire at serve/server.py:8537 is
pre-existing and after the gate); no nested acquire of a non-reentrant lock anywhere in the diff. The refusal
line is one `print(..., flush=True)` (serve/server.py:8685) - the same single-print pattern as every other
`[saguaro]` line (`_switch_log` :8403, `_unload_log` :8407); the theoretical message/newline interleave window
on a threaded server is a pre-existing property of all of them, not new here.

**Paths and secrets:** the diff adds no absolute paths, no repo-external references, no secrets (the messages
carry the model name and config file names; the test keys are fixtures - "secret-ag-key", "plainkey"). The
scratch files are gitignored. Commits: no Co-Authored-By / Assisted-by / session trailers (checked).

## Findings

### MEDIUM

**M1 - the report's open question 5 contradicts the code, and the `/models/load` unknown-name 404's error
shape changed (REPORT-f11-wrong-model-answers.md:143-145 vs serve/server.py:8517-8519, 8725-8730).**
The report says: "The `/models/load` unknown-name 404 stays llama.cpp's plain 'model not found' (it names no
model) ... the rule's '404 naming the loaded model' was not applied there." It is applied there: a `/models/load`
whose name is unknown goes through `_model_gate` (serve/server.py:8518) and gets the gate's plain 404. Probe
output (scratch/review_f11_probe.py, check 1):

    POST /models/load {"model": "no-such-model"}
    -> 404 {"error": "model 'no-such-model' not found, try pulling it first - this server runs qwen3.8-flash-next"}

Two consequences: (a) the report misdescribes its own change - it was written after the code (the report commit
touches only the report), so this is not a stale draft; (b) the 404's shape on this llama.cpp endpoint changed
from `{"error": {"message": "model not found"}}` (a dict, as before, and as `/models/unload` still answers -
serve/server.py:8521) to a bare string in `"error"` - a client reading `error.message` breaks on it. The new
message is what the plan's rule asks for ("an unknown name -> 404 naming the loaded model"), and
serve/test_wrong_model.py:154-155 only asserts the status, so nothing pins the shape either way. The owner
should either correct the report's open question 5 or, if the old dict shape was meant to stay on this
management endpoint, route the unknown case there and say so in a test. (The refusal log line on `/models/load`
is right per the plan - "every refusal logs one line".)

### LOW (nits)

**N1 - a non-string `"model"` is normalised inconsistently between the gate and `_llamacpp_model`, and two
paths changed from 404 to served (serve/server.py:8514 vs 8720-8721).** The gate turns any non-string `"model"`
into "" (= no model named -> the loaded model answers); `_llamacpp_model`'s own check stringifies it first
(`str(name or "")`, serve/server.py:8514). Probe results: `/models/load {"model": 5}` now answers
`200 {"model": 5, "status": {"value": "loaded"}}` (the old code 404'd - `find_config` got no match), while
`/models/unload {"model": 5}` still 404s - the two operations disagree on the same input; and `/api/chat
{"model": 5, ...}` is now answered by the loaded model (200) where the old `_mapi_target` 404'd (truthy
non-string -> `find_config(5)` -> None). The chat routes are unchanged there (the old `_load_by_name` served
unknown names - the fault), but the report's justification - "a non-string one - the route's own validation
answers those" (REPORT:40-41) - holds only for `/v1/responses`: `/v1/chat/completions` and `/v1/messages` have
no model-type validation (probe check 5: answered 200), and serve/test_wrong_model.py:145-149 covers only
`/v1/responses`. The direction is permissive and never answers as another model, and it takes a pathological
client to hit it - but the normalisation should be one rule (stringify in both places, or refuse non-strings on
the two `/models` ops), and the report's claim should name the paths where no validation answers.

**N2 - an alias that collides with another installed model's name shadows that model on the answer paths
(serve/server.py:4535-4549, 8700-8701).** `set_aliases` checks the model's own name but not the other
installed configs; the gate checks the loaded model's names first, so an alias equal to another config's stem
makes that config unnameable by request: probe check 8 - with `"aliases": ["maya-gguf-q8"]` (the other
installed config), a chat and a `/models/load` naming `maya-gguf-q8` are both answered/loaded by the loaded
model (200), and the other model can only be reached through the Models page's Switch (ungated). Owner
misconfiguration, and QFN's `set_aliases` has the identical semantics (engines/qfn/serve/server.py:5166-5179),
so parity holds - a one-line start-up warning when an alias equals an installed config's name would close it.

**N3 - the gate reads the full model listing per request for any name that is not the served id or an alias
(serve/server.py:8702 -> serve/models.py:1121-1131).** `models.listing` describes every installed config: each
config re-read, its model folder scandir'd and stat'd (serve/models.py:969-996), plus `machine_gpus`
(nvidia-smi, cached 60 s - serve/models.py:1100-1118). Before F11 the default-off chat routes read nothing per
request; now a client that sends the config stem or the model's name (both common) pays that scan on every
chat. The served-id fast path covers the most common case, and the old Ollama/`load_by_name`-on paths paid the
same per request, so this is not new for them - but for the default configuration it is new work on the hot
path. Millisecond-scale per request; worth a short-TTL cache or a stem-only fast check if chat rates are high.

**N4 - the OpenAI-SDK edits in serve/test_responses.py are unverified in this environment.** The six
`client.responses.*(model="m" -> model=self.svc.model)` changes are in the two tests that skip here (no OpenAI
SDK - the report says so, and my run shows the same 2 skips); they will only be exercised wherever the SDK is
installed. Harmless, but nobody has run them yet.

### Observations (no action needed for the merge)

- **O1 - the standalone QFN server still answers any model name** (engines/qfn/serve/server.py:5184-5188,
  `model_for`: "Other names are still served, as before") - the same fault as F11 lives there. The plan's
  "keep one rule for every engine" is satisfied for the shared server (which drives every engine, including
  QFN via `serve/qfn_engine.py`); the standalone server is the reference the machinery was taken from. The
  report flags it as open question 1 - an owner's call, agreed.
- **O2 - the reply to an alias-named request says `svc.model`, not the asked alias** (QFN's standalone server
  echoes the alias) - the rule only demands the model that answered; report open question 2, agreed.
- **O3 - `/props` accepts the served id and aliases but not the config stem** (probe check 7: served id 200,
  stem 404, alias 200) - a status route kept cheap (no listing read per poll), as the report's open question 4
  says; the chat gate accepts the stem. The asymmetry is deliberate and documented.
- **O4 - the `load_by_name`-off -> 409 choice** (serve/server.py:8746-8751) treats "off" like pinned and
  supervised: the server may not switch, and must not answer as another model. The Ollama `/api` and
  `/models/load` keep switching unconditionally, preserving `test_swap_on_request`'s contract. The plan's rule
  text lists only pin_model and the supervisor as exceptions; the report's open question 3 discloses the
  extension - reasonable, and the docs (docs/SETTINGS.md's `SAGUARO_LOAD_BY_NAME` row, docs/USING.md) say it.

## GPU tests left to the manager

None were run here and none are needed for the code itself (server-side request handling, fully covered on the
mock engine - all 28 modules above). The report's four end-to-end card checks (REPORT:113-125) stand as listed
for when a card is free: (1) wrong-name chat -> 404 naming the loaded model + one refusal line + no engine
work; (2) `load_by_name` on + another installed model -> 503 + Retry-After, who-line, restart into the named
model, retry answered by it (the mortar scenario, now loud); (3) `"aliases"` -> each listed under its own id,
an alias answered, the reply's `"model"` the loaded model's id; (4) under llama-swap -> 409 naming the loaded
model and the supervisor. Suggested additions from this review, if the manager wants them pinned on a card:
the M1 shape check (`curl -s -X POST .../models/load -d '{"model":"nope"}'` -> confirm the error shape the
owner decides on) and N1's two `/models` ops with a non-string `"model"`.

## Review method note

Everything above was checked against the code in this worktree, not the report's description of it: the 28 test
modules re-run one at a time (counts in the table), the gate's every branch read at its line, the report's
step-1 path map re-derived from the do_POST/`_mapi_post` route lists, the QFN parity compared function by
function, and the four edge cases (M1, N1, N2, O3) probed live against the mock engine with
`scratch/review_f11_probe.py` (gitignored; its output is quoted inline). No path outside the worktree was read
or written; no GPU anything.