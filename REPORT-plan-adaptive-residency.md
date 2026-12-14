# REPORT-plan-adaptive-residency - basalt #2544 "adaptive RAM expert residency" read; design for us

Task: PLAN-plan-adaptive-residency.md (1.3.10 follow-up, Ken 12-14). **DESIGN ONLY - no code changed.** Base:
saguaro/q1-int-1310a line at bb4060d8ad (the review tip of the integration this plan follows). Scope: only the
FIRST item of the cited excerpt - basalt #2544, "adaptive RAM expert residency with automatic reclamation and idle
refill" (scratch/prev-up-sweep-1213b.md:366-370). No GPU touched: no CUDA/HIP binary built or run, no engine run,
no nvidia-smi. No tests run: the plan names none and the task is design-only (the test modules an implementation
would run are listed in §7 for the manager). No sub-agents; no questions asked; relative paths only; no cd; no
git stash; no git add -A; scratch files under scratch/; serve/qfn_engine.py never touched (the rule was moot -
this task writes no code, and engines/qfn/serve/ + tools/saguaro/extract_qfn_engine.py do not exist in this tree,
as the repin-off-batch review already verified).

Source recovery disclosed (the house way, cf. the ssd-writer-park report ba85bb086c): the plan's cited report sits
outside this worktree (/data/llm/saguaro-q1-up-sweep-1213b/), so it was NOT read from that path - it was recovered
from this repo's history (git show 71f05ad696:REPORT-up-sweep-1213b.md) into scratch/prev-up-sweep-1213b.md (658
lines; its line 366 is the #2544 entry the plan cites, so the recovery is the cited version) and read there. The
upstream PR was read with `gh api` (authenticated, read-only): metadata + the full 806-line diff into
scratch/pr2544.diff. Nothing outside the worktree was read, listed or written.

## 0. Verdict in one paragraph

The question the deferral parked - "the cache never evicts, because eviction policy is a measured question"
(engines/qfn/include/strata/core/expert_cache.hpp:173) - has ALREADY been answered and shipped in this tree, twice
over: for the VRAM tier by the adaptive swap tier (decayed-LFU swaps, default-on in serve), and for the RAM tier
by PLAN-p125y's give-way + PLAN-repin-off-batch's take-back + PLAN-bl31's staged pressure ladder - which together
ARE "automatic reclamation and idle refill" for the expert RAM tier, with two lessons upstream does not have (the
host-answered check after the mortar 68 GiB give-never-coming card run, and the host-size-aware free floor after
the P40 32 GB decode -40 % over-give). What #2544 genuinely adds for us is narrower than the title suggests:
(1) idle GROWTH of the RAM tier beyond its load-time size toward the budget, (2) block-granular reclaim of the
ranked set without unpinned-whole-arena surgery, (3) retreat DURING a prompt read at chunk boundaries (ours can
only retreat when the engine is fully quiet - a 100K+ agent prompt read holds pressure for minutes we cannot
act on), and (4) minor admission-time hooks. And its own eligibility gates exclude exactly the shapes our fleet
runs (it disables itself under layer split, peer devices, vram-elastic and batch > 1 - our T4 x4 splits layers and
mortar runs batch 16). Recommendation: adapt the CONCEPT on our existing machinery (boundary retreat first, idle
growth second, block regions only if the card runs impede), do not port the PR. Cost if scoped: ~20 h for the
boundary retreat, ~24 h for the idle growth, 40-60 h for block regions (deferred). Expected steady-state decode
gain on every card: none (this is a resilience/tail-latency feature; upstream's own A/B is noise-level and its raw
output was never supplied). The proof is a pressure-injection card test, listed per card in §7.

## 1. What upstream does (basalt #2544, read 12-14 via gh api)

PR jesdga95/basalt#2544, "qwen4exp: adaptive RAM expert residency with automatic reclamation and idle refill",
OPEN, unmerged, created 2026-12-13T07:44Z, last updated 2026-12-14T17:46Z (after the sweep's window - the sweep
saw the §2.5 cluster as discussion-only in-window), author
quanrennsxsb, head feature/adaptive-ram-experts @ 198954ce2e, base main @ 055e5ea9bc. 19 files, ~+350/-32.
Opt-in through the EXISTING resident serving mode (`--serve --resident-experts --resident-pin`) - no new CLI flag,
no numerics change. Related reports: #2166, #1937, #1908 (the family: requests stalling at the RAM guard because
the pinned expert tier kept its load-time size while another application took host memory).

**The problem it solves.** The resident RAM tier (the pinned host copy of the experts the CPU computes, the
complement of the VRAM cache) was sized and populated at load time and never yielded its pinned experts under
LATER host-memory pressure. A co-tenant eating RAM could stop a request at the RAM guard even though ranked
experts could be returned to the mapped expert file and reloaded later.

**The mechanism, in the PR's own shapes:**

- `include/basalt/core/resident_blocks.hpp` (new, pure arithmetic): `block = 256 MiB`;
  `can_finish_chunk(free, hard, held, elapsed_ms)` - a prefill grace: let a chunk finish when free is under the
  guard but >= hard/2, enough has been held, and the chunk has run < 4000 ms; `next_boundary(starts, first)` -
  the largest group of blob starts fitting one block, NEVER splitting a variable-sized blob; `retreat(available,
  reserve, held)` - start shedding BEFORE admission hits the guard, leaving one block of hysteresis, target =
  min(held, reserve + 2*block - available); `growth(available, reserve, cap, used)` - idle refill of at most one
  block per tick, only when used < cap and available >= reserve + 4*block; `detach(offsets, base, bytes, missing)`
  - invalidate the CURRENT owners' offsets in a shed block (the comment: offsets move between experts during
  adaptive swaps, so invalidate current owners, not the startup ones).
