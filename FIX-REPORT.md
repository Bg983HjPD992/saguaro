# FIX-REPORT - REVIEW-RESULT.md (this round) findings, fixed or answered

This round's review (diff 5f32e9315..f943b1fa4) was FIX-FIRST on two new correctness bugs - H1 (`--update` is a
silent no-op on every HIP / Metal / Intel install) and H2 (`--update --ref <branch>` does not move an existing local
branch to its tip) - both silent false successes on the feature's core paths. Both are fixed; the cheap nits (L2, L3)
are fixed; M1 (the review's "at minimum warn") is fixed. M2 and the previous round's accepted answers (that round's
M3, M6, L1, L2) needed no code change. L1 (cosmetic "rebuilt" detection) is left, with the reason. Every fix is its own commit
(hashes below); `git log f943b1fa4..HEAD` carries them. The diff is scoped to `saguaro.py` and
`tools/test_update_cli.py` - nothing else, and `serve/qfn_engine.py` / `engines/qfn/serve/server.py` are untouched.

No GPU command was run in this pass: no CUDA/HIP test binary, no engine, no nvidia-smi. The GPU checks are listed
for the manager at the end. Tests are CPU only, one module at a time, venv Python, TMPDIR under scratch/.

## High (FIX-FIRST)

### H1 - `--update` was a silent no-op on every HIP / Metal / Intel install - FIXED (e246d0295)

`do_update`'s per-config loop never called `select_build_backend`, so the `BUILD` / `STAMP` / `EXE` / `DS4_EXE` / ...
globals stayed on the CUDA `build/` folder. On an AMD / Mac / Intel host the stamp and engines live in `build-hip/` /
`build-metal/` / `build-sycl/`, so `refresh_engine` read `build/MAYA-BUILD.json` (None, or another backend's), found
`exe not in own`, and returned without checking; `refresh_vision` read the same wrong stamp and returned `True`; the
run printed "already up to date" for every config and exited 0 - a stale engine stayed stale under a success code.

Fix: each config now calls `select_build_backend(cfg.get("backend", "cuda"))` (saguaro.py:3514) *before* the stamp
snapshot, the two refreshes and the rollback - the same call the start path (saguaro.py:5861), `--bench`
(saguaro.py:6321) and the tuning path (saguaro.py:6560) already make first. The per-config `stamp_before`
snapshot then stays correct for mixed installs: each config's rollback restores what the previous configs left, in
that config's own folder.

Two tests (tools/test_update_cli.py, `UpdateOnAFakeInstall`): a `"backend": "hip"` config whose stamp lives in
`build-hip/MAYA-BUILD.json` is rebuilt by `do_update` (build/'s stamp untouched, no backup left), and a failed HIP
build restores `build-hip/`'s engine *and* stamp (the rollback targets the config's own folder). A negative check
confirmed the pre-fix code silently skipped the HIP config (rc 0, nothing built).

### H2 - `--update --ref <branch>` did not move an existing local branch to its tip - FIXED (c5b226e68)

`checkout_ref` fetched (`git fetch --tags origin`) then ran a bare `git checkout <ref>`. A fetch updates
remote-tracking refs, never local branches; when a local branch of that name exists - the normal state of a host that
tracks a branch, the plan's documented "our hosts pass a branch" - `git checkout <branch>` is a no-op and HEAD stays
put. The run then printed "Saguaro X -> X (ref)" and rebuilt engines from the unchanged, old source, exiting 0: the
same silent false success as H1, on the primary flow. `--setup --ref` shared the defect.

Fix: after the checkout, when the ref names the branch HEAD is on and origin has that branch, `checkout_ref`
fast-forwards it (`git merge --ff-only refs/remotes/origin/<ref>`, saguaro.py:3465-3473); when that is not possible
(a diverged branch) it refuses with the dashboard Update's wording ("this folder can't move straight to <ref>'s tip
... update it by hand: git pull", as `Updater._update`, serve/update.py:311) instead of leaving HEAD where it was.
Tags and commits are unaffected (a tag is a fixed object; a commit detaches HEAD); a local branch origin does not
know is checked out as before. Both `--update` and `--setup` go through `checkout_ref`, so both are fixed.

Three tests (tools/test_update_cli.py, `CheckoutRef`): a fake repo whose origin branch moved ahead with a local
`main` behind - `checkout_ref("main")` ends HEAD at origin's tip; a diverged local branch is refused ("can't move
straight"); a branch origin does not know stays where it is.

## Medium

### M1 - a config whose `exe` is not a known engine was reported "already up to date" without being checked - FIXED (the review's minimum) (85f36cc8d)

`refresh_engine`'s `own` map knows only the engines this saguaro builds (`EXE` / `DS4_EXE` / `MM3_EXE` / `HY4_EXE` /
`IK2_EXE` / `LING_EXE` / `qfn_exe()` in the backend's folder); `exe not in own` returned in silence, so a
supervisor-named `--config` pointing at an engine built elsewhere (a custom path, or a target this version does not
know) got the "already up to date" line with no comparison. `--update`'s promise over-promised there.

Fix (the review's "at minimum warn"): `refresh_engine` now warns and leaves the engine as it is when the config's exe
is not one of this version's builds (saguaro.py:3299-3303) - "it is left as it is, neither checked nor rebuilt -
--setup --rebuild builds it here". The start path and `--update` share the warning (both call `refresh_engine`). The
review's "ideally `do_update` says so explicitly" is met by the same warn riding into `do_update`'s per-config output.

One test (tools/test_update_cli.py, `UpdateOnAFakeInstall`): a config whose exe lives outside the build folders is
untouched, rc 0, and the warning names it.

### M2 - the previous round's accepted answers stand - NO CODE CHANGE (confirmed)

The review verified the previous round's answers are sound and the code matches what they say (these are the previous
round's labels - M3/M6/L1/L2 below are *not* this round's Low-section L1/L2/L3): M3 `engine_stale_note` compares only
the shared stamp's `src`; M6 the server wiring is pinned by source grep; L1 the About channel line is hidden while the
model is off; L2 the start-up source-hash cost. These are accepted answers with operational consequences for the
manager, not new defects: the two-model supervised start warns about nothing by design (M3), and the start-up
source-hash cost is measured on a real box (L2, listed below). Nothing to change here.

## Low / nits

### L1 - `do_update`'s "rebuilt" detection reports a byte-identical rebuild as "already up to date" - NOT FIXED (cosmetic)

Why not: the review itself calls this cosmetic. The detection compares the whole stamp and the whole exe
(saguaro.py:3577-3578); a rebuild producing byte-identical output is reported "already up to date" although it
compiled. Making it say "rebuilt" would mean comparing the build *invocation* rather than the output bytes, which
risks false "rebuilt" lines (the opposite cosmetic error) for no operator-facing gain - the engine is current either
way. Left as the review classified it.

### L2 - the leftover-`.update-prev` cleanup was not applied to the vision backup - FIXED (0049014ff)

The engine backup unlinks a leftover from an interrupted run before copying (saguaro.py:3527-3529); the vision backup
did not (a bare `copy2`), so a leftover survived when the new run's reader exe was missing (`vbackup` stayed None and
the leftover was never cleaned). The vision backup now unlinks-then-copies exactly as the engine's does
(saguaro.py:3535-3536), matching the stated rule.

### L3 - tools/test_update_cli.py had no trailing newline - FIXED (0049014ff)

The file now ends with a newline.

## Checks that passed (the review's - no action needed)

The review's "Checks that passed" section (feature-OFF behaviour, locks/threads/stdout, the generated
`serve/qfn_engine.py` untouched, paths/secrets, the tests really exercising the change) needed no code change; this
round's diff leaves `serve/qfn_engine.py` and `engines/qfn/serve/server.py` untouched, so no regeneration is needed.

