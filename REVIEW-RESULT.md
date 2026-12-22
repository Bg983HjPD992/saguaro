VERDICT: MERGE

# Review - docs-pss-stall (GitHub #33 troubleshooting entry)

Diff reviewed: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` (commits `ea9500f1c` docs, `d3d677b67` report).
Scope: docs-only. Product change is one bullet in `docs/TROUBLESHOOTING.md`; the only other file is the harness report `REPORT-docs-pss-stall.md`.

## Findings

No correctness, behaviour, lock, thread, stdout-interleaving, generated-file, path or secret findings.

- The entry (`docs/TROUBLESHOOTING.md:21-25`) carries every fact the plan names: symptom (pause ~0.5-1 s about once a minute, one card idle), cause (a host tool reading PSS or `/proc/<pid>/smaps` of the engine's process; Proxmox ksmtuned `ps -C kvm -o pss` every ~61 s; monitoring agents; walking the mapping blocks the launching thread), fix (RSS via `KSM_PS_METRIC=rss` in `/etc/ksmtuned.conf`, or stop the tool), and credit (GitHub #33, linked).
- Format matches the doc's existing bullet style (bold symptom lead-in, cause, `Fix:`, cross-reference link); placement after the "Slow, with the SSD busy all the time" entry is coherent. The issue link uses the repo's canonical org already used at `docs/TROUBLESHOOTING.md:7` (`github.com/ksanislo/saguaro/issues`), so it is consistent, not a new or external path.
- Feature-OFF behaviour: nothing executable changed; no code path, lock, thread or generated file (`serve/qfn_engine.py` untouched - the diff touches no `engines/`, `src/` or `serve/` file).
- No secrets; the only host paths named (`/proc/<pid>/smaps`, `/etc/ksmtuned.conf`) are documentation content describing the user's host fix, not repo paths.

### Notes (informational, no action required)

1. `tools/test_repo_tidy.py` is red at the branch tip solely because `REPORT-docs-pss-stall.md` is tracked. That is the repo's standard task-branch state: task papers are committed on the task branch and dropped at the merge (precedent: `15a9a3cea`, `81d23df45`, `d9add567a`). At the docs commit `ea9500f1c` no task file is tracked (verified via `git ls-tree`), so the coder's reported "1 test, OK" was accurate when run, and the plan's check is satisfied. The merge's usual task-paper cleanup handles the tip state.
2. The HIP syntax check was run by the coder and recorded in `scratch/hip_syntax_check.out` ("HIP compiles clean for gfx1201", per-tree counts matching the report). The plan does not name it and the diff touches no compiled source, so the recorded output was verified rather than re-run. No GPU work is pending; nothing is left for the manager beyond the normal merge.

## Plan conformance

| # | Plan item | Status |
|---|-----------|--------|
| 1 | Find the troubleshooting doc and follow its format | done - `docs/TROUBLESHOOTING.md` is the doc; the entry follows its bullet format (commit `ea9500f1c`) |
| 2 | One short entry, symptom: prompt read or answer pauses ~0.5-1 s about once a minute, one card idle | done - `docs/TROUBLESHOOTING.md:21` (commit `ea9500f1c`) |
| 3 | Cause: a host tool reads PSS or `/proc/<pid>/smaps` of the engine's process (ksmtuned `ps -C kvm -o pss` ~every 61 s; monitoring agents); walking the mapping blocks the launching thread | done - `docs/TROUBLESHOOTING.md:22-24` (commit `ea9500f1c`) |
| 4 | Fix: use RSS (`KSM_PS_METRIC=rss` in `/etc/ksmtuned.conf`), or stop the tool | done - `docs/TROUBLESHOOTING.md:24-25` (commit `ea9500f1c`) |
| 5 | Credit: reported on GitHub #33 | done - `docs/TROUBLESHOOTING.md:25`, linked (commit `ea9500f1c`) |
| 6 | No other changes | done - diff `712723e10..HEAD` touches only `docs/TROUBLESHOOTING.md` plus the harness report `REPORT-docs-pss-stall.md` |
| 7 | Run `tools/test_repo_tidy` (or the repo's docs lint) | done - ran clean with no task file tracked at `ea9500f1c`; at the tip it is red only on the tracked report paper, the standard task-branch state dropped at merge (see note 1) |
| 8 | Commit | done - `ea9500f1c` (docs), `d3d677b67` (report) |

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent from this worktree; the change is a troubleshooting-doc entry no SPEC rule governs)
