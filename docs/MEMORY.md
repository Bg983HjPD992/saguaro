# Memory: the ledger, the load table, /metrics, the warnings, settings and `--plan`

Back to the [README](../README.md). This page is about one thing: how Saguaro keeps track of the memory the model
uses, and how you can see it. Everything here is observation - nothing on this page changes what the model does or
stops a load. The numbers come from the code; each claim below names the file and line it comes from.

## The memory ledger

The engine keeps a **ledger**: a running record of every byte of memory it holds, tagged with *who* holds it and
*where* those bytes live. It is the single source of truth for "what is using memory right now".

Every allocation the ledger records carries a tag (`runtime/mem/include/saguaro/mem/types.hpp:48-53`):

- an **owner** - who holds the bytes;
- a **conversation id** - which conversation it belongs to, where one applies;
- a **device / NUMA node** - where the bytes sit.

The owner set is fixed (`runtime/mem/include/saguaro/mem/types.hpp:29-42`), so the per-owner counters are fixed
arrays that can be read without locking:

| owner | what it is |
|---|---|
| `weights` | model weights resident on this device/host |
| `kv` | conversation K/V (charged once, to the conversation) |
| `experts` | expert VRAM cache / RAM tier rows |
| `vision` | the vision tower's loan |
| `scratch` | step / read scratch buffers |
| `blas_ws` | cuBLAS / hipBLASLt workspaces |
| `graph_pool` | CUDA / HIP graph memory pools |
| `comm` | NCCL / RCCL buffers |
| `driver` | driver deltas around context creation |
| `pinned_staging` | pinned staging + host shadows |
| `other` | everything else (the drafter is charged here, told apart by name) |

Where the bytes live is one of four kinds (`runtime/mem/include/saguaro/mem/types.hpp:20`): `device`,
`host_pageable`, `host_pinned`, or `unified` (one pool counted once - Metal, AMD APUs).

For each device or host view the ledger keeps (`runtime/mem/include/saguaro/mem/types.hpp:107-118`):

- **capacity** - registered at load;
- **overheads** - the sum of the named fixed overheads (see below);
- **reserved** - reserved (VA / planned) bytes;
- **backed** - physically backed bytes;
- **overhead_rows** - the named overheads, one row each;
- **owners** - one row per non-zero owner, each with **current** and **peak** bytes
  (`runtime/mem/include/saguaro/mem/types.hpp:98-105`).

The whole ledger at one instant is a `Table`: one view per registered (where, dev/node), plus the totals
(`runtime/mem/include/saguaro/mem/types.hpp:120-125`). The Ledger itself is header-only and observe-only in this
phase - it records, it does not decide (`runtime/mem/include/saguaro/mem/ledger.hpp:56`).

## The load-time table

At load the engine measures its **named overheads** - the fixed costs that are not the model itself - and prints a
table. Each overhead is one load step, measured as the free-memory delta around it (`runtime/mem/include/saguaro/mem/load_overheads.hpp:32-40`):

| overhead | what it measures |
|---|---|
| `driver_context` | the CUDA / HIP context creation delta |
| `blas_ws` | the cuBLAS / hipBLASLt workspaces |
| `graph_pool` | the CUDA / HIP graph memory pools |
| `comm` | the NCCL / RCCL buffers |
| `vision_tower` | the vision tower's runtime |
| `drafter` | the drafter model |

The meter reads the device's free bytes before and after each step and records the delta, clamped at zero (free
bytes that *grew* are another process releasing memory, not our overhead)
(`runtime/mem/include/saguaro/mem/load_overheads.hpp:101-121`). The table it prints is one line per measured
overhead - device, name, owner, MiB - and a total (`runtime/mem/include/saguaro/mem/load_overheads.hpp:126-143`).

The server also prints the ledger's own table at load, once per engine start: the owner x device table in MiB,
with `-` where a device holds nothing of that owner
(`serve/mem_ledger.py:68-103`, called from `serve/server.py:12354`). An engine that reports nothing prints nothing,
and a print is never worth a start (`serve/mem_ledger.py:92-104`).

## /metrics per owner

The engine reports its ledger on stdout as one `INFO mem=` line, which the server parses into a table of
`{device: {owner: bytes}}` (`serve/mem_ledger.py:4-16`, `serve/mem_ledger.py:36-50`). Those figures go to two
places.

**The `/metrics` JSON** carries a `"mem"` section - the parsed table, or `null` when the engine has not reported
(`serve/mem_ledger.py:53-58`, wired at `serve/server.py:6664`).

**`/metrics/prometheus`** carries one sample per owner per device, `saguaro_mem_bytes{device,owner}`
(`serve/mem_ledger.py:61-65`, emitted at `serve/server.py:6792-6802`). The full list of memory metric names, with
meaning and unit:

| metric | meaning | unit | source |
|---|---|---|---|
| `saguaro_mem_bytes{device,owner}` | bytes the ledger holds for an owner on a device (the load line's table, in bytes) | bytes | `serve/mem_ledger.py:61-65` |
| `saguaro_reconcile_gap_bytes{dev}` | the reconcile gap for a device view (platform figure minus ledger figure) | bytes | `runtime/mem/include/saguaro/mem/reconcile.hpp:211-214` |
| `saguaro_reconcile_host_gap_bytes` | the reconcile gap for the host (RSS minus the ledger's host kinds) | bytes | `runtime/mem/include/saguaro/mem/reconcile.hpp:215-218` |
| `saguaro_reconcile_footprint_gap_bytes` | the reconcile gap for the unified platform's whole-process footprint | bytes | `runtime/mem/include/saguaro/mem/reconcile.hpp:219-222` |
| `saguaro_reconcile_over_bound` | 1 when any mismatch is over its bound, 0 otherwise | 0/1 | `runtime/mem/include/saguaro/mem/reconcile.hpp:223` |
| `saguaro_reconcile_approximate` | 1 when the platform figure is approximate, 0 otherwise | 0/1 | `runtime/mem/include/saguaro/mem/reconcile.hpp:224` |

Nothing appears on the web UI - the page stays clean (`serve/mem_ledger.py:19-20`).

**Current state:** the reporting side is in place, but the figures appear only once the engine reports its ledger.
An engine that says nothing - every build before the ledger's - yields `null` everywhere; the feature is dormant
until the engine reports (`serve/mem_ledger.py:20-22`).

## The reconcile and leak warnings

The **reconciler** compares the ledger's figures against the platform's own figures - the OS's view of the
process's memory use (`runtime/mem/include/saguaro/mem/reconcile.hpp:121-125`). It checks three things:

- each **device view**: backed + named overheads vs the platform's figure for the card;
- the **host**: RSS vs the ledger's host kinds;
- the **unified platform's one figure** (Apple's `task_vm_info.phys_footprint`) vs the whole ledger
  (`runtime/mem/include/saguaro/mem/reconcile.hpp:141-192`).

A mismatch is **over bound** when its magnitude exceeds the bound: 64 MiB per card and 256 MiB for the host by
default (`runtime/mem/include/saguaro/mem/reconcile.hpp:128-132`). When any view is over bound, the reconciler
builds one human log line (`runtime/mem/include/saguaro/mem/reconcile.hpp:227-260`). Its exact shape:

```
reconcile mismatch: dev=<n> gap=<gap> MiB (ledger=<ledger> MiB platform=<platform> MiB bound=<bound> MiB) top: <owner>=<MiB> MiB ... host gap=<gap> MiB (ledger=... MiB platform=... MiB bound=... MiB) pinned=<MiB> MiB footprint gap=<gap> MiB (ledger=... MiB platform=... MiB bound=... MiB) source=<source> approximate (warn only)
```

The `top:` part names the three largest owner rows of an over-bound view
(`runtime/mem/include/saguaro/mem/reconcile.hpp:267-284`); `source=` names where the platform figure came from;
`approximate (warn only)` is appended when the platform figure is approximate
(`runtime/mem/include/saguaro/mem/reconcile.hpp:256-258`).

The **leak detector** watches each owner's bytes over a window - 30 minutes by default
(`runtime/mem/include/saguaro/mem/reconcile.hpp:311`). An owner's run is a stretch of samples that grew at least
once and never decreased; activity explains growth, so a run restarts at the next idle sample
(`runtime/mem/include/saguaro/mem/reconcile.hpp:320-345`). A run that spans the window, grew at least once and
never decreased is reported as a `LeakReport` (`runtime/mem/include/saguaro/mem/reconcile.hpp:347-362`), carrying
(`runtime/mem/include/saguaro/mem/reconcile.hpp:293-300`):

- `owner` - which owner;
- `start_bytes` - the bytes at the run's start;
- `last_bytes` - the bytes now;
- `grown_bytes` - `last - start`;
- `run_ms` - how long the run has spanned;
- `grows` - how many of its samples grew.

The leak report is a struct the caller logs; there is no log-line formatter for it in the code
(`runtime/mem/include/saguaro/mem/reconcile.hpp:291-300`).

## settings.toml

`config/settings.toml` is the user-settings schema: one entry per user setting, each with its type, default,
range, the rule id it serves and a one-line doc (`config/settings.toml:1-21`). The keys seeded here:

| key | type | default | what it does |
|---|---|---|---|
| `force_config` | bool | `false` | accept a config CTX-3 rejects, or one inside the reserve; the load runs shared, labelled FORCED (`config/settings.toml:25-30`) |
| `memory_mode` | string (`shared`/`dedicated`) | `shared` | shared: the box runs other things and memory is given back under pressure; dedicated: only the LLM runs here (`config/settings.toml:32-38`) |
| `ram_cap_mib` | int | `0` | cap on the host RAM the planner may use, in MiB; 0 = no cap (`config/settings.toml:40-46`) |
| `vram_cap_mib` | array of int | `[]` | per-GPU caps on the VRAM the planner may use, in MiB; 0 or absent = no cap (`config/settings.toml:48-55`) |
| `full_context_conversations` | int (sentinel `parallel`) | `parallel` | how many conversations get a full-context guarantee (`config/settings.toml:57-64`) |
| `ignore_machine_profile` | bool | `false` | ignore the machine tuning profile and run the compiled defaults (`config/settings.toml:66-71`) |
| `turbo.available` | bool | `false` | the model config makes Turbo available (`config/settings.toml:79-84`) |
| `turbo.level.drop` | int (0..9) | `0` | drop the N lowest router weights per token; 0 = exact (`config/settings.toml:92-99`) |
| `turbo.level.skip` | string (`off`/`ssd`/`ram`) | `off` | skip experts read from SSD or not resident in VRAM (`config/settings.toml:101-107`) |

The validator (`tools/settings_schema.py`) loads this schema and a config's `"settings"` block and reports every
problem with the key's dotted path and the rule id the schema gives it (`tools/settings_schema.py:151-169`). The
problem kinds (`tools/settings_schema.py:48-59`):

- **unknown** - a key the schema does not name, at any depth: `unknown setting - not in config/settings.toml
  (CFG-1: an unknown key stops the load)` (`tools/settings_schema.py:163-166`);
- **type** - e.g. `expected a bool, got str` (`tools/settings_schema.py:206-221`);
- **range** - e.g. `expected at least 0, got -1` / `expected at most 9, got 12`
  (`tools/settings_schema.py:226-232`);
- **value** - e.g. `expected one of ['shared', 'dedicated'], got 'turbo'`, or a sentinel mismatch
  (`tools/settings_schema.py:175-180`, `tools/settings_schema.py:222-225`).

No key is ever silently dropped: `validate()` reports every key it cannot accept, and `resolve()` refuses
(`SettingsError`, carrying the problems) rather than resolving settings it did not validate
(`tools/settings_schema.py:11-12`, `tools/settings_schema.py:235-244`). The stop is the caller's - config validity
at load stops, setup offers the suggestion (`tools/settings_schema.py:14-15`). From the command line:

```
python3 tools/settings_schema.py <config.json> ...   # exit 1 on problems, 2 on a schema/read error
```

(`tools/settings_schema.py:19-21`, `tools/settings_schema.py:303-324`.)

## `--plan`: does this model fit?

`mem-plan --plan FILE [--json]` runs the pure planner on a machine-facts + config fixture, without loading weights
(`runtime/mem/src/plan_main.cpp:1-13`). It prints the plan table - the verdict, the numbers per pool, need vs have
per device/node/kind, and when invalid the shortfall and the suggestions - and exits **0 valid / 1 invalid / 2
usage or parse error** (`runtime/mem/src/plan_main.cpp:22-31`, `runtime/mem/src/plan_main.cpp:72-75`). Nothing is
refused: the exit code is the printed verdict, not a refusal of anything (`runtime/mem/src/plan_main.cpp:12-13`).

The table it prints (`runtime/mem/include/saguaro/mem/planner.hpp:548-591`):

- the **guarantee** - G conversations x context;
- the **K/V pool** at full context x conversations (pinned host, VRAM window);
- **weights must-stay**, **experts** (VRAM / pinned RAM / SSD), **overheads**, and the **vision loan** where one
  applies;
- per device and per node: **need vs have**, each marked `ok` or `SHORT <amount>`;
- the **VERDICT**: `valid`, or `invalid - short <amount> (largest term: <term>)` with the suggestions: the largest
  G at this context, the largest context at this G, and the nearest pair whose product fits
  (`runtime/mem/include/saguaro/mem/planner.hpp:577-588`).

**How to read the three outcomes.** The verdict is `valid` or `invalid`; what happens next is decided by whether the
model can still physically run, not by the verdict alone (Ken 12-16, `ref/DECISIONS-ken-p3.md`):

- **fits** - `VERDICT: valid`, exit 0. Every device and node has enough; the model loads as configured.
- **over-allocated** - the plan is `invalid` because a cap or the reserve leaves less than the model wants, but the
  model can still physically run. 1.4 does **not** refuse it at load: it loads, warns, and flags it - the context
  bar's red segment, a red notice at the top of the Monitor page with the numbers, and the load-time warning line /
  `/metrics` / `/health` (`ref/DECISIONS-ken-p3.md`, "CHANGE (Ken 12-16...)"). The planner reports the shortfall and
  the suggestions so you can see what is tight. (The flagging is the P3 behaviour this decision sets; the `--plan`
  report itself is what you read today.)
- **cannot-run** - the model physically cannot run on this machine: the weights plus the minimum working set do not
  fit. This is the only case the load stops on (`ref/DECISIONS-ken-p3.md`, "Refusal at load stays ONLY where the
  model physically cannot run").

The four production fixtures live in `tests/fixtures/mem_planner/` (`runtime/mem/src/plan_main.cpp:7-8`). Run one:

```
mem-plan --plan tests/fixtures/mem_planner/mangonel.txt
```

`--json` gives the machine-readable form, which P3's `--update` check reads (`runtime/mem/src/plan_main.cpp:29`,
`runtime/mem/include/saguaro/mem/planner.hpp:593-599`).