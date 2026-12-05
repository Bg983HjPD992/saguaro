# FIX-REPORT - REVIEW-RESULT.md findings, fixed or answered

The review's verdict was FIX-FIRST on two correctness bugs (H1, H2); everything else was nits or test gaps.
Both FIX-FIRST findings are now fixed, the cheap nits are fixed, and the four test modules the review ran all pass
(CPU only, one at a time). No GPU command was run in this pass: no CUDA/HIP test binary, no engine, no nvidia-smi -
the GPU checks are listed for the manager at the end. Every fix is its own commit (hashes below); `git log
5f32e9315..HEAD` carries them.

This pass resumed after an interruption: H1 was already fixed and committed (2ef58fbf3) before the stop. It was
verified here (the fix and its three tests), not redone.

## High (FIX-FIRST)

### H1 - `--update` on a Windows + HIP install raised `KeyError` in the vision rebuild - FIXED (2ef58fbf3, verified)
`refresh_vision` now passes the engine stamp's ROCm root (`pc["rocm"] = meta.get("rocm") or "/opt/rocm"`) and, on
Windows, its bin (`pc["rocm_bin"] = meta["lib_dirs"][0]`) in `pc`, exactly as `refresh_engine`'s own HIP path does
(saguaro.py:3313-3316), so `compile_vision`'s `hip_toolchain` finds what it reads. Three tests in
tools/test_update_cli.py (`VisionRefresh`: hip, qfn, cuda) pass. No further change was needed.

### H2 - a failure *after* a successful engine rebuild reverted the engine but kept the new stamp - FIXED (21d95d019)
`do_update`'s per-config block is restructured: `refresh_engine` and `refresh_vision` no longer share one `try` with
one backup of `cfg["exe"]`.
- **Engine phase fails** (any `SystemExit` or `Exception`): the engine from before is restored **and the build stamp
  goes back with it** (`stamp_before` is snapshotted per config and written back / unlinked). The install can no
  longer end up as old binary + new stamp - the state in which `refresh_engine` and `engine_stale_note` (both of
  which compare only the stamp) call it up to date forever.
- **Engine phase succeeds, reader phase fails**: the engine and its stamp **stay** - they are the one consistent
  state (the engine really was built from the new source); only the reader goes back to the one from before. This
  is the review's "rollback scoped to the engine build alone", and it does not throw away a completed engine build.
- The stamp snapshot is taken per config, so with several configs sharing one stamp, a later config's failure
  restores the stamp exactly as the earlier configs' successes left it.
- Tests (tools/test_update_cli.py, `UpdateWithAPictureReader`, four new): a reader that dies mid-build keeps the
  engine it was built with (exit 1, stamp new, engine new, reader restored, no `.update-prev` left); the update
  after such a failure rebuilds **no** engine (the stamp is consistent - the stale-silently-forever scenario is
  gone) and retries only the reader; a reader that does not compile fails the run; a failed engine build puts the
  stamp back with the engine (`compile_engine` patched to write a stamp then die - the review's "or the stamp
  restored with it" branch).

Fixed together with H2 in the same commit, because they live in the same block: **M1, M2, L4, L5, L11** (below).

## Medium

### M1 - a vision build that does not compile still exited 0 - FIXED (21d95d019)
`refresh_vision` now returns a bool (`False` only when the reader's source changed and its build did not compile);
`do_update` marks the config failed, so the run exits 1 - the promise docs/SETUP.md already makes ("a failed build
leaves the engine from before in place and exits non-zero") now holds for the readers too, not only the engine. The
reason is still said by `refresh_vision` ("the model reads text only - --setup --rebuild tries again"). Test:
`test_a_reader_that_does_not_compile_fails_the_run`.

### M2 - the vision binaries were not protected at all - FIXED (21d95d019)
`do_update` now keeps the reader from before beside it (`<vision-glm>.update-prev`, the same mechanism the engine
uses and the review calls fine) and restores it when the reader's build fails or dies; the copy goes on success.
The reader's exe path is resolved like the engine's (L4).

### M3 - `engine_stale_note` misses the multi-target case - NOT FIXED (deliberate)
Why: the note would have to know which engine target this config's exe is, and that map (exe -> target:
`DS4_EXE`->"maya-ds4", `qfn_exe()`->QFN_TARGET, ...) lives in saguaro.py's `refresh_engine`. Importing the 13k-line
CLI script (and its ~20 module imports) into the server's start path to get it is exactly the start-up cost L2
warns against, and duplicating the map in serve/update.py is the drift L9 complains about. The plan's letter (step
2: "the source hash differs from the build's stamp") is met - the code does what the plan words; the gap is the
plan's own wording. Suggested follow-up: record the built-from source per target in the stamp (or a small shared
exe->target table both modules import), then teach `engine_stale_note` the "src matches but this target is not in
`targets`" case. The manager's two-model supervised-start check (below) exercises this scenario - today it warns
about nothing, by design of this answer.

