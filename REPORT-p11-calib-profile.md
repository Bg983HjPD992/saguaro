# REPORT-p11-calib-profile — P11 item 4: calibration writes the machine profile

Branch `saguaro/q1-p11-calib-profile`, base `8136ddd990` (the int-14b tip). Every step of
`PLAN-p11-calib-profile.md` is committed; the working tree is clean. CPU-only throughout — no GPU,
no CUDA/HIP test binary, no engine binary, no `nvidia-smi`. This file is force-added past the shared
`info/exclude` that names `REPORT-*.md`, the house way; the plan's own note ("REPORT-p11-calib-profile.md
untracked") is deviated from on the task's instruction to commit the report — the house precedent
(int-p6a's report, `638d0956e5`, committed the same deviation the same way) and this report commits it.

## Summary

- **Step 1** (`1d62b37db2`): `tools/machine_profile.py` — the profile layer, one versioned schema
  (ARCH 4.2), both halves; `tools/calibrate.py`'s `run()` writes its winners to
  `var/tuning/<device-key>.toml`.
- **Step 2** (`c303a6786c`): `serve/qfn_engine.py`'s `engine_args` reads it at load — after the
  compiled tuning row, before the config's own overrides — and logs which source set each value.
- **Step 3** (`a57ffadf63`): the plan's three tests — `tools/test_machine_profile.py` (41 OK) and
  `serve/test_qfn_machine_tuning.py` (9 OK), run one at a time.
- **Driver choice**: `saguaro/q1-p6-calibrate-driver` is **not merged** into this base (`git
  merge-base --is-ancestor` says NOT-MERGED; it lives on `saguaro/q1-int-p6a`), so the plan's fallback
  applies: **the current driver** — `tools/calibrate.py`, QFN's engine-family hardware-tuning driver
  (the PCIe share, the draft floor, the CPU workers, the prompt pipe), driven by `saguaro.py`'s
  `qfn_hardware_calibration`, `setup.py`'s `calibrate_config` and the tool's own `__main__`.

## What changed, per step

### Step 1 — the calibration driver writes the machine profile (`1d62b37db2`)

New `tools/machine_profile.py` (plain stdlib: `tomllib`, no serve/ or engine import, on the tools/
path `serve/server.py`, `saguaro.py` and `setup.py` already carry — `tools/settings_schema.py`'s
pattern):

- **Schema** (ARCH 4.2, versioned): `schema = 1`; `device = {key, name, driver_major, host_cpu}`;
  `made_by = {tool, date, build_stamp}`; `[[row]] family/quant/values/evidence`. `render()` is
  deterministic (rows sorted by (family, quant)); `write_profile()` is atomic (`.tmp` + `os.replace`)
  and a second calibration **replaces its own (family, quant) row** — an empty row REMOVES the old one
  (`write_profile`'s `replaces=` seam, `tools/machine_profile.py:362`) — keeping only the rows that
  pass the same guardrails and build stamp a load applies. An unreadable file is replaced with one line.
- **Per card set**: the device key is probed from `/sys/class/drm` alone — never `nvidia-smi`, never
  the cards (`drm_nvidia_cards`, `device_key` at `tools/machine_profile.py:145`/`:164`): one unique id
  `nv:1eb8`, the same id twice `nv:1eb8x2`, mixed sorted `nv:1eb8+2236`; no card visible (container,
  Windows, WSL2) → `unknown`, said once by the writer. The key's colons stay in the file and out of the
  file name (`profile_path`: `nv:1eb8` → `nv_1eb8.toml`, Windows filenames carry no colon). `var/` is
  git-ignored (`.gitignore`'s `/var/`), so profiles never enter git.
- **+ build stamp, and staleness by it** (the plan's rule: "a stale build stamp = ignored with one log
  line"; D-024's another-build clause): `made_by.build_stamp` is the calibrated engine's stamp, read
  through `tools/build_stamp.py`'s own reader (`stamp_of`, `tools/machine_profile.py:208` —
  `<target>.stamp` beside the binary, BLD-2). At the load, `validate_profile`
  (`tools/machine_profile.py:415`) ignores the file with **one line** when the stamp is not this
  engine's; where no stamp is readable here the profile's stamp is **not compared, with one line**
  (the p6 layer's shape for an undecidable validity input). Schema ≠ 1, a missing device key and a
  missing/unreadable file are each one line; a row naming a lossy key (DET-6) or a non-tuning field is
  rejected with one line, **the rest still applies** (D-024, ARCH 4.2).
- **Guardrails**: `CALIBRATABLE["qfn"] = (pcie_frac, spec_min_p, cpu_workers, prefill_pipe)` — the
  four exact-choice fields `tools/calibrate.py` sweeps; `LOSSY` names the Turbo keys a hand-written
  profile might carry. Evidence per entry (D-024): `solo` (the measured tok/s), `gain` (the chosen
  pair's speed over the product default, from the driver's own interleaved `confirm` re-measurement —
  none claimed when the pair IS the default), `date`, `build_stamp`.
- **Writer wired into the driver**: `tools/calibrate.py`'s `run()` (`tools/calibrate.py:124`, write at
  `:152`) calls `MP.write_machine_profile` after `measure()` — so `saguaro.py`'s
  `qfn_hardware_calibration`, `setup.py`'s `calibrate_config` and the tool's `__main__` all write it.
  `profile_dir=` is the tests' seam; a profile that cannot be written never fails a calibration (one
  line, the config's settings stay). A calibration that kept **no winner** removes the old row and
  creates no file when none exists ("the compiled defaults are already the fastest here").

### Step 2 — the engine reads it at load (`c303a6786c`)

`serve/qfn_engine.py` (the QFN engine driver — the file's own header says "This file is the source:
edit it directly"; its old generator `tools/saguaro/extract_qfn_engine.py` and
`engines/qfn/serve/server.py` **do not exist in this tree** — the generator was deleted by ancestor
`3b064de7d9`, per `e2586f74aa`'s record — so the brief's regenerate-the-engine step has no object
here, and the direct edit is the house way):

- The header appends `ROOT/tools` to `sys.path` beside `engines/qfn` (serve/server.py already carries
  it; the append makes the module load standalone — the tests) and imports `machine_profile`
  (`serve/qfn_engine.py:38` area).
- `engine_args` calls the new `machine_tuning_args` (`serve/qfn_engine.py:4114`, function at `:4117`)
  after `learned_profile_args` and **before** `repeatable_sanitize`, so the sanitize gate keeps the
  last word on the args handed to the engine.
- `machine_profile.tuning_args` (`tools/machine_profile.py`, the reader half) resolves at load:
  **compiled tuning row < machine profile < the config's own overrides** (CFG-4's order, the plan's
  three tiers). The compiled row is `machine_profile.COMPILED` — `tools/calibrate.py`'s `DEFAULTS`
  mirrored (setup's 0.5 draft floor; the engine's own PCIe share and worker count; prefill_pipe off).
  The override tier is what the config's args' flags and the environment already name (the engine's
  own env fallback `SAGUARO_PREFILL_PIPE` among them; `overrides_of`). Each value the profile sets is
  **said with its source**, D-024's load line (value, compiled value, date, gain):
  `[saguaro] tuning: pcie_frac=0.2 (compiled the engine's own; profile 2026-12-17, +8.1 %)`; a value
  a higher tier owns is said too (`(config; profile ... not applied)` / `(env; ...)`). The profile's
  values ride the **args channel** (the flags the engine reads) and are injected only where nothing
  higher names them. No profile file for this machine's card set: silent, args byte-identical (the
  uncalibrated machine is the common case). The row is matched on (family `qfn`, this config's quant —
  `quant_of`); another model's row is not applied.
- **Off switches**: `ignore_machine_profile` — `config/settings.toml`'s CFG-6 key (seeded by
  p2a-settings-toml), read from the config's own key or its `"settings"` block — says one line and
  runs the compiled defaults (the release gate's switch); the `--repeatable` mode is left alone (it
  pins what the profile would move — `--pcie-frac` beside it is an engine refusal, bl33 — and says its
  own lines), so `machine_tuning_args` passes `repeatable=repeatable_on(cfg)`.

