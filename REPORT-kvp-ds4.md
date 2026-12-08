# REPORT - kvp-ds4 (Ken 12-07 RULE: memory context-wins-over-caches) for the DeepSeek engine

Task: `./PLAN-kvp-ds4.md`. Role: coder. Base: `saguaro/dev` @ `ec20e9978`. Worktree: `saguaro-q1-kvp-ds4`, branch
`saguaro/q1-kvp-ds4`. The plan's design source: QFN's kv-priority - REPORT-kv-priority.md on `saguaro/q1-kv-priority`
(commit 4fa3018e2, merged into `saguaro/q1-int-135d`: engines/qfn/src/program/generate.cpp:7506-7545) - read from git
history; this port applies its rule to src/ds4. ERNIE-5.5-Flash shares every line below: it runs on this same engine,
saguaro-ds4 (docs/ERNIE55.md:1-6; the setup writes saguaro-ernie55.json with exe build/saguaro-ds4), so the port covers
ERNIE with DeepSeek in one change (ds4_ernie_rx.cu is the helper-GPU expert executor beside it, not a cache with
give-back of its own).

The rule: conversation K/V growth takes from every evictable cache (expert VRAM cache, expert RAM tier, parked
conversations, page cache, drafter caches) in order, down to their floors, before a request is refused or truncated;
parked conversations dropped first under pressure (they are on disk); pinned parks never above their pool; setup plans
MUST + K/V at the configured context x conversations, caches get the rest.

---

## What changed (committed)

### Commit `24cdfa359` - a growing conversation's K/V takes from every evictable cache before the take stops

**Files:** `src/ds4/ds4_model.cu`, `src/ds4/ds4_main.cpp`, `src/ds4/ds4_model.hpp`, `src/ds4/ds4_store.hpp`.

