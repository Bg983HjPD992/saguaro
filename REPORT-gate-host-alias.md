# REPORT-gate-host-alias

The plan: PLAN-gate-host-alias.md (base saguaro/q1-int-14u, 712723e10 = v1.4.0-beta.16). Done, CPU only, no GPU
touched.

## What changed

The gate tools did not know they run on the host itself when the tool's host name differs from the hostname:
`tools/release_gate.py`'s `ssh_run` decided "here" with `host == socket.gethostname().split(".")[0]`. Paul's box
is hostname "paulish", the tools call it "paul", so a gate started ON paulish ssh'd to "paul" - a name that does
not resolve there (worked around by hand on 12-22 with a ~/.ssh/config alias). `tools/p3_exit.py` runs its
checks through the same runner (`ssh = ssh or RG.ssh_run`), so it had the same fault.

Fix - one helper, the host table's own aliases:

1. `tools/release_gate.py`
   - `HOSTS`' entries carry an `"aliases"` tuple: the names the box answers to beyond the tools' name. Paul's is
     `("paul", "paulish")` (the box's hostname is "paulish"); the other hosts list their own name (mangonel,
     mortar, mac, win) so the field is uniform and further aliases have one home.
   - New `host_is_here(host)`: True when this box's short hostname (`socket.gethostname()`'s first dot-part,
     case-folded) equals the host's tools' name or one of its table aliases. Unknown host: only its own name.
   - `ssh_run` now decides "here" with `host_is_here(host)` instead of the direct hostname comparison, so a
     gate started on paulish runs Paul's box's steps locally (as the `run_as` user, `sudo -n -u llm -H bash -s`)
     instead of ssh'ing to "paul".
2. `tools/p3_exit.py`
   - No behaviour change of its own: its runner is `RG.ssh_run` (the default in `run_host`), which now carries the
     alias here-check - the comment at the `ssh = ssh or RG.ssh_run` line says so. A P3 exit started on a box
     whose hostname differs from the tools' name runs its checks locally too.

`serve/qfn_engine.py` untouched; no generated file touched.

## Files

- tools/release_gate.py (HOSTS aliases, host_is_here, ssh_run)
- tools/test_release_gate.py (new HostAlias class, 8 tests)
- tools/p3_exit.py (comment at the runner default)
- tools/test_p3_exit.py (new test in RunHost pinning the default runner)
- REPORT-gate-host-alias.md (this file)

## Tests run and their results (CPU only, one module at a time)

- `python -m unittest tools.test_release_gate` - 199 tests, OK (includes the 8 new HostAlias tests: every host
  carries its own name as an alias; a box is here under its tools' name and under an alias (paulish -> paul, and
  not here for other hosts); the domain part is not the hostname; case folds; `ssh_run` runs a local host without
  ssh - subprocess.run faked, no ssh, no GPU - and still sshes to another host).
- `python -m unittest tools.test_p3_exit` - 70 tests, OK (includes the new
  `test_the_default_runner_is_the_release_gate_ssh_run`: run_host with no `ssh=` goes through RG.ssh_run, pinned
  with that call faked - the alias fix reaches p3_exit through the shared runner).
- HIP syntax check (the sanctioned command, never deferred): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  - rc 0, 646 of 646 compiles clean for gfx1201 (log: scratch/gate-host-alias/hip-syntax-check.log). This change
  is Python-only, so the check is a tree-green confirmation, not a gate on it.

## Commits

- 40205b4e7 gate-host-alias: host_is_here + HOSTS aliases + ssh_run, test_release_gate's HostAlias tests
- 20334abbc step 2: p3_exit through the same runner, pinned by the test_p3_exit test

## GPU work left to the manager

None owed by this change: nothing here builds or runs GPU code. The one on-box confirmation only the manager can
do: start `tools/release_gate.py paul <ref>` (or `tools/p3_exit.py paul ...`) ON paulish itself and see the steps
run locally - no ~/.ssh/config alias needed any more.

## Open questions

1. mortar, mangonel, mac and win carry only their own name as an alias - if any of those boxes' hostnames also
   differ from the tools' name, adding it is a one-word edit to that HOSTS entry (the helper reads the table);
   none is known to differ (mangonel's hostname IS "mangonel" per the rc1-soak-mortar report).
2. The Mac's hostnames: the plan's line names "the Mac's names" without listing them, and none is recorded in
   the tree - the Mac entry carries "mac" only. (The Mac runs its own gate locally per ref/CARD-TESTS.md, so the
   here-check matters least there.)
3. `host_is_here` lowercases both sides; a box whose hostname differs only by case is treated as here. Judged
   right (hostname case is not stable across platforms), but not pinned as a rule anywhere but the test.