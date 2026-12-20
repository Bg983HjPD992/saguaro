# hang-2111-pinned-reuse - follow-up 3: re-use pinned host pages across conversations

Base: `saguaro/q1-hang-2111-stall-followups` (steps 1-2 done there: `86ed17e28` give-way waits,
`8985501f2` bounded pin/release). This batch's plan: design step 3 first (what owns a released
pinned chunk, how a re-pin takes it back, how it interacts with the memory runtime's ledger and
the give-way, what happens on host pressure), then implement only if the design has no open
safety question; else stop with the design and the questions.

**Decision: STOP with the design and the open questions. No code changed.** Every variant of
"re-use pinned host pages" carries an open safety question that this batch cannot close (no card
time, and one is a semantics decision only the manager can make). The design below is the answer
to the plan's four questions; the open questions are listed at the end. Steps 1-2 already remove
the 12-19 21:10 stall itself; what remains without step 3 is the bounded re-registration spread
across the scheduler's refits - the cost the incident showed, now bounded instead of 42 s long.

## 0. What was done this run

- Re-derived the design from the code (not from the prior batch's summary): the arena's release
  invariant, the elastic pools' shape, the gate/epoch graph tracking, the route's ledger recording,
  the give-way's accounting, the pressure give order, and the persistent per-slot pools.
- Verified the base is green: the two hang-2111 CPU test modules pass, and the HIP syntax check is
  183/183 clean (src/ 101/101, engines/qfn 82/82, gfx1201). No code changed, so no sm_75 build was
  needed (the base's sm_75 build was already green at `ffe3295e9`).
- Wrote this report (the plan's deliverable) and refreshed BLOCKED.md (the batch's stop signal).

## 1. The incident (from the repo's own records)

mangonel, 12-19 21:10:43-21:11:45, v1.3.12 (`tools/test_hang_2111_bounded_steps.py` header,
`engines/qfn/include/strata/program/host_give_wait.hpp` lines 4-8, `engines/qfn/src/core/layer.cpp`
lines 1263-1265):

- slot 2's idle 258K-token conversation gave way under SAGUARO_ELASTIC_IDLE (21:10:57; 257967
  tokens; the give-back itself took 15.1 s of host K/V release).
- The conversation's own request came back ~6 s later (21:11:03; the 258144-row queued-way
  decision) and was re-admitted - on slot 12, a DIFFERENT slot (`ref/stall-followups-BLOCKED.md`).
- The re-pin registered ~2.5 GiB of host K/V in ONE call (prefix mode, 11 steps, ~69 MiB/s,
  41.9 s) and stopped the card; the watchdog fired 2 s before the grow finished.

Steps 1-2 removed the stall: follow-up 1 stops the give-back-then-re-pin when the re-admission is
already queued; follow-up 2 bounds one call's pin/release to SAGUARO_KV_HOST_PIN_STEP_MIB (default
256 MiB) so the remainder is the next refit's and decode runs between the steps. Step 3's goal is
the remaining WORK: take the released pages back instead of mlock/cudaHostRegister-ing them again.

## 2. Design question 1 - what owns a released pinned chunk?

There are two host-K/V shapes, and the incident's path is the second one.

**(a) HostArena bump chunks** (`runtime/mem/include/saguaro/mem/host_arena.hpp`). 1 GiB chunks per
NUMA node, pre-registered OFF the step (`ensure_ahead`/`ensure_all`); growth sub-allocates from a
bump; `release()` (host_arena.hpp:208-222) un-records the Ledger but the bump does NOT shrink -
"the address stays reserved so a captured graph that still holds it reads zeros, never another
conversation's bytes." The arena tracks NO graph lifetimes, so it can never know when the last
captured graph stops referencing a released address - which is exactly why the address can never be
re-handed-out. The elastic pools do NOT sub-allocate from these chunks (see (b)); the chunk shape
"is the sub-allocation mechanism for the bump-model arenas (p3-conv-owned-kv / the P3 DeviceArena
would consume them)" (host_arena.hpp:28-29) - arenas that do not exist yet.

**(b) The elastic host pools** (`engines/qfn/src/core/layer.cpp`; the incident's path). One
`HostPool` per QsaState, per-slot, persistent for the process's life (`bslot_ss` is built at serve
setup, generate.cpp:6426-6539). Each pool reserves its own MAP_NORESERVE VA range for the whole
--max-context (`host_pool_make` -> `strata::platform::reserve_range`, layer.cpp:909-911); the
arrays are contiguous runs inside it, one run per array, grow-in-place - stable device pointers
baked into captured graphs (host_arena.hpp:23-29). Two backing modes:

- **pieces**: each array pinned in `kHostPiece` pieces, each piece its own cudaHostRegister; needs
  `d == a` (a registered page's device address IS its host address; `probe_registered_page_address`).
- **prefix**: each array is ONE registered prefix `[base, base + backed*per)`. A registration may
  not overlap another and the kernel holds ONE pointer per array (the array's base), so the prefix
  grows from the base and every grow/trim re-registers it whole (`host_prefix_reregister_locked`,
  layer.cpp:1019-1274); the re-register cycle can move the alias and bumps the pool's epoch.
  **The incident's card was in this mode** (layer.cpp:1263-1265 names mangonel 12-19 21:11 on the
  prefix path).

When SAGUARO_KV_HOST_ARENA=1 (opt-in, default OFF) the pools' array runs are ADOPTED by the process
arena (`adopt_range`, layer.cpp:921-924): the arena owns the registration's bookkeeping only
(`ensure_ahead` pre-registers off-step, `is_backed` lets growth skip the registration), never the
memory - the pool keeps its own VA (host_arena.hpp:246-260).

**What a release actually leaves behind.** `qsa_host_trim` / `host_unpin_locked` /
`host_prefix_reregister_locked` do `cudaHostUnregister` (pieces: per piece, layer.cpp:969-981;
prefix: the whole prefix, layer.cpp:1087-1109) AND `discard_range` (MADV_DONTNEED) on the returned
run (pieces: layer.cpp:978; prefix: layer.cpp:1098-1108). So after a release the registration is
GONE, the physical pages are GONE (back to the OS), and only the pool's VA remains. **Nobody owns
a released pinned page - there is nothing to "take back" unless it was kept.**

**The crux.** cudaHostRegister pins (mlocks) the physical pages. A page cannot be discarded while
it is registered, and a registration cannot stand while the RAM is given back. So ANY free list
that lets a re-pin skip the registration must keep the released pages REGISTERED - i.e. keep the
physical RAM pinned. That is precisely what the trim exists to give back.

## 3. Design question 2 - how could a re-pin take pages back?

Four shapes were considered; each is blocked by an open safety question.

**A. Per-pool free list (pieces mode only).** On trim, keep the last K pieces registered instead
of unregister+discard (capped, e.g. SAGUARO_KV_HOST_FREE_MIB). On grow, take from the list first
(no registration; the piece's alias `d == a` is unchanged, so no alias moves and no epoch bump is
needed).
- Graph safety is OK at the pool level: the pool's gate/epoch machinery (host_gate.hpp:24-26) DOES
  track invalidation - a trim holds the gate exclusive and device-syncs before (un)registering, and
  the epoch bumps on every unregister / prefix re-registration, so a replayed graph from the old
  conversation re-captures and can never reach the old range. A kept piece has a stable alias.
- The stale-data hazard (the old conversation's bytes readable as the new one's K/V - the very
  invariant host_arena.hpp:210-211 states) is closable with a zero-fill on release (a memset of
  the freed range, off the hot path; ~30 ms per 256 MiB vs seconds to register).
- BUT: (1) it does NOT help the incident - the re-pin was cross-slot (slot 2 -> slot 12) and in
  prefix mode, which has no piece granularity (a prefix registration must start at the array's
  base; a "free list" in prefix mode = keeping the larger prefix registered = trimming less =
  directly contradicting the give-way). (2) The keep-registered window is pinned RAM the give-way
  believes it reclaimed (section 5). (3) The cap needs card-time validation (section 6).

**B. Pool handoff (cross-slot reuse).** Keep a released pool's VA + registration alive
process-wide; a re-admitted conversation whose layout matches takes the pool over (re-point the
pool's owner to the new slot's state, rebuild the host pointers, retag the Ledger). This is the
ONLY shape that addresses the incident's exact pattern (different slot, different conversation).
But it is a far larger mechanism than a "free list", and every step is its own safety question:
the pool's owner pointer (`host_apply` rewrites the LIVE owner's `st.host`), gate ownership (the
new slot's launches must not race the handoff), the epoch (the handoff bumps both slots' graph
sets), the Ledger retag (the registration is recorded under the registering conversation's ambient
tag - mem_route.hpp:375-386 - so the handoff needs an untrack+track under the new conversation;
the pool path has no retag mechanism), and the state's `host_elastic` index (it names the
`g_host_pools` slot). None of this can be validated without card time.

