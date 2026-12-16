# REPORT-ds4-1214-xs2-default.md - peasantsmith's xs2 is the 1214 drafter in the stock setup; the draft keys with no drafter are a note, not a failed load

The plan: `PLAN-ds4-1214-xs2-default.md`. Branch `saguaro/q1-ds4-1214-xs2-default`, three commits, one per step
(`f78e85d35b`, `04c8d2d095`, `3fe8d7ed0c`) plus this report. No GPU, no engine run, no network - the CPU tests and the
host-only fixture compile stand in; the card list owed to the manager is §6.

The card result behind the plan (12-15, 4x T4, `ref/cap32.out` vs `ref/none.out`): the xs2 drafter at
`SAGUARO_DS4_DRAFT_VRAM=32` + `SAGUARO_DS4_DRAFT_COST=1` gives **22.0 / 12.6 / 6.9 tok/s per chat at 1 / 2 / 4 chats**
against **13.8 / 10.0 / 7.3 without a drafter**; the Q8_0 dflash conversion lost 2-10 % against the xs2.

## 1. What changed, per step

### Step 1 - the setup drafts with the xs2 by default, the >= 4x 16 GB class at the measured keys (`f78e85d35b`)

- `tools/ds4/download_gguf.json` - the 1214 section gains **`drafter_xs2`**: `dspark/dspark-xs2.{bin,json}` from
  `peasantsmith/DeepSeek-V4.1-Flash-1214-Maya-GGUF` (MIT, like the model - credited in the manifest's note and in
  `docs/SETTINGS.md`). The `.bin` is pinned by size + sha256 (`eaed5796...`, `ref/xs2-expected.txt`,
  `ref/README-peasantsmith-xs2.md`); the `.json`'s sha256 is **not published** (`xs2-expected.txt`'s `-`) - its size
  99146 pins it, and `offer_download`'s sha check rides on a published one. The revision is `REVISION-PENDING` like the
  section's. The dflash GGUF's note now says the conversion is the opt-in fallback the cards measured 2-10 % below xs2.