## An environmental note from this pass (pre-existing, not a review finding, not fixed)

`tools/test_maya_metal.py::test_server_environment_for_metal` asserts a metal `child_env` does not carry
`CUDA_VISIBLE_DEVICES`. `child_env` (serve/server.py:3348) inherits `os.environ` and, for `metal`, simply does not
*set* that variable - it never strips an ambient one. This shell exports `CUDA_VISIBLE_DEVICES=''`, so the test failed
here; with the ambient GPU device vars unset it passes (26 OK). It is a pre-existing test fragility (the review's
clean environment had no such var), is untouched by this round's diff (which changes only `saguaro.py` and
`tools/test_update_cli.py`), and is not a review finding - noted for transparency, left unfixed as out of scope.

## Tests run in this pass (CPU only, one module at a time, venv Python, TMPDIR under scratch/)

| Module | Result |
| --- | --- |
| `tools.test_update_cli` | 34 OK (28 at review; +2 H1, +3 H2, +1 M1) |
| `serve.test_update` | 30 OK |
| `serve.test_dashboard` | 102 OK |
| `serve.test_server` | 222 OK |
| `tools.test_config_names` | 22 OK |
| `tools.test_maya_hip` | 64 OK |
| `tools.test_maya_models` | 58 OK |
| `tools.test_maya_parallel` | 11 OK |
| `tools.test_maya_refresh_targets` | 3 OK (exercises the changed `refresh_engine`) |
| `tools.test_maya_metal` | 26 OK (one env-artifact failure in this shell, pre-existing - see the note above; passes with the ambient GPU vars unset) |
| `tools.test_setup_qwen4` | 78 OK (exercises the changed `refresh_engine`) |

The first eight are the review's table, re-run to confirm no regression from this round's `saguaro.py` changes; the
last three directly call the changed `refresh_engine`. No GPU command was run; no path outside the worktree was read
or written; scratch/ holds this pass's test logs and the H1 negative check.

## GPU work left to the manager (none run in this pass)

- A real `./saguaro.sh --update` on a HIP / Metal / Intel box - **where H1 shows**: before the fix every config said
  "already up to date" and nothing was rebuilt; after it, the config's own build folder (`build-hip/` etc.) is checked
  and the stale engine rebuilt there.
- `./saguaro.sh --update --ref <branch>` on a host whose local branch exists and is behind origin - **where H2
  shows**: HEAD must end at origin's tip after the fix (and a diverged branch must be refused, not silently left).
- The report's own list stands: the real nvcc/hipcc rebuild and stamp swap, a real `--update` with a picture reader
  whose compile fails (exit 1, engine and reader from before in place), the supervised stale-engine start under
  llama-swap (journal line, About warning, health check not timed out - including the source-hash cost, M2/L2), the
  two-model supervised start (M3: the note stays silent by design), the browser About (channel line; L1: hidden while
  the model is off), `tools/run_qfn_serve_tests.py` / the QFN engine card tests.

## Merge notes (the review's, unchanged by this pass)

- The task files (`REPORT-u1-supervised-update.md`, `FIX-REPORT.md`) are tracked on this branch and must be dropped
  at the merge (the report's open question 4; `tools/test_repo_tidy.py`).
- The report's open question 3 (an install on the repo's default branch is `beta main` and its dashboard Update
  fast-forwards to the branch tip instead of offering the latest tag) still needs the owner's word - a behaviour
  change for anyone tracking `main` today, not a code defect. (H2's fix makes that fast-forward real for the CLI
  path too; the dashboard's own beta path already did it.)