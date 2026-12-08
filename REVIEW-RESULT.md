# REVIEW-RESULT - kvp-ds4 (Ken 12-07 RULE context-wins-over-caches, ported to src/ds4)

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff ec20e9978deed217b5602e1de33542f3ea129880..HEAD` (3 commits: 24cdfa359 the port, 436ef092c the card
script, c6695fa19 the report) against PLAN-kvp-ds4.md and REPORT-kvp-ds4.md. Read-only review; no code edited. The
port is correct and the switch-off path is byte-identical; nothing found that must be fixed before merge. The gaps
below are verification (no test was run) and nits, listed for the manager.

Files in the diff: `src/ds4/ds4_main.cpp`, `src/ds4/ds4_model.cu`, `src/ds4/ds4_model.hpp`, `src/ds4/ds4_store.hpp`,
`scratch/kvp-ds4/run.sh`, `REPORT-kvp-ds4.md`.

---

## What I verified (no action needed)

- **Switch-off is byte-identical.** With `SAGUARO_DS4_KV_PRIORITY=0` the hook is not installed
  (`src/ds4/ds4_main.cpp:1393`), and the take's relief is gated by `kv_priority_env()`
  (`src/ds4/ds4_model.cu:11362`), so the failure path collapses to the original `if (!halloc(...)) { print; break; }`
  - same stderr line (`ds4_model.cu:11371`), same `e1`, same control flow. `KvReliefScope`'s destructor
  `set_kv_relief(nullptr)` (`ds4_main.cpp:1418`) is a no-op on the already-empty hook, and the new
  `ExpertStore::chunk_bytes()`/`relieve()` (`ds4_store.hpp:178,514`) and `Model::set_kv_relief`
  (`ds4_model.hpp:464`) are never called. The only deltas are an unused `std::function` member
  (`ds4_model.cu:11304`) and that no-op assignment - no observable change.
- **No nested acquire of the non-reentrant lock.** `ExpertStore::relieve()` takes `mu_` then calls the private
  `shrink()` (`ds4_store.hpp:514-518` -> `:703`); `shrink` calls only `settle()`/`drop()`/`os::anon_free()`, none of
  which re-acquire `mu_` or any other lock (`settle`/`drop` are lock-free, `ds4_store.hpp:568-589`). This is exactly
  `watch()`'s pattern (holds `mu_`, calls `shrink`, `ds4_store.hpp:477-495`). The hook's slot operations touch the
  lock-free `SlotTable` ("no locks ... serve thread alone", `ds4_slots.hpp:68-70`).
- **Threads.** Every `el_take` caller is on the serve thread: `el_take_for` from the two `el_room`s
  (`ds4_main.cpp:2361`, `:2812`) and the debug `el_force_take` (`ds4_main.cpp:3196`, `SAGUARO_DS4_DBG_TAKE_AT`). So
  the hook - which does synchronous folder I/O and mutates the table - never races the store's `watch()`/reader
  threads; those only contend on `mu_` (brief blocking, no deadlock). `el_take` also gates on `rd_live`/`el_quiet`
  (`ds4_model.cu:11340-11341`), so the relief's `os::drop_cached` (`:11330`) runs with the cards quiet.
- **Hook lifetime is safe.** The hook captures serve()'s locals `[&]` (`ds4_main.cpp:1394`) and is removed by
  `KvReliefScope` (`ds4_main.cpp:1416-1419`), declared after the captured locals, so its destructor runs first on
  return and on unwind - no dangling reference, even if serve() throws.
- **stdout line interleaving.** The hook's two `note(...)` lines (`ds4_main.cpp:1404`, `:1408`) and `el_kv_relief`'s
  stderr lines (`ds4_model.cu:11324`, `:11332`) are all emitted on the serve thread, sequentially; glibc stdio keeps
  each fprintf atomic per stream, so no mid-line interleave.
- **Generated file untouched.** The diff touches no `serve/` or `engines/qfn/` path; `serve/qfn_engine.py` is
  unchanged and no generator run is needed (the ds4 engine builds directly from `src/ds4`).
- **No secrets, no out-of-repo writes.** No credential-like strings in the diff. `scratch/kvp-ds4/run.sh` writes only
  under `scratch/kvp-ds4/` (`out/`, `drive.py`, slots); its only outside-repo references are a comment
  (`/tmp/gpu-status`, `run.sh:33`) and a guarded read-only `/sys/fs/cgroup` stat (`run.sh:199`).
- **Build compiles clean.** Incremental `make -C scratch/build-kvp maya-ds4` recompiled `ds4_main.cpp` and linked with
  no errors/warnings in the edited range; `ds4_model.cu.o` was current. The logged full build's single error was the
  first attempt calling the store's private `shrink` (`scratch/kvp-ds4/build.log:345`), fixed by the public
  `relieve()` - confirmed present and used (`ds4_model.cu:11321`).
- **Setup-plan claim holds.** `ds4_recommended_context` already plans `n * ds4_kv_gb(c, gpus) <= spare`
  (`saguaro.py:8465-8468`) - the plan's "MUST + K/V at the configured context x conversations, caches get the rest"
  is satisfied with no setup change (REPORT step 3). ERNIE-5.5 shares this engine, so it is covered by the one change.

---

## Findings by severity

### Medium

1. **The change ships with no test execution - only a compile.** The plan names no CPU test module and none was run
   (REPORT "Tests run and results"); verification is the build alone. The feature is ON by default
   (`ds4_model.cu:11033-11036`, on unless `=0`), so the ON path is live without a runtime proof. The CPU modules that
   read the changed code exist and were left to the manager: `tests/ds4_store_test.cpp` (the new `chunk_bytes()` /
   `relieve()`), `tests/ds4_slots_test.cpp` (the hook's table API), `tests/ds4_elastic_test.cpp` (the take
   arithmetic). Not blocking - the off path is byte-identical and the ON path reuses the cap loop's already-tested
   `slot_write_sync`/`slot_drop` (`ds4_main.cpp:1262`, `:1122`) and `shrink` - but the manager should run those plus
   the card script before trusting the ON path under pressure.

### Low / nits

2. **`relieve()` does not suppress regrowth.** `ExpertStore::relieve()` (`ds4_store.hpp:514-518`) shrinks chunks but
   leaves `grow_ok_` untouched (it is set only in `watch()`, `ds4_store.hpp:490-492`), so a later
   `take_slot` -> `grow()` (`ds4_store.hpp:641-659`) can re-allocate the RAM the relief just freed. `grow()` is still
   gated on free RAM (`ds4_store.hpp:645`) and the K/V pin takes the RAM before any regrow, so the worst case is a
   missed relief (falls back to the old stop-and-refuse), not a correctness bug - but a temporary `grow_ok_=false`
   around the relief would make the give-back stick.
3. **New stdout NOTE lines under pressure.** The hook adds two `NOTE sessions:` stdout lines
   (`ds4_main.cpp:1404-1405`, `:1408-1409`) on the slots' existing NOTE channel. A serve-protocol test that pins the
   exact NOTE sequence would need re-pinning; none was run to check (REPORT "CPU tests left to the manager").
4. **Switch logic is duplicated.** The hook install reads `std::getenv("SAGUARO_DS4_KV_PRIORITY")` directly
   (`ds4_main.cpp:1393`) while the model uses `saguaro_env("DS4_KV_PRIORITY")` / `kv_priority_env()`
   (`ds4_model.cu:11033-11036`, `:11362`). Both resolve to `SAGUARO_DS4_KV_PRIORITY` with the same "on unless =0"
   rule (`include/maya/platform/saguaro_env.hpp:10-12`), so they agree today - but the two copies can drift; routing
   the install through `kv_priority_env()` (or one shared helper) would remove the risk.
5. **The plan lists "drafter caches" as evictable; the walk does not evict the drafter.** The report documents that
   ds4's DSpark blocks stay whole at runtime (REPORT open question 3), so `el_kv_relief` takes only parked
   conversations, the RAM store and the page cache (`ds4_model.cu:11314-11336`). A documented deviation, not a hidden
   one - flagged so Ken/manager can confirm runtime drafter give-back is not required.
6. **`REPORT-kvp-ds4.md` and `scratch/kvp-ds4/run.sh` are committed although the plan says "never commit
   REPORT/PLAN files."** The coder force-added both past the shared `info/exclude` / gitignore (commit messages
   24cdfa359..c6695fa19), citing the run brief's "commit after each numbered step" and the sibling-report precedent;
   `PLAN-kvp-ds4.md` itself stays uncommitted (confirmed untracked). The `run.sh` force-add is justified (the
   manager's card runner collects tracked `scratch/*/run.sh`); the REPORT commit rests on the task instruction
   overriding the plan line. Process tension, recorded for the manager.
7. **`KvReliefScope` is constructed even when the switch is off** (`ds4_main.cpp:1416-1419`), so its destructor runs
   `set_kv_relief(nullptr)` unconditionally. Harmless (no-op on the empty hook), but installing the scope only in the
   on-arm would be marginally cleaner.

---

## Tests left to the manager

This worktree has no GPU and ran none; no CUDA/HIP binary, engine or `nvidia-smi` load was touched here.

**GPU (the plan's proof, manager-only - `scratch/kvp-ds4/run.sh` builds/runs `lowmem_holder.cu` and queries
`nvidia-smi`):**
1. Low-memory rig, the plan's shape: 1M context (`--max-context 1048576`) + 2-4 conversations, `RAM_GB`/`HOG_GB` sized
   so the engine's pins fail - on-arm shows the relief's lines and no refusal / no truncation; off-arm shows the old
   "no pinned page for a granule - the take stops".
2. A P40-style rig (24 GB VRAM / 31 GB RAM) at `--parallel 2` with two long agent conversations: admission succeeds,
   the answer whole.
3. The switch-off byte-identity arm (`SAGUARO_DS4_KV_PRIORITY=0` behaves exactly as the base engine).
4. ERNIE-5.5 on the same shared engine: the relief's lines and no refusal under the same pressure.

**CPU (the plan named none; the manager's call):** `tests/ds4_store_test.cpp`, `tests/ds4_slots_test.cpp`,
`tests/ds4_elastic_test.cpp`, and the serve-protocol / setup tests that read `ds4_main.cpp`'s NOTE lines.

---

## Compliance notes

- Named-path commits, no attribution lines (checked the three commit messages - no Co-Authored-By / Claude-Session /
  Assisted-by).
- `serve/qfn_engine.py` untouched; no generated-file regeneration needed.
- No GPU run, no path outside the worktree read/listed/written, no sub-agents, relative paths only; scratch output
  under `./scratch/`.