**C. Arena chunk free list (the plan's literal wording).** The arena's `release()` re-uses a
released sub-allocation for a later `alloc`. This is dead code for the engine's host K/V: the
pools do not sub-allocate from chunks (adopt shape, host_arena.hpp:23-29) - it would only serve
the bump-model arenas that do not exist yet (p3-conv-owned-kv / the P3 DeviceArena). And even
there, the graph-invalidation tracking it needs does not exist: `release()`'s invariant exists
precisely because the arena cannot know when a captured graph is done with the address.

**D. Rely on the arena's pre-registration (SAGUARO_KV_HOST_ARENA=1).** With the arena on, the
pools' runs are adopted, `ensure_ahead` pre-registers ahead of need off-step, and growth takes the
pages without registering (`is_backed`). This MOVES the registration cost off the step path - but
does not REMOVE it: after a trim the arena forgets the registration (`forget_registration`,
layer.cpp:966-968) and the next grow re-registers (the pool's own cycle, or the arena's ensure).
It is a deployment/configuration question (the manager's), not a code change; the incident's box
ran the default (off).

## 4. Design question 3 - interaction with the memory runtime's ledger

- Every registration is recorded by the route: `routed_cudaHostRegister` -> `track_alloc(Where::
  host_pinned, ambient tag)` -> `ledger().note_alloc` (mem_route.hpp:375-386, 244-252);
  `cudaHostUnregister` un-records it (`untrack` -> `note_free`, mem_route.hpp:388-394). The ambient
  tag is the registering thread's Scope - in the incident's re-pin the admit thread's
  new-conversation scope, so the Ledger is already honest about WHO holds the re-pinned bytes.
- A free list that keeps pages registered keeps the OLD conversation's `host_pinned` row alive (the
  bytes are still pinned, so the row is honest about the RAM) but the row NAMES the old
  conversation: a handoff needs a retag (untrack+track under the new conversation). The pool path
  has no retag mechanism - the arena's `retag()` (host_arena.hpp:224-244) covers only its own
  sub-allocations. Without a retag the Ledger's per-conversation rows lie about who holds the bytes.
- The arena's own `note()` path (host_arena.hpp:513-525) keeps the `Owner::kv` rows honest on
  alloc/release; adopted ranges make NO Ledger note at all (the route's Record covers them -
  host_arena.hpp:257-260). A chunk free list would have to keep that note balanced across re-use.

## 5. Design question 3 (cont.) - interaction with the give-way

The give-way's accounting assumes what the trim returns is GONE:

- `holds_host` (generate.cpp:24334-24338): "host-copy cells past the start step"
  (`session_host_backed_cells > ehost_step`) is what makes a slot a victim. A free-listed window is
  past the backed boundary - invisible to this test - so the victim still counts as "big" even
  though its free list holds the very RAM the give-way is asking for.
- `return_after_give.note_give` (MEM-7 / D-027, generate.cpp:24356-24360): a return is tied to a
  give by the conversation's tokens. A give that leaves the RAM pinned in a free list breaks this
  tie - the "return" never materialises as available RAM.
- `host_make_room` / SAGUARO_HOST_GROW_RESERVE_MIB (layer.cpp:1284-1326): a grow first makes room
  and refuses under the D-019 reserve. A free list consumes available RAM (it is pinned); the
  reserve arithmetic stays honest only if the free list is counted as in-use - which it is (the
  Ledger row) - but the give-way's give numbers ("pinned RAM given back" lines) would overstate
  what actually came back.

The give-way's PURPOSE is RAM give-back (the expert tier, the parked conversations). A bounded
registered window is RAM given back on paper but pinned in fact. Whether that trade is acceptable -
and what cap makes it safe (per-pool x number-of-pools, or process-wide, relative to the reserve) -
is a semantics decision plus a card-time tuning problem. This batch has no card time.

## 6. Design question 4 - what happens on host pressure

The host-pressure give order (`foreign_host_tick`, generate.cpp:23611-23739): (1) the expert RAM
tier gives way (`Broker::external_pressure` on `Where::host_pinned`), (2) idle conversations park
to disk, (3) a growing conversation's NEW K/V host copy stays swappable (`qsa_set_host_unpin` ->
the arena's `set_pin_paused`; with the arena off - the default - the flag has no reader and the
pool path keeps registering).

