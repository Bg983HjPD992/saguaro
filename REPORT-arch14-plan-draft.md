# REPORT-arch14-plan-draft

Task: read `PLAN-arch14-plan-draft.md` (and `ref/`), carry it out, report, commit. Unattended, CPU-only,
no GPU work, everything inside this worktree.

## What changed

One new file: `docs/design/arch14/PLAN-DRAFT.md` (318 lines, committed as `70406090c`). It is the 1.4 plan
drafted from the local arch14 inventories, in the five phases the task plan names:

1. one platform layer + runtime CPU dispatch + version handshake (~306–466 agent-hours)
2. per-arch kernel libraries + PTX fallback (~96–158)
3. on-disk format versions + migrations + legacy renames (~90–138)
4. binaries + CI (~54–92)
5. setup/config UX (~28–44)

Each phase has its work items (with source inventory and `file:line` anchors carried over from the
inventories), rough agent-hours, dependencies, risks, and a "what must be measured on cards" list for the
manager. Plus a grand-total table (~574–898 agent-hours), an ordering note (the renames can run parallel to
the platform work once the namespace decision lands), and 18 carried open questions.

The file had to be `git add -f`'d: the repo's `.git/info/exclude` ignores `PLAN-*.md` at any depth; the task
plan explicitly requires this doc committed ("Commit the doc only"), and the sibling inventory branches
committed their `docs/design/arch14/` docs the same way.

## What was read (no code changes)

- `PLAN-arch14-plan-draft.md` (the task) and `ref/` (glm.py, ling.py, load.py, upstream-llama.cpp — reference
  material; the inventories confirm `ref/` writes nothing the engines read, so nothing to plan around).
- `docs/design/arch14/SUMMARY.md` on `saguaro/q1-arch14-summary`.
- All nine inventory docs on the `saguaro/q1-arch14-*` branches: build-flags, cpu-simd, dependencies,
  gpuless-ci, handshake, arch14-kernel-libs, legacy-names, ondisk-formats, arch14-platform-dup. Copies kept
  under `scratch/arch14/` (gitignored) for reference during writing.
- Finding: the SUMMARY's OQ-0 ("ondisk-formats inventory missing") is stale — that inventory has landed on
  `saguaro/q1-arch14-ondisk-formats` (tip carries a REVIEW-RESULT: MERGE-WITH-NITS), so phase 3 of the draft
  is planned from the real inventory. The draft notes this.

## Tests run and results

None. The change is a single documentation file; the task plan says "Commit the doc only", names no test
modules to run, and no code was touched. Nothing was built, nothing executed (no GPU, no CPU tests — there is
nothing to test in a markdown file).

## GPU tests left to the manager

None were triggered by this task (no code changed). For the record, the draft's per-phase "what must be
measured on cards" lists are the manager's work items when the plan is executed; the standing GPU test set
they refer to is `gpuless-ci.md` §5 (top-level ctest GPU block, qfn GPU block + prefill + native_expert
parity, Metal herds beyond the three CPU tests, `dequant_bf16_test`, `tools/ci/` T1, `tools/card_tests/`,
the accuracy card half, nightly GPU runs, the 18 orphan `tests/` programs).

## Open questions

The draft carries 18 (its "Open questions" section), condensed from every inventory's OQ list. The ones that
block plan execution, in order:

1. Shared namespace / include-tree name (`saguaro::` / `include/saguaro/`?) — blocks the rename and the
   platform layer's shape.
2. MSVC or GCC/Clang-only for the model engines — decides whether the empty `target()` path is a real gap.
3. ggml-cpu in scope, or replaced by the shared core layer?
4. `maya-metal` keep-or-rename and the `maya:*` metrics namespace (product + dashboard calls).
5. The wire release-window rule for the dual-read/dual-route migrations (C122 precedent is the model).
6. `indexedDB.open("maya", 1)` — migrate or fresh (user chats).
7. The three raw expert-profile formats (DS4/MM3/IK2, no magic no version): header-with-migration or frozen
   size-only contract — must settle before any rename of those files.
8. PTX/JIT fallback: embed virtual-arch PTX (measure first-run cost) or stay SASS-only with declared refusal.

Plus smaller ones (the missing `expert-profile-qwen4.bin` reference, DSE1-vs-HYE1 engram convergence, the two
pack containers, `SAGUARO_GLM_SLOT_KEEP` on stock installs, the never-committed `tests/CMakeLists.txt`, the 18
orphan test programs, `strata_kq` runtime isolation, the two upstream pins, the four dead references).

## Notes / deviations

- The task plan's inner line "never commit REPORT/PLAN files" conflicts with the run instruction to write and
  commit this REPORT; the run instruction was followed (this file is committed with `-f` for the same
  ignore-pattern reason). The PLAN file itself (`PLAN-arch14-plan-draft.md`) was not committed, per both.
- Base verified: this branch sits on `saguaro/dev` @ `ec20e9978`, the inventories' stated base.
- Commits: one named-path commit for the doc (`70406090c`), one for this report. No attribution lines.