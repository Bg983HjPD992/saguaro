# REPORT-doc-arch-contrib.md - the docs job's report

PLAN-doc-arch-contrib.md: write docs/ARCHITECTURE.md (~400-600 lines, plain prose, no marketing) for outside
contributors sending PRs: the process layout (server, engine, wire 3), the runtime units (memory ledger + planner +
give-way order, scheduler + ranks 0-9, conversations, drafting, sampler, artifacts/packs, exec/Comm), what is shared
vs per-family, where a new kernel / a new card's tuning row / a new model family goes, the settings and tuning-table
rules (one name, one doc row, tests that enforce them), the release gate; mark 1.4-in-progress vs shipped; link
SETTINGS.md / TUNING.md / RELEASE-CHECKS.md without copying them; every claim checked against the int-14c tree (name
the file); nothing from the plan that is not built yet described as existing. One commit; the report lists each
claim's source.

Base: int-14c (3e8b7b5176). Done in one commit, 260b76709b.

## What changed

- **docs/ARCHITECTURE.md** (new, 468 lines) - the contributor's architecture page. Ten sections: the page's three
  rules (every claim names a file; shipped / 1.4-in-progress / designed marked apart; reference docs linked, not
  copied); 1 the process layout (one server process, one engine process per model over a private pipe pair; the batch
  and line drivers; wire 3 built-not-wired; the handshake built-not-called); 2 the server (today's monolith + the 1.4
  modules that landed: errors, mem_ledger, expert_counters, img1/preprocess); 3 the engines (the per-family targets
  in the one CMake project; the library-first rule; the build stamp); 4 the runtime units (memory ledger + planner +
  give-way + binding; scheduling and ranks; conversations; drafting; sampling; artifacts and packs; exec/Comm - each
  with what is in the tree and what is designed); 5 shared vs per-family; 6 where a new kernel / tuning row / model
  family goes (with the lints and tests that bind them); 7 the settings and tuning-table rules and their enforcing
  tests; 8 the release gate (tools/gate/run.py's GS/G0-G4/GM, spec.lock traceability, the lints, the stamp); 9 a
  shipped-vs-in-progress summary table; 10 where the design lives.
- **REPORT-doc-arch-contrib.md** (this file).

No code touched. serve/qfn_engine.py untouched (0-line diff - the file declares itself the source in this tree,
serve/qfn_engine.py:3; the tools/saguaro/extract_qfn_engine.py route is gone, deleted at ancestor 3b064de7d9).

## Files

- docs/ARCHITECTURE.md - new (commit 260b76709b, the plan's one commit for the doc work).
- REPORT-doc-arch-contrib.md - this report (second commit).
- scratch/arch_paths.log - the verification script's output (left untracked; scratch/ is not the product tree).

The plan's note says the report is "untracked"; the run's instructions say to commit it. Committed, force-added past
the shared info/exclude that names REPORT-*.md (line 1713 pre-lists this name) - the house way, and the same
instructions-govern-deviation disclosure as REPORT-p25-merge's O1 and REPORT-int-p6a's O2.

## Tests run and their results

The plan names no test modules, and the change is docs-only, so no test module was run. What was run instead, all
CPU-only:

1. **Path and link verification** of docs/ARCHITECTURE.md (scratch script; output scratch/arch_paths.log): 118
   path-like tokens extracted; every markdown link resolves (7 distinct links - FEATURES.md, NEW-MODEL-CHECKLIST.md,
   RELEASE-CHECKS.md, SETTINGS-TOML.md, SETTINGS.md, TUNING.md, WIRE.md - all exist); every cited repo path exists.
   The script's "missing" set is accounted for: two glob-pattern mentions (`*_parity.cpp`, `*_test.cpp` - pattern
   descriptions, not path claims), `REPORT-vmm-remap.md` (the page states it does not exist in this tree - that is
   the claim), and bare filenames that follow their full path in the same sentence (backend.hpp, types.hpp,
   platform_use.hpp, reconcile.hpp, load_overheads.hpp, dmtp.cpp, err_lint.py, raw_alloc.py, no_include_source.py,
   stdout_lint.py, park_policy_test.cpp, park_release_test.cpp, binding_selftest_fake_test.cpp, g4.py - each verified
   in place, first mention carries the directory).
2. **Citation spot-checks** (all verified against the tree): wire/schema.toml 1,081 lines, proto 3, 46
   `[[message]]` entries; serve/server.py:1854 (the engine Popen), :32-45 (engine_kind), :6700/:6837/:12418
   (mem_ledger wiring); serve/qfn_engine.py:2985 (pick_slot); engines/qfn/src/program/generate.cpp 31,429 lines,
   322 getenv occurrences, :8642 (binding_probe); serve/server.py 13,217 lines, serve/qfn_engine.py 4,679 lines;
   include/saguaro/config/tuning_table_generated.hpp:96 (kGiveWayOrder); config/settings.toml 79 `[settings.*]`
   entries, :80 (force_config); spec.lock 108 `pending: Pn` rule lines; the CMake targets at CMakeLists.txt:995
   (maya), :1012 (maya-ds4), :1248 (maya-mm3), :1268 (maya-hy4), :1548 (saguaro-ik2), :1755 (saguaro-ling),
   :2768-2868 (saguaro-qfn), :309-330 (the mem test targets), engines/qfn/CMakeLists.txt:1266 (strata),
   engines/qfn/tools/vision/CMakeLists.txt:146-153 (vision-qfn); the cited spec.lock test files all exist
   (giveback_policy_test.cpp, vram_giveway_test.cpp, loan_room_test.cpp, park_policy_test.cpp, park_release_test.cpp,
   conversation_file.cpp, admit_reuse_test.cpp, session_cap_test.cpp, exit_save_test.cpp, restore_test.cpp,
   device_error_test.cpp); engines/qfn/src/spec/ carries controller.cpp + suffix_drafter.cpp; SAGUARO_DS4_EP exists
   (src/ds4/ds4_main.cpp, ds4_ep.hpp, ds4_model.cu); tools/test_engine_env_names.py, tools/test_repeatable_switches.py,
   serve/test_dashboard.py, tools/os_prep.py, tools/measure/agent_gaps.py, tools/calibrate_driver/ (its header: the
   `check` subcommand, var/tuning/<device-key>.toml, CFG-6) all exist.
3. **Doc-CI relevance check**: the doc-tests that scan fixed page lists (tools/test_docs_new_engines.py's PAGES,
   tools/test_settings_doc.py's SETTINGS.md, tools/test_tuning_doc.py's TUNING.md) do not scan
   docs/ARCHITECTURE.md; tools/test_repo_tidy.py's TASK regex matches REPORT-/REVIEW-/PLAN-/FIX-REPORT/CARD-*.md and
   scratch/ only, so the new docs page is not a task file. No test weakened, none run against a changed file.

**GPU work owed to the manager: none.** The change is docs-only: no GPU code, no engine build, no CUDA/HIP test
binary, no nvidia-smi. (The card runs the page mentions as pending - P2.5's REPORT-vmm-remap.md, the gate's GS card
runs - are owed by their own plans, not by this job.)

## Each claim's source

Tree claims cite the file checked; design claims cite ref/ (the round-4 documents this tree's migration follows).

| Page section | Claim group | Tree source | Design source |
|---|---|---|---|
| 1.1 | one server process; engine per model over a pipe pair | serve/server.py:1854; serve/server.py:32-45 | ref/ARCH-saguaro.md 1 |
| 1.1 | in-process API rejected; layering direction | tools/lint/layering.py (header) | ref/ARCH-saguaro.md 1 |
| 1.2 | batch + line drivers, BGEN/BDONE/BSTOP, GEN/DONE | serve/server.py:32-45; serve/qfn_engine.py:1-3 | - |
| 1.2 | generate.cpp ~31.4k lines, main() + lambdas + ~320 getenv | engines/qfn/src/program/generate.cpp (31,429 lines; 322 getenv) | ref/ARCH-saguaro.md 0 (G) |
| 1.3 | wire 3: schema, 46 messages, generated codecs, fuzz/replay, "nothing switches yet" | wire/schema.toml (header + 46 messages); tools/wire/gen.py; runtime/wire/wire_gen.{hpp,cpp}; serve/wire/wire_gen.py; tools/wire/fuzz_decode.py; tools/wire/record_replay.py; docs/WIRE.md | ref/ARCH-saguaro.md 1; D-006 (ref/DECISIONS.md) |
| 1.4 | handshake libraries built, not called; no version check today | serve/wire/handshake.py; runtime/wire/handshake.{hpp,cpp}; docs/design/arch14/D-handshake.md | D-006 |
| 2 | server monolith; planned split not done | serve/server.py (13,217 lines) | ref/ARCH-saguaro.md 16; ref/PLAN-migration.md P11 |
| 2 | errors: closed ERR set, one envelope, gpu_busy gone, err lint | serve/errors.py (header); tools/lint/err_lint.py | ref/SPEC-saguaro.md 7; D-038 |
| 2 | mem_ledger: INFO mem= parse, /metrics + load table | serve/mem_ledger.py (header); serve/server.py:6700/6837/12418 | PLAN-migration P2 item 5 |
| 2 | expert counters: per-rank ledger, rank 5 default | serve/expert_counters.py (header); serve/test_expert_counters.py | SCHED-7; D-022 + S-7/D-039 |
| 2 | IMG1 + preprocessor base; towers not switched | serve/img1.py; serve/preprocess.py; serve/test_img1.py; serve/test_preprocess.py | D-012/D-026/D-031; commit 2edfdc4b09 |
| 2 | FairLock today; Principal designed | serve/server.py (FairLock, 5 sites) | ref/ARCH-saguaro.md 12 |
| 3 | engine targets in one CMake project | CMakeLists.txt:995/1012/1248/1268/1548/1755/2768-2868; engines/qfn/CMakeLists.txt:1266; engines/qfn/tools/vision/CMakeLists.txt:146-153 | ref/PLAN-migration.md P1 item 3 |
| 3 | library-first rule; main() split is P4 | ref/PLAN-migration.md "Rules for every phase" | ref/ARCH-saguaro.md 0 |
| 3 | build stamp + clean rebuild; card numbers from clean builds | tools/build_stamp.py; CMakeLists.txt:25-33; CHANGELOG.md 1.3.10 | BLD-2/3; PERF-8; D-028/D-029/D-037 |
| 3 | models/<family> interface designed, not built | models/ (only fake/) | ref/ARCH-saguaro.md 3 |
| 4.1 | ledger library + owner tags + tests as CPU targets | runtime/mem/include/saguaro/mem/*.hpp; runtime/mem/src/; runtime/mem/tests/; CMakeLists.txt:309-330 | ref/ARCH-saguaro.md 5.1; MEM-1/2 |
| 4.1 | QFN allocations routed through the ledger; raw-alloc lint | engines/qfn/include/strata/core/mem_route.hpp; tools/lint/raw_alloc.py; tools/lint/raw_alloc_allow.txt | MEM-1; commit 9d223782dc |
| 4.1 | planner library, not in force; over-allocation is a warning | runtime/mem/include/saguaro/mem/planner.hpp; runtime/mem/src/plan_main.cpp; docs/SETTINGS-TOML.md (over-allocation section) | CTX-3/3a; spec.lock CTX-3 pending |
| 4.1 | force_config key present, no runtime actor, gate refuses; D-041 supersedes | config/settings.toml:80; docs/SETTINGS-TOML.md | ref/DECISIONS.md D-041, D-019, D-020 |
| 4.1 | give-way shipped tests (MEM-7/9/12) + 1.3.10 refusal fix | engines/qfn/src/core/giveback_policy_test.cpp; vram_giveway_test.cpp; engines/qfn/tests/program/loan_room_test.cpp; CHANGELOG.md 1.3.10 | spec.lock MEM-7/9/12 |
| 4.1 | compiled give-way order generated, not consumed; recent_s 120 | include/saguaro/config/tuning_table_generated.hpp:96; tools/gen_tuning_table.py; tools/test_gen_tuning_table.py; tuning/qfn.toml [policy]; tools/measure/agent_gaps.py (report absent) | ref/ARCH-saguaro.md 5.3; D-027; MEM-7 |
| 4.2 | binding probe + self-test; verdict table all-Unknown; bench adopts core | runtime/mem/include/saguaro/mem/binding*.hpp; engines/qfn/src/program/generate.cpp:8642; runtime/mem/tests/binding_test.cpp; binding_selftest_fake_test.cpp; tools/bench/vmm_remap_bench.cu | ref/ARCH-saguaro.md 5.5, 20; PERF-7; D-025 |
| 4.3 | pick_slot today; placement moves to engine in P5 | serve/qfn_engine.py:2985 | D-003; SCHED-3 |
| 4.3 | ranks 0-9 designed; nothing live; counters at rank 5; policy constants generated | serve/expert_counters.py; include/saguaro/config/tuning_table_generated.hpp | ref/ARCH-saguaro.md 7; D-004/D-018/D-032; SCHED-9a/D-030 |
| 4.4 | QFN conversation machinery shipped; store/claims designed | engines/qfn/src/core/conversation_file.cpp; park_policy_test.cpp; park_release_test.cpp; tests/session_cap_test.cpp; tests/exit_save_test.cpp; tests/restore_test.cpp; engines/qfn/src/program/admit_reuse_test.cpp; engines/qfn/tests/core/device_error_test.cpp; spec.lock LIFE-*/PERS-* | ref/SPEC-saguaro.md 3 (LIFE); ref/ARCH-saguaro.md 10 |
| 4.5 | drafting controller + suffix drafter + MTP/DFlash heads shipped | engines/qfn/src/spec/ (controller.cpp, suffix_drafter.cpp, draft_policy.cpp); engines/qfn/src/core/dflash2*.cpp; dmtp.cpp | ref/ARCH-saguaro.md 8; DRAFT-1 (ref/SPEC-saguaro.md 5) |
| 4.6 | device sampling + host verify shipped; one sampler + counter RNG designed | engines/qfn/src/kernels/cuda/sampler.cu; engines/qfn/src/core/verify.cpp; config/settings.toml (sampling.seed, DET-4) | ref/ARCH-saguaro.md 3.1, 8; DET-4 |
| 4.7 | five pack readers today; artifact::Source + SGPK designed | src/strata_fmt/strata_pack.{hpp,cpp}; src/hy4/hy4_pack.hpp; src/ds4/ds4_packinfo.cpp; src/mm3/mm3_pack.hpp; engines/qfn/src/core/expert_source.cpp | ref/ARCH-saguaro.md 11; S-21/D-039 |
| 4.7 | IMG1 is the picture ABI; vision peaks planned owners | serve/img1.py; config/settings.toml (vision.* rules MEM-12/13) | MEM-13; D-031 |
| 4.8 | per-engine parallel modes today; exec::Plan + Comm designed | engines/qfn/include/strata/program/split_ring.hpp; src/ds4/ (SAGUARO_DS4_EP); src/mm3/mm3_tp.cu | ref/ARCH-saguaro.md 6; PLAN-migration P9 |
| 5 | shared vs per-family lists; class tree pinned identical | the named dirs/files; tools/test_tuning_tomls.py (header) | ref/ARCH-saguaro.md 16-17 |
| 6 | new-kernel rules (lints, guards, ledger route, stdout) | tools/lint/no_include_source.py; engines/qfn/tools/check_isa_guard.py; tools/check_pre75.py; tools/lint/raw_alloc.py; tools/lint/stdout_lint.py; engines/qfn/src/kernels/ (parity-test pattern) | BLD-4; CFG-4/5 |
| 6 | tuning-row path: toml + generator + pins; machine profile + guardrails | tuning/*.toml; tools/gen_tuning_table.py; tools/test_tuning_tomls.py; tools/test_gen_tuning_table.py; tools/calibrate_driver.py (header: check, var/tuning/<device-key>.toml) | CFG-5/6; D-005/D-024 |
| 6 | new-family path: checklist, feature matrix, engine_kind, settings key | docs/NEW-MODEL-CHECKLIST.md; docs/FEATURES.md; serve/server.py:32-45; config/settings.toml | ref/ARCH-saguaro.md 3 (models/<family>) |
| 7 | settings schema: 79 entries, env=false, rule citations, replaces | config/settings.toml (header + entries) | CFG-1; D-005 |
| 7 | env ban + allowlist + lint-by-design twins | tools/check_env_ban.py; config/env_reads_allow.txt; tools/test_engine_env_names.py; tools/test_repeatable_switches.py | D-040; CFG-2 |
| 7 | schema self-check today; load stop with P3 | tools/settings_schema.py; docs/SETTINGS-TOML.md | CFG-1/ERR-12 |
| 7 | generated docs table + doc tests | tools/gen_settings_doc.py (--check); tools/test_settings_doc.py; tools/test_tuning_doc.py | PLAN-migration P6 |
| 7 | tuning table generated, not consumed; resolution order designed | tools/gen_tuning_table.py; include/saguaro/config/tuning_table_generated.hpp; tools/test_cfg7_completeness.py; tools/tuning_schema.py; tuning/qfn.toml (header) | ref/ARCH-saguaro.md 4, 4.1; CFG-4/5/7 |
| 8 | gate entry GS/G0-G4/GM; GS checks; card runs are the manager's | tools/gate/run.py:68 + header; tools/gate/g0.py..g4.py; tools/card_tests/cardrun.py | ref/ARCH-saguaro.md 15.1; PERF-6/8 |
| 8 | release procedure, golden answers, nightly, long-context step | docs/RELEASE-CHECKS.md; tools/release_gate.py | - |
| 8 | rule traceability: spec.lock, trace, @rule, pending list shrinks | spec.lock (108 pending); tools/spec/trace.py; tools/test_spec_trace.py | VER-1/VER-3 |
| 8 | the five lints | tools/lint/layering.py; raw_alloc.py; no_include_source.py; stdout_lint.py; err_lint.py | - |
| 9 | summary table | aggregation of the rows above | - |
| 10 | where the design lives | ref/ARCH-saguaro.md; ref/SPEC-saguaro.md; ref/DECISIONS.md; ref/PLAN-migration.md; spec.lock; CHANGELOG.md | - |

## Open questions

1. **force_config vs D-041.** The tree still carries the `force_config` key (config/settings.toml:80) and
   docs/SETTINGS-TOML.md describes the contract; ref/DECISIONS.md's D-041 (2026-12-17, after int-14c's base) rules
   the setting out and keeps over-allocation a warning. The page describes the tree and notes D-041 at the key. When
   the tree catches up (key + docs + gate check), the page's 4.1 Force paragraph and the summary table's settings row
   need the same edit. The manager should confirm D-041's landing plan.
2. **Report tracking.** The plan says the report is untracked; the run's instructions say to commit it. Committed
   (house precedent, disclosed above). If the manager wants the plan's reading, `git rm --cached
   REPORT-doc-arch-contrib.md` on this branch restores it.
3. **CHANGELOG pointer.** The "Saguaro 1.4 beta (unreleased)" section could gain a line pointing at the new page;
   the plan scopes this job to docs/ARCHITECTURE.md, so no CHANGELOG edit was made.
4. **Citation drift.** The page's file:line citations are exact at int-14c; the page's own closing rule ("when code
   moves, the citation moves with it or the sentence goes") is the maintenance contract. The line-number cites are
   the fragile ones (serve/server.py:1854, :6700, generate.cpp:8642, tuning_table_generated.hpp:96); a future pass
   could pin them with a test if the manager wants that.
5. **The 108 pending lines** in spec.lock are the honest map of what 1.4 still owes; the page's summary table mirrors
   it. When phases land, section 9's table is the first thing to update.

## Rules checked

No GPU, no engine, no CUDA/HIP test binary, no nvidia-smi (docs-only change - nothing to run); worktree containment
(only relative paths; the one absolute path is the venv python for the verification script; temp files under
scratch/); named-path commits, no git add -A (docs/ARCHITECTURE.md added by name; the report force-added past the
shared exclude by name); no git stash; no pkill -f / pgrep -f; no cd / cd ..; no sub-agents; no questions asked;
only the plan's steps run, one at a time; no test weakened; serve/qfn_engine.py untouched; no Co-Authored-By /
Claude-Session / Assisted-by lines; the report committed against the plan's untracked note per the run's
instructions, disclosed.