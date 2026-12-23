# REPORT-settings-quality-page-2 - the numbers behind the page: a table the measuring tools write (1.4.1)

Base: the tip of `saguaro/q1-settings-quality-page-2` as branched (part 1's page: a read-only list, its
figures hand-typed into `config/quality.toml`).  All four plan items done, CPU only - no CUDA/HIP test
binary, no engine, no card load, `serve/qfn_engine.py` untouched (it is not read or written by this work;
the file does not exist in this tree, and the plan names no edit to the engine).

What it is, in one sentence: **a measurement is a row in `data/setting-measurements.json`, written by one
function from the run that produced it, gated by the checker, and read by the page - never hand-typed.**

## Step by step

### 1. `data/setting-measurements.json` + a small schema (`cb46726a7e`)
One row per measurement of one setting at one value on one card class: `setting`, `value`, `model`,
`quant`, `card_class`, `speed`, `workload`, `kl`, `kl_floor`, `top1`, `date`, `commit`, `who`, `source`,
plus the optional `note` (and `origin`, which row came from: `"documented"` | `"run"`).  Missing is
`"not measured"` (the one marker, `SM.NOT_MEASURED`), never a guess, and no figure is carried from one
card class, model or quant to another.  The file carries its own schema in its `"fields"` map so it
explains itself; `python3 tools/setting_measurements.py` prints the table's state.  Card classes:
`sm_60 sm_61 sm_70 sm_75 sm_80 sm_86 sm_89 sm_90 gfx1030 gfx1100 gfx1101 gfx1151 gfx1201 metal`
(the Metal family is one class - a Mac cannot say which of Apple's GPUs it has).  Workloads:
`decode 1 chat`, `decode 2 chats`, `decode 4 chats`, `decode`, `read`, `not measured` (a plain `decode`
is a decode whose per-chat shape the source does not state - the shape is never invented).

### 2. The one writer + the measuring tools' `--record` (`608b348988`)
`tools/setting_measurements.py`:
- `append_row(...)` - **the** writer: normalise, read the table as it stands, append, validate the whole
  table, then write a temp file and rename it over the table (a killed run never leaves half a file).
- `add_record_args()` / `record_options()` / `record_ready()` - the option set every tool shares:
  `--record PATH`, `--record-setting`, `--record-value`, `--record-card`, `--record-model`,
  `--record-quant`, `--record-workload`, `--record-who`, `--record-note`.  **No option takes a number**:
  a hand-typed figure is exactly what this table exists to replace.  `today()` and `tree_commit()` fill
  the date and the commit from the run itself.

Wired into the three tools that measure:
- `tools/qfn/kl.py compare --record` - the run's mean KL and top-1 against the reference, the `--floor`
  arm's KL as `kl_floor` (the repeat floor a change is judged against, not 0).  Refuses when several arms
  were compared and `--record-run` names none, and when the run scored no positions (a KL of 0.0 over
  nothing is not a measurement).  One row per named run.
- `tools/qfn/speed.py --record` - the sweep's own medians (prompt read and decode tok/s over its runs).
  The row records **absolute** speed, so the plan's "speed change %" stays `"not measured"` until a
  baseline names one; `--record-setting`/`--record-value` say what the sweep measured.
- `tools/gate/run.py --record` - the card-window runner.  After a measuring gate's result JSON is written,
  `gate_row()` builds the row from the gate's **own** result (G2 judge-mode `kl_mean`/`floor_mean`, G3's
  compare percentages, the tree stamp as the commit, the result JSON as the source) and appends it.
  `--record` without `--record-setting`/`--record-value` refuses **before** the gate measures, so no
  card time is spent on a row that cannot be written.

