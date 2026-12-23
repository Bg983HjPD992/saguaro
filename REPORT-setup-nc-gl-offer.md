# REPORT-setup-nc-gl-offer - the stock setup offers NemoChonk and Muse Glimmer 1.5 30B (D-062, 1.4.0-rc2)

Plan: PLAN-setup-nc-gl-offer.md. Base: saguaro/q1-int-14u (712723e10 = v1.4.0-beta.16). Branch: saguaro/q1-setup-nc-gl-offer.
Commits: 980086e45 (part 1, the families), 7b2cdf27a (part 2, the names/ids/configs), a422af5f4 (part 3, the saguaro.py
wiring), 402a5b0f2 (part 4, the docs), 949a1a788 (part 5, the setup tests), this report's commit.

## 1. What changed

**Part 1 - the two families.** `families/nemochonk.py` + `families/glimmer.py` descriptors (name, engine
`saguaro-model` - the model host serves both - planner True, min cc 61, the contexts 32768..1048576 with the default
262144, PARALLEL supported with no fixed count, cuda+hip backends; the Mac's Metal kernels are planned inside
metal-unify, not in this tree), registered in `families.ORDER` after ernie. `saguaro.py`: FAMILIES, NEMOCHONK /
NEMOCHONK_SHOWN / GLIMMER / GLIMMER_SHOWN, `nemochonk_about()` / `glimmer_about()`, and the model question's two new
rows (NemoChonk one row, the geometry asked at setup; Glimmer its own row). Both stay **extra models**: `family_fit`
never recommends them, no PC's default moves. The Models page lists them like the others (the same menu).

**Part 2 - the names, the ids and the configs.** `tools/maya_quants.py`: MODEL/SHOWN rows for both,
GLIMMER_IDS / NEMOCHONK_IDS / NEMOCHONK_GEOMETRY_IDS and `resolve()`'s branches (`--model nemochonk` asks the
geometry, `-nano` / `-flash` pick it; `--model glimmer` / `muse-glimmer-1.5-30b` resolve to the one model), OTHERS'
pack labels and `config_label`'s geometry branch ("NemoChonk Nano · UD-Q4_K_XL"). `tools/nemochonk/models.json`: the
catalog's engine section is the model host (`saguaro-model` links the family's Model, `models/nemochonk` - there is
no `saguaro-nemochonk` target). `tools/nemochonk/setup.py`: DRAFT = 3 and `host_config(...)` (the pack, the MTP head
as `mtp_pack` with the draft width, the tokenizer from the GGUF, the cards, the context, parallel 2; the top-level
family the host's registered name "nemochonk", the installer record the server's "mistral5" with the geometry
beside it). `tools/glimmer/setup.py`: `entry_default()` - the Q5 default pack + the license files, gated.