- `FileExpertSource` (expert_source_complement.cpp / expert_source_homes.cpp): a new `reclaimable` flag on
  `plan_cache_complement` makes the configured budget a CEILING (`pack_room = min(budget, room)`) and caps the
  startup fill at `min(budget, room_avail)` - "leave room for warm-up and grow after the engine is idle"; the
  ranked (profile-ordered) experts are laid out after the swap space and cut into independently releasable
  <= 256 MiB `HomeRegion`s (`elastic_top_up = true`), EACH its own `cudaHostAlloc(Mapped|Portable)` + device
   alias, so a region can be detached without unpinning the whole arena and without splitting a blob; experts that
  do not fit a pinnable region stay on the mapped file (the startup line reports blocks / pinned / swap space /
  "left on file"). `top_up(rank, skip, pin, count, max_bytes)` gains a bounded mode: one region per call,
  hottest-first, reserve = the guard (not the load-time plan reserve), margin capped at 1 GiB, room also bounded
  by total available; refills append as new elastic homes. `shed_top_up(target)` detaches elastic regions from
  the tail (offsets -> kNoComplement, experts fall back to the mapped file), then frees their pinned memory -
  the caller must have drained all host readers, GPU transfers and swaps first. `pinned_bytes()` /
  `resident_bytes()` count the elastic bytes.
- Engine (serve/memory.cpp, engine.hpp): `Engine::retreat_resident(phase, in_prompt)` - engine-thread only;
  eligible only on single-GPU serve with `resident_budget && resident_pin`, NO layer-split stages, NO peer, NO
  vram-elastic, `batch <= 1`, no batch job, and elastic bytes held; in a prompt it runs only at a chunk boundary
  with the copy issuer joined and no active loan / pending swap; otherwise `drain_resident_users()` (finish loan
  returns, `ver.wait_commit`, no lent parts, `apply_pending`, xq drained) + `cudaDeviceSynchronize()`; then
  `shed_top_up`, re-arm the RAM watch, `ram_guard_refresh()`, log "RAM -> file: ... MiB (phase)". `init_memory`
  becomes dual-purpose: at startup as before; on later IDLE ticks it retreats when free < reserve + block, else
  tops up within `growth()`'s limit with a 1 s cooldown (3 s when free is within 2 GiB of the threshold), after
  draining users and syncing the device.
- Hooks (the "idle tick" and the admission): `ModelSession::wants_ram_ticks()` / `maintain_ram(bool idle)`
  virtuals; `SessionRuntime` forwards them only for a single session; `Session::maintain_ram` wraps the work in
  `reading_claims.reclaim_if_no_read` (idle -> `init_memory` refill, busy -> `retreat_resident("decode/admission")`);
  `Runtime::dispatch`'s idle loop becomes `next_idle_line(1000 ms)` + `maintain_ram(true)` - a newly arrived
  request is checked FIRST (the timeout returns when a line came); `between_requests` calls `maintain_ram(false)`
  on every GEN (retreat at admission, before the new prompt); `Runtime::shed_if_low` retreats before the
  guard-drop parking logic; `Prefill::Run::execute` gains `resident_boundary` - called before the first chunk and
  after each COMPLETED chunk with the copy issuer joined - and `slot_read` arms it with `retreat_resident("prefill",
  true)` under the same eligibility; `read_windows` retreats at a window start when the RAM guard is not Ok
  ("short prefill").
- Platform: `ram_guard_refresh()` - re-judge the guard level after a synchronous release of pinned pages.
- Tests: `file_expert_source_test.cpp` gains `test_resident_retreat` - pure arithmetic checks (retreat target and
  hysteresis, the chunk grace's three bounds, growth's threshold/budget/dead-band, next_boundary never splitting a
  blob) plus a CUDA roundtrip (startup pin with memcmp, shed -> mapped-file fallback with memcmp, three
  release/refill cycles); `platform_memory_test` PASS. Maintainer's local bench (475 W, Qwen4-35B-A3B-MXFP8,
  `basalt-bench -t conv,prose -p 16384 -r 1 --seed 1`, baseline 055e5ea9bc vs candidate 198954ce2e): pp16384
  17,139 -> 17,051 (-0.5 %), tg conv 441 -> 413 (-6.3 %), tg prose 352 -> 358 (+1.7 %); the PR itself notes the
  raw output and the ABBA run-order values were NOT supplied, and the quality suite was not run. Read it as:
  a resilience feature whose steady-state cost is noise-level (the -6.3 % conv row unexplained, raw absent).

**The family, per the cited sweep (scratch/prev-up-sweep-1213b.md:366-382, :649):** #2544 is the concrete design
answer the eviction deferral waited for; its neighbours are #2511/#2553 (cross-slot prefix sharing), #2448/#2509
(wider verify, spec policy on batch rounds), #1608/#1611 (the vram-elastic arbiters - SLEEP/WAKE, the unbacked
tail unmapped, a start waiting for free VRAM to settle - the twins of our #533 shrink/grow and park lines). All
are basalt's experimental qwen4exp engine under the MIT licence, all open PRs, updated in-window by discussion
only. The sweep's own open question 6 (:649) asked whether to read the design now or hold it until eviction work
is scoped - this report is that read, taken now.

## 2. What we already have (file:line, all verified at bb4060d8ad in this tree)

### 2.1 The eviction question itself was answered for the VRAM tier - and shipped default-on

The deferral comment the plan cites is `engines/qfn/include/strata/core/expert_cache.hpp:172-175`: `admit`
"never evicts, because eviction policy is a measured question (R4.1's LFU-decay vs LRU sweep) and a placeholder
policy would set the hit rate that everything downstream is then sized against." The measurement happened and the
answer shipped: the **adaptive tier** swaps the most-routed missing experts into the VRAM tier in place of the
least-routed residents, on DECAYED routing counts - the LFU-decay arm of R4.1, won:

