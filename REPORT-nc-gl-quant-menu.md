# REPORT-nc-gl-quant-menu - the setup's NemoChonk and Glimmer offers are Ken's 12-22 quant menu (rc2)

Plan: PLAN-nc-gl-quant-menu.md (Ken 12-22; rc2). Base the plan named: a422af5f4 (the setup job's committed code).
Branch: saguaro/q1-nc-gl-quant-menu, from 402a5b0f2 - the local saguaro/q1-setup-nc-gl-offer tip the branch was cut
from (a descendant of a422af5f4; the plan's base's own branch ref does not exist on this machine - the setup job's
branch is local, and the plan's "merge its newest tip" step became real when that tip moved to 13c4d2026 during the
job; §6).
Commits: 3329aff7c8 (1, NemoChonk's catalog), 296a913ea4 (2, Muse Glimmer's catalog), e8bae4fca2 (3, the setup's
menus), abe0daac44 (4, the docs), c877124231 (the merge of setup-nc-gl-offer's newest tip), 98cf75dce2 (5, the
merge's overlap settled), this report's commit.

## 1. What the menu offers

**NemoChonk Nano** - five published files, every one pinned by revision and sha256 (tools/nemochonk/models.json),
each pack the model file(s) + the shared MTP head (3.53 GB), no mmproj:

| Pack | From | Size | Screen |
| --- | --- | ---: | --- |
| Q2_K | ggml-org | 44.2 GB | first screen |
| MXFP4 | ggml-org | 53.4 GB | first screen |
| UD-Q2_K_XL | unsloth | 38.3 GB | more published files |
| UD-Q3_K_XL | unsloth | 49.9 GB | more published files |
| UD-Q8_K_XL | unsloth | 58.0 GB (two shards, under the UD-Q8_K_XL/ subfolder) | more published files |

UD-IQ2_XXS (26.8 GB) and UD-IQ3_XXS (41.4 GB) are **held**: the plan's own criterion - UD-IQ2_XXS carries two IQ4_XS
tensors and UD-IQ3_XXS six Q3_K expert tensors, and neither type 23 (IQ4_XS) nor type 11 (Q3_K) is in
models/nemochonk/moe/moe_types.hpp's `type_supported()` (verified: F32, F16, BF16, Q8_0, MXFP4, IQ3_S, Q2_K, IQ2_XXS,
IQ2_XS, IQ3_XXS, IQ1_S, IQ2_S, Q4_K, Q5_K, Q6_K).  Per the plan (row 20), UD-IQ2_XXS stays off the first screen
until nc-gl-quant-types' IQ4_XS part merges; both files' pins stay on record in the catalog's `held_types`, and
neither is offered nor importable.  UD-Q4_K_XL left the packs (its composition is the MXFP4 file's - two shards,
MXFP4 experts, Q8_0 dense, no Q4_K tensor) into `others`, importable as published.

**NemoChonk Flash is not offered in this release** (the plan's row 10: MXFP4 233 GB / Q2_K 192 GB stay listed only
if a REPORT shows Flash ran on our engine - none does; the worktree carries no such record).  Its catalog data and
pins stay, `offered: false` with a note; `--model nemochonk-flash` (or a setup before of it) says so and stops,
pointing at Nano.  When a measured run shows, Flash returns as published.

**Muse Glimmer 1.5 30B** - six published packs, every one pinned (tools/glimmer/models.json), each the model file +
its DFlash-2 drafter, no mmproj:

| Pack | From | Model | Drafter | Screen |
| --- | --- | ---: | ---: | --- |
| INT4 Q4_K | meta-models | 15.69 GB | 1.88 GB (Q4_K, Meta's trained pair) | first screen - **the default** |
| UD-Q5_K_M | unsloth | 19.19 GB | 2.96 GB (Q8_0) | first screen |
| Q8_0 | ggml-org | 29.61 GB | 2.96 GB (Q8_0) | first screen |
| Q4_K_M | ggml-org | 19.25 GB | 2.96 GB (Q8_0) | more published files |
| UD-Q5_K_XL | unsloth | 21.78 GB | 2.96 GB (Q8_0) | more published files |
| UD-Q6_K_XL | unsloth | 26.25 GB | 2.96 GB (Q8_0) | more published files |

Held, not offered and not importable (the catalog's `held_types`, pins on record): the IQ2..IQ3 / Q2_K_XL / Q3_K_XL /
UD-IQ4_XS / BF16 files - include/maya/kernels/glimmer_linear.hpp's `supported()` lacks their types (BF16 30, IQ2_XXS
16, IQ2_XS 17, IQ3_XXS 18, IQ1_S 19, IQ3_S 21, IQ2_S 22, MXFP4 39; UD-IQ4_XS carries IQ3_S) until nc-gl-quant-types
merges - every mmproj (text only in this release), and unsloth's NVFP4 files (Blackwell-only).  `others` keeps the
four loadable community files: ggml-org's Q4_0 drafter (1.57 GB) and unsloth's UD-Q4_K_XL (15.69 GB), UD-Q5_K_L
(19.77 GB) and Q4_K_M drafter (1.88 GB).  docs/models/glimmer.md names only these as importable - no file `supported()`
refuses is called importable (the plan's row 12).

**Text only in this release** (the plan's rows 11-12, applied to both families): no mmproj is downloaded anywhere,
"pictures" is out of `nemochonk_about()` and the pages (the model host serves no pictures), and the docs say
"text only in this release".  This is a scope extension beyond the plan's letter (which names nemochonk_about() and
the pages): Glimmer's pictures/video claims went with it - flagged here for the manager.  The vision towers stay
described as the models' design (they are part of the architecture); nothing of them ships now.

## 2. The menu as the setup shows it (the plan's rows 15-19)

Per family, one screen (saguaro.py `choose_nemochonk_pack` / `choose_glimmer_pack`, the shared `_menu_screen`):
the first screen's picks, then **"more published files"** as the last entry (every other loadable pack; choosing it
shows the rest).  The same entries on every PC - nothing hidden by a host class (Glimmer's old per-host `extra`,
Q8_0 on mangonel only, is gone).  Each row: the shown name, the main file's size with the drafter's (the MTP head /
the DFlash-2 drafter's) beside it, the catalog's blurb, and a fit line - "fits this PC" or "bigger than this PC's
memory: it reads from the SSD, slowly" (menu_budget_bytes: the cards' VRAM + this PC's RAM; the engine's `--plan`
is the fit authority once it ships).  Too big is a **warning and a confirm, never refused** (No returns to the menu;
--yes takes the pick).  No quality claim we have not measured: the blurbs say "a larger file, closer to the
original", never "best quality".  The setup before's pack stays the default.  Sizes are the main file; the plan's
"best for" texts are hints in the rows, never filters.

NemoChonk's geometry question offers the offered geometries only; with one (Nano) there is nothing to ask.

## 3. Files changed

- **1** (3329aff7c8): `tools/nemochonk/models.json` (the five packs + first_screen + held_types + Flash
  offered=false + others), `tools/nemochonk/setup.py` (offered_models / held / first_screen / more_packs / main_gb /
  drafter_gb; footprint() carries None where the header bytes are not on record; about()), `families/nemochonk.py`
  (notes), `tools/maya_quants.py` (the three new pack labels; the old two stay for configs written before the menu),
  `tools/test_setup_nemochonk.py`.
- **2** (296a913ea4): `tools/glimmer/models.json` (six packs + default_pack + first_screen + held_types; hosts'
  extras gone), `tools/glimmer/setup.py` (PACK_ROLES model+drafter, packs / pack / pack_files / default_pack_name /
  first_screen / more_packs / held / main_gb / drafter_gb / offered / entry(pack); fit() without extras;
  host_config() defaults to the default pack; about()), `tools/test_setup_glimmer.py`.
- **3** (e8bae4fca2): `saguaro.py` - the geometry hold, the two pack menus, menu_budget_bytes, the Glimmer flow
  pack-parameterised (glimmer_entry(pack) / glimmer_dir(..., pack) / glimmer_model_step(a, d, pack) -> {model,
  drafter} / write_config_glimmer(..., pack) with the installer record's quant), nemochonk_about()'s menu line,
  model_option's unknown-model text (Nano).
- **4** (abe0daac44): `docs/models/nemochonk.md`, `docs/models/glimmer.md`, `docs/MODELS.md` (both rows, both
  sections, the disk-room line), `README.md` (the hero line), `CHANGELOG.md` (1.4.0's two bullets),
  `tools/test_models_doc.py` (OFFERED["nemochonk"] is Nano only).
- **5** (98cf75dce2, the merge's overlap): `tools/glimmer/setup.py` - GL.entry() records source_folders like
  NC.entry() does (the tip's review fix 1); `tools/test_setup_glimmer.py` / `tools/test_setup_nemochonk.py` - the
  tip's tests adapted to the menu (§6).

## 4. Tests (one module at a time, CPU only; no GPU, no engine, no download)

| Module | Result |
| --- | --- |
| tools.test_setup_nemochonk | 32 OK (the menu, the hold, the pins, the entries, the about lines, the tip's wiring + folder-URL tests on the menu's packs) |
| tools.test_setup_glimmer | 33 OK (the six packs, the first screen and the rest, the held files offered nowhere and importable nowhere, the gate, the entries - int4_q4_k 17.57 GB, q8_0 32.57 GB - the tip's wiring + a GL folder-URL test) |
| tools.test_maya_quants | 26 OK, 1 skip |
| tools.test_family_descriptors | 20 OK |
| tools.test_cfg7_completeness | 15 OK |
| tools.test_models_doc | 6 OK |
| tools.test_readme_models | 1 OK |
| tools.test_docs_new_engines / test_docs_testing / test_attribution / test_changed | 7 / 4 / 8 / 11 OK |
| scratch/smoke_menu.py (fakes: the menus, the geometry hold, the about lines) | OK |
| tools/hip_syntax_check.py (gfx1201, rocm-7.1-syntax, ggml 3cf03257, -j 16) | clean, 646/646, EXIT:0 - run after step 4 and again after the merge (the merge and the settlement touch no C++) |

The whole tools suite was NOT run (the manager's 12-22 21:40 note: the machine is busy; the manager runs it on the
merge), per the setup job's own report's pattern.

## 5. The card checks owed (the plan's row 12: each offered file, one load + one answer)

Not run here (CPU only; no GPU, no engine, no download).  For the manager, per offered file - one load on a
cc 6.1+ CUDA or gfx1201 ROCm card, one answer, and for Glimmer's packs the drafter's acceptance on the load:

- NemoChonk Nano: MXFP4 (ggml-org, 53.4 GB), Q2_K (ggml-org, 44.2 GB), UD-Q2_K_XL (unsloth, 38.3 GB), UD-Q3_K_XL
  (unsloth, 49.9 GB), UD-Q8_K_XL (unsloth, 58.0 GB, two shards under UD-Q8_K_XL/ - the foldered download path is
  covered by test_the_entry_url_carries_the_folder; the load is the check).
- Muse Glimmer: INT4 Q4_K (meta-models, 15.69 + 1.88 GB), Q4_K_M (ggml-org, 19.25 + 2.96 GB), UD-Q5_K_M (unsloth,
  19.19 + 2.96 GB - the drafter from unsloth's dflash/ subfolder), UD-Q5_K_XL (unsloth, 21.78 + 2.96 GB), UD-Q6_K_XL
  (unsloth, 26.25 + 2.96 GB), Q8_0 (ggml-org, 29.61 + 2.96 GB).

## 6. The merge (the plan's rows 21-22)

The plan's base a422af5f4 is the setup job's committed code; the branch was cut from 402a5b0f2, the setup job's
local tip (the remote ref does not exist here).  During the job that tip moved to 13c4d2026 - four commits: the
setup tests' TestSetupWiring classes (949a1a788), REPORT-setup-nc-gl-offer.md (a1b5cd562), review fix 1 (769ea28e6:
NC.entry()'s source_folders - the nano/ud_q4_k_xl download URL missed its UD-Q4_K_XL subfolder, a 404) and
FIX-REPORT.md (13c4d2026).  Merged (c877124231, clean) and settled (98cf75dce2):

- The tip's NC fix merges clean; **the menu needed the same fix on the Glimmer side**: the three menu packs that
  draw their DFlash-2 drafter from unsloth's dflash/ subfolder would 404 on the download (offer_download ->
  file_url -> source_folders) - GL.entry() now records source_folders, and a GL folder-URL test closes the gap.
  (The tip's note "all of Muse Glimmer is unaffected" held for the old default pack - its files are top-level; the
  menu's unsloth-sourced drafters are the foldered ones.)
- The tip's test_the_entry_url_carries_the_folder moved from ud_q4_k_xl (the menu moved it to "others") to the
  menu's foldered ud_q8_k_xl pack; its TestSetupWiring classes adapted to the pack-parameterised flow
  (glimmer_entry(pack), write_config_glimmer(..., pack), no mmproj); test_setup_glimmer regained `import json`.
- No docs overlap: the tip's four commits touch no docs.  FIX-REPORT.md and REPORT-setup-nc-gl-offer.md are that
  job's records and stay as written; this report supersedes their offer descriptions for the menu.

## 7. Open questions for the manager

1. **UD-Q3_K_XL's tensor types.**  The name suggests Q3_K (type 11), which moe_types.hpp's `type_supported()` does
   not carry - yet the plan's 12-22 header read (ggufhdr.py against type_supported()) offered the file, so as
   published it likely carries no Q3_K tensor (as UD-Q4_K_XL carries no Q4_K tensor).  The worktree carries no
   header record for it (nor for UD-Q2_K_XL - ggufhdr.py is outside the worktree, not re-runnable here), so
   footprint() carries None for both packs' figures rather than invented numbers.  The card check (§5) settles it:
   if the file does carry Q3_K tensors, it belongs in held_types until nc-gl-quant-types merges.
2. **Glimmer's drafter pairing** (a call made in the catalog): each pack carries its own repo's Q8_0 DFlash-2
   drafter (2.96 GB), except Meta's default pack, which keeps its trained INT4-Q4_K pair (1.88 GB).  Drafts are
   verified, so pairing moves acceptance and speed, not correctness - but the numbers above are the plan's, and the
   pairing is worth a look before the card checks run.
3. **The text-only scope extension**: the plan names nemochonk_about() and "the pages"; Glimmer's pictures/video
   claims went with it (§1).  If the manager wants Glimmer's tower described as offered, it is one paragraph back.
4. **UD-IQ2_XXS's return**: held until nc-gl-quant-types' IQ4_XS part merges (the plan's row 20); its pin is on
   record in the catalog's held_types, and the first screen takes it then.
5. **The menu's fit line** is the plain budget (VRAM + RAM, menu_budget_bytes) - a hint, not the engine's verdict;
   setup_plan_check stays a spoken skip until the host answers the verdict format (GL1.1 / N1.1).

## 8. Run notes

CPU only throughout: no GPU, no engine, no nvidia-smi, no download.  Relative paths only (the toolchains' absolute
paths are the HIP check's own arguments).  serve/qfn_engine.py untouched.  No sub-agents.  Commits after each
numbered step, named files only, no trailers.  No BLOCKED.md.  The worktree's scratch/ carries the two catalog
rework scripts and the menu smoke (scratch/smoke_menu.py); they are verification aids, not part of the delivery.