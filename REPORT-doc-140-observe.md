# REPORT-doc-140-observe - user docs for what 1.4's P2 adds

Base: int-14b. Docs only; no code changed. No GPU used (nothing on this page needs one).

Three files written: `docs/MEMORY.md` (new), a matching section in `docs/SETTINGS.md`, and a matching section in
`docs/USING.md`. Every claim below names the file:line it comes from. Where a feature is described by a decision
but not yet wired into the code, that is stated.

## What was written

- `docs/MEMORY.md` - the memory ledger, the load-time table, `/metrics` per owner (every metric name, meaning,
  unit), the reconcile and leak warnings (exact log line), `settings.toml` (keys, validator messages), and
  `--plan` (how to run it, how to read fits / over-allocated / cannot-run).
- `docs/SETTINGS.md` - a pointer in the intro and a new section "The settings schema (`config/settings.toml`)".
- `docs/USING.md` - a feature bullet and a new section "Memory: what the engine holds".

## Claims in docs/MEMORY.md

### The memory ledger

- Every allocation carries a tag: owner, conversation id, device/NUMA node - `runtime/mem/include/saguaro/mem/types.hpp:48-53`.
- The owner set is fixed (11 owners) - `runtime/mem/include/saguaro/mem/types.hpp:29-42`.
- The owner table (weights, kv, experts, vision, scratch, blas_ws, graph_pool, comm, driver, pinned_staging, other)
  and each one's meaning - `runtime/mem/include/saguaro/mem/types.hpp:29-42`.
- Where the bytes live: `device`, `host_pageable`, `host_pinned`, `unified` - `runtime/mem/include/saguaro/mem/types.hpp:20`.
- Per device/host view: capacity, overheads, reserved, backed, overhead_rows, owners - `runtime/mem/include/saguaro/mem/types.hpp:107-118`.
- OwnerRow carries current and peak bytes - `runtime/mem/include/saguaro/mem/types.hpp:98-105`.
- The whole ledger at one instant is a `Table` - `runtime/mem/include/saguaro/mem/types.hpp:120-125`.
- The Ledger is header-only and observe-only (records, does not decide) - `runtime/mem/include/saguaro/mem/ledger.hpp:56`.

### The load-time table

- The named overheads (driver_context, blas_ws, graph_pool, comm, vision_tower, drafter) - `runtime/mem/include/saguaro/mem/load_overheads.hpp:32-40`.
- The meter reads free bytes before/after each step, clamped at zero - `runtime/mem/include/saguaro/mem/load_overheads.hpp:101-121`.
- The table it prints: one line per overhead (device, name, owner, MiB) and a total - `runtime/mem/include/saguaro/mem/load_overheads.hpp:126-143`.
- The server prints the ledger's owner x device table at load, once per start - `serve/mem_ledger.py:68-103`, called from `serve/server.py:12354`.
- An engine that reports nothing prints nothing; a print is never worth a start - `serve/mem_ledger.py:92-104`.

### /metrics per owner

- The engine reports its ledger as one `INFO mem=` line - `serve/mem_ledger.py:4-16`.
- Parsed into `{device: {owner: bytes}}` - `serve/mem_ledger.py:36-50`.
- The `/metrics` JSON `"mem"` section - `serve/mem_ledger.py:53-58`, wired at `serve/server.py:6664`.
- `saguaro_mem_bytes{device,owner}` - `serve/mem_ledger.py:61-65`, emitted at `serve/server.py:6792-6802`.
- `saguaro_reconcile_gap_bytes{dev}` - `runtime/mem/include/saguaro/mem/reconcile.hpp:211-214`.
- `saguaro_reconcile_host_gap_bytes` - `runtime/mem/include/saguaro/mem/reconcile.hpp:215-218`.
- `saguaro_reconcile_footprint_gap_bytes` - `runtime/mem/include/saguaro/mem/reconcile.hpp:219-222`.
- `saguaro_reconcile_over_bound` - `runtime/mem/include/saguaro/mem/reconcile.hpp:223`.
- `saguaro_reconcile_approximate` - `runtime/mem/include/saguaro/mem/reconcile.hpp:224`.
- Nothing appears on the web UI - `serve/mem_ledger.py:19-20`.
- Current state: dormant until the engine reports - `serve/mem_ledger.py:20-22`.

### The reconcile and leak warnings

- The reconciler compares the ledger against the platform's figures - `runtime/mem/include/saguaro/mem/reconcile.hpp:121-125`.
- It checks device views, the host (RSS), and the unified footprint - `runtime/mem/include/saguaro/mem/reconcile.hpp:141-192`.
- Bounds: 64 MiB per card, 256 MiB host - `runtime/mem/include/saguaro/mem/reconcile.hpp:128-132`.
- The exact `reconcile mismatch:` log line - `runtime/mem/include/saguaro/mem/reconcile.hpp:227-260`.
- The `top:` part names the three largest owner rows - `runtime/mem/include/saguaro/mem/reconcile.hpp:267-284`.
- `source=` and `approximate (warn only)` - `runtime/mem/include/saguaro/mem/reconcile.hpp:256-258`.
- The leak window is 30 minutes - `runtime/mem/include/saguaro/mem/reconcile.hpp:311`.
- A run is a stretch that grew at least once and never decreased; activity restarts it - `runtime/mem/include/saguaro/mem/reconcile.hpp:320-345`.
- A run spanning the window that grew and never decreased is a `LeakReport` - `runtime/mem/include/saguaro/mem/reconcile.hpp:347-362`.
- LeakReport fields (owner, start_bytes, last_bytes, grown_bytes, run_ms, grows) - `runtime/mem/include/saguaro/mem/reconcile.hpp:293-300`.
- There is no leak log-line formatter in the code (the caller logs) - `runtime/mem/include/saguaro/mem/reconcile.hpp:291-300`.

