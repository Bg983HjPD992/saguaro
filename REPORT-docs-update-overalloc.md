# REPORT-docs-update-overalloc — docs for what the update does with an over-allocated config (beta.9)

Plan: PLAN-docs-update-overalloc.md (base rel-140b9 = 1.4.0-beta.9, ba4dc3f9b; the behaviour is beta.9's
db34fa845). Docs commit: bcf463577. Docs only — no code, no engine, no test touched.

## What changed

docs/SETUP.md, the `--update` section: one new bullet (15 lines) after the "moves the checkout and rebuilds"
bullet, before "A stale engine is said, never compiled at a supervised start". It says, in plain words:

- The update checks each config against the new release's planner before it commits to it — the engine just
  built answers `--plan --settings-file <config> --json`. A config that fits, or an engine with no planner to
  ask, goes on as before.
- When the planner finds a config **over-allocated** — every card holds its share and only the context's full
  depth is short of host RAM — the update warns with the numbers (what is short, the context the machine
  guarantees) and goes on; the config loads with the load-line warning, the red context bar and the banner
  (over-allocation is reported, never refused — D-041). One example warning line is included.
- A config a card cannot hold still stops the update: at a terminal it offers the three choices (write the
  suggested valid context to the config, keep the config as it is, or cancel and stay on the current release);
  unattended (`--yes`, a service, no terminal) it stops before switching and keeps the old release, noting the
  block under `/health` until an update completes.

Every statement was checked against the code, not assumed:

- `saguaro.py:4493` `plan_only_overallocated` — over-allocation only when the verdict is `overallocated` and
  every device is ok; anything else invalid (a card that cannot hold its weights) still stops.
- `saguaro.py:5130-5136` — the update's over-allocated branch: `warn(...)` with `plan_shortfall_text(verdict)`
  and "the update goes on"; no block note, no stop, attended or not.
- `saguaro.py:4471` `plan_shortfall_text` — the engine `--plan --json` shape yields
  `short <GiB>, largest term: <t>, configured <g> x <ctx>, guaranteed <g> x <ctx>`, which is the example's form.
- `saguaro.py:4463` `UPDATE_BLOCKED_CHOICES` — the three attended choices, as summarised.
- `saguaro.py:7176` `unattended_start` — `--yes`, a systemd unit (`INVOCATION_ID`/`NOTIFY_SOCKET`), or no tty.
- `saguaro.py:5138-5147` + `serve/server.py:11302` — unattended stops before switching, keeps the old release,
  writes the note, and `/health` carries `update_blocked` until an update completes.
- The example's numbers are the verdict `tools/test_update_check.py:282-291` pins: `shortfall_bytes
  100216714035` → `short 93.33 GiB`, `largest_term "pinned total"`, `configured 16 x 1048576`,
  `guaranteed 16 x 742351` (100216714035 / 2^30 = 93.33, recomputed on CPU).

Scope check: SETUP.md is the only doc that describes the update's plan check. The family-descriptor section's
passing mention (now SETUP.md:522, "the same verdict `--update`'s CTX-8 check reads") is about the setup's
`setup_plan_check` and stays accurate; SETTINGS.md:291 is the `SAGUARO_UPDATE_FROM` cancel-path row; WINDOWS.md
describes the general update flow, not the plan check. None needed a change.

## Files changed

- docs/SETUP.md (the new bullet; committed in bcf463577)
- nothing else in the tree. No scratch/ files were needed.

## Tests run

None. The plan names no test modules, so none were run (house rule: run only the test modules the plan names).
Verification was by reading saguaro.py and serve/server.py, and by the example's numbers matching
tools/test_update_check.py's pinned verdict. The doc tests that read SETUP.md were read, not run: the change is
an additive bullet — it adds and removes no heading (no anchor moves, so test_tuning_doc's links hold), removes
no string test_docs_new_engines pins, and touches neither TESTING.md's link (test_docs_testing) nor the systemd
section (test_setup_memlock).

## Left to the manager

No GPU work is owed: the change is docs-only and changes no behaviour. The documented behaviour is beta.9's
(db34fa845), already on the branch. If a real-system confirmation is wanted, it is an attended `--update` on an
over-allocated config (the warn-and-go-on line) and one a card cannot hold (the stop + `/health` note) — both
are the manager's call, not owed by this plan.

## Open questions

- **docs/SETTINGS-TOML.md's over-allocation section is stale** (out of this plan's scope, left alone). Lines
  89-90 still say "The planner is not in the current build yet; the stop is owed when it lands", and 83-85 "its
  runtime lands with the migration". Since beta.9 the planner is in the build — the update's plan check and the
  setup's `setup_plan_check` both read it. The section describes the schema's CTX-3 contract at setup/load, a
  different path from the update's, so it was not touched here; it may deserve its own docs pass.
- The example warning line is wrapped across three lines in the doc for readability; the real line is one
  (long) `warn(...)` output. Noted in case the manager wants it verbatim on one line.

## Rules checked

No SPEC/decision file touched; the change is one docs bullet. No test weakened; no test module named by the
plan exists to run (the plan names none). House rules kept: no GPU, no engine, no nvidia-smi; no path outside
the worktree; scratch/ only for temp files (none needed); relative paths only; no cd, no stash, no
pkill/pgrep -f, no sub-agents, no questions asked; named-path commits only (never git add -A); no attribution
lines.

One disclosed deviation, the house pattern (precedent REPORT-ninja-tq-cuh-dup): the shared info/exclude names
REPORT-docs-update-overalloc.md (git check-ignore confirms), and tools/test_repo_tidy.test_no_task_files_tracked
fails on a tracked task report — but the run instruction says to write and commit this report, so it is
committed per the run instruction, force-added by named path past the exclude; the deviation is the tracking
status only. If the manager prefers the untracked convention, `git rm --cached REPORT-docs-update-overalloc.md`
leaves the file on disk and the status clean.