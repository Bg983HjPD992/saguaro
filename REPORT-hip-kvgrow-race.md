# REPORT-hip-kvgrow-race

Run of 2026-12-13 on branch `saguaro/q1-hip-kvgrow-race` at `cde67168cb` (1.3.7-rc1 + slot-picture-saves),
carrying out `PLAN-hip-kvgrow-race.md` (shortlist-138 §3): port the Strata release HIP `--kv-grow` start race
fix (5173db0965, v0.2.30, HIP-only, 32 lines), auditing our HIP grow ordering at the plan's cited sites first.
No GPU touched, no sub-agents, no questions asked; relative paths only; scratch under `scratch/hip-kvgrow/`.

## The upstream fix (what was ported)

Strata release 5173db0965 (in this repo's history; merged on their side as 72d4d22e1e "int/next-hipfix",
NOT an ancestor of this worktree): `engine/src/core/layer.cpp` +32, one function, `pool_grow`, gated
`#if defined(STRATA_USE_HIP)`. The race, in their words: on an R9700 (gfx1201, ROCm 7.10) about one start in
two of the Qwen4 main route (`--kv-grow`) failed within 3 s - "hipMemAddressReserve failed: an illegal memory
access" or "zeroing the session state failed", with one amdgpu page fault (shader write to an unmapped page)
per failed start. `pool_grow` zeroed each array's new chunks right after mapping them; in 18 of 18 traced
failures the fault was the first write to the V-scale chunk, mapped next to the K-scale chunk that had just
been zeroed, although hipMemMap and hipMemSetAccess had returned success. A synchronize between map and fill
did not help (4 of 10 starts still failed); mapping every array of the pool first did (20 of 20). The fix:
the HIP arm collects every array's fresh chunks, maps each array (stopping the mapping at the first refusal),
then zeroes every still-mapped fresh chunk, returning `mapped_all`; the CUDA, SYCL and Metal builds compile
the old code. Our 9070 XT (mortar) is the same gfx1201.

## Audit of our tree (at `cde67168cb`; the plan's citations verified at this tree)

Base note: the plan names `saguaro/q1-int-138b` as the base; this worktree sits at `cde67168cb`, an ancestor
of it (merge-base = HEAD; 138b is 149 commits ahead), and the `v1.3.7-rc10` tag (deecdd3836) is an ancestor of
neither. The shortlist-138 report verified every one of its citations at `cde67168cb` and they match this
worktree exactly, so the audit and the port are done here; see Open question 1 for the one landing adaptation
138b owes.

1. **`pool_grow` (layer.cpp:1465-1488 pre-edit) - THE race, applies, PORTED (step 1).** Not among the plan's
   cited lines, but it is the direct analog of the very function Strata fixed: the same `ElasticPool`, the same
   per-array `map_range` -> synchronous `cudaMemset` -> next-array loop, the same error words, and it sits on
   the `--kv-grow` path (the init map at qsa_state_init, layer.cpp:3357 pre-edit; the serving grow
   `qsa_kv_elastic_grow` layer.cpp:1513 <- `kvg_ensure` generate.cpp:10618). VMM is live on our HIP builds
   (vmm.cpp:250-259: `SAGUARO_USE_HIP` && !gfx906 && ROCm >= 6), so the fault shape is reachable on mortar.
