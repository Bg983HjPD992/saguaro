# REPORT-setup-model-dir-qwen4.md - the stock setup honours --model-dir for Qwen4

Branch: `saguaro/q1-setup-model-dir-qwen4`, base int-1310d (`aaf9e5805a`). The plan
(PLAN-setup-model-dir-qwen4.md, untracked) carried Paul's 12-15 report:
`./saguaro.sh --setup --yes --model Qwen4-35B-A3B --qwen4-quant UD-Q6_K --model-dir
/mnt/storage/saguaro-models/Qwen4-35B-A3B/UD-Q6_K --gpu 1` printed "model folder:
/opt/llm/Saguaro-data/models/Qwen4-35B-A3B" and offered to curl the two UD-Q6_K shards
into the 94 %-full root disk although both were in `--model-dir` (ref/setup-out-model-dir.txt);
without `--model` the same folder picked a DeepSeek download. The plan's fix: a
`--model-dir` holding a Qwen4 GGUF (by name or by size+sha, like `--import-model`) is used
in place - pack beside it, nothing downloaded; with `--model-dir` and no `--model`, the model
is taken from the folder's GGUF. Tests CPU-only with fake GGUF headers in scratch/. Nothing
below touched a GPU: no CUDA/HIP binary, no engine, no nvidia-smi load (the test runs had
scratch/bin/nvidia-smi stubbed to exit 1). Relative paths only, nothing outside the worktree
read/listed/written, no sub-agents, no `git add -A`, no attribution lines.

## 1. What landed

- **Step 1** (`326c1bed5a`, saguaro.py): the fix itself (§2).
- **Step 2** (`d8720bd21f`, tools/test_setup_qwen4.py): the ModelDir test class, 5 cases (§4).
- **Step 3** (`a6899b474f`, docs/USING.md): the plan's line (§5).
- **Step 4**: this report.

## 2. The change (saguaro.py)

