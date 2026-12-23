# REVIEW-RESULT.md - docs-pass-rest review (local agent, read-only)

Verdict: MERGE-WITH-NITS

Reviewed `git diff 9382951dde0827532b32d1a9b3554c01a497bf64..HEAD` (branch saguaro/q1-docs-pass-rest, base 9382951dde)
against PLAN-docs-pass-rest.md and REPORT-docs-pass-rest.md. Five commits: 8279180990 (docs/USING.md), c47a2f8335
(docs/TUNING.md), 7e53c29907 (docs/WINDOWS.md), 68f2e9d904 (docs/HY4-FLASH.md), 03b5589dc1 (the report). The range is
docs + report only: no code, no generated file (serve/qfn_engine.py untouched), no forbidden page (CHANGELOG.md,
docs/RELEASE-1.4.0.md, README.md, docs/MODELS.md, docs/SETUP.md, docs/models/* - zero diff). One commit per edited
page, each a named-path add; no attribution trailers (verified on all five); no secrets; no new out-of-repo path.
Docs-only pass: no behaviour, lock, thread or stdout surface exists to check; feature-OFF byte-identity is vacuous
(no code path touched). Every load-bearing claim below was re-verified first-hand against the code, not against
another page.

## The four corrections, re-verified against the code

- **USING - the Saved provider list.** data/api-prices.json tracks exactly ten providers (DeepSeek, Z.ai, MiniMax,
  Tencent, Qwen, Thinking Machines, Qwen Cloud, Inclusion AI, Baidu, Mistral - qwen4-35b-a3b is Qwen Cloud, the two
  nemochonk models are Mistral); the corrected list at docs/USING.md:10-12 names all ten. Correct.
- **USING - thinking levels.** serve/web/state.js:161-164: THINK_LEVELS is per family (glm/deepseek
  none-low-high-max; minimax adds auto/medium/xhigh; qfn low/medium/xhigh with no Off; hy4 none/high; ik2 its own;
  qwen4 adds xhigh), and state.js:165 THINK_DEFAULT is per family. The corrected prose ("the levels are the model's
  own ... Off, Low, High or Max on GLM and DeepSeek, the others differ") matches. Correct.
- **USING - the 409 list.** serve/server.py:10321-10326: the supervisor's 409 refusal list is /api/port, /api/network,
  /api/update, /api/models/settings|switch|delete|leftovers, /api/context, /api/turbo, /api/pull, /api/delete - and
  the comment at :10321-10322 says /api/savings/live is deliberately NOT in it (the route lives at server.py:10417).
  The corrected prose (docs/USING.md:330-332) lists exactly the code's eleven paths and drops /api/savings/live; the
  table row for it stays (docs/USING.md:357), which tools/test_api_doc.py pins from both sides (its
  test_every_route_is_documented / test_every_documented_route_still_exists - a dropped row while the route lives
  fails the module). Correct.
- **TUNING - the keep-margin.** tools/calibrate_driver/strata.py:36 and qfn.py:38 and glm.py:48: MIN_GAIN = 0.03;
  ds4_tp.py:47: MIN_GAIN = 0.05 (the GPU grouping's separate starts); mm3_prefill.py:43: WIDE_GAIN = 0.25 is a
  prompt-speed margin (with DECODE_LOSS = 0.03 at :44). The corrected sentence (docs/TUNING.md:23-25) names the
  margin per engine exactly so. Correct.
- **TUNING - --bench prompt sizes.** tools/maya_bench.py:34: PROMPT_SIZES = (2048, 8192). The corrected "2K- and
  8K-token prompts" (docs/TUNING.md:26-28) matches; DECODE_TOKENS = 256 at :36 backs the unchanged "three greedy
  256-token answers". Correct.
- **WINDOWS - the dangling reference.** docs/WINDOWS.md carries no table and no SPEEDS.md link (verified: no `|`
  rows, no speeds mention), so "the speed table above" pointed at nothing; removal is right and the #63 link stays.
  The commit's unchanged claims re-verified too: .github/workflows/windows.yml exists, cuda-version "12.8" at :47,
  -DCMAKE_CUDA_ARCHITECTURES=75 at :142 (sm_75, compile-only). Correct.
- **HY4-FLASH - the id removals.** The diff (docs/HY4-FLASH.md:151-192) takes out (G3/G4), (since G4), (G12),
  "since P125w", "**G15:**", "**G16:**" and keeps both AMD bug-fix notes' technical content whole ("An RX 9070 XT
  refused a grow under 1 MiB ...", "A re-check passed 6144 and refused layer 0 at position 8191 ..."). Correct.
- **TUNING - the milestone ids.** "since K1" / "since PA9" out of the two per-architecture bullets; the
  "ON by default" claims and the switch names (SAGUARO_SM75_PERF etc.) unchanged. Correct.

## The five new-since-rc2 items (the plan's binding list), re-verified

1. **SAGUARO_ROUTE_TAIL_SKIP off by default**: engines/qfn/src/core/expert_source.cpp:5548-5556 - unset reads 0,
   only >0 and <10 taken; engines/qfn/src/program/generate.cpp:14034 "OFF by default on every build (D-064)". The
   switch is named on none of the nine pages, so nothing to correct there; the report's statement holds. Done.
2. **p40_expert on by default on a P40**: engines/qfn/include/strata/core/kernel_settings.hpp:44
   `bool p40_expert = true`; config/settings.toml:845-849 default = true; docs/SETTINGS.md:2931 (and the env row at
   :2562) say true by default. Correct.
3. **--update moves renamed switches into the "settings" block**: tools/migrate_renamed_env.py exists; saguaro.py:104
   imports it and do_update (saguaro.py:5117) calls migrate_renamed_env.sources() at :5202. Not in these pages'
   prose; nothing to correct. Correct.
4. **api_key / allow / host / cors_origins inside the block stop the start**: tools/settings_schema.py:519
   CONNECTION_KEYS = ("allow", "api_key", "cors_origins", "host"); connection_refusal() at :595; docs/SETTINGS.md's
   generated intro (line 2891) states the refusal. Correct.
5. **The measuring tools use the block**: tools/qfn/kl.py:234-235 and tools/qfn/speed.py:28 build through
   settings_schema.qfn_settings_args. Correct.

## The five uncommitted pages, spot-checked against the code

The report's decision to leave AMD_SAGUARO, INKLING2-MINI, BENCHMARKS, FEATURES, SETTINGS unedited (no wrong claim
found) survives spot-checking; I verified a sample of each page's load-bearing claims, all correct:

- **AMD_SAGUARO**: all twelve named switches exist (SAGUARO_HIP_ALLOW_ROCM6 in saguaro.py; GLM_EXPERT_HELPER,
  HY4_KV_VRAM_ELASTIC, GLM_DEVS, DS4_ELASTIC_TAKE in serve/env_switches.py; HY4_AMD_RECOMMENDED, GLM_PARALLEL_LOAD,
  DS4_ELASTIC_CONV, GLM_PREFILL_MB, GLM_RAM_GB in saguaro.py; MM3_DIRECT at src/mm3/mm3_model.cu;
  GPU_FLUSH_ON_EXECUTION at src/core/glm_fast_path.cu). Defaults right: GLM_START_HEARTBEAT_S 20
  (src/core/glm_fast_path.cu:637), GLM_PREFILL_SUB 256 (src/core/glm_prefill.cu:143 kSub, env clamp 16-8192 at
  :1714), DS4_ELASTIC_BUDGET_MB 256 (src/ds4/ds4_model.cu:11301), GLM_MTP_DECODE on by default on gfx115x
  (src/core/glm_mtp.cu:23,86). The test-pinned "16-23 GB RDNA 3 / 4" is at docs/AMD_SAGUARO.md:16 and pinned by
  tools/test_docs_new_engines.py:84.
- **INKLING2-MINI**: every file size matches tools/ik2/download.json to the byte - GGUF 17629759456 (17.63 GB),
  vision 641805760 (0.642), drafter 402278560 (0.402), packs 19346685952 / 14348316672 / 10471526400 (19.35 /
  14.35 / 10.47), total ~18.3 as the page's Disk row (docs/INKLING2-MINI.md:20) says; "Apache 2.0" present
  (download.json license, both repos); all ten distinct SAGUARO_IK2_* names on the page exist as switches;
  tools/strata_tokenizer.py, tools/ik2/kl.py, tools/ik2/chat_template.jinja exist. The --parallel cap of 8 is real
  (src/ik2/ik2_main.cu:8641 kParMax = 8, clamped at :12212) - though the report cites families/ik2.py for it (nit
  N2).
- **BENCHMARKS**: the --bench method matches tools/maya_bench.py (DECODE_TOKENS 256 at :36, PROMPT_SIZES at :34,
  PARALLEL_NS (1,2,4) at :35, "--bench-parallel off skips it" at :7 and :1207); saguaro-bench.json's writer at
  saguaro.py:9130-9152 carries schema 1, the resolved full config path, version/commit, results as [median, min,
  max] and turns through serve/turn_record.py - the same schema GET /metrics/turns serves (serve/server.py:4599,
  :10064); the label shapes "decode 1" / "prompt 8K #2" / "parallel 4 #3" are maya_bench.py:940-941 and :1074. The
  page's issue refs (#1, #7, #10) and the reporter handle Bg983HjPD992 (docs/BENCHMARKS.md:35-39) are public
  provenance, kept per the rc2 precedent.
- **FEATURES**: the durable values behind the matrix are right - SAGUARO_MM3_HOST_STAGE real (src/mm3/mm3_model.cu:
  3155), SAGUARO_PARALLEL_SOLO gone (CHANGELOG.md:1076), SAGUARO_Q36_* only in tests/fixtures and old release notes
  (verified: no code reader), FAST_LANE_MAX 96 (engines/qfn/src/program/generate.cpp:6681), READ_YIELD_CHUNK 2048 /
  _STARVE_S 20 (generate.cpp:20807-20808), MM3 chunk 1024 (src/mm3/mm3_model.hpp:29), IK2 chunk 2048 now at
  src/ik2/ik2_main.cu:12157. The page's own anchor ("base 4d9f70d28, every cell checked in the code",
  docs/FEATURES.md:560) and the commit exist. The citation drift the report reports (finding 3) is real:
  docs/FEATURES.md:452 and :717 cite ik2_main.cu:11327 for the chunk default, which now sits at :12157 - expected
  for a point-in-time developer matrix; the values behind the citations are correct.
- **SETTINGS**: the generated section is in sync - tools/gen_settings_doc.py --check exits 0 (re-run by me); the
  p40_expert rows (docs/SETTINGS.md:2562, :2931) match config/settings.toml:845-849; the block-refusal statement is
  at docs/SETTINGS.md:2891; spot-checked row defaults all correct - STALL_WARN_MS 1500
  (engines/qfn/include/strata/program/stall_watch.hpp:27), TURN_SAVE_DELAY_S 120
  (engines/qfn/src/program/generate.cpp:20426-20428), MAX_BODY_MIB 256 (serve/server.py:9103-9110), PRIORITY_IDLE_S
  5 (serve/server.py:483).

## The report's four findings for the manager, re-verified

1. **AMD_SAGUARO's table is incomplete - real.** docs/AMD_SAGUARO.md:8-17 lists eight models; ERNIE-5.5-Flash,
   Muse-Glimmer-1.5-30B and NemoChonk appear nowhere on the page (verified by grep), though all three are offered
   families with "hip" in BACKENDS (families/ernie.py:33, glimmer.py:51, nemochonk.py:56) and README.md:50 shows
   ERNIE-5.5-Flash verified on the RX 9070 XT, while the page's own note (:5) says to keep the table, saguaro.py's
   NO_ENGINE list and the README in step. NO_ENGINE (saguaro.py:545-556) blocks nothing on HIP. The coder's call not
   to add rows it has no measurements for follows the plan's own number rule; routing it to the manager is right.
2. **The "Confirmed working" section is truncated - real.** docs/AMD_SAGUARO.md ends at :606, mid-list: :604 is the
   heading, :605 the test host ("decokerized Ubuntu Linux" - a typo, and the line is there), :606 "- Model : Maya-S24,
   1M context" with no result. The manager should finish or verify it.
3. **FEATURES citation drift - real** (see above; values correct, line cites moved).
4. **Internal ids on FEATURES/SETTINGS - real** (see O1 below).

## Interpretation call (the coder's, flagged) - I concur, the manager should ratify

Keeping the internal provenance on FEATURES.md and SETTINGS.md (commit hashes, P125x/PA9/K1 milestone ids, work-
package labels, D-0xx, PLAN-solo-mode-flag at docs/FEATURES.md:229, the host path at :47, the generated table's
schema-tag column) is consistent with the precedent the plan itself invokes: ref/REPORT-docs-pass-rc2.md:75 treated
FEATURES as "a developer table ... edited where wrong" and listed "SETTINGS (rows still carry task names)" as a
remaining item rather than stripping it. The plan's "no task ids, D-0xx, plan names or host names" sits in the
"Plain short sentences for users" clause; FEATURES.md is a commit-citing developer matrix and SETTINGS.md's table
section is generated - it can only change by editing config/settings.toml (or tools/gen_settings_doc.py) and
regenerating, which the plan's own generated-parts rule requires. Stripping selectively would gut both. The coder
verified every checkable claim on both pages against the code (above) and disclosed the call with its reasoning
(REPORT-docs-pass-rest.md:102-119). A stricter reading is a registry / developer-doc cleanup job, not a docs-pass
edit. Manager to ratify or assign that cleanup.

## Plan conformance

| # | Plan item | State |
| --- | --- | --- |
| 1 | Base saguaro/q1-rc2; same rules as ref/REPORT-docs-pass-rc2.md's pass (claims against the CODE, never another page; flags against --help and the reading code; defaults from the settings registry and the reading code; file names and sizes from tools/*/models.json) | done - every correction re-verified against the code first-hand (above); sizes re-checked to the byte against tools/ik2/download.json |
| 2 | Plain short sentences for users; no task ids, D-0xx, plan names or host names | done on the seven user-facing pages (the four corrections strip them: K1/PA9, G3/G4/G12/G15/G16, P125w, Basalt #2576); FEATURES/SETTINGS kept per the rc2 precedent the plan invokes - disclosed call, concur, manager to ratify (O1) |
| 3 | A number keeps its hardware, model file and conditions beside it, or goes | done - no number added without its conditions; the coder declined to add unmeasured AMD rows and routed them to the manager instead |
| 4 | A wrong behaviour goes into the REPORT, not into code | done - four findings in the report, zero code edits (the diff is docs + report only) |
| 5 | The nine pages read whole, one commit per page | done - 4 pages corrected, one commit each (8279180990, c47a2f8335, 7e53c29907, 68f2e9d904, each a single named page); 5 pages read and verified with no wrong claim found, so no commit carries them (nothing to commit; rc2's own pattern) |
| 6 | Generated parts change only via tools/gen_settings_doc.py or config/settings.toml + regenerate | done - SETTINGS.md needed no edit; the generated section is in sync (gen_settings_doc.py --check rc 0, re-run by me) |
| 7 | The five new-since-rc2 items checked right everywhere | done - all five re-verified against the code first-hand (above); none bears wrongly on the nine pages |
| 8 | Do NOT touch CHANGELOG.md, docs/RELEASE-1.4.0.md, README.md, docs/MODELS.md, docs/SETUP.md, docs/models/* | done - zero diff on all of them (git diff --stat 9382951dde..HEAD: five files, four doc pages + the report) |
| 9 | Run the docs tests and tools/repo_tidy | done - all eight modules re-run by me one at a time: test_api_doc 4 OK, test_tuning_doc 3 OK, test_docs_new_engines 7 OK, test_docs_testing 4 OK, test_gen_settings_doc 17 OK (105 keys), test_models_doc 6 OK, test_settings_doc 5 OK - all matching the report; repo_tidy passes on the tree as the coder ran it, and at HEAD fails only on the tracked REPORT-docs-pass-rest.md itself (N1 - the standard task-branch state, the manager drops task papers at the merge) |
| 10 | REPORT-docs-pass-rest.md in the page \| claim \| what the code says \| changed-to form | done - the report's Corrections table carries exactly those four columns; the report is committed (03b5589dc1) |
| 11 | The harness's HIP syntax check, run here and not passed on to the manager | done - re-run by me with the harness's exact command: rc 0, 646 of 646 sources clean for gfx1201 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192, tests 75, tools 2), matching the report's figures; log scratch/review-hip-check.log; compile-only, no GPU touched |

No test was changed from answering to refusing and no assertion was weakened (the diff touches no test). No required
item is outstanding.

## Nits (non-blocking, none in the pages themselves)

- **N1** The report's "repo_tidy: passes" (REPORT-docs-pass-rest.md:127-130) is true as run but stale at HEAD:
  tools/test_repo_tidy.py fails there with exactly one bad entry, the tracked REPORT-docs-pass-rest.md (the test's
  own message: "drop them at the merge"). This is the house's standard task-branch state (p4-qfn-model-1's report
  lists "test_repo_tidy on the three tracked task papers - the standard task-branch state" as a known base failure;
  every recent task branch commits its report past the shared exclude), and the report's parenthetical discloses the
  force-add. The manager drops task papers at the merge; nothing to fix on the branch.
- **N2** REPORT-docs-pass-rest.md:41-42 cites "the --parallel cap of 8 (families/ik2.py)"; the cap is
  src/ik2/ik2_main.cu:8641 (kParMax = 8, clamped into g_par at :12212) - families/ik2.py only records that the
  setup's command line does not take the flag. The claim is right, the citation is off.
- **N3** REPORT-docs-pass-rest.md:22 calls the kept "#63" a "public ksanislo/saguaro issue ref"; the link beside it
  (docs/WINDOWS.md:8) is github.com/mw00/project-maya/issues/63 - a pre-existing URL this pass did not touch
  (presumably the repo's earlier name; GitHub redirects renames). Provenance kept either way.
- **N4** Several report citations omit their directory prefix (generate.cpp:14034 is
  engines/qfn/src/program/generate.cpp; strata.py:36 / qfn.py:38 / glm.py:48 / ds4_tp.py:47 are
  tools/calibrate_driver/*; mm3_prefill.py is tools/calibrate_driver/mm3_prefill.py). Every one resolves and every
  line number I checked is exact.

## Observations for the manager

- **O1** The FEATURES/SETTINGS provenance call (above): ratify it, or assign the registry / developer-doc cleanup
  that would strip D-0xx / milestone ids / plan names from config/settings.toml's doc strings and regenerate
  SETTINGS.md - the only route the plan's generated-parts rule allows.
- **O2** The two AMD_SAGUARO.md items (the table's three absent families; the truncated "Confirmed working" section
  at :604-606 with its "decokerized" typo) need the manager's AMD measurements or confirmation; the coder could not
  complete them without inventing numbers, which the plan's rule forbids.
- **O3** FEATURES.md's file:line citations drift as the code moves (the IK2 chunk cite at docs/FEATURES.md:452/717
  is the fresh example); durable values verified correct. A periodic re-anchor of a point-in-time matrix is the
  manager's call.
- **O4** GPU work owed to the manager: none from this pass - it is docs-only, runs no binary and changes no code;
  the standing card batch is unchanged and the manager's call. No CUDA build was owed: the plan names none ("Run the
  docs tests and tools/repo_tidy only") and the diff touches no CUDA/HIP source; the HIP syntax check (compile-only)
  covers the tree's GPU sources and is clean.

Rules checked: none touched (docs-only pass, no SPEC rule's surface edited; SPEC-saguaro.md is absent from the
worktree - plans/arch-next/ does not exist and no SPEC-saguaro.md is anywhere in the tree, so no rule ids to name).

## Run record

Review-only: no code, no plan, no report, no generated file edited; REVIEW-RESULT.md the only file written and
committed (named-path add -f past the shared exclude that names it, the house pattern); no BLOCKED.md (nothing was
blocked - every step the plan and the harness name was runnable here and was run); no GPU test binary, no engine, no
nvidia-smi / rocm-smi load (the HIP check and the test modules are CPU-only); the two /data/llm/toolchains paths
appear only as the harness's HIP command's tool arguments; worktree-contained, nothing outside read, listed or
written; scratch/ for every log (scratch/review-hip-check.log; the test modules' own scratch output is gitignored);
relative paths only; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents; no questions asked; tests run one
at a time; no Co-Authored-By / Claude-Session / Assisted-by lines; no git add -A; nothing pushed (the manager's
job). tools/review_lint.py on this file: OK (run after writing; a failure would have been a new commit, no amend).