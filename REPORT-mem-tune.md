# REPORT - mem-tune (Avalon BRIEF 3: the kernel memory tune + never-swap scope)

Plan: `PLAN-mem-tune.md` - port Avalon BRIEF 3 (`ref/REPORT-up-avalon.md` section 6): opt-in setup
`--tune-memory` writing the three vm sysctls to `/etc/sysctl.d/`, the never-swap systemd scope option in
`docs/SETUP.md`, the stall symptom in `docs/TROUBLESHOOTING.md`, `tools/test_setup_memlock.py` extended.
Credit Avalon (MIT). No card time - nothing here touched a GPU, an engine or `nvidia-smi`.

Avalon's files were already in the tree as `ref/README.md` (the tune's text at :225-230) and `ref/install.sh`
(the `AVALON_TUNE=1` block at :384-401, the never-swap launcher at :454-457) - nothing to attach.

## What changed

### Step 1 - `4a4c9a86fd` (saguaro.py, tools/test_setup_memlock.py, CHANGELOG.md)

- `saguaro.py`, beside the memlock functions (`memlock_soft_gib` / `memlock_tier_warn`):
  - `MEM_TUNE_FILE = /etc/sysctl.d/99-saguaro-mem.conf` and `MEM_TUNE_SYSCTLS` - the three settings Avalon
    measured (`ref/install.sh:385-387`): `vm.compaction_proactiveness=0`, `vm.watermark_boost_factor=0`,
    `vm.watermark_scale_factor=30`.
  - `mem_tune_current(sysdir)` - the current values read from `/proc/sys/vm` (an unreadable knob - an old kernel
    without it - reads as `None`); `mem_tune_missing(sysdir)` - the pairs whose value differs (unreadable counts
    as missing).
  - `mem_tune_check(write, sysdir)` - the setup half. Non-Linux/Windows: nothing. Nothing missing and no
    `--tune-memory`: nothing said. Missing without the flag: ONE warning naming the missing settings' wanted
    values, the stall it prevents, and `--tune-memory` - nothing is touched. With `--tune-memory`: the missing
    settings written once to `/etc/sysctl.d/99-saguaro-mem.conf` with sudo and the file applied
    (`printf '%s\n' ... > file && sysctl -q -p file` - the `AVALON_TUNE=1` shape); all set with the flag: an
    "already at the recommended values" line, no sudo run.