### M4 - `Updater.holds()` lost its only test - FIXED (26a5e953c)
New direct test (serve/test_update.py, `Updating.test_holds_is_a_release_this_checkout_already_has`): a folder
detached at the release's tag holds it, one before the tag does not, a tag not here cannot be held - the v1.1.86
rule (a release offered again after every update, each one a model reload) pinned at `holds()` itself, alongside
the beta-channel assertions the rewritten test keeps.

### M5 - `refresh_vision` had no test - FIXED across 2ef58fbf3 + 21d95d019 + 45598554f
The review predates the H1 commit, which added the three `VisionRefresh` pc-capture tests (hip / qfn / cuda). This
pass added what M5 named most ("no test gives a config a `vision` entry"): four `do_update`-flow tests with a
config that has a `"vision"` entry (21d95d019) and three currency-rule tests (45598554f). `refresh_vision`'s
branches now covered: HIP/QFN/CUDA pc, stale-by-src, stale-by-archs, stale-by-QFN-backend, current-left-alone,
compile-fails-the-run, dies-mid-build-keeps-the-engine.

### M6 - the server wiring is checked by grepping its source - NOT FIXED (deliberate)
Why: exercising `main()`'s start path means booting serve/server.py's startup (engine handoff, model load, HTTP
server) under mocks - a test-harness build of its own, not a cheap nit, and the start path's units are covered by
serve/test_server.py's 222 tests. The grep test pins the four wiring points (the import, the call, the loud line,
the `/health` field) and `engine_stale_note` itself is properly unit-tested (serve/test_update.py `EngineStale`,
tools/test_update_cli.py `ServerStaleWarning`). Suggested follow-up: a start-path test that patches the engine
handoff and asserts the note reaches stdout and `/health`.

## Low / nits

### L1 - the channel line is hidden on the installs it is for - NOT FIXED (deliberate)
Why: it is a dashboard front-end behaviour change - serve/web/server.js's `loadUpdate()` returns early when the
model is off behind llama-swap; making About fetch update info regardless touches the web server's endpoint
contract and the dashboard's test surface, for a display state. The part U1 exists for - the stale-engine warning -
rides `/health` (serve/server.py:9159) and does show in that state, as the review notes. Suggested follow-up for
the owner: let About read the channel from `/health` (or a small endpoint that does not need the model) so the line
shows with the model off.

### L2 - new start-up work on every start - NOT FIXED (deliberate)
Why: `engine_stale_note` feeds `/health` and the dashboard's About even when no supervisor started the server, so
the source hash is needed on every start, not only supervised ones; making it lazy moves the cost into the health
check (the very thing the feature must not time out) or changes what About shows. The cost is one sha256 pass over
~25 MB / ~900 files per start (tens of ms), before the server serves. The manager's supervised-start check (below)
measures it on a real box - the review lists it there too.

### L3 - the duplicated currency rule was weaker than the one it copies - FIXED (45598554f)
New `vision_stamp_current(vmeta, src, meta, pc, qfn)` in saguaro.py - the rule `vision_encoder_ready` /
`qfn_vision_reader` already applied (compiled from this source, archs covered, and for QFN's reader the same
backend) - now asked by `refresh_vision`, `vision_step`, `vision_encoder_ready` and `qfn_vision_reader`, so the
copies cannot drift. `--update` no longer leaves a reader silently stale after an update that changed the arch
list. The two setup-path call sites keep textually identical conditions (no behaviour change there); three tests
in tools/test_update_cli.py (archs stale, QFN backend stale, current left alone).

### L4 - the backup path was not resolved - FIXED (21d95d019)
`do_update` resolves `cfg["exe"]` the way `refresh_engine` does, so the backup/restore targets the file the build
actually swaps (a relative or symlinked exe no longer backs a different file than the one rebuilt). The reader's
exe is resolved too.

### L5 - `except (SystemExit, Exception)` reported bugs as build failures - FIXED (21d95d019)
A non-`SystemExit` exception in the engine or reader build is now named - "the update hit a bug (KeyError: 'rocm')"
- instead of being tidied into the failed-build summary. The rollback still happens (the install stays consistent),
but the operator sees the real cause; H1's `KeyError` would have said so on the day it happened.

