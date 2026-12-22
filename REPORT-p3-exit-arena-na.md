# REPORT-p3-exit-arena-na - the P3 exit's g3-metrics on an arena-off engine (D-061)

Plan: `PLAN-p3-exit-arena-na.md`.  Base `saguaro/q1-int-14u` (`712723e10`), branch-local.  Tools only, CPU
only: no GPU was touched, run or built-into-a-run.

## What the plan asked, and what changed

**The bug.** `tools/p3_exit.py`'s `METRIC_REQUIRED` (`tools/p3_exit.py:189`) makes
`saguaro_grow_stall_total`, `saguaro_step_host_seconds_decode` and `saguaro_step_host_seconds_prefill`
required reads of the beta's `/metrics`.  The engine emits all three only with the host K/V arena on:
`engines/qfn/src/program/generate.cpp:18365` sets `const bool pregrow_wired = strata::core::host_arena_on();`
and every one of the three facts is inside `if (pregrow_wired)` (`:18596`, `:18597`, `:18606`).  The arena is
OFF by default (`engines/qfn/src/core/layer.cpp:1348`, `host_arena_on()`: `SAGUARO_KV_HOST_ARENA` whose first
character is `1`, or dedicated memory mode), so on a 1.4.0 default install the check FAILed - and its FAIL
stopped every check after it.

### 1. A signal the engine reports (the plan's "prefer one the engine already reports; quote it")

Nothing in the tree reported the arena's state before this change - not `/health`
(`serve/server.py:11440`'s `health()`: status, model, elapsed, progress, stamp, no memory facts), not
`/metrics`' engine section (`serve/metrics.py:582`: the engine's INFO facts verbatim, minus `mem`), not the
ledger (`serve/mem_ledger.py`: bytes per owner, no arena row), and no engine log line says it either.  So the
signal is now reported, one line at the exact place the metrics are gated on:

* `engines/qfn/src/program/generate.cpp:18372` - beside `pregrow_wired`, at serve setup:
  `strata::platform::protocol_printf("INFO kv_host_arena=%d\n", pregrow_wired ? 1 : 0);`

  It rides the folding the server already does - an engine's INFO facts land in `/metrics`' engine section
  verbatim (`serve/server.py:12328`'s `_VlenLines` for the shared server, `serve/qfn_engine.py:1492`'s pump
  for the standalone one) - so the check reads `engine.kv_host_arena` off the install's own `/metrics`.  No
  server change, and `serve/qfn_engine.py` was not touched (no `tools/saguaro/extract_qfn_engine.py` run
  needed).

### 2. `tools/p3_exit.py`: arena-off is NOT-APPLICABLE, never a FAIL

* `arena_off(body, arena)` (`:747`) decides, strongest signal first:
  1. the engine's own report - `/metrics`' `engine.kv_host_arena`: `0` -> off, `1` -> on;
  2. the step facts' PRESENCE - they exist only inside `if (pregrow_wired)`, so their being in the body proves
     the arena is on whatever any other signal says (this is what keeps an arena-on install's missing report a
     FAIL, as today);
  3. the install's config - both arms of `host_arena_on()` false: no `env.SAGUARO_KV_HOST_ARENA=1` and no
     `settings.memory_mode: "dedicated"`; the config is named in the reason;
  4. nothing to read -> `(False, "")`: today's hard rule stands.  A check can never turn into a silent N/A
     for want of a signal (the `--metrics-url` path, an unreadable config, a probe that could not run).
* `parse_arena(out)` (`:732`) reads the facts off the check's output; `_arena_probe()` (`:279`) + the
  `ARENA_PROBE_PY` constant (`:170`) are the check script's own one-line JSON probe off `$CFG` - the very
  config the server starts the engine from.  A config that cannot be read or is not an object prints
  `{"error": ...}` and is NEVER read as "off".
* The row's verdict is `N/A` with the reason `"the host K/V arena is off (1.4.0 default, D-061) - <the
  signal>"`, plus the body and the facts for audit; `host_verdict()` (`:850`) counts `N/A` as decided, not
  skipped, so an arena-off install's exit still PASSes - and the run goes on to `g4`, `step-overhead` and the
  rest.  Arena-on keeps `metrics_verdict()` byte for byte.

### 3. A FAIL no longer stops the independent checks

`checks_for()` now carries the graph (`:600`, `:660`) and `run_host()` skips only the dependants (`:916`):

| check | depends on | why |
|---|---|---|
| `gs` | - | it is first; it proves the tree is clean and of this build |
| `gm`, `g1`, `g3`, `g3-metrics`, `g4`, `g4-saves`, `g4-smoke`, `step-overhead`, `mu1-reconcile`, `arena-regrow` | `gs` | every number under GS comes from the same install's build and engine - a dirty or foreign tree voids them all |
| (no other edge) | - | a speed FAIL says nothing about the behaviour steps, a missing `/metrics` fact nothing about the card's ctest seat, a Mac scenario nothing about the Linux gates |

So one run of the exit records every check that could run; only a `gs` FAIL still records the rest NOT-RUN
(`"<name> FAILed and this check depends on it - not reached"`).

## Files

