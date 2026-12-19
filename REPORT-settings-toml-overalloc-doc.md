# REPORT-settings-toml-overalloc-doc — docs/SETTINGS-TOML.md's over-allocation section to the build as it is

Plan: PLAN-settings-toml-overalloc-doc.md (base rel-140b9 = 1.4.0-beta.9, ba4dc3f9b). Docs commit: db8e67936.
Docs only — no code, no engine, no test touched. The section's stale claim (from REPORT-docs-update-overalloc.md's
open question: "The planner is not in the current build yet; the stop is owed when it lands") is answered: the
planner is in the build, and the section now describes beta.9's behaviour.

## What changed

docs/SETTINGS-TOML.md, three surfaces:

1. **The over-allocation WARNING section** (the plan's step), rewritten to the behaviour now:
   - The intro: the planner is in the build; both the setup and the update ask the engine's plan
     (`--plan --json`) for a config before they commit to it; an engine with no planner to ask goes on as before,
     and the setup's fit rules price the layouts until its engine plans (the planner today: the QFN/Qwen4
     families, families/qfn.py:20 and families/qwen4.py:24 `planner: True`; the rest `planner: False`, P7).
   - The setup's plan check: the engine the setup just built answers `--plan --settings-file <config> --json`;
     invalid shows the need against the have and the suggestions and offers the nearest valid pair (write / keep /
     go back), unattended takes (1); the one refusal is the planner offering no size at all (PLAT-5).
     saguaro.py:4786 `setup_plan_check` (its docstring's own summary), :4696 `SETUP_PLAN_CHOICES`.
   - The update's check: an over-allocated config (every card ok, only the context's full depth short of host
     RAM) warns with the numbers and goes on (D-041, beta.9's db34fa845); a config a card cannot hold stops the
     update — at a terminal the three choices, unattended it stops before switching, keeps the old release, and
     notes the block under `/health` until an update completes (D-033). saguaro.py:4456-4469 (the CTX-8 comment
     and `UPDATE_BLOCKED_CHOICES`), :5121-5160 (the branches), serve/server.py:11302-11304 (`update_blocked`
     under /health); the full flow is in docs/SETUP.md's `--update` section (docs-update-overalloc's bullet),
     which the new bullet links to.
   - At load: the engine's plan gate refuses one thing only — the model that physically cannot run, the weights
     that must stay past a card's capacity — with the one ERR-12 `config_invalid` line (need vs have per device
     and host, the largest term, the suggestions) before the weights load; an over-allocated context is never
     refused at load or anywhere (CTX-7, D-041): the load goes on, the `OVER-ALLOCATED` line warns with the
     numbers, and `/metrics`, `/health` and the Monitor page flag the part.
     engines/qfn/src/program/generate.cpp:5016-5060 (the gate), strata/core/load_plan.hpp:110-131
     (`config_invalid_line`), runtime/mem/include/saguaro/mem/planner.hpp:656-672 (`over_allocated_line`),
     generate.cpp:7723-7760 (the load's verdict point), serve/server.py:6554-6576 (`saguaro_overallocated`,
     `saguaro_overallocation_shortfall_bytes{where}`, `saguaro_pin_failed`), :9992 (`overallocated` at /health),
     serve/web/monitor.js:365-372 (the Context bar's red tail, PLAN-ctx-bar-unbacked).
   - `force_config` is withdrawn (D-041): there is no force key any more, over-allocation is reported, never
     forced, and a config still naming it gets one warning line and is otherwise ignored.
     tools/settings_schema.py:66-70 (`REMOVED_KEYS`), engines/qfn/include/strata/core/settings_file.hpp:140-151
     (the one-warning-else-ignored path).
   - Runtime: memory pressure meets the give-way first (fixed order, heartbeats); a conversation that grows past
     the guaranteed context is answered while the give-way finds room; a refusal is the last resort, never a
     crash (D-053/D-054) — the request ends with the numbers and the way out, never a wait for ever and never
     the OOM killer, because the engine refuses a pin that would cross the host reserve before the kernel's OOM
     killer would act. ContextTooLong stays the one size refusal at admission. The retryable-503 disclosure
     stays (see "Kept from the old section" below).
     engines/qfn/src/core/layer.cpp:1260-1300 (`host_make_room`'s D-053/D-054 refusal),
     generate.cpp:17299-17305 (the host-RAM WARNING's "ends with the numbers - never the OOM killer"),
     serve/qfn_engine.py:3152-3161/:3216-3238 (the wait-forever bound, `ROOM_IDLE_REFUSALS_MAX`),
     :396-401 (ContextTooLong).
   - The `RAM is tight` bullet: unchanged (still true: serve/server.py:11056-11069 `warn_tight_ram`).
2. **The settings list and the precedence** (consistency with the rewritten section; disclosed below): the
   `force_config` row is gone from "the settings people change most" (the key is withdrawn, D-041: "deleted
   wherever it exists (settings, docs, tests)"), the `force_config` precedence bullet ("config file only") is
   gone, and the heading and the intro lose the count ("The 20 settings..." → "The settings..."; the list now
   has 19 rows, every one a live schema key). Leaving them would have made the page contradict its own new
   section: the list presented `force_config` as a valid setting while the section says it is withdrawn.
3. **Removed stale claims**: "Two guards work in the current build ... the rest of this section is the schema's
   contract ... its runtime lands with the migration. The release gate prints a skip line naming the two missing
   pieces until then." and "No runtime code acts on the key yet; the release gate already refuses a
   `force_config` config." — the gate carries no force_config handling any more (D-041;
   tools/release_gate.py:61, :1221-1232: the run-under-FORCED half is retired; the gate's skip line now names
   the impossible-config check's unwired step, not the planner and force_config).

## Kept from the old section, on purpose

- The retryable-503 disclosure ("The server still answers the engine's memory exhaustion with the retryable 503
  ... removing that path is an owed migration item") stays: the path is still in this base
  (serve/qfn_engine.py:404-410 `raise_bad_finish`'s vram/ram words, :385-394 `engine_refusal`'s memory branches,
  serve/server.py:1102-1112 `_memory_refusal`'s ERR-7 503, D-038/MEM-9). Its removal is p3-qe-refusals-reland
  (D-053, Ken 12-18), which is NOT an ancestor of rel-140b9 (verified: `git merge-base --is-ancestor 281ab3189
  HEAD` fails; it landed on the int-14i line after this base). Dropping the disclosure here would have repeated
  the page's original sin in the other direction.
- "The model gives memory back in a fixed order, and a request waits with heartbeats" — unchanged, still
  tree-backed.
- The `RAM is tight` bullet — unchanged, still works.

## Files changed

- docs/SETTINGS-TOML.md (commit db8e67936, +35/-20). Nothing else in the tree. No scratch/ files were needed.

## Tests run

None. The plan names no test modules, so none were run (house rule: run only the test modules the plan names).
Verification was by reading the code at the cited sites, not assumed. No test module pins docs/SETTINGS-TOML.md
(greps over tools/test_*.py, serve/test_*.py and tests/: the only docs-reading tests name docs/SETTINGS.md,
TESTING.md and the tuning docs — test_settings_doc.py, test_gen_settings_doc.py, test_docs_new_engines.py,
test_docs_testing.py, test_tuning_doc.py — none reads this page), so no doc test could regress. The one new
link, [SETUP.md](SETUP.md), resolves (docs/SETUP.md exists; the page's existing [SETTINGS.md](SETTINGS.md) links
are untouched). No em dashes added (house style: plain sentences).

No GPU work is owed and none was run: the change is docs-only, touches no C/C++/CUDA/HIP file, so the HIP syntax
check (tools/hip_syntax_check.py) has no target here; no build, no engine, no nvidia-smi, no test binaries.

## Open questions

- **docs/SETTINGS-TOML.md's "Where the file lives" section is stale in its own right** (out of this plan's
  scope, left alone): lines 13-16 still say "The start does not run the check yet. Today the enforcement point
  is the self-check", but the QFN start validates the settings block before the spawn (serve/server.py:11989
  `qfn_settings_args`, called at :12019 "a bad block stops here"; P3 item 1's wiring, per its docstring). It
  may deserve its own docs pass, like this one did.
- **docs/SETTINGS-1.4.md carries the same two stale claims** (out of scope, left alone): :12 still describes
  this page as "the 20 settings people change most" (the heading lost the count), and :43 still says
  "`force_config` is config-file only - never env, never the command line" (the key is withdrawn, D-041).
- **docs/SETUP.md's `--update` bullet** (docs-update-overalloc's, bcf463577) says the over-allocated config
  loads with "the load-line warning, the red context bar and the banner"; the banner half has no tree referent
  for over-allocation — the Monitor's over-allocation notice line was removed in 1.3.11 (serve/web/monitor.js:130-132,
  Ken 12-17: "The notice comes back once the engine reports its fixed RAM floor"). This page's section avoids
  the word "banner" and follows the code's own wording (saguaro.py:5134-5136: "the load line, /health and the
  Monitor page flag the over-allocated part"). Flagged for the manager, not changed here.
- When p3-qe-refusals-reland (D-053) lands on this line, the section's 503 sentence needs a follow-up pass
  (the memory-refusal classes become the last resort only; the ERR/BRE text stops being a 503).
- The wait-forever bound's numbers (serve/qfn_engine.py:3152 `ROOM_IDLE_REFUSALS_MAX = 2`, the third refusal
  ending the request) are described without the count ("when the need is past everything the engine can free");
  a future pass may want the count named, as the code names it.

## Rules checked

No SPEC/decision file touched; the change is docs only. D-041 (force_config withdrawn, deleted from docs
included), D-033 (the update's stop and its three choices; never silently shrink, never silently force, never
leave the service down), D-053/D-054 (the memory refusal as the last resort, never the OOM killer), CTX-7 (as
amended: report, never refuse), CTX-8, ERR-12/PLAT-5 (the physical stop's one line) are the decisions the
section describes, each read against the tree's own code and comments. No test weakened; no test module named
by the plan exists to run. House rules kept: no GPU, no engine, no nvidia-smi; no path outside the worktree;
scratch/ for temp files (none needed); relative paths only; no cd, no stash, no pkill/pgrep -f, no sub-agents,
no questions asked; named-path commits only (never git add -A); this report committed with git add -f (the
shared exclude names it); no Co-Authored-By / Claude-Session / Assisted-by lines.