### Step 3 — tests (`a57ffadf63`)

- `tools/test_machine_profile.py` — 41 tests: **schema round-trip** (render → tomllib, deterministic
  render, write → load, colon/file-name rule, value forms), **stale-stamp ignore** (mismatch → exactly
  one line naming both stamps; match usable; unreadable current stamp not compared with one line;
  wrong schema / no device key / missing file each one line; lossy and unknown-family rows rejected
  with the rest still applying), **precedence** (`resolve`'s three tiers, `overrides_of`'s flag-over-env
  and env reads, `tuning_args` end-to-end: injection with source lines, config-named and env-named
  values left alone, no file silent, other quant not applied, ignore switch, repeatable), the writer's
  rules (replace/keep/remove, no-winners-no-file, unreadable replaced, rejected row never survives a
  rewrite, settings mapping + lossy rejection lines, evidence gain), the device key on fake sysfs
  trees, and `stamp_of` through `build_stamp.py`'s reader on a fake build folder.
- `serve/test_qfn_machine_tuning.py` — 9 tests at the `engine_args` level: no file → byte-identical
  args and empty log; the profile's four values reach the args with their four source lines; a
  config-named flag wins (`(config; ...)`); `SAGUARO_PREFILL_PIPE` in the config's env wins
  (`(env; ...)`); a stale stamp → exactly one log line, no injection; both `ignore_machine_profile`
  forms → one line, compiled defaults; `--repeatable` untouched; another quant's row not applied.
  `machine_profile`'s `PROFILE_DIR`/`device_key`/`stamp_of` are patched module attributes; every file
  stays under `scratch/` (the house rule).