- knobs and defaults: `--adapt-every 4` (a round every 4 verify rounds; 0 = static residency),
  `--adapt-swaps 96`, `--adapt-decay 0.7` (the counts multiplied by this after each round - LFU decay),
  `--adapt-min-gain 1.5` (swap in only when the decayed count beats the victim's by more than this),
  `engines/qfn/src/program/generate.cpp:963-975`, `:1005`; the per-card warm-up interval `:4293-4301`.
- the rounds: the serve tier `generate.cpp:14817` (candidate/victim per layer, gain-sorted, capped, exchange
  buffers, `resident_stage_swaps` for layer splits `:608-676`), the non-serve tier `:30031` ("the VRAM tier
  follows the conversation... Copies run between rounds, when the GPU is idle"), the ADAPT round log `:30121`;
  `--adapt-async 1`'s four-step tier on a helper thread `:974-976`, `:14985+` ("Not bit-exact run to run" -
  the disclosed class), `SAGUARO_ADAPT_OVERLAP`'s landing agate, `SAGUARO_ADAPT_EVICT_SYNC`, `SAGUARO_DMA_BATCH`
  (F12), the pinned-blob pages and the file-arena prefetch beside every swap.
- the supporting machinery: per-layer admission (R4.2g, `expert_cache.hpp:184-203` - the global arrival-order
  counter handed the whole cache to two layers, 2.97 % hit; per-layer ranges are worth 21.4-70.4 % per
  `Memory/cache_allocation.py`); the #9449 auto cap (`expert_cache.hpp:82-95`); the #477 heat counting and
  profile save/load (`expert_cache.hpp:58-74`, `rank_learned_profile`, `write_expert_profile`,
  `generate.cpp:14963-14977` - heat accumulates the decayed counts, `--expert-profile-save` writes what the tier
  learned); the #533 vram-elastic shrink/grow (`expert_cache.hpp:133-167` - the RAM homes for the slots a
  shrinking cache gives up are the same `FileExpertSource` homes machinery basalt's #1608/#1611 arbitrate).

So the "measured question" the deferral named is measured, answered (LFU-decay with a min-gain threshold beat
the alternatives by having shipped), and running. What #2544 answers that is STILL open for us is not VRAM-tier
eviction - it is the RAM tier's residency under host pressure, §2.2.

### 2.2 The RAM tier's reclamation + idle refill already exist - three times over

- **PLAN-p125y, the give-way order** (`engines/qfn/include/strata/core/ram_giveback_policy.hpp:1-14`): under host
  RAM pressure (1) the expert RAM tier gives back its COLDEST experts first - unpinned and freed, in steps, down
  to a floor (`SAGUARO_EXPERT_TIER_FLOOR_GIB`, default 0 = give until the pressure clears; step
  `SAGUARO_EXPERT_TIER_STEP_GIB` 8 GiB; the PCIe registration included, unregistered first when the engine is
  idle) - and only (2) the remaining shortfall releases parked conversations, never an unsaved one while a
  session folder exists; (3) when RAM is calm the tier GROWS BACK: the hottest trimmed experts re-read,
  rate-limited (`SAGUARO_EXPERT_TIER_TAKE_GIB` 4 GiB/round, `SAGUARO_EXPERT_TIER_TAKE_S` 10 s), never while under
  pressure. Pure policy + the serve loop's execution: wiring `generate.cpp:12711-12742`, `park_tick`
  `:23574`, the tier's give `:23733-23775` (the log line "expert RAM tier gives back ... the parked conversations
  keep their room"), the calm take-back ask `:23700-23721`. Two hard-won guards upstream does not have: the
  **host-answered check** (`give_was_answered`, ram_giveback_policy.hpp:55+; `gb_fake` in park_tick
  `:23680-23700`) - the mortar card run of 2026-11-29 counted 68 GiB "given back" across 15 rounds while
  `available` never moved (MADV_DONTNEED is a request, not a promise), stripping the tier to zero and dropping
  decode 28.8 -> 4.2 tok/s on file reads; two unanswered rounds stop asking for the storm - and the
  **host-size-aware floor**: `SAGUARO_PARK_FREE_MIB` = min(16 GiB, host RAM/8) after a fixed 16 GiB made a 32 GB
  Tesla P40 host give its whole tier away right after the load (decode -40 %; CHANGELOG "Small machines" section,
  ~:1330-1345).
- **PLAN-repin-off-batch, the take-back off the serve thread** (1.3.5): the re-pin runs on the tier's OWN
  background thread ("saguaro-repin"), in `SAGUARO_REPIN_STEP_MIB` (64 MiB) steps with per-expert cancel
  (`engines/qfn/src/core/expert_source.cpp:3809` `restore_resident`, `:3892` `take_back_request`, `:3910`
  `take_back_cancel`, `:3917` `take_back_worker`, `:3959` `take_back_stop`; joined before the arena and mapping
  go `:1560`); the trimmed places are remembered cold-to-hot (`complement_trims_`, `:3621-3624`) so a restore
  walks the list from the back and re-reads the HOTTEST first; the registration is retried once the tier has
  grown back (`re_register_prefix`, `:3754`, `:3879`). The cause it fixed is the stall this design must never
  repeat: a synchronous 587-expert / 1.15 GiB re-read on the serve thread, "stall 2676 ms: park tick" with a slot
  answering.
- **PLAN-bl31, the staged ladder** (`engines/qfn/include/strata/core/host_pressure.hpp:1-25` the shape, `:47-56`
  the bars; the 1 Hz monitor `generate.cpp:15926-15985`; `ram_pressure_tick` `:23484-23573`): stage 1 the
  conversation cache holds its growth, 2 the oldest on-disk park leaves RAM, 3 the PLE row cache shrinks, 4 the
  expert RAM tier returns its LENT slots - and stage 4's floor is the copy's BASE bytes
  (`resident_base_bytes`, `expert_source.hpp:783-789`): "never the experts the setup ranked resident"
  (`generate.cpp:23537-23565`). Sensed from /proc/pressure/memory some avg10 > 10, MemAvailable < 2 GiB, or
  pswpin rising >= 256 pages/sample (the 12-07 incident's single swapped-in page is noise); one stage per
  pressure sample, one back per 30 s of calm; `SAGUARO_RAM_PRESSURE` on by default (docs/SETTINGS.md:2402); the
  stage exported as `INFO ram_pressure_stage=` -> /metrics `saguaro_ram_pressure_stage`
  (serve/server.py:6724-6731; the INFO parsing is generic in serve/qfn_engine.py - serve/test_park_budget.py:94-97
  pins it).
- **The give-way's own safety, already built** (`engines/qfn/src/core/expert_source.cpp:3567`
  `relieve_ram_floor`): two-phase trim (the offset flip is a release store the lock-free readers race with;
  working-set locks undone first; the grace window; only then MADV_DONTNEED - "so no CPU reader can ever see
  zero-filled expert weights"), the P124e r2/r3 findings baked in (the snapshot under `complement_mu_`, the lock
  scope literally phase 1), the refusals that matter here: a `cudaHostAlloc` arena the driver holds whole is
  refused unless registered (`:3573-3574`), a non-page-aligned arena is refused, Windows is a no-op
  (`:3576-3578`). The decode path's read is lock-free through the same offsets: `blob` -> `resident_blob` ->
  `cache_complement_blob_or_fallback` (`:247`), so a trimmed expert's next read falls through to the mapped file
  with no query and no lock.
- **The load-time sizing already credits the other consumers** - upstream's "leave room for warm-up" problem is
  partly pre-answered: `pin_cache_complement` takes the bl30 host-RAM plan's OTHER wants (the PLE row cache, the
  conversation cache, the pinned extras - `expert_source.hpp:745-751`) and the #467/`kResidentWhatFits` and
  PLAN-qfn-ram-tier-overcommit `kv_bytes` credit (`:748-757`); the call site `generate.cpp:11007-11016`, the
  budget sizing `:7676-7711` (the cap against the host's real RAM), the setup's auto path `:7730-7749`.

### 2.3 The read path already reacts to RAM pressure - and has the per-chunk hook

- **P125j ReadPause** (`generate.cpp:12647-12659`, the resume logic `:26120-26160`; the prompt path's record
  `engines/qfn/include/strata/prefill/prefill.hpp:405-431`): a read interrupted under RAM pressure PAUSES between
  two layers of a chunk; a paused read is never dropped and never written while its pause is live - "its rows ride
  through RAM pressure through any number of pauses" (CHANGELOG 1.1.88) - and a resumed read inside its newest
  paused chunk runs that chunk's layers from the saved layer with its own per-layer state (the 60 s freeze fix).
  A pause does NOT open the tier's quiet guard, though: `in_prompt_read` / `adm_active` stay set for the whole
  read (`:23239-23240`, cleared only when the read ends, `:23272`), so neither p125y's give-way nor bl31's stage 4
  runs during any prompt read - pause included. The only relief that runs DURING a read is the K/V-grow relief
  (`relieve_ram`, `expert_source.cpp:3557`, from the failed `qsa_host_grow` handler, `generate.cpp:8243`,
  `:17468`) - driven by the K/V's own growth, not by host pressure. What the pause is for is the read's rows
  surviving the park machinery, not shedding the tier. What is missing is upstream's shape: a proactive shed at a
  chunk boundary WHILE the read continues, and the pause fires on an interruption, not on pressure rising.
- **The per-chunk hook exists**: `stop_at_chunk` (`prefill.hpp:429-433`) - "checked before every chunk but the
  first" - is the natural twin of upstream's `resident_boundary` (a retreat ask at the same point, under the
  issuer-joined condition).