### L6 - a repeated `--config` without `--update` silently dropped all but the first - FIXED (6b0d273a9)
A warn now says the repeats are an `--update` feature and this run uses the first (the first-wins behaviour is the
code's deliberate one; the silence was the surprise - the old single-value argparse took the last).

### L7 - `--update --setup` silently ignored `--setup` - FIXED (6b0d273a9)
The combination is refused (`ap.error`), like `--configs-dir`: update the code first, then set the models up.

### L8 - no CHANGELOG entry - FIXED (adfc77cbf)
The 1.3.0 unreleased section names `--update` / `--ref` / `--config` / `--configs-dir`, the supervised stale line
and the dashboard's About for it, and the channels (release / beta <branch> / commit).

### L9 - `RELEASE_TAG` duplicated `TAG` - FIXED (329d54271)
`RELEASE_TAG` now lives in saguaro_version.py - which saguaro.py (`--update`'s latest-release-tag pick) and
serve/update.py (`vtuple`, the dashboard's compare) both already import - so the two release-tag shapes cannot
drift. The comment's "(the dashboard's compare, too)" is finally true.

### L10 - `latest_release_tag`'s "numbers, not text" rule was untested - FIXED (30005ddd7)
Two tests: a repo tagged v1.9.3 / v1.9.10 / v1.10.0 / v1.2.0 / not-a-version updates to **v1.10.0** (text order
would pick v1.9.3 - the fake repo's v1.0.0 / v1.0.1 sorted the same either way, which is why this was untested),
and a repo without a release tag has none (then `--update` needs a `--ref`).

### L11 - a `.update-prev` left behind if `--update` is interrupted - FIXED (21d95d019)
A leftover from an interrupted run is cleaned before the new backup is made (the next `--update` overwrites it
anyway; now it is gone either way). A hard kill (SIGKILL / power loss) between the copy and the restore can still
leave one - no Python code runs then - but the engine itself is untouched (the copy is made before the build
starts) and the next `--update` cleans it.

## Merge notes (the review's, unchanged by this pass)

- `REPORT-u1-supervised-update.md` is tracked, so `tools/test_repo_tidy.py` fails on this branch - the report's
  open question 4 says to drop it at the merge. `FIX-REPORT.md` is committed as this task requires; it and the
  report are both task files to drop at the merge (`PLAN-` / `REVIEW-` files are untracked).
- Open question 3 (an install sitting on the repo's default branch is `beta <branch>`, so its dashboard Update
  fast-forwards to the branch tip instead of offering the latest tag) is a real behaviour change for anyone
  tracking `main` today; it needs the owner's word before merge, not a code fix.

## Tests run in this pass (CPU only, one module at a time, venv Python)

| Module | Result |
| --- | --- |
| `tools.test_update_cli` | 28 OK (16 at review; +3 H1, +4 H2/M1/M2, +3 L3, +2 L10) |
| `serve.test_update` | 30 OK (29 at review; +1 M4) |
| `serve.test_dashboard` | 102 OK |
| `serve.test_server` | 222 OK |

No GPU command was run (no CUDA/HIP test binary, no engine, no nvidia-smi); no path outside the worktree was read
or written; scratch/ holds this pass's test logs.

## GPU work left to the manager (none run in this pass)

- A real `./saguaro.sh --update` on a production box: the nvcc / hipcc rebuild of the real engines and readers and
  the stamp swap - on Windows + HIP the H1 path (now fixed: `refresh_vision` passes the stamp's ROCm root/bin), and
  on any platform the H2 rollback (now scoped: an engine failure restores engine **and** stamp; a reader failure
  keeps the engine and restores the reader, exit 1).
- A real `--update` with a picture reader whose compile fails: exit 1, the engine from before in place with its
  stamp, the reader from before restored (the M1/M2/H2 paths on real binaries).
- A real supervised start under llama-swap with a stale engine: the `!!! ENGINE STALE` line in the journal, the
  About warning, and that the health check is not timed out by the start (including the `source_hash` cost, L2).
- A supervised start with **two** installed models, the second one's target never compiled: M3 means today it warns
  about nothing (not fixed here - see above).
- The dashboard's About in a browser: the channel line (note L1 - it will not appear while the model is off behind
  llama-swap) and the Update button within a beta channel against a real origin.
- `tools/run_qfn_serve_tests.py` / the QFN engine card tests (untouched code paths, listed for completeness).