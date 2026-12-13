# mac-arena-pressure — REPORT

## The ask

PLAN-mac-arena-pressure.md (1.3.8, Metal, host mac). On the rc9 Mac 12-13, a 4-conversation
load had macOS memory pressure shrink the expert arena 14.4 -> 5.4-6.9 GB and each slot decode
~7 tok/s with no prompt beside, because the conversation cache was sized from free RAM BEFORE
the arena fills (6-7 GB): the two over-commit. The plan: find where the Metal engine sizes the
conversation/RAM cache vs the arena, make the cache budget account for the arena's planned size
(and give way when macOS pressure rises), measure on the Mac, commit per part, REPORT with
numbers. No sub-agents.

## What I found

- The conversation cache's auto budget is sized in `engines/qfn/src/program/generate.cpp` (the
  serve loop) by `strata::core::auto_conversation_cache_mib(strata::core::available_host_bytes(),
  ...)`: 40% of the free RAM above the parking floor, capped at 8 GiB
  (`engines/qfn/include/strata/core/conversation_memory.hpp`).
- The expert arena is planned in the Metal engine (`engines/qfn/metal/src/engine/window.cpp`,
  `Window::stream_arena`) by `arena_budget()` (`engines/qfn/metal/src/engine/arena_budget.h`):
  the RAM the SSD-streaming expert arena will hold.
- The two were sized independently - the cache from the free RAM at serve start, the arena later
  when the first request fills it - and nothing subtracted the arena's planned size from the RAM
  the cache could take. That is the over-commit.

## The fix (Part 1)

`engines/qfn/src/program/generate.cpp`: the auto cache budget now counts the Metal engine's
planned arena size out of the free RAM before sizing. The planned size comes from the existing
`strata::metal_engine::ple_auto_window_bytes()` hook (window.cpp) - the same figure `--ple-io
auto` already counts for the expert tier (a streamed pack's `arena_budget`, or a resident pack's
mapped bytes). Guarded to `SAGUARO_GPU_METAL`; non-Metal builds are byte-identical.

```cpp
std::optional<uint64_t> avail = strata::core::available_host_bytes();
#if defined(SAGUARO_GPU_METAL)
const uint64_t arena_planned = strata::metal_engine::ple_auto_window_bytes();
if (arena_planned > 0 && avail && *avail > arena_planned) *avail -= arena_planned;
#endif
o.conversation_cache_mib = strata::core::auto_conversation_cache_mib(avail, o.conversation_cache_min_free_mib);
```

A stderr line reports the arena's planned GB counted out. Committed as ccb5eed575 (named path).

## Give way when macOS pressure rises (already wired - no code change)

The cache already gives way under macOS pressure through the existing park mechanism; the
over-commit fix above removes the pressure in the first place, and these paths answer any that
remains:

- `park_tick` (generate.cpp) samples `sample_host_memory()` (`available`) and
  `host_swap_used_bytes()` (`swap_used`); both have working `__APPLE__` paths
  (`engines/qfn/src/core/conversation_memory.cpp`).
- `pk::pressure_need` (`engines/qfn/include/strata/core/park_policy.hpp`) reads only
  `available` / `severe(available)` / `swap_high(swap_used)` - not the Linux-only PSI - so it
  fires on macOS.
- The staged `rp_stage` ladder (`engines/qfn/include/strata/core/host_pressure.hpp`) also acts on
  macOS via its `available < 2 GiB` signal: `detail::host_available_memory` has an `__APPLE__`
  branch (`engines/qfn/src/core/expert_source.cpp`, free + inactive + purgeable via
  `host_statistics64`); PSI and pswpin are nullopt there and drop out of the OR.

So no additional code change was needed for the give-way; it is the sizing (Part 1) that was
missing.

## Mac measurements - left to the manager (no Mac / GPU on this host)

This run is a Linux host with no Mac and no GPU: the Metal engine cannot be built or run here, so
the plan's measurements are left to the manager on the Mac 12-13 box:

- 4-conversation load: decode tok/s + arena GB, before vs after. Expected: the arena holds near
  its planned ~14.4 GB instead of being shrunk to 5.4-6.9 GB by pressure, and decode recovers
  from ~7 tok/s per slot.
- Single chat: unchanged.
- The new stderr line "the expert arena's planned X.X GB is counted out of the free RAM before
  the cache is sized" should appear at serve start, and the conversation cache's MiB should be
  smaller than rc9's 6-7 GB (it is now 40% of what is left after the arena's planned size and the
  parking floor).

## Notes

- `auto_conversation_cache_mib` is unchanged; its arithmetic is already covered by
  `engines/qfn/src/core/conversation_memory_test.cpp`. The new logic is a guarded subtraction in
  generate.cpp, so there is no new pure arithmetic to unit-test off-Metal.
- `ple_auto_window_bytes()` returns 0 when the shard is unknown or unopenable; the fix then
  subtracts nothing and sizes the cache from the full free RAM, as before.
- No sub-agents. Relative paths only. Committed with named paths (no `git add -A`). No GPU
  touched. No `cd`, no `git stash`.