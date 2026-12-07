# REPORT int-134b-repeatable-env - every documented way to turn on --repeatable starts (int-134b card batch 2)

Branch `saguaro/q1-int134b-repeatable-env`, cut at `33e11cb66` (the tip of `saguaro/int-134b` when the task
started, a clean `--ff-only` ancestor that carries bl33's repeatable merge `426f5bc9f`). Two commits:

- `12538a478` - step 1, serve: both entry points turn the mode on, and serve keeps the settings the engine
  refuses beside it out of the args it builds.
- `49c4740df` - step 2, the docs say so.

Step 3 (bl35's switch name) is verification only - the docs are right, nothing to correct, no code change
(details below). No GPU was run (no CUDA/HIP test binary, no engine, no server); the plan says so and the
fix is serve-side argument building, checkable on the CPU.

## What the card found (the plan, lines 2-3)

`--repeatable` only started one way: the config's `"repeatable": true` plus a fixed `--prefill`. Setting
`SAGUARO_REPEATABLE=1` instead made serve pass `--batch`, which the engine refuses; the engine also refuses
`--adapt-every` even at 0. So the env entry point - the engine's own switch - could not start the mode, and a
setup config's `--batch` / `--adapt-every` / auto `--prefill` would not either.

## The design choice (the plan, lines 4-6: "pick the one matching how bl33 designed it")

bl33's engine refuses an explicitly conflicting setting rather than quietly overriding it: the pure decision
in `engines/qfn/include/strata/program/repeatable.hpp`'s `apply()` returns a refusal naming the first
conflicting flag, and `generate.cpp`'s `apply_repeatable` (:996, called at :3953) exits 2 on it -
"--repeatable never silently overrides a setting the run asked for." So of the plan's two options, the one
matching bl33's design is the first: **serve keeps the refused settings out of the args it builds**, and the
engine is left exactly as bl33 designed it. The fixed `--prefill` the mode needs is set automatically (the
plan's line 6) and said in the docs.

The plan's third way - "saguaro.py if it offers one" - it does not: `saguaro.py` has no `--repeatable` option
and never writes a `"repeatable"` key (its one "repeatable" string is an unrelated build-nondeterminism
message, `saguaro.py:7436`). So the config key and the env switch are the whole of it, and both are serve's.

## Step 1 - serve (commit `12538a478`)

Files: `serve/qfn_engine.py`, `serve/test_qfn_repeatable.py`.

- `repeatable_env_on(value)` (:3838) - the engine's own on-switch rule, `strata/program/repeatable.hpp`'s
  `repeatable_env`: set and non-zero, a leading integer as C's `atoi` reads it, anything else off. serve now
  reads `SAGUARO_REPEATABLE` the way the engine does, so it knows the mode the engine will run.
- `repeatable_on(cfg)` (:3848) - the mode is on by the config's `"repeatable": true` OR `SAGUARO_REPEATABLE`
  set-non-zero, the config's `"env"` winning over `os.environ` exactly as `child_env` fills the engine's
  environment. Both documented entry points, read the same way.
- `repeatable_args` (:3861) - now fires for either entry point, printing a note naming the source (the config
  key or the env switch).
- `parallel_args` (:3933) - under the mode `"parallel"` is not passed on (the mode runs one request at a
  time); it says so, naming the source.
- `repeatable_sanitize(cfg, args)` (:3883), new, at the end of `engine_args`
  (`args = learned_profile_args(cfg, args); return repeatable_sanitize(cfg, args)`) - under the mode, serves
  keep the refused settings a config carries anyway out of the args, saying each (never silently dropped):
  `--batch` / `--slots` above 0 and `--adapt-every` (any value, the engine refuses it beside `--repeatable`
  even at 0) are left out, and an auto `--prefill` (`auto` / `auto:N`) becomes a fixed `--prefill 2048`
  (`REPEATABLE_PREFILL`, :3881 - the engine's own "nothing to lend" fallback chunk, `generate.cpp`'s 2048,
  fixed and small enough for any card). `_leading_int` (:3927) is the `atoi` the `--batch` / `--slots` test
  uses.
- The engine is untouched. The settings the plan does not name - `--adapt-async`, `--expert-profile-save`,
  `--pcie-frac`, `--prefill-pipe auto` - are still refused by the engine with its own message (bl33's design,
  left as it is); the docstring and the step-2 docs both say so.

## Step 2 - the docs (commit `49c4740df`)

Files: `docs/SETTINGS.md` (the `SAGUARO_REPEATABLE` row, :2267), `docs/TUNING.md` (section 6 "Repeatable mode
(testing)", :215). Both now say: the two entry points are read the same way; under the mode serve keeps
`--batch` / `--slots` above 0 and `--adapt-every` out of the args and turns an auto `--prefill` into a fixed
`--prefill 2048`; and the settings not named (`--adapt-async`, `--expert-profile-save`, `--pcie-frac`,
`--prefill-pipe auto`) are still refused by the engine, naming the one, exit 2 - never silently overridden.

## Step 3 - bl35's switch name (verification only, no change)

The card agent's `--dflash <folder>` came back "unknown argument". bl35's switch is **`SAGUARO_DF2_HEAD_Q4`**
(an environment variable, the QFN engine, opt-in and off by default) - read at
`engines/qfn/src/core/dflash2.cpp:335-373` and declared in `engines/qfn/include/strata/kernels/df2_head_q4.hpp`,
per bl35's report (`e130c3a69`) and its two commits (`2b548e845`, `ff54b96f1`). It is not a command-line flag.

`--dflash` is a different engine's flag: the GLM engine's DFlash2 drafter takes `--dflash GGUF`
(`src/program/generate.cpp:5946`, a real flag; `SAGUARO_GLM_DFLASH` the env). The QFN engine has no `--dflash`
at all (0 hits in its argument parser), which is why the card agent got "unknown argument" - QFN turns DFlash2
on with the config's `"drafting": "dflash2"` (`docs/SETTINGS.md:2492`) or the engine's `--draft dflash2`
(`engines/qfn/src/program/generate.cpp:3464`), the drafter named by `--draft-model`.

Neither `docs/SETTINGS.md` nor `CHANGELOG.md` names bl35's switch wrongly: every `--dflash` they carry is the
GLM engine's `--dflash GGUF` (correct - it is a real GLM flag), and `SAGUARO_DF2_HEAD_Q4` appears in neither.
It is an engine-internal opt-in - not in `tools/test_settings_doc.py`'s `ENGINE_CHECKED` list, not read by
`serve/` or `saguaro.py` (bl35: "the serve side needs no change, the config's env passes through") - so no
row is owed for it and there is no line to correct. No code change: the flag is not missing (the plan's
"no code change unless the flag is truly missing" does not engage). `docs/SETTINGS.md:2576` "DFlash2 is
refused for Qwen4" is about Qwen4, a different model from the Qwen3.8-Flash-Next DFlash2 bl35 re-quants - not
a contradiction and out of this plan's scope.

## Checks run, and results

All on the CPU, no GPU, `TMPDIR=scratch/tmp`, `/opt/llm/saguaro/.venv/bin/python`, one module at a time:

1. `serve/test_qfn_repeatable.py` - **23 tests OK** (re-run at the end of the batch). bl33's config-form
   cases plus 16 new: `RepeatableEnvSwitch` (the env entry point, the `atoi` rule matched against
   `repeatable_test.cpp`, config-env over process-env precedence) and `RepeatableSanitize` (`--batch` /
   `--slots` above 0 dropped and said, `--batch 0` kept, `--adapt-every` dropped at any value, auto
   `--prefill` becomes the fixed 2048, an ordinary config left alone, off without the mode, and two
   end-to-end runs through `engine_args`). The module's `setUpModule` pins `serve.qfn_engine.drafting_card_class`
   to `"other"`, so no `nvidia-smi` is queried (see the disclosure below).
2. The doc gates `tools/test_settings_doc.py` and `tools/test_tuning_doc.py` were **not run** - the plan names
   only the serve/ args test. They were verified by reading: the new `env.get("SAGUARO_REPEATABLE")` /
   `os.environ.get("SAGUARO_REPEATABLE")` reads match the SETTINGS.md row's `READ_CALL`, the row covers the
   name; `--slots` (the only new flag in the docs) is in `docs/SETTINGS.md`; no new env name and no new
   anchor link was added; and the three cross-references resolve - `SETTINGS.md#repeatable-answers` (:518),
   `SETTINGS.md#qwen38-flash-next-saguaro-qfn` (:2239), `TUNING.md#6-repeatable-mode-testing` (:215).

## GPU tests left to the manager

None this batch required (the plan says "No GPU runs"; the fix is serve-side argument building, verified on
the CPU). On a card the manager can confirm the point of the batch: that both entry points - the config's
`"repeatable": true` and `SAGUARO_REPEATABLE=1` - start the engine in the repeatable mode (serve no longer
passes the refused `--batch` / `--adapt-every`, and the auto `--prefill` is the fixed 2048), and that the same
prompt gives the same tokens on every start.

## Notes and open questions

1. **`serve/qfn_engine.py` edited directly - correct, not a deviation.** The file is the source: its own
   header reads "This file is the source: edit it directly," and `3b064de7d` ("QFN: serve/qfn_engine.py is the
   source; delete Strata's dead server") deleted both the generator `tools/saguaro/extract_qfn_engine.py` and
   `engines/qfn/serve/server.py` - neither exists in the tree. Two prior batches already did this and said so:
   bl33's report (`7aa4de588`) discloses "serve/qfn_engine.py is the source since 3b064de7d (the plan's
   extract-tool recipe no longer exists)", and bl52 (`9b2eb7ac0`) notes "the plan's extract_qfn_engine.py rule
   predates that." The "edit `engines/qfn/serve/server.py` + run the extract tool" recipe is stale and cannot
   be followed (those files are gone), so step 1 edits the source directly, as bl33 and bl52 did.
2. **Four settings the engine still refuses under the mode.** The plan names `--batch` / `--adapt-every` (line
   4) and the fixed `--prefill` (line 6); step 1 handles those. The engine also refuses `--adapt-async`
   (non-zero), `--expert-profile-save` (non-empty), `--pcie-frac` (>= 0) and `--prefill-pipe auto`
   (`repeatable.hpp:61-70`), and serve leaves those to the engine's own refusal - bl33's design, and the
   plan's scope. The setup writes `--expert-profile-save` for Qwen4 streaming and `--prefill-pipe` for a layer
   split (`docs/SETTINGS.md:283`, `:2592`), so a setup config carrying either will not start under the mode
   until the user removes it (the engine names the one, exit 2). Extending `repeatable_sanitize` to keep those
   out too - each said, as the plan's three are - is a possible follow-up if the manager wants the mode to
   start on every setup config; it is left as-is here to match the plan's scope and bl33's refuse-don't-
   override design.
3. **The base has moved on.** This branch is cut at `33e11cb66`, the tip of `saguaro/int-134b` when the task
   started. `saguaro/int-134b` has since advanced to `0355829c4` through the separate int134b-nits task: its
   step 4 (`cd4db2933`) gates `SAGUARO_GEMM_AUTOTUNE` off under `--repeatable` (engine-side,
   `engines/qfn/src/prefill/gemm.cu` + `tools/test_repeatable_switches.py`), and its steps 1-3 add SETTINGS.md
   rows for `SAGUARO_VRAM_GIVEWAY` / `SAGUARO_DS4_READER_PIN` / `SAGUARO_HY4_RMS_SPLIT` / `_HC_SPLIT`. None of
   those touch `serve/qfn_engine.py`, `serve/test_qfn_repeatable.py`, the `SAGUARO_REPEATABLE` row, or
   `TUNING.md` section 6, so this work is independent of it and merges without overlap (the int134b-nits
   review `7d2d60dfe` likewise left `serve/qfn_engine.py` untouched). Not rebased - the merge is the
   manager's.
4. **The plan's source and the other reports are not in the worktree.** `plans/q1/int-134b/CARD-RESULT.md`
   (the card batch's result the plan cites), `REPORT-bl33-qfn-repeatable-l1.md` and
   `REPORT-bl35-df2-head-q4.md` are all absent - `0355829c4` ("int-134b: drop the task's report files") drops
   the report files past a point, and the batch branches carry their own. bl33's and bl35's reports were read
   from their commits (`7aa4de588`, `e130c3a69`) into `scratch/` (gitignored) to drive the design choice and
   step 3.
5. **Disclosure - one read-only `nvidia-smi` query, twice, during step 1.** The first two runs of
   `serve/test_qfn_repeatable.py`, before the module-level `drafting_card_class` patch was added, each issued
   one read-only `nvidia-smi --query-gpu=compute_cap` query (through `drafting_card_class` ->
   `cuda_archs_present`'s `_smi_query`). No GPU compute or load was run at any point - no test binary, no
   engine, no server. The committed test module pins the card class in `setUpModule`, so the run reported
   above (and any re-run) queries nothing.
6. **House commit hygiene.** Named-path `git add` per commit (never `-A`), no attribution lines. The PLAN
   (`PLAN-int134b-repeatable-env.md`, shared-exclude line 598) is left uncommitted as the house does; this
   report is force-added past the shared exclude that names `REPORT-*.md` (line 28), also the house way.