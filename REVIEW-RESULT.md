VERDICT: MERGE

# REVIEW-RESULT - port-ssd-writer-park (Strata #9668 wait-for-the-SSD-writer port task)

Reviewed `git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` (1 commit: ba85bb086c, adding
REPORT-port-ssd-writer-park.md, +110 lines, nothing else) read-only against PLAN-port-ssd-writer-park.md
and REPORT-port-ssd-writer-park.md. Working tree clean at review time (`git status --porcelain` empty);
HEAD = base bb4060d8ad (int-1310a's REVIEW-RESULT, VERSION 1.3.10-beta.1) + the report commit.

The coder's verdict is DOES-NOT-APPLY with no code changed, and the diff corroborates it: exactly one
file in the whole diff, the report itself. No code, no build file, no generated file, no NOTICE.md
change. Every brief-checklist item passes, and every file:line citation in the report was independently
re-traced against the tree at HEAD - all open on the cited content.

## Evidence re-verification (all at HEAD)

1. Premise absent - re-ran the sweep: zero hits for `conversation_spill`/`SPILL_STREAM` across
   engines/, serve/, src/ (the report's scope), AND zero tree-wide across all *.hpp/*.cpp/*.py/*.cu
   outside scratch/ - the premise holds for the whole tree, not just the three named dirs. The only
   "spill" in the conversation cache is the caller comment at
   engines/qfn/include/strata/core/conversation_cache.hpp:661 (the sole hit, case-insensitive).

2. Park is pool-pressure-driven - park_policy.hpp Limits :39-66 (pool_bytes/free_bytes/severe_bytes/
   psi/idle_s/swap_bytes/swap_io_bytes); budget() :112-114 = pool minus live K/V; pressure_need()
   :163-171 with the own_pinned credit voided at the hard floor (severe() :130) or by moving swap
   (swap_high() :140-144); plan() :178-242 driven only by over (:184), press (:185-186) and stalls
   (:188) - no writer/busy input exists in the signature. park_tick generate.cpp:23574-23821: host
   memory sampling :23617-23653, expert RAM tier gives way first :23733-23775 (P125y 1) before
   plan()/release() :23784-23819, keep_unsaved = sdir != nullptr :23783.

3. No refuse-a-park decision for a writer to flip - the physical-RAM admission evicts instead of
   refusing and waiting: admit_room loop generate.cpp:13653-13658 + evict_oldest
   conversation_cache.hpp:584-599 (skips pinned/paused/guarded :590-591, false when none evictable
   remains :598), the "no waiting is needed" comment :13620-13623; a refusal happens only on
   capture-pricing failure (:13572-13576) or cache-budget failure (:13595-13606) - none
   writer-state-driven, so nothing for a wait-for-writer rule to re-decide. The report's §2 ("never
   by any writer/busy state") vs §3(b) (pending_bytes counts the writer's RAM) tension resolves in
   the report's favour: pending_bytes/can_write shape the AMOUNT and ACTION of releases (write-first
   accounting), not a refusal decision - §3(b)'s "wait-for-writer semantics as accounting instead of
   blocking" is the correct reading of plan() :178-242.

4. Concern covered twice over - (a) pending_bytes = orphan_bytes + tier_gave
   (generate.cpp:23784-23786; orphan_bytes = "the RAM of images only the writer still holds (queued
   or being written): it comes back as their writes end", session_dir.hpp:221-222; subtracted from
   the pressure ask, park_policy.hpp:174-177 doc, :186); (b) write-first release: keep_unsaved doc
   park_policy.hpp:19-21/:60-65, Do::write :218-227, release-side park_release.hpp:42-44/:55-59/:74 -
   "a conversation never leaves RAM with 'on disk: no'" (park_policy.hpp:19-21). The refusal fallback
   spill() (generate.cpp:13451, called at :13604/:13645) lands the conversation in the session folder
   rather than losing it - consistent with §3, and no writer-driven refusal there either.

5. Source recovery as disclosed - verified: `git show 71f05ad696:REPORT-up-sweep-1213b.md` and
   `git show 26d04839cd:REPORT-up-strata-1213.md` both exist in this repo's history; the #9668 item
   sits at :407-411 there (byte-matches the plan's excerpt), up-sweep §2.6 spans :384-435, strata
   §4.2 spans :85-99 with the Conversation-SSD-tier NA item at :94 ("we have no conversation_spill
   tier - session files + RAM cache + park ... #9521 (SPILL_STREAM), #9550 (SSD read-back RAM evict)").
   The scratch/ copies are byte-identical to the history versions (diff clean) and gitignored
   (.gitignore:22), untracked. Method matches house precedent: 30a66eedad (forks survey, same
   git-show recovery of an unreadable sibling report) and d504906654 (audit-hip-rdna3, the
   DOES-NOT-APPLY / NOTICE-clause-vacuous precedent) both exist and say so.

## Brief checklist

- Correctness bugs: none - no code in the diff; the verdict rests on the trace above, every citation
  re-verified.
- Behaviour with the feature OFF unchanged: trivially - zero code changes; the diff adds one markdown
  file. Byte-identical paths by construction.
- Locks / threads / stdout interleaving: N/A - no code. (The park stack's own shape - cache has no
  lock, the folder has its own, park_release.hpp:1-2 - is untouched.)
- Generated file: serve/qfn_engine.py and engines/qfn/serve/server.py untouched (the diff is the
  report only); the source+generator rule is moot, as the report says.
- Tests that really exercise the change: N/A - no change to exercise; the plan names no test module.
  Nothing was run here either (nothing to run; nothing GPU-adjacent exists in the diff). The report's
  "Tests run: NONE" and "Card test owed: NONE" are consistent with the diff.
- No paths outside the repo, no secrets: the report names one out-of-tree path
  (saguaro-q1-up-sweep-1213b's REPORT) solely to disclose it was NOT read from there; all recovery
  was via in-repo git history (verified above). No secrets in the committed file.
- House conventions: the commit adds the report only, committed named-path past the shared
  info/exclude that names it (line 1281 = REPORT-port-ssd-writer-park.md, verified; PLAN at :1280
  left uncommitted/ignored per convention); no attribution trailers (commit-message grep clean);
  NOTICE.md unchanged with the tree-wide Strata/MIT credit present at :3-8, so the plan's credit
  clause is satisfied and vacuous exactly as the report claims.

## Findings

None. No MEDIUMs, no NITs, no INFOs to record - the report's every citation, its source-recovery
disclosure, and its convention claims re-verified true at HEAD.

## GPU / manager notes

No GPU tests owed: nothing built or changed, no switch to grade (the dflash2-hip / audit-hip-rdna3
precedent the report cites holds). No GPU of any kind touched this review - no CUDA/HIP binary built
or run, no engine, no nvidia-smi; every check was a grep, a file read, or a git object read inside
this worktree. The two open questions the report leaves (Strata #9668 still an open PR; Basalt #2580
stays a watch note) need no manager action until the tree grows a conversation-SSD-spill tier.

This review wrote and committed REVIEW-RESULT.md only (tracked file, plain named-path add); no GPU
touched; no sub-agents; no questions asked; relative paths only, no cd, no git stash, no git add -A;
no scratch files created this run (the coder's two gitignored scratch copies were read in place).