- Three test-driven fixes to the layer they pin (in the step 3 commit): `write_machine_profile` grew
  the `key=` seam; `rows_for_qfn` names a lossy key's bare form (`--turbo` → "turbo": lossy, DET-6);
  `write_profile`'s `replaces=` carries the (family, quant) a no-winner calibration removes.

## Tests run and results (CPU only, one module at a time)

| run | command | result |
|-----|---------|--------|
| step 3, module 1 | `/opt/llm/saguaro/.venv/bin/python -m unittest tools.test_machine_profile` | **41 tests, OK** |
| step 3, module 2 | `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_qfn_machine_tuning` | **9 tests, OK** |
| lint | `/opt/llm/saguaro/.venv/bin/python tools/check_env_ban.py` | **rc 0** — 3115 reads / 2262 pairs, unchanged from the base (the env names live in the `FIELDS` data table, read through a variable — the `gen_env_switch_table` shape; no new literal `SAGUARO_*` read, no allowlist change) |
| imports | `import calibrate, machine_profile` / `import saguaro, setup` | clean |
| compile | `py_compile` on the three touched modules | clean |

No other test module was run (the brief: only the plan's modules, one at a time). The two modules
above carry the plan's three named tests (schema round-trip, stale-stamp ignore, precedence
compiled < profile < env).

## GPU work owed to the manager (none run here)

1. **A real calibration on a card machine**: `./saguaro.sh --calibrate` (or `tools/calibrate.py`) on
   each card set — the measurement itself is card work; this run only proved the write path on
   recorded/stand-in inputs.
