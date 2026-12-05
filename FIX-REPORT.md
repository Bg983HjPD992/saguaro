# FIX-REPORT - F11: the review's findings, fixed or answered

Input: `REVIEW-RESULT.md` (the 12-04 review of this branch against `PLAN-f11-wrong-model-answers.md`, plus the
manager's FIX-FIRST note of 12-04 17:40). Branch state when the fixes started: `c7f2d81ec`. Fix commits:
`396a04305` (FIX-FIRST), `72e635bdd` (M1), `a021932f9` (N1), `5db3a9eb5` (N2), this report's commit.

Everything below was done CPU-only, in this worktree, on the mock engine: no engine binaries, no nvidia-smi
load, no CUDA/HIP code, no GPU test runs of any kind. `serve/qfn_engine.py`, `engines/qfn/serve/server.py` and
`tools/saguaro/extract_qfn_engine.py` are untouched (empty diff against the base - nothing to re-extract); the
fixes are all in the shared server that drives every engine.

## The manager's gate: the whole serve suite

`python -m unittest discover -s serve -p 'test_*.py'` -> **Ran 1468 tests ... OK (skipped=16)**
(`scratch/suite_out2.txt`; 1467 = the manager's count + the one test N2 adds, and the 16 skips are the usual
ones - the two OpenAI-SDK tests in test_responses among them).

The first run (`scratch/suite_out.txt`) showed `FAILED (failures=1, skipped=16)`: one failure,
`test_priority.ReadsPreempt.test_an_ik2_lost_read_reports_zero_never_a_claim`. It is not from these fixes and
not a real regression: that test calls `svc.prepare`/`svc.run` directly - no HTTP, no gate, none of the changed
code can reach it - and it ran while the host was moving (the same window interrupted this session; that run
took 2868 s against the quiet host's 529 s). The module alone passes here: 101 OK in 124 s, matching the
review's 121 s. The re-run on the quiet host is the green one above.

## FIX-FIRST (manager, 12-04 17:40) - serve.test_vision_cache fails with this branch - FIXED

**Which f11 change broke it:** the model-name rule itself - not the reply's model field, not a refused name in
the test's own assertions. `serve/test_vision_cache.py` runs `tools/vision_cache_e2e.py`, which POSTed the
placeholder `'model': 'm'` in its three request bodies (the chat/anthropic one, the responses one, the
cancelled-responses one). Under the rule "m" is a name no installed model has, so every case got the 404
(the concurrent case then waited out its 10 s gate on a refusal that never prepared). The tool was missed by
the F11 test commit, which adapted the ~100 placeholder call sites in the serve modules.

**Fix (`396a04305`):** the three bodies drop the placeholder field - the same adaptation the F11 commit used.
A request with no model named is the loaded model's own fast path: the same route and the same answer these
bodies took on saguaro/dev (the old `_load_by_name` served them too). The test is not weakened: it still runs
all 14 vision-cache cases against the real Service + Vision and the checking mock encoder, and asserts the
receipt's `passed`, the case count and the return code. `serve.test_vision_cache`: 1 OK (the receipt's 14 cases
all pass).

## M1 - the report's open question 5 contradicted the code; the /models/load unknown-name 404's shape changed - FIXED

**Decision (the review's second option, with the plan's message):** the rule's 404 stays on `/models/load` -
the plan says "an unknown name -> 404 naming the loaded model" on every answer path, the gate is there
(serve/server.py:8518's call), and the review's probe was right that the report misdescribed it - but the
endpoint keeps its own error envelope: the 404 is again `{"error": {"message": ...}}`, the shape its 404s had
before F11, `/models/unload`'s 404 still is, and every other error `_llamacpp_model` sends, so a client reading
`error.message` does not break. The message is the plan's (it names the loaded model) and the refusal still
logs one line. The 409s on this endpoint stay the bare strings they were before F11 (they came from
`_mapi_target` then, as now - `test_switch_who`'s pinned-409 substring checks pin that shape).

**Changed (`72e635bdd`):** `_refuse_model` grows the endpoint's dict shape (`llamacpp=`,
serve/server.py:8701) and the gate's unknown branch uses it for `/models/load` (`llamacpp=load`,
serve/server.py:8754). REPORT's open question 5 no longer contradicts the code - it states this decision.
`serve/test_wrong_model.py` pins the shape both ways: the `/models/load` 404's `error.message` names the asked
name and the loaded model with one refusal line, and `/models/unload`'s 404 stays
`{"error": {"message": "model not found"}}`. Verified: test_wrong_model 12 OK (then 13 after N2), test_server
222 OK, test_switch_who 14 OK, test_load_by_name 9 OK, and the whole suite above.

## N1 - a non-string "model" normalised inconsistently; the report's validation claim - FIXED

**Fix (`a021932f9`):** one rule now, on every path: a `"model"` that is no string reads as **no model named**.
The gate already did this (the loaded model answers); `_llamacpp_model` stringified first (`str(name or "")`),
so `/models/load {"model": 5}` went to the gate with the raw 5, the gate read it as no model named, and the op
answered 200 echoing the int while `/models/unload` with the same body 404'd - the two operations disagreed on
the same input. `_llamacpp_model` now reads `asked` the gate's way: both ops load and unload the loaded model,
as an empty body does, and the 200 carries `svc.model` (a string).

The review's two literal examples were not taken, for reasons recorded here: "stringify in both places" would
404 the chat routes' non-string bodies - a new refusal where saguaro/dev answered, firing before
`/v1/responses`' own 400 validation and breaking the F11 test that pins it; "refuse non-strings on the two
/models ops" would leave the two families disagreeing (serve vs refuse). The rule the gate already established
(no string = no name) is the one rule that makes every path agree, and it never answers as another model.

The report's step-2 claim is corrected: "the route's own validation answers those" held only for
`/v1/responses` (`serve/responses.py`'s `_string`, a 400). `/v1/chat/completions`, `/v1/messages` and the
Ollama `/api` have no model-type validation, so the loaded model answers a non-string there - as it answered
every name before F11 - and the report now names those paths. `serve/test_wrong_model.py` pins the one rule:
`{}` and `5` on `/v1/responses` stay its 400; the four routes without their own validation answer with the
loaded model (the reply's `"model"` field the model that answered); the two `/models` ops act on the loaded
model (load 200 with `svc.model`; unload reaches the engine - the mock's "this engine cannot unload" 400, not
a 404 on the name).

## N2 - an alias that collides with another installed model's name shadows it - FIXED

**Fix (`5db3a9eb5`), as the review suggested:** a start-up warning. `Service.alias_collisions()`
(serve/server.py:4555) lists the `(alias, shadowed config)` pairs - `match_name` against the listing, so the
loaded model's own stem and a free name collide with nothing - and main() prints one `[saguaro] warning:` line
per pair (serve/server.py:11745), naming the loaded model, the shadowed config and the way out (rename one;
the Models page's Switch still reaches the shadowed one). A warning, not a refusal: owner misconfiguration,
and QFN's `set_aliases` has the identical semantics, so the parity the review checked holds.
`serve/test_wrong_model.py` pins `alias_collisions` (three aliases, one colliding with the other installed
config) and the shadowing itself (the chat for the other model's name is answered by the loaded model, the
reply's model field the model that answered).

## N3 - the gate reads the full model listing per request for non-served-id names - NOT CHANGED (deferred)

Not fixed, deliberately: the review itself scoped this ("worth a short-TTL cache or a stem-only fast check
**if chat rates are high**") and measured it at millisecond scale; no chat-rate problem is reported, and the
served-id/alias fast path (in-memory, no reads) covers the most common case. Neither option is actually cheap
here: a short-TTL cache adds staleness - a freshly pulled config must resolve at once, and a TTL could 404 it
- plus a lock/atomicity discipline the branch's "no new locks" property does not have; a stem-only fast check
covers only the stem spelling (the model's own name still reads the listing) and changes which config wins
when two installed configs' stems both match one name (today the listing order decides). If chat rates turn
out to be high, the stem-only check is the smaller change - but it deserves its own reviewed change with a
test for the double-match corner, not a ride on a nit-fix pass.

## N4 - the six OpenAI-SDK edits in serve/test_responses.py are unverified here - NOT FIXABLE IN THIS RUN

The openai SDK is not installed here (`import openai` -> ModuleNotFoundError) and installing it would write
outside the worktree (the shared venv), which this run must not do. The six edits are mechanical
(`model="m"` -> `model=self.svc.model` - the served id the gate answers), re-checked line by line against the
diff in `6720b0d2a`. They will exercise wherever the SDK is installed; the suite's two test_responses skips
here are the usual ones and are part of the 16.

## Observations O1-O4 - left as disclosed (the review: no action needed for the merge)

- **O1** (the standalone QFN server still answers any name, engines/qfn/serve/server.py): the report's open
  question 1 - the owner's call. Porting the rule there is not a nit (a second server's own machinery, plus a
  `serve/qfn_engine.py` re-extract via tools/saguaro/extract_qfn_engine.py); left alone, as the review agreed.
- **O2** (a reply to an alias-named request says `svc.model`, not the asked alias): as disclosed, open question 2.
- **O3** (`/props` accepts the served id and aliases but not the config stem): deliberate and documented, open question 4.
- **O4** (the `load_by_name`-off -> 409 extension): as disclosed, open question 3; the docs say it.

## GPU tests left to the manager

None were run for these fixes and none are needed for them (all server-side request handling, covered on the
mock engine - the whole serve suite above is CPU-only). The report's four end-to-end card checks stand as
listed (REPORT's "GPU tests left to the manager", now at REPORT:117-129): (1) wrong-name chat -> 404 naming
the loaded model + one refusal line + no engine work; (2) `load_by_name` on + another installed model -> 503 +
`Retry-After`, the who-line, restart into the named model, retry answered by it; (3) `"aliases"` -> each listed
under its own id, an alias answered, the reply's `"model"` the loaded model's id; (4) under llama-swap -> 409
naming the loaded model and the supervisor. The review's two suggested additions are now pinned by CPU tests
instead (the M1 shape: test_wrong_model's `/models/load` 404 dict-shape assertions; N1's non-string `"model"`:
the bad-model-field test's two `/models` ops), so a card run needs only the four above - optionally eyeballing
the new N2 warning line by starting a config whose `"aliases"` names another installed config.

## Files changed by these fixes

- `tools/vision_cache_e2e.py` - FIX-FIRST: the three placeholder `"model": "m"` bodies.
- `serve/server.py` - M1 (`_refuse_model`'s `llamacpp` shape; the gate's unknown branch), N1
  (`_llamacpp_model`'s normalisation), N2 (`Service.alias_collisions`, main()'s warning loop).
- `serve/test_wrong_model.py` - the M1/N1/N2 pins (12 -> 13 tests).
- `REPORT-f11-wrong-model-answers.md` - M1 (open question 5) and N1 (the step-2 claim) corrected.
- `serve/qfn_engine.py`, `engines/qfn/serve/server.py`, `tools/saguaro/extract_qfn_engine.py`: untouched.
- Temp files under `scratch/` (gitignored): the split patches, the file copies used for the per-finding
  commits, the two suite outputs (`suite_out.txt` - the flaked first run, `suite_out2.txt` - the green one).