* `engines/qfn/src/program/generate.cpp` - the `INFO kv_host_arena=` line at serve setup (+ its comment).
* `tools/p3_exit.py` - `ARENA_MARK` / `ARENA_KEY` / `ARENA_SWITCH` / `ARENA_NA` / `ARENA_PROBE_PY`,
  `_arena_probe()`, `parse_arena()`, `arena_off()`, the `N/A` row in `run_host()`, the dependency graph in
  `checks_for()`, `host_verdict()`'s `N/A`, and the module docstring's g3-metrics paragraph + exit codes.
* `tools/test_p3_exit.py` - the new `ArenaNotApplicable` class, the rewritten `RunHost` fail tests, the two
  new `MetricsEndpoint` tests, `host_verdict`'s N/A test, the graph test, and the module docstring's list.

Commits: `ee9aab037` (the engine's line), `72298ff39` (the tool), `f6d122900` (the tests), `6f2954897`
(the probe's source as a named constant).

## Tests run (CPU only) and their results

| command | result |
|---|---|
| `/opt/llm/saguaro/.venv/bin/python -m unittest tools.test_p3_exit` | **84 tests, OK** (11.5 s) - the plan's tools suite for p3_exit |
| `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` | **clean**: "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6 of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" (`scratch/hip-syntax.log`) |
| `python3 tools/check_bash32.py` | clean (the 17 card scripts; the generated check scripts are `bash -n`-checked by the test module itself) |
| `python3 tools/p3_exit.py --table`, `python3 tools/p3_exit.py <host> --dry-run` | as before; the g3-metrics script's new probe block parses under `bash -n` |

New / rewritten tests: `ArenaNotApplicable` (7 tests: the four signals, a report that is not 0/1, the facts'
presence, the config's two arms, `parse_arena`, and the probe's own source run against a fake config - a
missing file and a non-object both answer `error`, never "off"); `RunHost.test_a_fail_stops_only_the_checks_that_depend_on_it`,
`test_a_gs_fail_voids_every_number_below_it`, `test_an_arena_off_engine_makes_g3_metrics_not_applicable`,
`test_the_engine_s_own_report_of_an_off_arena_is_enough`,
`test_an_arena_off_engine_with_no_signal_at_all_still_fails`; `VerdictsAndRecord.test_an_n_a_check_is_decided_not_skipped`;
`CheckTable.test_the_dependency_graph_is_gs_and_nothing_else`; `MetricsEndpoint.test_an_arena_off_install_reads_not_applicable_end_to_end`
and `test_the_check_reads_the_configs_arms_when_the_engine_says_nothing` (the fake endpoint serves an
arena-off body; the same body with `SAGUARO_KV_HOST_ARENA=1` in the config still FAILs on the missing facts).

## Left to the manager (nothing here runs a GPU)

* `python tools/p3_exit.py <mangonel|mortar|paul|mac> --g3-baseline <tag>` on each card box - the whole exit,
  including the model-loading steps (GM, G1, G3, G4, g4-saves, g4-smoke) and the timing guard.
* The `step-overhead` ctest seat (`ctest -R '^step_overhead$'` in the install's own Release engine build).
* The Mac's `mu1-reconcile` and `arena-regrow` scenarios.
* A rebuild + reload of each beta install so the engine carries `INFO kv_host_arena=` (until then the
  config's arms decide; see open questions).
* An arena-ON run (`SAGUARO_KV_HOST_ARENA=1`) to see the hard rule fire on a real engine - the A/B the
  manager's CB1 G3 rows name.
* The engine's own GPU-parity and device tests (unchanged by this work; the HIP syntax check covers the
  compile).

## Open questions

1. **`plans/arch-next/DECISIONS.md` is not in this tree.**  The plan cites D-061 there; there is no `plans/`
   folder and no `DECISIONS.md` anywhere in the worktree (`find` over the tree, excluding `third_party/`).
   The reason string quotes "D-061" as the plan words it, so the exit's output names the decision even though
   this checkout cannot show its text.
2. **The config fallback can be wrong in one way.**  `host_arena_on()` reads the ENGINE's environment, which
   is the server's environment plus the config's `env` (`serve/server.py:4048`).  An operator who exported
   `SAGUARO_KV_HOST_ARENA=1` in the server's shell without putting it in the config would be read as "off"
   by an engine that does not report `kv_host_arena` yet.  The engine's own report removes that for any
   build from `ee9aab037` on; until the betas are rebuilt, the config is the only signal there is.  (The
   opposite error - a false PASS - is not possible: signal 2 keeps a real arena-on install's missing facts a
   FAIL.)
3. **`N/A` counts toward the host's PASS.**  A run of `--only g3-metrics` on an arena-off install exits 0
   with nothing measured; the row says `N/A` with the reason and the table shows it.  If the manager would
   rather see INCOMPLETE for "the exit measured nothing at all", that is a one-line change in
   `host_verdict()`.
4. **Should the P3 exit ever run arena-ON by default?**  Today the exit reads whatever the install runs.  The
   three facts are only meaningful with the arena on, so an exit that is meant to prove PERF-9's growth rule
   may want `SAGUARO_KV_HOST_ARENA=1` named explicitly (and the arena-off install then reports N/A) - the
   manager's call, not this plan's.
5. **The prefill class.**  `metrics_verdict`'s note about `saguaro_step_host_seconds_prefill` staying 0 until
   the reader's step is bracketed (generate.cpp's own comment) is unchanged by this work; the arena-off N/A
   now hides that note on a default install, as it hides the other two.