# REPORT-arch14-handshake

Plan: PLAN-arch14-handshake.md - INVENTORY ONLY of how serve/server.py + serve/*_engine.py find, version-check
and talk to each engine binary (paths, --help parsing, env passing, protocol/pipe formats, version strings,
what breaks when a binary is older/newer than the server), as input for the 1.4 architecture rework.

## What changed

One new file, one commit (465a452fc, named path, no attribution lines):

* `docs/design/arch14/handshake.md` (new, 150 lines) - the inventory: tables of `file:line` / what / which
  engines / suggested 1.4 handling, in seven sections:
  1. Finding the engine binary (paths) - config `exe` field, per-backend build folders, name-suffix driver
     choice (`engine_kind`), the `strata_control/engine_component.py` component-package path (manifest +
     SHA-256 + min_runtime/min_driver) which serve/ does NOT use to find engines, `strata-device` and
     `strata-sycl.sh` probes.
  2. Version strings and checks - BUILD.json beside the exe (fallback), `INFO engine=` (0.1.8+, wins),
     `STRATA_VERSION` compile definition, the unused-but-safe `strata --version` / `--families` / `--help`
     entry points, MAYA-BUILD.json source-hash staleness note (serve/update.py), saguaro_version.py.
  3. Capability detection - READY words (stop/pause/keepread/multi=), INFO keys (batch_slots, slot_admit,
     vision_lend, ...), the exe-byte grep for `--tail-role-token` (qfn_engine.py:3682-3704).
  4. Wire protocols - spawn shape (`<exe> --serve <args>`, text pipes), the line protocol (GEN/GENI, T, PP,
     LP, DONE, STAT, STOP, PAUSE, WRAP, QUIT, END, ...), the QFN batch protocol (BGEN/BGENI, BT/BDONE/BRP/
     BRA/BRE, BQ, BADM, YIELDED, BYIELD, BSTOP, RDONE, RHB, VRAM, VLEND/VRECLAIM divert), the sampling-key
     spellings, and the vision encoders' ENC/READY/QUIT + `--measure` MEM protocol.
  5. Environment passing - child_env (two near-duplicates), CUDA/HIP visible-device vars, config `env`,
     SAGUARO_* mirrors (SAGUARO_REPEATABLE's atoi rule), env-as-restart-state (SAGUARO_RESERVE_RESTARTED).
  6. What breaks with older/newer binaries - every hand-written fallback found (pre-word engines, older PP
     fields, stale BUILD.json, <0.1.39 downgrade, exit-2 refusals, unknown-line tolerance) and the absences
     (no min/max version enforcement on the serve path, argv gating, protocol versioning).
  7. Summary for 1.4 - five points: one pre-spawn handshake (the `--version` call is already pre-GPU),
     generalize the engine_component manifest pattern, version the protocols + one sampling-key schema,
     declare the env channel, retire name/path conventions.

Headline finding recorded in the doc: **there is no server<->binary version handshake today.** The server never
runs the binary's `--version`/`--help`/`--families`; it picks the driver by exe file name, takes the version
from BUILD.json/`INFO engine=`, and adapts to old/new binaries through per-feature fallbacks (READY words, INFO
keys, one byte-grep of the exe).

`ref/` was checked per the plan: glm.py / ling.py / load.py are parity reference forward passes and the GGUF
loader - unrelated to engine discovery/handshake; noted as such in the doc.

## Files

* Added: `docs/design/arch14/handshake.md` (committed).
* Nothing else touched. No code changes, no builds (per the plan's "INVENTORY ONLY ... No code changes, no
  builds, no GPU runs").

## Tests run and their results

None - the plan is inventory-only and forbids builds and GPU runs; no code changed, so there was nothing to
test. All work was reading and one document.

GPU tests left for the manager: none. The task ran no binaries at all (not even `--help`), so there is nothing
GPU-side to verify on a manager machine.

## Open questions

1. The task brief mentions `tools/saguaro/extract_qfn_engine.py` and `engines/qfn/serve/server.py` as the
   edit-then-extract path for `serve/qfn_engine.py`; neither exists in this worktree (saguaro/dev @ ec20e9978),
   and `serve/qfn_engine.py:3` says "This file is the source: edit it directly." Irrelevant here (no code
   changed), but the 1.4 rework should settle which of the two stories is current.
2. `engine_component.py`'s component-package path (manifest, hashes, min_runtime) is fully built but unused by
   serve/ for finding engines - worth confirming with Ken whether 1.4 should make that the universal engine
   discovery path (the doc suggests it) or whether the build-folder configs stay.
3. `strata --families` (generate.cpp:3097) has no caller yet although its comment says "setup asks before it
   installs one" - the model<->binary compatibility check it anticipates is one of the handshake's jobs; needs
   a decision on whether setup or the server asks.
4. MAYA-BUILD.json carries machine-specific fields (nvcc path, GPU ids, lib_dirs) that the 1.4 rule
   ("nothing machine-specific at build time") would remove; where those facts move to (runtime platform layer?)
   is a rework decision, flagged in the doc.