- The idle wait loop's shape is already upstream's: the no-line branch waits on `in_cv` with a 1-second timeout
  and runs `eidle_tick` / `park_tick` / `turn_tick` / `kv_verify_tick` every pass (`generate.cpp:24244-24260`) -
  the twin of basalt's `next_idle_line(1000)` + `maintain_ram(true)` idle tick, and the place an idle top-up ask
  would ride (its calm branch `:23700-23721` is exactly upstream's "refill at most one bounded region per idle
  tick, checking for a newly arrived request first" - the ask is non-blocking and refused while a round runs).

### 2.4 The elastic-idle machinery on the VRAM side (the family this design joins)

`idle_reclaim.hpp` (qe1: an idle --batch slot gives its VRAM back after a fast wait under pressure - another
conversation decoding and some card's cache under 90 % of its slots; qe4: the park bar drops to
`SAGUARO_VRAM_GIVEWAY_PARK_S` while a card is under its trigger with its cache at its floor; the unit test
`engines/qfn/src/program/idle_reclaim_test.cpp`), `slot_idle.hpp` (when an idle stretch starts over),
`eidle_tick` (`generate.cpp:23929`), the VRAM give-way with its band-as-hysteresis and its take-back - "what was
given comes back" (SETTINGS.md:2369, the qe4 report) - and the idle cache refill inside eidle_tick ("nobody is
answering: ... the cache refills", `:23980`). The RAM tier's top-up would be the same shape one tier down.

### 2.5 Metal already has its own give-back / grow-back

`engines/qfn/metal/src/engine/window.cpp:235-237`, `:3295-3335`: `mem_pressure_level()` reads macOS's
`kern.memorystatus_vm_pressure_level` at most every 0.5 s (`SAGUARO_METAL_PRESSURE=0` never), and `pressure_tick`
- shared-machine mode, 1.3.4 - gives the streamed expert arena back at warn (1.5 GB) / critical (half of it), at
  most every 2 s, BETWEEN WINDOWS ONLY, and grows it back (`arena_regrow`) once the pressure has been normal 10 s.
Unified memory means there is no cudaHostAlloc RAM tier to reclaim; the streamed arena IS the tier. Upstream's PR
has no Metal path at all (every allocation call is cudaHostAlloc / cudaHostGetDevicePointer).

### 2.6 The genuine gaps - what #2544 would add for us

- **G1 - idle growth beyond the load-time size.** Our tier is capped at `tier_target_bytes` (the load-time
  size, `expert_source.hpp:951`); the take-back restores only what was trimmed (`restore_resident` walks
  `complement_trims_`, bounded by the target). Upstream grows the tier TOWARD `resident_budget` on idle ticks
  after startup buffers are gone. Our load sizing is already credit-aware (§2.2), so the slack is smaller than
  upstream's - but a run whose K/V host copies grow (`qsa_kv_host_bytes`, the overcommit credit's own term) or
  whose load-time reading was depressed has no path back UP beyond the trims.