2. **The device key on card machines**: the sysfs key (`nv:<device-id>[xN]`) vs the card set the
   manager expects (the p6 layer's open item "device-key naming" is the same one here); on Windows
   there is no sysfs, so every profile keys on `unknown` — naming on Windows is owed.
3. **The stamp comparison against a real engine**: a calibrated engine's `build/<target>.stamp`
   record vs the profile's `made_by.build_stamp` on a built tree (here `stamp_of` was exercised
   through `build_stamp.py`'s reader on a fake folder only).
4. **An engine start with a live profile**: the load lines on a real QFN start (the `[saguaro]
   tuning:` lines beside the engine's own), and the engine honouring the injected flags.
5. **Re-calibration after a tree change**: the stale-stamp ignore on a real second build (the stamp
   moves with any engine-tree edit, so today's profiles go stale on the next build by design — see
   open questions).

## Open questions

1. **Build stamp vs the tuning ABI (S-16/D-039).** This plan's rule is the build stamp ("a stale
   build stamp = ignored with one log line"), which is D-024's original another-build clause; the
   spec's later amendment (CFG-6/S-16) keys validity on a `tuning_abi` hash — "generated with the
   tuning tables" — and records the build stamp for bug reports only. `tools/gen_tuning_table.py`
   deliberately mints no `kTuningAbi` today (the kernel registry and field definitions do not exist
   yet), so the ABI seam cannot bind yet. The layer isolates the decision in `validate_profile`: when
   the generator mints the constant, the check widens from the stamp to (ABI, driver major) with the
   stamp staying recorded — the p6 layer's `current_tuning_abi`/PENDING_ABI shape is the template.
   Until then a profile goes stale on every engine-tree edit (the stamp is a content hash of the
   engine's tree), which is safe (the compiled defaults win) but strict; Ken may want the ABI rule
   sooner, or a looser first cut.
2. **"The engine" = the serve layer's load, not the C++ binary.** The compiled tuning table
   (`include/saguaro/config/tuning_table_generated.hpp`) carries no tuning values and nothing reads
   it yet ("the resolver lands with P3"), so the plan's "after the compiled tuning row" is implemented
   against the row this tree actually has at load: `tools/calibrate.py`'s product `DEFAULTS` mirrored
   in `machine_profile.COMPILED`. When the C++ resolver (P3/P6) lands, the profile read may move
   there and `COMPILED` becomes the table's exact-arch rows.
3. **Only the qfn family.** `CALIBRATABLE` is a dict keyed by family; today only `qfn` (the current
   driver's fields). The other families' drivers (`calibrate_glm.py`, `calibrate_ds4_tp.py`,
   `calibrate_mm3_prefill.py`, the drafter A/B tools) keep their current config-args/env writes until
   the p6-calibrate-driver merge (or a follow-up) extends them — the p6 layer's family map
   (`ROW_FAMILY`, the drafter families writing no row) is the intended shape.
4. **The evidence gain is the pair's, not per-field.** One `gain` (the chosen (pcie_frac, spec_min_p)
   pair over the default pair, from the driver's confirm re-measurement) is attached to the row and
   shown on each of the row's lines; the workers/pipe fields have no separate gain in the driver's
   report. Per-field gains would need the driver to confirm each field separately (card time).
5. **`driver_major` is recorded, not checked.** The plan's validity rule is the build stamp; the
   device block carries the driver major (procfs probe) for bug reports and for the day S-16's rule
   binds. D-024's "another build/**driver**" is thus only half enforced today — flagged, per the
   plan's own wording.

## Rules checked

No GPU (no CUDA/HIP test binary, no engine binary, no `nvidia-smi` — the sysfs/procfs probes read
identity files only, and this host's cards were never touched); worktree containment (every path
relative; temp files and command output under `scratch/`; the shared `.git` metadata only through
git's own commands); test modules the plan names run one at a time; `serve/qfn_engine.py`'s
generator does not exist in this tree (disclosed above — the file's own header names it the source);
named-path commits, never `git add -A`; no `git stash`, no `cd`, no sub-agents, no questions asked;
no attribution lines; no test weakened (none of the base's tests were touched — the two modules are
new); `serve/qfn_engine.py`'s feature-OFF path unchanged (no profile file → byte-identical args,
empty log, pinned by the serve tests and the base's `test_qfn_pool_cores` pin shape).