# REPORT - F11: a request naming another model must never be answered by the loaded one

Plan: `PLAN-f11-wrong-model-answers.md` (base saguaro/dev). Branch `saguaro/q1-f11-wrong-model-answers`.
Commits: `2b46080d0` (step 2, the rule + its docs), `6720b0d2a` (step 3, the tests), this report's commit.
The 12-04 fault: mortar answered an agent's requests for "Qwen4-35B-A3B-UD-Q4_K_XL" with Qwen3.8-Flash-Next
for ~30 min, silently. Everything below was run CPU-only in this worktree: no engine, no GPU binaries, no
nvidia-smi (the GPU checks are the manager's, listed at the end).

## Step 1 - every path that reads a request's "model", and what it did before

| Path | Read "model" at | Before F11 |
|---|---|---|
| `POST /v1/chat/completions`, `/v1/responses`, `/v1/messages` | `_load_by_name` (serve/server.py, called from do_POST) | Only acted when `load_by_name` was on (off by default). On: the loaded model's `/v1/models` id -> served; **an unknown name -> served by the loaded model (the fault)**; another installed model -> switch (503 + Retry-After) / 409 pinned / 409 not-started-by-saguaro.sh. Off: every name served by the loaded model. |
| `POST /api/chat`, `/api/generate` (Ollama) | `_mapi_target` via `_mapi_chat` | Always checked: unknown -> 404 (message did not name the loaded model); the running config by its stem -> served; another installed -> switch / 409 pinned / 409 not-started-by-saguaro.sh. `load_by_name` did not gate it. |
| `POST /models/load`, `/models/unload` (llama.cpp) | `_llamacpp_model` | `find_config` (config stems only, not the model's name): another installed -> the swap on a load (200 + loading), 404 on an unload; unknown -> 404 "model not found". |
| `GET /props?model=` | `_props` | 404 unless exactly `svc.model` (no aliases, no stem). |
| `GET /v1/models`, `/models` | - | Listed `svc.model` only (no aliases). |
| `POST /api/show`, `/api/delete`, `/api/pull`, `/api/savings/prices` | `find_config` / a price key | Management, nothing answered as a model - left as they were. |

Replies' `"model"` field: every answer path already used `svc.model` (the model that answered) - kept, and now
covered by tests (the rule's "every reply's model field = the model that answered").

**QFN as the reference** (engines/qfn/serve/server.py, #297): `set_aliases` / `model_names` / `model_for` (the
config's `aliases`, the served id + aliases, a reply echoes the asked name when it is an alias), `/v1/models`
lists each alias under its own id (`alias_of`), `/props` 404s against `model_names()`. Its chat routes, though,
still answer *any* name ("Other names are still served, as before") - the name machinery was taken from QFN, the
enforcement is new (step 2's rule). The shared server (serve/server.py) is the one server for every engine
(GLM/Strata, DeepSeek, MiniMax, QFN, Qwen4), so the rule lands there once and holds for all of them;
`serve/qfn_engine.py` needed no change (engines/qfn/serve/server.py untouched, nothing to re-extract).

## Step 2 - the rule (serve/server.py, commit 2b46080d0)

One gate, `_model_gate(req, path, plain, load)`, on every answer path - the three OpenAI routes (do_POST),
`/api/chat` + `/api/generate` (`_mapi_chat`), and `/models/load` / `/models/unload` (`_llamacpp_model`);
`_props` and the `/v1/models` listing follow the loaded model's names too:

- **The loaded model's own names -> served.** Its `/v1/models` id, the config's `aliases`, its config's stem
  (`:latest` / `.json` / the leading family name, case-insensitive, as the listings show them) and the model's
  own name (`match_name` against the listing; the served id and aliases via `name_key`, checked first so the
  common case reads no config files). A request with no model - or one whose `"model"` is no string, which the
  gate reads as no model named - is served, as ever. (Review N1: only `/v1/responses` has a model-type
  validation of its own, and it answers those with a 400; `/v1/chat/completions`, `/v1/messages` and the Ollama
  `/api` have none, so the loaded model answers a non-string there, as it answered every name before. The two
  `/models` ops read a non-string the same way - no model named, so they load and unload the loaded model, as
  an empty body does - one rule on every path; pinned in `serve/test_wrong_model.py`.)
- **An unknown name -> 404 naming the loaded model**, on every answer path (the fault's fix: "Qwen4-35B-A3B-..."
  is now a 404 that says the server runs Qwen3.8-Flash-Next, never a silent answer from it).
- **Another installed model -> the switch, or a 409 naming the loaded model:** pinned (F6, message unchanged in
  content) -> 409; under a supervisor that owns switching (llama-swap) -> 409 naming the loaded model and the
  supervisor (new); the chat routes with `load_by_name` off -> 409 naming the loaded model (new - before, the
  loaded model silently answered); a server not started by saguaro.sh -> 409 (now also naming the loaded model);
  otherwise the switch as before (chat: 503 + `Retry-After: 30` + the F6 who-line; `/models/load`: 200 + loading).
  The Ollama `/api` keeps switching unconditionally, as it always did (`test_swap_on_request`'s contract).
- **Every refusal logs one line**, as a switch does:
  `[saguaro] model refusal: <path>: "<requested>" -> <code> (<from ip, User-Agent "..."): <message>` - the caller
  is named (F6's `_who`), the message names the loaded model.
- **Aliases** (QFN #297, now on the shared server for every engine): `Service.set_aliases` / `model_names` read
  the run config's `"aliases"` (a list or one comma-separated string; the model's own name never among them; a
  bad value stops the start with a clear line), `/v1/models` lists each under its own id (`alias_of`, and the
  model's row carries `aliases`), `/props` accepts them, and the gate treats them as the loaded model's own.
- `load_by_name`'s role narrowed to the chat routes' switch gate (its docstring, docs/SETTINGS.md and
  docs/USING.md say the rule; CHANGELOG 1.3.0 carries the bullet).

The reply's `"model"` field stays the model that answered (`svc.model`; the Ollama routes answer the loaded
model by its `/api/tags` name, `<stem>:latest`, as before).

## Step 3 - tests (serve/test_wrong_model.py + the updated modules, commit 6720b0d2a)

New `serve/test_wrong_model.py` (12 tests, mock engine, no GPU): each of the five APIs x each case - no model
named; the loaded model's own names (served id, stem with its spellings, the model's name, an alias, each
asserting the reply's `"model"` field is the model that answered); the fault's own name and other unknowns ->
404 naming the loaded model + one refusal log line; another installed model -> 409 naming it (load-by-name off,
pinned, under llama-swap, no restart here) and the switch (503 + Retry-After + who-line) with the switch on;
`/models/load` + `/models/unload`, `/props`, the alias listing, and a non-string `"model"` (not a refusal - the
route's 400 stays).

The existing modules that POSTed a placeholder `"model"` ("m", "x", "red-snow") to an answer path would now get
the rule's 404, so their bodies drop the field (the two real-server tests - test_starting's and test_switch's
hand-over/switch children - name the model they actually run); the two `/models/load` tests in test_server.py
mock the listing instead of `find_config` (the gate resolves names through the listing, as QFN's do).

Run one at a time, all against the mock engine, CPU only - results:

| Module | Result | Module | Result |
|---|---|---|---|
| serve.test_wrong_model (new) | 12 OK | serve.test_model_api | 28 OK |
| serve.test_server | 222 OK | serve.test_switch_who | 14 OK |
| serve.test_priority | 101 OK | serve.test_switch | 13 OK |
| serve.test_dashboard | 102 OK | serve.test_starting | 24 OK |
| serve.test_models | 65 OK | serve.test_responses | 25 OK (2 skip: no OpenAI SDK here) |
| serve.test_loop_guard (untouched, checked) | 67 OK | serve.test_turbo_live | 16 OK |
| serve.test_tools | 29 OK | serve.test_savings | 42 OK |
| serve.test_hy4_frontend | 34 OK (3 skip) | serve.test_logprobs | 19 OK |
| serve.test_inkling2_frontend | 45 OK (1 skip) | serve.test_mcp | 24 OK |
| serve.test_inkling2_nothink | 17 OK | serve.test_response_jobs | 21 OK (1 skip) |
| serve.test_read_rate | 35 OK | serve.test_conversations | 14 OK |
| serve.test_q36_read_beats | 2 OK | serve.test_security | 6 OK |
| serve.test_restart_recovery | 5 OK | serve.test_load_by_name | 9 OK |
| tools.test_settings_doc | 6 OK | tools.test_api_doc | 4 OK |

(serve.test_priority first ran into a hang - a placeholder-name test now answered 404 while it waited for a
stream; fixed with the rest, then 101 OK. The modules above are every serve module that touches an answer path;
the untouched ones never POST a "model" to one - checked by scan.)

## Files changed

- `serve/server.py` - the rule (`_model_gate`, `_model_names_check`, `_refuse_model`; `_llamacpp_model`,
  `_mapi_chat`, do_POST, `_props`, `/v1/models`; `Service.set_aliases` / `model_names` / `aliases`; main()'s
  `"aliases"` wiring; `load_by_name_setting`'s docstring). `_load_by_name` and `_mapi_target` are gone (one gate).
- `serve/test_wrong_model.py` - new (step 3's matrix).
- 20 existing `serve/test_*.py` - placeholder model names adapted (step 3).
- `docs/USING.md`, `docs/SETTINGS.md` (the `SAGUARO_LOAD_BY_NAME` row + a new `"aliases"` config-key row),
  `CHANGELOG.md` (1.3.0 bullet) - the rule in the docs (step 2).
- `serve/qfn_engine.py`: untouched (engines/qfn/serve/server.py unchanged; no re-extract needed).
- Temp files under `scratch/` (gitignored): the scan and smoke scripts used for step 1 and the gate check.

## GPU tests left to the manager

None were run here (the change is server-side request handling; the mock engine covers it on CPU). For an
end-to-end proof on a card, when a card is free:

1. Start a real config (e.g. Qwen3.8-Flash-Next), POST `/v1/chat/completions` with a wrong model name -> 404
   naming the loaded model, one `[saguaro] model refusal:` line in the log, and no engine work.
2. With `"load_by_name": true` and another installed model, POST a chat naming it -> 503 + `Retry-After`, the
   who-line, the server starts again with the named model, and the retry is answered by it (the mortar scenario,
   now loud instead of silent).
3. A config with `"aliases": [...]` -> `/v1/models` lists each under its own id; a request naming an alias is
   answered, and the reply's `"model"` is the loaded model's id.
4. Under llama-swap: a request naming another installed model -> 409 naming the loaded model and llama-swap.

## Open questions

1. **The standalone QFN server** (engines/qfn/serve/server.py) still answers *any* model name on its chat routes
   (`model_for`: "Other names are still served, as before") - the same fault as F11 lives there. The plan's tests
   are in serve/ and the shared server drives every engine, so it was left alone; the owner's call whether the
   rule should be ported there too (its `model_for`/`/props`/listing machinery is already the reference this took).
2. **A reply to an alias-named request** says `svc.model` (the model that answered), not the alias asked for -
   QFN's standalone server echoes the asked alias (`model_for`). The rule only demands the model that answered;
   if the owner wants the alias echoed on the shared server too, it is a small change in the emit sites.
3. **`load_by_name` off + another installed model -> 409** (new): the rule text lists pin_model and the
   supervisor as the switch's exceptions; "off" is treated the same (the server may not switch, and must not
   answer as another model). The Ollama `/api` and `/models/load` keep switching unconditionally, as before -
   if the owner wants one switch rule across both families, gating the Ollama paths by `load_by_name` too would
   break `test_swap_on_request`'s contract and needs a decision.
4. **`/props`** accepts the served id and aliases (QFN parity) but not the config's stem, while the chat gate
   accepts the stem too - a status route vs an answer route, kept cheap (no listing read per poll).
5. **`/models/load`'s unknown-name 404** (review M1 - resolved, this section used to contradict the code): the
   rule's 404 *is* applied there - the name goes through the same gate, so it is a 404 naming the loaded model
   and logs one refusal line. The review also caught that the gate's plain error shape (a bare string in
   `"error"`, the Ollama `/api`'s) changed this endpoint's 404 envelope from `{"error": {"message": ...}}` -
   which its own 404s and `/models/unload`'s 404 are - so a client reading `error.message` would break. Fixed:
   the gate keeps the plan's message (naming the loaded model) and gives `/models/load` the endpoint's own dict
   envelope; the 409s stay the bare strings they were before F11 (they came from `_mapi_target` then, as now).
   Pinned in `serve/test_wrong_model.py`. No open question left here.
6. **Placeholder names in tests** ("m", "x"): ~100 call sites across 20 modules now drop the field (the rule 404s
   an unknown name - that is the point of F11). If any real client relied on being answered under a wrong or
   missing model id, it now gets the 404/409 that names the loaded model - by design, but worth one look at the
   owner's agent configs (opencode/Hermes model ids) against each host's `/v1/models`.