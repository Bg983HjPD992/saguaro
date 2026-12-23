# REPORT-int-14w.md - 1.4.0-rc2 integration (PLAN-int-14w.md), run 2026-12-23

Worktree: saguaro/q1-int-14w, started at 2ed10d94ad (the tip of the manager's rolling base
saguaro/q1-rc2). Six commits, each named-path (never `git add -A`); no Co-Authored-By / Claude-Session /
Assisted-by lines; nothing pushed (the manager's). VERSION untouched (1.4.0-rc1; the manager tags).
serve/qfn_engine.py untouched. CPU only throughout: no GPU test binary, no engine run, no nvidia-smi /
rocm-smi load, no download; the HIP syntax check and the CUDA-less builds are compile-only; the toolchain
paths appear only as the brief's HIP arguments and the sanctioned venv python; every path relative except
those; scratch/ for every log; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents; no questions
asked; no BLOCKED.md (nothing required could not be done here).

## 1. The merges (plan lines 2-16 and the base-change note)

The plan's base changed (manager 12-22 ~21:10 PST): saguaro/q1-rc2 (LOCAL), the manager's rolling merge.
At start, HEAD was the q1-rc2 tip (2ed10d94ad). Every branch the plan lists was checked with
`git merge-base --is-ancestor saguaro/q1-<b> HEAD`: **all fifteen are already ancestors** -
p40-g4-diag, g1-no-stale-resume, update-stale-shadow, g4-pressure-cleanup, p40-expert-on,
update-env-migrate, kl-settings-file, setup-nc-gl-offer, mac-gpu-headroom, nc-gl-quant-menu,
pause-resume-save-race, nc-gl-quant-types, int-speed-a, gl-dflash2-e2e, nc-speed-ep. Per the base-change
note ("Merge only what `git merge-base --is-ancestor` says is missing"), **zero merge commits were needed**
- the manager's rolling merge had taken all of them in. Notes on three of them:

- **mac-gpu-headroom** (plan line 5, Metal only, "merge if the branch exists locally"): the branch exists
  locally and is an ancestor (the manager merged it at a235484b2d). Nothing to do.
- **pause-resume-save-race** (plan line 14): the branch carries no unique commit against HEAD - its tip is
  the rc2pre commit (b0aa7927bd); the fix landed with int-14v. Nothing to do.
- **int-speed-a** (plan lines 15-16, "If int-speed-a has not passed, stop and write BLOCKED.md naming
  it"): its review's verdict was FIX-FIRST (606494f0ec: four speed switches default ON against the plan's
  binding "All switches default OFF here"). The manager merged it anyway at 7dad275398 - the merge is in my
  base, done by the manager, and the plan's later base-change note governs what I merge (nothing). I did
  not stop: there was no merge for me to make, and halting would have abandoned the plan's remaining
  steps (the 12-23 additions included). **The tree ships with the switches ON by default** -
  SAGUARO_GLM_MMVQ (unset routes; src/kernels/cuda/glimmer_linear.cu:291-297),
  NEMOCHONK_MMVQ_IL (unset takes the table; models/nemochonk/kernels/mm_il_table.hpp:153-159),
  NcOptions::gdp_fused = true and gdp_replay = true (models/nemochonk/model/nc_model.hpp:70,81) - so the
  plan's "switches off until the card window on this build" is NOT satisfied in the tree. Each has its
  OFF arm (=0 / =snapshot; the branches' own tests hold the two arms bit-identical). The review's Q2 -
  direct the flip, or explicitly accept the ON defaults and reconcile with the plan's line 6 - is the
  manager's call and stands open (section 9, Q1). No CHANGELOG speed claim was made for this reason and
  because the card A/Bs have not run (section 5).

Sup-state for the plan's "each only if its sup state is done/passed (ask the manager in REPORT for any not
yet passed)": everything listed is merged in the base; of the merged branches, int-speed-a's review was
FIX-FIRST (above), nc-speed-ep's first review was FIX-FIRST (4548ced8e) fixed at c8e9efacf5 and
re-reviewed MERGE-WITH-NITS (5a51e3bf8f; its nits 3-4 are the review's own manager items, recorded in the
branch's FIX-REPORT section 5.2), and nc-gl-quant-menu's first review was FIX-FIRST, fixed, re-reviewed
MERGE-WITH-NITS (the one carried nit - families/glimmer.py's stale VISION note + QUANTS comment - is
handled in section 3: the picture half was this plan's wording work, the QUANTS comment stays the
manager's). All the rest passed their reviews.

Task papers: `git ls-files` carries no PLAN-/REPORT-/REVIEW-/FIX-REPORT paper of any branch (the tree was
already clean; "Drop every branch's task papers" needed nothing). PLAN-int-14w.md stays (this job's plan).

## 2. The held files (plan's 12-23 addition) - commit 89634a0cfb

nc-gl-quant-types has merged into the base (f75d523b2c). What the engine accepts today, verified in the
tree:

- NemoChonk MoE library: models/nemochonk/moe/moe_types.hpp's type_supported() now carries Q3_K (11) and
  IQ4_XS (23) (moe_types.hpp:52-57); the GPU MoE path carries both (moe_gpu.cu's expert dispatch
  expert_kernel<..., kTypeQ3_K / kTypeIQ4_XS> at :1446-1447, dense_kernel/launch_dense at :1419-1426);
  the CPU dense path reads them through moe::dense_mm (nc_ops_cpu.cpp:53-67: mat_supported = mm_type ||
  moe::type_supported).
- NemoChonk dense path on the card: kernels/mm.cu's MmWeight is {F32, BF16, Q8_0} (mm.hpp:24) and
  nc_ops_gpu.cu's mat_supported (:124-127) / matmul (:211-214) take nothing else - "the GPU dense path is
  F32 / BF16 / Q8_0". The GPU dense dispatcher's wiring to the MoE library's dense kernel is the open
  manager decision REPORT-nc-gl-quant-types.md section 5 names.
- Glimmer: include/maya/kernels/glimmer_linear.hpp's supported() (:85-93) now carries IQ2_XXS (16),
  IQ3_XXS (18), IQ3_S (21), IQ2_S (22), IQ4_XS (23) and BF16 (30) (the 12-22 record's missing set was
  16,17,18,19,21,22,30,39 - IQ2_XS (17), IQ1_S (19) and MXFP4 (39) are still missing).

Per held file (the catalog's pins are the record; the worktree carries no GGUF header record for the
Glimmer files - the menu REPORT names ggufhdr.py as outside the worktree):

| File | Verdict | Why |
| --- | --- | --- |
| NemoChonk Nano UD-IQ3_XXS | **importable as published** (held_types -> others/unsloth, pin unchanged: 41400149536 B / 188ff748...) | its six Q3_K tensors are EXPERT tensors (the 12-22 catalog note; quant-types' 85e9c546bf names them "UD-IQ3_XXS's six expert tensors"); the MoE path - type_supported() plus the GPU expert dispatch - reads Q3_K on the card. Not a menu entry; the menu stays as it is. |
| NemoChonk Nano UD-IQ2_XXS | **stays held, type named: IQ4_XS** (and the file's dense Q4_K / Q5_K / Q6_K, ref/gguf-headers-nemochonk.md:24) | its two IQ4_XS tensors are DENSE (attn / mixer); IQ4_XS is in type_supported() but the card build's dense path (mm.cu's MmWeight / nc_ops_gpu.cu) takes F32 / BF16 / Q8_0 only - the CPU dense path reads it via moe::dense_mm, the GPU dense dispatcher does not route it yet (the manager's open decision). Its dense Q4_K / Q5_K / Q6_K tensors lack the GPU dense path no more than IQ4_XS does. |
| Glimmer BF16 model + DFlash-2 drafter, ggml-org and unsloth (4 files) | **importable as published** (held_types -> others, pins unchanged) | BF16 (30) is in supported() since nc-gl-quant-types; a BF16 file's tensors are BF16 + F32, both supported; the loader's block_geometry gate already knew the type (quant-types' REPORT). |
| Glimmer UD-IQ4_XS | **importable as published** (pin unchanged) | the 12-22 record names its special type: IQ3_S (21, now supported), plus the IQ4_XS (23) its name says - both in supported() now. |
| Glimmer UD-IQ2_M / UD-IQ2_XS / UD-IQ2_XXS / UD-IQ3_M / UD-IQ3_XXS / UD-Q2_K_XL / UD-Q3_K_XL | **stay held, types named: IQ2_XS (17), IQ1_S (19), MXFP4 (39)** | the 12-22 record of the group's tensor types includes those three, and supported() still lacks them; which file carries which is NOT on record in the worktree (no GGUF headers here), so per the plan's rule ("Any type missing -> stays held, with the type named") they all stay. UD-IQ2_XS definitely carries IQ2_XS (its name). If the manager puts the headers on record, the clean ones can return (section 9, Q2). |
| Glimmer NVFP4 model + drafter (2 files) | **stay held** | plan: "NVFP4 files ... stay held" (Blackwell-only; the type is not in supported()). |
| every mmproj (meta-models INT4; ggml-org BF16 + Q8_0; unsloth BF16 + Q4_K_M + Q8_0) | **stay held** | plan: "every mmproj stay[s] held" - the model host serves no pictures in this release (serve/model_host.py's generate() refuses embeddings, "the model host serves no pictures yet"), text only; no mmproj is downloaded or configured. |

The held files became importable by moving them into each catalog's "others" with their pins byte-identical
to the hold record (the NC test pins UD-IQ3_XXS's returned entry's size and sha256; the GL test pins the
four returned GL names). Not menu entries - the menus are untouched. Every comment / docstring / test
comment that said "until nc-gl-quant-types merges" (or "lands ...") is corrected - the two setup modules'
module docstrings and held() / importable() / default_for() docstrings, maya_quants.py's label comment,
families/nemochonk.py's keys comment, both catalogs' notes (root, held_types, others, Paul's "named"
record - "held 12-22" kept, the reason updated), and both test modules; `git grep 'until nc-gl-quant-types'`
over the tree (minus the plan) is clean.

Tests (one at a time): tools.test_setup_nemochonk 32 OK, tools.test_setup_glimmer 34 OK,
tools.test_setup_menus 17 OK, tools.test_models_doc 6 OK, tools.test_maya_quants 26 OK,
tools.test_family_descriptors 20 OK.

## 3. The wording (manager 12-22) - commits 7f662dd915, 3f3be7476d

The model host serves NO pictures or video yet (serve/model_host.py's generate() refuses embeddings).
Checked wherever the plan names, and wherever pictures are claimed:

- README.md: the hero line "New in 1.4.0, text only and not fully tuned yet ... NVIDIA and AMD, not the
  Mac" - no picture claim.
- docs/models/nemochonk.md: "Text only for now. The model itself can read pictures. Saguaro refuses them
  for this model."; "Pictures." under Not supported yet. The speed line stays the measured one: "19.9
  tokens/s ... one chat, no drafting" (bench s5.out 12-21 23:13's figure).
- docs/models/glimmer.md: "Text only for now. The model itself can read pictures and video. Saguaro
  refuses them for this model."; "Pictures and video." under Not supported yet; "NVFP4 files do not
  load."
- docs/RELEASE-1.4.0.md: "Two new models, text only for now."; the 19.9 / 143 tokens/s figures.
- CHANGELOG.md: the 1.4.0 section's two-model bullet "Text only for now, on NVIDIA and AMD, not on the
  Mac"; "The setup offers both (`--model nemochonk`, `--model glimmer`); they are no PC's default" - true
  now setup-nc-gl-offer and the menu are in, and the Glimmer bullet says so too (both models named in the
  one bullet; the rc2 section's new menu bullet repeats it).
- The setup's own text: both setup modules and both catalogs say "the model host serves no pictures in
  this release, text only"; no mmproj is downloaded or configured (NC's packs are model + mtp; GL's
  PACK_ROLES is ("model", "drafter"); the held mmproj pins are offered nowhere and importable nowhere -
  importable() reads packs + others only).
- No per-host "default" claim while models.json says TODO: the docs say "no PC's default moves to it" /
  "they are no PC's default"; the catalogs' host defaults stay TODO (G3) markers.
- Fixed: families/glimmer.py's VISION note described the tower as "streamed per encode on every host ...
  the default pack carries it" - the pre-menu shape, a picture claim (the menu review's nit 7's image
  half). It now says the release truth: not in this release, the host serves no pictures, pictures (and
  the tower's video) come later, the mmproj GGUFs stay published and pinned in held_types. The QUANTS
  comment's staleness in the same file ("the Q8_0 pack is mangonel's extra" - the per-host extras are gone
  since the 12-22 menu) is not a picture claim; it stays the manager's (section 9, Q4).
- families/nemochonk.py's VISION note already said "not in this release" - left as it is.

## 4. docs/MODELS.md - commit 7f662dd915

The NemoChonk and Muse Glimmer sections shortened to match their pages (what the family is, the hardware,
text only, the measured speed or "no measured speed to quote yet", the context-menu line, the pointer to
the page); the internal job name gone - "the Mac's Metal kernels are planned inside metal-unify" became
"no Mac version" in both at-a-glance rows and both sections (`git grep metal-unify` over docs/, README.md,
CHANGELOG.md is clean). Both sections keep the one "Its context menu: 32768 to 1048576 tokens" line
tools/test_models_doc.py pins. The at-a-glance rows' AMD cells and the disk-room line follow.

## 5. CHANGELOG "Fixed since rc1" - commit a9986b7bba

The section ("**1.4.0-rc2 - fixed since rc1**", the manager's) gained the user-facing items the rc2 merges
brought that it did not carry, one bullet each: the setup's new-model menus the same on every PC (the plan's
"the setup offers" bullet); Glimmer's DFlash-2 drafter end to end; the more-readable published files (the
new types, the files that returned importable, the still-held files named with their types); the P40 expert
kernels on by default (#34, cross-referenced to the 1.4.0 section's figures); the P40 --vram-elastic give
path; the QFN build's include order; and the gate tools' no-stale-resume stamps, the step session-save
cleanup + full-disk pre-check and the long-context check's thinking-off. No speed claim for the speed work
(int-speed-a / nc-speed-ep): the card A/Bs are the manager's and the switches' defaults are open (Q1).
NemoChonk's speed stays "19.9 tokens/s, one chat, without drafting" everywhere it appears.

## 6. Merge regressions found and fixed (the integration's own catches)

- **README.md's "Tested on" table** (commit 7f662dd915): the 2ed10d94ad merge of nc-gl-quant-menu resolved
  README against its first parent and dropped the two rows the branch added (abe0daac44: NemoChonk / Muse
  Glimmer 1.5 30B), breaking tools.test_readme_models on the base tip (verified: it failed at 2ed10d94ad
  too, before any of my commits). The two rows are restored.
- **serve/test_savings.py's OfferedFamilies** (commit 1ba6908de3): setup-nc-gl-offer registered
  nemochonk and glimmer in saguaro.py's FAMILIES without updating the test's served() name table, so
  `set(names) == set(FAMILIES)` failed - the serve suite's one failure on the base tip (my diff touches
  none of the files involved; verified against 2ed10d94ad). Fixed per the house pattern: served() reads the
  two families' catalogs (nemochonk: both geometries' names, each resolving to its own price entry -
  nemochonk-nano / nemochonk-flash, OpenRouter's 12-20 list; glimmer: Muse-Glimmer-1.5-30B, pinned
  unpriced on purpose - no source lists an API price for it and a price is never invented, as
  CYBER-FROST-3.8-PS's is). serve.test_savings 54 OK.
- **tools/check_win_macros.py** (commit 697a2a6b38): the guard (GitHub #31: windef.h's `far` macro replaces
  every whole-token use in a Windows TU that has seen windows.h) flagged 15 uses of `far` as an identifier
  that q1-nc-speed-ep's far-card work brought in - the tools suite's one real failure on the base tip.
  Renamed per the guard's own prescribed fix (as int-speed-a's ead28fb655 did for `small` -> `tiny`):
  nc_place.hpp's prefix-sum vector `far` -> `far_acc`, nc_model.cpp's far-card local `far` -> `far_card`,
  model_place_fake_test.cpp's count `far` -> `far_count`. Prose and string literals keep the word (the
  guard strips them; the preprocessor replaces whole tokens only). Guard clean over the 1597 files; the
  CPU build's incremental rebuild rc 0; tools.test_check_win_macros 15 OK.

## 7. The checks (CPU only, one at a time)

- **CPU build of every engine family the tree builds here**: cmake -S . -B scratch/build-cpu -G Ninja
  -DMAYA_BUILD_TESTS=ON, configure rc 0; `cmake --build scratch/build-cpu -j 24` **546/546 rc 0, no errors**
  (scratch/cpu-configure.log, scratch/cpu-build.log) - the top-level project with every family it builds
  here (the runtime, glm / ds4 / mm3 / hy4 / ik2 / ling / nemochonk / glimmer and their test targets; the
  QFN engine is the setup's own configure, engines/qfn). The 4 warnings are the known pre-existing set
  (engine_server.cpp's unused function, dsa.cu's maybe-uninitialized, a system header, an allocator
  warning) - the same set past reviews recorded; this job's C++ diff is the three identifier renames,
  rebuilt clean (28 targets). No third_party/llama.cpp in the worktree; nothing here needed it.
- **Tools suite** (`python tools/run_tests.py` on the setup's .venv python - the documented
  `python -m unittest discover -s tools -p "test_*.py"`): **4644 ran, 6 failed, 86 skipped**
  (scratch/tools-suite.log / .err). The six: test_check_win_macros x1 (the `far` identifiers - FIXED,
  15 OK re-run); test_setup_tui x2 and test_p40_sweep_disk x1 (load flakes beside the build - green re-run
  alone: 25 OK and 13 OK); test_rename_upstream's RealTree x2 (the known base pair - the tree-wide
  strata/maya rename check's findings name no file this job touched; carried as before, section 9 Q6).
- **Serve suite** (`python -m unittest discover -s serve -p "test_*.py" -t .`, docs/RELEASE-CHECKS.md's
  command): first run 2636 ran, 1 failed (test_savings OfferedFamilies - FIXED, section 6), 55 skipped;
  final run after the fix: **2636 ran, OK (55 skipped)** (scratch/serve-suite.log / serve-suite2.log). The
  55 skips are environmental (the suite's own optional-module skips).
- **HIP syntax check** (the brief's exact command, never deferred; run twice - after the catalogs/docs and
  after the C++ rename, so the final tree is the checked one): **rc 0, 646/646 sources clean for gfx1201**
  (app 2, engines/qfn 264, ggml 56, models/ 35, runtime/ 14, scratch 6, src/ 192, tests/ 75, tools/ 2;
  scratch/hip-check.log, scratch/hip-check2.log).
- Named modules re-run one at a time during the work: tools.test_setup_nemochonk 32 OK,
  tools.test_setup_glimmer 34 OK, tools.test_setup_menus 17 OK, tools.test_models_doc 6 OK,
  tools.test_maya_quants 26 OK, tools.test_family_descriptors 20 OK, tools.test_docs_new_engines 7 OK,
  tools.test_docs_testing 4 OK, tools.test_readme_models 1 OK, tools.test_check_win_macros 15 OK,
  tools.test_setup_tui 25 OK, tools.test_p40_sweep_disk 13 OK, serve.test_savings 54 OK.

## 8. The GPU tests left to the manager (never run here - the cards serve other work)

- nc-gl-quant-menu's eleven card checks: each offered file one load + one answer, plus Glimmer's drafter
  acceptance; the UD-Q3_K_XL load settles that REPORT's 7.1, and 7.2/7.3 come due with the card round.
- nc-gl-quant-types' card checks: the on-card device parity of the seven new types (the HIP check is
  compile-only); the published UD files loaded and run on a card (UD-IQ2_XXS / UD-IQ3_XXS / UD-Q3_K_XL /
  UD-IQ4_XS / BF16); the nc_ops_gpu.cu dense-dispatcher integration decision (section 9 Q3).
- **This job's unholds, card-confirmed**: NemoChonk Nano UD-IQ3_XXS and Glimmer's four BF16 files +
  UD-IQ4_XS - one load + one answer each. The unhold decisions rest on the worktree's records (the 12-22
  catalog notes, the menu REPORT's type list, ref/gguf-headers-nemochonk.md); the loads settle them.
- int-speed-a / nc-speed-ep: the TP2 A/B (now runnable with the MoE half at the cache sized), the EP A/B +
  the share sweep (the far card's footprint reading), the device parity tests under a GPU build, the IL
  table sweeps, the -Xptxas -v check, the P40 sm_61 build, the draft-measure runs, the standalone env
  gates, the full suite on the box.
- p40-g4-diag: the six Paul re-run items (the yield line, elastic-start, one VLEND picture request, the
  1-slot smoke without OOM, pause/layer-pause under pinned tools, the optional mangonel/mortar A/B).
- gl-dflash2-e2e: the card acceptance runs (the drafter acceptance per position on a card).

## 9. Open questions for the manager

1. **int-speed-a's switch defaults** (section 1): the plan says "switches off until the card window on this
   build"; the tree ships SAGUARO_GLM_MMVQ / NEMOCHONK_MMVQ_IL / NEMOCHONK_GDP_FUSED /
   NEMOCHONK_GDP_ROLLBACK ON by default (each with its OFF arm, the branches' tests holding the two arms
   bit-identical). The review's Q2 stands: direct the flip + test updates with card access, or explicitly
   accept the ON defaults for rc2. The manager merged the branch as-is (7dad275398); this report records
   the state, it does not decide it.
2. **Glimmer's remaining held files**: the per-file tensor types are not on record in the worktree (no
   GGUF headers; the 12-22 record of the group is IQ2_XXS 16 / IQ2_XS 17 / IQ3_XXS 18 / IQ1_S 19 / IQ3_S
   21 / IQ2_S 22 / MXFP4 39, and supported() still lacks 17 / 19 / 39). With the headers on record, the
   clean ones (plausibly UD-IQ2_XXS / UD-IQ3_XXS / UD-IQ2_M / UD-IQ3_M if their headers show only
   now-supported types) can return; UD-IQ2_XS stays held while IQ2_XS (17) is out of supported().
3. **NemoChonk UD-IQ2_XXS's return**: the GPU dense dispatcher's wiring (nc_ops_gpu.cu's matmul /
   mat_supported routing the dense Q8_K types - Q4_K / Q5_K / Q6_K / IQ4_XS - to the MoE library's dense
   kernel, moe_gpu.cu's launch_dense, which already carries them; the CPU dispatcher does). The manager's
   call per REPORT-nc-gl-quant-types.md section 5; until then the file stays held with the types named.
4. **families/glimmer.py's QUANTS comment** still says "one default pack on every host - Q5; the Q8_0 pack
   is mangonel's extra" - stale since the 12-22 menu (the per-host extras are gone). The menu review left
   it (nit 7's other half) to the manager's scope decision; not a picture claim, so this plan's wording
   rule did not cover it.
5. **The NC catalog's "others" carries mmproj-BF16.gguf / mmproj-F16.gguf pins as importable** (the prior
   review's observation, "no action"): nothing downloads them (--import-model matches local copies only,
   and the setup offers no mmproj), but the plan says "every mmproj stay[s] held" - keep the pins as
   importable records or drop them?
6. **The known base failures carried**: tools.test_rename_upstream's RealTree x2 (the tree-wide
   strata/maya rename check) - unchanged by this job, carried as the past reviews did.
7. **The serve suite's 55 skips** (environmental) and the tools suite's 86 skips (the suite's own
   optional-module skips) - listed for the record, none is a card check.

## 10. The commits

1. 89634a0cfb - the held files re-checked (section 2): the two catalogs, the two setup modules,
   maya_quants.py, families/nemochonk.py, the two test modules.
2. 7f662dd915 - docs/MODELS.md shortened, metal-unify gone; README's "Tested on" rows restored.
3. a9986b7bba - CHANGELOG's rc2 section's seven bullets.
4. 3f3be7476d - families/glimmer.py's VISION note says the release truth.
5. 1ba6908de3 - serve/test_savings.py follows the two model-host families into FAMILIES.
6. 697a2a6b38 - the Windows macro guard's `far` identifiers renamed.
7. (this report) - committed with `git add -f` past the shared info/exclude that names report papers, the
   house pattern.