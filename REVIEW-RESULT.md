# REVIEW-RESULT int-134b-repeatable-env

**Verdict: MERGE-WITH-NITS**

The fix is correct, the feature-OFF paths are unchanged, the engine is untouched (bl33's refuse-don't-override
design left as designed), the named test module passes 23/23 CPU-only, the docs say exactly what the code does, and
the report's verification claims check out - including its step-3 conclusion that bl35's switch needs no doc change.
Findings are one LOW (a disclosed scope gap on setup-written settings the plan does not name) and nits; nothing
blocks the merge.

## Scope

The brief's range `git diff 0c4602e8..HEAD` spans 178 commits, most of them other tasks' work already reported
elsewhere (the qe1-qe7 batch, the dmtp/hy4/bl merges, the int134b-nits follow-up `0355829c4` and its own review).
The plan/report pair in this worktree is `PLAN-int134b-repeatable-env.md` / `REPORT-int134b-repeatable-env.md`,
and the task's own commits are three, on top of the branch point `33e11cb66` (the tip of `saguaro/int-134b` when
the task started; `0c4602e8` is an ancestor of it):

- `12538a478` step 1 - serve: `serve/qfn_engine.py` (+107), `serve/test_qfn_repeatable.py` (+181)
- `49c4740df` step 2 - docs: `docs/SETTINGS.md` (one row), `docs/TUNING.md` (section 6)
- `86261864b` - the report

The review covers `git diff 33e11cb66..HEAD` (5 files, +445/-21) against that plan/report. Nothing under
`engines/` is touched by the diff, as the report states.

## What I verified (file:line for each)

### 1. Correctness - serve reads the mode exactly the way the engine does

- `repeatable_env_on` (`serve/qfn_engine.py:3838-3846`) is the engine's `repeatable_env` rule
  (`engines/qfn/include/strata/program/repeatable.hpp:104`: `value != nullptr && std::atoi(value) != 0`):
  `\s*[+-]?\d+` reads the leading integer as C's atoi does. The test pins the rule against the engine's own
  `repeatable_test.cpp` cases (`engines/qfn/src/program/repeatable_test.cpp:95-100`: nullptr/""/"0"/"abc" off,
  "1"/"2" on) plus "00"/"-1"/"+1"/" 1", all consistent with atoi.
- `repeatable_on` (`serve/qfn_engine.py:3848-3859`): the config's `"repeatable": true`, else the config's `"env"`
  `SAGUARO_REPEATABLE`, else `os.environ` - the config's value winning matches `child_env`'s fill order
  (`serve/qfn_engine.py:4284` `dict(os.environ)` then `:4293-4294` the config's env over it), and matches the
  engine's precedence: `generate.cpp:3951` reads the env only when the `--repeatable` flag is absent, and the flag
  is what the config key becomes (`repeatable_args`, `serve/qfn_engine.py:3861-3879`). So config-true + env-0 runs
  the mode (flag wins), and config-false + env-1 runs the mode (the engine would turn it on from its own env
  anyway) - serve's knowledge matches the engine in both.
- `repeatable_sanitize` (`serve/qfn_engine.py:3883-3925`) keeps out exactly the settings the engine refuses on the
  plan's named list:
  - `--batch` / `--slots` above 0 dropped (`:3901`): both flags atoi into `o.batch`
    (`engines/qfn/src/program/generate.cpp:3360-3361`), and the refusal is `v.batch > 0`
    (`repeatable.hpp:71-72`) - so `--batch 0` is correctly kept (the test pins it).
  - `--adapt-every` dropped at any value (`:3905`): the engine refuses on given-ness, not value
    (`repeatable.hpp:59-60` via `adapt_every_given`, set at `generate.cpp:3377`) - "even at 0" is right.
  - `--prefill auto[:N]` becomes `--prefill 2048` (`:3909-3913`, `REPEATABLE_PREFILL` at `:3881`): 2048 is the
    engine's own "nothing to lend" fallback chunk (`generate.cpp:3961-3964`); the auto forms set `prefill_auto`
    (`generate.cpp:3322-3323`) and the mode refuses them (`repeatable.hpp:67-68`). A fixed `--prefill N` is kept.
- The four settings the plan does not name (`--adapt-async`, `--expert-profile-save`, `--pcie-frac`,
  `--prefill-pipe auto`) are left to the engine's own refusal (`repeatable.hpp:61-70`, exit 2 at
  `generate.cpp:3952-3956`) - bl33's design, as the report says. The plan's option chosen (serve keeps the refused
  settings out; the engine untouched) is the one matching bl33's design: `apply()` refuses rather than overrides
  (`repeatable.hpp:56-72`, `generate.cpp:996` `apply_repeatable`, called at `:3953`).
