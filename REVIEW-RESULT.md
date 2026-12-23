VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT.md - settings-quality-page Part 1 (base 31c4cfcd1f, tip 9c69fd3653)

Reviewed `git diff 31c4cfcd1f98b2f036caf0a5ae25d2571d3465a9..HEAD` (4 commits, 10 files, +1290/-2) against
PLAN-settings-quality-page-1.md and REPORT-settings-quality-page-1.md. Verdict first: MERGE-WITH-NITS - no
correctness bug found; the nits and the manager's open questions are below.

## What I ran myself (all CPU-only, inside the worktree)

* `python3 tools/quality_check.py` -> "OK: config/quality.toml - every row keyed, sourced and complete
  (9 settings)", rc 0.
* `python3 -m unittest tools.test_quality_check` -> Ran 20 tests, OK (the plan names this test: item 2's
  "with a test").
* `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_quality` -> Ran 10 tests, OK (the plan names
  these: item 3's "browser-free tests as the other pages have"; the venv python because serve.frontend needs
  jinja2). Ran one at a time; the plan's "Do not run the whole tools suite" honoured - no other module run.
* HIP syntax check, as the brief directs: `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  -> rc 0, "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14,
  scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" (log:
  scratch/review-hip-syntax-check.out). Confirms the report's claim. Compile-only; no GPU touched.
* CUDA build: the plan names none and the diff touches no CUDA/HIP source (Python/TOML/JS/CSS only), so
  there is no CUDA build to run here.
* GPU tests left to the manager: none - the plan needs none (Part 1 is the table and the page, no new
  measurements). The report's card-work list (KL arms on P40, Turbo drop/skip on QFN per card class,
  drafting/mtp KL on T4/P40) is future measurement work, not a check of this diff. I ran no CUDA/HIP test
  binary, no engine, no nvidia-smi load.

## Brief's checks

* Correctness: read every changed file. No bug found. Endpoint route is inside do_GET behind
  `self._authorized()` like its neighbours (serve/server.py:10190-10195); `models.read` returns {} on a
  missing/broken config (serve/models.py:1052-1058) so a bad config cannot 500 the page; a broken table
  answers `table_error` + empty settings and a telemetry hiccup answers `card_class` None
  (serve/quality.py:111-141, both tested). `card_class_of` splits on "+" matching the telemetry's
  "name + name" join (serve/telemetry.py:1136). Defaults are pinned to the schema by the checker
  (tools/quality_check.py:157-161), so the table cannot drift from config/settings.toml.
* Behaviour with the feature OFF: the diff is purely additive - one import, one Service method, one GET
  route in serve/server.py; one SECTIONS/BODIES entry and one import in serve/web/settings.js; new CSS
  classes only. No existing path changes; the section loads only when opened and its loader refuses while
  the gate is closed (serve/web/quality.js:61), like the dialog's other rows. No feature flag exists to
  switch off; the section is the feature.
* Locks/threads/stdout: `quality.info` acquires no lock; it calls `telemetry.snapshot()`, which takes
  telemetry's own lock non-nested (serve/telemetry.py:1258-1263) - the established handler pattern. The
  new code writes no stdout. No nested acquire anywhere in the diff.
* Generated file: serve/qfn_engine.py is untouched by the diff (empty `git diff --stat` for it). The
  report's note that engines/qfn/serve/server.py and tools/saguaro/extract_qfn_engine.py do not exist in
  this tree is accurate (verified with ls).
* Tests really exercise the change: serve/test_quality.py drives a real HTTP server with the real
  MockEngine, the shipped table and a real run config under scratch/, asserting the shipped payload's
  values, defaults, old-forms wording, telemetry mapping and both degrade paths; serve/test_quality.py's
  Node class renders the real serve/web/quality.js (card-class-first sort, value wording, rendered rows,
  lossy-badge count, unloaded note). tools/test_quality_check.py pins each lie the checker must catch, and
  pins every REQUIRED key against the real schema. No existing test was changed, refused or weakened - the
  diff adds test files only.
* Paths outside the repo / secrets: the new code reads only ROOT-relative paths (config/quality.toml,
  config/settings.toml, the sources it names); tests write only under scratch/ and clean up. No secrets in
  the diff. The HIP check's toolchain arguments are the brief's own CLI arguments, not repo code.
* Numbers spot-checked against their cited sources (the plan's "only numbers already recorded"):
  "14-22 %" (CHANGELOG.md:78), "+1 to +6 %" (CHANGELOG.md:562), "+12 to +15 % ... 2x Tesla P40"
  (docs/SETTINGS.md:2544,2961), "4 chats +29 % (Q4) / +16 % (Q8), Lamina +0..7 %" (docs/DIVERGENCE.md:516,
  QFN entry 2), "Maya-L +66 % (8.45 -> 13.85 tok/s), Maya-S +29 % ... KL 0.192 (5x the engine's own floor)"
  (docs/DIVERGENCE.md:33-34), "1 token in 200 / 4 in 200, measured 12-05" (docs/USING.md:49-50). All match;
  none invented, none carried across card classes; the checker enforces the source rule mechanically.
* "sm61_pattn_scores" (the plan preamble's list): verified absent from the whole tree (grep over
  config/settings.toml, serve/, engines/ - no match). The TC/dp4a and draft-threshold switches the preamble
  names are env-only (SAGUARO_MMQ_DP4A, SAGUARO_BF16_TC, SAGUARO_ROUTE_TAIL_SKIP etc. appear in docs but
  not in config/settings.toml; the spec_pipe family's own docs say "the tokens are the same"). The plan's
  own item 2 ("every key exists in config/settings.toml") forbids rows for them, so the coder's row set is
  forced by the plan's own rules and is disclosed (REPORT disclosures 2-3, open questions 2 and 4) - a
  manager scope call, not a coder omission. The six rounding keys whose schema docs say the answers can
  differ (p40_expert, sm61_dense_mmq, sm61_dense_mmq_skip, prefill_mmq_skip, drafting, mtp - the first
  four's own docs carry "not token-identical"/"the review's KL arms") and all three Turbo keys have rows;
  qkv_packed/hc_p40 are documented bitwise (disclosure 5, borderline disclosed either way).

## Plan conformance

| # | Plan item | Status | Commit |
|---|-----------|--------|--------|
| 1 | config/quality.toml: one row per answer-changing setting and per Turbo option (key, sentence, default, kind, measured rows {card, model, speed, kl, floor_kl, date, source}); only recorded numbers, each sourced, else "not measured" | done | 4b8bc7e012 |
| 2 | Checker in tools/ with a test: every key exists in config/settings.toml, every number has a source, every rounding/turbo schema setting has a row | done | 3a71e2f105 |
| 3 | Web app: "Speed and accuracy" in the existing style via a small read-only endpoint; per setting the sentence, default, this server's value, this server's card class first; "not measured" shown as such; Turbo apart, marked lossy; shows where to set it; browser-free tests | done | 20b4c99420 |
| 4 | REPORT-settings-quality-page-1.md at the end | done | 9c69fd3653 |
| - | Base off saguaro/q1-rc2 (31c4cfcd1f); one commit per step; CPU only | done | branch off 31c4cfcd1f; 3 step commits + report commit |

The plan names no PLAN-UPDATE / RCA as binding. No required item is left undone or parked by the coder;
the report's five open questions are manager scope calls the plan itself cannot settle (row-set
classification of drafting/mtp, env-only switches, page placement, the absent sm61_pattn_scores, and the
gate's future table shape) - each verified accurate above.

## Findings by severity

### Nits (no fix needed to merge)

1. config/quality.toml:104,130 - model string "Qwen3.8-Flash-Next Q4 / Q8 (the source names them so)":
   the cited source (docs/DIVERGENCE.md:516, QFN entry 2) names only "Q4 and Q8"; the model name rides
   from the QFN section's context (the QFN engine serves Qwen3.8-Flash-Next, docs/AMD_SAGUARO.md:279).
   The parenthetical overstates the source slightly; the numbers themselves match.
2. serve/web/quality.js:62 - `api("api/quality").then(setQ)` has no unmount guard: a response landing
   after the dialog closed calls setQ on an unmounted component. The identical pattern is the house style
   (serve/web/settings.js:70,421), so consistent, harmless in preact; a part-2 cleanup at most.
3. Page placement: the plan's word is "page"; the coder built a Settings dialog section (after Model),
   disclosed (REPORT disclosure 8) with a standalone view offered as a small change. All of item 3's
   substance (endpoint, per-setting display, card-class-first, lossy marking, where-to-set, browser-free
   tests) is present either way; the manager's open question 3 decides if a sidebar view is wanted.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not in this worktree; the diff adds a
read-only table, endpoint and page section and changes no rule-governed path - the settings schema,
engine, kernels and settings readers are untouched).