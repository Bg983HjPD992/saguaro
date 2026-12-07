# arch14 · setup14 - the setup/config interface, inventoried

Inventory only, for the 1.4 architecture rework (Ken 12-06: binaries + one shared core/platform layer, nothing
machine-specific at build time). Base: saguaro/dev (ec20e9978). No code changed. Ken on the current setup:
"confusing and obtuse" - the worst spots are listed at the end with file:line.

Three surfaces ask the same questions:

1. **CLI + the setup's own screen** - `saguaro.py` (the flow, the questions, the config) and `tools/setup_tui.py`
   (a Textual screen over the same flow, `setup_screen` saguaro.py:7506).
2. **Plain text** - the same flow with `setup.py`'s `say/step/ok/warn/fail/ask/run/progress` printing and reading
   stdin (setup.py:43-122); the fallback everywhere the screen does not run.
3. **The web** - the Models page's catalog and download (serve/web/models.js:814+, driven by serve/model_pull.py,
   which runs `saguaro.py --setup --model <id> --download-model --yes --plain --no-start` as a child process and
   scrapes its stdout), and the Settings dialog, which edits a written config (serve/models.py `apply`,
   serve/web/settings.js).

Engines the setup drives (one config each, all written by saguaro.py): `saguaro-glm` (GLM-5.3-Flash, build/),
`maya-metal` (GLM on a Mac, build-metal/), `saguaro-ds4` (DeepSeek-V4.1-Flash and ERNIE-5.5-Flash),
`saguaro-mm3` (MiniMax-M3.1-Flash), `saguaro-qfn` (Qwen3.8-Flash-Next, Qwen4-35B-A3B, CYBER-FROST),
`saguaro-hy4` (Hy4-Flash), `saguaro-ik2` (Inkling 2 Mini), `saguaro-ling` (Ling-3.2-air), plus the image encoders
`vision-glm` (build-vision/) and `vision-qfn` (build-vision-qfn/).

## 1. The steps, in order

The canonical flow is GLM's `_set_up` (saguaro.py:7629); every family dispatches from it (7647-7662) and then runs
its own near-copy. Steps as the screen numbers them (tools/setup_tui.py:38-39):