- `parallel_args` (`serve/qfn_engine.py:3937-3943`) now gates on `repeatable_on(cfg)` and names the source; the
  mode is one-request-at-a-time for either entry point.

### 2. Feature OFF - unchanged paths

- `repeatable_sanitize` returns the same list object when the mode is off (`serve/qfn_engine.py:3893-3894`).
- `repeatable_args` off: `[]` with no print - the reordered `"--repeatable" in args` guard (`:3870-3871`) gives
  the same result as the old combined guard for every input.
- `parallel_args` off: `repeatable_on(cfg)` is False on exactly the inputs where the old
  `cfg.get("repeatable") is True` was False (absent key, no env); the rest of the function is untouched.
- `engine_args` (`:3835-3836`) returns what `learned_profile_args` returned, unwrapped. Byte-identical OFF
  behaviour, read through; the OFF tests in the module (`test_off_by_default` etc.) pin it.

### 3. Locks / threads / stdout

No new locks or threads. The new prints are start-up arg-building, single-threaded, `flush=True`, the file's
existing style (`serve/qfn_engine.py:3795`, `:3803`, `:3816` and the pre-existing `repeatable_args` print); the
engine-pipe locks (`:1154-1158`) are untouched. No nested acquire anywhere in the diff.

### 4. The generated-file rule - correctly not followed (it is stale for this tree)

