# Report: docs-pass-rest — the pages the first docs pass read only in part (rc2, docs only)

Branch saguaro/q1-docs-pass-rest, base 9382951dde (saguaro/q1-rc2 lineage). Commits, one per edited page:
8279180990 (USING), c47a2f8335 (TUNING), 7e53c29907 (WINDOWS), 68f2e9d904 (HY4-FLASH). Not pushed.
The other five pages — AMD_SAGUARO, INKLING2-MINI, BENCHMARKS, FEATURES, SETTINGS — were read whole and every
checkable claim verified against the code; none needed a correction, so they carry no commit (findings and the
two interpretation calls are below). Same rules as ref/REPORT-docs-pass-rc2.md's pass: each claim checked against
the CODE, never another page; flags against --help and the reading code; defaults from the settings registry and the
reading code; file names and sizes from tools/*/models.json and download.json. Docs only — no code edited, no GPU work.

## Corrections (page | claim | what the code says | changed to)

| Page | Claim (before) | What the code says | Changed to |
|---|---|---|---|
| USING | the saved-provider list named eight APIs | data/api-prices.json tracks ten (qwen4 = Qwen Cloud, nemochonk = Mistral, ...); the list had dropped two | the list gains Qwen Cloud's and Mistral's |
| USING | thinking is a flat Off / Low / High / Max | serve/web/state.js THINK_LEVELS is per model family (qfn Low/Medium/XHigh no Off; hy4 Off/High; minimax adds Auto/Medium; ik2 own; qwen4 adds XHigh) | thinking levels are the model's own, not one universal set |
| USING | the supervisor's 409 list includes /api/savings/live | serve/server.py:10321-10325 excludes /api/savings/live on purpose (it needs no restart) | /api/savings/live removed from the 409 prose list (its table row stays — test_api_doc pins it) |
| USING | the /v1/cache/clear row carried "Basalt #2576" | an internal codename, not a user-facing reference | the internal reference removed from the row |
| TUNING | calibration keeps a flat "over 3%" margin | the keep-margin is per engine: 3% Qwen (strata.py:36, qfn.py:38) and GLM (glm.py:48), 5% DeepSeek GPU grouping (ds4_tp.py:47), a prompt-speed margin for MiniMax's chunk (mm3_prefill.py WIDE_GAIN) | the sentence now says the margin per engine |
| TUNING | --bench reads an 8K prompt | tools/maya_bench.py PROMPT_SIZES = (2048, 8192) — it reads 2K and 8K | --bench reads 2K and 8K prompts |
| TUNING | two per-architecture bullets said "since K1" / "since PA9" | internal milestone ids (K1 = 24ee93d3bb Turing-defaults; PA9 = the pre-env-ban Pascal milestone) | the ids removed; the "ON by default" claims unchanged and true |
| WINDOWS | a line pointed at "the speed table above" | the page has no tables and no SPEEDS.md link, so the phrase pointed at nothing | the dangling reference removed ("#63" kept — a public ksanislo/saguaro issue ref) |
| HY4-FLASH | the Elastic K/V bullets carried "(G3/G4)", "(since G4)", "(G12)", "since P125w", "**G15:** the 12-01 sweep's", "**G16:** the 12-02 re-check" | internal work-package / milestone ids (P125w is tied to PLAN-p125w-glm-hip-lazy, src/core/glm_model.cu:918; G15 is "1.2.6's G15 card fix", src/core/glm_memory.hpp:423) | the ids removed; the technical content of both AMD bug-fix notes kept ("An RX 9070 XT refused ...", "A re-check passed ...") |

Public issue / PR refs and build-provenance were kept throughout, per the rc2 precedent (rule: a number keeps its
hardware/model/conditions beside it or goes; issue refs are provenance, not task ids): USING/TUNING's "issue #4",
"GitHub #1"; HY4-FLASH's upstream PRs #1122, #1026, #1100 and "upstream #1310, #1312" (real upstream PRs —
CHANGELOG.md:2616 "#1026, #1156"; git log "upstream #1310"/"#1312", "Merge pull request #1312 from
merbanan/pr/hy4-rms-split"); BENCHMARKS' issue refs, commit hashes and the reporter handle Bg983HjPD992.

## Pages read whole, verified against the code, no edit needed

- **AMD_SAGUARO.md** — every named switch exists (SAGUARO_HIP_ALLOW_ROCM6, GLM_EXPERT_HELPER, HY4_KV_VRAM_ELASTIC,
  HY4_AMD_RECOMMENDED, MM3_DIRECT, GPU_FLUSH_ON_EXECUTION, GLM_PARALLEL_LOAD, GLM_DEVS, DS4_ELASTIC_TAKE/_CONV,
  GLM_PREFILL_MB, GLM_RAM_GB); the defaults are right (GLM_START_HEARTBEAT_S 20, GLM_PREFILL_SUB 256,
  DS4_ELASTIC_BUDGET_MB 256, GLM_MTP_DECODE on gfx115x); every --model id resolves ("Maya-L" is a GLM download name);
  the test-pinned "16-23 GB RDNA 3 / 4" is present. No internal task ids / D-0xx / plan names on the page. Two
  findings for the manager (below) — no AMD measurements of mine to add, so no edit.
- **INKLING2-MINI.md** — tools.test_docs_new_engines OK (7); every test-pinned string/value matches
  IK2F.MEASURED / MEASURED_AMD / layout; all ten SAGUARO_IK2_* switches exist; tools/strata_tokenizer.py,
  tools/ik2/kl.py and tools/ik2/chat_template.jinja exist; the --parallel cap of 8 (families/ik2.py); every file size
  matches tools/ik2/download.json to the byte (GGUF 17.63 GB, vision 0.642 GB, drafter 0.402 GB, packs
  19.35/14.35/10.47, total ~18.3 GB); "Apache 2.0" present. No internal refs. No findings.
- **BENCHMARKS.md** — the --bench method matches tools/maya_bench.py (DECODE_TOKENS 256, "3 answers of 256 new tokens
  (greedy)", PROMPT_SIZES (2048, 8192), PARALLEL_NS (1, 2, 4), "--bench-parallel off skips it"); saguaro-bench.json
  matches its writer at saguaro.py:9136-9152 ("schema": 1, "config": the resolved full path, "commit"/"version",
  "results" as [median, min, max], "turns" through serve/turn_record.py — "the one turn-record schema the server's
  GET /metrics/turns uses too"; labels decode 1 / prompt 8K #2 / parallel 4 #3 at maya_bench.py:940,941,1074). Every
  flag/switch named as a condition exists; every model family name is real; links/anchors resolve. No internal refs.
- **FEATURES.md** — a developer traceability matrix (its header: "the complete list of what this repo has built" the
  new-model checklist compares "row by row"; "Every yes cites a commit"; sourced from git log). All 113 SAGUARO_*
  switches named exist, or the page correctly says they are gone (SAGUARO_Q36_* "dropped" — only in old
  tests/fixtures; SAGUARO_PARALLEL_SOLO "retired" — CHANGELOG.md:1076 "are gone"; SAGUARO_MM3_HOST_STAGE is real,
  src/mm3/mm3_model.cu:3155). The prominent defaults are right (EVEN_CHUNKS on, LAYER_PAUSE on, MMQ_KQ / NO_LARGEPAGES
  / YARN_ELASTIC "on by default since PA9", FAST_LANE_MAX 96, READ_YIELD _CHUNK 2048 / _STARVE_S 20, MM3 chunk 1024,
  IK2 chunk 2048). No wrong claim. No edit — see the interpretation note below.
- **SETTINGS.md** — a settings reference: hand-written intro + SAGUARO_* env table (lines 1-2886), then a generated
  section (2887-3001) rendered from the live registry config/settings.toml by tools/gen_settings_doc.py. The generated
  section is IN SYNC (`gen_settings_doc.py --check` exits 0; tools.test_gen_settings_doc 17 OK, 105 keys). The
  p40_expert row is correct (registry settings.toml:845-849 default = true). No host paths on the page. Row defaults
  spot-checked correct (STALL_WARN_MS 1500, TURN_SAVE_DELAY_S 120 — generate.cpp:20426-20428, MAX_BODY_MIB 256,
  PRIORITY_IDLE_S 5). The api_key/host/allow/cors_origins block-refusal is stated (line 2891). No wrong claim. No edit
  — see the interpretation note below.

## The five new-since-rc2 items — checked, correct everywhere they bear on these pages

1. **Skipping rarely used experts is off by default (SAGUARO_ROUTE_TAIL_SKIP)** — engines/qfn/src/core/expert_source.cpp
   :5548-5556 (unset -> 0; only >0 and <10 taken); generate.cpp:14034 "OFF by default on every build (D-064)". It is
   not named on any of the nine pages, so there was nothing to correct here; the out-of-scope pages that do name it
   (CHANGELOG, RELEASE-1.4.0, DIVERGENCE) say "off by default" correctly.
2. **p40_expert is on by default on a P40** — engines/qfn/include/strata/core/kernel_settings.hpp:44
   `bool p40_expert = true`; config/settings.toml:845-849 default = true. The SETTINGS.md rows (2562, 2931) say
   default true. Correct.
3. **--update moves renamed switches into the "settings" block** — tools/migrate_renamed_env.py + saguaro.py do_update.
   Not in these pages' prose; nothing to correct.
4. **api_key / allow / host / cors_origins inside the block stop the start** — tools/settings_schema.py:519
   CONNECTION_KEYS, connection_refusal() :595; the start refuses. SETTINGS.md's generated intro (line 2891) says a
   start "does not start when it is api_key, host, allow or cors_origins". Correct.
5. **The measuring tools use the block** — tools/qfn/kl.py:234-235 and tools/qfn/speed.py build their args through
   settings_schema.qfn_settings_args. Correct.

## Findings for the manager (wrong or incomplete — not fixed; docs only, and no GPU here)

1. **AMD_SAGUARO.md "What runs on AMD" table is incomplete.** It lists eight models but omits ERNIE-5.5-Flash,
   Muse-Glimmer-1.5-30B and NemoChonk, although all three are offered families with "hip" in BACKENDS
   (families/ernie.py:33, glimmer.py:51, nemochonk.py:56) and the README's Tested-on table shows ERNIE ✓ on the
   RX 9070 XT. The page's own note says to keep the table and the README in step. I have no AMD measurements for the
   three, and a number without its hardware/conditions goes (rule), so I did not add rows — the manager should add
   the correct rows (or confirm the omission is deliberate).
2. **AMD_SAGUARO.md "Confirmed working" section (lines 604-606) looks truncated.** It ends mid-list at "- Model :
   Maya-S24, 1M context" with no result, and "decokerized Ubuntu Linux" (line 605) reads like a typo. I cannot
   complete test results I do not have; the manager should finish or verify the section.
3. **FEATURES.md file:line citations have drifted from current HEAD.** The matrix / dev-state / dropped-work cells cite
   file:line evidence that was accurate at the page's anchor ("A code reading of saguaro/dev (base 4d9f70d28, every
   cell checked in the code)", line 560) but has moved as the code evolved (e.g. the IK2 default chunk is now
   ik2_main.cu:12157, not :11327; the QFN-restore-thread and GLM-Reader citations now show different code). Expected
   for a point-in-time developer matrix; the durable values behind the citations are correct (verified). Not re-verified
   line by line — hundreds of citations in a living table.
4. **Internal ids remain on FEATURES.md and SETTINGS.md** (see the interpretation note). Flagged so the manager can
   decide on a future registry / developer-doc cleanup; not stripped in this docs pass.

## Interpretation calls (judgement — flagged for the manager)

- **FEATURES.md and SETTINGS.md keep their internal provenance.** The plan's "no task ids, D-0xx, plan names or host
  names" sits in the "Plain short sentences for users" clause and is user-page hygiene; I applied it to the seven
  user-facing pages (the corrections above). FEATURES.md and SETTINGS.md are not user prose: FEATURES.md is a developer
  traceability matrix whose stated purpose is citing commits ("Every yes cites a commit", "where it came from") for the
  new-model checklist, and SETTINGS.md is a settings reference generated in part from the LIVE registry
  (config/settings.toml — "the table is the schema rendered, nothing is added or fixed up here"). rc2 treated FEATURES
  as "a developer table ... edited where wrong" and left its provenance, and noted "SETTINGS (rows still carry task
  names)" as a remaining item rather than stripping it. So on these two pages I verified the claims against the code
  (above) and kept the provenance: FEATURES' commit hashes, milestone ids (P125x/PA9), work-package labels, audit refs
  (a4 S2.x, REPORT-a2/a4), the plan name PLAN-solo-mode-flag (line 229) and the host path /opt/llm/saguaro/configs/...
  (line 47); SETTINGS' D-0xx (D-063/D-033/D-008/D-018), milestones (P125j/P125m/P125n, PA9, K1), plan names
  (PLAN-*), codenames (Basalt #2576 line 2483, mangonel 2437/2440, mortar 2491, qe4 2413) and the generated table's
  schema tag column (PLAT-1, SCHED-4, CFG-1, MEM-9, CTX-8). Stripping them — even selectively — would gut the inventory
  and be inconsistent with the commits/milestones kept beside them, and the generated section can only change by
  editing settings.toml and regenerating. Public issue refs are kept on both (rule 7). If the manager wants a stricter
  reading applied to these two tables, that is a registry / developer-doc cleanup job, not a docs-pass edit.

## Tests (run one at a time, CPU only, no GPU)

- Docs / settings / tidy modules, each on the .venv python with CUDA_VISIBLE_DEVICES empty: tools.test_api_doc 4 OK,
  tools.test_tuning_doc 3 OK, tools.test_docs_new_engines 7 OK, tools.test_docs_testing 4 OK,
  tools.test_gen_settings_doc 17 OK, tools.test_models_doc 6 OK, tools.test_settings_doc 5 OK, tools.test_repo_tidy
  1 OK. All green.
- **repo_tidy**: passes — `git ls-files` shows no tracked REPORT-/REVIEW-/PLAN-/FIX-REPORT/CARD-*.md and no scratch/;
  the tree is tidy. (This report is the task's deliverable and is force-added past the shared exclude that names
  REPORT-docs-pass-rest.md — the house pattern for the task's report, a task-branch file dropped at the merge; the
  PLAN is left uncommitted.)
- **HIP syntax check** (the harness requires it; never deferred): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` ->
  rc 0, 646 of 646 sources compile clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14,
  scratch 6, src 192, tests 75, tools 2). Compile-only (-fsyntax-only, no GPU, no link); its build dir is
  scratch/hip-syntax (gitignored). This pass edited no C++/HIP source, so the result matches the base.
- No GPU work was done (no GPU here). No GPU test is owed by a docs-only pass; the manager's card batch, if any, is
  the manager's call.

## Notes

- Docs only: no code, no serve/qfn_engine.py, no generated file was edited. The four commits touch one page each
  (named-path add, no attribution lines, no git add -A).
- The stray untracked file `batch` at the repo root (a 27-byte "==== server parallel- ====" output fragment,
  pre-existing and not created by this task) is left untouched: it is untracked, not committed, and not a task-pattern
  file, so it does not affect repo_tidy.
- Relative paths only throughout; temp output (scratch/REPORT-notes.md, the switch inventories, the HIP log) stayed in
  scratch/ (gitignored); no cd, no git stash, no pkill/pgrep -f, no sub-agents, no questions asked, nothing pushed.