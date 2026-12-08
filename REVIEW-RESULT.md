# REVIEW-RESULT - rc135-cardplan (local agent review, round 5 - over the round-4 fix round)

**Verdict: MERGE-WITH-NITS.**

Round 4's bottom line was "Fix that (and O1 at the coder's discretion), re-run the CPU-only checks above,
and this is a MERGE." The fix round discharged every clause, and this round verified it independently:
**M-2 is fixed exactly as prescribed at BOTH sites** (`scratch/rc135-cardplan/common.py:334` and `:348` -
`run(shlex.split(cmd) + ["unlock"], self.dry, "unlock the clocks", check=False)`: `self.dry` in the dry
position, so a real window really unlocks and a dry window keeps its print; `check=False` for the comment's
own "never fatal"), the unit test the clock path has never had is present and correct by reading
(`test_review_fixes.py:203-245` - the real `Window.__exit__` on a real (dry=False) window with
`clock_locked = True` and the clock command faked with a recording script, asserted ON THE CALL: the fake
sees exactly `["unlock"]` - the old `True` fails this assertion because the script never runs - plus
`clock_locked` resets, `__exit__` returns False, no "WOULD RUN" line in a real window), **O1 is decided and
recorded** (kept as fail-fast, with its reason - the manager's opt-in knob, and M-2's fix removes the
re-run case's source; FIX-REPORT.md:617-626), and the CPU-only checks were re-run (the coder's
`dry-round5/`; this round re-ran all 30 dry runs one at a time into `dry-round6/` - `diff -rq` clean against
`dry/`, 29 rc=0 ending in their PASS line + `ik2_t4 bl37b` rc=1 by design, no `out/` folder, no
test-status files; `py_compile` rc=0 over all eleven files; no dry output mentions clocks - grep rc=1).
RUN.md:11 now carries the manager-facing contract ("the window gives them back at exit - win4.sh's
EXIT-trap promise"). The dry-asymmetry I probed - a LOCK_CLOCKS=1 dry run prints the lock's WOULD line but
no unlock line at exit - IS THE HOUSE SHAPE: win4.sh's dry `lock_clocks` returns before setting
`CLOCK_LOCKED` (d80033229:167-168), so its dry `unlock_clocks` (`:175-176`) prints nothing either; the
driver matches (`common.py:321`), NOT a finding.

The diff (`ec20e9978..HEAD`, now 13 commits, 1294 insertions) adds `REPORT-rc135-cardplan.md` +
`FIX-REPORT.md` + the review's files and nothing else: no product code, no tests, no `serve/qfn_engine.py`
(0-byte diff, self-declares its source at `:3`, no driver references it), so the repo's runtime behaviour is
unchanged at the git level and the feature-OFF-unchanged item is satisfied trivially there. This round's own
pass over the deliverable - the nine card drivers under `scratch/rc135-cardplan/` (untracked by design) -
finds ONE NEW NIT on the path round 4 just fixed, plus two observations. Nothing blocking: MERGE, with the
nit recorded for the next driver pass (or accepted with the first-real-run check - the choice is the
manager's).

Method: static review + the plan's named activity re-run + the report's named CPU-only test read. No GPU
anything: no CUDA/HIP binary, no engine, no nvidia-smi, no rocm-smi, no live `llm-gpu-clocks`. Re-run here
(CPU-only, one at a time): the 30 `--dry-run` outputs re-executed one at a time and diffed against
`scratch/rc135-cardplan/dry/` (byte-identical); `py_compile` over `common.py` + the nine drivers + the test
file (rc=0). `scratch/rc135-cardplan/test_review_fixes.py` was VERIFIED BY READING, NOT RUN, this round -
the same constraint round 4's O2 established and the coder applied: the plan names no test module (its only
named test activity is "Dry-run each driver (--dry-run) only"), and this run's constraint permits only the
plan-named test modules. The seven tests were re-read against the code they cover; each exercises the real
function and fakes only I/O. Every claim below was checked against this worktree and the `saguaro/int-135` /
`saguaro/q1-int-135b` refs.

## Round-4 findings: all verified discharged

- **M-2 (the window's clock unlock was a dry-run no-op)** - FIXED, both sites, exactly as prescribed.
  `common.py:334` (`__enter__`'s failed-entry cleanup) and `:348` (`__exit__`) now carry the identical
  line with `self.dry` + `check=False`; `run`'s second positional parameter IS `dry` (`common.py:102`), so
  past the fix a real window (dry=False) runs the unlock and a dry window (dry=True) prints the WOULD line.
  The four claims the bug contradicted are true of the code now: the Window docstring's "exit ALWAYS
  restores" (`:119-121`), the module header's win4.sh protocol claim, FIX-REPORT's round-1 M1 entry ("the
  cleanup mirrors `__exit__` exactly" - both sites now carry the same correct line), and the "# never
  fatal" comment (`check=False`'s meaning). The except-path site is defensive as disclosed (nothing between
  `clock_locked = not self.dry` (`:321`) and `return self` (`:324`) can raise except a `say`), and carries
  the same fix so a future entry step cannot inherit the bug the way M1's copy did. The unit test
  (`test_review_fixes.py:203-245`) is the call-not-message shape M-1's test established: it would have
  failed against the old code (the fake script never runs -> `lines == []` != `["unlock"]`), passes against
  the new by reading, cleans up its fake command and log in a `finally`, and touches nothing outside
  `scratch/` (host "p100" -> no production branch, `claimed` False -> `release()` returns at once, so the
  test's `__exit__` call has no side effects beyond the recorded fake call). The first-real-run check is
  the manager's (listed below).
- **O1 (the entry lock's fail-fast)** - DECIDED AND RECORDED, soundly. Kept `check=True` (`common.py:320`):
  `LOCK_CLOCKS=1` is the manager's explicit opt-in for clock-stable comparable measurement; silently
  continuing unlocked would produce numbers nobody asked for; the abort only bites when the knob is set AND
  sudo fails; M1's cleanup (`:325-339`) makes the abort fail-safe (claim + production + clocks released);
  and the review's re-run case (a previous window leaving the clocks locked) was M-2's leak, whose source
  the unlock fix removes. The divergence from win4.sh (which continues unlocked, d80033229:171-172) and
  p40_sweep.sh is a documented decision, not an oversight. No action.
- **O2 (the test file read, not run)** - APPLIED AND DISCLOSED, again here (see Method). The seven tests'
  names match the rounds that introduced them (H1, M-A, M-B, M-1, M1, M2, and this round's M-2); the six
  prior are unchanged by reading.
- **The dry outputs** - the coder's `dry-round5/` is byte-identical to `dry/` (`diff -rq` clean, re-run this
  round), and this round's own independent re-execution into `dry-round6/` is byte-identical too. The fix
  is real-mode-only, as claimed: a dry window's `clock_locked` never becomes True (`:321`) and `LOCK_CLOCKS`
  is unset in every baseline (no dry output mentions clocks - grep rc=1, re-verified). The extra
  `LOCK_CLOCKS=1` dry run (`lockclocks-dry.out`) exits rc=0 with the lock's WOULD line (`:6`) and no unlock
  attempted at exit - the knob's dry path intact, matching FIX-REPORT.md:638-641.

## Round-5 findings

### N-1 (NIT) - a FAILED clock unlock is silent: the one remaining path by which M-2's leak can recur

`scratch/rc135-cardplan/common.py:334` and `:348`. The fix made the unlock REALLY run - but `run(...,
check=False)` (`common.py:102-113`) captures the command's output and DISCARDS it on a non-zero rc: if the
unlock command fails, the window prints NOTHING and exits clean, with the clocks still locked on the box.
The realistic trigger is right there in the protocol: the lock is `sudo -n llm-gpu-clocks lock` at entry
(`:320`) and the unlock a SEPARATE `sudo -n` call at exit; sudo's timestamp timeout is commonly 5-15
minutes per box's sudoers, and the window budget is 900 s (`:66`) - so a window that runs near its budget
on a short-timeout box can find its exit `sudo -n` refused, and the leak is the same one M-2 caused (the
next `LOCK_CLOCKS=1` window then runs - or, per O1, aborts at entry - on clocks it did not lock). Note the
downstream self-report is weaker than it looks: re-locking already-locked clocks is typically idempotent
(nvidia-smi's -lgc shape), so the next window may proceed SILENTLY with the leaked state rather than failing
at entry. Both house shapes the module mirrors leave a failure VISIBLE: win4.sh's `unlock_clocks` runs
`$cmd unlock && echo "clocks restored"` with the command's stderr live (d80033229:175-180 - success prints
"clocks restored", failure at least leaks the stderr and withholds the success line), and p40_sweep.sh's
`unlock_clocks` pipes `-rgc`/`-rmc` through `2>&1 | sed` so the output is on the console
(`tools/card_tests/p40_sweep.sh:1046-1058`). The driver's captured-and-discarded form is strictly less
observable than either. Bounded and conditional - it needs the unlock command itself to fail after a
successful lock in the same window, the consequence is mild (clocks pinned: a power/thermal state, not a
correctness one), and it is recoverable by hand - hence a NIT, not a MEDIUM; consistent with the series'
grading (M-2 was MEDIUM because it fired on EVERY such window; this fires only when sudo fails). Prescription
(cheap, at BOTH sites): keep `check=False` (cleanup must not die - the comment's rule) but surface the rc,
e.g.

    p = run(shlex.split(cmd) + ["unlock"], self.dry, "unlock the clocks", check=False)   # never fatal
    if p is not None and p.returncode != 0:
        print(f"WARNING: the clock unlock failed (rc {p.returncode}) - the clocks may still be locked on "
              f"this box (a sudo -n expiry mid-window is the likely cause): "
              f"{(p.stderr or '').strip()[-300:]}", file=sys.stderr, flush=True)

so the first `LOCK_CLOCKS=1` window that hits it says so in its own log instead of exiting clean. The
entry lock needs nothing: `check=True` there already raises with the captured stdout/stderr tails printed
(`:111-112`).

### Observations (none blocking, no action required)

- **O-1 - a dead variable in `Window.__exit__`** (`common.py:342-344`): `rc` is assigned (0, or 130/1 for
  an interrupt) and never read - `__exit__` returns False at `:358` and the exit status travels by
  exception propagation, as win4.sh's `exit "$rc"` does not need a Python analogue. Harmless; delete it or
  print it at the next touch of the file. (Pre-existing since round 1, not introduced by the fix.)
- **O-2 - the test file was read, not run** (the constraint, again): disclosed above and in the coder's
  round-4 section (FIX-REPORT.md:608-611, :651-653). If the manager's merge pass runs
  `test_review_fixes.py`, all seven should be green: the six re-read green in rounds 3-4, the seventh
  re-read green this round against the code sites.

## What was verified this round (CPU-only, no GPU anything)

- **The diff scope**: `ec20e9978..HEAD` = 13 commits, 1294 insertions, three tracked files
  (`REPORT-rc135-cardplan.md`, `FIX-REPORT.md`, `REVIEW-RESULT.md`), all authored by Ken Sanislo
  (ken@intherack.com), no attribution trailers (grep rc=1), working tree clean. The house convention
  re-verified: `git check-ignore -v --no-index` - the shared exclude names all three task files (its lines
  42, 43, 867), force-added past it, the house way; the drivers stay untracked by design
  (`.gitignore:22 scratch/`, confirmed by check-ignore) - the plan's "not in git" holds.
- **M-2's fix at both sites** (above), the new unit test (above), RUN.md:11's contract line, and the
  FIX-REPORT round-4 section's claims against the code (FIX-REPORT.md:552-697: every claim checked - the
  two-word fix at both sites, the test's shape, O1's record, the dry-round5 byte-identity, the
  LOCK_CLOCKS dry path, the verification list).
- **The 30 dry runs re-executed one at a time** into `dry-round6/`: 29 rc=0 each containing its PASS line +
  `ik2_t4 bl37b` rc=1 BY DESIGN (the loud Pascal-only refusal, its message the last line); `diff -rq dry/
  dry-round6/` clean - byte-identical, no baseline update; no `out/` folder after; no test-status or
  clock-fake leftovers.
- **`py_compile` rc=0** over `common.py` + the nine drivers + the test file (eleven files).
- **The prior rounds' fixes, spot-verified still in place at their code sites**: H1 - the switch A/B's
  verdict gates on the ON arm's `log_line` (`common.py:1171-1173`, set only on the on arm at `:1148-1156`);
  H2 - `--skip-window`/mode-carried skips the claim + VRAM check + production handling (`common.py:1341-1348`
  -> `in_window` shapes all three: `claim` `:143-146`, `stop_production` `:209`, `vram_check` `:316`,
  `restore_production` `:244`); M1 - a failed `__enter__` releases clocks + production + claim
  (`common.py:325-339`); M2 - `main()` sweeps `ctx["servers"]` in a finally (`common.py:1353-1364`;
  `serve_arm` registers at `:1021`; `CardServer.stop` idempotent, verified rounds 2-4); M3 - Paul's GPU-1
  recheck per arm in `serve_arm` (`common.py:1007-1012`); M-A - the rocm-smi parse by metric NAME over all
  three house shapes (`common.py:378-441`, `ROCM_TOTAL_NAMES`/`ROCM_USED_NAMES` `:370-371`, the wide-shape
  total the LAST non-Used /Memory/ column `:388-391`); M-B - `mode_ple`'s sub-check failures name themselves
  and the mode ends with its own combined verdict (`drv_qfn_t4.py:308-361`, the dry included); M-1 - the
  recheck's second stop is `p40_stop(dry)`, the REAL stop past the dry branch (`common.py:546`); N-1 (round
  3) - `exe_check` before the direct `CardServer` builds (`drv_qfn_t4.py:167`, `:397`); N-2 (round 3) - the
  P100 KL tool check before the runs (`drv_qfn_p100.py:141-147`, verified round 4); N-3 - the raw smi output
  prints when the guard does NOT fire either and a NOTE prints when no smi tool answers
  (`common.py:301-310`); N-4 - the `measure_arm` wrapper catches `(RuntimeError, OSError)` -> SystemExit
  FAIL (`common.py:761-771`, verified round 4, unchanged).
- **The brief's named items**: LOCKS - `fcntl` appears only in `claim` (`common.py:153-157`) and `release`
  (`:200-201`): one flock acquisition per window, released on every path including a failed `__enter__`
  (`:337-338` -> `release()` `:184-205`), no nested acquire of a non-reentrant lock anywhere; the k4c script
  takes no flock (its protocol is the line-wait, verified round 2 against the ref) and the driver writes no
  line around it (H2). THREADS/STDOUT - `two_chat`'s Barrier + two threads (`common.py:733`, `:747`) print
  nothing from the threads and write disjoint slots; every driver print is main-thread flushed; server/
  engine output goes to the log files (verified rounds 2-4, nothing in this round's diff touches it).
  GENERATED FILE - `serve/qfn_engine.py` 0-byte diff, self-declares its source at `:3`, no driver or RUN.md
  references it (grep rc=1). FEATURE-OFF - no product code in the diff; the drivers' off arms name their off
  values explicitly (`common.py:1138`, the drivers per round 4's list). TESTS THAT EXERCISE THE CHANGE - the
  seventh unit test exercises the M-2 change directly (the call assertion), read-verified this round; the
  dry runs exercise the plumbing (30/30 re-run). NO PATHS OUTSIDE THE REPO - the code reads only its config,
  `--out` and `--repo`; the absolute paths are the card-box protocol files (`/tmp/gpu-status{,.lock}`,
  `/tmp/mangonel.hold`, Paul's log, the `/proc/<pid>` reads) or the plan's own holder path as HOLDER_CMD's
  default - all overridable knobs (re-grepped round 4, nothing new this round); the test's fakes live under
  `scratch/`. NO SECRETS - the diff is three markdown files; the only `api_key` hits remain the code that
  drops it (`cardrun.py:95`, verified round 4).
- **The win4.sh dry-shape cross-check** (above): the driver's dry clock behavior - lock printed as WOULD,
  no unlock line at exit - matches win4.sh's dry shape exactly (d80033229:167-181), so the asymmetry is the
  protocol, not a gap.

## GPU runs left to the manager (none were run here)

Everything in `scratch/rc135-cardplan/RUN.md`'s order - the 30 real modes, each one window: mangonel (qfn
ab/holder/kvelastic/q5_0/spec/ple/minp/repeatable, ik2 ab/lane - bl37b refuses there by design, mm3 ab/tp,
ds4 ab/ep), mortar (ik2 hipcompile/rdna/ab, glm k4c/ab), Paul's P40 (qfn ab/compile, ik2
compile/bl37b/ab), the P100 host (qfn build/kernels/kl/serve/arms). The first-real-run checks, unchanged
from FIX-REPORT.md:665-687, M-2's first: the first `LOCK_CLOCKS=1` window on any box must END with a REAL
clock unlock (never a "[dry] WOULD RUN (unlock the clocks)" line at the exit) and the box's clocks must be
unlocked afterwards - and per N-1 above, if the box's sudo timestamp is short, watch the window's own log
for a silent clean exit with the clocks still locked until the WARNING line exists (today that check is the
manager's eyes on the box, `llm-gpu-clocks`' own query shape); then Paul's M-1 (the recheck's second stop a
REAL stop), mortar's M-A/N-3 (the rocm shape against the raw output the fail-fast prints), check 2's H1 (a
missing borrow line FAILS), check 11's H2 (no deadlock against the batch's claim loop), check 6's M-B (a
failed ctest ends on a FAIL line), Paul's AWAY M1 (no CLAIM leak), and N-4's paths (a dead request ends in
a FAIL line, never a traceback).

## Bottom line

Round 4's discharge is complete and honest: M-2 fixed at both sites with exactly the prescribed two words,
the unit test the clock path has never had (call-not-message - it fails against the old code by
construction), O1 decided with its reason, the dry outputs byte-identical (independently re-executed this
round), and every round-1-to-4 fix spot-verified still in place. The deliverable is merge-grade: the one new
finding is a NIT on the just-fixed path - a FAILED unlock is silent (`common.py:334`, `:348` - the
captured-and-discarded output of a `sudo -n` expiry leaves the clocks locked with a clean exit, where both
house shapes leave the failure visible) - with a three-line prescription at both sites, or the manager may
accept it with the first-real-run check above. MERGE-WITH-NITS: merge, fix N-1 at the next driver pass (it
rides along with any future touch of `common.py` - the drivers stay untracked by design, so like every
round's driver fixes it carries no commit of its own) or record the acceptance; O-1 (the dead `rc`) is a
delete-or-print at the next touch. The merge commit must drop the three task files
(`REPORT-rc135-cardplan.md`, `FIX-REPORT.md`, this `REVIEW-RESULT.md`) and re-run the tools suite after the
drop, so `test_repo_tidy`'s red over the tracked task files (the disclosed house pattern - the shared
exclude names all three) is not a surprise. No attribution lines.