- **G2 - block-granular reclaim of the ranked set.** Our pinned complement is ONE `cudaHostAlloc`: relief refuses
  it unregistered (`expert_source.cpp:3573-3574`) and p125y's `allow_unpin` unpins the whole registered prefix
  (the re-register tail's per-step retry is the repin review's N4). Upstream sheds <= 256 MiB regions
  independently and the rest stays pinned - no whole-prefix churn. Porting this to us means re-cutting the arena
  layout against `complement_offsets_`, the registration prefix (the PCIe-read share), the exchange buffers,
  `resident_base_bytes` and the verify path - the expensive part of the PR.
- **G3 - retreat DURING a prompt read.** Our tier give-way (both p125y `:23740-23741` and bl31 stage 4
  `:23543-23544`) waits for FULL quiet: `!conc_serving && !in_prompt_read && !share_live && cy_held_n == 0 &&
  !adm_active && !pipe_inflight()`. A 100K+ token agent prompt read on a small-RAM box (the community P40's 31 GB;
  the T4 boxes' 126K-token reads) holds `in_prompt_read` for MINUTES while host pressure rises and the tier
  cannot give a byte - the only relief that runs during a read is the K/V-grow relief on a failed pin
  (`generate.cpp:8243`), driven by the K/V's growth, not by host pressure, and the P125j pause protects the
  read's rows from the park machinery without opening the guard (§2.3).
  Upstream sheds at chunk boundaries WHILE the read continues (issuer joined), with the `can_finish_chunk` grace
  and the short-prefill window-start retreat.
- **G4 - admission-time proactive shed** (`maintain_ram(false)` at GEN / `shed_if_low`): marginal for us -
  p125y runs at 1 Hz and its `pressure_need` credits our own pinned tier (p124a), so admission rarely meets a
  guard the tick would not have answered within a second. Skip.
- **G5 - `can_finish_chunk` bounded grace** (let a chunk finish under mild pressure: free >= hard/2, held >=
  hard - free, elapsed < 4 s): pairs with G3; our grace-window constants are already measured (the 250 ms relief
  window, P124e r3), upstream's 4000 ms is their chunk time.
- **G6 - `ram_guard_refresh`**: minor - our next-sample re-measure + the answered-check cover the shape (a give
  is only believed when the host shows the RAM next tick). Skip.

## 3. The design for us

**Do not port the PR** (§0: its gates exclude our fleet's shapes; our machinery is ahead on the guards; nothing
is copied, so no NOTICE question arises). Adapt the concept on what exists, in two scoped pieces:

### 3.1 Piece 1 - the prefill-boundary retreat (G3 + G5), ~20 h

The agent-workload win: a long prompt read survives a co-tenant RAM storm instead of stalling at the guard or
pausing repeatedly.

- **Files**: `engines/qfn/include/strata/prefill/prefill.hpp` - a `resident_boundary` callback beside
  `stop_at_chunk` (`:429-433`), invoked before the first chunk and after each completed chunk with the copy
  issuer joined (the PR's exact hook point, `Prefill::Run::execute`); `engines/qfn/src/program/generate.cpp` -
  arm it in the read path under the eligibility guards, and a `retreat_resident`-shaped lambda beside
  `ram_pressure_tick` (`:23484`) that asks the tier at a boundary; `engines/qfn/src/core/expert_source.cpp` - a
  boundary entry beside `relieve_ram_floor` (`:3567`) that keeps the two-phase trim and the grace window but
  takes its floor from the pressure severity (mild: `resident_base_bytes`, the stage-4 floor - the ranked set
  safe; severe: the p125y floor, `allow_unpin` as today) and runs the shed on the EXISTING "saguaro-repin"
  worker via a new ask beside `take_back_request` (`:3892`) - one ask source (the serve thread), one worker, the
  repin review's single-caller topology unchanged, no new thread, no device sync on the read's critical path
  (the worker's per-expert mlock/madvise pattern already lives outside locks).
- **Pure policy first**: `retreat_target(available, floor, held)` - upstream's `retreat()` shape (start before
  the guard, one block of hysteresis) with OUR floor rule (the `SAGUARO_PARK_FREE_MIB` min(16 GiB, RAM/8)
  arithmetic, not a constant) and our answered-check (`gb_fake` applies to boundary sheds too: a shed that frees
  nothing stops being asked for the storm); a `can_finish_chunk`-shaped grace only if the card runs show chunk
  completions racing the sheds (G5 deferred by default). Unit-tested in the existing `giveback_policy_test.cpp`
  module (CMake `engines/qfn/CMakeLists.txt:233-235`) - the house pattern (pure header, CPU test beside it).
- **Switches**: one new env, `SAGUARO_RAM_BOUNDARY_RETREAT`, default OFF for the first ship (the house pattern
  for a new behavioural switch - cf. SAGUARO_Q8_ONE_COPY / SAGUARO_GRID_PAD / SAGUARO_SFX_SKIP all shipped
  default-off; bl31's default-on was a pressure RESPONSE that had already been card-run on mortar). Documented
  in docs/SETTINGS.md (the `tools/test_settings_doc.py` gate), regenerated into serve/env_switches.py via
  `tools/gen_env_switch_table.py`, classified in `tools/test_repeatable_switches.py` (the residency trajectory
  under pressure changes, the tokens do not - the classification question is §8 Q4).
- **Eligibility (ours, not upstream's)**: the tier movable (`srcp != &arena_src && src.complement_ready()`),
  the engine not mid-window (`!conc_serving && !pipe_inflight()` - the chunk boundary IS the quiet point for the
  read), `gb_fake < 2`, the worker not busy; layer splits and batch are NOT excluded (our p125y/bl31 already run
  under them; `resident_stage_swaps` `:608-676` already names the owning card per layer, and a boundary shed's
  copy-back reads the owning cache the same way).

### 3.2 Piece 2 - the idle top-up (G1), ~24 h

The recovery win: after a storm (or a load-time underfill), the tier grows back toward the budget during the
idle gaps between agent turns (tool execution gives seconds of idle; the idle wait loop `:24244-24260` and the
calm branch `:23700-23721` are already there).

- **Files**: `engines/qfn/src/core/expert_source.cpp` - a `top_up(rank, skip, pin, count, max_bytes)` beside
  the homes machinery, but on a SEPARATE growth arena, not re-cut regions (below); `engines/qfn/include/strata/
  core/expert_source.hpp` - the declaration + `elastic_top_up_bytes()`-shaped counters; `generate.cpp` - the ask
  in park_tick's calm branch beside the take-back (`:23711`), rate-limited by the same `SAGUARO_EXPERT_TIER_TAKE_S`
  and a growth cooldown (upstream's 1 s / 3 s shape), refused while pressure stands or any quiet guard fails;
  the rank order is what we already keep - the profile / heat order (`rank_learned_profile`, the heat
  accumulation `:14963-14977`).
- **The growth arena, the cheap shape**: NOT upstream's per-region cudaHostAlloc (physical pages commit at
  alloc; N regions = N eager allocations). One large mmap/malloc RESERVATION after the main arena, pages locked
  PER EXPERT on fill - the take-back's existing pattern (`:3826-3833`, one expert's mlock) - and madvised per
  expert on trim - the relief's existing pattern. Offsets publish under `complement_mu_` (the writers' set is
  known: commit_exchanges / commit_flip / install_resident - P124e r2 f3); the read path is UNCHANGED
  (`complement_offsets_` -> `resident_blob` -> file fallback, `:247`); the relief's coldest-end walk already
  sorts by offset, and the growth arena sits at the tail = the coldest end, so trims hit it first naturally;
  its trims join `complement_trims_` so the take-back restores them hottest-first with no new code. The
  registered prefix (the PCIe-read share) stays on the main arena - the growth bytes are never registered, so
  the boundary retreat's mild-pressure floor (`resident_base_bytes` + the growth arena) needs no unpin at all.
- **Ceiling**: `budget - tier_target_bytes` plus a new knob `SAGUARO_EXPERT_TIER_TOPUP_GIB` (the growth room
  above the load-time size; default 0 = off, piece 2 rides the same switch family); the pure `growth(available,
  reserve, cap, used)` twin (upstream's arithmetic, our floor rule) unit-tested beside it.
- **Observability**: one INFO line (`ram_tier_mib=` on change, the `park_pinned_mib` pattern `:23667`) ->
  the engine's facts -> a /metrics gauge in serve/server.py beside `saguaro_ram_pressure_stage`
  (`:6724-6731`); serve/qfn_engine.py needs NO edit (the INFO parsing is generic - serve/test_park_budget.py:94-97
  is the pattern its test extends).

### 3.3 Piece 3 - the block-granular regions (G2): DEFERRED, 40-60 h

Re-cut the ranked set into independently releasable regions (upstream's shape, or our growth-arena-per-shed
evolution) ONLY IF pieces 1-2's card runs impede on the unpin/re-register churn (the N4 retry tail, the
whole-prefix unpin at severe pressure). The arena layout, the registration prefix, the exchange buffers,
`resident_base_bytes` and the verify path all interact; this is a multi-day change with its own parity suite and
it buys granularity, not behaviour - pieces 1-2 already deliver the retreat/refill semantics.

### 3.4 How it fits the one shared decode step

The one shared decode step is the batched step every concurrent conversation's token rides - the verify windows
plus the CPU pool, `decode_turn` (`generate.cpp:19489`) -> `pump` -> the grouped windows; the CHANGELOG names it
("batched MTP draft passes ... inside the shared decode step", CHANGELOG.md:111). The design adds NO work inside
it, by construction:

- residency changes only move bytes between the RAM copy and the mapped file; the decode path's read is the
  existing lock-free `blob` -> `resident_blob` -> `cache_complement_blob_or_fallback` (`expert_source.cpp:247`),
  the offset flip a release store the readers race with safely inside the P124e grace window - a trimmed expert
  is a CPU-pool read from the file instead of from RAM, the same path a miss already takes;
- the sheds and the top-ups run at the step's BORDERS - chunk boundaries (the read's own quiet point), idle
  ticks, calm park ticks - on the source's own threads (the "saguaro-repin" worker for both directions), never
  on a window's stream and never with a device sync the step would wait on (the worker's copies ride the
  existing refill/exchange paths; the adaptive VRAM tier's swaps already interleave between windows at
  `:14817`'s rounds and are untouched - the RAM tier's backing is invisible to them: `blob_stable` /
  `prefetch` (`:5136`, `:2159`) resolve through the same offsets);
