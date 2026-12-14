# REVIEW-RESULT - mac-arena-pressure (the 1.3.8 Metal conversation-cache vs expert-arena over-commit fix)

**Verdict: MERGE.**

Scope: `git diff cde67168cba1de508992100b75664a22f5af2f84..HEAD` - 2 commits (`ccb5eed575` the fix, `994f44c6c5` the
REPORT), 2 files, +102/-1: `engines/qfn/src/program/generate.cpp` (+15/-1) and `REPORT-mac-arena-pressure.md` (new).
The base `cde67168` is the previous run's (slot-picture-saves) REVIEW-RESULT commit; the range is non-empty. Reviewed
read-only against PLAN-mac-arena-pressure.md and REPORT-mac-arena-pressure.md. **No correctness bug.** The fix does
what the plan asks in its one code part: on Metal, the conversation cache's auto budget now counts the expert
arena's planned size out of the free RAM before sizing (generate.cpp:12690-12699), via the existing
`ple_auto_window_bytes()` hook - the same figure `--ple-io auto` already counts (generate.cpp:7746) - so the cache
and the arena no longer size independently off the same free RAM. The plan's give-way half is verified already wired
(section 3): no second code change was owed, and the report's claim checks out line by line. Behaviour off Metal is
unchanged (section 2). No findings at nit level or above; four INFO observations (section 6). The plan's Mac
measurements (4-conversation load decode tok/s + arena GB before/after, single-chat unchanged) could not run here -
this host has no Mac and no GPU - and are left to the manager (section 7); the report says exactly that and lists
them. No test modules were run: the plan names none, and the change is Metal-guarded driver code with no off-Metal
harness (the arithmetic it feeds is covered by existing tests, INFO-3).

## 1. The fix, verified hunk by hunk (generate.cpp unless noted)

- **The sizing block (12688-12715)** - reached only when `--conversation-cache-mib`/`SAGUARO_PARK_MIB` were not
  given (`o.conversation_cache_mib < 0`, the default -1 at :1007), `o.serve`, `o.prompt_cache > 0` and
  `o.conversation_cache_slots > 0` (default 4, :1018): the rc9 default-serve scenario the plan describes. Explicit
  values skip the block entirely, so an operator's `--conversation-cache-mib N` is untouched by the fix.
- **The subtraction (12690-12697)** - `avail = available_host_bytes()` (:12690, unguarded but see section 2), then
  under `#if defined(SAGUARO_GPU_METAL)`: `arena_planned = strata::metal_engine::ple_auto_window_bytes()` (:12695),
  subtracted from `*avail` only when `arena_planned > 0 && avail && *avail > arena_planned` (:12696); the sized cache
  then takes 40% of the remainder above the 2560 MiB floor, capped at 8 GiB
  (`auto_conversation_cache_mib`, conversation_memory.hpp:70-78 - unchanged). The declared-then-subtracted form keeps
  the non-Metal call semantically identical to the old inline `auto_conversation_cache_mib(available_host_bytes(), ...)`.
