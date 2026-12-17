# REVIEW-RESULT-spec-docs-in-repo

VERDICT: MERGE-WITH-NITS

Reviewed `git diff 8136ddd99080d235aed6b12d7c31070089edbab7..HEAD` (commits `7308f6f775`, `98b4d053f4`,
`7e0b1b3550`, `5ff5d1b938`) against PLAN-spec-docs-in-repo.md and REPORT-spec-docs-in-repo.md. Working
tree clean at review time. All checks CPU-only; no GPU, no engine, no `nvidia-smi`.

## Findings

### N1 (nit, correctness — no behaviour impact) — `tools/test_decisions_signed.py:99`

`BASELINE` (lines 28-68) stores each entry's **sha256 hex digest**, but `check()` compares
`_digest(old) == _digest(line)` — it re-hashes the already-hashed value, so the comparison can never
match (verified: `BASELINE["D-001"] == _digest(line)` is True, `_digest(BASELINE["D-001"]) ==
_digest(line)` is False). Consequences:

- The "unchanged since the move" fast path (line 99-100) is dead code against the real BASELINE: every
  real entry is treated as "changed" and re-checked for a signature. Since all 39 entries are signed by
  Ken (and `test_every_entry_is_signed_by_ken` pins that), enforcement is **strictly stronger** than
  documented — no test passes or fails differently than intended, and I could construct no case where an
  unsigned change slips through.
- The `CheckTests` fixtures (lines 124-127) use a baseline of **raw row text**, not hashes, so the unit
  tests exercise a different baseline format than production and cannot catch this mismatch — which is
  why 8/8 pass despite the bug.
- The docstring (lines 6-11) and the inline comment (line 100) describe a mechanism the real BASELINE
  does not implement.

Fix when touched: compare `old == _digest(line)` at line 99, or store raw lines in BASELINE. Not a
merge-blocker: the VER-5 guarantee holds today and the plan item is delivered.

### Verified clean (no findings)

- **Docs verbatim**: all five files `cmp`-identical to their `ref/` originals (SPEC.md <-
  ref/SPEC-saguaro.md, ARCH.md <- ref/ARCH-saguaro.md, DECISIONS.md <- ref/DECISIONS.md, MIGRATION.md <-
  ref/PLAN-migration.md, DECISIONS-p3.md <- ref/DECISIONS-ken-p3.md); `docs/spec/README.md` carries the
  three required points (source of truth, Ken signs alone, change = PR touching docs/spec/ that Ken
  signs) at docs/spec/README.md:3-27.
- **Item 2 grep**: no tool or test reads `ref/` SPEC/ARCH/DECISIONS any more. The 21 remaining
  `ref/...` mentions (runtime/mem headers, CMakeLists fixtures, tools/lint/layering.py:4,325,
  tools/gen_tuning_table.py:12,173, tools/measure/agent_gaps.py:2, tools/review_lint.py:2,
  tests/fixtures/mem_planner/*) are comment/docstring/print citations, not reads — the report discloses
  them as open question O2; the plan's "tools or test reading" wording does not require sweeping them.
  `tools/test_setup_qfn.py:1750` reads `ref/live-ud-q4.json`, which is not one of the five documents and
  is out of the plan's scope.
- **trace defaults**: tools/spec/trace.py:368-370 (help) and :377-378 (paths) now point at
  `docs/spec/SPEC.md` / `docs/spec/DECISIONS.md`; the docstring at :12-14 follows.
- **Tests really exercise the change**: `tools/test_spec_trace.py:85-87` writes the MiniRepo fixtures
  under `docs/spec/` and :262-263 call `trace.main(["--check", "--repo", ...])` with the **defaults**,
  so the new default paths are covered end-to-end. No assertion was weakened or removed (the diff to
  that file is the three fixture lines only).
- **`trace.py --check` reproduced**: rc 0, `129 rules, 129 DECIDED, 0 PROPOSED`, coverage 17/129
  (VER-5 now covered via the new test's `@rule` tag), 107 pending, 6 process, 0 warnings — matches the
  report's re-run claim.
- **Test modules run (one at a time, CPU only)**: `python -m unittest tools.test_spec_trace -v` → 17/17
  OK (rc 0); `python -m unittest tools.test_decisions_signed -v` → 8/8 OK (rc 0). The 39 BASELINE hashes
  all match the real DECISIONS lines (recomputed independently); all 39 rows have exactly 6 cells, so
  `signed_by_ken`'s last-cell check (tools/test_decisions_signed.py:85-88) is sound on the current log.
- **spec.lock**: only the two header comment lines changed (spec.lock:1,6); the 129 rule lines are
  untouched (`parse_lock` ignores comments; trace output above confirms 129 rules).
- **`.github/workflows/tests.yml:37`**: comment-only change.
- **Generated file**: `serve/qfn_engine.py` untouched (not in the diff).
- **Locks/threads/stdout**: no concurrency or logging changes in this diff — nothing to interleave.
- **Feature OFF**: no feature flag in this plan; the only behaviour change (trace defaults) is the
  plan's point, and every reader was moved with it.
- **Paths/secrets**: no absolute paths or secrets in any code change; the `/opt/...` strings in the diff
  are inside the verbatim MIGRATION/ARCH document text and the report's prose, not code.
- **Commits**: each numbered step is its own commit with named-path adds (step 1 `7308f6f775` = the 6
  doc files; step 2 `98b4d053f4` = the 4 tool/config files; step 3 `7e0b1b3550` = the new test), matching
  the report's table; no `git add -A` evidence, no attribution lines.

## Plan conformance

| # | PLAN item | status |
|---|---|---|
| 1 | Add docs/spec/{SPEC,ARCH,DECISIONS,MIGRATION,DECISIONS-p3}.md verbatim from ref/ + README (source of truth, Ken signs, PR process) | done — commit `7308f6f775`; all five cmp-identical (re-verified), README at docs/spec/README.md |
| 2 | trace.py --spec/--decisions defaults point at docs/spec/; every other tool/test reading ref/ SPEC/ARCH/DECISIONS moves too; trace --check rc 0 with counts reported | done — commit `98b4d053f4`; grep found no other reader (only comment citations, disclosed as O2); rc 0 and counts reproduced by this review |
| 3 | A test that fails when docs/spec/DECISIONS.md changes without a "Signed: Ken" on the changed entry | done — commit `7e0b1b3550`; 8/8 OK reproduced; carries N1 (dead baseline fast path, no enforcement loss) |

No item missing, no item deferred by the coder. The report's "Rules checked" section is present
(REPORT-spec-docs-in-repo.md:119-125).

Rules checked: VER-1, VER-3, VER-5 (docs/spec/SPEC.md; the trace's rule set — this review re-ran
`trace.py --check` rc 0 and confirmed spec.lock's 129 lines and pins unchanged; VER-5 via the new signing
test)

## GPU tests owed to the manager

None from this diff — it is docs and CPU-only Python tooling; nothing here touches a device. The standing
card-side GPU list of REPORT-int-14b.md (full CUDA + HIP gfx906 builds and card checks) is unchanged and
still owed by the manager's schedule.

## Reviewer house rules

Read-only review: REVIEW-RESULT.md is the only file written; nothing edited, nothing committed, no `cd`,
no `git stash`, relative paths only, no path outside the worktree (temp output under scratch/), no
sub-agents, no questions asked, test modules run one at a time, CPU only.