- the adaptive tier keeps its own contract: it swaps between the VRAM tier and the CPU pool; a top-up changes
  only whether the pool's read lands in RAM or on the file - the 16.2 ms-of-19 ms exposed CPU drain the cache
  exists to shrink (`expert_cache.hpp:3-7`) is bounded from below by the tier's live bytes, which pieces 1-2
  only ever grow (idle) or protect (the floors).

## 4. Risks

1. **Over-give churn - the P40 lesson.** A fixed floor stripped a 32 GB host's tier right after the load
   (decode -40 %, CHANGELOG "Small machines"). Every new shed path inherits: the host-size-aware floor
   (`SAGUARO_PARK_FREE_MIB`'s arithmetic), one-shed hysteresis (upstream's one-block; ours: the floor + the
   answered-check), and `gb_fake` - a shed that frees nothing stops being asked for the storm.
2. **The registered prefix.** Mild-pressure sheds must keep `allow_unpin = false` (lend-region + growth-arena
   bytes only); the whole-prefix unpin stays a severe-pressure-only, quiet-engine action exactly as p125y ships
   it. The growth arena is never registered - the PCIe-read share (the verify windows' direct reads) never moves.
3. **Windows.** `relieve_ram_floor` is a WIN32 no-op (`:3576-3578`; the VirtualLock-whole-arena problem) - both
   pieces are Linux/HIP-Linux only at first; the switch's docs say so, the Windows build just compiles.
4. **ROCm / old RDNA.** The HIP arm's complement is pageable (`pin = false`, `expert_source.hpp:730-731` - the
   ROCm measurements' shape); madvise trimming works on Linux, the growth arena uses the existing pin-refused
   fallback. The #884 history (2x RX 6900 XT hung after a long prompt with adaptive swaps + the MMQ path;
   `SAGUARO_HIP_ADAPT_KERNEL_COPY`, `generate.cpp:456-466`) warns that adaptive copy paths on old RDNA need the
   card run, not just the build - mortar's 9070 XT is in the test list (§7).
