VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT - docs-update-overalloc (local agent, read-only)

Read-only review of `git diff ba4dc3f9b..HEAD` (bcf463577 the SETUP.md bullet, f74af8774 the report) against
PLAN-docs-update-overalloc.md and REPORT-docs-update-overalloc.md. Docs-only: one additive bullet in docs/SETUP.md's
`--update` section (docs/SETUP.md:338-352) plus the report. No code, no engine, no generated file, no test touched.
Every load-bearing claim re-verified at the source. The plan names no test modules, so none were run; the doc tests
that read SETUP.md were read, not run (the bullet is additive and breaks none - see Clean checks).

## Findings (by severity)

### M1 - MEDIUM - the bullet's "and the banner" names a notice this build no longer shows (inherited from the plan)

docs/SETUP.md:342 says an over-allocated config "loads with the load-line warning, the red context bar and the banner".
The load-line warning and the red context bar are real; the over-allocation **banner** is not. The Monitor page's red
over-allocation notice line was removed in 1.3.11 - commit 0746e1557 ("remove the over-allocation notice line ... the
Context bar's red tail stays", Ken 12-17), an ancestor of this base (verified: `git merge-base --is-ancestor 0746e1557
ba4dc3f9b`). In the current build the Monitor page flags the over-allocated part only through the Context bar's red
tail (serve/web/monitor.js:454-461, the `c-unbacked` segment); the Banners() list (serve/web/monitor.js:128-162)
carries no over-allocation entry, and the comment at serve/web/monitor.js:130-132 says the notice "comes back once the
engine reports its fixed RAM floor".

The same stale "banner" wording is in the plan itself (PLAN-docs-update-overalloc.md:7, "the red context bar and the
banner") and in the pre-existing code comment saguaro.py:5132 ("loads with the warning, the red bar and the banner"),
so the coder copied the plan's wording verbatim - this is plan/comment staleness the docs inherited, not a coder
deviation. It is not FIX-FIRST: every plan item is done (below) and the coder documented exactly what the binding plan
says. For the manager: drop "and the banner" from the bullet (and from the plan and the saguaro.py:5132 comment), or
mark the banner as pending the engine's fixed-RAM-floor report. The rest of the bullet and the example warning line
are accurate (Clean checks).

### Nits / observations

- N1 The example warning line is wrapped across three lines (docs/SETUP.md:345-347); the real `warn(...)` output is one
  long line. Disclosed in the report (REPORT-docs-update-overalloc.md:72-73). Cosmetic.
- N2 The report's SETTINGS-TOML.md staleness open question is real and correctly scoped out: docs/SETTINGS-TOML.md:84
  and :89-90 still say the planner "is not in the current build yet" / "its runtime lands with the migration", but since
  beta.9 both the update's plan check and the setup's setup_plan_check read it. It describes the schema's CTX-3
  setup/load contract - a different path from the update's - so leaving it was right; it deserves its own docs pass.
- N3 The report's disclosed deviation (REPORT-docs-update-overalloc.md tracked past the shared gitdir's info/exclude,
  force-added by named path) is accurate - `git check-ignore --no-index` confirms the exclude names it. Note
  tools/test_repo_tidy.test_no_task_files_tracked was already failing at the base (24 tracked REPORT-*.md task files);
  this commit adds a 25th, it does not cause the failure. House pattern, disclosed.

## Clean checks (file:line)

- No behaviour change: docs-only diff (docs/SETUP.md + REPORT). The documented behaviour is beta.9's (db34fa845),
  already in the base ba4dc3f9b; no code path is touched, so the feature-OFF path is byte-identical by construction.
- The update's plan check matches the docs: saguaro.py:5127-5136 (verdict None -> "goes on as before" :5128-5129;
  over-allocated -> warn-and-go-on :5130-5136; else invalid -> stop :5137-5161). plan_only_overallocated
  saguaro.py:4493-4500 (the `overallocated` flag AND every device ok). plan_shortfall_text saguaro.py:4471-4490.
  UPDATE_BLOCKED_CHOICES saguaro.py:4463-4468 (the three attended choices, as summarised). unattended_start
  saguaro.py:7176-7189 (--yes / systemd INVOCATION_ID-NOTIFY_SOCKET / no tty). The unattended stop keeps the old
  release and writes the note saguaro.py:5138-5161; /health carries update_blocked serve/server.py:11302-11304.
- The engine command the docs name is the real one: saguaro.py:4534 `exe --plan --settings-file <cfg> --json`.
- The example's numbers match the pinned verdict: tools/test_update_check.py:282-291 (shortfall_bytes 100216714035 ->
  "short 93.33 GiB", recomputed 100216714035 / 2^30 = 93.33; largest_term "pinned total"; configured 16 x 1048576;
  guaranteed 16 x 742351), and the example line is the real warn output saguaro.py:5134-5136 with that verdict. The
  config name saguaro-glm.json matches the test's backup glob tools/test_update_check.py:314.
- Scope: SETUP.md is the only doc describing the update's plan check. docs/SETUP.md:522 (the family-descriptor passing
  mention, the setup's setup_plan_check) stays accurate; docs/SETTINGS.md:291 is the SAGUARO_UPDATE_FROM cancel-path
  row; docs/WINDOWS.md has no plan check. None needed a change (grep-verified).
- Doc tests that read SETUP.md are unaffected (read, not run - the plan names no test modules): test_tuning_doc (the
  bullet adds/removes no heading, so TUNING.md's anchors hold); test_docs_new_engines (additive, removes no pinned
  string, adds no markdown link, adds no upstream name); test_docs_testing (the "](TESTING.md)" link untouched);
  test_setup_memlock (the bullet sits in "## Running under llama-swap / systemd" docs/SETUP.md:316, not the
  "## Running Saguaro as a systemd service" section docs/SETUP.md:265 it reads). The other tests that name SETUP.md
  (test_changed, test_golden, test_rename_upstream, test_family_descriptors, test_setup_quant_choices,
  test_update_cli, serve/test_paul_kv_giveway) use it as a filename or reference it in comments and read no
  --update-section content; the additive bullet touches none of their pins.
- Generated file: serve/qfn_engine.py untouched (the generator rule is vacuous).
- No paths outside the repo, no secrets in the diff (every reference is relative).
- Commits bcf463577 / f74af8774: named paths, no Co-Authored-By / Claude-Session / Assisted-by trailers.

## Plan conformance

| # | Plan requirement (PLAN-docs-update-overalloc.md) | Status |
|---|--------------------------------------------------|--------|
| 1 | Docs only: docs/SETUP.md and any doc describing `--update`'s plan check (ref/setup-md-lines.txt) | done (bcf463577 - SETUP.md only; the scope grep above confirms no other doc describes the update's plan check) |
| 2 | Say what beta.9 does: over-allocated config -> the update warns with the numbers and goes on, the config loads with the load-line warning / red context bar / banner (D-041); a config a card cannot hold still stops (attended three choices; unattended keeps the old release, note under /health) | done (bcf463577) - every clause re-verified above; see M1 for the one inherited stale word ("banner") |
| 3 | In plain words, with one example warning line | done (bcf463577 - the bullet plus the example at docs/SETUP.md:345-347) |
| 4 | Check every statement against saguaro.py (plan_only_overallocated, the update_blocked path) | done (REPORT-docs-update-overalloc.md:25-37 names saguaro.py:4493 / 5130-5136 / 4471 / 4463 / 7176 and serve/server.py:11302; all re-verified here) |
| 5 | REPORT-docs-update-overalloc.md | done (f74af8774) |

No required item is undone or pushed to later, and the plan names no PLAN-UPDATE / RCA as binding, so there is no
FIX-FIRST trigger. The one substantive finding (M1) is a stale word inherited from the plan, not a skipped item.

Rules checked: none touched (the change is one docs bullet; plans/arch-next/SPEC-saguaro.md is absent from this
worktree, as in the prior reviews, so no SPEC rule's behaviour is engaged).

GPU work owed to the manager: none - the change is docs-only and changes no behaviour; the documented behaviour is
beta.9's (db34fa845), already on the branch. (An attended/unattended real-system `--update` confirmation, if wanted,
is the manager's call, as the report notes.)

tools/review_lint.py: OK on this file (run before committing). REVIEW-RESULT.md is the only file written (named-path
add past the shared gitdir's exclude, the house pattern); no code edited; no GPU/engine/nvidia-smi; relative paths
only; nothing outside the worktree; no cd / cd .. / git stash / pkill -f / pgrep -f; no sub-agents; no questions
asked; no git add -A; no attribution lines.