- `set_up_qfn` calls `mem_tune_check(bool(getattr(a, "tune_memory", False)))` right after
  `memlock_tier_warn(lay["resident_budget_gib"])` (saguaro.py:11650's call site) - the memlock half keeps the
  tier pinned, this keeps the kernel from moving the pages around it.
- The `--tune-memory` flag (store_true) beside `--ram-budget-gib`; help names the three settings, the file, the
  stalls and that a plain setup only warns.
- `tools/test_setup_memlock.py` gains the `MemTune` class (8 cases): over a fake `/proc/sys` in a tempdir with
  `warn`/`ok`/`run` patched - all-set silent; all-set + flag says already-set without sudo; missing warns once
  naming the wanted values and the flag (the set settings and this PC's current values kept out); the flag runs
  sudo with only the missing `key = wanted` lines and `sysctl -q -p` on the same file; unreadable counts as
  missing; Windows silent; the setup's call site pinned beside the memlock check by source; the flag pinned in
  the parser.
- `CHANGELOG.md`: a 1.3.10 (unreleased) bullet for `--tune-memory`, the stall it stops and Avalon's measurement.

### Step 2 - `50a88fe45f` (docs/SETUP.md, tools/test_setup_memlock.py)

- The "Running Saguaro as a systemd service" section gains a **Never-swap scope (optional)** bullet beside the
  memory-lock one: `systemd-run --user --scope -q -p MemorySwapMax=0 ./saguaro.sh --config ...` for a terminal
  start (no root needed - Avalon's launcher's shape, `ref/install.sh:457`), `MemorySwapMax=0` in a unit's
  `[Service]` for the service case; why (the kernel takes the page cache and other programs' idle memory instead
  of paging the expert RAM tier and the GPU's host buffers); Avalon (MIT) credited for the measurement (no GPU
  stall over 10 servers at 64, 32 and 16 GB beside its kernel memory tune); pointer to the `--tune-memory` half
  and TROUBLESHOOTING.md.
- `NeverSwapDocs` test case pins the option in the section (MemorySwapMax=0, systemd-run, --tune-memory).

### Step 3 - `a87dc9f777` (docs/TROUBLESHOOTING.md, tools/test_setup_memlock.py)

- A bullet beside the `ulimit -l` one: **multi-second GPU stalls mid-token on Linux (0.5-2.5 s freezes, no
  error, the answer carries on)** - the kernel's compaction moving the pages of the registered expert RAM tier,
  the driver stopping the GPU's queues until it remaps them. Both fixes with their commands: (1)
  `./saguaro.sh --setup --tune-memory` (the three sysctls, once, sudo; a plain setup only warns), (2) the
  never-swap scope. Avalon (MIT) credited with its measurement; SETUP.md linked for the unit case.
- `NeverSwapDocs` gains the troubleshooting case (the 0.5-2.5 s step, `--tune-memory`,
  `vm.watermark_scale_factor=30`, `MemorySwapMax=0`, the credit).

## Files

| File | Step | Commit |
|---|---|---|
| `saguaro.py` | 1 | `4a4c9a86fd` |
| `tools/test_setup_memlock.py` | 1, 2, 3 | `4a4c9a86fd`, `50a88fe45f`, `a87dc9f777` |
| `CHANGELOG.md` | 1 | `4a4c9a86fd` |
| `docs/SETUP.md` | 2 | `50a88fe45f` |
| `docs/TROUBLESHOOTING.md` | 3 | `a87dc9f777` |
| `REPORT-mem-tune.md` | report | this commit |

No engine code, no `serve/` file, no env switch: `gen_env_switch_table.py` had nothing to regenerate (no new
`SAGUARO_*` name - the tune is sysctls and a scope, not an engine switch).

## Tests run and their results

The plan's one named module, run once per step (each after its edit), `/opt/llm/saguaro/.venv/bin/python`:

| Run | Command | Result |
|---|---|---|
| step 1 | `python -m unittest tools.test_setup_memlock -v` | 17 tests OK (9 prior unchanged + 8 new MemTune) |
| step 2 | `python -m unittest tools.test_setup_memlock` | 18 tests OK |
| step 3 | `python -m unittest tools.test_setup_memlock` | 19 tests OK |

Also: `python -m py_compile saguaro.py` OK; `python saguaro.py --help` shows `--tune-memory` with its help.
No GPU test was run or needed (system config; no tokens move - the BRIEF's exactness note).

## GPU / manager-owed

None of this run's work needs a card. The BRIEF's one manager item stands:

1. **On mortar, a long-session look for the stall symptom with the tune on** (Avalon's measurement is the
   reference; reproduction is not guaranteed - the stalls are rare). Run `./saguaro.sh --setup --tune-memory`
   once (sudo writes `/etc/sysctl.d/99-saguaro-mem.conf`), verify with `sysctl vm.compaction_proactiveness
   vm.watermark_boost_factor vm.watermark_scale_factor` that 0 / 0 / 30 stuck, and watch a long session.

## Open questions

1. The tune runs in `set_up_qfn` only (beside that setup's memlock check, per the BRIEF's "beside the memlock
   check"). GLM / DS4 / MiniMax setups pin CPU lanes too but got no check - one line each if the manager wants
   the warning everywhere.
2. `--tune-memory` without `--setup` does nothing today (the flag rides the Qwen setup's fit step). A standalone
   "write the sysctls and exit" mode was not in the BRIEF; say the word if it is wanted.
3. `--check` does not report the tune (the BRIEF scoped it to setup; `--check` keeps its current lines).
4. The sudo write uses `printf '%s\n' '<body>'` - safe for these constant keys/values, but it is string-built
   shell; if the file path ever becomes configurable, switch to feeding stdin.