| # | GLM / DeepSeek / ERNIE / MiniMax / Hy4 / Inkling / Ling | QFN / Qwen4 (NVIDIA, AMD) |
|---|---|---|
| 1 | checking this PC (`check_pc` 2327: GPUs, CPU, RAM, page file; the GPU question is asked here, 2429) | same |
| 2 | your choices (model, context, RAM budget, drafting) | same, plus the quant and "answers at once" |
| 3 | Python packages and llama.cpp's source (`tools_step` 3034) | same |
| 4 | the engine (`build_step` 3602: cmake, the compilers) | same |
| 5 | the model (download or your files, `model_step` 4662) | same |
| 6 | the pack (the engine's index of the model files, `pack_step` 4842) | the pack, or the tokenizer (QFN repacks at load, 11145) |
| 7 | images (the vision encoder, `vision_step` 5107) | the picture reader (`vision-qfn`) |
| 8 | the configuration and the start script (`write_config` 5320) | **the MTP drafter** (10901/10904) |
| 9 | tuning (the screen's tab; offered at 7713-7727) | **the configuration and the start script** (10556/11244/11738) |

The Mac and Metal paths cut steps: QFN on a Mac is 1, 2, 5, 6 ("preparing the model for the GPU"), 7 = config
(11891-11983); Qwen4 on a Mac is 2, 5, 9 (11521-11738); Inkling on a Mac has its own (13217).

The config is written at step 8 (step 9 for QFN/Qwen4) and the tuning is offered after it - so the screen's tab
labels ("8 Config", "9 Tuning", tools/setup_tui.py:38) are wrong for QFN and Qwen4: their step 8 is the MTP
drafter and their step 9 is the config (worst spot 1 below).

## 2. Every question asked, its order, default and fallback

`choose` (saguaro.py:1200) is a menu on the screen, a numbered list in plain text; `ask` (setup.py:89) is a
yes/no-or-choice on the screen, typed in plain text. `--yes` takes every default (setup.py:90-91); `--check`
answers the GPU and quant questions with their defaults too (2251, 8186, 9363, 12266, 12586 - a "check" that asks).
EOF on stdin fails the setup rather than installing on unseen defaults (setup.py:99-101).

| file:line | question | order | default | engines |
|---|---|---|---|---|
| saguaro.py:2962 | "Model?" - the nine families, each with its about text and a "recommended for this PC" / "new" / "not on this PC's GPU yet" note | before step 2's others; skipped by `--model`, `--gguf-dir`, `--draft`, `--model-dir` | the family set up before, else this PC's fit (`family_fit`), else GLM | all |
| saguaro.py:2249 | "Which GPUs?" - all together / pairs / the largest alone | step 1 (`check_pc` 2429); skipped by `--gpu` / `--gpus` | the most VRAM first | all |
| saguaro.py:2278 / 2294 / 2312 | "Which GPUs?" - Inkling's one-or-two, QFN's one-or-up-to-four, Qwen4's split | step 1 | the recommended layout | ik2 / qfn / qwen4 |
| saguaro.py:1689 | "Install AMD's ROCm SDK for Windows into .venv now?" | step 1, Windows HIP only | y | hip |
| saguaro.py:1925 | "Install oneMKL now with apt ...?" | step 1, Intel only | y (sudo asked by apt) | intel |
| saguaro.py:3028 | "Which GLM-5.3-Flash?" - the listed downloads, each "downloaded, in <dir>" or "download N GB" | step 2; skipped by `--gguf-dir` / `--model` / a whole folder recorded in the config's installer | the quant set up before, else the fit recommendation (Maya-S24 on cards of 24 GB or less) | glm |
| saguaro.py:8180 | "Which files of DeepSeek-V4.1-Flash?" - the quants with GB and KLD notes | step 2; skipped by `--ds4-quant` / `--model` | the one before, else the fit | ds4 |
| saguaro.py:8922 | "Which files of ERNIE-5.5-Flash?" | step 2; skipped by `--ds4-quant ernie-*` | the one this PC's memory holds | ds4 (ernie) |
| saguaro.py:9357 | "Which files of MiniMax-M3.1-Flash?" | step 2; skipped by `--mm3-quant` | the one before, else the recommendation | mm3 |
| saguaro.py:9895 | "Which quant?" - QFN's files, "cannot run on this PC" rows kept | step 2; skipped by `--qfn-quant` / `--model cyber-frost` | the fit recommendation | qfn |
| saguaro.py:10972 / 10977 | "Which Qwen4?" then "Which quant?" (one per card size) | step 2; skipped by `--model qwen4-35b-a3b` / `--qwen4-quant` | the best quant for the cards | qwen4 |
| saguaro.py:12262 | "Which size of Hy4-Flash?" | step 2; skipped by `--hy4-quant` | the fit | hy4 |
| saguaro.py:12580 | "Which files of Inkling 2 Mini?" - unsloth's GGUF or Strata's packs | step 2; skipped by `--ik2-quant` | the fit | ik2 |
| saguaro.py:2604 | "Context?" - the family's context menu, "recommended" marked, YaRN noted past 256K for QFN | step 2; skipped by `--context` | the config before's, else the recommendation (`recommended_context` 2611 and each family's) | all |
| saguaro.py:1240 | "RAM for Saguaro?" - how much of the RAM the model may hold (tools/ram_budget.py's rule) | step 2; asked only where RAM is small next to the model (`RB.asked`: <= 64 GB, or the tier over half the RAM); skipped by `--ram-budget-gib` | the recommendation (about 40% of the RAM), else the config before's answer | all (per-family wrappers: glm_cuda_budget 1252, glm_metal_budget 1272, qfn_ram_question 1307, ds4_ram_question 8627, mm3_ram_question 9542, ik2_ram_question 12933, ling_ram_question 13510) |
| saguaro.py:2807 | "Drafting?" - the model's MTP block, or a DFlash2 drafter (a download) | step 2; skipped by `--draft`; **not asked at all** on HIP but one APU, or on cards below sm_80 (2790-2793: silently "mtp") | the config before's, else mtp | glm (dflash2), qwen4 (dmtp) |
| saguaro.py:10880 | "Answers at once (1-8)?" | step 2, QFN only; skipped by `--parallel` | 1 on one card, 2 on a split, the config's before on a split | qfn |
| saguaro.py:11665 | "Answers at once (1-N)?" | step 2, Qwen4 on a Mac only | the config's before | qwen4 (metal) |
| saguaro.py:11912 | "Quant (1-2)?" | step 2, QFN on a Mac only | 1 | qfn (metal) |
| saguaro.py:10842 | "This will probably be very slow. Are you sure? (y/n)" - the scaled-down layout | step 2, QFN between the true minimum and the measured layout; skipped by `--yes` | n | qfn |
| saguaro.py:3055 | "Download them now?" - the Python packages and llama.cpp's source | step 3; skipped by nothing (a "n" fails the setup, 3056-3057) | y | all |
| saguaro.py:4638 | "Download about N GB now with these commands? (y/n)" - the model, with the exact curl commands printed first | step 5; skipped by `--download-model`; **default n even with `--yes`** (4639) | n | all |
| saguaro.py:5139 | "Download them now? (y/n)" - the vision encoder's files | step 7; skipped by `--download-model` / `--vision-dir`; default n with `--yes` (5139) | y (n with `--yes`) | glm, qfn, qwen4 |
| saguaro.py:4332 / 4335 | "Copy them? (y/n)" / "Move N file(s) into <models>? (y/n)" | `--import-model` only | n / y | all |
| saguaro.py:6349 | "m = measure, y = draft with it, n = no drafting (m/y/n)" - the drafter's speed calibration | after the config; skipped by `--drafting` / `--no-speed-calibration`; `--yes` measures | m | glm (dflash2), ds4/mm3 (dspark), qfn |
| saguaro.py:7719 | "Tune Saguaro for this PC now? ... (about 10-15 minutes)" | after the config, offered only where nothing was tuned yet and not `--yes` / `--no-start` | y | glm, ds4, mm3 (cuda) |
| saguaro.py:14388 | "Which one?" - the config to start, when several exist and none is named | at a start, not in the setup | 1 | all |

Flags that answer a question instead of asking it: `--model`, `--ds4-quant`, `--mm3-quant`, `--ik2-quant`,
`--qwen4-quant`, `--hy4-quant` (the model and its files), `--gguf-dir` / `--model-dir` / `--vision-dir` (your own
files), `--gpu` / `--gpus` (the cards), `--context`, `--ram-budget-gib`, `--draft` / `--drafting` /
`--no-speed-calibration`, `--parallel`, `--download-model`, `--no-vision`, `--llama-dir`, `--nvcc` /
`--cuda-arch` / `--host-compiler` / `--isa-floor` (the build), `--yes` (every default), `--check` (the defaults,
report only), `--plain` (no screen). The full argparse block is saguaro.py:14079-14300; the validation of the
model names happens in `model_option` (13805), which rewrites `a.model` in place.

## 3. The screen and its plain-text fallback

| file:line | what |
|---|---|
| saguaro.py:7506-7534 | `setup_screen`: the screen runs only in a terminal, not with `--plain`, not with `--yes`, not with `TERM=dumb`; Textual comes from third_party/wheels and is pip-installed into .venv here, silently (7525-7532); a failure falls back to plain text with a warning (7529-7531) |
| tools/setup_tui.py:551-589 | `run`: the setup in a thread, the screen over it; a `fail` is read on the screen then printed once, a stop is a KeyboardInterrupt; the whole output goes to maya-setup.log (saguaro.py:14520, setup_bridge.py:124) |
| tools/setup_tui.py:38-39 | the step tabs, hardcoded 1-11 (see worst spot 1) |
| tools/setup_tui.py:106-107 | the install folder top right, home shortened to `~`, else "…/<name>" - the only place the path is shown |
| tools/setup_tui.py:125-126 | the version in the border title |
| setup.py:89-106 | `ask`: the screen's answer, else typed; empty takes the default; EOF fails (99-101) |
| saguaro.py:1200-1214 | `choose`: the screen's menu, else a numbered list; the `--gpus` escape-hatch hint is printed in plain text only (2252-2254) |
| setup.py:43-86 | `say/step/ok/warn/fail/progress`: the screen takes them, else they print; `fail` ends with the STOPPED line (setup.py:64, 71-80) |

## 4. The web setup

| file:line | what |
|---|---|
| serve/model_pull.py:237-246 | `setup_command`: the download the page runs - `saguaro.py --setup --model <id> --download-model --yes --plain --no-start`, plus `--models-dir` and `--backend` from the config's installer |
| serve/model_pull.py:22-23, 261-298 | the page's progress is the setup's stdout scraped by a regex (`PROGRESS`); the error shown is the setup's last output line |
| serve/web/models.js:814-900 | the catalog, the download bar, "The setup's own download: it resumes where it stopped, checks every file's sha256, then builds the pack and writes the model's config" |
| serve/web/models.js:937 | the config's facts: Config path, Start script, Model folder - the install's paths as the page shows them |
| serve/web/settings.js:509-569, 571-596 | About: the version, the engine, the GPU/CPU/RAM, the model folder; the engine-stale warning; the update card; the report |
| serve/models.py:1186 | `listing`: the configs the setup wrote, the running one marked |
| serve/server.py:9597 | /health's version (SAGUARO_VERSION, server.py:206) |

There is no web setup for the questions: the page can only download a model the catalog knows, headlessly, with
every question answered by `--yes` and its defaults. The Settings dialog edits a config that was already written
(serve/models.py `apply`), and the Models page's "Reset to the setup's values" (models.js:681-682) compares
against the config's `setup` key.

## 5. Where the install path, the version and the state are shown or hidden

**Shown**

| what | where |
|---|---|
| the version (the git commit and date of a clone, else vVERSION) | the banner saguaro.py:14339-14341; the screen's title tools/setup_tui.py:125-126; `--report` saguaro.py:6961; the dashboard's About serve/web/settings.js:539; /health serve/server.py:9597; the update card settings.js:473-476; `--bench`'s header (saguaro_version.py:17-39) |
| the install folder | only the screen's top right, shortened (tools/setup_tui.py:106-107); the config's and the start script's paths at the end of a setup (saguaro.py:5486-5487); the model folder and the download target (4598, 8808, 9734, 10889, 11461, 12449); the data-folder note when more than one exists (2703-2714); `--report` (6939+, home as `~`); the Models page's Config fact (serve/web/models.js:937); About's Model folder (settings.js:568) |
| the state | the config's `installer` block (models_dir, quant, gguf, gguf_dir, model_dir, draft, ram_budget_gib, written, tuned_on, speed_calibration, prefill_calibration, mtp_calibration - saguaro.py:5453-5458, 5474, 5945, 6098, 6156, 6369); the build stamps build/MAYA-BUILD.json (129) and build-vision/MAYA-BUILD.json (132); the per-install state folder var/models/<name> (10332-10360); the config-name migration's note (14366-14368); "kept from the config before" (5430); the tuned-once note (5475-5478) |

**Hidden**

| what | where |
|---|---|
| the install folder's full path | the plain-text banner never says it (14339-14341 is version only); the web never shows the install root, only config names and model folders |
| the calibration store | ~/.config/saguaro/calibration.json (saguaro.py:5680) - its location is in the module docstring (67) and nowhere in any UI; it is shared by every install on the PC and keyed by the hardware, not the install (5683-5696) |
| the switch / delete notes | .saguaro-switch.json, .saguaro-delete.json (saguaro.py:124, serve/models.py:48-50) - hidden files at the install root |
| the setup's log | maya-setup.log at the install root (14520); its path is printed once, when the screen closes (tools/setup_tui.py:575) |
| .venv, third_party/llama.cpp, the build folders | only in the commands the setup prints as it runs (setup.py:109-111) |

## 6. Absolute paths written into configs and state (what blocks moving an install)

Every config names the install's files by absolute path; moving the folder breaks the start, and the only repair
the messages offer is "run --setup again" (saguaro.py:6472, 14419). There is no relocate command and no relative
fallback anywhere.

| file:line | what is written | engines |
|---|---|---|
| saguaro.py:5331-5334, 8725, 9079, 9641, 10685, 11348, 11775, 12018, 12383, 12984, 13581 | the config's `exe` (the engine's full path), `cwd` (the install root), `tokenizer` (the pack's tokenizer folder) | all |
| saguaro.py:5415 | the config's `log` (beside the config) | all |
| saguaro.py:5331, 5342-5343, 5348, 5421, 5436, 6366, 13558 | `args`: --glm-pack / --pack / --gguf / --model / --dflash / --expert-profile / --expert-profile-save / --mtp / --cal-file - the pack, the drafter, the learned profile, the calibration file | all |
| saguaro.py:5386-5391 | `env` SAGUARO_HIPBLASLT_TUNING: the tuning tables' paths under tools/hip | hip (glm) |
| saguaro.py:5482 | `env` SAGUARO_GLM_SLOT_DIR (kept conversations, under the model folder's var/) | glm |
| saguaro.py:5155 | the config's `vision`: exe (vision-glm / vision-qfn), mmproj, model - all absolute | glm, qfn, qwen4 |
| saguaro.py:5453-5455, 10784, 12982, 13600 | `installer`: models_dir, gguf, gguf_dir, model_dir, files_dir, ik2_file, cal_file | all |
| saguaro.py:5242-5251 | run-<config>.sh / .bat: `sys.executable` (the .venv's Python) and the install root, both absolute | all |
| saguaro.py:939, 129, 132, 803, 10337, 14520 | data/expert-profile-glm.bin, the build stamps, var/models/<name>, maya-setup.log - all under the install root | all |
| saguaro.py:5680 | ~/.config/saguaro/calibration.json - home-based, so it survives a move, but it is shared by every install and keyed by hardware (5683): a second install silently reuses the first's tuning | glm, ds4, mm3 (cuda) |
| saguaro.py:4372 | the Hugging Face token from ~/.cache/huggingface or HF_TOKEN - home-based, fine | all |

The 1.4 shape this points at: one install manifest with paths relative to the install root, configs naming
engines and models by identity (target + quant + folder name), the launcher resolving at start, and a start that
rebases what it can instead of failing with "run --setup again".

## 7. The worst spots (Ken: "confusing and obtuse")

1. **The screen's tabs lie for QFN and Qwen4.** tools/setup_tui.py:38-39 hardcodes {8: "Config", 9: "Tuning"},
   but QFN/Qwen4's step 8 is the MTP drafter (saguaro.py:10901, 10904) and their step 9 is the config
   (10556, 11244, 11738); QFN on a Mac puts the config at step 7 (11983), under the "Images" tab. The tabs are
   a second copy of the step list that the flow announces - and they drifted.
2. **Nine near-duplicate setup flows.** `_set_up` dispatches on the family (saguaro.py:7647-7662) and each family
   has its own `set_up_*` (8781, 9121, 9700, 10772, 11404, 12415, 13043, 13625, plus the Mac ones 11521, 11891,
   13217) with its own quant question, RAM question, context menu and step numbers; the previous context is
   re-parsed by scanning the config's args for "--max-context" in a dozen places (7665, 8787, 9128, 9706, 10781,
   11437, 11533, 11897, 12421, 13051, 13231, 13642). A tenth family is a tenth copy.
3. **The defaults come from a config chosen by touch time.** `have[0]` is the most recently touched config
   (14371, 14443); a family switch re-reads `prev` from a different config (7644-7646); and
   `inherit_server_settings` (7541-7568) takes the port, api_key and server keys of the most recently used
   *other* model's config into a new one - announced in one line at the end of the setup, but a new model
   inherits an old model's port without being asked.
4. **`--model-dir` means a different thing per family.** GLM: an EXL3 folder (2977); DeepSeek/ERNIE: the files'
   folder (14116); MiniMax: an EXL3 folder (9368); Inkling: a GGUF (14118); Ling: a folder with a GGUF; Qwen4:
   via --gguf-dir (11421). The help text is a paragraph (14116-14123) because one flag cannot say it.
5. **`--yes` means something different at every question.** The model download defaults to "n" even with `--yes`
   (4638-4639, and --download-model is required); the vision download defaults to "n" with `--yes` (5139); the
   GPU/context/RAM questions take their recommendation; the drafting question measures (6341); the slow-layout
   confirmation is skipped (10842). One flag, five behaviours.
6. **Questions that are not asked.** Drafting is forced to "mtp" on HIP but one APU and on cards below sm_80
   without a word at the question (2790-2793); `--isa-floor` is "accepted and ignored" on every target but QFN's
   (14229-14234); `--parallel` for Inkling is refused with a four-line explanation pointing at the Models page
   (2875-2878); `--session-saves`, `--mmap-experts` and `--vram-reserve-mib` are per-engine knobs on a global
   command line (14196-14208, 14390-14409).
7. **`--check` asks.** The GPU and quant questions take their defaults under `--check` (2251, 8186, 9363, 12266,
   12586), so a "check only" run prints menus' answers as if it had asked; the `--check` block then re-derives
   the family and quant a second time (14448-14516).
8. **A start can rebuild the install.** `server_command` (6396) runs the renames and migrations (6401-6416), and
   can launch a whole unattended re-setup as a subprocess - `--setup --yes --plain --no-start --config` - at a
   start (6421-6427, 6438-6444); `migrate_config_names` renames config files on every non-`--check` run
   (14363-14370); `rename_programs` renames the build artifacts on every start (6401, 1363).
9. **The web's "setup" is a scraped child process.** serve/model_pull.py:237-246 runs the plain setup headlessly
   and the page's bar and error are its stdout matched by a regex (22-23, 265-298); a setup that changes its
   wording changes the page. The page cannot ask a question, so every choice is a default.
10. **Two flags for one thing, one flag for several.** `--no-speed-calibration` is `--drafting on` spelled twice
    (14284-14285); `--draft dmtp` is Qwen4-only but sits in the global choices (14152-14156); `--ds4-quant
    ernie-*` routes the DeepSeek family to ERNIE's steps (8789-8790, 13844+); `model_option` rewrites `a.model`
    in place while parsing (13805-13848), so the flag's meaning depends on what it resolved to.
11. **A backend that only fails.** `--backend intel` is offered (14080-14084) and `first_run_backend` can return
    it (1663), but the setup stops before anything with INTEL_NO_ENGINE (7633-7637).
12. **The install cannot move.** Every config and run script names absolute paths (section 6); the repair is
    "run --setup again" per config (6472); the calibration store is shared across installs by hardware key
    (5680-5696), so two installs on one PC tune each other.
13. **The screen installs software mid-setup.** `setup_screen` pip-installs Textual from third_party/wheels into
    .venv between questions, silently (7525-7532); a failed install falls back to plain text with one warning
    line (7529-7531).
14. **The banner is a run-on.** 14339-14341 joins the family list with commas and an "or" before the last, and
    names the version as a git commit, not a release (saguaro_version.py:28-39) - "Saguaro <hash> (<date>) -
    GLM-5.3-Flash, DeepSeek-V4.1-Flash, ... or ERNIE-5.5-Flash on your own GPU(s)."
15. **The escape hatch is plain-text only.** The `--gpus` hint under "Which GPUs?" is printed in the numbered
    list but not on the screen (2252-2254); the screen's users never see it.

## 8. Suggested 1.4 handling

- **One install manifest, relative paths.** The install root, the engines (by target), the models folder and the
  configs' identities live in one manifest; configs name `engine: saguaro-glm`, `model: maya-s`, never
  `/data/.../build/saguaro-glm`. The launcher resolves at start and rebases what it can; `--relocate` (or a
  start that detects a moved root) replaces "run --setup again". Fixes section 6 and worst spots 8, 12.
- **One data-driven setup flow.** The nine `set_up_*` functions become catalog data: each family entry lists its
  questions (id, text, options, default, gate, what the answer writes) and its steps. The screen's tabs are
  derived from the flow's own announcements, not a hardcoded dict - fixing worst spot 1 - and a tenth family is
  a catalog entry. Fixes worst spots 2, 4, 5, 6, 7.
- **One question engine, one default policy.** Every question has one declared default and one `--yes`
  behaviour; downloads stay opt-in but say so once, at the top, instead of per question. The flags map to
  question answers by name (`--answer ram-budget=16`), and the per-family quant flags fold into
  `--model <family>/<quant>`. Fixes worst spots 5, 6, 10.
- **One state place.** The calibration store moves under the install (var/), keyed by the install and the
  hardware; `installer.tuned_on`, the store and the config's args collapse into one record. The config's
  `installer` block becomes the manifest's business, not a grab bag. Fixes worst spot 12.
- **The web speaks the flow's language.** The headless setup emits structured progress events (JSON lines:
  step, question, answer, failure) that the page renders; the page can then carry a question to the user
  instead of answering everything with `--yes`. Fixes worst spot 9.
- **One about payload.** Version, commit, install root, configs, calibrations and stamps in one endpoint the
  banner, the screen's title, the dashboard's About and `--report` all read - so what is shown never depends on
  which surface asks. Fixes section 5's hidden/shown split.
- **Nothing machine-specific at build time** (Ken's 1.4 rule): the setup's build questions (`--nvcc`,
  `--cuda-arch`, `--isa-floor`, `--host-compiler`, 14224-14236) move to the build layer's own interface; the
  setup only picks the target and the cards, and the binaries arrive prebuilt where they can.