**The bug (QFN's P40 bug in ds4's clothes):** the engine's K/V growth path is the elastic take - a conversation's pool
short, each card gives granules of its expert tail (`DS4_ELASTIC_TAKE`, ds4_model.cu:11338 `el_take`), every granule's
bytes kept in a pinned host page (the tail's shadow, or one `cudaHostAlloc`'d per granule, ds4_model.cu:11357-11376).
That pin is where the rule was broken: when the pin fails for lack of host RAM, the take stopped ("no pinned page for
a granule - the take stops") and the request was refused (ds4_main.cpp:2395, "ERR the elastic KV cannot back a prompt
of %zu tokens") or truncated (ds4_main.cpp:3268, "ends at N positions: the elastic pool holds no more") while every
host-RAM consumer still held bytes. The give-back orders were also inconsistent - none wired to the K/V growth path:
the slot cap loop spills parked conversations only past its own cap after a save (ds4_main.cpp:1358-1366), the RAM
expert store gives chunks back only on its own 1 s floor thread (ds4_store.hpp:474 `watch`, :9639), DISK_SKIP_AUTO
drops file pages only per request and only opted in (ds4_model.cu:2340-2412).

**The fix - QFN's seam pattern at ds4's seam** (QFN: `set_host_relief`, generate.cpp:7513; its relief walks the PLE
row cache before the expert tier, down to their floors, 4fa3018e2):

1. **The walk** - `el_kv_relief` (ds4_model.cu:11314-11336; the hook member :11304), called at the take's halloc-failure site
   (ds4_model.cu:11362-11369): the serve loop's hook FIRST - the parked conversations, spilled to the folder LRU-first
   ("parked conversations dropped first under pressure (they are on disk)": a spill writes the conversation to the
   folder, its RAM copy goes, it comes back from the folder when needed - a speed penalty only; the writing slots are
   never claimed, a pinned write's RAM copy stays counted until its result drains - "pinned parks never above their
   pool", `SAGUARO_DS4_SLOT_RAM_GB`) - then the RAM expert store's chunks (`ExpertStore::relieve`, the new public
   locked twin of `watch()`'s `shrink`, bounded by the ask; the experts re-read from the model's files), then this
   process's file pages (`os::drop_cached`, ds4_os.hpp:537 - a hint: the OS decides). The drafter's blocks stay whole
   (small; `el_layers_ok`'s note, ds4_model.cu:1918) - there is nothing to take from them at runtime (open question 3).
   The take retries its pin once after the walk - whether the walk counted bytes or only dropped the page cache's -
   and stops only when the caches have given what they can.
2. **The hook** - `Model::set_kv_relief` (ds4_model.hpp:459-464, the `Model::set_parked_bytes` pattern; wrapper
   ds4_model.cu:27727), installed by `serve()` (ds4_main.cpp:1393-1414, where the slot table lives: drain the writes
   that finished, then `slot_write_sync` the LRU RAM slot - synchronous, so the bytes are back now - a write that
   fails drops the slot, as the cap loop's does), uninstalled at serve()'s end (`KvReliefScope`, ds4_main.cpp:1416-1419
   - QFN's `HostReliefScope` pattern, generate.cpp:7547).
3. **The switch** - `SAGUARO_DS4_KV_PRIORITY` (`saguaro_env("DS4_KV_PRIORITY")`, ds4_model.cu:11033-11036), on unless
   `=0` - the engine's own pattern (`el_take_env`, :11026-11029); default as QFN, whose kv-priority is unconditional
   (on). With it `0` the hook is not installed (ds4_main.cpp:1393) and the take's path is byte-identical to before:
   the switch gates the whole feature.
4. **The store's side** - `ExpertStore::chunk_bytes()` (ds4_store.hpp:176-178) and `ExpertStore::relieve()`
   (ds4_store.hpp:511-518, `watch()`'s own `shrink` under the lock, asked from the serve thread between turns);
   the store's own floor rule (`watch`, `DS4_STORE_FLOOR_GB`) is untouched.

**What stays:** the expert VRAM cache is already the take's source, down to its floor - the tail below the prompt
path's room (ds4_model.cu:9002-9013; below the floor lies the prompt path's lending room and the model's own experts,
MUST). When the tail is exhausted and the caches have given, the refusal/truncation that remains stands, with its
numbers (ds4_model.cu:11776-11777, "the pool has X MiB free, too little"). The multi path's idle-conversation release
(ds4_main.cpp:2791-2814, GLM's order: idle past `SAGUARO_DS4_ELASTIC_HOLD_S` before the take, any idle after) is left
as it is - those are the pool's own lanes, not the caches (open question 5).

---

## Step 1 - inventory (MUST vs EVICTABLE), with file:line and today's give-back rule

(full table: `scratch/kvp-ds4/inventory.md`, uncommitted like the rest of scratch/)

**MUST (never evicted):** the dense weights + the Engram tables (loaded whole; no give-back path); the K/V of live
conversations (the elastic pool - ds4_elastic.hpp:81 `Pool`, made at load ds4_model.cu:1928 `el_open` / :11638
`el_fill`, grown per conversation :11761 `seq_reserve`) - this is what the rule protects; the prompt path's lending
room (the tail's top lies below the lowest byte any loan lays, :9005-9009); the drafter (DSpark's mtp blocks: small,
stay whole - :1918, :11379).

**EVICTABLE, in the walk's order:**

| # | consumer | file:line | give-back rule | floor |
|---|----------|-----------|----------------|-------|
| 1 | parked conversations (the slot table's RAM copies) | ds4_slots.hpp:70 `SlotTable`; ds4_main.cpp:1004 `SAGUARO_DS4_SLOT_CAP` (4), :1009-1021 `SAGUARO_DS4_SLOT_RAM_GB` (0, off - the pool), cap loop :1358-1366, `slot_submit` :1277, `slot_write_sync` :1262, `slot_drain` :1305 | spill LRU-first to the folder (the conversation survives on disk); a write that fails drops the slot (the cap loop's rule); the hook now does it for a growing K/V (commit 24cdfa359) | 0 parked in RAM (all on disk); writing slots never touched - pinned parks never above their pool |
| 2 | expert RAM tier: the RAM expert store (`--ssd-cache`) | ds4_store.hpp:57 `ExpertStore`; `shrink` :694, `watch` :474-493 (1 s thread, :9639; `DS4_STORE_FLOOR_GB` 4); made ds4_model.cu:2301, setup :9548-9616 | chunks dropped from the end; the experts re-read from the model's files (O_DIRECT) when routed - speed only; the relief's `relieve()` is bounded by the ask | chunks in use (pinned/reading) skipped; the store's floor rule untouched |
| 2b| expert RAM tier: the copy tier (`ram_part`) + the take's own RAM slots | ds4_model.cu:2485 `ram_part`, :4036 `blob_to_ram`; the take's slots :11225 `el_ram_ready` (halloc :11249; on failure "they compute from the file" :11251) | copies dropped -> the expert computes from the file; the copy tier's lever is the load-time budget (`SAGUARO_DS4_COPY_GB` :9752, `DS4_WARM_CAP_GB`) - no runtime give-back API exists (open question 2) | the `el_ram_ready` failure is NOT a refusal site (the take proceeds from the file) - left as it is |
| 3 | OS page cache | ds4_os.hpp:537 `os::drop_cached` (madvise + posix_fadvise DONTNEED); the model's mappings/fds ds4_model.cu:411-422 `pk.maps`/`pk.fds`; DISK_SKIP_AUTO :2411 | a hint: the OS decides (clean pages, no root) | not forceable to 0 |
| 4 | drafter caches | the DSpark mtp blocks stay whole at runtime (ds4_model.cu:1918, :11379); `--dspark off/none` is a load-time lever (ds4_main.cpp:210 usage) | none at runtime | as loaded - the walk has nothing to take from the drafter at runtime; documented, not invented (open question 3) |

Not in the plan's list, noted only (no change): the helper GPU's pool (`DS4_HELPER`, ds4_model.cu:1987-2006), the
`DS4_EP` pool (:2007-2019), the vision tower's room (:8963, :9007), the restore points/marks (ds4_marks.hpp:153 -
per-conversation, capped, LRU gives way), the load-time warm budget (`DS4_WARM_CAP_GB`, :2093-2095/:5629). ds4 has no
PSI-driven give-back of its own (include/maya/platform/give_back.hpp is GLM's/ling's; the store carries DeepSeek's
8/4 rule itself, ds4_store.hpp:73-76).

**The K/V growth paths the rule must cover (plan step 2's ds4 shape):**
1. **solo** - ds4_main.cpp:2353 `el_room`: `seq_reserve` (:2358) -> `el_take_for` (:2361) -> refuse (:2395).
2. **multi** - ds4_main.cpp:2791 `el_room`: `seq_reserve` (:2796) -> idle past the hold give theirs back
   (:2797-2800) -> `el_take_for` (:2812) -> any idle gives its back (:2814-2819) -> refuse (:2816).
3. **decode (multi)** - ds4_main.cpp:3249-3280: every round `room()` (:3250 -> `el_room`); the pool short and no
   conversation left to give -> the request ends early (:3268) - the truncation the rule forbids while a cache could
   still give way.
4. **the take itself** - ds4_model.cu:11596 `el_take_for` -> :11338 `el_take`: the expert tail [floor, top) in
   granules, each needing its pinned host page - the failure site the walk now feeds (:11362).

---

## Step 2 - the port (status: DONE, commit 24cdfa359)

Above. QFN's step 2a (its solo host copy's relief walks the caches cheapest-first) is ds4's whole growth seam: every
ds4 K/V growth path - solo, multi, decode - reaches the take (`el_take_for` :11596 -> `el_take` :11338), and the take's one
failure-for-lack-of-RAM site now walks the evictable consumers before it stops. QFN's 2b (batch slot / elastic budget
/ admission) has no ds4 counterpart to port: ds4's admission is the pool's reserve (`seq_reserve`), its elastic
budget the load-time plan (`el_fill`), and its refusal points are the two `el_room`s and the decode's end - all of
which now sit behind the walk.

---

## Step 3 - setup plans for MUST + K/V (status: already the rule's shape; documented, not changed)

- saguaro.py:8457 `ds4_recommended_context`: the largest context from `DS4_DEFAULT_CONTEXT` (64K) up to
  `DS4_RECOMMENDED_CONTEXT` (256K) whose caches fit in what VRAM + RAM hold beyond the model's files - **n x
  ds4_kv_gb(context, gpus) <= spare** for `--parallel n` (the plan's "MUST + K/V at the configured context x
  conversations"); `DS4_KV_BYTES` saguaro.py:679 (~1.1 KB a position per GPU); the call site saguaro.py:8800 passes
  `par`. ERNIE's setup shares it (set_up_ernie).
- The engine's load plan: the pool is made before the experts take the rest of the VRAM (ds4_elastic.hpp:3-4), its
  budget `DS4_ELASTIC_BUDGET_MB` (256 a card) and the take room `el_rmax` = one whole context's buffers past it
  (ds4_model.cu:11666-11671); the tail is carved below the prompt path's room (:9002-9013) - the expert cache gets
  what MUST + K/V leave ("caches get the rest").
- QFN's step 3 was design-only too (REPORT-kv-priority step 3: "designed"); ds4's setup side already multiplies the
  context by the conversations against the spare, so the rule needs no setup change here - recorded, not invented.
  The engine-side half (the caches give way at runtime, so an over-sized tier no longer starves K/V into a refusal)
  is step 2's commit. The residual - the RAM question sizes the copy tier from `spill = need - vram` without
  reserving the K/V host RAM (open question 1) - is a speed matter now, not a refusal.

---

## Step 4 - low-memory proof plan (card script for the manager)

**`scratch/kvp-ds4/run.sh`** (force-added past the gitignore's `scratch/`, the house way the port branches set - the
manager's card runner collects the tracked `scratch/*/run.sh`): `run.sh PACK EXE [RAM_GB] [VRAM_GB] [LANES]
[MAXNEW] [PROMPT_TOKENS] [TOKEN_ID] [HOG_GB] [SSD_CACHE]`. One engine run per switch arm (on, then off), the engine's
own stdin/stdout protocol (no server): phase A fills the parks (short conversations set aside as the next takes the
model), phase B is the pressure (the lanes' long prompts at once, each growing its K/V a take at a time; `HOG_GB`
joins the RAM cap once the lanes are reading, so the engine's pins fail and the relief fires on a big machine too).
`RAM_GB` caps the process in a systemd scope (`MemoryMax`, `LimitMEMLOCK=infinity`, like tools/card_tests/lowmem_sim.sh
- needs `sudo -n`); `VRAM_GB` leaves the engine that much VRAM (a `lowmem_holder.cu` process takes the rest, asked of
the card at run time). The verdict per run: every request answered (a DONE per rid), no refusal, no truncation; the
relief's lines counted ("KV priority", "parked conversation goes to the folder", "RAM expert tier gives") against the
old line ("no pinned page for a granule - the take stops"). Exit 0 when every run's requests answered with no refusal
and no truncation.

For the manager to run on real cards (this worktree has no GPU and ran none):
- **Low memory, the plan's shape:** a rig where the minimum fits - 1M context (`--max-context 1048576`, the script's
  fixed value) + 2-4 conversations (`LANES`), `RAM_GB` sized so the engine's pins come under pressure (`HOG_GB` to
  force it), `PROMPT_TOKENS` up to 1048576 for the whole context. Expect: the relief's lines where the old code
  stopped the take; NO refusal, NO truncated answer; the off arm showing the old behaviour (the bug).
- **Paul's P40-style rig (24 GB VRAM / 31 GB RAM) at `--parallel 2`:** two long agent conversations - ds4's analog of
  QFN's P40 evidence. Expect: admission succeeds, the answer whole, the relief's log lines under pressure.

---

## Tests run and results

- **Build (the only verification possible here - no GPU, no GPU runs):** full CUDA sm_75 engine build into
  `scratch/build-kvp` (`cmake -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_BUILD_TESTS=OFF`, then
  `--target maya-ds4 -j 24`, nice -n 19; logs `scratch/kvp-ds4/{configure,build,build2,build3}.log`). Result:
  **PASS** - `ds4_main.cpp` and `ds4_model.cu` compile with no new warnings (the build's only warnings are the
  pre-existing `#177-D` unused-function notes in ds4_kernels.cu and src/core/weights.cpp's format notes, none in the
  edited ranges), the engine links to `scratch/build-kvp/saguaro-ds4` (56 MB). One real compile error was found and
  fixed on the way (the first attempt called the store's private `shrink`; the fix is the public locked `relieve()`
  above). The engine binary was built, never run.
- **No CPU test module was named by the plan for this change,** so none was run (the run brief's rule). The build is
  the compile-level proof, as QFN's kv-priority report's was.
- **Syntax checks:** `bash -n scratch/kvp-ds4/run.sh` clean; the embedded driver `py_compile` clean.

## CPU tests left to the manager (the modules that read what changed; none plan-named, none run)

- `tests/ds4_store_test.cpp` (ExpertStore - the new `chunk_bytes()` / `relieve()`; the store's behaviour itself
  untouched), `tests/ds4_slots_test.cpp` (SlotTable - the hook uses its API; the table itself untouched),
  `tests/ds4_elastic_test.cpp` (the elastic arithmetic - untouched), and the serve-protocol / setup tests that read
  ds4_main.cpp's lines (the hook's two NOTE strings are new stdout lines under the slots' existing NOTE channel).

## GPU tests left to the manager

1. `scratch/kvp-ds4/run.sh` on a low-memory rig (the plan's shape): 1M context + 2-4 conversations, the relief's
   lines under pressure, no refusal / no truncation in the on arm; the off arm showing the old stop-and-refuse.
2. A P40-style rig at `--parallel 2` with two long agent conversations: admission succeeds, the answer whole.
3. The switch-off byte-identity on a card: `SAGUARO_DS4_KV_PRIORITY=0` behaves exactly as the base engine (the run
   script's off arm).
4. The CPU tests above (the plan named none; the manager's call).
5. ERNIE-5.5 on the same rig (the shared engine): the relief's lines and no refusal under the same pressure.

## Open questions

1. **The RAM question and the K/V host RAM:** `ds4_ram_question` (saguaro.py:8627) sizes the copy tier from
   `spill = need - vram` without reserving the K/V host RAM at the configured context x conversations (it receives
   neither ctx nor par). QFN's step-3 analog said the setup should "stop recommending a tier size that starves the
   configured K/V"; with the runtime relief in place the starved case is a speed penalty, not a refusal. Should the
   question subtract the K/V host RAM (a signature + caller + config change, with the setup tests to re-pin)?
2. **The copy tier has no runtime give-back:** `SAGUARO_DS4_COPY_GB`'s copies (ram_part) are sized at load
   (`DS4_WARM_CAP_GB` caps them); the relief gives back from the `--ssd-cache` store - the tier with a give-back
   rule. Should the copy tier get one (freeing a copy slot -> the expert computes from the file), or is the store +
   page cache enough?
3. **The drafter:** the plan lists "drafter caches"; ds4's DSpark blocks stay whole at runtime (small; el_layers_ok's
   note), so the walk has nothing to take from them - `--dspark off/none` is load-time only. Fine as documented, or
   should a runtime drafter give-back exist for the big packs?
4. **`el_ram_ready`'s halloc failure** (ds4_model.cu:11249, "no pinned RAM for its taken experts - they compute from
   the file") is not a refusal site (the take proceeds, slower) and was left alone - should the relief also feed it
   (a speed lever for the taken experts)?
5. **The multi path's idle-conversation order** (ds4_main.cpp:2791-2819: idle past the hold before the take, any
   idle after) is GLM's order and was left as it is. The plan's "parked conversations dropped first under pressure"
   was read as the slot table's RAM parks (the relief's first step), not the pool's idle lanes - if Ken meant the
   lanes too, the reorder is a small change in `el_room`.
6. **The SETTINGS.md row:** `SAGUARO_DS4_KV_PRIORITY` deserves a row in docs/SETTINGS.md's switch table (the house
   way for new switches); the plan named no doc and no test module could be run to verify a pin, so it is left to
   the next docs sweep.

## Notes on process

- Commits are named-path (`git add src/ds4/ds4_main.cpp src/ds4/ds4_model.cu src/ds4/ds4_model.hpp
  src/ds4/ds4_store.hpp`), no attribution lines (no Co-Authored-By / Claude-Session / Assisted-by).
- `scratch/` is not committed except `run.sh` (force-added past the gitignore's `scratch/`, the house way the port
  branches set so the manager's card runner collects it); the build dir, the logs and `inventory.md` stay untracked.
- This REPORT is committed per the task instruction ("write ./REPORT-kvp-ds4.md ... and commit it"), force-added
  past the shared `info/exclude` that names `REPORT-*.md` (and REPORT-kvp-ds4.md itself) - the house way; the plan's
  "never commit REPORT/PLAN files" is read as covering the PLAN and intermediate scratch reports, with the final task
  REPORT force-added (the precedence the sibling reports recorded). The PLAN stays uncommitted.
- No GPU runs (per the constraints): no CUDA/HIP test binary, no engine, no nvidia-smi load - the engine was built
  (nvcc compiles, no device touched) and the card script is for the manager. No path outside the worktree read,
  listed or written; the design sources (REPORT-kv-priority.md, 4fa3018e2) were read from this repo's git history.
- serve/qfn_engine.py untouched (the generated-file rule is moot: the ds4 engine is src/ds4, built directly, and no
  engines/qfn or serve/ file changed). VERSION/CHANGELOG/NOTICE untouched (the release process owns them).
- No sub-agents; every step done in one session, one request at a time.