- **`qwen4_dir_sets(folder)` / `_qwen4_dir_scan(folder)` / `qwen4_in_dir(a)`** (new, beside
  `qwen4_choice`): a folder's Qwen4 file sets, `{"<model>-<quant>": [the files, the model
  shard first]}`, for every released model's quants that have files. Two passes: **by name**
  first - every file under its published name, each a whole GGUF (the `GGUF` magic, then the
  published size via `file_incomplete`); only when no name matches anywhere, **by content** -
  size + sha256 like `--import-model` (`maya_import.is_gguf` / `sha256_of`), and only for a
  quant whose *every* published size is present among the folder's `.gguf` files, so a stray
  file of a matching size is never read; a line is said before a file of 256 MB or more is
  hashed. The folder itself and its subfolders (a repo's top with the quant's folder inside)
  are searched; a `--model-dir` that is a file searches its folder. The result is cached per
  resolved folder for the run (`_QWEN4_DIR_SETS`): the setup reads a folder once - the content
  pass reads whole files, and nothing rewrites a model folder mid-run.
  - The first version of this scanned per quant and hashed any size-matching file; the smoke
    run hung on a 21.8 GB n-gram table whose size two quants share (UD-Q6_K_XL / UD-Q8_K_XL
    both list 21760487616). The two-pass shape with the all-sizes-present prefilter is the
    fix: Paul's folder matches by name and no file is ever hashed.
- **`choose_family`**: a `--model-dir` folder is now routed EXL3 (`exl3_folder_family`) ->
  Qwen4 (`qwen4_dir_sets` non-empty) -> DeepSeek, in that order. The wrong-download half of
  the report (no `--model` -> a DeepSeek download for a folder of Qwen4 GGUFs) is this line;
  an empty or non-Qwen4 folder still picks deepseek as before.
- **`qwen4_choice`**: with no key and no `--qwen4-quant`, a `--model-dir` names the model and
  quant - the folder's set, said as "Qwen4-35B-A3B · UD-Q6_K: from <folder> (the folder's GGUF
  files)". A `--model-dir` that holds no Qwen4 files stops the setup with "holds no Qwen4 model
  files" instead of falling into the download menu. An explicit `--model` / `--qwen4-quant` /
  earlier config's key still wins (the folder is then checked against it below).
- **`qwen4_dir(a, models, prev, m, q)`** (new): the model's folder - `--model-dir`, else the
  folder a setup before recorded for *this* model and quant (its installer's `model_dir`, kept
  only while it is a directory and the quant matches), else `<models folder>/<model name>` as
  before. `set_up_qwen4` and `set_up_qwen4_mac` take `d` from it, so the "model folder:" line
  names the folder actually used and the pack (`<folder>/pack-<quant>`), the state
  (`install_state`) and the config's `installer.model_dir` / `files_dir` all go beside the
  GGUFs - the plan's "pack beside it".
- **`qwen4_files_step`**: with `--model-dir`, the quant's files are used in place from the
  folder (`qwen4_dir_sets(...).get("<model>-<quant>")`), said as "your files, used in place
  (<folder>)", and nothing is downloaded - `offer_download` is never reached (the tests assert
  it with an `AssertionError` side effect). A folder that does not hold the asked quant's
  files (another quant's, a truncated set, no GGUFs) stops the setup naming the folder and the
  quant, with the way out (`--import-model`-style files, or leave `--model-dir` out to
  download). The `--gguf-dir` and find-on-disk paths are untouched.
- **`set_up_qwen4`'s fit**: the weights figure (`Q4F.fit(..., gguf=own)`) reads the real file
  when `--model-dir` holds the quant (as it already did for `--gguf-dir`).
- **The `--model-dir` help** names Qwen4-35B-A3B and the model-from-folder rule.

Unchanged on purpose: the parts (mmproj / MTP / DMTP) still resolve through
`qwen4_part_files` against the model folder - with `--model-dir` that is the folder itself, so
an optional part a setup wants would be downloaded into `<model-dir>/MTP` etc. (declined ->
warned, text only, as before). `serve/qfn_engine.py` untouched (the plan names no engine work).

## 3. Files

| File | Change |
|---|---|
| `saguaro.py` | step 1: the helpers, `choose_family`, `qwen4_choice`, `qwen4_dir`, `qwen4_files_step`, `set_up_qwen4`, `set_up_qwen4_mac`, the `--model-dir` help (+131/-11) |
| `tools/test_setup_qwen4.py` | step 2: the ModelDir class, 5 cases (+114) |
| `docs/USING.md` | step 3: the "Files you already downloaded" bullet (+4) |
| `REPORT-setup-model-dir-qwen4.md` | step 4: this report |

scratch/ (gitignored, untracked): `mdsmoke/` (the two smoke scripts and their fake-GGUF
work folders), `bin/nvidia-smi` (the stub), `test-model-dir.log`, `test-api-doc.log`,
`test-model-dir-qwen4/` (the tests' fixture folders, removed by the tests' cleanup).

## 4. Tests run and their results (CPU only, one module at a time)

The plan names no test module; the two below are the ones covering this change and the file it
edits. Both run with `PATH` prefixed by `scratch/bin` (the nvidia-smi stub, exit 1) so no card
is touched, under `/opt/llm/saguaro/.venv/bin/python`.

- **`tools.test_setup_qwen4`** - **115 tests, OK** (the 110 prior unchanged; the 5 new
  ModelDir cases):
  - `test_named_pair_used_in_place` - the report's own shape: `--model-dir` naming the quant's
    folder with both shards under their published names (fake GGUFs, sparse to the published
    size): used in place, `offer_download` never reached, `qwen4_dir` is the folder.
  - `test_renamed_pair_found_by_content` - a folder whose GGUFs are renamed ("download (1).gguf",
    "shard-2.gguf") matched by size + sha256 against a synthetic dozen-byte catalog model with
    real sha256s (both catalog readers patched, as `next_model` does): the set found,
    `qwen4_choice` and `choose_family` both land on it with no `--model`, and the files step
    uses them in place.
  - `test_a_folder_of_another_quant_is_refused` - UD-IQ2_XXS's folder asked for UD-Q4_K_XL:
    stops with "does not hold ... UD-Q4_K_XL's files".
  - `test_a_folder_with_no_qwen4_files_stops_the_choice` - an empty folder: `qwen4_choice`
    stops ("holds no Qwen4 model files"); `choose_family` still picks deepseek (as before).
  - `test_the_folder_is_the_flag_then_the_record_then_the_default` - `qwen4_dir` precedence:
    `--model-dir` wins; the config before's recorded folder is kept for this model and quant
    only (another quant, or a folder that is gone, falls back to `<models>/<model name>`).
- **`tools.test_api_doc`** (the module guarding docs/USING.md, run because step 3 edits it) -
  4 tests, **3 OK, 1 failure pre-existing and unrelated**: `test_no_unmapped_route_families`
  wants a docs row for the `POST /slots/` family serve/server.py:10407 registers. Verified
  pre-existing by re-running the module on the unmodified doc (the same failure; the working
  copy restored after). The plan does not name this module and the failure is nothing to do
  with Qwen4 or `--model-dir`; left as it is (open question 5).

Smoke runs (scratch/mdsmoke, CPU, fake GGUF headers, before the commits): the named pair found
by name in the repo-top shape; family `qwen4`; choice derived; folder precedence; files used in
place with `offer_download` never reached; another quant's folder refused; an empty folder still
`deepseek`. The first smoke version's hang (a shared n-gram-table size sent the scan hashing
21.8 GB) is what §2's two-pass shape fixes - the committed version never hashes a name-matched
folder.

## 5. The docs line

docs/USING.md, after the "From another device" bullet: "**Files you already downloaded:**
`./saguaro.sh --setup --model-dir <folder>` uses what is in `<folder>` - for Qwen4-35B-A3B its
quant's `.gguf` shards are found by their names or by their content (size + sha256, as
`--import-model` reads them): the pack is written beside them, nothing is downloaded, and with
no `--model` the model is the folder's." The plan named docs/USING.md; done as named (open
question 1 on the other two docs that carry the flag).

## 6. GPU work owed to the manager (none run here)

1. **The report's own command** on Paul's box: `./saguaro.sh --setup --yes --model
   Qwen4-35B-A3B --qwen4-quant UD-Q6_K --model-dir /mnt/storage/saguaro-models/Qwen4-35B-A3B/UD-Q6_K
   --gpu 1` - expect "model folder: /mnt/storage/.../UD-Q6_K", "your files, used in place", no
   curl lines, `pack-ud-q6_k` beside the shards, the config's `--native` / `--pack` /
   `installer.model_dir` / `files_dir` inside that folder, and the engine start
   (`saguaro-qfn --print-path`, then the load) reading the in-place shards.
2. **The setup again with no flags** on that install: the recorded folder kept (no re-download,
   no re-scan question), the state folder followed.
3. **The content pass on real files**: a folder of renamed UD-Q6_K shards - the "reading ...
   GB to check it is ..." lines and the sha match over ~51 GB (the smoke only proves the shape
   on fake bytes).
4. **The Mac path** (`--backend metal --model-dir ...`): `set_up_qwen4_mac` takes its folder
   from `qwen4_dir` like the NVIDIA/AMD one; untested here (no Metal).
5. **AMD/HIP**: the same code path, untested here.
6. **A folder of another model's files that happen to match a Qwen4 size** (e.g. a DeepSeek
   shard): confirm the prefilter skips it without hashing, and that `choose_family` still ends
   at deepseek.

## 7. Open questions

1. **The other two docs.** The plan named docs/USING.md (done). The setup flag table is
   docs/SETUP.md - its `--model-dir DIR` row still lists DeepSeek / MiniMax / ERNIE / Inkling /
   EXL3 folders only - and docs/MODELS.md's Qwen4 section says nothing about files you already
   have (Ling's and Hy4's sections do). Worth a follow-up line in each; not in this plan.
2. **Renamed shards at serve time.** A set matched by content keeps the downloader's names;
   the engine finds a quant's sibling shards by their `-0000N-of-` names (qwen4_file_name's
   docstring), and the pack indexes the file it is given. `--import-model` exists to move files
   into the published layout; should `--model-dir` refuse (or say louder) a content-matched set
   whose names are not the published ones, or is the quiet in-place use enough? Implemented:
   used in place, names kept.
3. **The state folder's name.** With `--model-dir`, `install_state` keys on the folder's
   basename (`var/models/UD-Q6_K` rather than `var/models/Qwen4-35B-A3B`): two quants in two
   folders get separate state, and a re-setup follows the recorded folder - consistent, but a
   change from the default folder's name for anyone watching `var/models/`.
4. **The scan cache.** `_QWEN4_DIR_SETS` is per process and never invalidated; setup never
   rewrites a model folder mid-run, so this is safe by construction - noted for anyone who
   later adds an in-run write beside the GGUFs.
5. **The pre-existing tools.test_api_doc failure** (`POST /slots/` has no docs row,
   serve/server.py:10407): unrelated to this plan, left as it is; whoever owns the slots route
   owes the row (or the PREFIX_ROUTES entry).