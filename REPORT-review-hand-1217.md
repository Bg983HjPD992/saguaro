# REPORT-review-hand-1217.md - the review run's record

Task: PLAN-review-hand-1217.md - read-only, docs-level review of the manager's hand commits of the night
(int-140b2: 13374702d1 + 71c3973032/2cb9dc67ec; saguaro/q1-int-1311b: merge 211fe52d47), verdict
MERGE / MERGE-WITH-NITS / FIX-FIRST, "only report; do not commit fixes".

## What changed

Nothing in the product. This was a read-only review: no code, no CHANGELOG, no VERSION, no CMake, no test
touched, and no fix committed (the plan's rule). The only files written and committed are the two task
artifacts:

- **REVIEW-RESULT.md** - the review itself. Verdict **MERGE-WITH-NITS**: step 1's code commits are correct
  (the beta.1/beta.2 Ninja bullet move verified CORRECT - byte-identical move, feature merged after beta.1,
  the beta.1 section restored byte-identical to the tagged one; the beta.3 tq.cuh bullet verified TRUE of
  71c3973032, including the "configure_file already does" sub-claim against cmake 3.31.6's own documentation;
  the Mac / One-CMake-build / route-allocation claims check out against the beta.2 tree), step 2's merge
  resolution verified clean (both CHANGELOG entries byte-identical against both parents, zero removals, the
  dense combined diff showing CHANGELOG.md as the only file differing from both parents). The nits are three
  beta.2 changelog bullets that overstate what is live at beta.2 (N1 ledger, N2 planner, N3 settings/tuning),
  each with evidence and a suggested reword - docs-only, block nothing, for the manager to reword before the
  notes go to GitHub Releases. Committed in two steps: 58106a0b6e (step 1), c08f7b3e69 (step 2 + final verdict).
- **REPORT-review-hand-1217.md** - this file.

Both artifacts are named in the repo's shared info/exclude (REVIEW-RESULT.md at line 42,
REPORT-review-hand-1217.md at line 1629) and were committed with named-path `git add -f` - the house way the
tree's own history uses for report files (6a26008042, 8136ddd990, 5dca2e389f).

## Files

- REVIEW-RESULT.md (written; 2 commits)
- REPORT-review-hand-1217.md (written; 1 commit)
- scratch/ (untracked, gitignored - temp files per the run's rules): the extracted CHANGELOG states and
  add-line diffs behind every byte-identity claim - cl-beta1tag.md, cl-pre-beta2.md, cl-beta2.md, cl-beta3.md,
  b1-tag.txt, b1-beta2.txt, ninja-pre.txt, ninja-post.txt (step 1); cl2-base.md, cl2-p1.md, cl2-p2.md,
  cl2-merge.md, add-base-p1.txt, add-base-p2.txt, add-p1-merge.txt, add-p2-merge.txt (step 2).

## Tests run and their results

The plan names no test modules and allows no build; none were run, and nothing used a GPU. Verification was
git-history and file-state comparison, all CPU-only and inside the worktree:

- Step 1 (int-140b2 hand commits):
  - Byte-identity diffs: the moved Ninja bullet (7-line block removed from the beta.1 section == the 7-line
    block added to the beta.2 section - identical); the beta.1 section at v1.4.0-beta.1 vs at the beta.2
    commit (identical - the move restored the tagged state).
  - Ancestry: `git merge-base --is-ancestor` - 632eb5b2ae (ninja-migrate impl) NOT in v1.4.0-beta.1,
    0932f7cb91 (its merge) in beta.1..beta.2, v1.4.0-beta.1 an ancestor of beta.2, 28b22268a7 (BLD-1, the
    tq.cuh line's author) an ancestor of beta.1, 465a52d875 (p1-one-cmake, the shared-build-dir trigger) a
    descendant of 28b22268a7 and inside beta.1..beta.2.
  - The beta.1..beta.2 merge map (105 commits, 13 merges) and each hand commit's stat (CHANGELOG + VERSION
    only; 71c3973032 the one overlay file).
  - Per-claim checks against the v1.4.0-beta.2 / v1.4.0-beta.3 trees: the mac gate entry (tools/gate/run.py
    :31, :110-115 + test_gate_run.py:518), the top build's engine targets (CMakeLists.txt :988/:1005/:1241/
    :1261/:1541/:1748 + add_subdirectory(engines/qfn) :2878/:2899), the raw_alloc lint's scope + the empty
    allowlist, the ledger's eleven owner tags (ledger.hpp:38-40), the reconcile header's "nothing calls this"
    + the absence of any engine/gate caller, the planner header's "today's `--plan` only prints it" + the
    absence of any serve/engine/gate caller, settings.toml's hand-kept header + the tools-only readers, the
    tuning generator's "Nothing reads the header yet" + its inertness pin, and the absence of any engine-side
    "INFO mem=" emitter (git grep across engines/, plus `git log v1.4.0-beta.2 -S "INFO mem"`).
  - `cmake --help-command configure_file` (cmake 3.31.6, installed) read for the beta.3 tracking claim -
    "If the input file is modified the build system will re-run CMake" - nothing configured, built or
    generated; no engine, no nvidia-smi.