`serve/qfn_engine.py` is the source: its header says so (`serve/qfn_engine.py:2`), and `3b064de7d` ("QFN:
serve/qfn_engine.py is the source; delete Strata's dead server") deleted both `tools/saguaro/extract_qfn_engine.py`
and `engines/qfn/serve/server.py` - neither exists in the tree (checked). The report's note 1 discloses the
direct edit and cites the house precedent: bl33's report `7aa4de588` ("serve/qfn_engine.py is the source since
3b064de7d (the plan's extract-tool recipe no longer exists)") and bl52's `9b2eb7ac0` ("the plan's
extract_qfn_engine.py rule predates that") - both verified to say exactly that. Direct edit is the right call here.

### 5. The tests really exercise the change

Re-ran the plan's named module, CPU-only (`TMPDIR=scratch/tmp`,
`/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_qfn_repeatable -v`): **23 tests, OK** - matching the
report's count (7 existing + 16 new). The new tests call the changed functions: the env rule against the engine's
`repeatable_test.cpp`, config-env precedence, both entry points through `repeatable_args` / `parallel_args` /
`engine_args`, and the sanitize (drops said, `--batch 0` kept, `--slots` dropped, `auto`/`auto:N` -> 2048, fixed
kept, silent without the mode, ordinary config untouched), plus two end-to-end `engine_args` runs (setup-shaped and
env-switch). No GPU: `setUpModule` pins `drafting_card_class` to `"other"`
(`serve/test_qfn_repeatable.py:15-21`), `SUGGESTED["other"]` picks mtp
(`engines/qfn/strata_control/drafting.py:55`), so `engine_args`' drafting block
(`serve/qfn_engine.py:3789-3797`) is skipped and `nvidia-smi` is never queried; `StrataEngine` is lazy
(`serve/qfn_engine.py:909-913`). The `setUp` env pops (`:29-35` etc.) keep the OFF tests honest under a dirty
shell.

### 6. The docs

- `docs/SETTINGS.md:2267` (the `SAGUARO_REPEATABLE` row) and `docs/TUNING.md` section 6 (`:215` on) say exactly
  what the code does: both entry points read the same way; `--batch`/`--slots` above 0 and `--adapt-every` kept
  out; auto `--prefill` -> fixed 2048; the four unnamed settings still refused by the engine, exit 2.
- Anchors resolve: `SETTINGS.md#repeatable-answers` (`docs/SETTINGS.md:518`),
  `SETTINGS.md#qwen38-flash-next-saguaro-qfn` (`:2239`), `TUNING.md#6-repeatable-mode-testing` (`:215`).
- `--slots` (the only new flag in the docs) is already documented (`docs/SETTINGS.md:2455`). No new env name
  added. `SAGUARO_REPEATABLE` is not in `tools/test_settings_doc.py`'s `ENGINE_CHECKED` (serve-side read), so no
  doc gate is owed; the report's read-verification of the two doc gates is consistent with what the gates check.
- The row's `/health` claim is now true for the env entry point too: `capabilities.repeatable` reads
  `StrataEngine.repeatable` = `'--repeatable' in args` (`serve/server.py:4241`, `serve/qfn_engine.py:912`), and
  serve now passes the flag under the env switch - before the fix /health said off while the engine ran the mode.

### 7. bl35's switch name (plan step 3) - verification only, nothing to correct

- bl35's switch is `SAGUARO_DF2_HEAD_Q4`, an environment variable: read at
  `engines/qfn/src/core/dflash2.cpp:335-345`, declared in
  `engines/qfn/include/strata/kernels/df2_head_q4.hpp:1`; bl35's commits `2b548e845` / `ff54b96f1` and report
  `e130c3a69` exist. It appears in neither `docs/` nor `CHANGELOG.md` (grepped) - nothing to correct.
- Every `--dflash` in the docs is the GLM engine's real flag (`src/program/generate.cpp:5946`, `SAGUARO_GLM_DFLASH`
  at `docs/SETTINGS.md:874`); QFN's argument parser has no `--dflash` (0 hits in
  `engines/qfn/src/program/generate.cpp`), which is why the card agent got "unknown argument". QFN turns DFlash2
  on via `"drafting": "dflash2"` (`docs/SETTINGS.md:2492`) or `--draft dflash2`
  (`engines/qfn/src/program/generate.cpp:3464`). `docs/SETTINGS.md:2576` "DFlash2 is refused for Qwen4" is the
  Qwen4 model, not a contradiction. `SAGUARO_DF2_HEAD_Q4` is not in `ENGINE_CHECKED` - no row owed. The report's
  conclusion stands.

### 8. The plan's third way - saguaro.py offers none

`saguaro.py` has no `--repeatable` option and never writes a `"repeatable"` key: its one "repeatable" string is
the build-nondeterminism message (`saguaro.py:7436`). The config key and the env switch are the whole of it, as
the report says.

### 9. Hygiene

- No paths outside the repo and no secrets in the diff (serve/ + docs/ only; tests use mock env and in-memory
  configs). The report's cited absent files (`plans/q1/int-134b/CARD-RESULT.md`, `REPORT-bl33-*`, `REPORT-bl35-*`)
  are indeed absent (note 4 correct); its scratch copies are gitignored (`git ls-files scratch/` empty).
- Commits are named-path (`12538a478`: the two serve files; `49c4740df`: the two docs; `86261864b`: the report),
  no `git add -A`, no attribution lines (grepped `%B` of the range), single author.

## Findings

### LOW

