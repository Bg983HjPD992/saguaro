# REPORT-spec-docs-in-repo — the spec, the architecture and the decision record live in the repo

Branch `saguaro/q1-spec-docs-in-repo`, base `8136ddd990` (int-14b tip after its review). Every step of
`PLAN-spec-docs-in-repo.md` is committed; the working tree is clean. CPU-only throughout — no GPU, no
engine, no `nvidia-smi`. This file is force-added past the shared `info/exclude` that names it (line
1587), the house way.

## Summary

- The five design documents moved from the agent-only, git-excluded `ref/` folder into the repo as
  `docs/spec/`, verbatim (all five `cmp`-identical to their `ref/` originals).
- `tools/spec/trace.py --check` now runs **rc 0** on this tree (int-14a's report: rc 2 on every branch,
  because `ref/DECISIONS.md` was untracked and never merges). Counts below.
- A new test fails when `docs/spec/DECISIONS.md` changes without a "Signed: Ken" on the changed entry.
- No GPU work exists in this plan; none run, none owed (the GPU-owed list of REPORT-int-14b.md stands
  with the manager).

## Step 1 — the docs move into the repo (commit `7308f6f775`)

| repo file | from | verbatim |
|---|---|---|
| `docs/spec/SPEC.md` | `ref/SPEC-saguaro.md` | cmp-identical |
| `docs/spec/ARCH.md` | `ref/ARCH-saguaro.md` | cmp-identical |
| `docs/spec/DECISIONS.md` | `ref/DECISIONS.md` | cmp-identical |
| `docs/spec/MIGRATION.md` | `ref/PLAN-migration.md` | cmp-identical |
| `docs/spec/DECISIONS-p3.md` | `ref/DECISIONS-ken-p3.md` | cmp-identical |

Plus `docs/spec/README.md` (new): these are the source of truth; DECISIONS entries are signed by Ken
only (VER-5); a change to them is a PR touching `docs/spec/` that Ken signs. The documents' internal
cross-references (e.g. DECISIONS.md's "same directory: DECISIONS-ken-round1.md" notes about files that
were never in the worktree) are untouched — the plan says verbatim.

## Step 2 — the trace reads `docs/spec/` (commit `98b4d053f4`)

- `tools/spec/trace.py`: the `--spec`/`--decisions` defaults and their help, and the module docstring's
  parse description, point at `docs/spec/SPEC.md` / `docs/spec/DECISIONS.md` (were `ref/SPEC-saguaro.md`
  / `ref/DECISIONS.md`).
- `tools/test_spec_trace.py`: the MiniRepo throwaway tree writes its miniature SPEC/DECISIONS under
  `docs/spec/` where the trace's defaults now look (were `ref/`).
- Comment-only references updated: `spec.lock`'s header (`docs/spec/SPEC.md`, `docs/spec/MIGRATION.md` —
  comment lines; `parse_lock` ignores them, the 129 rule lines are untouched) and
  `.github/workflows/tests.yml`'s spec-trace step comment.
- The grep for every other tool or test reading `ref/` SPEC/ARCH/DECISIONS found **none**: all other
  mentions (`runtime/mem` headers, `CMakeLists.txt`, `tests/fixtures/mem_planner/*`, `tools/lint`,
  `tools/gate`, source docstrings)   are comment citations of the documents, not reads, and stay as they
  are — noted here so the manager can ask for a tree-wide comment sweep as a separate tidy pass if
  wanted (it would touch 17 files / 21 comment lines for zero behaviour).

### trace.py --check on this tree (rc 0)

```
spec trace: 129 rules, 129 DECIDED, 0 PROPOSED
coverage: 16/129 DECIDED rules carried by a test, 107 pending, 6 process
trace --check: ok (129 DECIDED rules covered or pending)
```

0 warnings. After step 3's test landed, re-run: still rc 0, 0 warnings, and VER-5 now additionally
appears under covered (its `@rule` tag on the new test; VER-5 stays `process` in spec.lock — no pin
change was needed or made).

## Step 3 — the signing test (commit `7e0b1b3550`)

`tools/test_decisions_signed.py` (new, carries `@rule VER-5`): fails when `docs/spec/DECISIONS.md`
changes without a "Signed: Ken" on the changed entry.