- There is NO step that unpins a standing K/V registration - by design: "Chunks already pinned are
  untouched (unpinning a standing registration would move the device aliases the kernels hold)"
  (layer.cpp:1428-1436; host_arena.hpp:161-178). A free list is exactly the RAM the pressure
  cannot reclaim: it would accumulate up to its cap of un-reclaimable pinned RAM while the pressure
  parks conversations and trims the expert tier.
- Draining the free list under pressure is new behaviour: unpin+discard needs the pool's gate
  exclusive + device sync + epoch bump (the trim machinery) - the very work the pressure is trying
  to avoid on a busy card - and WHEN to drain (immediately? at the next trim? under what cap?) is
  policy that needs card-time validation.
- The pin pause (`set_pin_paused`) shows the intended direction: under pressure NEW pins stop. A
  free list would keep OLD pins standing against that direction.

## 7. Decision and why

The design has an open safety question at every point the incident's re-pin touches:

1. **The incident's re-pin is cross-slot and prefix-mode.** A per-pool free list cannot serve it
   (a different pool, a different VA); prefix mode has no piece-level granularity (a registration
   must start at the array's base - the kernel holds one pointer per array); cross-slot reuse needs
   pool handoff (shape B), whose every step (owner re-pointing, gate handoff, epoch, Ledger retag)
   is its own safety question.
2. **Any free list that skips the registration must keep the released pages registered** - pinned
   RAM the give-way cannot give back (the Ledger rows, `holds_host`, `return_after_give`,
   `host_make_room`'s reserve all assume the trimmed RAM is gone) and the host pressure cannot
   reclaim (no step unpins a standing registration, by design).
3. **The cap that bounds this is a card-time problem** (per-pool x pools vs process-wide, relative
   to SAGUARO_HOST_GROW_RESERVE_MIB / D-019, and the drain policy under pressure), and this batch
   has no card time.
4. **The arena-level free list (the plan's literal wording) is dead code for the engine's host
   K/V** (the pools are adopt-shaped, not bump-chunk-shaped) and even for the bump-model arena that
   would consume it, the graph-invalidation tracking it needs does not exist.

Per the plan's own rule - "implement only if the design has no open safety question; else stop with
the design and the questions" - this batch stops here with the design and the questions. No code
changed.

## 8. Tests run and their results (base verification; no code changed)

- `python3 -m unittest tools.test_hang_2111_give_wait -v` - 5 tests, OK (follow-up 1's source pins).
- `python3 -m unittest tools.test_hang_2111_bounded_steps -v` - 9 tests, OK (follow-up 2's source pins).
- `python3 tools/hip_syntax_check.py --rocm <rocm-7.1-syntax> --ggml <llama.cpp-3cf03257> --arch gfx1201 -j 16`
  - **183/183 clean** (src/ 101 of 101, engines/qfn 82 of 82; zero FAIL lines). Log: scratch/hip_syntax_check.log.
- No sm_75 build run: no code changed, and the base's sm_75 build was already green at `ffe3295e9`
  (the commit message records it). nvcc is present here (/usr/local/cuda-13.1/bin/nvcc) if the
  manager wants a re-run.

## 9. Open questions (for the manager)

1. Is a bounded registered window acceptable as a give-way semantics change (RAM given back on
   paper but pinned in the free list)? If so: a per-pool cap, a process-wide cap, and the drain
   policy under host pressure? (Card time required to validate.)
2. Is pool handoff (cross-slot reuse - shape B) in scope? It is the only shape that addresses the
   incident's exact pattern, and it is a mechanism far larger than a free list.
3. Or: accept steps 1-2 as sufficient (the stall is gone; the remaining cost is bounded
   re-registration spread across refits) and close step 3?
4. Deployment: was SAGUARO_KV_HOST_ARENA=1 on at mangonel? With the arena on the registration moves
   off the step path (ensure_ahead pre-registers, is_backed skips the grow's registration) - though
   it does not remove the re-registration work after a trim (forget_registration, then the next
   grow re-registers).

## 10. GPU tests left for the manager (no card time here)

None new - this batch changed no code. The GPU tests steps 1-2 left for the card check still stand
(ref/stall-followups-BLOCKED.md "For the manager"): the elastic host K/V grow/trim under load in
both modes (SAGUARO_KV_HOST_ELASTIC, prefix and pieces), and the bounded-step behaviour
(SAGUARO_KV_HOST_PIN_STEP_MIB, default 256 vs 0). If the manager green-lights a free-list variant
(question 1 above), the card check would additionally need: the free-list cap's effect on the
expert tier's RAM give-back under pressure, and the drain behaviour when host pressure stands.