**Part 3 - the saguaro.py wiring**, exactly the way ik2/hy4/ling are wired. MODEL_HOST_TARGET/EXE + the context
constants; `exe_for_target` / `select_build_backend` / `version_engine_targets` / `check_pc`'s min_cc floor carry the
model host; `setup_family` reads a NemoChonk config as "nemochonk" (its server family stays "mistral5");
`import_catalog` matches both families' published files by size+sha256 (`--import-model`); `_set_up` dispatches to
the two new flows and `model_option` takes nemochonk[-nano|-flash] / glimmer. The flows (`set_up_nemochonk` /
`set_up_glimmer`) are the house's steps 1-8 with the families' own middle: the catalog's **gated offer**
(`nemochonk_entry` / `glimmer_entry` - a refusal names what to fill), the geometry and pack asked (both geometries,
the user picks - Q10 revised), the licence notice's lines at the download and the licence files next to the model
(LICENSE.mistral5 from the repo; Glimmer's LICENSE + USAGE_POLICY.md down by name from the pinned revision - Q16),
the config the host serves (`NC/GL.host_config()` with the setup's envelope), and the host's `--plan` over the
written config (`setup_plan_check` - a spoken skip until the host answers the verdict format, GL1.1/N1.1; §5).
`config_context_parallel` reads a model-host config's top-level `max_context` back; `test_cfg7_completeness` pins it
(the sampling write moved to a dict literal, the house's form).

**Part 4 - the docs.** README's hero line moves from "On the way in a 1.4.x release" to "In the setup now" (pick them
in the model list, `./saguaro.sh --setup`; their speed tuning continues through a 1.4.x release) and the "Tested on"
table gains the two rows (cells empty - the card install test is the manager's, §4). `docs/MODELS.md` gains the two
at-a-glance rows and a "## NemoChonk" / "## Muse Glimmer 1.5 30B" section each (how to install, the licence notice
and the files installed next to the model, "Its context menu: 32768 to 1048576 tokens", the platform gates, speed
tuning continues), and the disk-room line. `docs/models/nemochonk.md` and `glimmer.md` drop "until it ships ... no
interim way" for how to install (glimmer.md's engine corrected from the placeholder "saguaro-glimmer" to the model
host, `saguaro-model` - the engine that serves it). CHANGELOG 1.4.0's NemoChonk bullet now says the setup offers both
geometries (`--model nemochonk` / `-nano` / `-flash`) and gains a Muse Glimmer bullet (`--model glimmer`, the INT4
Q4_K default pack + DFlash-2 drafter, an extra model), both ending "Speed tuning continues through a 1.4.x
release". `tools/test_models_doc.py`'s MODEL_NAMES / HEADINGS / CONTEXTS / OFFERED / DOC_NAMES carry the two
families.

**Part 5 - the setup tests.** `tools/test_setup_nemochonk.py` + `tools/test_setup_glimmer.py` each gain a
`TestSetupWiring` class on the ik2 pattern: the model question's row (the family in FAMILIES / FAMILY_SHOWN, the ids
map's names, `model_option`'s ids setting `a.model` and the geometry), the gated offer through the entry (the pack's
files and download size; a synthetic catalog with the pack's pins nulled refuses, `fail()`'s message naming what to
fill), the config the writers write (`saguaro-nemochonk-<geometry>.json` / `saguaro-muse-glimmer-1.5-30b.json`:
engine model-host, exe saguaro-model, family, model_name, the installer record's family/geometry/quant/cards,
tokenizer, max_context, parallel, draft 3 / 15, mtp_pack, devices and gpu, the family's sampling and reasoning
effort), and `setup_family` reading a written config. The per-host offers (mangonel/mortar/paul/mac) were already
covered by the two files' `TestPerHostOffer`.

## 2. Tests run (CPU only) and results

Per the manager's 12-22 21:40 note the whole tools suite was **not** run here ("the machine is busy, it times out;
I run it on the merge"); the tests of every changed file were, one at a time, on the setup's own venv python:

- tools.test_family_descriptors 20 OK; tools.test_maya_quants 26 OK
- tools.test_setup_nemochonk 29 OK; tools.test_setup_glimmer 30 OK (each with the new TestSetupWiring)
- tools.test_cfg7_completeness 15 OK (the new `max_context` pin)
- tools.test_setup_ik2 76 OK; tools.test_setup_hy4 + test_setup_ling 77 OK; tools.test_setup_qfn 225 OK;
  tools.test_setup_qwen4 123 OK; tools.test_setup_plan + test_setup_download + test_setup_quant_choices +
  test_setup_model_folder 91 OK
- tools.test_models_doc 6 OK; tools.test_readme_models 1 OK; tools.test_docs_new_engines + test_docs_testing +
  test_attribution + test_changed 30 OK
- Final re-run of all of the above together after part 5: 752 tests, all OK (1 skip)
- The HIP syntax check, rc 0, never deferred: 646/646 compiles clean for gfx1201 (app 2/2, engines/qfn 264/264,
  ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2)
- The two `set_up` flows and the config writers smoke-tested end to end on fakes (scratch/smoke_part3*.py: check_pc,
  tools_step, build_step, file_incomplete, sha256_checked, setup_plan_check patched; the model host exe stubbed):
  no GPU, no engine, no download

The one full tools run earlier in the branch (before the part 3/4 fixes) was 4389 tests / 4298 ok / 86 skipped /
5 failed; every one of the 5 is accounted for: cfg7's completeness failure fixed in part 3 (the `max_context` pin),
`test_models_doc` + `test_readme_models` fixed in part 4, and `test_rename_upstream`'s two failures are **pre-existing
on this base** (verified: the base's saguaro.py carries the same flagged `maya-<model>.json` / `STRATA_KQ_LIB_NAME`
lines; none of the 56 flagged files is one this branch touches). Expected on the merge: ~4401 tests with only the
two pre-existing rename failures.

## 3. The card install test to run (the manager's)

The plan's "the install test on a card is the manager's"; the README's two new "Tested on" rows carry empty cells
for it. On a CUDA card with compute capability 6.1+ (P40/P4 class) or a ROCm gfx1201 card, with network:

1. `./saguaro.sh --setup` - the model list shows "NemoChonk" and "Muse Glimmer 1.5 30B"; their about lines name the
   engine (saguaro-model, the model host) and the licence terms.
2. NemoChonk: pick the geometry (Nano 95B-A7B / Flash 422B-A24B) and the pack; the gated offer downloads the pinned
   files (nano: mxfp4 58.7 GB, q2_k 49.6, ud_q4_k_xl 58.7, ud_iq2_xxs 32.1; flash: mxfp4 244.6, q2_k 203.4);
   LICENSE.mistral5 lands next to the model; `saguaro-nemochonk-<geometry>.json` is written (draft 3, the MTP head
   as mtp_pack); the host serves and chats.
3. Muse Glimmer: the default INT4 Q4_K pack + DFlash-2 drafter (19.23 GB) downloads; LICENSE + USAGE_POLICY.md land
   next to the model (the notice's lines print at the download; acceptance is the user's);
   `saguaro-muse-glimmer-1.5-30b.json` is written (draft 15); the host serves and chats.
4. `--import-model` on a tree that already holds the files matches them by size+sha256 and links them in.
5. Note: the host's `--plan` check (`setup_plan_check`) is a spoken skip on this branch - the model host's `--plan`
   prints the memory plan JSON, not the p3-plan-at-load `{"valid":...}` verdict the check reads (GL1.1/N1.1 will
   change that); re-run once the verdict format lands to see the real plan verdict.

Fill the two "Tested on" rows (and docs/MODELS.md's) with the card, the geometry/pack and the result.

## 4. Open questions

1. **CC_FLOOR_ORDER**: neither family was added - they are extra models, `family_fit` never recommends them, and the
   order is the recommendation order. If a floor should be listed for manual picks, that is a one-line change + a pin.
2. **The --plan verdict format** (GL1.1/N1.1): `setup_plan_check` reads the p3 verdict; until the host answers in
   that format the check skips with a spoken line (§3.5).
3. **tools.test_rename_upstream's two pre-existing failures** on this base (unrelated files; left alone).
4. **The full tools suite on the merge** (the manager's run), expected ~4401 tests with only the two pre-existing
   rename failures.