`tools/test_setting_measurements.py` - 21 tests, CPU only, no card, no engine, no server: the schema the
file carries, "missing is not measured", the refusals (typo'd card class / workload / origin, a field the
schema does not have, a table that cannot be read, a documented row whose source is not one of the
plan's three files or does not exist), the writer's append / create / refuse paths, and each tool's
`--record` fed a **fake** result (a `kl.py compare` summary, a `speed.py` sweep, a gate result) with
nothing written outside `scratch/`.

### 3. Seeded from the numbers already written down (`9dc0481927`)
7 documented rows in `data/setting-measurements.json`, each with its source noted and its conditions
(card class, model, what was measured) written down:

| setting | value | card class | figure | source |
| --- | --- | --- | --- | --- |
| `p40_expert` | off | sm_61 | -14 to -22 % of decode without them | CHANGELOG.md, Saguaro 1.4.0 section (issue #34 / D-063) |
| `p40_expert` | on | sm_61 | +1 to +6 % decode | CHANGELOG.md, Saguaro 1.3.x (PR #25 by StrikeDeader) |
| `sm61_dense_mmq` | on | sm_61 | +12 to +15 % prompt read (2x Tesla P40, UD-Q4_K_XL / UD-Q6_K) | docs/SETTINGS.md |
| `drafting` | on | sm_75 | +29 % (Q4), +16 % (Q8), 4 chats | docs/DIVERGENCE.md, QFN entry 2 |
| `mtp` | on | sm_75 | the same measurement, under the key the QFN engine reads it by | docs/DIVERGENCE.md, QFN entry 2 |
| `turbo.level.drop` | 3 | gfx1201 | +66 %, KL 0.192 (Maya-L, drop 3-of-8) | docs/DIVERGENCE.md, GLM entry 1 |

- `sm61_dense_mmq_skip`, `prefill_mmq_skip`, `turbo.available`, `turbo.level.skip` keep **no** row: no
  number is recorded for them in the three sources.  The page shows "not measured".
- **Left out** (disclosed below): `docs/USING.md`'s 12-05 near-tie counts.
- `config/quality.toml` loses its `[[setting.measured]]` blocks and its header now says where the numbers
  live; it is the catalog alone (key, kind, doc, default).  `tools/quality_check.py` gates **both** files:
  the catalog as before (key in the schema, default equals the schema's, no duplicate, `REQUIRED` carries
  its kind) **plus** - a catalog row carrying a `measured` table is refused (a number lives in one place,
  so the page cannot be given two answers), and every row of the data file passes
  `tools/setting_measurements.py`'s own checks and names a setting the catalog shows.
- `WORKLOADS` gained `"decode"` so the T4's 4-chat figure and the P40's plain-decode figure are both
  honest rather than guessed.

`tools/test_quality_check.py` - 27 tests: the shipped files clean, the measurements documented and
sourced, and each new way either file can lie failing with its own line.

### 4. The page reads it (`11c4e65f5a`)
`serve/quality.py` joins the catalog with the data file and answers `GET /api/quality` with
`{card_class, settings[], table_error, measurements_error}`; each setting carries its value (this
server's, or the schema's default), where to set it, and **the measurements for that key, labelled**.
The card class the telemetry reads is now the **token the table names** (`sm_61`, `gfx1201`, `metal`, ...
- `CLASS_PATTERNS` maps the telemetry's `gpu_name` onto it, `CLASS_LABELS` to the card it names), so a
row's class and the server's class are the same string and can be compared.  `serve/web/quality.js`:
this server's class's rows first (`measuredFirst`), marked "(this server)"; a setting with rows only on
other classes says **"not measured on your card (sm_61) - what is measured elsewhere:"**; a setting with
no row says "not measured"; Turbo keeps its own section and its `lossy` badge (`turbo.available` is the
mode's gate, not a shortcut, and carries no badge).  Still **read-only** - changing a setting is part 3 -
and still degrades without a 500: a broken catalog answers `table_error`, a broken numbers file answers
`measurements_error` and leaves the settings standing.

`serve/test_quality.py` - 13 tests (was 10): the endpoint against the mock engine, the measurements
joined by setting, both load failures, the card-class mapping (every pattern maps to a class the table
knows), and the page's own module rendered in Node the way `serve.test_dashboard` runs it.

## Tests run (one at a time, CPU only)

| command | result |
| --- | --- |
| `python3 -m unittest tools.test_setting_measurements` | 21 tests, OK |
| `python3 -m unittest tools.test_quality_check` | 27 tests, OK |
| `python3 -m unittest serve.test_quality` | 13 tests, OK |
| `python3 tools/quality_check.py` | OK - 9 settings, 7 measurements, every row keyed, sourced and complete |
| `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | **rc 0**, clean: app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 (log: `scratch/hip-syntax-check.out`) |
| `python3 -m unittest tools.test_repo_tidy` | 1 test, **FAIL - pre-existing**, see below |

`tools.test_repo_tidy` fails because `REPORT-settings-quality-page-1.md` and `REVIEW-RESULT.md` are
tracked - both from part 1 and its review, both before this task, both dropped at the merge as that test
asks.  Nothing in this plan adds a tracked task file (this report is force-added, as REPORT-1 was).

## Files changed

New: `data/setting-measurements.json`, `tools/setting_measurements.py`, `tools/test_setting_measurements.py`.
Changed: `config/quality.toml`, `tools/quality_check.py`, `tools/test_quality_check.py`,
`tools/qfn/kl.py`, `tools/qfn/speed.py`, `tools/gate/run.py`, `serve/quality.py`, `serve/web/quality.js`,
`serve/test_quality.py`.  12 files, +1288/-269.

## Decisions and disclosures

1. **"the card-window runner" read as `tools/gate/run.py`** - the one entry for every card gate, run
   inside a card window, printing the result lines and writing the result JSON.  Candidates considered
   and rejected: `tools/maya_bench.py` (a bench, not a gate), `tools/card_tests/harness/win4.sh` and
   `tools/card_tests/p40_sweep.sh` (drivers around it), `tools/card_tests/p40_repeatability.py` (one gate's
   own tool).  All three append through the same `append_row`, so a different reading of the plan's words
   would need only a new caller.
2. **`config/quality.toml` is now the catalog alone.**  Its `measured` blocks were part 1's
   hand-typed figures; the plan says "not hand-typed", so they moved rather than stayed.  The checker
   refuses a catalog row with a `measured` table, so the two cannot drift apart.
3. **`docs/USING.md`'s 12-05 near-tie counts were LEFT OUT** - 1 token in 200 with GLM's MTP, 4 in 200
   with DeepSeek's.  The document names **no card class**, so the plan's "leave out anything whose
   conditions are not written down" applies, and `card_class` is REQUIRED on the page's first line.
   **Open question for the manager:** if those two figures are worth carrying, they need the class they
   were measured on before a row can hold them; say the word and I will seed them from whatever the
   12-05 run's notes name.
4. **The plan's "speed change %"** is `speed` on the row.  `speed.py` measures absolute tok/s, and no
   source states a percentage except the documented figures in the table above - so a swept row leaves
   `speed` as the measured absolute and does **not** invent a percentage against an unnamed baseline.
5. **`kl_floor` is a real field, not a restatement of `kl`**: it is the same setting's repeat floor
   (`kl.py compare`'s `--floor` arm), which is the bar a change is judged against.  Where the source
   records no floor it reads "not measured", never 0.
6. **One card class per row, no carry-over.**  The T4's drafting figures stay `sm_75`, the P40's stay
   `sm_61`, and nothing is copied across.  `p40_expert` carries both an "on" and an "off" row because the
   two figures answer different questions (what the kernels cost vs. what they gain).
7. **`mtp` duplicates the `drafting` measurement** under the key the QFN engine reads it by, because that
   is the key a reader of the page will search for; both rows carry the same source.  If the manager would
   rather see one row than two, that is a one-line edit to the data file.
8. **`CLASS_PATTERNS` matches by card name** (`p40`, `9070`/`r9700`/`gfx1201`, `t4`, `apple`/`M* Max`),
   first match wins, `None` when nothing matches - the page then lists every measurement and says the
   class is not known.  It is a display mapping over the telemetry's `gpu_name` string; the table's class
   tokens stay the authority.
9. **Turbo's options stay in their own explicit section** (`Turbo (lossy)`), as the plan asks.

## Card work left for the manager (none required by this plan)

This plan needs **no GPU, engine or card window**: the writer, the checker and the page are all CPU-side
and tested on fake results.  If the manager wants the `--record` path exercised on a real card, the two
that would produce rows are `tools/qfn/kl.py compare ... --record --record-setting X --record-value Y
--record-card sm_61` and `tools/gate/run.py G2 ... --record --record-setting X --record-value Y`; neither
changes a verdict, and neither writes unless `--record` is given.

## Open questions for the manager

1. The dropped `docs/USING.md` near-tie counts (decision 3) - name their card class and I will seed them.
2. `mtp` vs `drafting` as one row or two (decision 7).
3. `speed` as absolute tok/s vs. the plan's percentage (decision 4): if the page should show a percentage,
   the baseline run needs recording first - say which box and which quant, and the row can be written
   against it.
4. `tools.test_repo_tidy`'s pre-existing failure (two tracked task files from part 1 and its review) -
   dropped at the merge, or should this branch take them out now?