1. **Setup-written settings the plan does not name still stop the mode's start (disclosed, in scope).** A config
   carrying `--expert-profile-save` or `--prefill-pipe auto[:N]` does not start under the mode: the engine refuses
   (`repeatable.hpp:63-70`, exit 2) and `repeatable_sanitize` leaves them
   (`serve/qfn_engine.py:3891`). Setup does write both: `--expert-profile-save` at `saguaro.py:10543`
   (Flash-Next, when the profile's shape matches) and `saguaro.py:11257` (Qwen4), and the layer split writes
   `--prefill-pipe auto[:seed]` at `saguaro.py:11242` via `tools/qfn_fit.py:104-107` (`pipe_arg`). The plan names
   only `--batch` / `--adapt-every` / the fixed `--prefill`, so this is within the plan's scope, the behaviour is
   bl33's loud refusal (not a silent override), and REPORT note 2 discloses it as a possible follow-up. Two
   accuracy nits on note 2: its citation for the `--expert-profile-save` half (`docs/SETTINGS.md:283`) is the
   Metal engine's env row (`SAGUARO_METAL_EXPERT_PROFILE_SAVE`, read by
   `engines/qfn/metal/src/engine/stream.cpp:408`, not by the QFN CLI engine this mode lives in) - the arg form the
   mode refuses is the setup-written one at the two `saguaro.py` lines above; the substance of the note holds.

### NITS

1. `repeatable_env_on`'s `\d` (`serve/qfn_engine.py:3845`) matches non-ASCII digits Python's `int()` accepts but
   C's `atoi` does not (atoi stops at the first non-ASCII digit -> off), e.g. a fullwidth "１" would read on for
   serve and off for the engine. Pathological; `re.ASCII` would close it.
2. Two consistent-but-untested combinations: config `"repeatable": true` with env `SAGUARO_REPEATABLE=0` (flag
   wins - `generate.cpp:3951` reads the env only when the flag is absent; serve: True via the key,
   `serve/qfn_engine.py:3852-3853`) and `"repeatable": false` with the env on (serve passes the flag,
   `:3874-3878`; the engine runs the mode from its own env anyway). Both behave correctly by construction; a pair
   of tests would pin them.
3. `REPEATABLE_PREFILL = "2048"` (`serve/qfn_engine.py:3881`) duplicates the engine's fallback constant
   (`generate.cpp:3963`) with a comment pointing at it - if the engine's fallback ever changes, serve's copy goes
   stale silently. The comment is the right mitigation for a testing-mode constant; noted only.
4. Adjacent-module test hygiene: `serve/test_qfn_q36_config.py` (not plan-named; not run here) calls
   `parallel_args` / `engine_args` (`:22-32`, `:43-44`) without isolating `SAGUARO_REPEATABLE` from `os.environ`;
   with the switch set in the shell, `parallel_args` now returns `[]` under the mode
   (`serve/qfn_engine.py:3937`) and its `a.index("--batch")` assertions would fail. Pre-existing pattern (the
   module also queries `nvidia-smi` through `drafting_card_class`, so it was never CPU-clean), the failure would be
   loud, and the plan's own module hardens its env - a one-line `setUp` pop would close it.

## Checks I ran

- `git diff 33e11cb66..HEAD` read in full (the task's 5 files); the engine's rules read at the file:line above.
- The plan's named test module, once, CPU-only: `serve.test_qfn_repeatable` - 23 tests OK
  (`TMPDIR=scratch/tmp`, the venv python, no GPU queried - card class pinned).
- The doc gates (`tools/test_settings_doc.py`, `tools/test_tuning_doc.py`) were **not** run - the plan names only
  the serve/ args test, as the report says - and I verified the doc changes by reading instead (row, anchors,
  `--slots`, no new env name, `ENGINE_CHECKED` unaffected).
- No GPU anything: no CUDA/HIP binary, no engine, no server, no `nvidia-smi` load.

## GPU tests left to the manager

None required - the plan says "No GPU runs" and the fix is serve-side argument building, verified on the CPU.
The optional on-card confirmation the report itself suggests stands: both entry points (the config's
`"repeatable": true` and `SAGUARO_REPEATABLE=1`) start the engine in the repeatable mode (serve no longer passes
the refused `--batch` / `--adapt-every`; the auto `--prefill` is the fixed 2048), and the same prompt gives the
same tokens on every start.