# REPORT-monitor-unified-advice (1.3.11)

Base: int-1311b (HEAD 2b17107757). Plan: PLAN-monitor-unified-advice.md; source: ref/mac-note-1349.md.

## What changed

The Monitor's restart advice ("10.3 GB of this GPU are free: a restart gives the expert pool about 200 more
experts") is wrong on Apple unified memory: on Metal the engine sizes its expert-pool arena from the engine's
footprint cap, not from the card's free memory, so a restart gives the pool nothing, and the free RAM is what the
K/V needs to grow (512K x 3 slots = 24.6 GB) plus macOS. Discrete cards keep today's advice unchanged.

- `serve/web/monitor.js`
  - New pure helper `unifiedCard(g, rows)` (next to `gpuLinkLine`, whose ADDENDUM 8 "no PCIe at all = Apple's
    unified memory" signal it reuses): a card is unified-memory when the payload says so - `unified`/`integrated`
    set on the gpu_map entry or on its hardware row (covers AMD/NVIDIA integrated chips as soon as the payload
    names them), or a hardware row with no PCIe link at all (`pcie_gen_max`/`pcie_gen` both absent - the Mac's
    unified memory). A card the payload says nothing about (no matching hardware row, e.g. a two-argument call)
    is NOT treated as unified: it keeps today's advice.
  - `gpuAdvice(eng, map)` -> `gpuAdvice(eng, map, m)`: the third argument is the page's metrics, read for
    `m.hardware.gpus`. Unified-memory cards are dropped from both branches (other-programs-hold and
    free-memory); when no card is left the function returns "" - no banner. `one`/`where`/`pools` now count the
    filtered cards, so a mixed box (one unified + one discrete) still names the discrete one correctly.
  - The one call site (`Banners`, monitor.js:157) passes `m`. No page text, layout or other row changed - on a
    unified-memory box the advice banner simply does not appear (the plan's "no new text rows").
- `serve/test_dashboard.py` - the monitor's JS test (`PageLogic.test_the_gpu_table_and_the_system_strip_are_fixed`,
  the module's page-logic test run through node): one case per kind, per the plan.
  - Mac/unified: a one-card payload whose hardware row reports no PCIe (ADDENDUM 8's Apple shape) with 10 GB free
    and a pool of 3000 slots -> `gpuAdvice` returns "" and the rendered `MonitorPage` carries no "restart gives"
    banner while the GPU table still draws (">Apple M4</span>").
  - Integrated chip named by the payload: the same card with `integrated: true` on the hardware row over a real
    PCIe link (Gen4 x8) -> "" (the flag path, independent of the no-PCIe path).
  - Discrete/unchanged: the existing held-by-other-programs case still yields its exact banner text, and the new
    contrast case - the Mac payload passed WITHOUT the hardware rows (two-argument call) - keeps today's advice
    ("about 4,500 more experts"), proving old payloads and unidentifiable cards behave exactly as before.

The plan's alternative (compare against the engine's own arena plan when it reports one in /metrics or /health)
was not taken: no engine reports an arena plan the page could compare against today, and the note's primary
suggestion ("" for unified-memory cards) fixes the wrong text outright.

## Files

- serve/web/monitor.js (commit 085b2af623)
- serve/test_dashboard.py (commit 085b2af623)
- REPORT-monitor-unified-advice.md (this file; the plan notes it untracked, but the run's instruction is to
  commit it - force-added past the shared .git/info/exclude that names it, the house way from int-1311a/b;
  the plan's note is recorded here for the manager to overrule)

## Tests run (CPU only; no GPU, no engine, no CUDA/HIP binaries, no nvidia-smi)

- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_dashboard.PageLogic.test_the_gpu_table_and_the_system_strip_are_fixed -v`
  -> ok (1 test, 0.8 s; node v20.19.2). Log: scratch/test_dashboard_targeted.log (iterative run).
- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_dashboard -v` -> **Ran 107 tests, OK** (64.6 s,
  rc=0). Log: scratch/test_dashboard.log. The module is the one the plan points at ("the JS test the monitor
  has": its PageLogic cases run serve/web/*.js through node; no other module references gpuAdvice - verified
  with a tree-wide grep).
- Pre-existing noise, not from this change: a SyntaxWarning for an invalid escape sequence at
  serve/test_dashboard.py:2463 (inside an untouched JS string of another test).

## GPU work left to the manager (none owed by this change, listed for completeness)

- Nothing in this diff touches GPU code or needs a card. The one on-real-hardware check worth doing when
  convenient: open the Monitor on the Mac from ref/mac-note-1349 and confirm the wrong "about 200 more experts"
  banner is gone while the GPU table renders as before (the page-logic test covers exactly this shape).
- If integrated AMD/NVIDIA chips should lose the advice before the payload grows a flag, the server side would
  need to emit `integrated`/`unified` on the hardware rows or gpu_map entries (serve/telemetry.py / serve/gpu_map.py);
  the page already honours such a flag. Deliberately out of scope (the plan scopes the fix to monitor.js and
  says "if the payload says so").

## Open questions

1. A discrete card whose telemetry genuinely never reports PCIe (the fixture's Tesla P4 shape) is now treated as
   unified and loses its advice. The mac note itself equates "no PCIe / backend metal", and ADDENDUM 8's
   gpuLinkLine already draws the same line, so this follows the plan - but if a real discrete card is ever seen
   without PCIe readings, an explicit payload flag is the fix (question 2's server-side item).
2. Whether the engine should report its arena plan (or `unified`/`integrated` per card) in /metrics so the page
   can compare against the engine's own figures - the plan's alternative route, left for a later version.
3. On a Mac today the tree's maya-metal prints no `VRAM dev=` lines (grep of src/metal), so gpu_map may be null
   and the advice could not fire from this tree's engine at all; the note's box presumably ran an engine build
   that does print them. The JS fix covers the payload shape either way; no server-side change was needed.