- Mechanism: every entry's line is hashed as it stood at the step-1 move (`BASELINE`: D-001..D-039,
  all 39 signed by Ken — the log's own rule is that proposed amendments live on a sign-off list and
  "are not entries until signed"). An entry whose line differs from its baseline, or a new entry, must
  name Ken in its signed cell (the table form of the Signed: Ken line) or the test fails. An entry may
  not be dropped either — the log is single (D-017); a superseded decision is a new signed entry (as
  D-027 supersedes D-002's window), not a deletion. An unchanged entry keeps its signature and passes.
- The baseline-hash design catches committed changes too, not only uncommitted edits in a worktree.
- 8 tests: the real log passes; every real entry is signed by Ken; unchanged/changed-signed/new-signed
  pass; changed-unsigned, new-unsigned and dropped each fail with their own message.

## Files changed (3 commits, named-path `git add`, no `git add -A`)

| commit | files |
|---|---|
| `7308f6f775` (step 1) | `docs/spec/SPEC.md`, `docs/spec/ARCH.md`, `docs/spec/DECISIONS.md`, `docs/spec/MIGRATION.md`, `docs/spec/DECISIONS-p3.md`, `docs/spec/README.md` (6 added) |
| `98b4d053f4` (step 2) | `tools/spec/trace.py`, `tools/test_spec_trace.py`, `spec.lock` (comments only), `.github/workflows/tests.yml` (comment only) |
| `7e0b1b3550` (step 3) | `tools/test_decisions_signed.py` (added) |

## Tests run (one at a time, CPU only, `/opt/llm/saguaro/.venv/bin/python`)

| run | result |
|---|---|
| `tools/spec/trace.py --check` (step 2, before the new test) | **rc 0** — counts above |
| `python -m unittest tools.test_spec_trace -v` | **17/17 OK** (rc 0) |
| `python -m unittest tools.test_decisions_signed -v` (step 3) | **8/8 OK** (rc 0) |
| `tools/spec/trace.py --check` (after step 3, re-verify) | **rc 0**, 0 warnings |

No other test module was run: the plan names none beyond these, and the change surface (trace defaults,
its own test, one new test, two comment lines) is fully covered by the runs above. The first run of
`test_decisions_signed` had 1 failure — a fixture bug in the test itself (a `\n` interpolated inside a
format string split a row's trailing `|` onto the next line, so the new-entry row never parsed); fixed
in the same step before its commit, then 8/8.

## GPU work owed to the manager

None from this plan — it is docs + Python tooling only, and nothing here touches a device. The
GPU-owed list of REPORT-int-14b.md (the merged tree's full CUDA + HIP gfx906 builds and the card-side
checks) stands unchanged.

## Open questions

- **O1** — `ref/` still exists in the worktree (untracked, git-excluded at `info/exclude` line 39) and
  still holds the five originals plus other agent-only material. This plan did not remove it: the
  exclusion is shared config outside the worktree, and other branches' plans may still reference it.
  Once every branch has merged this, the manager may want `ref/`'s SPEC/ARCH/DECISIONS files dropped
  from the exclusion's reason-for-being or pruned; nothing in-repo reads them any more.
- **O2** — the 21 comment citations of `ref/ARCH-saguaro.md` / `ref/SPEC-saguaro.md` /
  `ref/PLAN-migration.md` scattered through sources (see step 2) now name a path that no longer feeds
  anything. Harmless, but a tree-wide comment sweep to `docs/spec/` would be a tidy follow-up PR.
- **O3** — `docs/spec/README.md` describes the signing test by name (`tools/test_decisions_signed.py`);
  the README landed in step 1 and the test in step 3 of the same run, so the reference is forward-
  looking for one commit. If the steps are ever cherry-picked out of order, keep step 3 with step 1.

## Rules checked

VER-1, VER-3 (the spec trace and spec.lock's obligations — `trace.py --check` rc 0, the lock's 129
lines untouched, the pending list and pins unchanged); VER-5 (the decision log is single and Ken alone
signs — the new `tools/test_decisions_signed.py` enforces it, tagged `@rule VER-5`, and D-017's
"single log" backs the no-deletion rule). No code rule's behaviour changed: the only functional edits
are the trace's file defaults and its test's fixture paths.

## House rules

No GPU, no engine, no `nvidia-smi`; no path outside the worktree (temp output under `scratch/`);
relative paths only; no `cd`, no `git stash`, no `git add -A` (every commit names its files); the plan's
test modules run one at a time; `serve/qfn_engine.py` untouched; no sub-agents; no questions asked;
no attribution lines.