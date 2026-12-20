BLOCKED.md - int-14k review: the FIX-FIRST ground is a manager action - the plan's "each passed review (plans/q1/CARD-BATCHES.md)" item cannot be confirmed for spec-pipe-default-check, and only the manager can close it.

Why: REVIEW-RESULT.md's F1. The plan names the merge of spec-pipe-default-check with "each passed review (plans/q1/CARD-BATCHES.md)".
The branch (f15178198; three commits: 794196217, 1ef5b6d70, f15178198) carries no review record - no
REVIEW-RESULT.md in its tree or commit messages - and the registry the plan names has never existed in the
worktree or in git history (git log --all -- plans/q1/CARD-BATCHES.md: 0 commits). The other four branches'
review records ARE verified first-hand (f92329d0b's MERGE-WITH-NITS review; a0dfd1828's manager scope call "->
review passed (manager)"; 659cb2f03's manager-run closing of p4-unit-13's B1; 0e0d27555's MERGE-WITH-NITS review).
The coder deferred the question to the manager (REPORT-int-14k.md:196-197: "the review (if owed) and the A/B
verdict are the manager's"); under the review brief's binding rule a required item missing or deferred is
FIX-FIRST whatever the reason given, and the fix - a review of the branch, or an acceptance recorded in place of
the missing registry - is a decision only the manager can make.

What was tried: the review verified the merge's substance first-hand and found nothing to block on the code - the
flip commit 1ef5b6d70 is reverted (spec_pipe's default false in config/settings.toml:742 and the engine mirror
engines/qfn/include/strata/core/kernel_settings.hpp:26; every file the flip touched byte-identical to base),
bench/spec-pipe-ab/{run.sh,spec_pipe_ab.py} byte-identical to the step-2 commits, the enable-conditions report
kept per the plan, the merge adds only those three files over its first parent, bash -n + py_compile clean. What
lands is inert (no build target, no runtime path, no default change). No review record could be found anywhere:
the branch tree (git ls-tree f15178198), the branch's three commit messages, and the full history (git log --all)
were all searched; the registry file is absent, corroborated in-tree by INT-136-LIST.md:9-12 ("the file lives at
plans/q1/CARD-BATCHES.md, outside the repo, with no git copy").

What would unblock it: either (a) the manager queues the spec-pipe-default-check branch's review - the surface is
three commits and is summarised in REVIEW-RESULT.md's F1 section - and it passes; or (b) the manager records the
acceptance of the plan-named merge in place of the missing registry (the plan names this branch with its exact
scope - flip off, report + A/B script only - and every constraint is verified satisfied). Either closes F1 and the
int-14k integration merges as it stands; no coder work. The report's own open question (REPORT-int-14k.md:195-197)
and the A/B flip decision behind it remain the manager's either way.