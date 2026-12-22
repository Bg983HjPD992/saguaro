# REPORT-gs-clock-under-load - the GS gate's clock check reads the driver's LOCK, and p3_exit's measured JSON only from THIS run's file

PLAN-gs-clock-under-load, carried out 12-22 on saguaro/q1-int-14u (712723e10 = v1.4.0-beta.16). Tools only,
CPU only; the GPU-box verification list below is the manager's. Commits: b943c5048 (the gate's clock reading +
its tests), 7fc505513 (p3_exit's guard + the measured dump + its tests), and this report's commit.

## What changed

### 1. tools/gate/run.py - the clock check reads the LOCK, not the live SM clock (PERF-6)

The bug (the plan's, confirmed live on this box): `clocks_state` wanted EVERY card's CURRENT SM clock at the
pin (1590 on mangonel) from `llm-gpu-clocks status`. Under a production's load a locked T4 sags below the pin
at its 70 W cap - sampled read-only 12-22: 975-1575 MHz at 61-70 W while serving - so on a busy host the check
answered "cannot be read" and refused [clock lock]. p3_exit's gs check (wrap="claim": no production stop) hit
this on every busy box. The helper's `status` was confirmed to print the LIVE clock (sampled side by side with
`nvidia-smi --query-gpu=clocks.sm`: the helper followed the sags), so no reading of it can vouch for the lock
under load.

The fix is the plan's, layered:

* **First reading - the driver's own lock report**: new `clocks_lock_runner()` runs `nvidia-smi -q -d CLOCK`
  (read-only; a -q query needs no root and locks/unlocks nothing; `SAGUARO_CLOCK_LOCK_CMD` names another
  command on a box whose driver answers differently). New `clocks_lock_state(rc, output, pin, cards)` parses
  the plan's shapes per GPU block: a "Locked Clocks" (or "Locked Clocks Target") section's Graphics clock, an
  "Applications Clocks" section's Graphics clock (the -ac setting, where a driver still carries it), a
  "Clocks Event Reasons" section's "Applications Clocks Setting : Active", and a "Clock Policy" line that says
  locked; the event-reason query's CSV form (`clocks_event_reasons.applications_clocks_setting`, one answer per
  card) is read too. A block whose lock reads the pin vouches; a lock off the pin contradicts (False);
  "Requested functionality has been deprecated", N/A and an INACTIVE event reason vouch for nothing either
  way; every block vouching -> True, any contradicting -> False, anything else (failed command, no pin, no
  answer, fewer blocks than cards, a block with no evidence) -> unknown.
* **Second reading - the live-clock CSV, the plan's fallback for when idle**: unchanged `clocks_state` on
  `llm-gpu-clocks status`'s per-card CSV. At idle it vouches both ways (an idle locked card reads the pin, an
  unlocked one 300-585 MHz); under load it reads unknown, as before.
* `clocks_verdict(lock, live, pin, cards)` is the layered pure decision (the lock answers first; the live CSV
  only when the lock reading says nothing); `clocks_refusal(cfg, host, runner=None, lock_run=None)` uses it -
  `lock_run` is the injectable seam. Unknown still refuses, and the refusal now names BOTH readings and the
  fix; the notes ("clocks: locked" / "clocks: unlocked" / "clocks: unknown") are unchanged, so the GS verdict
  line and the result JSON read as before (N2's rule stands: the line only says "clocks: locked" when a
  reading vouched for it).

### 2. The driver finding (the plan's "find what this driver reports", run read-only on this box, 12-22)

This box's driver (620.70.06, 4x Tesla T4, 70 W) reports NO -lgc lock state to nvidia-smi:

* `--query-gpu=clocks.applications.graphics` -> "[Requested functionality has been deprecated]" (the plan's
  deprecation, confirmed);
* `-q -d CLOCK`: NO "Locked" section anywhere; "Applications Clocks" and "Default Applications Clocks" answer
  "Requested functionality has been deprecated"; "Clock Policy" carries only "Auto Boost : N/A";
* `clocks_event_reasons.applications_clocks_setting` -> "Not Active" on every card - and per
  `--help-query-gpu`, that reason is the -ac setting's ("can be changed by nvidia-smi --applications-clocks="),
  not `-lgc`'s (the helper pins with `nvidia-smi -lgc 1590,1590`, docs/TUNING.md); on this driver it vouches
  for nothing either way.

