# REPORT - gate-longctx-capacity

Plan: PLAN-gate-longctx-capacity.md. Base: saguaro/q1-rel-1313 (d878a3387, 1.3.13-rc2). Tools only, no card
time. Branches (both pushed to the `saguaro` remote):

- `saguaro/q1-gate-longctx-capacity` - the three plan items, one commit each (a53d8ee6f item 1, dd44bc219
  item 2, bd9d4368e item 3) + this report
- `saguaro/q1-gate-longctx-capacity-14` - the same change ported to the 1.4 tree's release_gate.py, base
  int-14n (5d6c5fccc), as one second commit (e4456a30c)

## What changed

The gate's long-ctx step could hand Paul's box a config it cannot hold: the engine's load-time guarantee
check reads MemAvailable at LOAD and does not count the processes that grow after it (Paul's own 9B
llama-server beside the engine), so the configured 262144 was called guaranteed and grow-ctx OOM-killed
the engine (24.7 GB anon on his 31 GB box, ref/paul-1-262k-oom.out); and the pair item grew two
131072-token conversations on a 196608 config that the P40's fixed 580 MiB slot budget cannot hold -
40 refusals (ref/paul.out).

### Item 1 - derive_longctx_config reads the host (tools/release_gate.py, commit a53d8ee6f)

- `host_kv_per_cell(text)`: the engine's printed per-cell host K/V cost in bytes - the KV streaming
  line's whole-context reserve ("if every one were full" when the copies are elastic, the pinned figure
  otherwise; generate.cpp:7707's own words) over its `--max-context`, rounded up (the engine's own
  per_cell rule, kv_ctx_guarantee.hpp). Last line wins; None when the log carries no such line.
- `derive_overalloc(args, parallel, advice, memavail_kib=None, kv_per_cell=None)`: a second bound beside
  the engine's load-time warning - MemAvailable less `LONGCTX_HOST_MARGIN_GIB` (4, the engine's own
  kCtxHeadroomBytes) against that per-cell cost - and `bound` names which bound won ("engine warning" /
  "host RAM" / both when they tie). The host bound applies even with no engine warning (Paul's case).
- `derive_longctx_config(cfg, log, out, memavail_kib=None)` returns `(path, bound)` - `(None, "none")`
  when nothing binds.
- The generated long-ctx step reads `/proc/meminfo`'s MemAvailable once at the step's start (the
  prod-clear above has stopped production) and the log says which bound won - "none" included
  ("the long-ctx step runs the config $CFG as given (the derivation's bound: none - ...)").
- The 1.4 port does the same inside the per-engine loop (one reading at the step's start, derivation and
  bound named per engine, `longctx-derived-$ENGINE.json` per engine).

### Item 2 - the pair item sizes itself to what the box backs (tools/release_gate.py + tools/qwen4/long_ctx_check.py, commit dd44bc219)

- `slot_budget_figures(text)`: the slot budget's and the expert cache's give-way room's MiB from the
  engine's guaranteed-context line (generate.cpp:17360's words; last line wins).
- `slot_budget_room(guaranteed, budget_mib, givable_mib)`: the cells the slot budget ALONE backs -
  `guaranteed * budget / (budget + give-way)` - the give-way room left out because on a card whose
  expert cache is not in VMM (a P40: the give path is off) it never arrives.
- `pair_goal(pair_tokens, guaranteed, budget_mib, givable_mib)` -> `(each, why)`:
  `min(pair_tokens, guaranteed / 2, slot_budget_room)`; the plan's figure stands when the engine printed
  no guaranteed-context line (the caller still clamps to the config's context, as before).
- `LONGCTX_PAIR_FLOOR = 65536`: long_ctx_check sizes `goal_pair` from those (clamped to the config's
  context), the log names the size ("NOTE the pair's conversations are ~N tokens each (...)"), and a
  pair below the floor is `SKIP pair: ... - skipped, not failed` - not appended to the results, so it
  cannot fail the build.
- Paul's fixture: 196608 guaranteed with a 580 MiB budget and no give-way -> 98304 each (runs, above the
  floor); a 100000/100 budget -> 50000 each -> SKIP.

### Item 3 - Ken's rule (12-17): the smaller valid config is named in the gate output (commit bd9d4368e)

- The gate's step echo already named both configs; it now also names the bound that won (item 1).
- long_ctx_check's own output names the config it proves - the gate's derived VALID one when the host's
  config was over-allocated: "config file: <path>" in the step's first lines, `config:` in the dry-run
  plan, and `config: <path>` in the final "long-ctx: PASS/FAIL" verdict line.

## Files

- tools/release_gate.py (items 1-3; the 1.4 port too)
- tools/qwen4/long_ctx_check.py (items 2-3; the 1.4 port too)
- tools/test_release_gate.py (HostRamBound, PairSizing, KenRuleNamedConfig + the DerivedConfig updates;
  the 1.4 port too)

## Tests run and results

The plan names one test module; it was run one at a time, on each branch:

- `python -m unittest tools.test_release_gate` on `saguaro/q1-gate-longctx-capacity`: 182 tests, OK
  (includes the generated scripts' `bash -n` syntax checks).
- `python -m unittest tools.test_release_gate` on `saguaro/q1-gate-longctx-capacity-14`: 202 tests, OK.
- Dry runs of tools/qwen4/long_ctx_check.py (--dry-run, no HTTP, no server) on both branches: OK.
- Paul's two cases as fixtures: ref/paul-1-262k-oom.out (item 1's HostRamBound - the KV streaming line,
  no warning, 12 GiB MemAvailable -> 87381 cells, bound "host RAM") and ref/paul.out (item 2's
  PairSizing - the 196608/580 MiB line -> 98304 each).

No GPU was touched: no CUDA/HIP build, no engine, no nvidia-smi.

## GPU tests left to the manager (none run here)

- The long-ctx gate step on Paul's box (the plan's own target): the derivation against his real engine
  log - host_kv_per_cell and the bound naming over the lines his engine actually prints - and the pair
  item's sizing/SKIP on the P40's fixed 580 MiB slot budget.
- The same on one more host (mangonel/mortar) to see the "none" branch on a box that holds its config.

## Open questions

- The parses are pinned against generate.cpp's current format strings (KV streaming at :7707, the
  guaranteed-context/slot-budget line at :17360), not against real gate-run logs; a wording drift on the
  engine side drops a bound silently (the derivation then has one bound fewer, never a wrong one - the
  figures are only added when their words are there).
- Item 2's third term is implemented literally per the plan ("slot budget room", no further /2): the
  two-at-once split is the guaranteed/2 term, and slot_budget_room is the room that exists when the
  give-way cannot be counted on. If Ken meant the budget's room halved as well, it is one `// 2` in
  pair_goal and one fixture number.
- The host bound's margin is the engine's own 4 GiB headroom (kv_ctx_guarantee.hpp); the plan said
  "minus a margin" without naming the figure. It is a named constant (LONGCTX_HOST_MARGIN_GIB).
- The host bound mirrors the engine's guarantee arithmetic (per-cell over the load-time session set, no
  further parallel division - kv_ctx_guarantee.hpp's guarantee_ctx_at_load), while the engine-warning
  bound keeps its existing split over parallel (pinned since gate-tool-fixes-1311); a pair run is
  bounded by the engine-warning/pair paths as before.