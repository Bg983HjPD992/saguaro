# REPORT-settings-quality-page-1.md

Task: PLAN-settings-quality-page-1.md, Part 1 (1.4.1 - not rc2): the speed/accuracy table and the
"Speed and accuracy" page, no new measurements. Base: the q1-rc2 line (branch
saguaro/q1-settings-quality-page-1 off 31c4cfcd1f). CPU only. DONE - the plan's 3 steps, one commit
each, plus this report. No BLOCKED item.

## What changed

### Step 1 - config/quality.toml (commit 4b8bc7e012)
The table the page reads: one [[setting]] row per setting that changes answers (rounding level) and per
Turbo option - key, one plain sentence, the schema's default, kind ("rounding" | "turbo"), and measured
rows {card, model, speed, kl, floor_kl, date, source} (+ an optional note). 9 rows:

  rounding: p40_expert, sm61_dense_mmq, sm61_dense_mmq_skip, prefill_mmq_skip, drafting, mtp
  turbo:    turbo.available (the gate, not a shortcut), turbo.level.drop, turbo.level.skip

Numbers only from docs/, bench/results/ or CHANGELOG.md, each row naming its source; everything else
"not measured" / "not recorded". The cells with numbers (all recorded, none invented, none carried
across card classes):

  * p40_expert - Tesla P40 (sm_61): "off costs 14-22 % of decode" (CHANGELOG.md, 1.4.0, issue #34 /
    D-063) and "+1 to +6 % decode" for the register kernels themselves (CHANGELOG.md, 1.3.x, PR #25).
    No KL recorded anywhere in the three sources.
  * sm61_dense_mmq - Tesla P40 (sm_61): "prompt read +12 to +15 % (8K to 134K tokens, 2x Tesla P40)",
    Qwen4 UD-Q4_K_XL / UD-Q6_K (docs/SETTINGS.md, SAGUARO_SM61_DENSE_MMQ row). No KL recorded.
  * drafting / mtp - Tesla T4 (sm_75): "4 chats +29 % (Q4) / +16 % (Q8)" (docs/DIVERGENCE.md, QFN
    entry 2); the answer-change measurement: 1 token in 200 differed (GLM's MTP) and 4 in 200
    (DeepSeek's MTP), all at near-ties, 12-05 (docs/USING.md, Repeatable answers). No KL recorded.
  * turbo.level.drop - RX 9070 XT (gfx1201): "Maya-L +66 % (8.45 -> 13.85 tok/s), Maya-S +29 %",
    KL 0.192 on Maya-L, floor "not recorded - the source says 5x the engine's own floor"
    (docs/DIVERGENCE.md, GLM entry 1; measured at drop 3-of-8).
  * sm61_dense_mmq_skip, prefill_mmq_skip, turbo.available, turbo.level.skip - no numbers recorded in
    the three sources for them (the skip keys ARE the review's KL arms - the method, results are card
    runs); their rows carry no measured rows, and the page shows "not measured".

### Step 2 - tools/quality_check.py + tools/test_quality_check.py (commit 3a71e2f105)
The checker: the plan's three checks - every key exists in config/settings.toml (dotted paths walk the
schema's fields), every number has a source (the source's file must exist under docs/ or
bench/results/, or be CHANGELOG.md - the plan's three sources, nothing else), every rounding/turbo
setting in the schema has a row (REQUIRED, each key commented with the marker that puts it on the
list) - plus two guards: every default equals the schema's own (the files cannot drift) and a
required key's kind is pinned. `python3 tools/quality_check.py` on the shipped table: OK, 9 settings.
The REQUIRED list is the definition of "rounding/turbo setting in the schema" - a static, commented
list (the house pattern, like drafting.py's SUGGESTED), not a prose-marker scan.

### Step 3 - the page (commit 20b4c99420)
  * GET /api/quality (serve/server.py's route + Service.quality_info -> serve/quality.py): read-only.
    Per key: the value the run config's "settings" block holds (the schema's default where the block
    leaves it out - settings_schema.defaults()), whether the block names it, where to set it (the
    config's "settings" block, plus the schema's old forms via settings_schema.where_to_set - the
    plan's "this part only shows where to set it"), and this server's card class: the telemetry's card
    names (the Monitor's own reading) mapped through serve/quality.py's CLASS_PATTERNS onto the table's
    classes - "Tesla P40 (sm_61)", "RX 9070 XT (gfx1201)", "Tesla T4 (sm_75)", None when no card
    matches. Degrades, never a 500: a broken table answers table_error + empty settings; a telemetry
    hiccup answers card_class None. Nothing here writes.
  * serve/web/quality.js + the Settings wiring: a new "Speed and accuracy" section (after Model, icon
    gauge; settings.js SECTIONS/BODIES; styles in settings.css on the existing tokens). Per setting: the
    sentence, "Default X", "this server: Y" ("(default)" when the block leaves it out), where to set
    it, and the measurements - this server's card class first (its row marked "(this server)", accent
    colour), the rest in the table's order; "not measured" shown as such; the row's note and source.
    Turbo stands apart under "Turbo (lossy)" with the lossy badge on turbo.level.drop /
    turbo.level.skip (turbo.available is the gate - no badge, comment in the file). The loader refuses
    while the gate is closed (llama-swap) like the dialog's other rows, and the section loads only
    when opened - the dialog's seven asks (serve/test_dashboard.py's pin) are untouched.
  * serve/test_quality.py: the browser-free tests the other pages have (the serve/test_dashboard.py
    pattern): the endpoint against the mock engine (the table's rows, the config's values, the
    defaults, the old-forms wording, the telemetry mapping, the broken-table answer, the telemetry
    hiccup) and the page's own module in Node (the card-class-first sort, the value wording, the
    rendered rows - the lossy badge count, the card-class-first order, "not measured", the KL and note
    strings - and the unloaded note). Temp files under scratch/, never outside the worktree.

## Files

  config/quality.toml                     (new - the table)
  tools/quality_check.py                  (new - the checker)
  tools/test_quality_check.py             (new - 20 tests)
  serve/quality.py                        (new - the endpoint's data)
  serve/server.py                         (import, Service.quality_info, the GET /api/quality route)
  serve/web/quality.js                    (new - the page section)
  serve/web/settings.js                   (the section's wiring: import, SECTIONS, BODIES)
  serve/web/settings.css                  (the section's styles)
  serve/test_quality.py                   (new - 10 tests)
  REPORT-settings-quality-page-1.md       (this file)

## Tests run and their results

  * python3 tools/quality_check.py -> "OK: config/quality.toml - every row keyed, sourced and
    complete (9 settings)", rc 0.
  * python3 -m unittest tools.test_quality_check -> Ran 20 tests, OK (at the step-2 commit, and again
    at this tip after the interruption).
  * /opt/llm/saguaro/.venv/bin/python -m unittest serve.test_quality -> Ran 10 tests, OK (at the
    step-3 commit, and again at this tip; the venv's python because serve.frontend needs jinja2).
  * HIP syntax check, as instructed: python3 tools/hip_syntax_check.py --rocm
    /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch
    gfx1201 -j 16 -> "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/
    14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for
    gfx1201" - 646 files, clean (the tool prints ", N FAIL" and exits 1 when anything fails; the log
    has no FAIL line: scratch/hip-syntax-check.out). The session was interrupted at the moment the
    command returned; the tool had run to completion and written its clean summary. (This diff is
    Python/TOML/JS only - no HIP source touched; the check re-confirms the tree's state.)
  * A Node import smoke check of settings.js + quality.js (a scratch/ script, removed after): both
    modules load, Quality exports, the dialog's sections list carries the new one.
  * NOT run, per the plan: the whole tools suite, and every test module the plan does not name
    (serve/test_dashboard.py and the rest are the manager's; the section's design keeps the
    dialog's asks untouched, but that pin was not re-run here).

## Decisions and disclosures

 1. The row set (the checker's REQUIRED): the six rounding keys whose own docs say the answers can
    differ - p40_expert, sm61_dense_mmq, sm61_dense_mmq_skip, prefill_mmq_skip ("not token-identical"
    / "the review's KL arms" in config/settings.toml) - plus drafting and mtp (docs/USING.md,
    Repeatable answers: drafting's answers are "near-identical to plain greedy's but not
    bit-identical", near-ties flip, measured 12-05), plus the three Turbo keys.
 2. "sm61_pattn_scores" (the plan's list): no such key exists in config/settings.toml or anywhere in
    the tree (searched 12-23). The closest names - SAGUARO_PATTN_SM60 / the pattn_sm60 tuning
    adjuster - are bit-exact prompt-attention switches ("bit for bit the same output",
    docs/SETTINGS.md) and env/table-only, not schema settings. No row; if the manager meant a key not
    yet landed, part 2 adds it.
 3. "TC/dp4a paths" and "draft thresholds": the answer-changing switches that exist are env-only -
    none is in config/settings.toml, and the plan's own checker rule ("every key exists in
    config/settings.toml") forbids rows for them: SAGUARO_MMQ_DP4A (the P40 prompt dp4a tiles -
    measured ~5x SLOWER than the K-quant MMQ path it replaced, issue #13, docs/SETTINGS.md),
    SAGUARO_BF16_TC (the T4 tensor-core prompt path, docs/DIVERGENCE.md QFN #10), SAGUARO_ROUTE_TAIL_SKIP
    (measured and left off: Q8 solo +13.8 %, Q4 +2.1 %, KL 0.0110 at parallel 1, docs/DIVERGENCE.md
    QFN #9), SAGUARO_SELECT_SM75, SAGUARO_GDN_CHUNKED_SM75, SAGUARO_Q8_SM60 (Pascal, "not bitwise"),
    SAGUARO_GLM_PASCAL_MMQ and SAGUARO_GLM_PREFILL_ATTN_TILED (GLM on Pascal, docs/SETTINGS.md). The
    draft floor (--spec-min-p; Qwen4 0.7 -> 0.5, +3.7 %) and the spec-pipe gates are outside the
    schema, or documented exact ("the tokens are the same", docs/SETTINGS.md's SAGUARO_SPEC_PIPE row).
    If the manager wants any of them on the page, they need settings.toml entries first (a schema
    change; the checker follows it).
 4. drafter and the spec_pipe family: no rows. drafter picks which verified drafter runs (no
    documented answer change specific to the choice); spec_pipe is documented exact.
 5. hc_p40 / qkv_packed: no rows - both documented bitwise ("Bitwise the GGUF-layout kernels'
    values"). Borderline disclosed: hc_p40's auto sizing carries "the experts that fall out can
    change the text" (config/settings.toml's doc) - that is the expert-eviction interaction (the
    1.4.0 "no expert is left out unless you ask for it" change), not the kernel's arithmetic; the
    manager may want a row if it reads it differently.
 6. "The default and why" (the plan's intro): the operative specs (steps 1 and 3) ask for the
    default, not a why-field; the why rides the measured rows' notes where a source records it (e.g.
    p40_expert's "on by default again since 1.4.0-rc1", turbo drop's "measured at drop 3-of-8").
    config/settings.toml's fuller docs (the D-063 story etc.) are not duplicated onto the page - the
    manager may want the section to link or embed them.
 7. "Measured KL vs the base-vs-base floor (and vs BF16 where we have it)": the rows carry kl and
    floor_kl; no BF16-reference KL is recorded for any of these settings in the three sources (the
    harness exists - tools/qfn/bf16_ref.py, Qwen4 BF16 weights - but no run of it is written up for
    them). The BF16 column is a gate-output question (open question 5).
 8. Page placement: a Settings dialog section (after Model), not a new sidebar view - "in the existing
    style", the dialog's shell and asks untouched, tools/page_check.py's page list unchanged (a
    section is not a hash-routed page). A standalone view is a small change if the manager prefers
    (app.js routing + sidebar + page_check's list).
 9. Card classes: the table's three classes come from the measured sources; the server maps the
    telemetry's card names onto them (word-boundary matches, first matching card wins on a multi-card
    name). A box with another card answers card_class None - the page lists every measurement, none
    first, and says the class is not known.

## Open questions (the manager's calls)

 1. Row set: drafting/mtp as rounding rows (against docs/DIVERGENCE.md's "Exact" marking of the QFN
    drafting path, for docs/USING.md's measured near-tie flips) - keep, or reclassify?
 2. The env-only answer-changing switches (disclosure 3): schema entries + rows in part 2, or left
    off the page?
 3. The page's home: Settings section (as built) or a standalone view?
 4. "sm61_pattn_scores": a stale name, or a key that has not landed yet?
 5. Filling the table is the gates' job (the plan: "Values from a table the gates write ... Until
    then"): does the gate write config/quality.toml's shape (the checker then gates it), or its own
    file the page reads instead? And does the gate's table carry the BF16 column (open question: no
    BF16 KL is recorded for these settings yet)?

## GPU tests left to the manager

This plan needs none - Part 1 is the table and the page, no new measurements; everything run here is
CPU-only (the HIP syntax check included: a compile-only source check). Card work that would fill the
"not measured" cells, when the manager wants it:

  * tools/qfn/kl.py runs on a P40 for p40_expert and sm61_dense_mmq - the KL arms are already built
    (sm61_dense_mmq_skip / prefill_mmq_skip are the review's KL arms) - against the base arm and the
    BF16 reference (tools/qfn/bf16_ref.py; Qwen4 BF16 weights on a 251 GiB host, CPU).
  * Turbo drop/skip on QFN per card class (docs/DIVERGENCE.md QFN entry 15: "Gain: not measured on
    QFN"); the GLM numbers on the RX 9070 XT are recorded but the Qwen engine's are not.
  * drafting/mtp KL and near-tie counts on T4 and P40 (docs/USING.md's 12-05 measurement is the GLM
    and DeepSeek engines, not QFN).

None run here. No CUDA/HIP test binaries, no engine, no nvidia-smi load: the cards serve other work.

## Rules checked

CPU only: no GPU/CUDA/HIP test binary, no engine, no nvidia-smi load. Stayed inside the worktree:
relative paths only (the HIP check's toolchain arguments are the brief's own), temp files and logs
under scratch/ (scratch/hip-syntax-check.out; the tests' temp configs under scratch/, cleaned). One
commit per plan step, named-path adds (never git add -A; this report needed git add -f - the repo's
own .git/info/exclude lists REPORT-settings-quality-page-1.md, and the brief directs the commit). No
Co-Authored-By / Claude-Session / Assisted-by lines. No git stash, no pkill -f/pgrep -f, no cd. No
sub-agents. No questions asked. serve/qfn_engine.py untouched (and engines/qfn/serve/server.py +
tools/saguaro/extract_qfn_engine.py do not exist in this tree - the brief's rule about them is
noted, moot: the diff is serve/server.py, serve/, tools/, config/ and serve/web/ only). Ran only the
test modules the plan names (tools.test_quality_check, serve.test_quality), one at a time; the plan's
"Do not run the whole tools suite" honoured. Nothing pushed (the manager's).