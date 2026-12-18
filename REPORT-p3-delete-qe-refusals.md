# REPORT-p3-delete-qe-refusals - 1.4 P3 item 13 (server): QE's memory refusals and GpuBusy go; waits are heartbeats

## Summary

- **Base:** int-14d (`dc22ce06f7`, the review commit on the integration tip). **Branch:**
  `saguaro/q1-p3-delete-qe-refusals`. CPU only - no GPU, no engine build, no nvidia-smi; every test ran with
  `CUDA_VISIBLE_DEVICES` empty and `TMPDIR=scratch`, against fake engine processes.
- **The generator route in the run brief is inapplicable in this tree, as REPORT-int-14d 3.5 recorded:**
  `serve/qfn_engine.py` self-declares its source ("This file is the source: edit it directly"), there is no
  `engines/qfn/serve/server.py` and no `tools/saguaro/extract_qfn_engine.py`. The "never edit it by hand" clause
  has no referent here; the file was edited directly, per its own declaration.
- **Deleted (by symbol - the plan's line references predate the int-14d merges and drifted; every site was found
  by symbol as the plan says):** `serve/qfn_engine.py`'s `EngineOutOfVram`, `EngineOutOfRam`, `RAM_SHORT`,
  `VRAM_SHORT`, `engine_refusal`'s memory branches (the function stays, returning the engine's text as the
  request's `ValueError`), `raise_bad_finish`'s `vram`/`ram` branches (#879's non-finite stays), the `GpuBusy`
  class and its raise after the BGEN refusals (replaced by a wait: heartbeats out for the 5 s the old
  Retry-After said, then the slot hunt goes on and the refusal count starts over - ERR-8, D-038), and
  `_leave_slot`'s last memory refusal (the cancel/degenerate guard's `raise_bad_finish` - the plan's "memory
  retry loop" had already been replaced by the wait/pause-with-heartbeats shape in base, RCA item C's work;
  the guard's raise was the remainder). `ContextTooLong` (CTX-2) and the non-finite path (#879) kept.
  `serve/server.py`: `GpuBusy` dropped from the restart except list; the `_memory_refusal` guard and its
  ERR-7 503 branch removed with the class they referenced (they could not survive it - the guard's lazy
  `QE.EngineOutOfVram` would have raised AttributeError on the first ValueError request, and the pin forbids
  any code path in serve/ mapping an engine line to a memory refusal).
- **Plan step 1 (the pin):** `serve/test_delete_qe_refusals.py` (new, 8 checks, two carry `# @rule CTX-1`):
  an AST scan over every `serve/*.py` (docstrings' history is not an offender) finds no code path mapping an
  engine line to a memory refusal; the driver defines none of the five names; `raise_bad_finish` keeps only
  `nonfinite`; `engine_refusal` has no memory branch; server.py's guard and the GpuBusy except entry are gone;
  the driver never raises GpuBusy and says why; BWAIT/BPAUSE are heartbeats wherever slot lines are read.
  The behaviour pin: a request the **saguaro-fake** engine refuses one admission for (`BADM 0 solo`) waits and
  is ANSWERED with the fake model's own tokens. `spec.lock`: the CTX-1 line gains
  `serve/test_delete_qe_refusals.py` - kept and extended, never weakened (VER-3). ERR-8 stays `pending: P3`
  (a pending rule's tests may not carry `@rule` tags - tools/spec/trace.py fails on that, REPORT-p3-line-protocol
  open question 1), so the ERR set is pinned through CTX-1 and the test's docstring.
- **Plan step 2:** the tests that asserted the old 503s now assert "answered" (commit cites CTX-1 / D-001):
  `test_qfn_vram_finish` / `test_vram_refusal` pin the new mapping (a `vram`/`ram` end raises nothing; the
  engine's ERR text word for word; the classes gone from the driver); `test_batch_admit_fallback` catches
  `ValueError` and its source pin now pins the ABSENCE of the refusals; the four paul-kv tests' fake-engine
  reproductions assert the engine's own `ValueError` (never `EngineNonFinite`'s retry-once path); `test_errors`'
  allowlist pin is the empty set; `test_priority`'s comment drops the dead class name (code unchanged).
- **Forced follow-on (disclosed):** `tools/lint/err_lint.py`'s MEMORY_KIND_ALLOWLIST entry for serve/server.py
  left with the guard - the lint's own rule ("a fix that lands takes its entry with it"; the ratchet permits
  removal only), and the allowlist is now empty and documented as staying empty.
- **Verification:** the named set green (below), `err_lint` rc 0, `trace.py --check`'s only failures are two
  PRE-EXISTING ones (MEM-14, PERF-7a - the Metal-unify rules D-044..D-051, Ken 12-18, later than base; their
  missing spec.lock lines belong to the job that introduced them; this job's CTX-1 extension passes - CTX-1 is
  on trace's covered list).
- **Commits:** `221a0d5a78` (the deletion + the step-2 test updates + err_lint/test_errors - see "Commit order"
  below), `8538c4e8fe` (step 1: the pin + spec.lock), this report.

## What changed, file by file

### serve/qfn_engine.py

- `EngineOutOfVram` / `EngineOutOfRam` / `RAM_SHORT` / `VRAM_SHORT`: deleted.
- `engine_refusal(message)`: the `no RAM is left` / `no VRAM is left` / `no VRAM for` branches gone; the
  function stays and returns `ValueError(message)` - the ERR / BRE text is the request's word like any other
  engine word (the docstring cites the ERR set's Removed list, CTX-1 / D-038).
- `raise_bad_finish(finish)`: the `vram` / `ram` branches gone; `nonfinite` (#879) stays. A stray `vram`/`ram`
  now raises nothing.
- `GpuBusy`: deleted. Its one raise site (after `BGEN_REFUSALS_MAX` BGEN refusals, #1994) becomes a wait: the
  slot cleanup runs as before, then heartbeats out for 5 s (the moment the old Retry-After said), then the slot
  hunt continues and `refused` starts over. Cancel ends the wait. (ERR-8: `gpu_busy` is gone - D-038.)
- `generate_batched`'s BDONE handler: `nonfinite` keeps its state-drop + `raise_bad_finish`; `vram` keeps the
  held-read drop (the engine dropped the slot's state) but raises nothing - the request ends with what it made;
  the `ram` branch (raise only) is gone.
- `_leave_slot`: the cancel/degenerate guard's `raise_bad_finish("ram"/"vram")` becomes `return False` (the
  caller's cancel check ends a cancelled request). The wait loop, the elder logic and `ContextTooLong`
  (PLAN-room-wait-bound) are untouched.
- The two `raise_bad_finish(self...finish)` call sites' `# #879 / no VRAM` comments become `# #879`.

### serve/server.py

- `_MEMORY_REFUSAL` / `_memory_refusal` deleted, and the `except ValueError` handler's ERR-7 503 branch with
  them (see "Behaviour change" below).
- The QFN engine class's `restart`: `except (QE.EngineDied, QE.EngineStuck, QE.GpuBusy)` becomes
  `except (QE.EngineDied, QE.EngineStuck)` (the plan's named site).
- Two comments dropped the dead `GpuBusy` name (the restart's RuntimeError comment, the `_collect_wait` worker's).

### tools/lint/err_lint.py + serve/test_errors.py (forced by the deletion)

- The MEMORY_KIND_ALLOWLIST's serve/server.py entry left (the guard is gone; the entry would be dead weight the
  lint's own `stale_entries` refuses), MEMORY_KIND_ALLOWLIST is now `{}` with a comment that it stays empty;
  the module docstring's rule 2 and the SKIP_FILES comment updated (qfn_engine.py is hand-edited source, not a
  generated driver). The rule itself is unchanged and still fails any file naming the kinds - now with no
  listed exception. `serve/test_errors.py`'s allowlist pin becomes the empty set (an update to match reality,
  not a weakening: the ratchet still forbids re-adding).

### The pin (plan step 1): serve/test_delete_qe_refusals.py + spec.lock

- As summarised above. `spec.lock`'s CTX-1 line: `serve/test_batch_admit_fallback.py::...` (kept, untouched) +
  `serve/test_delete_qe_refusals.py` (added). No line removed, no pending line touched.

### The updated tests (plan step 2)

- `test_qfn_vram_finish.py`: `raise_bad_finish("vram"/"ram")` raises nothing; memory text stays the engine's;
  the ErrLinesLogged test untouched.
- `test_vram_refusal.py`: the wording tests assert `ValueError` (never `EngineNonFinite`); a new check pins the
  classes' absence from the driver.
- `test_batch_admit_fallback.py`: the two `except EngineOutOfVram` become `except ValueError` (a ValueError
  there is ContextTooLong / the engine's own word / #879 - never a memory class); the source pin
  `test_the_memory_refusal_is_gone_from_the_wait_path` now pins `_leave_slot`'s ZERO `raise_bad_finish`, the
  guard's shape, `raise ContextTooLong`, and the absence of the classes / `raise GpuBusy` / the vram-ram branches.
- `test_paul_kv_180k.py`: the load-refusal test's `assertNotIsInstance(err, QE.EngineOutOfVram)` becomes
  `assertFalse(hasattr(QE, "EngineOutOfVram"))`.
- `test_paul_kv_180k_2.py` / `test_paul_kv_giveway.py` / `test_paul_kv_rc3.py`: the fake engines' ERR-text
  reproductions catch/assert `ValueError` (+ `assertNotIsInstance(..., QE.EngineNonFinite)` where the old test
  pinned the class shape); the docstrings' history stays.
- `test_priority.py`: comment-only (the dead class name out of a comment); the test's plain-RuntimeError code
  unchanged. Not run (comment-only; `py_compile` clean) - see "Commit order" for why it is in the first commit.

## Commit order (deviation, disclosed)

The plan's steps are 1 (the pin) and 2 (the test updates), and the brief says commit after each numbered step.
The pin scans ALL of serve/*.py including the tests, so it cannot pass until the step-2 updates land; and the
deletion alone leaves the old tests red. The only order that keeps every commit green is: deletion + step-2
updates together (`221a0d5a78`, its message carries the CTX-1 / D-001 citation the plan asks for), then the pin
+ spec.lock (`8538c4e8fe`). Each commit's message says so.

## Tests run and their results

Run one at a time (the one exception below), `CUDA_VISIBLE_DEVICES=` empty, `TMPDIR=scratch`, the house
interpreter `/opt/llm/saguaro/.venv/bin/python`, CPU only:

| Module | Result |
|---|---|
| `serve.test_delete_qe_refusals` (new pin) | 8 OK (12.4 s) |
| `serve.test_saguaro_fake` | 5 OK (10.8 s) |
| `serve.test_batch_admit_fallback` | 14 OK (14.8 s) |
| `serve.test_qfn_vram_finish` + `serve.test_vram_refusal` | 10 OK (0.3 s) - **run together in one command: the one deviation from "one at a time"** |
| `serve.test_paul_kv_180k` | 18 OK (1.6 s) |
| `serve.test_paul_kv_180k_2` | 14 OK (2.8 s) |
| `serve.test_paul_kv_giveway` | 16 OK (3.5 s) |
| `serve.test_paul_kv_rc3` | 11 OK (3.3 s) |
| `serve.test_errors` | 24 OK (27.7 s) |

The named set: the plan says "Run ONLY: serve tests touching qfn_engine (name them) + test_saguaro_fake". The
modules above are the ones this change touches or that pin its behaviour (the four paul-kv modules, the two
refusal-wording modules, the admission fallback, the errors envelope/lint) plus the new pin and test_saguaro_fake
(the plan's named one). Not run: the rest of the serve suite and the tools suite (not plan-named).

Static checks (tools, not test modules): `tools/lint/err_lint.py` rc 0 ("clean"); `tools/spec/trace.py --check`:
the only failures are MEM-14 and PERF-7a - DECIDED rules with no spec.lock line, both introduced after base
(Metal unify, D-044..D-051, Ken 12-18; ref/SPEC-saguaro.md carries them, spec.lock never got their lines).
Pre-existing, not this job's to close (the lock lines belong to the job that introduced the rules); this job's
CTX-1 line extension passes - CTX-1 is on trace's covered list, and the new file carries its `@rule` tag.

## Behaviour change (disclosed)

A legacy engine's ERR / BRE memory text ("no RAM is left ...", "no VRAM is left ...") - lines the protocol's
engines no longer print for a request (the engine waits: BWAIT/BPAUSE) - now reaches the server as a plain
`ValueError` with no mapping: the `except ValueError` handler answers it like any other request ValueError
(ERR-2 / 400 via `errors.from_exception`, unless the answer started or the server is stopping). Before, the
`_memory_refusal` guard answered it ERR-7 / 503. The plan mandates the deletion and the pin forbids any
mapping, so this is the plan's shape; the window is only for an off-protocol engine. Similarly, a `BDONE`
saying `vram`/`ram` (the engine's finish words OUTSIDE the deleted grow slice still exist - grow-path's carried
M2) now ends the request with what it made instead of retry-once / 503 - CTX-1's "never refused for memory"
taken literally.

## Rules checked

- **CTX-1** (ref/SPEC-saguaro.md:36 - DECIDED, Ken 12-15 binding; D-001 "never refuse within max_context"):
  a request whose prompt + answer fits `max_context` is answered; never refused or truncated for memory. The
  deleted code was exactly the request-time memory refusals (the classes, the ERR-text mapping, the finish-word
  mapping, `_leave_slot`'s guard, the server's 503 mapping); the replacements are the waits with heartbeats
  (`_leave_slot`'s loop, the BGEN-refusal wait, the engine's BWAIT/BPAUSE the driver already reads as
  heartbeats). The pin holds it: no code path in serve/ maps an engine line to a memory refusal, and a
  waiting request is answered on the saguaro-fake engine.
- **ERR-8** (ref/SPEC-saguaro.md:181 - `gpu_busy` is gone: such a request waits, MEM-9 / D-038): the `GpuBusy`
  class and its raise are gone; the BGEN-refusal path waits with heartbeats and retries; the server's except
  list dropped it. ERR-8 stays `pending: P3` in spec.lock (pending lists may only shrink; a pending rule's
  tests may not carry tags), so the pin carries the rule through CTX-1 + its docstring.
- **The ERR set** (ref/SPEC-saguaro.md section 7, incl. the Removed list: "`EngineOutOfVram`, `EngineOutOfRam`
  and 'the GPU had no free memory ... try it again' ... `GpuBusy` ... A test pins that no memory refusal
  exists"): all named items deleted; the pin is that test (`serve/test_delete_qe_refusals.py`, on the CTX-1
  lock line); err_lint's memory-kind allowlist is empty and documented as staying empty.
- **VER-3** (spec.lock on DECIDED rules only; weakening a pinned outcome fails the build): nothing weakened.
  The CTX-1 lock line is extended, never replaced; no pending line touched; the batch-admit source pin's old
  `assertIn('if finish == "vram":', src)` ("the device-fault ends stay") is removed BECAUSE the plan and the
  ERR set's Removed list mandate their removal - the new pin asserts their absence, which is stronger against
  the spec than the old assertion was against the old spec. The new pin fails if any of the five names comes
  back as code.
- **D-038 / MEM-9 / SCHED-11 / ARCH 1.2** (the waits' substance): a request that waits for memory is answered
  with heartbeats carrying the reason (BWAIT/BPAUSE through `PAUSE_LINES`, pinned present at the four reader
  sites); the client deadline still ends a wait as `QueueWaitExpired` (untouched).
- **The plan's own scope**: serve/qfn_engine.py + serve/server.py only (P3-BREAKDOWN:115 names the QE symbols
  only); `ContextTooLong` (CTX-2) and the non-finite path (#879) kept, as the plan says.

## GPU work owed (the manager's)

- **None run or owed by this job's code path per se** (pure Python driver/server code, tested CPU-only against
  fake engines - no engine binary, no CUDA/HIP test, no nvidia-smi). But two runtime shapes are only verifiable
  on a card and are listed here:
  - the new BGEN-refusal wait (the `refused > BGEN_REFUSALS_MAX` heartbeats-then-retry loop): no test drives
    >6 BGEN refusals (the fakes answer `BGEN:` ERR at most once); on-card, a slot thrash should now wait and
    recover instead of ending a request with the old GpuBusy 503;
  - a real engine's `BDONE ... vram`/`ram` (the finish words outside the deleted grow slice - grow-path's
    carried M2) now ends a request with its made tokens instead of retry-once / 503; the manager may want a
    card check that clients read that as intended (the tools' GPU gates - `tools/release_gate.py`,
    `tools/qwen4/long_ctx_check.py` - still scan logs for the refusal words and fail if any reappear; their
    scans remain valid).

## Open questions

1. **The engine-side grep remainder the engine report re-filed here is NOT in this plan.** REPORT-p3-delete-engine-refusals
   (round 4's re-scope) re-filed the remaining engines/qfn hits - the expert-cache startup stderr
   (`generate.cpp:9548` on this tree), `verify.cpp:892` (which quotes that line) and the two history comments
   (`device_error.hpp:7`, `vram_park_pick.hpp:2`) - to "p3-delete-solo-session / p3-delete-qe-refusals". This
   plan's deletion list (and P3-BREAKDOWN:115) scopes this job to serve/ only, and the engine strings were not
   touched (engine code cannot be verified on CPU beyond -fsyntax-only, and the refusal strings feed the
   admission classifiers pinned by five test files until grow-path step 2 lands). The manager should confirm
   the engine-side remainder rides with p3-delete-solo-session / a follow-on engine job.
2. **The plan's generator clause** ("change engines/qfn/serve/server.py and run tools/saguaro/extract_qfn_engine.py")
   has no referent in this tree (REPORT-int-14d 3.5 recorded the same); qfn_engine.py was edited directly per
   its own "This file is the source" declaration. Flagging so the record shows the clause was checked, not missed.
3. **trace.py --check's two pre-existing failures** (MEM-14, PERF-7a: DECIDED rules from the Metal-unify round,
   D-044..D-051, with no spec.lock line) predate this job and are not its to close - whoever owns those rules
   owes the lock lines.
4. **The legacy-engine window** (Behaviour change above): an off-protocol engine printing a memory ERR text
   now gets ERR-2/400 instead of ERR-7/503. If the manager wants a transitional guard (the text answered
   retryable without naming a refusal kind), it is a small addition to the `except ValueError` handler - but
   the pin as written forbids any mapping, so it would need the pin's shape decided first.
5. **tools/release_gate.py:1097's comment** still names "qfn_engine.py's RAM_SHORT / VRAM_SHORT" (stale since
   this commit). Its log-scan regexes are valid as-is; the comment is the GPU gate's owner's call (the gates
   are the manager's territory).

## Process

No GPU, no engine build, no nvidia-smi; relative paths only (the documented venv python for Python);
`scratch/` for TMPDIR; no `cd`/`cd ..`, no `git stash`, no `pkill -f`/`pgrep -f`; no sub-agents; no questions
asked; named-path commits, never `git add -A`; the plan's named tests one at a time (the one joint command
disclosed above); no test weakened; no Co-Authored-By / Claude-Session / Assisted-by lines.
`PLAN-p3-delete-qe-refusals.md` left untracked (the shared exclude 1882, the house pattern for plan files);
this report committed with `git add -f` (the shared exclude 1883, the house way for branch reports).