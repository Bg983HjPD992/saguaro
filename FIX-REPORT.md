# FIX-REPORT-monitor-unified-advice (1.3.11)

Fixes for REVIEW-RESULT.md (verdict FIX-FIRST, review of 2b17107757..54e71e0c24) against
PLAN-monitor-unified-advice.md incl. its binding UPDATE 1 (ref/mac-note-1448.md). Every FIX-FIRST
finding (Critical 1-3, items 7-10 of the review's checklist) and both nits are addressed below;
the one Medium finding is fixed too (it was cheap once the engine's report existed).

## Finding -> what changed (or why not)

### Critical 1 - the change did what UPDATE 1 forbids: it DROPPED the restart advice on unified memory
FIXED (commit 9321d75f08, serve/web/monitor.js). gpuAdvice() no longer returns "" for unified cards.
The new pure `unifiedAdvice(eng)` prints the corrected advice whenever the engine reports its own
unified-memory figures (Critical 2), so the advice stands with its figure right, as UPDATE 1 demands
("do not drop the advice on unified memory; make its figure right"). A unified card whose engine
reports no plan still gets no advice: the free-memory figure is the wrong one (ref/mac-note-1349) and
nothing honest stands in for the engine's - UPDATE 1's own route is the engine's report, and the fix
adds the figures there. The test that locked in "" (serve/test_dashboard.py:2326-2327 old numbering)
is replaced by the corrected-figure assertions (Critical 3).

### Critical 2 - UPDATE 1's figures were missing (room, slot count, cost text)
FIXED on both ends:

- Engine report (commit 11fd28158d) - UPDATE 1: "if it does not report them, add the two numbers to
  the engine's report rather than estimating in JS". The QFN Metal engine computed every figure in
  `stream_arena` and logged them to stderr only. engines/qfn/metal/src/engine/window.cpp now prints,
  after the fill, an INFO line on stdout: `metal_footprint_cap_bytes= metal_footprint_planned_bytes=
  metal_arena_bytes= metal_arena_slots=` - the same plan the stderr line above it states
  (footprint_plan over the arena's used bytes, against footprint_cap), the slot count from the new
  public `ExpertStream::slots_live()` (engines/qfn/metal/src/engine/stream.h:59: the arena's slots
  that can hold experts, its retired ones left out). serve/server.py parses EVERY `INFO k=v` line
  generically into the engine's facts (serve/server.py:1858-1863), and /metrics' engine carries them
  (serve/server.py:6691-6696, the engine dict merging engine.info) - so the numbers are in /metrics with no server change, which is the
  route UPDATE 1 names first ("read both from what the engine reports - find it in /metrics or
  /health").
- The page (commit 9321d75f08, serve/web/monitor.js) - `metalPlan(eng)` reads the four figures from
  `m.engine`; `unifiedAdvice(eng)` computes the room as **(footprint cap - planned footprint)**, not
  the device's free memory (PLAN:14-15), and the slot count as room / (arena bytes / arena slots) -
  the engine's own slot size, arithmetic on the engine's reported numbers, never an estimate in JS
  (PLAN:15-16). The advice says the cost: "... - the room comes out of the conversations' K/V room."
  (PLAN:16-17).
- Generator rule: this run's instruction names engines/qfn/serve/server.py and
  tools/saguaro/extract_qfn_engine.py, but neither exists in this tree (engines/qfn/ holds
  src/include/metal/tests/tools and no serve/; tools/saguaro/ holds no extractor - the generator was
  deleted in an earlier cycle, per the int-1311b history). The engine's source is engines/qfn/
  itself, which is what was changed. serve/qfn_engine.py (the launcher) is untouched - it carries no
  part of the engine's report.

### Critical 3 - the tests codified the overridden behaviour
FIXED (commit 9321d75f08, serve/test_dashboard.py). PageLogic.test_the_gpu_table_and_the_system_strip
_are_fixed now asserts one case per kind, as the review requires:

- **Metal with engine-reported figures** (the `mac` fixture carries the engine's four metal_ figures -
  the Mac note's shape: 26.8 GB cap, 23.5 GB planned, 14.4 GB arena, 6710 slots): gpuAdvice returns
  the exact corrected banner - "3.1 GB of the engine's footprint cap are free above the planned
  footprint: a restart gives the expert pool about 1,537 more experts - the room comes out of the
  conversations' K/V room." - and the rendered Mac page carries that banner, NOT the wrong "of this
  GPU are free" figure, while the GPU table still draws (">Apple M4</span>").
- **Integrated chip** (`apu`: the payload names the chip integrated over a real PCIe link, the engine
  reports no plan): "" - the honest silence (no engine figures; the free-memory figure is wrong).
- **Discrete**: unchanged - the held-by-other-programs case still yields its exact text, the
  two-argument / old-payload call still yields today's "about 4,500 more experts", and the new
  `nopcie` case (Medium 4) pins that a PCIe-less discrete card keeps today's advice.

The replaced assertions were exactly the ones UPDATE 1 retracted (the "" for Mac/APU); no pre-existing
check was weakened - the held text, the 4,500 contrast, the table-geometry counts and every other
assertion in the module are untouched and pass.

### Medium 4 - a discrete card whose telemetry never reports PCIe silently lost its advice
FIXED (commit 9321d75f08, serve/web/monitor.js + test). The "no PCIe at all = unified" heuristic is
gone. `unifiedCard(g, rows, eng)` now believes only two honest signals: the payload's explicit flag
(`unified`/`integrated` on the gpu_map entry or its hardware row - as soon as the payload says so,
per the plan), or the engine's own unified-memory report (`metalPlan` - the Metal engine's INFO
figures; on a Mac there is no telemetry hardware row to name the card with at all, so the engine's
report is the honest signal there). A discrete card whose telemetry lacks PCIe readings - the tree's
own Tesla P4 fixture shape - keeps today's advice, so the plan's letter ("discrete cards keep today's
advice unchanged", PLAN:7; UPDATE 1:16) holds. The new `nopcie` test case pins it. The server-side
payload flag (the REPORT's question-2 item) is NOT added: the telemetry readers have no integrated
flag to emit (NVML serve/telemetry.py:292-293, AMD sysfs serve/telemetry.py:621 - both report the
PCIe link when the card has one), and the engine's report - which UPDATE 1 required anyway - is the
stronger signal; the page honours an explicit flag the moment a payload grows one.

### Nit 5 - the gpu_map-entry flag branch of unifiedCard was untested
FIXED (commit 9321d75f08, serve/test_dashboard.py). The new `mapflag` case - a gpu_map entry with
`unified: true`, no hardware rows, no engine plan - exercises the `g.unified || g.integrated` branch
of unifiedCard and asserts "".

### Nit 6 - REPORT-monitor-unified-advice.md committed against the plan's "untracked" note
NOT CHANGED. The review itself calls the deviation "disclosed; harmless in itself" and leaves it to
the manager to overrule (REVIEW-RESULT.md:63-64). Un-committing the previous report is a manager
call, and this run's instruction has FIX-REPORT.md committed the same way - force-added past the
shared .git/info/exclude that names both (the house way from int-1311a/b), recorded here.

## Tests run (CPU only; no GPU, no engine, no CUDA/HIP binaries, no nvidia-smi)

- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_dashboard.PageLogic.test_the_gpu_table_and_the_system_strip_are_fixed -v`
  -> ok (1 test, 0.8 s; node v20.19.2). Log: scratch/fix_targeted_test.log.
- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_dashboard -v` -> **Ran 107 tests, OK**
  (66.5 s, rc=0). Log: scratch/fix_full_module.log.
- serve.test_dashboard is the module the plan names ("the monitor's JS test": its PageLogic cases run
  serve/web/monitor.js through node). No other module references gpuAdvice/unifiedCard/unifiedAdvice/
  metalPlan (tree-wide grep); nothing else ran.

## GPU work left to the manager (none owed beyond the real-hardware checks)

- **Compile the Metal engine build on macOS**: the C++ change (window.cpp's INFO line, stream.h's
  slots_live()) is not compile-verifiable in this Linux worktree - the Metal sources need the macOS
  SDK. It is one printf and one counting accessor over existing members; the Mac build is the check.
- **The on-Mac verification UPDATE 1 implies** (the review's "real-hardware verification", REVIEW-
  RESULT.md:121-123): on the 1448 box, start the engine and confirm (a) its stdout carries the new
  INFO line and /metrics' engine carries metal_footprint_cap_bytes / metal_footprint_planned_bytes /
  metal_arena_bytes / metal_arena_slots; (b) the Monitor's banner shows the corrected figure against
  the engine's arena plan (planned 23.5 of the 26.8 GB cap -> ~3 GB of room -> ~1400 slots at the
  arena's own slot size) and says the K/V cost; (c) an SAGUARO_METAL_ARENA_GB at or above the cap
  shows no banner (no room left under the cap).

## Commits

- 11fd28158d - the engine's report (engines/qfn/metal/src/engine/window.cpp, stream.h)
- 9321d75f08 - the page and its tests (serve/web/monitor.js, serve/test_dashboard.py)
- this report (FIX-REPORT.md, force-added past the shared info/exclude that names it)

Rules checked: none touched