# REPORT - update-stale-shadow

Base: `saguaro/q1-int-14u` @ 712723e10 (v1.4.0-beta.16). Branch: `saguaro/q1-update-stale-shadow`.
Plan: PLAN-update-stale-shadow.md (12-22 mangonel production 1.3.13 -> 1.4.0-rc1: `--update --ref v1.4.0-rc1`
died in the QFN build - 83 errors in pinned.cu, "PadMap is undefined" - because an UNTRACKED `include/strata/`
(a hand-made install's copy, Nov 18) shadowed the tracked `engines/qfn/include/strata/core/pinned.hpp` through
the engine build's `engines/qfn/../../include` include path).

## What changed

### 1. The update's git half moves the leftovers aside (saguaro.py, .gitignore)

- **`saguaro.py:4387` `stale_shadows(dry=False)`** (new, with helpers `_build_path_roots`, `_include_roots`,
  `_root_under`, `_aside_unit` at 4343-4384): after the checkout it lists the tree's untracked files
  (`git ls-files --others --exclude-standard -z`, so .gitignore'd files are never touched) and moves aside
  every one that
  - sits on a build include / source path - `include/*`, `src/*`, `engines/*/include/*`, `engines/*/src/*`
    (the plan's globs; `engines/*` is discovered from the tree), or
  - would shadow a tracked path: it sits under one of the roots a build includes (the globs above plus the
    runtime's include roots the QFN build puts on its path - `runtime/mem/include`, `runtime/mem`,
    `runtime/platform/include`, `runtime/sample/include`) at a path a tracked file holds under a DIFFERENT
    such root (the 12-22 shape seen from the other side: a leftover under a runtime root resolving ahead of
    the engine's own header).
  Each move goes to `<install>/.update-aside-<date>/` at the file's own relative path - **kept, never
  deleted** (a same-day collision keeps both, `.1` suffix). A whole untracked leftover folder moves as ONE
  unit (no empty folders left in the include path); a stray file inside a folder that holds tracked files
  moves alone (the folder stays). One line per moved item naming what moved and why; `dry=True` prints the
  same list ("would move ...") and moves nothing. A `git ls-files` failure or a refused move fails the run
  loudly (an update must not build against a leftover it could not move). Returns the paths moved.
- **`saguaro.py:4502`**: `checkout_ref` (the --update checkout, and --setup --ref) runs `stale_shadows(dry)`
  after the checkout and the ff-only branch move - before any engine build reads the tree. `checkout_ref`
  gained the `dry` parameter.
- **`saguaro.py:5106`** (`do_update`): `checkout_ref(a.ref, dry=bool(getattr(a, "check", False)))` -
  `--update --check` lists, `--update` moves. (The `getattr`: the test drives of do_update build their args
  without the flag. The rest of `--update --check` goes on exactly as it always has - see open question 3.)
- **`saguaro.py:16704`** (main's --setup --ref path): `checkout_ref(a.ref, dry=a.check)` - same rule.
- **`.gitignore:17`**: `.update-aside-*/` - the kept folders stay out of `git status`, so they never read as
  a dirty folder to the next update's `--untracked-files=no` check.

The checkout itself is NOT a dry run's: `--setup --check --ref` has always checked the ref out, and
`--update --check` has always run the update's build half - only the new aside scan distinguishes.

### 2. The QFN build: the engine's own include dir ahead of the top's (engines/qfn/CMakeLists.txt)

- **`engines/qfn/CMakeLists.txt:64`** (new line, ahead of the existing `../../include` line at 65):
  `include_directories(${CMAKE_CURRENT_SOURCE_DIR}/include)`.
  CMake puts directory-scope `include_directories()` on a target's compile line BEFORE the target's own
  `target_include_directories()` entries (which append) - verified on a minimal CMake project, and on a real
  standalone CPU-only configure of engines/qfn: before this change the engine's own include arrived only via
  the targets (`strata_core` and friends, lines 827/569/816 and the propagated `strata_hip_runtime`), i.e.
  AFTER `../../include`; a leftover under the top's `include/` won. After it, every target in the engine tree
  (library, tests, benches, GPU targets) lists `engines/qfn/include` before `engines/qfn/../../include`, so a
  shadow cannot win. No header path exists in both trees today (`engines/qfn/include` holds `strata/`, the top's
  `include/` holds `maya/` + `saguaro/`), so nothing else moves. The Metal build's `strata_metal_host` already
  carries the engine's own include ahead of the top's (metal/CMakeLists.txt:198); the Metal `strata` target is
  an open question below.

### 3. Tests (tools/test_update_cli.py - the plan's "unit tests with a temp git repo")

- **`UpdateAsidesStaleShadows`** (tools/test_update_cli.py:1263, 7 tests, temp git repos in the file's own
  fake-install style): the 12-22 shape moves whole and kept under `.update-aside-<date>/` with one line per
  item naming it, tracked tree untouched; a stray file inside a tracked folder moves alone; a leftover under a
  runtime include root moves when it shadows a tracked path; untracked files off every build path stay; a
  `--check` run lists and moves nothing (no aside folder made); a second scan finds nothing (do_update's
  re-exec runs the checkout half twice - the second is a no-op); the real `.gitignore` keeps the aside folders
  out of status.
- **`QfnIncludeOrder`** (tools/test_update_cli.py:1396, 1 test): pins the engine's own include ahead of the
  top's in engines/qfn/CMakeLists.txt (the semantics were verified by configure, the test pins the file).

## Files changed

| file | what |
|---|---|
| `saguaro.py` | `stale_shadows()` + helpers; `checkout_ref(ref, dry)` runs it after the checkout; `do_update` and main's --setup --ref pass the run's check flag; docstrings/comments |
| `.gitignore` | `.update-aside-*/` |
| `engines/qfn/CMakeLists.txt` | the engine's own include dir joins the include path ahead of `../../include` |
| `tools/test_update_cli.py` | `UpdateAsidesStaleShadows` (7 tests), `QfnIncludeOrder` (1 test), `import time` |

Commits (one per step): 817dfbaa9 (update tools), 93f67fc7d (QFN CMake order), bf182e64f (tests), then this
report's commit.

## Tests run and their results

All CPU-only; no GPU touched (no CUDA/HIP test binary, no engine, no nvidia-smi).

1. `python3 -m py_compile saguaro.py` - OK.
2. Smoke of `stale_shadows` on a throwaway git repo under scratch/ (folder-whole move, lone-file move, shadow
   move, off-path files stay, dry list, same-day collision) - all assertions passed (script removed after;
   the committed tests supersede it).
3. Standalone CPU-only configure of engines/qfn (`cmake -S engines/qfn -B scratch/qfn-cfg -G "Unix Makefiles"
   -DSAGUARO_BUILD_TESTS=OFF`, CUDA/HIP off): configured clean; `strata_platform`'s compile line lists
   `-I.../engines/qfn/include` BEFORE `-I.../engines/qfn/../../include` (the fix, on the real file).
4. **`/opt/llm/saguaro/.venv/bin/python -m unittest tools.test_update_cli`** (the plan's test module, run
   once): **Ran 70 tests - OK** (62 existing + 8 new; the 62 include the existing `CheckoutRef` suite - no
   regression). Note: the system `python3` lacks `jinja2`, which errors ONE pre-existing unrelated test
   (`ServerStaleWarning.test_the_started_server_prints_it_under_a_supervisor_and_says_it_in_health`, a
   `serve.server` import) - the venv python (the repo's own, per saguaro.sh) has it and all 70 pass.
5. **HIP syntax check** (the manager's command, never deferred):
   `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax
   --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -
   **"HIP compiles clean for gfx1201"**: app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/
   14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2. This also configured the full MAYA_ENABLE_HIP +
   SAGUARO_QFN build with the changed CMakeLists.txt - the include-order edit configures clean in the real
   HIP configure.

## GPU tests left to the manager (none run here)

- **A full QFN engine build on a GPU host** (HIP gfx1201, and CUDA where the install runs it): the
  include-order change touches every engine target's compile line. The syntax check proves the sources still
  COMPILE (host + device passes); linking and running are the card host's.
- **The engine's GPU test binaries** (the tests/ suite on a card, e.g. the conversation / expert / lane tests
  the CI runs there): runtime confirmation that the engine behaves identically - the change reorders include
  paths only, no header content changed, so this is expected to be a no-op, but it is the manager's call.
- **An end-to-end `--update` on a real 1.3.x install that carries leftovers** (and `--update --check` on it
  for the dry list): production confirmation of the aside logic - CPU, but it needs an install with the real
  1.3.x tree (the temp-repo tests cover the logic; the production folder covers the reality).

## Open questions

1. **The Metal build keeps the old order.** `engines/qfn/metal/CMakeLists.txt:245` adds
   `${SAGUARO_ROOT}/../../include` to the `strata` target at target level, which lands BEFORE the engine's own
   include propagated from `strata_metal_host` (line 198, itself correctly ordered) - the same shadow class
   remains in the Metal build. Not fixed here: macOS-only, unverifiable on this box, and the update's aside
   fix removes the leftovers on every platform. One line (`target_include_directories(strata BEFORE PRIVATE
   ${SAGUARO_ROOT}/include)`, or a directory-scope entry) if the manager wants it.
2. **A leftover that collides with the new ref's tracked files still stops the checkout.** If the ref being
   checked out TRACKS a file at a path where an untracked leftover sits, `git checkout <ref>` itself refuses
   ("untracked working tree file would be overwritten") - before the after-checkout scan runs. The plan scopes
   the fix to after the checkout (the 12-22 ref tracked nothing at the leftover's path, so its checkout
   succeeded and the shadow broke the build). The failed-checkout message does not name leftovers; adding a
   pre-checkout scan (or a hint in that message) would be a follow-up.
3. **`--update --check` still runs the full update.** That is the behaviour that predates this plan (only
   `--setup --check --ref` and `--update`'s aside scan distinguish check runs; `do_update` has never looked at
   `--check`). This plan's "dry list under --update --check" is implemented as the aside scan's dry list; a
   true `--update --check` dry run (no checkout move, no rebuild) is a separate feature the manager has not
   asked for.
4. **Untracked leftovers under `engines/qfn/` outside `include/` and `src/`** (the plan mentions "many
   untracked files under engines/qfn/ from the old subtree" - cmake/, tools/, metal/, bench/, tests/,
   third_party/, strata_control/) are NOT moved: none of them is on the CUDA / HIP build's include path (the
   configure reads its cmake files from the tracked tree). The Metal build's own `engines/qfn/metal/src` is an
   exception (it is on that build's include path), but Metal is macOS-only and open question 1 covers its
   order. If a leftover ever breaks a build through one of these dirs, that is a different class than the
   include-path shadow this plan fixes.
5. **The shadow clause's root set.** The move set is the plan's four globs; the shadow clause additionally
   covers the runtime's four include roots (the QFN build's own include path) for leftovers that would shadow
   a tracked header from there - such a file moves only when it actually shadows (its root-relative path
   equals a tracked file's under another root). If the manager wants the runtime roots as plain move targets
   (like the four globs), that is a one-line change (`RUNTIME_INCLUDE_ROOTS` into `BUILD_PATH_ROOTS`).