- Step 2 (q1-int-1311b merge 211fe52d47): the four-way CHANGELOG comparison (base 84a81a62e8 / p1 264f6ecf4b
  / p2 1aebd21068 / merge 211fe52d47 extracted to scratch/) - the merge-over-p2 additions byte-identical to
  base->p1's (236 lines + 1 blank, 2 hunks, 0 removals), the merge-over-p1 additions byte-identical to
  base->p2's (14 lines + 1 blank, 1 hunk, 0 removals); `git show --cc` listing CHANGELOG.md as the only file
  differing from both parents; the base->p2 vs p1->merge stats agreeing file for file (10 files, +605/-6 vs
  +606/-6, the delta the one blank line).

All checks passed. The only findings are the three overstatements (REVIEW-RESULT.md N1-N3), report-only.

## GPU tests left to the manager

None new from this review - nothing was built or run, and the review touched no code. Carried over, unchanged:

- The beta.3 fix's own verification - "a fresh configure of the stock setup's options: it fails without the
  fix and builds with it" - is the manager's, on record in 71c3973032; not re-run here (the plan's no-build
  rule).
- The merged tree's full CUDA + HIP gfx906 builds and the card-side checks REPORT-int-140b2.md lists (the 11
  Not-Run ctest GPU-gated tests included) remain owed to the manager as that report lists them.

## Open questions (for the manager)

1. The three beta.2 changelog bullets (REVIEW-RESULT.md N1-N3) overstate what is live at beta.2 - reword them
   before the notes go to GitHub Releases (the CHANGELOG header says the releases carry these notes)? Suggested
   rewords are in REVIEW-RESULT.md. Report-only per the plan; no fix committed.
2. N1's "the Metrics page reads it" rides on an engine-side INFO mem= emitter that does not exist at beta.2
   (deferred to P2 item 4; 95eb9b5453 called it "the one judgement call for the manager"; route-allocs merged
   without it). Does the manager want the emitter scheduled, or the bullet reworded to name the dormancy?
3. Repo-tidy tension: 7234767350 removed task reports from the tree ("the task reports do not belong in the
   tree") and tools/test_repo_tidy.py's test_no_task_files_tracked fails on a tracked REPORT-/REVIEW- file.
   This task's instructions say to commit REVIEW-RESULT.md and this REPORT, so both are committed here
   (force-added, the house way) - the manager may want them untracked afterwards per the tidy note, or an
   exclusion carved out for review-task artifacts. (Not run here - the plan names no test modules.)
4. Step 1's scope note: the plan's "2cb9dc67ec^..2cb9dc67ec (the tq.cuh CONFIGURE_DEPENDS line removed, ...)"
   literally names only 2cb9dc67ec (CHANGELOG + VERSION); the tq.cuh removal is its parent 71c3973032. Both
   were reviewed (the beta.3 claim describes 71c3973032's change) - flagged so the plan's range notation is
   not read as excluding the fix commit.
5. Step 2's two formatting disclosures (REVIEW-RESULT.md): the resolution's one added blank line and p2's
   bullet repositioned to the end of the 1.3.11 section. Both are inherent to the both-added-same-slot
   conflict and alter no entry content - confirmed acceptable to the manager?

## Rules checked

- Read-only review; no fixes committed (the plan's rule). Only the two task artifacts written + committed.
- No GPU, no engine, no nvidia-smi, no build, no CUDA/HIP test binaries (the run's rule + the plan's
  "No GPU, no build"); CPU-only commands; cmake used for its documented help text only.
- Worktree containment: relative paths only; no path outside the worktree read, listed or written (the
  `git check-ignore` output named the shared exclude's path internally; no outside path was opened by me).
- The plan names no test modules; none run. scratch/ for all temp files (gitignored).
- Named-path `git add` (with -f for the two excluded artifacts - the house way), never `git add -A`; no
  `git stash`; no `cd`; no sub-agents; no attribution lines; a commit after each numbered step (58106a0b6e,
  c08f7b3e69) and one for this report.