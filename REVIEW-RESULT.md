FIX-FIRST - one correctness bug the coder can fix (a dead end in the NemoChonk geometry hold: saguaro.py:16070-16094); every plan item is done, all named checks re-run clean here. No BLOCKED.md: the ground is a code fix inside the plan's scope, not a manager action, a missing tool or a scope decision.

Rules checked: none touched (the diff is setup catalogs, menus, tests and docs; no SPEC rule is in this worktree - plans/arch-next/SPEC-saguaro.md does not exist here - and no rule's behaviour changes).

Reviewed: git diff 13c4d202666d0683086d241e7ede9a5e2bc43f94..HEAD (7 commits: 3329aff7c8, 296a913ea4, e8bae4fca2, abe0daac44, the merge c877124231, the settlement 98cf75dce2, the report 72d7263c4a) against PLAN-nc-gl-quant-menu.md and REPORT-nc-gl-quant-menu.md.

## Plan conformance

| # | The plan's item | Status |
| --- | --- | --- |
| 1 | NemoChonk Nano: the five published files offered (ggml-org MXFP4 53.4 / Q2_K 44.2; unsloth UD-Q2_K_XL 38.3 / UD-Q3_K_XL 49.9 / UD-Q8_K_XL 58.0), UD-Q4_K_XL dropped (the MXFP4 composition) into "others" | done (3329aff7c8; tools/nemochonk/models.json, tools/nemochonk/setup.py) |
| 2 | UD-IQ2_XXS / UD-IQ3_XXS: verify IQ4_XS / Q3_K against moe_types.hpp type_supported(), offer only with nc-gl-quant-types | done (3329aff7c8) - verified myself: models/nemochonk/moe/moe_types.hpp:45-49 carries neither IQ4_XS (23) nor Q3_K (11); both files sit in held_types, offered nowhere, importable nowhere |
| 3 | Muse Glimmer: the six packs (INT4-Q4_K 15.7 default, Q4_K_M 19.3, UD-Q5_K_M 19.2, UD-Q5_K_XL 21.8, UD-Q6_K_XL 26.3, Q8_0 29.6), each model + DFlash-2 drafter | done (296a913ea4; tools/glimmer/models.json, tools/glimmer/setup.py) |
| 4 | Glimmer's IQ2..IQ3 / Q2_K_XL / Q3_K_XL / UD-IQ4_XS / BF16 / NVFP4 files: held after nc-gl-quant-types (supported() lacks their types) | done (296a913ea4) - verified myself: include/maya/kernels/glimmer_linear.hpp:79-87's supported() carries types 0,1,2,6,8,11,12,13,14,20,23,42 - none of 16,17,18,19,21,22,30,39; the held files are in held_types, offered nowhere, importable nowhere |
| 5 | NemoChonk Flash: listed only if a REPORT shows Flash ran on our engine; else say so in the REPORT and leave it out | done (3329aff7c8 + e8bae4fca2; REPORT §1) - the worktree carries no such record; the catalog carries offered=false, --model nemochonk-flash (or a setup before of it) says so and stops |
| 6 | Pin revision + sha256 of every file | done (3329aff7c8, 296a913ea4) - every pack file pinned (the tests assert name/size/sha256 per file); the menu's new packs keep the 12-20 HF pins of the files they moved (checked: UD-Q2_K_XL fd09188d..., UD-Q3_K_XL 47fc2bff..., UD-Q8_K_XL 6ec65a78.../9186494f... identical to their old "others" entries) |
| 7 | No mmproj download; "text only in this release"; "pictures" out of nemochonk_about() and the pages | done (3329aff7c8, 296a913ea4, e8bae4fca2, abe0daac44) - no pack carries an mmproj; nemochonk_about() (saguaro.py:16326) and both pages say "text only in this release - the model host serves no pictures"; the about tests assert no "Pixtral" / "video" |
| 8 | docs/models/glimmer.md must not call importable files that supported() refuses | done (abe0daac44) - the page's importable list (the six packs' files, ggml-org's Q4_0 drafter, unsloth's UD-Q4_K_XL / UD-Q5_K_L / Q4_K_M drafter) is exactly GL.importable() and every named type is in supported() (Q4_0=2, Q4_K=12, Q5_K=13, Q6_K=14, Q8_0=8); the held files are named as held, not importable |
| 9 | Tests + REPORT with the card checks owed (each offered file: one load + one answer) | done (the test modules pass here, §"Checks run"; REPORT §5 lists all eleven owed card checks - NC 5 + GL 6) |
| 10 | Menu layout: first screen's picks then "more published files" as the last entry; the same entries on every PC; sizes = main file with the drafter's beside it; no unmeasured quality claim | done (e8bae4fca2; saguaro.py:16108-16210 _menu_screen / choose_nemochonk_pack / choose_glimmer_pack) - GL's per-host "extra" (Q8_0 on mangonel only) is gone; the blurbs say "a larger file, closer to the original", never "best quality" / "most accurate"; "best for" texts are row hints, never filters |
| 11 | First screen: NC Q2_K + MXFP4 (UD-IQ2_XXS only once nc-gl-quant-types' IQ4_XS part merges; without it leave it out and say so in the REPORT); GL INT4-Q4_K (default) + UD-Q5_K_M + Q8_0 | done (3329aff7c8, 296a913ea4) - UD-IQ2_XXS is out of the first screen (held) and the REPORT says so (§1, §7.4) |
| 12 | Merge saguaro/q1-setup-nc-gl-offer's newest tip and settle any docs overlap before the REPORT | done (c877124231 merges 13c4d2026 - verified an ancestor of HEAD, the merge's second parent; 98cf75dce2 settles the overlap; the tip's four commits touch no docs - verified) |
| 13 | Base a422af5f4 (the setup job's committed code) | done - verified an ancestor of HEAD (the branch was cut from 402a5b0f2, a descendant; the tip merge made the plan's step real, REPORT §6) |

No plan item is missing or deferred by the coder. The verdict is FIX-FIRST on the correctness bug below, not on conformance.

## Findings

### FIX-FIRST

1. **The geometry hold is a dead end when the user names Nano and the setup before is Flash** - saguaro.py:16076-16084 (choose_nemochonk_geometry). The loop fails on either `geo` or `before` whenever the value is a known geometry the catalog does not offer:

   ```python
   for want in (geo, before):
       if want in NC.models() and want not in offered:
           fail(f"NemoChonk {want} is not offered in this release - ...",
                f"set up NemoChonk Nano instead: {ME} --setup --model nemochonk-nano")
   ```

   With `--model nemochonk-nano` (geo="nano", offered) and a stale installer record `nemochonk_geometry: "flash"` (before="flash"), the second pass fails - and the failure's own guidance ("set up NemoChonk Nano instead: ./saguaro.sh --setup --model nemochonk-nano") is the command that just failed, because the stale record is still in the config. Reproduced here (nc_geometry="nano" + prev installer nemochonk_geometry="flash" -> SystemExit). Any PC that set up Flash on a 1.4.0-beta build carrying the old offer (the base branch offered both geometries - Q10 revised) can no longer set up NemoChonk at all: plain --setup stops (that part is the plan's, row 5's "a setup before of it ... stops"), and the pointed-at Nano command stops too. The plan's stop is for when Flash would be the effective pick; an explicit offered `geo` must win over the stale record. The fix is inside the function: resolve `geo` first (return it when offered), and fail on `before` only when no offered geometry was named. The coder can fix this; it is not a manager action, a missing tool or a scope decision - so no BLOCKED.md. The untested corner is exactly this case (scratch/smoke_menu.py covers before=flash with no geo, and geo=nano with an empty prev - not both at once).

### Nits

2. **The menu choosers have no committed test coverage** - choose_nemochonk_geometry (saguaro.py:16070), menu_budget_bytes (:16096), _menu_screen (:16108), choose_nemochonk_pack (:16135), choose_glimmer_pack (:16173) are exercised only by scratch/smoke_menu.py, and scratch/ is gitignored (verified: git check-ignore; no scratch file is tracked). The committed modules (tools/test_setup_nemochonk.py, tools/test_setup_glimmer.py) cover the catalogs, the gate, the entries, the folder URLs and the docs, not the interactive layer - which is where finding 1 lives. The smoke passes here (I ran it), but it is not part of the delivery. Committing the smoke as a test module (or wiring tests for the two choosers and the geometry hold) would close the gap; finding 1's case would have been caught by it.
3. **A direct-constants test was dropped in the GL test rewrite** - the tip's test_the_engine_is_named_and_is_the_planner (GL.ENGINE == {"target": "saguaro-model", "exe": "saguaro-model", "planner": True}, GL.FAMILY, GL.NAME) is gone from tools/test_setup_glimmer.py and was not replaced by an equivalent. Not a substantive weakening: every subject is still asserted through the config (tools/test_setup_glimmer.py:489-492: exe endswith "saguaro-model", family "glimmer", model_name "Muse-Glimmer-1.5-30B") and through fit()'s planner flag (:386). Worth a line in the commit message or a restore; not a blocker.
4. **Stale docstring** - tools/nemochonk/setup.py:345 still says "the UD-Q4_K_XL pack's shards live under a subfolder"; UD-Q4_K_XL left the packs (it is in "others" now) and the foldered pack is ud_q8_k_xl.
5. **Stale comment** - saguaro.py:16623 still describes Glimmer as "the Q5 default pack on every host - one offer, no quant flag"; the menu asks the pack now (set_up_glimmer:16502).
6. **Typo** - tools/glimmer/setup.py:197, the pinned() docstring: "(name, size, size or sha256 null)" - "size" twice.
7. **families/glimmer.py:36-38's VISION note** still says the mmproj is "streamed per encode on every host" and "the picture encodes on the CPU", while families/nemochonk.py's VISION was rewritten to "not in this release". The note is descriptor metadata (nothing in saguaro.py or the doc generators reads glimmer's VISION - verified), so nothing user-facing contradicts the menu, and the plan names only nemochonk_about() and the pages; but the two families' descriptors now read inconsistently, and REPORT §7.3 leaves the Glimmer text-only scope to the manager anyway. One line to align, whenever the manager answers §7.3.

### Observations (no action)

- NC's "others" keeps the mmproj pins importable (--import-model matches a local copy by size/sha256; nothing is downloaded and no pack carries an mmproj role, so the imported tower file is never served) - consistent with the plan's "No mmproj download".
- import_catalog (saguaro.py:5531-5549) still lists Flash's importable files: import matches copies a user already holds; Flash itself stays out of the offer (--model nemochonk-flash stops at setup). "Leave it out" is about the offer, and the offer leaves it out.
- The plan's "remove 'pictures'" is implemented as "text only in this release - the model host serves no pictures" on every touched surface: the word survives only inside the negation, which is the plan's own phrase. The about tests assert the claims are gone ("Pixtral", "video").
- No locks, threads or stdout interleaving surface in the diff: the menus are single-threaded interactive code on the setup's own stream; nothing new takes a lock.
- serve/qfn_engine.py and every generated file are untouched (the diff's 16 files are catalogs, setup modules, saguaro.py, families/nemochonk.py, maya_quants.py, tests and docs); the branch touches no C++, so the CUDA/HIP builds below are sanity, not necessity.
- No path outside the repo and no secret in the diff (checked: no /data, /tmp, /opt, /home literals on added lines; no token material).

## Checks run (this review; CPU only except the two builds, which compile and do not run the engine)

- **HIP syntax check** (the manager's command, never deferred): `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` -> clean, 646/646 (app 2, engines/qfn 264, ggml 56, models 35, runtime 14, scratch 6, src 192, tests 75, tools 2), EXIT:0. Log: scratch/review-hip-check.log. Matches the REPORT's claim (run twice by the coder; the merge touches no C++, as the REPORT says).
- **CUDA build**: `python3 tools/build.py scratch/build-review-cuda --nvcc /usr/local/cuda-13.1/bin/nvcc --llama-dir /data/llm/toolchains/llama.cpp-3cf03257` (the pin 3cf03257f219..., the toolchain checkout the HIP check uses) -> sm_75, 252 files, 10:49, EXIT:0, engine binary built (scratch/build-review-cuda/qfn/saguaro-qfn, 117 MB). Log: scratch/review-cuda-build.log.
- **Test modules, one at a time** (every count matches the REPORT): tools.test_setup_nemochonk 32 OK; tools.test_setup_glimmer 33 OK; tools.test_maya_quants 26 OK + 1 skip; tools.test_family_descriptors 20 OK; tools.test_cfg7_completeness 15 OK; tools.test_models_doc 6 OK; tools.test_readme_models 1 OK; tools.test_docs_new_engines 7 OK; tools.test_docs_testing 4 OK; tools.test_attribution 8 OK; tools.test_changed 11 OK.
- **scratch/smoke_menu.py** (the coder's menu smoke, untracked): passes - the geometry hold's covered cases, both menus' drill-down, fit warn + confirm y/n, the before-pack default, the row sizes and fit lines, the about lines. It does not cover finding 1's case (nit 2).
- **The holds' grounds verified against the engine's own headers** (finding 2/4 of the table above): moe_types.hpp:45-49 and glimmer_linear.hpp:79-87.
- **Merge/base verified**: 13c4d2026 is HEAD's ancestor through merge c877124231 (parents abe0daac4 + 13c4d2026); a422af5f4 is an ancestor; the tip's four commits touch no docs (the settlement's "no docs overlap" holds).

## GPU tests left to the manager (never run here - the cards serve other work)

The eleven card checks owed (REPORT §5; the plan's row 9/12 - each offered file: one load + one answer, on a cc 6.1+ CUDA or gfx1201 ROCm card, plus the drafter's acceptance on the load for Glimmer's packs):

- NemoChonk Nano: MXFP4 (ggml-org, 53.4 GB), Q2_K (ggml-org, 44.2), UD-Q2_K_XL (unsloth, 38.3), UD-Q3_K_XL (unsloth, 49.9), UD-Q8_K_XL (unsloth, 58.0, two shards under UD-Q8_K_XL/ - the foldered download path is covered by test_the_entry_url_carries_the_folder; the load is the check).
- Muse Glimmer: INT4 Q4_K (meta-models, 15.69 + 1.88), Q4_K_M (ggml-org, 19.25 + 2.96), UD-Q5_K_M (unsloth, 19.19 + 2.96 - the drafter from unsloth's dflash/ subfolder), UD-Q5_K_XL (unsloth, 21.78 + 2.96), UD-Q6_K_XL (unsloth, 26.25 + 2.96), Q8_0 (ggml-org, 29.61 + 2.96).

The UD-Q3_K_XL load also settles REPORT §7.1 (its tensor types: if the file carries Q3_K tensors, it belongs in held_types until nc-gl-quant-types merges).

## Verdict

FIX-FIRST on finding 1 alone - a one-function fix inside the plan's scope (resolve an explicitly offered `geo` before failing on the stale `before` record), after which the nits 2-7 are mergeable as they stand. Everything else in the diff is sound: the menus, the holds (verified against the engine's headers), the pins, the merge and the docs all match the plan and the report, and every check re-runs clean here.