2. **`kv_window_map_start` (plan-cited layer.cpp:1676-1690; post-edit layer.cpp:1711) - same pattern,
   applies, PORTED (step 2).** The resident window's start-step map (SAGUARO_KV_RESIDENT_ELASTIC, called from
   qsa_state_init layer.cpp:3287 pre-edit): per-array `map_range` -> synchronous `cudaMemset`, and the window's
   arrays sit next to each other in one range (kv_window_layout, layer.cpp:1663 pre-edit's comment), so the
   start step has exactly the shape the R9700 faulted on.
3. **`follow_fill_locked` (plan-cited layer.cpp:1813-1822; post-edit :1873) and its callers
   `qsa_slots_grow_fresh` (:1901), `qsa_slots_grow` (:1921), and the window-grow loop inside
   `qsa_window_grow_at` (:2347; pre-edit 2356-2389) - audited, NOT ported.** The fills here are ASYNCHRONOUS
   (`cudaMemsetAsync` on the caller's stream - `b.zero` for qsa_slots_grow, the legacy stream elsewhere - plus
   the `kv_ring_fill` kernel for the ring/page-table fills). The host-side sequence has no synchronous write
   between one array's map and the next array's map: the fill is enqueued and may execute after the next
   `map_range` call. The exact sequence Strata measured (zero array A synchronously between map A and map B,
   then the first write to B faults) does not occur here. Whether the driver's fault extends to pending async
   fills cannot be decided from code alone - that is the plan's "if inconclusive" case, and the 9070 XT
   elastic-grow start stress decides it (Manager list items 2 and 4). Restructuring these loops map-first
   would touch the budget/rollback logic (qsa_slots_grow's all-or-nothing budget check and the refused-array
   give-back at pre-edit 1896-1898; the window's `refused_budget` accounting at pre-edit 2371-2388) with no
   off-card test to pin it - not done without evidence.
4. **`ExpertCache::grow` (plan-cited expert_cache.cpp:431-459) - audited, does NOT apply.** `grow` maps
   segments one at a time through `map_segment` (create + map + set_access; expert_cache.cpp:276-295); there
   is no write or zero between the maps - not in grow's while loop, not in `open_segmented`'s map loop
   (:335-347), not in the non-segmented VMM open path (:525-553, which maps the whole range in ONE
   `map_range` and then zeroes it once - already map-then-zero). The race's mechanism (a write between two
   maps invalidating the next mapping) is absent. The file's one `cudaMemset` (:549) runs after all maps, on
   the whole arena.
5. **`qsa_state_zero` (layer.cpp:3655-3707 pre-edit) - noted, untouched.** This is the "session_init's
   zeroing" Strata's message names as where the corruption surfaced - the victim, not the cause.

## What changed

- Step 1 (commit 860167346e): `engines/qfn/src/core/layer.cpp` - `pool_grow` gains a
  `#if defined(SAGUARO_USE_HIP)` arm: every array's fresh chunks are mapped before the first is written, then
  every still-mapped fresh chunk is zeroed, returning `mapped_all` (upstream's shape verbatim; adaptations:
  this tree's HIP-backend macro - `SAGUARO_USE_HIP`, defined by cmake/hip_backend.cmake:106; the gfx906-compat
  build does not define it and has no VMM, vmm.cpp:250, expert_cache.cpp:6's comment records the same
  convention; the "saguaro:" message prefix). The `#else` arm is the pre-fix code verbatim. `NOTICE.md`
  credits the MIT source (Strata release 5173db0965, v0.2.30).
- Step 2 (commit 0b8a501884): `engines/qfn/src/core/layer.cpp` - `kv_window_map_start` (the plan's cited
  1676-1690) gets the same HIP arm with its own comment; NOTICE's credit paragraph widened to name the site.
- HIP-only: the CUDA, gfx906-compat and Metal builds compile the `#else` arms byte-for-byte. NO output
  change - the memory ends zeroed either way before any kernel reads it; only the driver's operation order
  changes - so no default-off switch is owed (the plan gates output-changing parts; upstream shipped this one
  ungated too). Failure-path difference, disclosed: on a refused map the HIP arms zero what the refused map
  left mapped before returning false (upstream's documented shape - "also the ones a failed map left mapped,
  which a later grow no longer counts as new"); the success path's final state is identical.
- No new lock, thread or stdout line (the stderr messages are the pre-existing ones). `serve/qfn_engine.py`
  untouched (the generated-file rule moot). The PLAN stays untracked per house convention.

## Tests run and results (off-card, CPU only, one at a time)

- `g++ -fsyntax-only -std=c++20 -Wall -Wextra` on `engines/qfn/src/core/layer.cpp` (CUDA 13.1 headers at
  /usr/local/cuda-13.1, `-DSAGUARO_Q6K_EXPERTS=1 -DSAGUARO_HAVE_DFLASH2=1`): **rc 0**; the only warnings are
  pre-existing (-Wmisleading-indentation at layer.cpp:614/:3953, unused variables at :3882/:4245 - none in
  the edited regions; the same set the base produced).
- `nvcc 13.1` (/usr/local/cuda/bin/nvcc, off-PATH) `-std=c++20 -c` on layer.cpp: **rc 0**, object produced
  (scratch/hip-kvgrow/layer.o; compile-only, host code - no device code in the file, nothing run).
- Both `#if` branches of BOTH edited functions syntax-checked against stub TUs
  (scratch/hip-kvgrow/pool_grow_stub.cpp + kvw_stub.cpp; the function bodies extracted verbatim with awk,
  compiled under minimal shapes of the real API surface - VmmRange's mapped/map_range/base, kvw_chunks,
  OnDevice, the cuda* names): default (the `#else` arm) and `-DSAGUARO_USE_HIP=1` (the HIP arm): **4/4 rc 0,
  zero warnings** (-Wall -Wextra).
- `tools/check_hip_compat.py` (venv python): **rc 0** - every CUDA name the HIP build compiles has a mapping;
  the new code introduces no new cuda* name (cudaMemset/cudaGetErrorString/cudaGetLastError/cudaSuccess all
  pre-existing in the file).
- `tools/check_non_linux.py` (venv python): **rc 0** - 30 of 31 sources checked, 1 skipped (mtp.cpp's
  pre-existing ggml.h skip, no llama.cpp checkout in the worktree); layer.cpp is in the checked set
  (engines/qfn/metal/CMakeLists.txt:95) and compiles in both the Linux and non-Linux worlds - Metal compiles
  the untouched `#else` arm.
- No test module run: the plan names none, and none exists for these paths - `pool_grow` /
  `kv_window_map_start` need the driver's VMM (a GPU), and no CPU test references them (grep over tests/ and
  engines/qfn/tests/: the only hit, tests/hy4_elastic_test.cpp, is hy4's own `pool_grown_rows`, unrelated).
- `hipcc`: absent on this host (`command -v` empty). The plan's ROCm 7.1 clang
  (/data/llm/toolchains/rocm-7.1-syntax) sits outside the worktree, which this run's rules forbid reading -
  the HIP device compile is disclosed as the card box's (house precedent: int-138b's review, same situation).
  The stub-TU check above is the off-card substitute; the HIP arms are line-for-line the upstream fix's shape,
  which compiles on their ROCm 7.10 box.

## Manager GPU list (card tests, <= 5 min each)

1. **HIP engine build** on the card box - the compile gate for the two `SAGUARO_USE_HIP` arms (hipcc absent
   here). Optionally the CUDA build too (the `#else` arms are byte-identical to the base, so this is a formality).
2. **9070 XT elastic-grow start stress** (mortar, gfx1201 - the plan's own fallback, and the verdict on the
   async sites): cold-start the Qwen4 main route with `--kv-grow` repeatedly - as many cold starts as fit 5
   min (upstream: ~1 start in 2 failed pre-fix, each within 3 s; `SAGUARO_TEST_EXE` names the candidate
   build; tools/card_tests/cardrun.py's test-copy mechanics keep the live box's log/session/profile untouched).
   PASS = every start reaches READY and answers one short request, and no start log carries
   "hipMemAddressReserve failed", "zeroing the session state failed" (generate.cpp:6711), "the elastic K/V
   could not reserve or map its pools" (layer.cpp:3417) or "the elastic K/V could not map/clear", and no
   amdgpu page-fault line in dmesg. Existing single-start companion:
   `tools/card_tests/elastic_start.py CONFIG --port N --ctx <ceiling>` (the 8K read must grow the footprint).
3. **Optional, window arm:** the same stress with `SAGUARO_KV_RESIDENT_ELASTIC=1` (the streaming route) -
   exercises `kv_window_map_start` (step 2's site) at every start.
4. **Optional, async-site verdict:** if item 2 stays clean over ~20 starts, the async fill sites (audit item
   3) need no code change; if a fault appears WITH the map-first arms in place, the same map-first
   restructuring is the next port (the loops and their budget/rollback handling are named there).

## Open questions

1. **Base:** the plan names `saguaro/q1-int-138b`; the worktree sits at its ancestor `cde67168cb` (149
   commits behind), and the `v1.3.7-rc10` tag is an ancestor of neither (the plan's "has every v1.3.7-rc10
   fix" does not hold for the named base in this repo's history - flagged, not resolved). When this branch
   lands on q1-int-138b, ONE adaptation is owed: 138b's `pool_grow` `#else` arm zeroes with
   `strata::core::legacy_memset` (capture-safe, capture_lock.hpp:51 there) where this tree's uses
   `cudaMemset` - the HIP arm's memset should follow that convention at merge (the same capture-safety reason
   138b's own hunk records). The `kv_window_map_start` site is identical in both trees.
2. **The async fill sites** (audit item 3): does the gfx1201 driver fault extend to pending async fills
   between maps? Code alone cannot say; the card stress (list items 2/4) decides. Not ported pending it.
3. **CHANGELOG/VERSION:** left to the 1.3.8 release flow per the tree's convention (cf. the iq1s port's
   report) - no entry added here.

## Notes

- No GPU: nothing built or run that uses a card; no nvidia-smi/rocm-smi; nvcc ran compile-only.
- No sub-agents; no paths outside the worktree (the plan's /data/llm/toolchains ROCm clang was NOT used -
  outside the worktree, this run's rules refuse it; disclosed above); no cd, no git stash, no git add -A.
- Commits: 860167346e (step 1, pool_grow + NOTICE), 0b8a501884 (step 2, kv_window_map_start + NOTICE),
  this report (force-added past the shared info/exclude that names REPORT-*.md, the house way).
- Scratch: scratch/hip-kvgrow/ (the extracted functions, the stub TUs, the syntax logs),
  scratch/shortlist-138.md (the shortlist report extracted from the saguaro/q1-shortlist-138 branch for the
  plan's context).