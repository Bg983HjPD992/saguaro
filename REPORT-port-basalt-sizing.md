# REPORT-port-basalt-sizing

Task: port basalt top-10 item 4 of REPORT-up-basalt-1207.md - d5e702e7 + PR 1608/1611 + the sizing cluster
(01aa5096, cadf9633, 54ac38b1, PR 1780, PR 1781, PR 1461, PR 1736), "VRAM arbitration: evict instead of
refuse" - onto our tree, per PLAN-port-basalt-sizing.md. Base: saguaro/dev (ec20e9978).

**Verdict: NOT A CHERRY-PICK, AND THE PORT TARGET IS ALREADY IN THE TREE. Nothing to port, nothing changed.**
The cluster's growth-path arbitration - a contended KV/slot grow reclaiming from the expert cache's tail down
to a floor before any refusal, and retrying the reclaim while the cache still has something to give - is
ALREADY-HAVE here in a more mature, card-measured form (give / the relief hook / vmm_grow_room's
retry-until-the-floor / --kv-grow's kvg, all with a 128-slot floor). The remaining members are
NOT-APPLICABLE to our architecture (their batch-slot kv_fit, their elastic-tail/kv_ceiling sizing), IDEA-only
(open PRs whose machinery does not exist here), or owned by a sibling task (PR 1781 = item 6, ported on
saguaro/q1-port-mmap-page-bound). The survey's own framing anticipated this: "our serve's concurrency model
(burst windows, the elastic-KV branch) is not their batch-slot kv_fit, so it is a policy port with measurement,
not a cherry-pick" (REPORT-up-basalt-1207.md item 4, lines 179-181). This report is that policy answer; the
measurement it owes is the manager's card run (scratch/port-basalt-sizing/run.sh), not code.

The plan's evaluate/conditional gate, answered first: item 4 is not marked 'evaluate', but its text is
conditional ("a policy port with measurement, not a cherry-pick"; RISK medium - "the reason we deferred"). The
answer to "does it apply" is member by member below: the members that would change code apply only where our
tree lacks the mechanism, and it has none of them missing. So per the plan's rule the port stops here, with
the evidence and the card gate - the same shape as the glm-kv-int8 task's ALREADY-HAVE verdict
(commit 8233a8018).

## The cluster member by member, against this tree at ec20e9978

| basalt member | what it does | our tree | verdict |
|---|---|---|---|
| d5e702e7 (merged, MIT) | a contended KV grow, instead of refusing with kv_short while the expert cache holds slots above cache_floor_slots(), clamps to min_cells, logs the fallback, and lets the shrink loop reclaim the cache's tail down to its floor | The whole policy is here, chunk-wise instead of cell-wise: a contended grow gives the cache's tail up BEFORE the slot ends. give() (generate.cpp:15253-15362): "card k's cache gives its budget at least `need` chunks (fewer when it is at its floor)", walking v.lo down while `v.lo > give_floor` (:15287, give_floor = 128 at :15086 - their cache_floor_slots() twin), evicting the coldest residents first and moving hotter experts into the coldest one's slot (:15276-15279, :15311-15327). slot_fit (:15500-15525) and solo_vram_fit (:15530-15542) run give() on a contended fit and return the refusal only after it; a slot ends (`BDONE ... vram`, "no VRAM is left for its context, and the card's expert cache has given all it can", :16019-16061) only with the cache at its floor. The solo elastic K/V (--kv-grow) does the same for the KV pools: kvg_ensure (generate.cpp:9505-9628) gives slots below the prompt loan down to kvg.floor = 128 (:9481, :9544), unmaps their chunks into the pools, and logs the floor fallback (:9619-9624). Window graphs, the drafter's records and the follow pools' grows ask the same cache through the relief hook (set_vram_relief, generate.cpp:21341-21352; vram_relief, layer.cpp:1663). Basalt's own fix also stops at its floor; ours stops at 128 slots - the same endpoint, reached by reclaim first. The refusal the report says the port would remove ("finish=room") is already a bounded-slowdown-then-floor-end here | ALREADY-HAVE |
| 54ac38b1 (merged, MIT) | retry the expert cache's tail cut up to four passes when unmapping frees less than asked, stopping at the cache's floor | The same class, fixed harder and measured on a card: vmm_grow.hpp:44-74 - "when the retry STILL fails and the relief gave something, it is ASKED AGAIN: the cache frees in stages (down to its floor), and a card that gave 70 MiB and refused has more to give. Only a relief that answers 0 - nothing left to free, the cache at its floor - or kVmmReliefRounds (24) rounds stop it" (:44). The header records the exact failure their PR fixes - "the refusal that ended the 546145-token request asked the cache ONCE, took the 70 MiB it gave and gave up with ~7 GiB of experts still on the card" (:42-43) - and round 9's device_sync after a release so a retrying grow finds the freed chunks (generate.cpp:15576-15585). Pinned by vmm_grow_test (56 checks, run here). The host-RAM half retries too ("the expert tier gave way: try the whole step once more", layer.cpp:1309) | ALREADY-HAVE |
| PR 1736 (merged, MIT) | shrink ExpertCache at a mapped boundary when KV room is short: a cutoff inside the last mapped segment retained it whole, nothing more was freed, the request was refused; the fix drops the cutoff to that segment's start when the floor allows | Our request-time reclaim never goes through segment shrink at all - it is chunk-wise (give + the relief retry above), so their failure mode (a request refused while freeable memory remains) has no counterpart. ExpertCache::shrink (expert_cache.cpp:385-417) rounds keep UP to a whole segment boundary - it always keeps a whole number of segments covering keep_bytes, never retains a segment "by accident" of a mid-segment cutoff - and its only caller, the VRAM lend command (generate.cpp:14627-14746), clamps keep to the prompt path's floor first (:14654-14664) and re-measures free VRAM after the shrink, reporting the real figure (:14733-14744). The residual edge - a lend can under-deliver by up to one segment's rounding slack when keep_bytes sits near a segment end - is honest, bounded, and on a best-effort command, not a request path; documented under open questions, not changed | ALREADY-HAVE (edge documented) |
| PR 1780 (open, MIT) | size a FORCED --resident-budget-gib from total RAM capped by the cgroup - max(available room, room from min(total, cgroup)) - because a machine that just read the weights shows RAM as cached rather than available | The problem is already answered here, composed the other way on purpose. (1) Our available reading is MemAvailable, which "includes reclaimable page cache, unlike _SC_AVPHYS_PAGES" (expert_source.cpp:397) - the undercount they fix does not arise. (2) The forced budget is capped from TOTAL RAM before the tier pins: resident::budget_cap(total, kv_pool) = total - 2*kv_pool - max(8 GiB, total/8) (resident_policy.hpp:47-51, applied generate.cpp:6967-7015, P124x - the mortar incident: 68 GiB asked on a 96 GB host reached 89 GiB RSS, 2-5 GiB of swap, 100k+ major faults). (3) The #403 clamp then cuts to the available room with a 256 MiB margin (expert_source.cpp:106-113, :3939) - so ours is min(total-cap, available-room) where theirs is max(available, total): porting their max() would weaken P124x's documented margin protection on a busy host, the exact failure P124x exists to prevent. The operator knob (SAGUARO_RESIDENT_BUDGET_CAP=0, generate.cpp:6972-6978) is the "an operator who measured the box wins" escape they do not have | ALREADY-HAVE / different by design |
| PR 1781 (open, MIT) | bound the file pages mapped experts keep (--ssd-expert-cache-mib, the headroom floor, --drop-expert-pages) | Item 6 of the same survey, its own task: ported on branch saguaro/q1-port-mmap-page-bound (commits 421a45542..91010ffd7 + REPORT-port-mmap-page-bound.md, f4d69c537), not in this base. Re-porting it here would collide at merge with the sibling; left to that task | SIBLING TASK (not re-ported) |
| PR 1461 (open, MIT) | the auto expert cache counts what loads after it (the verify window's arena, the DFlash 2 drafter's head buffers, the pinned mapping's device side, the deferred copy's spare) | Their terms are functions of basalt's own machinery - Verifier::arena_bytes, Dflash2Drafter::bind_bytes, pin_plan/checkpoint_parts - which do not exist here; a faithful port is impossible and a re-implementation is an audit-plus-redesign with no spec. Our equivalents already exist and are measured: the cache auto-sizes from what is free at the carve with the follow decision running BEFORE the sizing (7a7e11e28), every load-time conversation-holder allocation is accounted by name (DeviceNote, generate.cpp:6160+), and SAGUARO_VRAM_FLOOR_MIB keeps the card free for "the solo windows' graphs, the drafter's prompt records, cuBLAS work space" plus the batch graph layouts it does not hold yet (generate.cpp:15588-15599) | IDEA (audit-shaped, no portable piece) |
| 01aa5096 + cadf9633 (merged, MIT) | size the elastic KV tail (the cache's last segments) for the reserve and the graphs' headroom; subtract the pool headroom from kv_ceiling() so the ceiling never promises cells a grow cannot take | Neither concept exists here: there is no kv_ceiling() and no pre-sized elastic tail. The cache lends ON DEMAND - chunks flow give/kvg/relief/free_to_driver as grows need them - and the K/V pools' address space is the whole --max-context up front with backing arriving as chunks are given: "The context is never smaller: --max-context cells always fit, the cache simply holds fewer experts while a long one is live" (generate.cpp:9466-9472). Their bug class (the ceiling over-promises, the server skips parking an idle conversation, the grow is then refused) has no counterpart: parking here is idle-triggered (SAGUARO_ELASTIC_IDLE / _FAST_S, generate.cpp:279-290; the elastic_idle paths), not grow-triggered, and a grow that truly cannot fit ends its slot with its reason said (:16046-16053) | NOT-APPLICABLE (our design lends on demand; no tail to mis-size) |
| PR 1608 + PR 1611 (both OPEN, stacked on #1605, MIT) | one VramArbiter owning the expert cache's backed size across running sessions / the elastic KV / lent VRAM; the idle engine maps the unbacked tail back (5 s scan, 45 s settle); SLEEP holds until WAKE; a start waits for the free VRAM to settle | Not portable as-is and not worth re-implementing: open PRs against basalt's sessions.cpp/adapter.cpp/zero_doorbell/plan_segments machinery, which does not exist here. Our tree has the same lend-VRAM-to-another-program feature - the VRAM <reserve_mib> command (#533, generate.cpp:14598-14746) - deliberately mutually exclusive with --kv-grow and --batch ("the batch slots carve their own K/V and --vram-elastic's cache is not one VMM range", generate.cpp:6144-6149), and the cache's backed size is coordinated through the floors (give_floor = 128, kvg.floor = 128, SAGUARO_VRAM_FLOOR_MIB) and the give-way band's top (v.top = the loan start, generate.cpp:15131-15134) rather than one arbiter object. Their mappable pieces (a single-owner arbiter, idle regrow, SLEEP/WAKE, start settle) are features we do not have or cover differently (reactive back-off on a failed auto open, 7a7e11e28); building them would redesign reviewed, card-measured machinery (P124e rounds 4-12) for no functional gain. The report's own verdict governs: a policy port with measurement, not a cherry-pick | IDEA (features, not fixes; open PRs; redesign-shaped) |

## The one question the cluster does NOT answer: R4.1

The survey frames item 4 as "the measured answer to our expert cache's deliberately-open no-eviction question
(expert_cache.hpp:155-158, expert_cache.cpp:664)". Read precisely, basalt answered a DIFFERENT question:
d5e702e7 is about the KV-GROW path (evict instead of refuse when a grow is contended), and their cache's
admit path is untouched by it - basalt's admit does not evict either. Our admit path's no-eviction -
"it never evicts, because eviction policy is a measured question (R4.1's LFU-decay vs LRU sweep) and a
placeholder policy would set the hit rate that everything downstream is then sized against"
(expert_cache.hpp:155-158; expert_cache.cpp:664 "full: no eviction, deliberately") - is unchanged by this
analysis and remains the deliberate deferral it always was. If the manager ever wants an admit-path eviction
policy, the R4.1 hit-rate measurement (LFU-decay vs LRU vs tail-evict) is still owed a card run; it is a
different task from this cluster, and nothing here closes or reopens it. (Also worth correcting where the
top-10 list is consumed: the survey's "SAGUARO_KV_ELASTIC_VRAM exists but defaults off (int-135)" names no
variable that exists at this base - the env here is SAGUARO_KV_VRAM_ELASTIC, default ON, generate.cpp:245-250,
the VRAM half of P124e's host-elastic; the elastic-KV feature is --kv-grow / SAGUARO_KV_GROW, default off,
generate.cpp:649, :3232; and int-135's kv-vram-elastic (SAGUARO_KV_RESIDENT_ELASTIC, cc6df0a11) lives on
unmerged branches, not at this base.)

## What changed

Nothing. No file in the tree was edited; no engine build was run (no code change, and this box has no
CUDA/HIP toolchain to build one with); no GPU was touched - no CUDA/HIP test binary, no engine, no
nvidia-smi. serve/qfn_engine.py untouched (nothing built, nothing owed to tools/saguaro/extract_qfn_engine.py).
The version stays at the base (VERSION = 1.3.5-dev; nothing lands, so no 1.3.6 bump is owed by this task - the
glm-kv-int8 ALREADY-HAVE verdict, 8233a8018, set the same precedent).

Files created (untracked; scratch/ is gitignored, .gitignore:22):

- scratch/REPORT-up-basalt-1207.md - the cited report, copied out of git history (git show 4335a9de9) as the
  plan asked; item 4 at its lines 167-184, the F5 family row at line 367, the manager's item-4 gate at
  lines 528-529.
- scratch/basalt/ - a shallow fetch of jesdga95/basalt (main at depth 800, the four cluster commits
  d5e702e7/01aa5096/cadf9633/54ac38b1 verified present; the PR refs via refs/pull/N/head - 1608, 1611, 1736,
  1780, 1461, and 1781's too for the family's completeness: the sibling task's, read but not ported here).
  Disclosure: the brief says everything needed is in the worktree, and the plan's upstream clone
  (/data/llm/ref/) is off-limits; the commits were regenerated inside the worktree by network fetch, the way
  the ple-reader port (4bc50970d) and the glm-kv-int8 task (8233a8018) did before. No path outside the
  worktree was read, listed or written by me; git's own shared-gitdir resolution (this worktree's .git is a
  pointer file) is git's, not a path I touched.
- scratch/port-basalt-sizing/upstream/ - the evidence diffs: d5e702e7.diff, 01aa5096.diff, cadf9633.diff,
  54ac38b1.diff (git show), pr1608.diff, pr1611.diff, pr1736.diff, pr1780.diff, pr1461.diff (gh pr diff).
  PR 1781's diff is not copied: it is the sibling task's, and its port lives on that branch.
- scratch/port-basalt-sizing/run.sh - the manager's card script (below).
- scratch/port-basalt-sizing/build/ - the three unit-test binaries (the plan's "build into a NEW dir,
  nice -n 19").

## Tests run and their results

The plan names no test module. What ran, all CPU-only, in a NEW dir under nice -n 19 (g++ 14.2,
-std=c++20 -Wall -Wextra, no GPU, no engine):

- vmm_grow_test (engines/qfn/src/core/vmm_grow_test.cpp - "a fake allocator - no GPU, no allocation"): builds
  clean, **56 checks OK**. It pins the d5e702e7/54ac38b1 class directly: chunks taken and HELD before any
  mapping is tried, the first refusal asking the relief for the WHOLE remaining shortfall, and the asking
  continuing "until the ask fits or the relief answers 0 (its cache at the floor)" (kVmmReliefRounds = 24).
- giveback_policy_test (**37 checks passed**; the build's -Wmissing-field-initializers warnings are the test
  file's own aggregate initializations, pre-existing): the RAM give-way's coldest-first order and floor.
- slot_give_guard_test (**23 checks OK**): the slot-handout crossing guard every give path calls.
- run.sh: bash -n clean; both embedded python blocks compile (py_compile); `cpu` re-runs the three tests green
  through the script itself; `dry`, `usage` and the no-CFG refusal paths exercised; the `ab`/`vram` halves
  never run here (they need a card, a model and a run config - the manager's).

No GPU tests were run and none are owed by this task beyond the card script's gate (below): no code changed,
so there is no new build, no new switch, and no numerics to prove bit-identical. The existing machinery's
exactness property - an evicted expert is a CPU miss, "same bytes either way, so the answers do not move"
(generate.cpp:14606-14610) - is what the card script's EXACTNESS line verifies on a card.

## The manager's card gate (scratch/port-basalt-sizing/run.sh)

Per Ken's 12-07 per-host-class rule, which classes the arbitration machinery touches and why:

- **T4 sm_75 (CUDA): APPLIES.** The give-way / relief / kvg path is CUDA VMM, and this is the report's
  item-4 value case ("high for contention on T4", 16 GB cards under multi-slot load).
- **RX 9070 XT gfx1201 (HIP): APPLIES on ROCm 6+** (hipMemAddressReserve / hipMemCreate, vmm.cpp's HIP arm);
  P124e round 9's retry fix was measured on a HIP card (the hipMemCreate refusal line, vmm_grow.hpp:11-12).
- **P40 sm_61 (CUDA): APPLIES if the card's driver reports VMM** - the start's vmm_reason line says which it
  does; the script prints that line per arm. (sm_61 needs the pre-CUDA-13 build; CUDA 13.1 dropped sm_60/61.)
- **Mac Metal: DOES NOT APPLY.** No VMM at all ("this build has no virtual memory (Metal, gfx906 or ROCm
  older than 6)", vmm.cpp's no-VMM arm) - the arbitration machinery does not exist there, so there is
  nothing to grade. Do not run `ab` on a Metal box.

What the script does, and what the manager grades from it:

- `cpu` - the three pure-CPU unit tests above, rebuilt and re-run (the card-free half; green on this box).
- `ab` - three arms on one test server (cardrun.py's test-copy rules), the workload being one long
  temperature-0 request beside N_SHORT concurrent short ones (the contention the cluster is about):
  SOLO (the no-eviction reference), CONTEND-ON (SAGUARO_ELASTIC_SLOTS_GIVE=1), CONTEND-OFF (=0, the
  pre-arbitration refusal shape). Prints per arm the finish reasons (BDONE lines), produced tokens, tok/s,
  the engine's give / relief / refusal / KMEM lines and the VMM reason, then the two graded lines:
  **EXACTNESS** - CONTEND-ON's long tokens vs SOLO's, bit-identical at temperature 0 (KL does not apply: no
  arithmetic moves, residency only); **SPEED** - CONTEND-ON vs SOLO tok/s (the bounded slowdown) and
  CONTEND-OFF's early slot ends (the refusal the cluster eliminates). The manager grades POS/NEU/NEG from
  these into plans/q1/PORT-RESULTS.md. Env vars for the machine-specific paths (CFG, SAGUARO_TEST_EXE, PORT,
  OUT, PYTHON, LONG_PROMPT_FILE, LONG_MAX_NEW, N_SHORT, SHORT_PROMPT), the burst-b1 way.
- `vram` - an OUTLINE (the VRAM command has no HTTP endpoint): the hand procedure for the --vram-elastic
  lend (VRAM <mib> to the engine's stdin between requests, or a picture request whose vision-lend path calls
  vram_reserve itself; bare VRAM grows back), where the PR 1736 boundary edge would show as a
  smaller-than-asked vram_free_mib figure.
- `dry` - prints the ab/vram commands without running or writing anything.

The card script re-verifies the EXISTING feature (no new code) - the glm-kv-int8 script's shape. It cannot
grade a "new switch on vs off" because no switch was added: the arbitration is default-shape behaviour of
the --batch/elastic and --kv-grow configurations.

## Open questions

1. The R4.1 admit-path eviction policy (LFU-decay vs LRU vs tail-evict) remains open and unmeasured - the
   deferral expert_cache.hpp:155-158 records, unchanged by this task and untouched by basalt's cluster
   either (their d5e702e7 is the grow path, not admit). If the manager wants it answered, it is its own
   card-measurement task; the survey's item-4 framing ("the measured answer to our ... no-eviction question")
   conflates the two and is worth correcting where the top-10 list is consumed, so the slot is not re-picked.
2. ExpertCache::shrink's round-UP means the VRAM lend command can under-deliver a reserve by up to one
   segment's rounding slack (keep_bytes near a segment end). It is bounded, honest (the command re-measures
   and the reply reports the real vram_free_mib), and on a best-effort inter-request command - not the
   request-refusal path PR 1736 fixed. An exact-reserve lend would mean dropping keep to the last mapped
   segment's start when the floor allows (PR 1736's move), changing a reviewed, measured path's semantics for
   a marginal gain; left as a documented follow-up, not done.
3. PR 1608/1611's pieces that could map onto us (a single-owner VramArbiter, idle regrow with a settle
   window, SLEEP-hold-until-WAKE, start-time VRAM settling) are recorded as IDEA above. If the manager ever
   wants them, the honest starting point is a design doc against OUR concurrency model (burst windows, the
   give-way band, the floors), not a port - and the int-135 branches (kv-vram-elastic, cc6df0a11 and its
   siblings) are the closest existing work, unmerged.
4. PR 1461's carve-time counting (size the cache so what loads AFTER it leaves the reserve free) is an
   audit-shaped idea against our DeviceNote/SAGUARO_VRAM_FLOOR_MIB/7a7e11e28 machinery; no portable piece,
   no spec. Recorded, not done.
5. The sibling port on saguaro/q1-port-mmap-page-bound (PR 1781, item 6) will land after this base; the
   merge order against any future arbitration change is trivial (different files: expert_source.cpp /
   file_expert_source_test vs generate.cpp's give paths), but worth knowing at merge time.

No attribution was taken (nothing ported), so no NOTICE credit is owed. The plan's "commit after each
numbered step" produced one commit: this report (added with -f past the shared info/exclude that names
REPORT-*.md - the house way per 4335a9de9 / 8233a8018; the plan's own line says never commit REPORT/PLAN
files, the run brief says commit the report - the brief wins, and the report is the only thing committed).
The PLAN stays uncommitted. Named paths, no attribution lines, no GPU run, no engine run, no nvidia-smi;
nothing outside the worktree read, listed or written; scratch/ only for temp files.