5. **Thread topology.** One ask source (the serve thread's park tick / read path), one worker (the repin
   precedent: the ask refused while busy, per-expert cancel, `close()` joins BEFORE the arena and mapping go
   `:1560` - the growth arena joins the same teardown). The repin review's N2 (a hypothetical concurrent close
   missing the join) stays unreachable for the same reason.
6. **Bit-exactness class.** Same bytes, different backing -> the same tokens; greedy parity holds whenever the
   tier is stable (the switch-unset / forced-logits pattern the sweeps use). What CAN differ run-to-run under
   pressure: the residency trajectory, hence the #477 profile-save content (`rank_learned_profile` puts current
   residents first) and the adaptive tier's own "not bit-exact run to run" class (`:974-976`). §8 Q4.
7. **Upstream's evidence is weak and its gates are narrow.** The PR is open and unmerged, its bench raw output
   was never supplied, the -6.3 % conv row is unexplained, and its eligibility (single GPU, no stages, no peer,
   no vram-elastic, batch <= 1) excludes mortar (batch 16) and the T4 x4 (layer split) - the two cards that
   would benefit most. Adapting the concept on our guards (§3.1) is the port that fits the fleet; a literal
   port would ship a feature our main shapes refuse to enable.
8. **Growth-arena bookkeeping.** The relief's coldest-end walk, `resident_base_bytes`, `tier_target_bytes`,
   `resident_expert_stats` and the STAT line's figures all count the copy's bytes - the growth arena must be
    counted in the LIVE figures (`resident_expert_stats` counts by live offsets, `expert_source.hpp:773-777`)
   and out of the registered-prefix arithmetic; the give-way's credit (`mem.own_pinned`, `:23632-23633`) follows
   the live bytes automatically (P125y's own rule).

## 5. Expected gain, per card, at 1-2 chats with agent workloads

Framing first, honestly: this is a RESILIENCE / tail-latency feature, not a speed feature. Upstream's own A/B is
noise-level (-0.5 % pp, -6.3 %/+1.7 % tg, raw absent). Steady-state decode (no pressure) on every card: flat,
within noise - the switch must measure byte-identical greedy tokens at rest (§7). The gains are in the tails an
agent workload actually lives in: long prompt reads (100K+ tokens, minutes of read on the small boxes), turns
that arrive after a co-tenant storm, and the idle gaps between agent tool calls.

- **T4 x4 (4x Tesla T4 16 GB, PCIe 3.0, 251 GB RAM; the 45.4 / 25.6 / 20.6 tok/s rows, docs/BENCHMARKS.md:27,
  :33-34; layer split, "the other experts from RAM")**: the RAM tier IS the decode path here (the expert bytes
  are 96 % exposed, `expert_cache.hpp:3-7`), and the box's 251 GB is shared with four cards' worth of host
  buffers. Expected: steady decode flat; (a) a 100K+ agent prompt read under an injected storm COMPLETES instead
  of stalling at the guard or pausing repeatedly (the boundary retreat - today's only mid-read relief is the
  K/V-grow relief on a failed pin, and the P125j pause only protects the read's rows); (b) after a storm the tier grows back toward budget during the tool-call gaps, so
  the post-storm turn's first tokens are RAM reads within seconds-to-tens-of-seconds instead of waiting the
  calm-tick + rate-limited take-back chain; (c) the layer-split shape keeps working (upstream's gates would have
  refused it). Magnitude: not a tok/s number - a "the request completes" number; the card test is
  pressure-injection (§7), not an A/B.
- **P40 (2x Tesla P40 24 GB, 200-256 GB RAM, every expert in VRAM, docs/BENCHMARKS.md:36-40; and the community
  single-P40 31 GB RAM box, :52, the 70.0 tok/s row)**: on the 2x box the RAM tier is near-empty (every expert
  in VRAM) - top-up and retreat are near-no-ops; expected gain ~0. The community boxes are the constituency: the
  2x box's GPU0 carries the 94K-token / ~28-minute document read (:43) that a boundary retreat protects, and the
  31 GB box runs the desktop beside the engine - and it is the 32 GB-host shape the -40 % over-give history came
  from, so the floor rule is non-negotiable there and the answered-check is what keeps a storm from stripping
  the tier. Small, but these are the boxes the feature is for.
- **RX 9070 XT (mortar, 32 GB, UD-Q4_K_XL at 1M, batch 16, docs/AMD_SAGUARO.md:14; the home PC a game can grow
  beside)**: the box bl31/p125y were built for - the 80 GiB-pinned ram-alert incident (W2), the 68 GiB
  give-never-coming card run, the 28.8 -> 4.2 tok/s file-read decode failure mode (now guarded). mortar runs
  batch 16 - upstream's gates exclude it; ours do not. Expected: steady decode flat (mortar's experts fit VRAM;
  the RAM tier holds the KV host copies and the overflow); after a game's storm, idle growth + the take-back
  restore the tier between agent turns (mortar idles between turns - the idle wait loop is the twin of
  upstream's idle ticks); 126K-token agent prompt reads survive the game eating RAM (the boundary retreat);
  stage-4 file-read decode windows become rarer because the tier recovers faster. The card run is the game
  stand-in (§7).
- **Metal (the Mac, unified memory)**: NO change expected and none proposed - there is no cudaHostAlloc tier to
  reclaim; the streamed arena's `pressure_tick` already gives back (warn 1.5 GB / critical half, >= 2 s apart,
  between windows only) and grows back (10 s of normal) - window.cpp:235-237, :3295-3335, §2.5. Upstream's PR is
  CUDA-only. No action; no test owed beyond "unchanged" (SAGUARO_METAL_PRESSURE=0 parity if the manager wants
  the note).

## 6. Cost in hours

- Piece 1 (boundary retreat, §3.1): pure policy + unit tests 4 h; the source's boundary entry + the worker ask
  6 h; the generate.cpp read-path hook + eligibility guards 6 h; SETTINGS.md / env_switches regen /
  test_repeatable_switches classification / docs 2 h; CPU test runs 2 h. **~20 h** (2.5 days with review).
- Piece 2 (idle top-up, §3.2): pure growth policy + tests 3 h; the growth arena (reservation + per-expert
  mlock/madvise reusing the take-back/relief patterns, the stats/credit bookkeeping) 10 h; the park_tick ask +
  rate/cooldown 4 h; the INFO line + /metrics gauge + the server.py/test_park_budget.py extension 2 h; docs /
  switches 2 h; CPU tests 3 h. **~24 h** (3 days).
- Piece 3 (block regions, §3.3): **40-60 h** + its own parity suite - deferred until pieces 1-2's card runs
  impede on the unpin/re-register churn.
- Card runs: the manager's (§7), not this task's - no GPU was touched here.

## 7. The card test that would prove it (for the manager - none run here)

The proof is PRESSURE INJECTION, not steady tok/s. Per card, arms A (the new switch at 0) vs B (=1), greedy
tokens byte-identical at rest in both arms (the switch-unset parity pattern), and:

1. **CPU-only first (this task ran none - the plan names none; an implementation runs these):**
   `giveback_policy_test` (extended with the retreat/growth twins), the new boundary/growth unit checks,
   `host_pressure_test` (unchanged, the ladder's regression), `take_back_test` (the worker's contract),
   `file_expert_source_test` (the shed/refill byte parity - upstream's `test_resident_retreat` shape: memcmp
   after release/refill cycles), `test_repeatable_switches`, `test_settings_doc`, `gen_env_switch_table.py
   --check`, `serve/test_park_budget.py` (extended for the new INFO line). All CPU, one at a time, the house way.
2. **T4 x4**: a 100K+ token agent-shaped prompt read (the reference rig's long-prompt shape) with a host-RAM
   hog (stress-ng --vm stepping into the floor mid-read, or a cgroup memory.max): count the read's pauses and
   its total wall time, A vs B; bar: B completes with fewer-or-equal pauses, no RAM_SHORT / EngineOutOfRam
   refusal, no "stall ... ms" line (the stall_gate shape, `tools/card_tests/stall_gate.sh` SLOTS=2 per the
   repin review); the tier's give/take-back/top-up log lines present and the answered-check never firing false.
3. **P40**: the same injection on the 31 GB community shape if reachable, else the 2x box with a lowered floor
   (`SAGUARO_PARK_FREE_MIB` per the host-size rule): bar: no tier strip to the floor while the host reads calm
   (the -40 % history does not repeat), decode flat under no pressure.
4. **RX 9070 XT (mortar)**: the game stand-in (a RAM hog to the pinned-incident scale + swap), then idle:
   measure the tier's recovery time to budget after the storm ends (the `ram_tier_mib` INFO line / the repin
   worker's lines), a 126K agent prompt read under the hog (boundary sheds running, the read completing), batch
   16 unchanged (the gates keep running under batch - unlike upstream's), greedy tokens byte-identical at rest.
5. **Builds**: the Windows build compiles (the WIN32 no-op documented); the HIP build (mortar's stack) compiles
   and the RDNA card run above passes; the CUDA builds on the T4/P40 boxes (the sm_61/CUDA 12.x note from the
   repin review applies to the P40).
6. **Metal**: nothing owed (no change); optionally the SAGUARO_METAL_PRESSURE=0 parity note.

## 8. Open questions (for the manager)

1. **Scope**: adapt the concept on our guards (§3, recommended - upstream's eligibility excludes the layer-split
   T4 x4 and mortar's batch 16, the two shapes that would benefit most), or hold until the PR merges/extends?
   It is open and unmerged (the sweep saw the §2.5 cluster discussion-only in-window), and its bench raw output
   was never supplied.
2. **The default**: `SAGUARO_RAM_BOUNDARY_RETREAT` off for the first ship (this report's recommendation - the
   house pattern for behavioural switches, and the P40 -40 % history argues for off-first on the small-RAM
    boxes), or on like bl31 (the pressure-response precedent - but bl31 was card-run on mortar before it shipped
   on)?
3. **Piece 3 (block regions)** only after pieces 1-2's card runs, as recommended? The impedance candidate is
   the unpin/re-register churn (the repin review's N4 tail).
4. **The #477 profile interaction**: a run under pressure ends with a different residency at
   `--expert-profile-save` time (`rank_learned_profile` puts current residents first - the heat counts are
   pressure-independent, the residency order is not). Is a pressure-distorted profile acceptable to save, or
   should the save note/refuse under stage >= 2?
5. **The grace constant**: adopt upstream's `can_finish_chunk` 4000 ms as-is, or derive from our chunk size /
   measured chunk time (our relief grace is already measured at 250 ms, P124e r3)? G5 is deferred by default
   either way.
6. **The cited sweep's own OQ6** (scratch/prev-up-sweep-1213b.md:649): this report answers "read it now" - the
   manager's call is whether pieces 1-2 get scoped as work items (the cost is §6; the card runs are §7).

## 9. What changed in this run, files, tests

- **Changed**: this report only (`REPORT-plan-adaptive-residency.md`, committed named-path force-added past the
  shared info/exclude that names it - line 1269 - the house way, cf. ba85bb086c and the sweep reports).
- **Scratch (uncommitted, gitignored)**: `scratch/prev-up-sweep-1213b.md` (the cited report recovered from git
  history 71f05ad696 - the plan's "copy the cited REPORT into your worktree", the house recovery pattern),
  `scratch/pr2544.diff` (the upstream PR's full diff via `gh api`, read-only).
- **No code, no engine, no GPU**: no CUDA/HIP binary built or run, no engine run, no nvidia-smi; the host has
  none of it to run here anyway. The GPU tests are the manager's - the full list is §7.
- **Tests run**: none - the plan names no test module and the task is design-only. (An implementation would run
  §7 item 1's CPU list, one at a time.)
- **Process**: relative paths only; no cd; no git stash; no pkill/pgrep -f; no git add -A; no sub-agents; no
  questions asked; scratch under scratch/; PLAN left uncommitted per house convention; no attribution trailers.