So on THIS driver the lock reading answers unknown and the check falls to the live-clock fallback: the busy
host is still refused ("cannot be read" - an honest unknown, never a fabricated lock), and an idle host passes
or refuses on the live reading as before. The plan's premise - that the driver reports the lock - does not
hold on 620.70.06; the parser reads every shape a driver could report (unit-pinned), so a driver that shows
"Locked Clocks" (or a future one) works without a change. Also noted while probing: GPU Uptime was 4976 s
(~83 min) - a recent driver reload clears any -lgc lock (it is not persistent), so the manager may want
`llm-gpu-clocks lock` re-run before gating (p3_exit's full wrap already re-locks mangonel after a production
stop). The helper's other subcommand `range` (usage: `lock|range|unlock|status`) was NOT run - its semantics
are unknown and a mistaken guess on a production box could move the clocks; if it is a read-only report of the
pinned range it could be this box's lock reading via SAGUARO_CLOCK_LOCK_CMD (open question 1).

### 3. tools/p3_exit.py - the guard reads the lock, and the measured JSON only from THIS run's file

* **The timing guard** (`collect_facts` + `timing_guard`): on a multi-card NVIDIA host the fact reads now
  include `nvidia-smi -q -d CLOCK` (read-only, over ssh, no sudo) alongside the live CSV, and the guard
  decides with the same layered `GATERUN.clocks_verdict`. The guard reads the facts BEFORE the check's wrap
  stops production, so on a busy host the sag alone no longer decides; a driver that reports no lock falls to
  the live reading exactly as before (mortar's AMD skip and Paul's single-card skip untouched).