- `saguaro.py`:
  - `ds4_1214_xs2_drafter_model()` - the offer's form (folder `dspark`, the pair's names, the `.json`'s empty sha that
    `offer_download`'s `want and` skips).
  - `ds4_1214_drafter_step()` - takes the xs2 by default: the pair is downloaded into the model folder's own `dspark/`
    and **placed** as `dspark.bin` + `dspark.json` (the names the pack reads; `set_up_ds4`'s `dj` unchanged);
    `SAGUARO_DS4_DRAFTER=dflash` routes to the old path, now `ds4_1214_dflash_drafter_step()`; an unknown name stops
    the setup (as `ds4_alt_drafter`'s); the pair already there (an earlier setup's dflash conversion) is kept by the
    fast path - nothing is re-downloaded or re-converted.
  - `write_config_ds4()` - `DS4_1214_DRAFT_VRAM = "32"` / `DS4_1214_DRAFT_COST = "1"` and `ds4_1214_draft_class(pc)`
    (four or more cards of `qfn_fit.t4_sized`'s 16 GB band - a Tesla T4 says 15.0 - and NVIDIA, the measurement's:
    mangonel's 4x T4). The 1214 config on that class writes **`--dspark on`** (not none) with the two keys in their own
    env layer between the tuning classes' and the config before's (a setting the config before or `--env` carries wins,
    as over every class key) and an `installer.speed_calibration` record (kept `dspark`, the class's measurement) so a
    start does not measure by itself; `--drafting off` keeps the user's no (no on, no keys, no record). **Every other
    layout keeps the existing sizing** - `--dspark none` until the speed calibration or the drafting question - and
    `docs/SETTINGS.md` says what they get.
  - `set_up_ds4()` - the post-write drafting question and the calibration are skipped when the class settled the config
    (`--dspark on` + the record, no `--drafting` given). `own`'s `ds4_alt_drafter()` lookup is 1017's maya/drafters'
    (`SAGUARO_DS4_DRAFTER=dflash` is a 1214 value, not one of its, not read for 1214 there).
- `docs/SETTINGS.md` - the 4.3 GB drafter section gains the 1214 paragraph: the xs2 by default from peasantsmith's 1214
  Maya GGUF repo (MIT credited), the dflash conversion the opt-in fallback, the class's `--dspark on` + keys with
  mangonel's figures, the other layouts' existing sizing.

### Step 2 - the draft keys with no drafter are a one-line note, not a failed load (`04c8d2d095`)

- `src/ds4/ds4_model.cu` - `draft_devs` (8750) and `draft_caps` (8809) failed the load when
  `SAGUARO_DS4_DRAFT_DEV` / `SAGUARO_DS4_DRAFT_VRAM` were set with no DSpark blocks (`--dspark none`, or a pack
  without a drafter): "no DSpark blocks loaded (--dspark none)", the load's exit 1 at `ds4_main.cpp` - over keys that
  do nothing there. Both now take the no-blocks branch **before any parsing**: one line
  (`saguaro ds4: DS4_DRAFT_DEV=<v> ignored: no drafter (no DSpark blocks loaded)`, the same for `DRAFT_VRAM`) and
  `return true`, `draft_dev` / `draft_vram` left empty (`vram_cap`'s `l.mtp` gate and the placement's
  `!draft_vram.empty()` checks read empty as unset, as before). The real errors are kept: a malformed list, a count
  neither 1 nor the blocks', a cap past a block's experts, a mixed-precision block under a cap still fail the load.
  `SAGUARO_DS4_DRAFT_GPU` still fails without blocks - it moves the blocks, and the plan names `DRAFT_VRAM` and
  `DRAFT_DEV` (§8).
- `tools/card_tests/dspark1214_arms.py` + its test - restored from the `saguaro/q1-ds4-dspark-1214-cal` branch's
  history (the reviewed tip: the stderr serve-line parsing, the none baseline, grade over `--drafting-list`'s modes;
  that branch is not merged into this tree and the plan names the tool), with the plan's change: **`--draft-env`'s keys
  go to the drafter's arm alone** (`arm_env`: the baseline `--dspark none` / `off` arms keep the config's env as it is -
  the keys size the drafter, and with none drafting the load used to fail over them; the card run behind
  `ref/cap32.out` / `ref/none.out` had to run the two arms in separate invocations for this reason).
- `docs/SETTINGS.md` - the `DRAFT_DEV` / `DRAFT_VRAM` rows gain the ignored-with-no-blocks sentence (and
  `DRAFT_GPU`'s still-failing note).

### Step 3 - the tests (`3fe8d7ed0c`)

- `tools/test_setup_ds4.py` - `Drafter1214`: the dflash conversion is now the opt-in and its test says so; new: the
  xs2 manifest's pins, the step takes the xs2 pair by default and places it as `dspark.{bin,json}` (nothing converted),
  an unknown `SAGUARO_DS4_DRAFTER` name stops the setup. New class `Draft1214Class` for `write_config_ds4`'s 1214 rule
  against a real pack (`tensors.txt` decides `has_drafter`): 4x T4 -> on + keys + record; 8 cards still the class;
  3 and 2 cards, AMD, an 80 GB card, 1017, a pack without MTP tensors, `--drafting off` all keep the existing sizing;
  the config before's env and `--env` win over the class's keys, the config before's `--dspark none` stays none;
  `ds4_1214_draft_class` itself pinned.
- `tools/test_ds4_draft_keys.py` (new, the `tools/test_ds4_prompt_skip.py` pattern) - `src/ds4/ds4_model.cu`'s real
  `draft_caps` / `draft_devs` compiled host-only against a fixture and run: unset true/empty; set with no blocks
  true/empty + the one-line ignored note, no error; with blocks the caps and members placed as before; a cap past the
  experts and a malformed list still fail - plus source-shape pins (the no-blocks branch first, the note's wording, the
  old load failure gone from both, `DRAFT_GPU` still refusing without blocks).
- `tools/card_tests/test_dspark1214_arms.py` - `ArmEnv`: `--draft-env`'s keys ride the drafter's arm alone, the
  baseline arms keep the config's env, a malformed entry sets nothing, the base is not mutated; `arm_env` tightened to
  apply `KEY=VALUE` entries only (a bare word no longer sets an empty value).

## 2. Files

| commit | files |
|---|---|
| `f78e85d35b` | `saguaro.py`, `tools/ds4/download_gguf.json`, `docs/SETTINGS.md` (+141/-20) |
| `04c8d2d095` | `src/ds4/ds4_model.cu`, `tools/card_tests/dspark1214_arms.py` (new), `tools/card_tests/test_dspark1214_arms.py` (new), `docs/SETTINGS.md` (+580/-11) |
| `3fe8d7ed0c` | `tools/test_setup_ds4.py`, `tools/test_ds4_draft_keys.py` (new), `tools/card_tests/test_dspark1214_arms.py`, `tools/card_tests/dspark1214_arms.py` (+432/-6) |

`serve/qfn_engine.py` untouched (no `engines/qfn/` change). `PLAN-ds4-1214-xs2-default.md`, `ref/` and `scratch/` stay
untracked (the shared `info/exclude` names the plan and this report; the report is force-added past it, the house way).

## 3. Tests run, one at a time (no GPU, no engine)

- `python3 -m unittest tools.test_setup_ds4` - **141 OK** (the module's 126 before + the 15 new: 3 in `Drafter1214`,
  12 in `Draft1214Class`; the pre-existing dflash-conversion test re-pointed at the opt-in).
- `python3 -m unittest tools.test_ds4_draft_keys` - **4 OK** (the fixture compile: `g++ -std=c++17 -Wall -Wextra
  -Werror`, the two methods extracted from the real source verbatim; the three source-shape pins).
- `python3 tools/card_tests/test_dspark1214_arms.py` - **21 OK** (the restored 16 + the 5 new `ArmEnv`).
- `python3 -m unittest tools.test_settings_doc` - **5 OK** (the SETTINGS.md guard covers both edits).
- Scratch, not committed: `scratch/smoke_xs2.py` (step 1's CPU smoke: the class writes on + keys + record + no start
  measuring; 2x T4 / 1017 / AMD / a pack without a drafter keep the old shapes; the config before's and `--env`'s keys
  win; the xs2 offer's pins, folder and URL; the step downloads the pair and places it; dflash converts, an unknown
  name stops; `--drafting off` / on and a kept `--dspark on` behave) and `scratch/verify_draft_keys.py` (step 2's
  fixture, since folded into the test module) - both green before their commits.
- `python3 -m py_compile saguaro.py` green; `tools/ds4/download_gguf.json` re-parsed green.

## 4. What the fix changes for a user

- A stock `--setup --model DeepSeek-V4.1-Flash-1214` on mangonel's layout (4x T4): downloads the xs2 pair (4.25 GB,
  pinned), writes `--dspark on` + `SAGUARO_DS4_DRAFT_VRAM=32` + `SAGUARO_DS4_DRAFT_COST=1` + the calibration record;
  the start drafts with it, no measuring. 1/2/4 chats: 22.0 / 12.6 / 6.9 tok/s per chat (the plan's figures).
- Any other layout (2x T4, AMD, bigger cards, 1017): unchanged - `--dspark none` until the calibration finds drafting
  pays; `docs/SETTINGS.md` says so.
- An install from before: the fast path keeps an existing `dspark/` pair (a dflash conversion included); a re-setup on
  the class host rewrites the config to on + keys; `--drafting off` / a kept `--dspark none` are honoured as always.
- The engine with `--dspark none` and the keys set in the environment (a leftover export, a card-run harness): the
  load prints one ignored line per key and runs - it no longer exits 1.
- `tools/card_tests/dspark1214_arms.py --draft-env SAGUARO_DS4_DRAFT_VRAM=32 --draft-env SAGUARO_DS4_DRAFT_COST=1`:
  the keys ride the `on` arm alone; the `none` / `off` baselines run clean - one invocation for all arms (the
  separate-invocation workaround behind `ref/cap32.out` / `ref/none.out` is no longer needed).

## 5. What was deliberately not done

- **`SAGUARO_DS4_DRAFT_GPU` unchanged** - it moves the DSpark blocks to named GPUs; without blocks it still refuses
  ("DS4_DRAFT_GPU requires loaded DSpark blocks"). The plan names `DRAFT_VRAM` and `DRAFT_DEV` only; making `DRAFT_GPU`
  a note too would silence a real misconfiguration. Noted in `docs/SETTINGS.md` and pinned by a test.
- **No `serve/qfn_engine.py` edit** (no QFN change; the rule's extract tool untouched).
- **No GPU build, no engine run, no download** (no `nvcc` here, no network): the `.cu` edit is verified by the
  host-only fixture compile of the two real methods; the full-tree build is the manager's (§6).
- The pre-existing quirks in §8 are noted, not fixed (the plan does not name them).

## 6. The GPU / network list owed to the manager

1. **Full engine build** - `src/ds4/ds4_model.cu` changed; build the tree on a card box (nvcc) and check the two
   methods compile there (the host-only fixture compile is not a CUDA build).
2. **The fix on the engine** - `--dspark none` with `SAGUARO_DS4_DRAFT_VRAM=32` / `SAGUARO_DS4_DRAFT_DEV=0` exported:
   the load prints the two ignored lines and serves (it used to exit 1); with blocks (`--dspark on`) the caps and
   members place as before (a cap past a block's experts still fails the load - the refused-member smoke).
3. **The xs2 download** - a real `--setup --model DeepSeek-V4.1-Flash-1214`: the pair downloads at the pinned revision,
   sha256 checks (the `.bin`'s; the `.json`'s by size - its sha256 is unpublished, §8), places as `dspark.{bin,json}`,
   the pack builds with the drafter.
4. **mangonel** - stock `--setup` on the 4x T4 box: the config carries on + keys + record, the start measures nothing,
   1/2/4 chats read 22.0 / 12.6 / 6.9 tok/s per chat against the plan's figures; `tools/card_tests/dspark1214_arms.py`
   in one invocation with `--draft-env` grades the xs2 arm against the baselines.
5. **The opt-in** - `SAGUARO_DS4_DRAFTER=dflash --setup`: the dflash GGUF downloads and converts as before (the
   opt-in's path is the old one, re-pointed); an unknown `SAGUARO_DS4_DRAFTER` name stops the setup.
6. **A non-class layout** - a 2x T4 or AMD box's stock 1214 setup keeps `--dspark none` and asks the drafting question
   (the existing sizing); an install from before keeps its existing drafter through a re-setup (the fast path).

## 7. Open questions

- **The revision** - the manifest's 1214 section (and `drafter_xs2` with it) carries `REVISION-PENDING` like the
  section's other pins: the manager pins the exact revision before the first download. The `.bin` is pinned by
  size + sha256 regardless of revision.
- **The `.json`'s sha256 is unpublished** (`ref/xs2-expected.txt`'s `-`): its size 99146 pins it and
  `offer_download`'s sha check rides on a published one. If peasantsmith publishes it, the manifest should carry it.
- **`tools/ds4/drafter_vram.py`** - the arms tool's docstring references it; it lives only on the unmerged sibling
  branch `saguaro/q1-ds4-dspark-1214-cal`. Resolve at merge (the tool works without it - the reference is a pointer).
- **The existing 1214 installs** keep `--dspark none` and any already-converted dflash drafter until a re-setup; the
  class rule rewrites the config on a re-setup on the class host. Whether old installs should be migrated is the
  manager's call.
- **The speed_calibration record** is written fresh by `write_config_ds4` whenever the class holds (the installer is
  rebuilt each setup); a calibration run earlier on the same box is superseded by the class's standing measurement -
  `--speed-calibration` still measures any time.

## 8. Run notes

- Pre-existing quirks noted, not fixed (the plan does not name them): `ds4_model.cu:8753` and `ds4_main.cpp:2583` read
  `SAGUARO_DS4_DRAFT_DEV` / `DRAFT_VRAM` twice (the bare `DS4_*` names are never read); `keep_drafting(none)` leaves
  the drafter keys in the config's env - harmless now, the engine notes them ignored at the load.
- Constraints honoured: no GPU (no CUDA/HIP binaries, no engine run, no `nvidia-smi`), no network, inside the
  worktree, relative paths only, no `cd` / `git stash` / `pkill -f` / `pgrep -f`, scratch in `./scratch/` only, the
  named test modules run one at a time, `serve/qfn_engine.py` untouched, no sub-agents, no questions asked, commit per
  step with named paths (no `git add -A`), no attribution lines. This report is force-added past the shared
  `info/exclude` that names `REPORT-*.md`, the house way.