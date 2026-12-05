# REVIEW-RESULT - F11: a request naming another model must never be answered by the loaded one (re-review)

**Verdict: MERGE-WITH-NITS** - the fix round answers every blocking item of the 12-04 review and of the manager's
FIX-FIRST, and the re-review finds the rule correct and complete on every answer path, the fixes correct and
pinned by tests, all 29 named modules re-run green here (counts matching), `serve/qfn_engine.py` and its source
untouched, no locks/threads/stdout regressions, no secrets or outside paths. One LOW nit (a report sentence puts
the gate on `/models/unload`, where the code shares the name check but keeps the endpoint's own bare 404) and a
handful of negligible observations below; nothing blocks the merge.

Reviewed: `git diff e2ff075270997e1586dcbaec0ed759bab61c4ea8..HEAD` at `4457f0d7b` - the rule (`2b46080d0`), the
tests (`6720b0d2a`), the report (`5811e7c61`), the first review (`c7f2d81ec`), then the fix round: `396a04305`
(FIX-FIRST), `72e635bdd` (M1), `a021932f9` (N1), `5db3a9eb5` (N2), `4457f0d7b` (FIX-REPORT) - against
`PLAN-f11-wrong-model-answers.md`, `REPORT-f11-wrong-model-answers.md` and `FIX-REPORT.md`. Read-only review: no
code edited; the only file written is this one. Everything was run CPU-only in this worktree on the mock engine -
no engine binaries, no nvidia-smi, no CUDA/HIP code.

## The previous round's findings - where they stand

| Item | Status | Verified at |
|---|---|---|
| Manager's FIX-FIRST: `serve.test_vision_cache` failed with the branch | FIXED (`396a04305`) | `tools/vision_cache_e2e.py:140,147,205` drop the placeholder `"model": "m"` from the three bodies - the same adaptation the step-3 commit made for the serve modules; the test is untouched and still asserts the receipt's 14 cases, `passed` and the return code (`serve/test_vision_cache.py:23-25`). My run: 1 OK. |
| M1: the report's open question 5 contradicted the code; `/models/load`'s unknown-name 404 shape changed | FIXED (`72e635bdd`) | `_refuse_model` grows the endpoint's dict shape (`llamacpp=`, `serve/server.py:8701-8712`) and the gate's unknown branch uses it for `/models/load` (`serve/server.py:8750-8754`): the 404 is again `{"error": {"message": ...}}` - the shape this endpoint's 404s and `/models/unload`'s always were - with the plan's message (naming the asked name and the loaded model) and one refusal line. The 409s stay the bare strings they were before F11. The report's open question 5 now states the decision (`REPORT:147-154`). Pinned: `serve/test_wrong_model.py:177-184`. |
| N1: a non-string `"model"` normalised inconsistently; the report's validation claim | FIXED (`a021932f9`) | One rule on every path - a `"model"` that is no string reads as no model named: the gate (`serve/server.py:8744-8745`) and `_llamacpp_model` (`serve/server.py:8528-8531`) read `asked` identically, so both `/models` ops act on the loaded model and the 200 carries `svc.model` (a string). The report's step-2 claim now names the paths where no validation answers (`REPORT:40-45`; `/v1/responses` alone has its own 400, `serve/responses.py:113-114`). Pinned: `serve/test_wrong_model.py:155-172`. |
| N2: an alias colliding with another installed model's name shadowed it | FIXED (`5db3a9eb5`) | `Service.alias_collisions()` (`serve/server.py:4555-4571`) + one `[saguaro] warning:` line per pair at startup (`serve/server.py:11745-11749`), naming the loaded model, the shadowed config and the way out. A warning, not a refusal - QFN's `set_aliases` has the identical semantics (`engines/qfn/serve/server.py:5166-5179`), so parity holds. Pinned: `serve/test_wrong_model.py:111-119` (the colliding alias, the loaded model's stem and a free name among three; the shadowing itself answered by the loaded model). |
| N3: the gate reads the full model listing per request for non-served-id names | DEFERRED, justification sound (`FIX-REPORT:96-106`) | The review scoped it ("worth a short-TTL cache or a stem-only fast check if chat rates are high"); the served-id/alias fast path (`serve/server.py:8724-8725`, in-memory, no reads) covers the common case; a TTL cache adds staleness (a freshly pulled config must resolve at once) plus lock discipline; a stem-only check changes which config wins a double match. Carried as observation O-d below. |
| N4: the six OpenAI-SDK edits in `serve/test_responses.py` unverified here | NOT FIXABLE IN THIS RUN, disclosed (`FIX-REPORT:108-114`) | No openai SDK here (installing would write outside the worktree); my run shows the same 2 skips. The six edits are mechanical (`model="m"` -> `model=self.svc.model`, `serve/test_responses.py:478-520`; `self.svc` exists at `:49`, and `svc.model` is the served id the gate answers) - re-checked against the diff this round. Carried as observation O-e. |
| O1-O4 (QFN standalone still answers any name; the alias echo; `/props` without the stem; the load-by-name-off 409) | DISCLOSED, no action for the merge | Agreed then and now; all four still hold as the report's open questions 1-4 say. Carried as observation O-f. |
| The manager's gate: the whole serve suite | GREEN | `FIX-REPORT:14`: `Ran 1468 tests ... OK (skipped=16)`. The first run's single failure (`test_priority`'s race-timing test, which calls `svc.prepare`/`svc.run` directly - no code the fixes touch cannot reach it) does not reproduce: my run of the module alone is 101 OK in 134 s. |

## What was verified this round

**Tests - every module the plan names ("run the serve tests you touched"), re-run one at a time, CPU only,
against the mock engine (the harness patches `machine_gpus` to `[]`, `serve/test_models.py:648`); all green, all
counts matching the report's table:**

| Module | Result | Module | Result | Module | Result |
|---|---|---|---|---|---|
| serve.test_wrong_model | 13 OK | serve.test_server | 222 OK | serve.test_priority | 101 OK |
| serve.test_dashboard | 102 OK | serve.test_models | 65 OK | serve.test_loop_guard | 67 OK |
| serve.test_tools | 29 OK | serve.test_hy4_frontend | 34 OK (3 skip) | serve.test_inkling2_frontend | 45 OK (1 skip) |
| serve.test_inkling2_nothink | 17 OK | serve.test_model_api | 28 OK | serve.test_switch_who | 14 OK |
| serve.test_starting | 24 OK | serve.test_responses | 25 OK (2 skip) | serve.test_turbo_live | 16 OK |
| serve.test_savings | 42 OK | serve.test_logprobs | 19 OK | serve.test_mcp | 24 OK |
| serve.test_response_jobs | 21 OK (1 skip) | serve.test_read_rate | 35 OK | serve.test_conversations | 14 OK |
| serve.test_q36_read_beats | 2 OK | serve.test_security | 6 OK | serve.test_restart_recovery | 5 OK |
| serve.test_switch | 13 OK | serve.test_load_by_name | 9 OK | serve.test_vision_cache | 1 OK (14 cases) |
| tools.test_settings_doc | 6 OK | tools.test_api_doc | 4 OK | | |

**The rule's coverage (the plan's step 2) - re-checked path by path against the code, not the report's
description:**

- The gate `_model_gate` (`serve/server.py:8733-8819`) is on every answer path: the three OpenAI routes in
  do_POST (`serve/server.py:9507`), `/api/chat` + `/api/generate` via `_mapi_chat` (`serve/server.py:8825`), and
  `/models/load` via `_llamacpp_model` (`serve/server.py:8535-8540`; `/models/unload` shares the name check and
  can never answer as a model - see L1). It runs after authentication (do_POST's door, `serve/server.py:9345`) -
  no unauthenticated caller learns the loaded model's name from a refusal - and after the reload/update 503
  (`serve/server.py:9495-9506`), where a wrong-name request cannot be answered by anything either.
- Name resolution (`_model_names_check`, `serve/server.py:8714-8731`): the served id + aliases first via
  `name_key` against `model_names()` (in-memory, no config read, `serve/server.py:8724-8725`), then the listing
  via `match_name` (the config stem with `:latest`/`.json`/leading-family spellings, or the config's
  `model_name` - `serve/model_api.py:64-81`, `tools/config_names.py:44-51`). The loaded model's own names are
  served; an unknown name is a 404 naming the loaded model; another installed model is the switch or a 409
  naming it - pinned (`serve/server.py:8758-8763`), supervisor (`:8764-8769`), load-by-name off on the chat
  routes (`:8770-8775`), not started by saguaro.sh (`:8778-8783`) - in the plan's order, each refusal logged
  once (`:8708`). The gate returns True only for the loaded model's own names, so no path can answer as another
  model: every other branch sends its answer and returns.
- Replies' `"model"` field = the model that answered: the emit sites use `svc.model` (`serve/server.py:7887`,
  `:8126`, `:9900`); the Ollama routes answer the loaded model by its `/api/tags` name, `<stem>:latest`
  (`serve/server.py:8830`, `:8874`) - asserted per case in `serve/test_wrong_model.py:70-82`.
- Aliases are a faithful port of the QFN reference: `set_aliases`/`model_names` identical logic
  (`serve/server.py:4535-4553` vs `engines/qfn/serve/server.py:5166-5182`), `/v1/models` lists each under its
  own id with `alias_of` (`serve/server.py:9298-9301` vs QFN's `:7965-7967`), `/props` accepts them
  (`serve/server.py:9544`), a bad `"aliases"` value stops the start with a clear line
  (`serve/server.py:11695-11698`). With no aliases the listing is byte-identical to before (`data = [model]`,
  `serve/server.py:9300-9301`).
- The generated file: `serve/qfn_engine.py`, `engines/qfn/serve/server.py` and
  `tools/saguaro/extract_qfn_engine.py` are all byte-identical to the base (empty diff, checked) - nothing to
  re-extract; the rule lands in the shared server that drives every engine, once. `_load_by_name` and
  `_mapi_target` are gone with no leftover references (checked by scan).

**Behaviour with the feature OFF / unchanged paths:** F11 has no off switch by design - the 12-04 fault happened
with default settings, and the plan's rule is unconditional. What must stay byte-identical does: a request with
no `"model"` and one naming the served id or an alias take the same in-memory fast path and the same answer as
before (the old `_load_by_name` returned True for both without reading anything; so does the new gate -
`serve/server.py:8722-8725`), asserted by `serve/test_wrong_model.py:84-103`. The existing switch mechanics are
unchanged in content, compared hunk by hunk against the removed `_load_by_name`/`_mapi_target`: the chat 503
body (`overloaded_error`, `Retry-After: 30`), the Ollama 503 (with `loading`), the `/models/load` 200 + loading
body, the pinned 409's message (`p.name` == `hit['file']`, `run['file']` == the new `loaded`), and the switch
log line's three arguments all render the same strings as before (`serve/server.py:8757-8819`). The intended
changes are the rule itself and the documented new 409s (report open question 3). The loading stub during a
start/switch (`serve/server.py:10586-10596`) answers 503 "loading" whatever the name - no wrong-model answer is
possible there, and the gate takes over after the hand-over (test_switch/test_starting pass with the real
names: `serve/test_starting.py:296-297,416-420`, `serve/test_switch.py:90,155,162`).

**Locks, threads, stdout:** the gate acquires no lock and is called from the request thread before any answer
byte goes out; `svc.fifo` is untouched by it (the `_llamacpp_model` acquire at `serve/server.py:8558` is
pre-existing and after the gate); no nested acquire of a non-reentrant lock anywhere in the diff. The refusal
line is one `print(..., flush=True)` (`serve/server.py:8708`) - the same single-print pattern as every other
`[saguaro]` line (`_switch_log` `:8421`, `_unload_log` `:8425`); the alias warning is one print per pair
(`serve/server.py:11746-11749`), at the start like the other startup lines. The theoretical message/newline
interleave window on a threaded server is a pre-existing property of all of them, not new here.

**Tests that really exercise the change:** the new `serve/test_wrong_model.py` (13 tests) covers each of the
five APIs x each case of the rule against the mock engine - no model named; the loaded model's own names
(served id, the stem with its `:latest`/`.json`/family spellings, the model's own name, an alias - each
asserting the reply's `"model"` field); the fault's own name and other unknowns -> 404 naming the loaded model +
one refusal line; another installed model -> 409 (load-by-name off, pinned, under a supervisor, no restart
here) and the switch (503 + Retry-After + who-line) with the switch on; `/models/load` + `/models/unload`,
`/props`, the alias listing, a non-string `"model"`, and the alias collision/shadowing. The ~100 adapted
placeholder call sites in the 20 serve modules are mechanical field drops - scanned diff by diff: no assertion
was weakened (the only removed assertion lines are de-indented duplicates of themselves, from dropping a
`mock.patch` wrapper around unchanged bodies, `serve/test_server.py:3096-3117`); the two real-server tests name
the model they actually run; the two `/models/load` tests mock the listing, not `find_config` (the gate resolves
names through the listing, as QFN's do). `serve/test_vision_cache` is untouched and still runs all 14 cases.

**Paths and secrets:** the diff adds no absolute paths, no repo-external references, no secrets (the messages
carry the model name and config file names; the test keys are fixtures - "secret-ag-key", "plainkey").
`scratch/` is gitignored (`.gitignore:22`). Commits: no Co-Authored-By / Assisted-by / session trailers
(checked with `git log --format=%(trailers)`).

## Findings

### LOW (nits)

**L1 - the report's step-2 sentence puts the gate on `/models/unload`; the code shares the name check there but
keeps the endpoint's own bare 404 (REPORT-f11-wrong-model-answers.md:33-35 vs serve/server.py:8535-8543).**
The report says: "One gate, `_model_gate(req, path, plain, load)`, on every answer path - ... and `/models/load`
/ `/models/unload` (`_llamacpp_model`)". `_model_gate` is called only for `/models/load` (`serve/server.py:8539`);
`/models/unload` runs the same name resolution (`_model_names_check`, `serve/server.py:8535`) but answers any
name that is not the loaded model's own with the endpoint's own 404 `{"error": {"message": "model not found"}}`
(`serve/server.py:8541-8543`) - no loaded-model naming, no refusal log line. The behaviour is right: unload can
never touch the wrong model (another installed model or an unknown name is a 404, as before F11), the shape is
the endpoint's own per the M1 decision (and `/models/unload`'s 404 always was), and it is pinned
(`serve/test_wrong_model.py:183-184`). But a reader of the report could expect a refusal line and the loaded
model's name there too - the plan's "every refusal logs one line" is met on every path that refuses a switch or
refuses to answer as another model (all logged, `serve/server.py:8708`); the unload's name-mismatch 404 is a
management 404, unchanged from before F11. A rewording ("the name check is shared; the gate's refusals are on
`/models/load`") closes it. No code change needed.

### Observations (no action needed for the merge)

- **O-a - `_llamacpp_model` reads the full model listing twice** for a load naming anything but the loaded
  model's own (`serve/server.py:8535`, then again inside the gate at `serve/server.py:8746`): a management
  endpoint, once per user action, millisecond-scale. The gate's read is the authoritative one, so a concurrent
  config change between the two can only change which refusal/switch answer goes out - never answer as another
  model.
- **O-b - the gate runs before `check_messages`** (`serve/server.py:9507` vs `:9510-9512`): a body that is both
  malformed and names an unknown model now gets the gate's 404 where the default-off server answered the 400 on
  the messages (the old `_load_by_name` also ran before `check_messages`, but only refused with it on). Both
  are refusals; neither answers as another model; an already-invalid request only changes which refusal it sees.
- **O-c - `alias_collisions` when no listing entry is marked running** (`run is None`, e.g. the running config
  file moved or deleted while the server stands): every alias matching any config is warned about, including the
  loaded model's own stem (`serve/server.py:4569`), and the warning would then name the loaded model as the
  shadowed one - self-referential. Warning-only, at startup, a rare state; the normal path (a running config
  found) is correct and pinned.
- **O-d - N3 carried** (deferred, `FIX-REPORT:96-106`): the gate reads the full model listing per request for
  any name that is not the served id or an alias (`serve/server.py:8726` -> `serve/models.py:1121-1131`: every
  config re-read, its folder scandir'd, plus `machine_gpus` - nvidia-smi, cached 60 s, `serve/models.py:1100-1118`).
  New work on the default-off chat hot path for clients that send the config stem or the model's name; the
  served-id fast path covers the most common case. The deferral rationale is sound (ms-scale measured; a TTL
  cache adds staleness and lock discipline; a stem-only check changes the double-match winner) - revisit if chat
  rates turn out to be high, as its own reviewed change.
- **O-e - N4 carried:** the six OpenAI-SDK edits in `serve/test_responses.py:478-520` are unexercised in this
  environment (no SDK; the 2 skips in my run are the usual ones). Mechanical and re-checked against the diff;
  they will run wherever the SDK is installed.
- **O-f - O1-O4 carried as disclosed:** the standalone QFN server still answers any name on its chat routes
  (`engines/qfn/serve/server.py:5184-5188` - the owner's call; the plan's "one rule for every engine" is
  satisfied by the shared server that drives every engine, QFN included, via `serve/qfn_engine.py`); a reply to
  an alias-named request says `svc.model`, not the asked alias; `/props` accepts the served id and aliases but
  not the config stem (`serve/server.py:9544` - a status route kept cheap); the `load_by_name`-off -> 409
  extension is documented (docs/SETTINGS.md, docs/USING.md, CHANGELOG 1.3.0).

## GPU tests left to the manager

None were run here and none are needed for the code itself (server-side request handling, fully covered on the
mock engine - all 29 modules above, plus the manager's whole-suite run at 1468 OK). The report's four
end-to-end card checks stand as listed (`REPORT:117-129`) for when a card is free: (1) a real config loaded,
POST `/v1/chat/completions` with a wrong model name -> 404 naming the loaded model, one
`[saguaro] model refusal:` line, no engine work; (2) `"load_by_name": true` + another installed model -> 503 +
`Retry-After`, the who-line, the server starts again with the named model, the retry answered by it (the mortar
scenario, now loud instead of silent); (3) a config with `"aliases": [...]` -> `/v1/models` lists each under its
own id, a request naming an alias is answered, the reply's `"model"` is the loaded model's id; (4) under
llama-swap -> a request naming another installed model gets the 409 naming the loaded model and the supervisor.
Optionally, eyeball the new N2 warning line by starting a config whose `"aliases"` names another installed
config. The first review's two suggested card checks (the M1 error shape, N1's non-string `"model"`) are now
pinned by CPU tests instead (`serve/test_wrong_model.py:155-186`) - no card run needed for them.

## Review method note

Everything above was checked against the code in this worktree, not the report's description of it: the 29 test
modules re-run one at a time (counts in the table), every gate branch and both `/models` ops read at their
lines, the five fix commits' diffs read hunk by hunk against the findings they answer, the ~100 adapted test
call sites scanned for weakened assertions (none), the QFN parity compared function by function, and
`serve/qfn_engine.py` + its source + the extractor verified byte-identical to the base. No path outside the
worktree was read or written; no GPU anything.