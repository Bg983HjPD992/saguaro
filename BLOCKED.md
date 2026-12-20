The branch tip of `saguaro/q1-gate-longctx-capacity` (commit 7eabce4c0, the REPORT) cannot be pushed to the `saguaro` remote, and that push is the review's single FIX-FIRST finding.

## Why

- REVIEW-RESULT.md finding 1 (FIX-FIRST): the plan's closing line (PLAN-gate-longctx-capacity.md:16) requires "push", and the remote is one commit behind - `git ls-remote saguaro` shows `refs/heads/saguaro/q1-gate-longctx-capacity` = bd9d4368e while local HEAD is 7eabce4c0. The review's fix is "push `saguaro/q1-gate-longctx-capacity`"; the review ruled out BLOCKED.md only on the assumption the push was available from this worktree. It is not.
- This run's permission rules deny `git push*` (the tool call is refused by the harness), so the push cannot be executed here. Working around the denial (another command form, another tool, editing the run's own permission rules) would circumvent a deliberate guardrail and was not done.
- The alternative the review allowed - editing REPORT-gate-longctx-capacity.md:4-7 to stop claiming the branch is pushed - is not taken: the plan says push, so the claim must become true, not be weakened.

## What was tried

- `git ls-remote saguaro refs/heads/saguaro/q1-gate-longctx-capacity refs/heads/saguaro/q1-gate-longctx-capacity-14` - confirmed the remote state (bd9d4368e / e4456a30c): the -14 branch is fully pushed, the main branch is missing its tip.
- `git push saguaro saguaro/q1-gate-longctx-capacity` - refused by the permission rules (pattern `git push*` denied). No other push path was attempted, per above.

## What would unblock it

- Run this branch in an environment where `git push` is allowed, then: `git push saguaro saguaro/q1-gate-longctx-capacity` (fast-forward bd9d4368e -> 7eabce4c0), or
- The manager pushes the branch from a checkout with push rights: `git push saguaro saguaro/q1-gate-longctx-capacity`.

## State left behind

- Working tree was clean when this was written; nothing else was changed.
- The review's two nits and FIX-REPORT.md are NOT done: this run stopped at the blocked FIX-FIRST step per the standing order ("write ./BLOCKED.md ..., commit it with git add -f, and stop"). For the next run: nit 2 (fixtures lack the engine lines the parsers consume) needs a real gate-run engine log - the manager's call, per the review; nit 3 (the gate's host bound ignores the engine's pin cap, engines/qfn/include/strata/core/kv_ctx_guarantee.hpp:63 vs tools/release_gate.py:482-494) is a cheap code fix in tools/release_gate.py plus a test in tools/test_release_gate.py, with `python -m unittest tools.test_release_gate` (the plan's only test module) re-run after.
- No GPU was touched; no test was run (nothing changed).