* **The per-check tail + measured JSON** (the plan's second bug): `_measured_dump` took
  `ls -t "$GATE_OUT"/gate-<gate>-<host>-*.json | head -1` - the newest matching file of ANY run. The gate
  writes no result JSON when it REFUSES, so a refused run's dump carried an OLDER run's file (another
  config's, or this host's from before): the results row recorded numbers the run never measured, and the
  dumped JSON pushed the run's own REFUSE lines out of the tail. Now the script records `GATE_START=$(date
  +%s)` before the gate runs, and the dump takes only a file THIS run wrote: the run's own config hash's file
  (sha256 of $CFG, first 16 hex - the gate's own naming) when it is there and fresh, else any matching file
  with an mtime at/after the start (`stat -c %Y`, GNU; `stat -f %m`, BSD - the Mac), never an older run's. A
  refused run dumps nothing, so its REFUSE lines stay the tail; run_host's FAIL row additionally keeps every
  REFUSE line in the tail even if other output follows them.

## Files

* tools/gate/run.py - clocks_lock_state / _lock_block_state / clocks_lock_runner / clocks_verdict (new);
  clocks_refusal (lock_run seam, layered reading, refusal names both readings); clocks_state + module
  docstrings updated (role of each reading); CLOCK_LOCK_CMD_DEFAULT / CLOCK_LOCK_CMD_ENV.
* tools/gate/test_gate_run.py - fixtures UNDER_LOAD / LOCKED_Q / REAL_Q_NO_LOCK_REPORT (the last the real
  620.70.06 shape); the clock tests inject the lock seam (no test ever runs nvidia-smi - the house rule);
  new: a locked card under load passes on the driver's reading, a lock off the pin refuses, a driver without
  a lock report falls back, the event-reason reading vouches only when Active, the parser's shapes, the
  verdict's layering, the runner's read-only command, and GS end to end under load with a locked driver.
* tools/p3_exit.py - collect_facts (the lock read rides along), timing_guard (clocks_verdict), _measured_dump
  (this run's file only), _gate_script (GATE_START), run_host's FAIL row (REFUSE lines stay in the tail);
  module + function docstrings.
* tools/test_p3_exit.py - fixtures UNDER_LOAD_CSV / LOCKED_Q / NO_LOCK_REPORT_Q; new MeasuredDump class (the
  dump runs locally against a fake install in scratch/: stale files never ride, this run's file does, the
  script carries GATE_START + the hash + the stat check and no `ls -t`); the guard's lock-reading tests;
  collect_facts updated (the lock read is a fact read now); a refused gate run keeps its REFUSE lines in the
  tail and carries no measured.

## Tests run (the plan's modules, one at a time; all CPU-only, no card)

* /opt/llm/saguaro/.venv/bin/python tools/gate/test_gate_run.py - **83 tests, OK** (8 new; the pre-existing
  clock tests pass unchanged through the fallback seam).
* /opt/llm/saguaro/.venv/bin/python tools/gate/test_gate_fold.py - **43 tests, OK** (untouched, regression).
* /opt/llm/saguaro/.venv/bin/python tools/test_gate_plan_precheck.py - **13 tests, OK** (untouched,
  regression).
* /opt/llm/saguaro/.venv/bin/python -m unittest tools.test_p3_exit - **73 tests, OK** (4 new, 1 updated;
  includes every generated script's `bash -n` and the fake-endpoint g3-metrics runs).
* HIP syntax check (never deferred): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  - **compiles clean for gfx1201** (app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14,
  scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2). No GPU code was run; the change is Python-only.

## GPU / host tests left to the manager (never run here - the cards serve other work)

1. **The busy-host gate run on mangonel** (the plan's own scenario): `tools/gate/run.py --gate GS --host
   mangonel --config <cfg>` while production serves. On 620.70.06 the expected verdict is still REFUSE
   [clock lock] "cannot be read" - the driver reports no -lgc lock (finding 2), so the live fallback sags and
   refuses honestly. With the cards idle (production unloaded) the same run passes with "clocks: locked"
   (the live reading at the pin). If the manager wants the busy host to pass, the lock must become readable -
   see open question 1.
2. **The locked-card shape**: after `sudo -n llm-gpu-clocks lock`, run `nvidia-smi -q -d CLOCK` (read-only)
   on mangonel and confirm there is still no "Locked Clocks" section (the 12-22 probe could not confirm the
   lock state itself - GPU Uptime was ~83 min and -lgc does not survive a driver reload). If a "Locked Clocks"
   section appears, the parser already reads it (pinned in test_gate_run.py's LOCKED_Q); record the real
   output and the parser needs no change.
3. **`llm-gpu-clocks range`**: establish what it does (read-only report of the pinned range, or a setter?).
   If it is a read-only report, wire it as the lock reading for this box via SAGUARO_CLOCK_LOCK_CMD (no code
   change needed) and re-run 1.
4. **p3_exit on mangonel**: the gs check's script now also ssh-runs `nvidia-smi -q -d CLOCK` for the guard's
   facts - confirm the non-interactive ssh shell has nvidia-smi on PATH (the live `llm-gpu-clocks status` read
   already rides the same path via sudo -n). Then `python tools/p3_exit.py mangonel --dry-run` and a real run
   with --only gs to see the tail/measured behaviour on a refusal (no stale gate-GS-*.json rides; the REFUSE
   lines are the tail).

## Open questions

1. **What should the busy-host verdict be on a driver that reports no lock?** The plan's fix assumes the
   driver reports the lock; 620.70.06 does not. The check now reads the lock first everywhere it is reported
   and falls back to the live clock (idle-vouching) - but on this driver, under load, it refuses honestly.
   The manager's options: (a) gate on idle cards (production stopped/unloaded - the live fallback then
   vouches both ways), (b) find a readable lock for this box (`llm-gpu-clocks range`, open question 3 above),
   (c) accept the refusal under load as PERF-6's rigour requires ("the gate may not call a measurement
   clock-locked it cannot read"). The code supports (b) without change via SAGUARO_CLOCK_LOCK_CMD.
2. **The event reason's "Not Active"**: treated as vouching-for-nothing (the reason is the deprecated -ac
   setting's, and the boxes' lock is -lgc). If the manager knows a driver where that reason DOES reflect the
   -lgc lock, the parser already reads an "Active" there as a vouch; only the "Not Active" side would need a
   ruling (today it never contradicts).
3. **Concurrent runs sharing $GATE_OUT**: the dump's mtime rule takes a fresh file of another config if one
   appeared during the run (the claim protocol serialises runs on a box, so this is not expected); the
   config-hash preference makes the run's own file win when both are fresh.