- **The hook returns the right figure** - `ple_auto_window_bytes` (window.cpp:3523-3545): 0 when the shard is unset or
  unopenable (:3526 - the fix then subtracts nothing, exactly the report's note); a resident pack's mapped bytes
  (:3528-3533); a streamed pack's `arena_budget(am)` with `am.available = mac_avail_now()` (:3541-3545) - the arena's
  own planning rule (arena_budget.h:112-118: min of the GPU, RAM and footprint terms, 1 GB floor), the same function
  the fill-time path uses. The declaration at generate.cpp:195 is under the same `SAGUARO_GPU_METAL` guard as the call
  (pre-existing, unchanged by this diff).
- **Ordering is right** - `set_model_shard(o.native_preset)` runs at the top of main (generate.cpp:4518, "BEFORE ANYTHING
  ELSE"), long before the sizing block (12688) in the same `main`, so `g_shard1` is set when the hook reads it; the
  hook opens the shard itself (window.cpp:3526) and mutates nothing global (`add_merged_views` works on the local
  `gguf::File`), so the extra call at serve start is one file open, no side effects, no new state.
- **The report line (12707-12712)** - a stderr line stating the arena's planned GB counted out, in the engine's own
  1e9-byte GB convention (`%.1f`, `(double) arena_planned / 1e9`), adjacent to the pre-existing sizing/off lines
  (12700-12706). The report quotes it correctly.
- **Scope of the change** - the diff is exactly the two hunks above plus the REPORT; `auto_conversation_cache_mib`,
  `arena_budget`, `ple_auto_window_bytes`, the park machinery and `serve/qfn_engine.py` are all untouched (diff stat:
  2 files). Per-part commits: `ccb5eed575` touches only generate.cpp, `994f44c6c5` only the REPORT (named paths, no
  `git add -A` residue), no attribution trailers in either message.

## 2. Behaviour with the feature OFF is unchanged

- Both new hunks are inside `#if defined(SAGUARO_GPU_METAL)` (12691-12697, 12707-12712); the macro is defined only by
  the Metal build (engines/qfn/metal/CMakeLists.txt:62, `strata_gpu_metal PUBLIC SAGUARO_GPU_METAL=1`, which
  generate.cpp's target links at :131-133). On CUDA/HIP/SYCL/CPU builds the preprocessor removes every new line: the
  only unguarded edit is the local-variable form at 12690/12698-12699, which passes the very same
  `std::optional<uint64_t>` value the old inline call passed (the callee takes it by value) - semantically identical.
- Verified by compile, not just by eye: `g++ -fsyntax-only -std=c++20` over generate.cpp passes rc 0 with the new
  headers/defines both WITHOUT `SAGUARO_GPU_METAL` (the off path) and WITH `-DSAGUARO_GPU_METAL=1 -DSAGUARO_NATIVE_EXPERTS=1`
  plus `metal_compat` first on the include path (the guarded path; the shim `metal/include/metal_compat/cuda_runtime.h`
  makes the CUDA names compile on Linux). This is a syntax check on x86-64 Linux, not a Metal build - the real Metal
  build is macOS-only (engines/qfn/metal/CMakeLists.txt:18-20) and stays with the manager (section 7).
- Within a Metal build, every no-op branch of the fix reduces to the old behaviour: shard unknown/unopenable or
  `mac_avail_now()` failure -> `arena_planned == 0` -> no subtraction (window.cpp:3526, :3545); the subtraction only
  ever shrinks `*avail`, so the cache budget is monotonically <= the pre-fix size - the fix cannot introduce a new
  over-commit, only remove one.

## 3. The give-way half (plan: "give way when macOS pressure rises") - verified already wired, as the report claims

- `park_tick` samples `sample_host_memory()` (generate.cpp:23223) and `host_swap_used_bytes()` (:23251); both have
  `__APPLE__` paths - `sample_host_memory` via `mac_host_memory` (conversation_memory.cpp:362-369;
  mac_memory.hpp:20-45: `kern.memorystatus_level`, page-count fallback) and `host_swap_used_bytes` gated on the
  kernel's pressure level (conversation_memory.cpp:286-295).
- `pk::pressure_need` (park_policy.hpp:163-171) reads `available`, `severe(available)` (:130) and `swap_high(swap_used)`
  (:140-144) - no PSI term - so it fires on macOS; the PSI-only `stalls` path beside it stays inert there.
- The `rp_stage` ladder monitor (generate.cpp:15806-15830) samples `detail::host_available_memory`, whose `__APPLE__`
  branch reads free + inactive + purgeable via `host_statistics64` (expert_source.cpp:473-482) against the 2 GiB bar
  (host_pressure.hpp:48, :63-66); PSI (`/proc/pressure/memory` unreadable -> nullopt, 15813-15815) and pswpin
  (`/proc/vmstat` unreadable -> nullopt, host_pressure.hpp:88-90) drop out of the OR on macOS. The Metal engine's own
  arena give-way (`pressure_step`/`arena_shrink`/`arena_grow`, arena_budget.h:126-152, used at window.cpp:3420/3452)
  is pre-existing and unchanged.
- So the report's "no additional code change was needed" is correct: the sizing was the missing part, and the
  pressure-response paths it leans on are all live on macOS.

## 4. Locks, threads, stdout interleaving

- No new lock, no new thread, no atomic. The new stderr line runs once at serve start on the serve thread, before the
  `ConversationCache` is constructed (12716-12718) and before the request and `rp_stage` monitor threads start
  (15806+); its neighbours (12700-12706) are stderr too, so no stdout/stderr interleaving changes. The stdout `INFO`
  lines (park_pool at 12682-12685, ram_pressure_stage at 15806) are untouched.
- The hook call at 12695 reads `g_shard1` written at 4518 on the same thread with no intervening concurrency - no race.

## 5. Generated file, paths, secrets

- `serve/qfn_engine.py` is untouched (the generated-file rule is moot for this diff). No path outside the repo and no
  secret appears in the diff; the report's own citations are all in-repo file:line. My scratch output stayed under
  `scratch/` (two syntax-check logs).

## 6. Findings

None at nit level or above. INFO observations, none a regression:

- **INFO-1 - the subtraction mixes two "available" metrics.** `avail` is `available_host_bytes()` =
  `kern.memorystatus_level`% of RAM (mac_memory.hpp:34-40 via conversation_memory.cpp:372-376), while
  `arena_planned` is computed from `mac_avail_now()` = free + purgeable + min(inactive+spec, file-backed)
  (window.cpp:3280-3287, arena_budget.h:105-108). The two can differ by GBs (the level counts file cache and
  compressor headroom; the page sum does not). Direction is not guaranteed, but the error only moves the cache budget
  (section 2: monotonic shrink vs the old code), and the fill-time rechecks (`arena_shrink`/`arena_grow` at
  window.cpp:3420/3452, `pressure_tick`) plus `park_tick` bound any residual. Related, same direction: for a RESIDENT
  pack the hook returns the mapped bytes (window.cpp:3528-3533), which are clean file pages macOS drops without
  pressure (arena_budget.h's own comment) - subtracting them is conservative (a smaller cache than strictly needed),
  not unsafe. Worth one look at the Mac numbers if the cache comes out smaller than expected.
- **INFO-2 - the new stderr line prints whenever `arena_planned > 0`**, even when the subtraction did not apply
  (`avail` nullopt, or `*avail <= arena_planned`, 12696): it would say "counted out" although nothing was. Cosmetic;
  the normal case (free RAM above the arena's plan) is exactly what it describes.
- **INFO-3 - no automated test exercises the new lines.** They are Metal-guarded driver code in generate.cpp, which
  has no off-Metal test harness (the CPU test targets compile `conversation_memory.cpp` etc., not generate.cpp -
  engines/qfn/CMakeLists.txt:188-190); the arithmetic they feed is covered by the unchanged
  `conversation_memory_test.cpp:54-61` (`auto_conversation_cache_mib`: floor, 40%, 8 GiB cap) and
  `metal/tests/arena_budget_test.cpp` (the `arena_budget` rule). The report discloses this and the plan names no test
  module, so nothing was owed; if a future touch wants a pin, the subtraction is the kind of two-line arithmetic the
  tree tests by extracting it (the `arena_budget.h` pattern) - not worth doing now for a guarded one-liner.
- **INFO-4 - on a Mac where the arena's plan eats most of the free RAM, the auto cache can size to 0 (off)** - e.g.
  `avail - arena_planned - 2560 MiB` under ~2.5 GiB leaves 40% below the 1 GiB minimum (conversation_memory.hpp:77),
  and the existing "conversation cache off" line prints. That is the plan's give-way working as designed, but the
  manager should note it when reading the Mac numbers: a smaller-or-off cache on the test box is the fix, not a
  regression, provided the arena holds and decode recovers.

## 7. The manager's list (GPU / Mac 12-13 - nothing here touched a GPU)

1. **Build the Metal engine on the Mac** (`cmake -S engines/qfn/metal -B build-metal -G Ninja -DCMAKE_BUILD_TYPE=Release
   -DMETAL_CPP_DIR=... -DSAGUARO_GGML_DIR=...`, engines/qfn/metal/CMakeLists.txt:8-11): the Linux syntax check (both
   guard states, rc 0) does not prove the macOS/Metal build; `strata` (generate.cpp) compiles there with
   `SAGUARO_GPU_METAL=1` via strata_gpu_metal (metal/CMakeLists.txt:62, :131).
2. **The plan's measurements, before vs after this fix, on Mac 12-13** (the report's own list, which I verified
   against the code): 4-conversation load - decode tok/s per slot and arena GB; expected: the arena holds near its
   planned ~14.4 GB instead of being shrunk to 5.4-6.9 GB by pressure, and each slot's ~7 tok/s recovers. Single-chat
   unchanged.
3. **The two serve-start stderr lines**: "saguaro serve: conversation cache sized from the free RAM: X MiB ..." with X
   below rc9's 6-7 GB (40% of what is left after the arena's plan and the 2560 MiB floor, capped at 8 GiB), and
   "saguaro serve: the expert arena's planned X.X GB is counted out of the free RAM before the cache is sized ..."
   (generate.cpp:12700-12712). If the cache comes out off entirely, see INFO-4 before treating it as a fault.
4. Any GPU load runs on the Mac box; the cards on this host serve other work - this review ran CPU-only checks
   (`-fsyntax-only`) and nothing else.

## 8. Process notes

REVIEW-RESULT.md is the only file written and committed; nothing else edited or committed (the coder's two commits
stand as they are). No sub-agents; no questions asked; relative paths only; no `cd`, no `git stash`, no `git add -A`;
no GPU touched, no CUDA/HIP binary or engine run; scratch output under `scratch/` only. The plan names no test
module, so none was run (INFO-3 covers the testing question).