### settings.toml

- The schema is one entry per setting with type, default, range, rule id, doc - `config/settings.toml:1-21`.
- `force_config` - `config/settings.toml:25-30`.
- `memory_mode` - `config/settings.toml:32-38`.
- `ram_cap_mib` - `config/settings.toml:40-46`.
- `vram_cap_mib` - `config/settings.toml:48-55`.
- `full_context_conversations` - `config/settings.toml:57-64`.
- `ignore_machine_profile` - `config/settings.toml:66-71`.
- `turbo.available` - `config/settings.toml:79-84`.
- `turbo.level.drop` - `config/settings.toml:92-99`.
- `turbo.level.skip` - `config/settings.toml:101-107`.
- The validator reports every problem with the key's path and rule id - `tools/settings_schema.py:151-169`.
- Problem kinds (unknown, type, range, value) - `tools/settings_schema.py:48-59`.
- The unknown-key message - `tools/settings_schema.py:163-166`.
- The type messages - `tools/settings_schema.py:206-221`.
- The range messages - `tools/settings_schema.py:226-232`.
- The value/choices and sentinel messages - `tools/settings_schema.py:175-180`, `tools/settings_schema.py:222-225`.
- No key is silently dropped; `resolve()` refuses - `tools/settings_schema.py:11-12`, `tools/settings_schema.py:235-244`.
- The stop is the caller's - `tools/settings_schema.py:14-15`.
- The command-line form and exit codes - `tools/settings_schema.py:19-21`, `tools/settings_schema.py:303-324`.

### --plan

- `mem-plan --plan FILE [--json]` runs the pure planner without loading weights - `runtime/mem/src/plan_main.cpp:1-13`.
- Exit 0 valid / 1 invalid / 2 usage or parse error - `runtime/mem/src/plan_main.cpp:22-31`, `runtime/mem/src/plan_main.cpp:72-75`.
- Nothing is refused; the exit code is the printed verdict - `runtime/mem/src/plan_main.cpp:12-13`.
- The table it prints (guarantee, K/V pool, weights, experts, overheads, vision loan, need vs have, VERDICT) - `runtime/mem/include/saguaro/mem/planner.hpp:548-591`.
- The VERDICT line and the suggestions - `runtime/mem/include/saguaro/mem/planner.hpp:577-588`.
- The four production fixtures - `runtime/mem/src/plan_main.cpp:7-8`.
- `--json` is the machine-readable form P3's `--update` check reads - `runtime/mem/src/plan_main.cpp:29`, `runtime/mem/include/saguaro/mem/planner.hpp:593-599`.
- The three outcomes (fits / over-allocated / cannot-run) - `ref/DECISIONS-ken-p3.md` ("CHANGE (Ken 12-16...)" and "Refusal at load stays ONLY where the model physically cannot run").

## Claims in docs/SETTINGS.md

- The pointer in the intro to the settings schema and MEMORY.md - added text, no code claim.
- The keys table (same rows and file:line as MEMORY.md's settings.toml section) - `config/settings.toml:25-107`.
- Every key is config-file only - `config/settings.toml:12-13`, `tools/settings_schema.py:15-17`.
- The FORCED label and over-allocation flagging are P3 behaviour, not yet wired - `ref/DECISIONS-ken-p3.md`; `saguaro_forced` is not present in `serve/` (verified by grep).
- The validator's problem kinds and messages - `tools/settings_schema.py:48-59`, `tools/settings_schema.py:151-232`.
- `resolve()` refuses rather than dropping - `tools/settings_schema.py:235-244`.
- The command-line form and exit codes - `tools/settings_schema.py:303-324`.

## Claims in docs/USING.md

- The feature bullet (ledger, load table, /metrics, `--plan`, observation only) - points to `docs/MEMORY.md`.
- The section "Memory: what the engine holds" - a summary of MEMORY.md; every figure it names is sourced in MEMORY.md above.
- "Over-allocation is loaded and flagged, not refused; only a model that physically cannot run stops the load" - `ref/DECISIONS-ken-p3.md`.

## Notes on the current state (honesty)

- The memory ledger, the load-time overhead meter, the reconciler, the leak detector and the planner are all
  present and tested (CPU unit tests), but **no engine emits the `INFO mem=` report line yet** - verified by grep
  of `engines/`, `src/`, `runtime/` for `INFO mem` (no matches). So the `/metrics` `"mem"` section, the
  `saguaro_mem_bytes` samples and the load-time ledger table are dormant until an engine reports
  (`serve/mem_ledger.py:20-22`). The docs say this.
- `saguaro_forced` and the over-allocation flagging (context bar, Monitor notice) are **not implemented** -
  verified by grep of `serve/`, `runtime/`, `src/`, `engines/` for `saguaro_forced` / `over_allocated` (no
  matches). They exist only in `config/settings.toml`'s doc string and `ref/DECISIONS-ken-p3.md`. The docs say
  this.
- The reconcile log line and the leak `LeakReport` are exact from the code; the leak has no log-line formatter
  (the caller logs it) - `runtime/mem/include/saguaro/mem/reconcile.hpp:291-300`.

## Tests

Docs only; no code changed, so no new tests. The code being documented was built and its CPU unit tests run in the
prior integration step (int-14b): `mem_ledger_test`, `mem_overheads_test`, `mem_reconcile_test`,
`mem_planner_test`, `serve.test_mem_ledger`, `tools.test_settings_schema`, `tools.test_check_env_ban`,
`tools.test_raw_alloc_lint`, `tools.test_mem_route_mini` - all passing. No GPU tests are owed for this task.