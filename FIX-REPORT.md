# FIX-REPORT-monitor-unified-advice (1.3.11) - re-review fix pass

Fixes for the current REVIEW-RESULT.md (verdict FIX-FIRST; the re-review of
`2b17107757..6cf5d1bb70`) against PLAN-monitor-unified-advice.md incl. its binding UPDATE 1
(ref/mac-note-1448.md). This pass addresses the re-review's own findings: its single FIX-FIRST
(Critical 1) and its three nits/observations (2-4). The previous fix pass (commits 11fd28158d,
9321d75f08, 6cf5d1bb70; report at git history's FIX-REPORT.md) is unchanged here - the re-review
verified its Critical 1-3, Medium 4 and nit 5 as FIXED, and this pass touches none of that work
except to restore the exclusivity Critical 1 of THIS review found the fix pass had broken.

## Finding -> what changed (or why not)

### Critical 1 (FIX-FIRST) - the feature-OFF discrete path was NOT byte-identical: gpuAdvice lost the others/frees exclusivity
FIXED (commit e45b1f21e7, serve/web/monitor.js + serve/test_dashboard.py).

The re-review's demonstration is exact: at the base (2b17107757:serve/web/monitor.js) the
"Other programs hold" branch RETURNED, so the free-memory branch only ran when nothing was held.
The previous fix pass made both branches PUSH into `out` and joined them, so a plain discrete box
with one card held by other programs (`parts.other >= 0.5 GiB`) AND another with free memory
(`free >= 2 GiB`, `!vision_lent`) showed BOTH sentences - and the two quoted different expert counts
for the same restart (the review's node demo: "about 62 more experts" then "about 562 more experts").
That violates the plan's letter ("Discrete cards keep today's advice unchanged", PLAN:7 / UPDATE 1's
"Discrete cards unchanged", PLAN:16) and the REVIEW-BRIEF's byte-identical feature-OFF requirement,
on a reachable production shape: `parts.other` is real NVML telemetry (serve/gpu_map.py:128-136), and
a desktop/browser holding >= 0.5 GiB VRAM beside an engine card with >= 2 GiB free is common. No test
covered it (the `held` fixture's free is 0.5 GiB < 2 GiB; the mangonel fixture has other=0).

What changed:
- serve/web/monitor.js (gpuAdvice, the two discrete branches at ~809-822): the two discrete signals
  are exclusive again - `if (others.length) {...} else if (frees.length) {...}` - restoring the base's
  return-style exclusivity. The unified sentence (`ua`, pushed separately above at ~800) is the
  exception the join was meant for: it is the engine-wide figure for the unified cards, so a mixed box
  says `ua` plus AT MOST ONE discrete sentence. With the feature OFF (`cards == map`) the output is
  byte-identical to the base for every discrete shape (verified, below).
- serve/test_dashboard.py (PageLogic.test_the_gpu_table_and_the_system_strip_are_fixed): a new `both`
  case pins the review's exact shape - one discrete Tesla T4 with 1.0 GB held by other programs AND
  10.0 GB free - and asserts the held sentence ALONE ("Other programs hold 1.0 GB on this GPU: ...
  about 62 more experts.") and the absence of the contradictory "are free" sentence. The existing
  held/nopcie/mac/apu/mapflag/two-argument cases are untouched and still pass.

Verification (CPU only): a differential node check runs the real serve/web/monitor.js (HEAD) and the
base monitor.js (extracted to scratch/oldweb/) side by side (scratch/fix_check.py -> scratch/fix_check.mjs).
Feature-OFF discrete both/held/frees all match the base byte-for-byte; the Mac unified path still
produces its corrected sentence ("3.1 GB of the engine's footprint cap are free ... about 1,537 more
experts - the room comes out of the conversations' K/V room."). The whole serve.test_dashboard module
passes (107 OK). No pre-existing assertion was weakened; the test diff is additive (one new fixture,
one new advice entry, two new assertions).

Note on the mixed box: when the engine reports a Metal plan, `unifiedCard` (monitor.js:749-754) treats
EVERY card on that engine as unified ("on a Mac there is no telemetry row to name the card with at
all"), so a Mac+discrete box on one metal-plan engine yields the `ua` sentence alone, not `ua` + a
discrete sentence. That is pre-existing semantics from the previous fix pass (9321d75f08), which the
re-review verified as OK; this pass does not change it. The exclusivity fix is about the discrete
(feature-OFF) path, which is what Critical 1 is about.

### Nit 2 - the corrected banner can only appear after the first request (INFO line is post-READY)
NOT CHANGED - not cheap, and the proposed hardening does not fully close the window.

The re-review marks this "optional hardening" and "self-healing", and notes this tree's own engine
prints no VRAM lines (REPORT open question 3), so `gpuAdvice` cannot fire here at all. Two reasons it
is not a cheap fix:
1. It is a C++ change in engines/qfn/metal/src/engine/window.cpp that is NOT compile-verifiable in
   this Linux worktree (no macOS SDK) - the same constraint the previous pass disclosed for its C++
   change. Adding unverifiable engine code for a window that cannot occur in this tree is a poor trade.
2. The proposed remedy (print the INFO line at load time from the pre-fill plan, footprint_cap /
   footprint_plan known before make_arena) is INCOMPLETE for the stated goal: `metalPlan` (monitor.js:
   761-769) requires ALL FOUR figures (cap, planned, arena bytes, arena slots) to be present and > 0
   before it names a card unified, and `unifiedAdvice` needs the arena bytes/slots to compute the slot
   count. The arena's used bytes and live slot count are only known AFTER the fill (window.cpp's
   `st_->arena_used_bytes()` / `st_->slots_live()`). Printing cap+planned early would still leave
   `metalPlan` null, so the card would still not be named unified and the free-memory branch would
   still show the old banner until the full four-figure line lands post-fill. The early print would
   not close the window it targets.

Left to the manager with the rest of the engine work (compile on macOS, on-Mac banner check). If the
window ever matters on a real box, the honest fix is to make the engine emit all four figures at once
as early as they are jointly known, not to split the line.

### Nit 3 - REPORT-monitor-unified-advice.md (and FIX-REPORT.md) committed although the plan notes the report untracked
NOT CHANGED - a report-bookkeeping note, left to the manager (the re-review concurs: "a
report-bookkeeping note, not a required feature item", REVIEW-RESULT observation 3).

This FIX-REPORT.md is committed the same way the previous pass committed its report and REPORT-
monitor-unified-advice.md: force-added past the shared .git/info/exclude that names the task files
(the house way from int-1311a/b), because this run's instruction is to write AND commit the report.
Recorded here for the manager to overrule (e.g. `git rm --cached` the report files at release time).

### Nit 4 / observation - UPDATE 1's "do not drop the advice on unified memory" for a payload-named integrated chip whose engine reports no plan resolves to ""
NOT CHANGED - correct as built; the re-review marks it "Observation only".

The apu case (an integrated chip the payload names, the engine reporting no plan) resolves to "" -
the honest silence. This follows the ORIGINAL plan's integrated-chip clause ("no restart advice ...
also AMD/NVIDIA integrated chips if the payload says so", PLAN:6-7) and UPDATE 1's no-estimation rule
(PLAN:15-16: the slot count comes from the engine's own numbers, "rather than estimating in JS").
With no engine plan there is no honest room figure and nothing honest stands in for the engine's, so
"" is right; the previous fix pass disclosed it as "honest silence". No test change needed - the apu
case already asserts "".

## Tests run (CPU only; no GPU, no engine, no CUDA/HIP binaries, no nvidia-smi)

- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_dashboard.PageLogic.test_the_gpu_table_and_the_system_strip_are_fixed -v`
  -> ok (1 test, 0.8 s; node v20.19.2). Log: scratch/fix_targeted.log.
- `/opt/llm/saguaro/.venv/bin/python -m unittest serve.test_dashboard -v` -> **Ran 107 tests, OK**
  (65.8 s, rc=0). Log: scratch/fix_full_module.log.
- Differential node check of HEAD vs base gpuAdvice: `/opt/llm/saguaro/.venv/bin/python
  scratch/fix_check.py` -> FEATURE-OFF BYTE-IDENTICAL vs BASE: True (rc=0). Script: scratch/fix_check.py,
  generated harness: scratch/fix_check.mjs, base monitor.js: scratch/oldweb/monitor.js.
- serve.test_dashboard is the module the plan names ("the monitor's JS test": its PageLogic cases run
  serve/web/monitor.js through node). A tree-wide grep confirms only serve/test_dashboard.py and
  serve/web/monitor.js reference gpuAdvice/unifiedCard/unifiedAdvice/metalPlan; no other module ran.
- The pre-existing SyntaxWarning (invalid escape `\/` in an untouched JS string, test_dashboard.py:2499)
  is present at the base too (the re-review verified it against 2b17107757); not introduced here.

## GPU work left to the manager (none run by this pass; listed per instruction)

- **Compile the Metal engine build on macOS**: window.cpp's INFO line and stream.h's `slots_live()`
  (from the previous pass) are not compile-verifiable in this Linux worktree (no macOS SDK). This pass
  added no C++, so this is unchanged from the previous pass's list.
- **On-Mac verification on the 1448 box** (the previous pass's list, still owed): (a) after the first
  request, /metrics' engine carries the four `metal_` figures; (b) the Monitor's banner shows the
  corrected figure (cap - planned room, slot count at the arena's own slot size) with the K/V cost
  text; (c) an arena at or above the cap shows no banner; (d) optionally watch the start-to-first-
  request window of nit 2 (this pass left nit 2 unfixed, so the window stands).
- **A discrete both-signals box** (the shape Critical 1 fixed): if convenient, confirm on real hardware
  that a card held by other programs beside a card with free memory shows the held sentence alone. The
  page logic is verified by the node differential check above; this is a real-hardware confirmation only.
- No GPU test was owed or run here: this pass's only change is page JS (gpuAdvice's exclusivity) and
  its node-driven test (CPU only). The engine C++ is untouched by this pass.

## Commits

- e45b1f21e7 - the exclusivity fix and its test (serve/web/monitor.js, serve/test_dashboard.py)
- this report (FIX-REPORT.md, force-added past the shared info/exclude that names it)

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and tools/review_lint.py are absent from
this worktree; the diff touches no SPEC rule). serve/qfn_engine.py untouched (the generated file);
no C++ changed by this pass, so the generator rule (engines/qfn/serve/server.py +
tools/saguaro/extract_qfn_engine.py, neither present in this tree) is moot here.