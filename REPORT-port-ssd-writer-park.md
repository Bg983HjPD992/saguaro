# REPORT-port-ssd-writer-park

Task: PLAN-port-ssd-writer-park.md - the FIRST (only) item of the excerpt from
REPORT-up-sweep-1213b.md:407-411: **Strata #9668** (wait for the SSD writer before refusing a
park it would make room for). Base: saguaro/q1-int-1310a, HEAD bb4060d8ad, VERSION 1.3.10-beta.1.

## Verdict: DOES-NOT-APPLY - no code changed

The sweep's own classification holds on a trace of our tree: family NA, watch note only
(scratch/REPORT-up-sweep-1213b.md:407-411: "we have no conversation-SSD-spill tier; our park is
pool-pressure-driven, `park_policy.hpp`/`park_release.hpp`; watch note only"). The item's
mechanism has no landing site here, and the underlying concern is already covered by two
different shapes of our own. Evidence, all opened at this base:

### 1. The mechanism's premise is absent: no conversation-SSD-spill tier

#9668 waits for an SSD writer because in their engine a park streams conversation RAM to an SSD
spill tier and an in-flight writer is what would make the room. We have no such tier: zero hits
for `conversation_spill` / `SPILL_STREAM` across `engines/`, `serve/`, `src/`; the only "spill"
word in the conversation cache is an incidental caller comment (engines/qfn/include/strata/core/
conversation_cache.hpp:661). Our durable stack is session-folder files + RAM cache + park, exactly
as strata-1213 §4.2 recorded (scratch/REPORT-up-strata-1213.md:94, which classified #9521
SPILL_STREAM / #9550 SSD read-back the same NA).

### 2. Our park is pool-pressure-driven, as the sweep says

- engines/qfn/include/strata/core/park_policy.hpp:39-66 - the Limits are pool/pressure terms
  (`pool_bytes`, `free_bytes`, `severe_bytes`, `psi`, `idle_s`, `swap_bytes`, `swap_io_bytes`).
- park_policy.hpp:112-114 - `budget()` = pool minus what the live K/V holds; :163-171
  `pressure_need()` = the free-RAM floor shortfall with the `own_pinned` credit, credit voided at
  the hard floor (:130) or by moving swap (:140-144).
- park_policy.hpp:178-242 - `plan()` emits releases driven only by `over` (budget), `press`
  (pressure) and `stalls` (PSI), never by any writer/busy state.
- engines/qfn/src/program/generate.cpp:23574-23821 - `park_tick` samples host memory
  (:23617-23653), lets the expert RAM tier give way first (:23733-23775, P125y 1), then runs
  `plan()`/`release()` (:23784-23819). There is no refuse-a-park decision anywhere that a
  writer's completion could flip.

### 3. The underlying concern is already covered, twice over

(a) **The admission makes the room itself - there is no refuse-while-a-writer-would-free window.**
The physical-RAM admission gate does not refuse and wait: it evicts the least recently active
parked conversations until the incoming snapshot fits (generate.cpp:13616-13658, the `admit_room`
loop :13653-13658), and the eviction is synchronous - "each ConversationBuffer is a list of
16 MiB segments, each segment its own allocation, so an evicted entry is back with the kernel
before the next check reads /proc/meminfo; no waiting is needed" (generate.cpp:13620-13623;
conversation_cache.hpp:578-599 `evict_oldest`). A refusal happens only when nothing evictable is
left (pinned/guarded/paused only, conversation_cache.hpp:584-599) or on capture-pricing/budget
failure (generate.cpp:13573, :13596) - none writer-state-driven, so nothing for a "wait for the
writer" rule to re-decide.

(b) **The release policy already counts an in-flight writer's RAM as coming back.**
`pending_bytes` = `sdir->orphan_bytes()` + the tier's give-way bytes (generate.cpp:23784-23786),
where orphan_bytes is "the RAM of images only the writer still holds (queued or being written):
it comes back as their writes end" (session_dir.hpp:221-222), and `plan()` subtracts it from the
pressure ask before any action (park_policy.hpp:174-177 doc, :186). The same "wait for the
writer" semantics, expressed as accounting instead of blocking: RAM a write in flight will free
is never asked for twice.

(c) **A durable entry is never lost on a transient RAM shortage** - the concern strata-1213 §4.2
says the 1.3.6 park wait/bound already covers (scratch/REPORT-up-strata-1213.md:94). In the
current tree it is literal: with a session folder (`keep_unsaved = sdir != nullptr`,
generate.cpp:23783) an unwritten entry under pressure is WRITTEN first and KEEPS its RAM until
the folder reports the file complete (park_policy.hpp:19-21, :60-65, :218-227 `Do::write`;
park_release.hpp:42-44, :55-59) - "a conversation never leaves RAM with 'on disk: no'"
(park_policy.hpp:19-21) - and the expert RAM tier answers the pressure before any park leaves
(generate.cpp:23733-23775).

### 4. The context line (Basalt #2580) - also covered, watch only

The excerpt's second sentence (Basalt #2580, "a park the RAM tier cannot hold streams to disk
instead of copying") is context per the plan's scope note, but for the record: our park line's
same idea shape is exactly the write-first release of §3(c) - under pressure the session write is
queued and expedited (park_release.hpp:55-59, :74) and the entry's RAM comes back when the write
ends (park_policy.hpp:226-227). Nothing to port; watch note only, as the sweep classified it.

## Source recovery disclosure

The plan's cited source (/data/llm/saguaro-q1-up-sweep-1213b/REPORT-up-sweep-1213b.md) and the
strata-1213 report it points at are outside this worktree and were NOT read from those paths.
Both were recovered from this repo's own git history the way the forks survey did the same
(30a66eedad): `git show 71f05ad696:REPORT-up-sweep-1213b.md` and `git show
26d04839cd:REPORT-up-strata-1213.md` into scratch/ (untracked, gitignored), and the full section
for this item read there (up-sweep §2.6 runners-up, :384-435; strata §4.2, :85-99).

## Files changed

None. This report is the only file written and committed. No code, no build file, no generated
file; serve/qfn_engine.py and engines/qfn/serve/server.py untouched (generator rule moot).
NOTICE.md unchanged: nothing ported, and NOTICE.md:3-8 already carries the tree-wide Strata/MIT
credit, so the plan's credit clause is satisfied and vacuous (the audit-hip-rdna3 precedent,
d504906654).

## Tests run

NONE - no code changed, and the plan names no test module. The verdict rests on the greps and
file:line reads listed above, all at this base.

## Card test owed

NONE - nothing built or changed, no switch to grade (the dflash2-hip / audit-hip-rdna3
precedent). No GPU of any kind touched this run: no CUDA/HIP binary built or run, no engine, no
nvidia-smi.

## Open questions

1. Strata #9668 is an open PR (per the sweep's window state). If it merges upstream and a
   conversation-SSD-spill tier is ever added to our tree, the wait-for-writer shape becomes
   relevant again; until then the NA holds structurally, not by tuning.
2. Basalt #2580 stays a watch note for the park line per the sweep; no action taken.