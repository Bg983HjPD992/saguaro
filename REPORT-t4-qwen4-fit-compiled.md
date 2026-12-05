# REPORT - t4: Qwen4's fit model, "runtime" -> the compiled engine

Base `ddb3c6902` (saguaro/dev).  Two commits: `200e0827b` (the whole change - one commit, see §6) and this report
(force-added past the ambient `REPORT-*.md` exclude, the house way; `tools/test_repo_tidy.py` flags tracked task
files and drops them at the merge, as its own message says).  No GPU run, no attribution lines, nothing outside the
worktree touched; `serve/qfn_engine.py` untouched.

## 1. What changed, and why

**The engine.** Qwen4 runs only on QFN's engine compiled for the model's sizes - `saguaro-qfn-qwen4`.  The q36
runtime driver is gone from the tree (`engines/qfn/src/` holds artifact core dsv41 kernels ngram plan platform
prefill program spec - no `qwen35`), and the geometry table on the `kQwen4` build sends every other shape to
Runtime, which `--print-path` refuses (`engines/qfn/src/program/generate.cpp:3011` passes `runtime=false`;
`engines/qfn/include/strata/core/geometry_table.hpp:65-68`: the Flash-Next-sized rows are `kFlashNextPath =
Runtime` there; no row is dense at all).  The engine still reads `SAGUARO_QWEN4_PATH`
(`geometry_table.hpp:179`) - engine-side, out of this task's reach; the catalog no longer advertises it.

**27B and Flash: dropped, and why (the plan asks to say so).**  The compiled engine cannot run either:
`QWEN4_COMPILED_MODELS = ("35b-a3b",)` (saguaro.py:10703) is what the setup accepts, the geometry table has no
dense row (a dense Qwen4-27B file matches nothing and is refused), and a Flash-Next-sized file resolves to the
removed driver's path - refused on this build.  So `tools/qwen4/models.json` names Qwen4-35B-A3B alone: the
`27b` and `flash` entries are out, no model carries a `"path"` any more, and the `_` text says the engine is built
for this model's sizes alone.  The dense-fit branch of `qwen4_fit.py` stays (it is the Mac's and a synthetic
catalog's), exercised by tests through a synthetic unreleased dense model.

**`tools/qwen4_fit.py` - the compiled engine's fit, QFN's way.**  Deleted with the driver: `runtime()`, `path_of()`,
`runtime_kv_bytes/cell_bytes/gib/ram_gib`, `spills()`, `has_ple()`, `KV_SHARE`, `RUNTIME_KV_GEOMETRY`,
`RUNTIME_CONTEXTS`, `RUNTIME_KV_RESIDENT`, `SPILL_SLOTS_GIB`, and the `path` parameter of `fit` / `max_cards` /
`default_context`.  In their place, `tools/qfn_fit.py`'s reference semantics at this model's layers:

- the cards keep the **resident K/V window** - `--kv-resident`'s newest 32768 cells, `kv_gib(key, min(ctx,
  KV_RESIDENT))` = 0.32 GiB - not the driver's full-context cells (14960 B each: K/V codes, scales, the indexer's
  key, an MTP-block record and the pooled keys; ~2.1 GiB at 1M);
- a conversation's whole int8 K/V is **pinned RAM**: new `kv_pinned_gib(key, tokens, par)` = tokens x 10 QSA layers
  x 1056 B - 2.58 GiB at 256K, 5.16 at 512K, 10.31 at 1M (QFN's `kv_pinned_gib`);
- `fit` charges the card `dense + window + activations + reserve` and says "computed on the CPU from RAM"
  unconditionally (no path branch);
- `default_context` is the largest of the catalog's contexts the quant **runs at** (the fit's card check) and whose
  full-conversation pinned K/V fits in `ram - 8 (system) - spill - 8 (headroom)`; else the largest that does, else
  the smallest.  The quant menu is still judged at 256K through `ram_holds` (unchanged rule, new K/V number);
- `metal_kv_gib` inlines the geometry defaults it used to take from `RUNTIME_KV_GEOMETRY` (2 heads x 256 - the
  numbers are identical; the Mac's 3.32 GiB at 256K still holds).

**Setup and tools.** `saguaro.py`: the Qwen4 section comment and `qwen4_about()` no longer promise a 27B or a
Flash-sized model "when released"; `write_config_qwen4` writes `"qwen4_path": "compiled"` as a literal (the
installer record is write-only - nothing reads it; the Mac writers already hardcode their literals);
`set_up_qwen4` calls `default_context` without a path; `--model`'s error lists `qwen4-35b-a3b` alone.
`tools/qwen4_dayone.py`: the step-5 dry-run no longer quotes a catalog `"path"`, the `--engine` help says
"compiled = with a pack, refused = not for this engine", the docstring's example is a future model.
`tools/maya_quants.py`: `qwen4_resolve`'s docstring example.  `qwen4_tokenizer_step`, `qwen4_engine_path` (which
stops the setup unless `--print-path` says compiled) and the whole Mac path are untouched.

**Tests** (`tools/test_setup_qwen4.py`, rewritten to the compiled-only reality): the catalog fixtures
(`{"35b-a3b"}`, no `"path"` key); a `next_model()` helper - a synthetic unreleased dense "Qwen4-Next" patched into
**both** catalog readers (`qwen4_fit.catalog` and `maya_quants.qwen4_catalog`) - carries the day-one dry run, the
"not released yet" refusals, the own-GGUF path, the two-model question and the dense-fit assertions;
`Bench.CFG`'s installer record says `"compiled"`; the `Context` class now tests `kv_layers` / `kv_gib` /
`kv_pinned_gib` and the new `default_context` rule; `Names.test_ids` asserts `qwen4-27b` / `qwen4-flash` resolve to
None; the dead `saves_args` helper (the runtime path's flags) is deleted.  `serve/test_qwen4_ui.py` needs no edit:
its `qwen4-27b` cases test the web page's own naming JS, which never reads the catalog (verified green).

**Docs** (`docs/MODELS.md`, Qwen4 section): the intro names `saguaro-qfn-qwen4` and says the dense/Flash-Next-sized
models are refused; the fit table is regenerated from `python tools/qwen4_fit.py --table` (this also fixes the M2
Max column's "no engine" cells, stale at the base - the base's own `--table` output was verified identical for the
Linux columns, so no fit number moved); the "Engine paths" bullet becomes "Engine" (compiled the only path,
`--print-path` must say compiled, the pack per quant, the layer split, the T4 clock lock, TUNING.md); "What it
needs" describes the pinned int8 K/V and the new default-context rule.  The TOC line loses "the 27B and a
Flash-sized one when released".

## 2. BEFORE / AFTER on the plan's three hosts

`scratch/fit_numbers.py` (gitignored scratch, CPU-only - the host facts are handed in) runs the setup's own calls in
its own order (`best_quant` -> `fit` -> `default_context` -> `default_parallel`); outputs in `scratch/before.txt`
and `scratch/after.txt`.  All three hosts keep **UD-Q4_K_XL, the 1M context and `--kv-resident 32768`**.

| host | where | spill (experts off the cards) | per-card GiB | context | answers at once |
| :-- | :-- | :-- | :-- | :-- | :-- |
| 4x T4 (15945 MiB each, 251 GiB RAM) BEFORE | vram | 0.0 | 2.6 | 1048576 | 8 |
| 4x T4 AFTER | vram | 0.0 | **2.5** | 1048576 | 8 |
| 1x P40 (24 GB, 128 GB RAM) BEFORE | ram | 1.95 | 4.2 | 1048576 | 1 |
| 1x P40 AFTER | ram | **1.43** | **3.7** | 1048576 | 1 |
| 1x RX 9070 XT (16 GB, 96 GB RAM) BEFORE | ram | 9.95 | 4.2 | 1048576 | 1 |
| 1x RX 9070 XT AFTER | ram | **9.43** | **3.7** | 1048576 | 1 |

(weights 23.0 GiB and the 10.7 GiB n-gram table unchanged; the table's per-host cells are unchanged - regenerated
from the base code and compared.)

**Against production today** (1M x16 on 4 T4, 1M x2 on the 9070 XT, 1M on the P40): nothing got worse.

- *Context*: 1M on all three, before and after - production's context stands.
- *Expert pool*: the pool moved the right way - less off the cards on both single-card hosts (P40 1.95 -> 1.43 GiB,
  9070 XT 9.95 -> 9.43), because the cards now charge the 0.32 GiB resident window instead of the removed
  driver's full-context K/V cells.  The 4x T4 box keeps every expert in VRAM (spill 0.0).
- *Parallel*: `default_parallel` is deliberately untouched by this task.  The setup's defaults were never 16/2/1:
  they are 8 (4x T4 - where vram, 251 >= 192 GB of RAM), 2 (9070 XT - where ram) and 1 (P40 - one card; the setup
  writes 1 for any single-card split).  Production's x16 on the 4 T4 box was an operator's `--parallel 16` (the CLI
  cap is 32) and stays available; the 9070 XT's x2 and the P40's x1 already are the defaults.  A host whose config
  was written before keeps its `parallel` (`old.get("parallel")` wins).

## 3. Where the old numbers were wrong

The old `default_context` / `ram_holds` sized the **removed driver's** K/V: 14960 B a cell (records for 10 attention
layers plus the MTP block, scales, the indexer's key, pooled keys), 3.31 GiB of pinned RAM for a full 256K
conversation, and 0.85 GiB of card budget at the load.  On a 15 GB card with 32 GB of RAM that made the numbers
reject the default: the old RAM check read 10.95 (spill) + 10.73 (table) + 8 + 3.31 = **32.99 > 32** ->
UD-IQ3_XXS at a 256K context.  The compiled engine's real K/V is 10560 B a token (10 QSA layers, int8, no MTP
record in the cache): the same check now reads 10.43 + 10.73 + 8 + 2.58 = **31.74 <= 32** -> UD-Q4_K_XL, and the
context default is 524288 (1M's 10.31 GiB pinned does not fit the 5.56 GiB the experts and headroom leave; 512K's
5.16 does).  Both fixtures in `test_setup_qwen4.py` were updated to the compiled engine's numbers - the old ones
described hardware that no longer exists.  `best_quant([15 GB], 16 GB RAM)` stays UD-IQ2_XXS (whole on the card),
and the three production hosts above do not move at all.

## 4. Tests

One module at a time, as the plan says:

- `python -m unittest tools.test_setup_qwen4` - **92 tests, OK**.
- `python -m unittest tools.test_setup_qfn` - **174 tests, OK** (1 skip, pre-existing and environmental:
  "ref/ is not in the checkout").
- `test_qwen4_fit*`: **no module matches that glob** - the fit's tests live in `tools/test_setup_qwen4.py` (the
  `Fit`, `Ladder`, `Context` and `DefaultParallel` classes), noted per the plan.

Owed diligence beyond the plan's list - every module that reads the Qwen4 catalog, the fit or the docs, all **OK**:
`tools.test_models_doc`, `tools.test_settings_doc`, `tools.test_release_gate`, `tools.test_bench`,
`tools.test_maya_parallel`, `tools.test_setup_all_gpus`, `tools.test_setup_server_settings`,
`tools.test_tokenizer_qwen4`, `tools.test_setup_data_folder`, `tools.test_gguf_fix_arch`, `tools.test_maya_import`,
`tools.test_iq_pack` (9 skips, environmental), `tools.test_qfn_cmake`, `tools.test_qfn_build_sh`,
`tools.test_build_py`, `tools.test_crash_trace_page_parity`, `serve.test_models`, `serve.test_qwen4_frontend`,
`serve.test_qwen4_ui`, `serve.test_read_rate`, `serve.test_read_rate_replay`, `serve.test_wrong_model`,
`serve.test_savings`.  `py_compile` clean on every edited file.

## 5. Docs left stale on purpose (follow-ups)

Scoped to what this task invalidates; the q36-era text below still describes the removed driver and is listed for
whoever owns those pages:

- `docs/MODELS.md` Qwen4 section: the "Drafting and pictures" bullet still cites `SAGUARO_Q36_MTP_BATCH_MAX` and
  "since the runtime driver lends no VRAM"; the "Saved conversations" bullet still describes the runtime session /
  K/V-layout refusal.
- `docs/TUNING.md`'s Qwen4 section (q36-era knobs).
- The engine still reads `SAGUARO_QWEN4_PATH` (`geometry_table.hpp:179`, and the Flash-Next-sized refusal note at
  :154) - engine-side cleanup, not the setup's.
- `installer.qwen4_path` stays in written configs as a record (write-only; the Mac writers keep their literals).

## 6. Deviations

- **One commit for the whole change** ("commit per step" - the plan has no numbered steps; it is one step).  Every
  proper subset leaves `tools/test_setup_qwen4.py` red: the catalog drop, the fit rewrite and the test fixtures name
  the same models and rules, and the tests read the catalog at runtime.  House precedent: `a5becc3f5` (the Q8_0
  re-upload moved catalog, fit and tests in one commit).
- **The report is force-added** (`git add -f`) past the ambient `REPORT-*.md` exclude, per the run instructions and
  the house way; `tools/test_repo_tidy.py` then flags it (tracked task file) - it is dropped at the merge, as that
  test's message says.
- No GPU runs (the plan's rule); every number here comes from the CPU-only fit scripts and the unit tests.

## 7. For the manager (runs this box could not do)

- Nothing here changes the engine, the engine's arguments or what production runs: the three hosts keep 1M context,
  the same layer splits and the same `--parallel` the operators set.  No rebuild or re-measure is owed.
- Optional confirmation after a pull, on any Qwen4 host: `./saguaro.sh --setup --model qwen4-35b-a3b --yes` should
  recommend context 1048576, write `"qwen4_path": "compiled"`, and on the 4x T4 box split `11,22,33` - and on a
  15 GB-card-with-32 GB-RAM box, if one exists in the fleet, the new 524288 / UD-Q4_K_XL pair (§3).
- `SAGUARO_QWEN4_PATH` (engine-side) and the stale doc lines (§5) are the open ends, if the manager wants them.