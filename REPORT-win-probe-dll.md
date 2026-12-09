# REPORT-win-probe-dll: the Windows setup's engine probe runs with the build's lib_dirs on PATH and decodes the NTSTATUS exits - the tester's 0xC0000135 no longer stops the setup with "tell us the file's dims"

Task: PLAN-win-probe-dll.md (tester report 12-09). On the tester's Win11 PC (RTX 3070 8 GB, CUDA 12.8.1
installed in the same Windows session; the console from Explorer had no `CUDA\v12.8\bin` on PATH),
`saguaro-qfn.exe` imports `cudart64_12.dll` + `cublas64_12.dll` at load, so setup's `--print-path` probe exited
3221225781 (0xC0000135, STATUS_DLL_NOT_FOUND) before it printed anything, and the setup's stop said "printed no
JSON line ... tell us the file's dims (--print-path prints them)" - the wrong direction: the generated config's
`lib_dirs` already listed the toolkit's folder, and the probe ignored it. No GPU of any kind was run; nothing
outside the worktree was read, listed or written.

Base: the worktree opened at ec20e9978 (dev, "Merge Saguaro 1.3.4 back into dev"); this branch is ec20e9978 plus
the four commits below.

## What changed

The plan, in saguaro.py, one helper - not a copy:

- **`engine_env(lib_dirs)`** (saguaro.py, after `cuda_lib_dirs`) - the server's start rule in one helper:
  `os.environ` with the library folders first on the search path - Windows' `PATH`, Linux's `LD_LIBRARY_PATH`;
  folders that are not there are left out, as `child_env` leaves them out. This is the rule
  `serve/qfn_engine.py`'s `child_env` applies to the config's `lib_dirs` when the server starts the engine, for
  the starts that happen before a config exists. "The config's lib_dirs (and nvcc's bin dir / the HIP SDK's bin
  when known)" is what the build stamp already records: on CUDA `compile_engine` writes
  `lib_dirs = cuda_lib_dirs(nvcc)` (Windows: nvcc's `bin`, and `bin\x64` in CUDA 13); on HIP
  `compile_engine_hip` writes the HIP SDK's `bin` (Windows). Both call sites pass the stamp's
  (`meta.get("lib_dirs")` from `build_step`).

- **`win_exit_note(rc, lib_dirs)` + `WIN_NTSTATUS_NOTES`** (saguaro.py, beside the helper) - decodes the
  Windows NTSTATUS exits an engine dies with before it prints: **0xC0000135** -> "a DLL the engine needs was not
  found (searched: <lib_dirs>); open a new console after installing CUDA - its bin folder goes on PATH only at
  install - or copy the DLLs next to the engine"; **0xC0000139** -> entry point not found in a DLL the engine
  needs (built against a different CUDA than installed); **0xC0000005** -> access violation; **0xC0000409** ->
  the runtime aborted it (stack buffer overrun / fast-fail). None off Windows, for a code with no note, or
  without a status - the caller keeps its own words. (The serve side already decodes the same codes for its own
  starts - `serve/qfn_engine.py`'s `_WIN_CRASH` / `engine_exit_words`; untouched.)

- **The probe** - `qwen4_engine_path` (saguaro.py) takes `lib_dirs` and runs the engine under
  `engine_env(lib_dirs)`; when the engine died with a decoded Windows exit, its stop carries the note instead of
  the "tell us the file's dims" hint (the tester's wrong direction). Both call sites pass the build stamp's
  `lib_dirs`: the compiled path (`set_up_qwen4`, NVIDIA/AMD) and the Mac's
  (`set_up_qwen4_compiled_metal` - Metal has no DLL problem; there the helper adds nothing).

- **`tools/qwen4_fit.py`'s `print_path(exe, gguf, env=None)`** - hands the env to the engine and, when it
  printed no JSON line, carries the exit code in the result's `"exit"` key (for the caller's decoder). Without
  an env none is passed - the plain environment, as before.

- **The report's `--version`** - `engine_version(exe, lib_dirs=None)` runs the engine under `engine_env`;
  `engine_build_said` passes the config's `lib_dirs`. (On Windows this used to read the engine as "cannot be
  run" wherever the console's PATH lacked the toolkit's bin - the same DLL death, silently.)

**Every other place that spawns an engine exe was checked** (the plan: "the probe + every other place
setup/update/serve spawns an engine exe on Windows"): the serve start (`serve/server.py` ->
`QE.child_env(cfg)` / its own `child_env(cfg)`, which prepend the config's `lib_dirs` to PATH on Windows -
already right, untouched), `--bench` (`bench_start_command` -> `child_env`), and the calibration tools
(`tools/qfn_calibrate.py`, `tools/calibrate*.py` -> `child_env`). The only spawns without an env were the two
above. Everything else setup/update/serve subprocesses is a system tool (nvcc, cmake, g++/cl, curl, git,
nvidia-smi/rocm-smi/amd-smi/hipInfo - the last already builds its own PATH from the HIP bin dirs,
`serve/telemetry.py`'s `_hip_buses`) or the server itself (python). `refresh_engine` (the update's rebuild)
compiles, it does not start the engine.

**Linux - said, per the plan:** the same helper serves both platforms, so the probe and `--version` now run with
the stamp's/config's `lib_dirs` on `LD_LIBRARY_PATH`, exactly as the server's start does (before, they ran on the
plain environment). Nothing else on Linux changes: with no `lib_dirs` recorded the env is the plain environment,
folder for folder.

## Files

- `saguaro.py` - `engine_env`, `WIN_NTSTATUS_NOTES`, `win_exit_note` (new, after `cuda_lib_dirs`);
  `qwen4_engine_path` (+`lib_dirs`, the env, the note); its two call sites (the compiled path and the Mac's);
  `engine_version` (+`lib_dirs`, the env); `engine_build_said` (passes the config's `lib_dirs`).
- `tools/qwen4_fit.py` - `print_path(exe, gguf, env=None)`, the `"exit"` key.
- `tools/test_setup_engine_env.py` - new, 16 tests.
- `CHANGELOG.md` - one line under Saguaro 1.3.5 (unreleased).

## Tests run and their results (CPU-only; no GPU, no engine, no nvidia-smi)

- **`python -m unittest tools.test_setup_engine_env -v` - Ran 16, OK.** The plan's named tests: the env helper
  (Windows' PATH order - the lib_dirs first, in order, a folder that is not there left out, the console's PATH
  kept after; Linux's `LD_LIBRARY_PATH` with the PATH untouched; nothing to add; a console with no old variable;
  parity with the server's start - for the same lib_dirs and environment `engine_env`'s library variable holds
  what `serve/qfn_engine.py`'s `child_env`'s holds) and the exit-code decoder (the four codes; the 0xC0000135
  note with and without lib_dirs; None for a code with no note - the engine's own exit 1, 0xC00000FD -, for no
  status, and off Windows). Plus the wiring: the probe's stop on the tester's exit (3221225781) says the DLL
  note in place of the dims hint and runs the engine under `engine_env`; the dims hint stands for a refusal or
  an uncovered code; `print_path` hands the env to the engine and carries the exit code, and without one passes
  none; `engine_version` runs under `engine_env`; `engine_build_said` passes the config's `lib_dirs`.
- **`python -m unittest tools.test_setup_qwen4` - Ran 106, OK.** The regression check: the module that pins the
  probe's and `print_path`'s shape (`test_print_path`, `test_compiled_engine_path`,
  `test_engine_path_from_the_file`) is green unchanged.
- `py_compile` clean on both changed modules; the scratch smoke (`scratch/smoke_step1.py`, gitignored) exercised
  the helper, the decoder and the probe's stop end to end with `print_path` mocked - "smoke ok".

Note on the parity test: `child_env`'s Windows branch cannot run on this Linux machine - Python 3.13's
`pathlib` dispatches its `Path` class by `os.name` at runtime, so patching `os.name` breaks `Path.is_dir` (found
while writing the test; the os.name patch was dropped for it) - so its rule is pinned through its Linux output,
the same join expression, and the test picks its variable by `os.name`, as `child_env` does, so it passes on the
Windows runner too (`.github/workflows/windows.yml` discovers `tools/test_*.py`).

## GPU / Windows hardware tests for the manager (none run here - no GPU was touched)

1. **The tester's scenario, on a real Win11 PC**: CUDA installed in the same session, the console's PATH without
   `CUDA\v12.8\bin` -> `saguaro.py --setup` (Qwen4-35B-A3B / Qwen3.8-Flash-Next): the probe passes (the stamp's
   `lib_dirs` - nvcc's `bin` - first on PATH); if the engine still cannot find a DLL, the stop names the folders
   searched and says to open a new console after installing CUDA.
2. **Windows `--report`** on a PC whose console PATH lacks the toolkit's bin: the "Engine build" section names
   the engine's version (`engine_version --version` under `engine_env`) instead of dropping it.
3. **Windows AMD (HIP SDK)**: the same probe path with the stamp's `lib_dirs` = the HIP SDK's `bin`.
4. **A full Windows start after setup** (engine on the GPU): the start path is unchanged code
   (`child_env`), but the manager's first Windows runs should confirm the probe -> config -> start chain end to
   end on real hardware.
5. **CI**: windows.yml's `unittest discover -s tools -p "test_*.py"` on a Windows runner (the new module is
   written platform-agnostic; the Linux run is green here).

## Open questions

1. **`tools/qwen4_dayone.py`** (the day-one converter's step 5) also calls `print_path` - outside the plan's
   scope (not setup/update/serve), left as it was: on a Windows dev machine without CUDA on PATH it would meet
   the same 0xC0000135. `print_path`'s new `env` parameter is there if the manager wants it wired there too.
2. **The 0xC0000135 note names the raw `lib_dirs`** (what the stamp/config records) even when a recorded folder
   no longer exists - `engine_env` leaves such a folder out of PATH, but the note still says it was searched. On
   a real PC the folders exist (that is the point); making the note match the filtered list is a one-line change
   if the manager prefers.
3. **The serve side's decoder does not name the folders searched** for 0xC0000135, and
   `serve/qfn_engine.py`'s `start_exit_note` references `serve.loader_diag.missing_note`, which does not exist
   in this tree (pre-existing; wrapped in try/except, it degrades silently). Out of this plan's scope - noted
   for completeness.
4. **The instructions' engine-extraction path does not exist in this worktree** - there is no
   `engines/qfn/serve/server.py` and no `tools/saguaro/extract_qfn_engine.py` (tools/saguaro/ holds the rename
   tools); `serve/qfn_engine.py`'s own header says "This file is the source: edit it directly". No change was
   needed there: the fix is entirely in saguaro.py + tools/qwen4_fit.py, and `serve/qfn_engine.py` was not
   edited.
5. **No discovery fallback for a stamp-less hand-built engine**: "nvcc's bin dir / the HIP SDK's bin when known"
   is satisfied through the stamp's `lib_dirs` (recorded at compile time); with no stamp the probe runs on the
   console's PATH as before. In practice `build_step` compiles a stamp-less engine before the probe runs (its
   "already compiled" branches need the stamp's `src`), so the stamp - and its `lib_dirs` - is there at probe
   time; the Mac's stamp carries no `lib_dirs` and needs none.

## Commits

- `dc8d589c5` win-probe-dll step 1: the fix - `engine_env`, `win_exit_note`, the probe's wiring (both call
  sites), `print_path`'s env + exit, `engine_version`'s env; CHANGELOG-free, tests-free.
- `8839a9a4b` win-probe-dll step 2: `tools/test_setup_engine_env.py`, 16 tests, green.
- `51019c2f1` win-probe-dll step 3: the CHANGELOG's one line under 1.3.5 (unreleased).
- this report (step 4).

Constraints kept: no GPU (no CUDA/HIP test binaries, no engine, no nvidia-smi load); relative paths only,
nothing outside the worktree read, listed or written (temp files under scratch/, gitignored); only the plan's
named test modules run, one at a time (tools.test_setup_engine_env; tools.test_setup_qwen4 as the regression
check of the changed functions); serve/qfn_engine.py untouched; every commit names the files it changed
(`git add` the files, never -A); no Co-Authored-By / Claude-Session / Assisted-by lines; PLAN-win-probe-dll.md
left uncommitted (its exclude entry and the history's reports show the house way), this report force-added past
the shared exclude that names it.