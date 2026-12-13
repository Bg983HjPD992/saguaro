# REVIEW-RESULT - hip-kvgrow-race (branch saguaro/q1-hip-kvgrow-race)

Verdict: **MERGE** - the diff (cde67168cb..HEAD: NOTICE.md +8, engines/qfn/src/core/layer.cpp +59, REPORT +156) is a faithful, HIP-gated port of Strata 5173db0965's map-before-write grow ordering to `pool_grow` and `kv_window_map_start`; no correctness bugs found, feature-OFF behaviour provably unchanged, no new locks/threads/stdout lines, generated file untouched. Findings below are nits/informational; none blocks the merge, and the one landing adaptation (138b owes `legacy_memset` in the new HIP arm) is disclosed by the report and verified accurate.

## What was verified (each item with file:line)

### 1. The port matches upstream - CORRECT
- `engines/qfn/src/core/layer.cpp:1468-1500` (pool_grow HIP arm) vs `git show 5173db0965` (engine/src/core/layer.cpp +32): logic line-for-line identical - accumulate every array's fresh chunks (`mapped()` check), `map_range(c0, c1, take)` per array stopping at the first refusal (`mapped_all`), then zero every still-`mapped()` fresh chunk, return `mapped_all`. Only the macro (`SAGUARO_USE_HIP` vs `STRATA_USE_HIP`), the message prefix ("saguaro:" vs "strata:") and comments differ. The map-failure message prints `fresh.size() - had` (layer.cpp:1488) - the same per-array fresh count the `#else` arm prints (layer.cpp:1510).
- `engines/qfn/src/core/layer.cpp:1714-1735` (kv_window_map_start HIP arm): same shape, with the window's own `kvw_chunks`/`map_range(..., [] { return (VmmChunk) 0; })` as the `#else` arm (layer.cpp:1737-1748); map refusal stays silent as in the base (the base returned false silently too).
- `take()` consumption is unchanged: same `map_range` calls, same ranges, same array order - only the memsets moved after all maps. `VmmRange::map_range` (engines/qfn/include/strata/core/vmm.hpp:96-120) maps only unmapped chunks of [lo,hi) and keeps "what was mapped stays mapped" on failure (vmm.hpp:111); a failed `commit_run` unmaps+frees again (vmm.hpp:80-82), so the `mapped()` guard in both zeroing loops (layer.cpp:1495, :1733) is exactly right and skips nothing mapped.
- The macro is HIP-only as claimed: `SAGUARO_USE_HIP=1` is defined only by `engines/qfn/cmake/hip_backend.cmake:106` (the report says "cmake/hip_backend.cmake:106" - path nit, see finding N1); the gfx906-compat path defines `SAGUARO_HIP_GFX906=1` instead (engines/qfn/CMakeLists.txt:309) and never `SAGUARO_USE_HIP`; VMM itself is gated `SAGUARO_USE_HIP && !SAGUARO_HIP_GFX906 && HIP_VERSION_MAJOR >= 6` (engines/qfn/src/core/vmm.cpp:259), matching the report's citation.

### 2. Feature OFF = byte-identical - CONFIRMED
- `git diff cde67168..HEAD -- engines/qfn/src/core/layer.cpp` contains **zero** removed or modified lines (only `+` additions and context): the `#else` arms and every other line are the pre-fix code verbatim (checked against `git show cde67168:engines/qfn/src/core/layer.cpp` for both functions). CUDA, gfx906-compat and Metal builds therefore compile byte-identical code - behaviour with the feature off is unchanged by construction.
- No output change on the HIP path either: memory ends zeroed before any kernel reads it in both arms; only driver op order changes. The plan gates output-changing parts behind a default-off switch; this is not one (upstream shipped it ungated too) - consistent with the plan.

### 3. Locks / threads / stdout - CLEAN
- No lock acquired or released by the new code; both call sites are the pre-existing single-threaded init paths (layer.cpp:3416 pool_grow, :3346 kv_window_map_start) and the serving grow `qsa_kv_elastic_grow` (layer.cpp:1548-1552) calls `pool_grow` exactly as before. No nested acquire of a non-reentrant lock is introduced; `map_range`/`cudaMemset` call counts and order are unchanged.
- No new stdout line; the only prints are the two pre-existing stderr messages in pool_grow's HIP arm (layer.cpp:1487, :1496 - same strings as the `#else` arm), and kv_window_map_start prints nothing as before. No interleaving risk added.

### 4. Generated file - UNTOUCHED
- `serve/qfn_engine.py` is not in the diff (only NOTICE.md, REPORT-hip-kvgrow-race.md, layer.cpp changed). The generator rule is moot; no hand edit of the generated file.

