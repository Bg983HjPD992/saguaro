# REPORT - setup14-ux-inventory

The plan (PLAN-setup14-ux-inventory.md): inventory only, for the 1.4 architecture rework - the setup/config
interface (saguaro.py setup TUI + CLI flags + web setup pages): every question asked, its order, defaults,
plain-text fallback, where install path/version/state are shown or hidden, absolute paths written into configs/state
(blocks moving an install); the worst spots with file:line. Write docs/design/arch14/<name>.md and commit it. No code
changes, no builds, no GPU runs.

## What changed

One new file, one commit:

- `docs/design/arch14/SETUP.md` (2ab1a2606) - the inventory. Contents:
  - the three setup surfaces (CLI + the Textual screen tools/setup_tui.py over saguaro.py's flow; the plain-text
    fallback in setup.py; the web: serve/model_pull.py's headless child process + serve/web/models.js's catalog and
    download, the Settings dialog editing written configs);
  - the steps in order, per family (the canonical GLM `_set_up` saguaro.py:7629 and the nine `set_up_*` near-copies,
    including the Mac/Metal step cuts);
  - every question asked (file:line, order, default, plain-text fallback, engines) - the family/quant/GPU/context/RAM/
    drafting/downloads/answers-at-once/calibration questions, and the flags that answer them instead;
  - the screen and its fallback conditions (setup_screen saguaro.py:7506; ask/choose setup.py:89, saguaro.py:1200);
  - where the install path, version and state are shown or hidden (banner, screen title, --report, the dashboard's
    About, /health; hidden: the full install root in plain text and on the web, the calibration store's location,
    the switch/delete notes, maya-setup.log);
  - the absolute paths written into configs and state that block moving an install (exe/cwd/tokenizer/log, the pack
    and drafter args, the env paths, the vision entry, the installer block, the run scripts, var/, the build stamps,
    ~/.config/saguaro/calibration.json shared across installs);
  - the fifteen worst spots with file:line (Ken: "confusing and obtuse") - the screen's tabs lying for QFN/Qwen4
    (tools/setup_tui.py:38 vs saguaro.py:10556/10901/11244), the nine duplicate flows, the touch-time `prev`
    defaults and inherit_server_settings, --model-dir's per-family meanings, --yes's five behaviours, questions
    never asked, --check asking, a start rebuilding the install, the scraped web setup, duplicate flags, the
    intel-only-fails backend, the unmovable install, the mid-setup pip install, the run-on banner, the
    plain-text-only escape hatch;
  - suggested 1.4 handling: one install manifest with relative paths, one data-driven setup flow with derived tabs,
    one question engine and default policy, one state place, structured web progress events, one about payload,
    build questions out of the setup (Ken's "nothing machine-specific at build time").

No other file touched. No code changes.

## Files

- docs/design/arch14/SETUP.md (new, 248 lines) - committed.
- PLAN-setup14-ux-inventory.md - read, not modified (it is tracked but excluded by the shared info/exclude).
- REPORT-setup14-ux-inventory.md (this file) - force-added past the shared info/exclude that names it (the house
  way, per the sibling arch14 and win2-ling commits); no attribution lines.
- scratch/ - not used (nothing was built or run).

## Tests run and their results

None. The plan is inventory-only ("No code changes, no builds, no GPU runs") and names no test modules, so none
were run; there is nothing to verify by running - the deliverable is a document whose file:line references were
checked against the tree at ec20e9978 (each cited line read or grepped; the prev_ctx list, the "model folder"
lines and the step numbers were re-verified exactly after the first draft).

GPU tests left to the manager: none. Nothing in this task builds or runs an engine, so there is no GPU test to
defer. (The CPU-only setup suites - tools/test_setup_*.py, tools/test_setup_tui.py - exist and would be the place
to pin any 1.4 setup change, but the plan asked for no code changes.)

## Open questions

1. The screen's tab labels (tools/setup_tui.py:38-39) are wrong for QFN/Qwen4 today (worst spot 1). Left as found
   (inventory only) - but it is a one-line-class fix if Ken wants it before 1.4: derive the tabs from the flow's
   own step announcements.
2. `inherit_server_settings` (saguaro.py:7541) takes a new model's port/api_key from the most recently used other
   config, announced in one line at the end. Whether that is intended behaviour or a bug is Ken's call; the
   inventory flags it (worst spot 3).
3. The calibration store (~/.config/saguaro/calibration.json, saguaro.py:5680) is shared by every install on a PC
   and keyed by hardware, not install - two installs on one PC silently reuse each other's tuning. The suggested
   1.4 handling moves it under the install; whether existing stores should migrate is open.
4. The inventory cites the family set-up flows as nine near-copies; a 1.4 data-driven flow would need the per-family
   question gates (drafting's silent MTP on HIP/pre-sm80, QFN's slow-layout confirmation, the Mac cuts) captured as
   data. Whether any of those gates is load-bearing beyond its family (e.g. dflash_test_allowed's SAGUARO_GLM_DFLASH_TEST)
   needs a per-gate review during the rework.
5. docs/SETUP.md (the user-facing setup doc) was not inventoried - the plan scoped the code's interface. If 1.4
   changes the questions, that doc and docs/SETTINGS.md follow.