### 5. The audit's negative findings - VERIFIED ACCURATE
- Async sites not ported: `follow_fill_locked` fills with `cudaMemsetAsync` (layer.cpp:1877, :1889) and the window-grow loop likewise (layer.cpp:2439) - no synchronous host write between one array's map and the next, so the measured R9700 sequence (sync zero between two maps) genuinely does not occur there. Deferring to the card stress is sound; the budget/rollback logic the report names (refused-array give-back, `refused_budget`) is real (layer.cpp:2409-2437) and correctly identified as the risk of restructuring without evidence.
- `ExpertCache::grow` does not apply: `grow` maps segments one at a time through `map_segment` with no write between maps (engines/qfn/src/core/expert_cache.cpp:431-459); the non-segmented VMM open maps the whole range in one `map_range` then zeroes once (expert_cache.cpp:525-553, the `cudaMemset` at :549). Confirmed.
- The report's cited error strings exist: "zeroing the session state failed" (generate.cpp:6711), "the elastic K/V could not reserve or map its pools" (layer.cpp:3417); `tools/card_tests/elastic_start.py` and `cardrun.py` (with `SAGUARO_TEST_EXE`) exist for the manager list.

### 6. Tests - the plan names none; what exists passes
- No CPU test references `pool_grow`/`kv_window_map_start` (the only grep hit, tests/hy4_elastic_test.cpp's `pool_grown_rows`, is hy4's unrelated helper - report's claim confirmed). The paths need the driver's VMM, so no off-card unit test is possible; the report says so and defers to the card list.
- Re-run in this review: `tools/check_hip_compat.py` rc 0 (one pre-existing SyntaxWarning from the tool itself, unrelated to the diff) and `tools/check_non_linux.py` rc 0 (30/31 checked, mtp.cpp's pre-existing ggml.h skip) - matching the report.
- The report's g++/nvcc/stub-TU syntax logs exist under scratch/hip-kvgrow/ (syntax-cuda.log, nvcc-syntax.log, kvw_both.cpp, pool_grow_both.cpp, ...). The compiles themselves were NOT re-run here: the CUDA headers live outside the worktree, which this review's rules forbid; the stub-TU sources are present and the diff is a plain preprocessor addition, so the claim is accepted as disclosed.

### 7. Repo hygiene - CLEAN
- No paths outside the repo in the diff, no secrets, no GPU use. NOTICE.md's credit paragraph (NOTICE.md:36-43) follows the file's existing convention (same Strata URL/format as the adjacent entries) and names both ported sites. The report's base-disclosure and open questions were checked against git history and are accurate (finding I1).

## Findings by severity

### Blocking
None.

### Major
None.

### Minor / informational
- **I1. Base mismatch (process, disclosed, verified).** The plan names `saguaro/q1-int-138b` as the base; the worktree sits at its ancestor `cde67168cb` (149 commits behind, verified with `git rev-list --count`), and the rc10 tag is an ancestor of neither. The port is correct for THIS tree, but landing on 138b owes one adaptation, which the report's Open question 1 names and which I verified: 138b's `pool_grow` zeroes with `strata::core::legacy_memset` (capture-safe; 138b's layer.cpp:1481) while this tree has no `legacy_memset` at all (grep: zero hits) and uses `cudaMemset` - so the new HIP arm's memset must become `legacy_memset` at merge. `kv_window_map_start` is identical in both trees (verified), so only pool_grow's arm needs the touch. 138b does not already carry the fix (its pool_grow has no `#if`), so no conflict - just the adaptation.
- **I2. HIP failure-path difference (disclosed, correct).** On a refused map the HIP arms zero what the refused map left mapped before returning false (layer.cpp:1492-1499, :1732-1734), where the `#else` arms returned false immediately (layer.cpp:1511, :1744). This is upstream's documented shape, safe (the chunks are mapped; zeroing mapped memory is valid), and callers treat `false` identically (layer.cpp:3346-3349, :3416-3418, :1550). The success path's final state is identical. No action.
- **N1. Path nit in the report.** "cmake/hip_backend.cmake:106" should read `engines/qfn/cmake/hip_backend.cmake:106` (the line number is right).
- **N2. check_hip_compat.py prints a SyntaxWarning** ("'int' object is not callable") while exiting rc 0 - pre-existing tool behaviour, not from this diff; worth a glance next time the tool is touched.

## Manager GPU list (from the report, re-verified as plausible; each <= 5 min)
1. HIP engine build on the card box (the compile gate for the two `SAGUARO_USE_HIP` arms; hipcc absent here). Optionally the CUDA build (the `#else` arms are byte-identical to base - formality).
2. 9070 XT (mortar, gfx1201) `--kv-grow` cold-start stress via `tools/card_tests/elastic_start.py` / `cardrun.py` (SAGUARO_TEST_EXE = candidate build): PASS = every start reaches READY + one short request, no "hipMemAddressReserve failed" / "zeroing the session state failed" (generate.cpp:6711) / "the elastic K/V could not reserve or map its pools" (layer.cpp:3417) / "could not map|clear" lines, no amdgpu page-fault in dmesg.
3. Optional: same stress with `SAGUARO_KV_RESIDENT_ELASTIC=1` (exercises kv_window_map_start at every start).
4. Optional: if item 2 is clean over ~20 starts, the async-fill sites need no change; a fault WITH the map-first arms in place means the map-first restructuring of the named loops (layer.cpp:1873, :1901, :1921ff, :2347ff) is the next port.

## Review method notes
Read-only review: no code edited, no GPU touched, no sub-agents; the two plan-named Python checkers re-run with the venv python; base/138b/upstream comparisons done via git history inside the worktree; base layer.cpp extracted to scratch/review_base_layer.cpp for the byte-identity check. This file (REVIEW-RESULT.md) is the only thing written.