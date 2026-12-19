# REVIEW-RESULT.md - review of saguaro/q1-p4-split-map-3 (p4-split-map-3, the third map pass)

VERDICT: MERGE-WITH-NITS

Reviewed `git diff ba4dc3f9bb7b83bda264738a753e92c64870262a..HEAD` (one commit, f36ed89ac) against
PLAN-p4-split-map-3.md and REPORT-p4-split-map-3.md. The diff is the report alone (525 added lines, no source file,
serve/qfn_engine.py untouched - `git diff ba4dc3f9b..HEAD -- serve/qfn_engine.py` is empty), so there is no code
correctness, no feature-OFF behaviour, no locks/threads/stdout-interleaving and no generated-file surface to check;
those items are n/a for a documentation-only survey. Everything below is report accuracy. I re-ran both plan-named
checks (CPU only): `tools/gen_region_map.py --check` rc=0 and `cmake --build scratch/build-cpu -j 32` rc=0 (cache
verified SAGUARO_ENABLE_CUDA=OFF, SAGUARO_ENABLE_HIP=OFF; cpu_build.log holds 154 "Built target" lines, zero
warnings, zero errors). No test modules are named by the plan; none were run. No GPU binary, no engine, no
nvidia-smi; the GPU-owed list is the report's own section 10.

Rules checked: none touched (no code changed, so no SPEC rule applies; plans/arch-next/SPEC-saguaro.md is not
present in this worktree).

## Plan conformance

Every numbered requirement of PLAN-p4-split-map-3.md, each marked against the single deliverable commit f36ed89ac:

| # | Plan item | State |
|---|---|---|
| 1 | Base rel-140b9 with units 9/13 read as-if-merged from their review branches | done (f36ed89ac) - rel-140b9 = ba4dc3f9b verified as the branch tip and the base commit; unit-9 tip 67d6ad059 and unit-13 tip c49076de7 verified on their branches; the as-if arithmetic (32,311-156-585 = 31,570; main 2760-31570) checks |
| 2 | Read-only survey, no code moves | done (f36ed89ac) - the diff touches REPORT-p4-split-map-3.md only |
| 3 | Same method and sections as ref/REPORT-p4-split-map-2.md | done (f36ed89ac) - sections 1-7 and 9-12 mirror map-2's 1-7 and 8-11 in the same order, plus the plan-required new section 8 |
| 4 | Region map of engines/qfn/src/program/generate.cpp: regions, lines, what each touches | done (f36ed89ac) - section 4's table; 88 rows = the 91 first-map regions less R04/R11/R12; boundary spot-checks pass (see verification notes); two off-by-one/approximation notes below (findings 4, 5) |
| 5 | The collision landscape | done (f36ed89ac) - section 5; the scratch artifacts verify: unmerged_gen.txt 58 refs, sim_results.txt 45 tips with 13 CONFLICT / 17 CLEAN-nochange / 15 CLEAN-with-spans, matching the table row-for-row; the 39 collision-free cells count exactly |
| 6 | The next six units ranked lowest-collision first, each with region(s), target dir under the ARCH units, size, symbols to make visible, and the expected conflicts between the six | done (f36ed89ac) - section 7; all six carry region, dir (conv/, serve/, serve/, exec/, conv/, sched/ - all among the plan's ten), size, makes-visible list; C1-C7 cover the between-six conflicts; one flaw in unit 16's region cut, finding 1 |
| 7 | How much of main() is left and the realistic number of units to finish P4 item 1 | done (f36ed89ac) - section 8; arithmetic verified (29,396 = 32311-2916+1; 28,811 = 31570-2760+1; ~585+289+270 ~ 1,150; 28,811-1,466 ~ 27,300) |
| 8 | Check: gen_region_map --check | done (f36ed89ac) - I re-ran it: rc=0, every anchor resolves, the 10 MOVED regions resolve at their new homes, matching scratch/p4map3/check.txt; but the command line as written in the report fails, finding 2 |
| 9 | Check: the CPU build | done (f36ed89ac) - I re-ran `cmake --build scratch/build-cpu -j 32`: rc=0; CUDA/HIP OFF in the cache; 154 targets; zero warnings/errors in scratch/p4map3/cpu_build.log |
| 10 | REPORT-p4-split-map-3.md committed (git add -f) | done (f36ed89ac) - the file is tracked; the force-add rationale verifies exactly: the shared info/exclude line 1971 names this file (`git check-ignore -v --no-index` matches `.git/info/exclude:1971:REPORT-p4-split-map-3.md`) |
| 11 | Named paths, plain messages, no attribution, no push | done (f36ed89ac) - one file in the commit; the message is plain with no Co-Authored-By / Claude-Session / Assisted-by lines; `git branch -r --contains f36ed89ac` is empty (unpushed) |

No required item is absent and nothing was left undone by the coder, so the verdict is not held down; the findings
below are accuracy nits on a survey document, none of them a plan item.

## Findings, by severity

### 1. LOW - unit 16's region cut (R72) splits the adm_multi_run lambda; the unit is not executable as a contiguous move

REPORT-p4-split-map-3.md:161 (the R72 row) and REPORT-p4-split-map-3.md:382-388 (unit 16: "R72, current 23647-23893
(247 lines). Contents: ... adm_multi_run") place the R72/R73 boundary at 23893, inside a single lambda. At HEAD,
`adm_multi_run` spans engines/qfn/src/program/generate.cpp:23790-24776 - verified by a string/comment-aware brace
count and in agreement with the tool's own anchor extent (`R72 adm_multi_run [lam] def@23790 range 23790-24776`).
Every R73 content named at REPORT-p4-split-map-3.md:162 is nested inside that body: br_tick @23877, ms @23894,
GateOff @23943, take @24042, make_piece @24131, queue_pieces @24265, finish @24324, at @24453, cy_done @24501.
Moving 23647-23893 would cut the lambda in half; unit 16 must take the whole of adm_multi_run (23647-24776, folding
in R73's contents - still collision-free, since R73's cell is "-" too) or the cut must be re-drawn first.

This is inherited, not introduced: the first map drew the same split (scratch/p4map3/P4-SPLIT-MAP.md's R72/R73 rows),
and map-2 carried the same contradiction in its own row - ref/REPORT-p4-split-map-2.md:164 lists
"`adm_multi_run` (22654)" as an R72 content while R72's range ends at 22618. Report-3's stated method ("Region ranges
are the map's cuts carried through the mapping", REPORT-p4-split-map-3.md:68-69) is why it survived. It does not
touch the six units' parallelism claim (the six are region-disjoint, and R73 is not among them), but the unit-16
implementer will hit it immediately, so it should be dispositioned before unit 16 is dispatched - the manager should
note that unit 13's branch is also still moving (finding 8), so re-verify at dispatch either way.

### 2. LOW - the gen_region_map command as documented in the report fails; the check itself passes only on the plain invocation

REPORT-p4-split-map-3.md:457 documents `tools/gen_region_map.py --file engines/qfn/src/program/generate.cpp --check`
with rc=0. Re-running that exact command gives rc=1, "10 anchor(s) missing" (R04/R11/R12/R18/R19/R22/R24/R31/R35/R63
reported MISSING). Cause: tools/gen_region_map.py:306 does `path = Path(args.file)` - a relative Path - while the
MOVED lookup at tools/gen_region_map.py:280 is gated on `path == DEFAULT_FILE` (absolute, tools/gen_region_map.py:42),
so an explicit relative `--file` silently disables the MOVED resolution. The plan-named check does pass: the plain
`tools/gen_region_map.py --check` gives rc=0 with all 10 MOVED regions resolving at their new homes (the "moved:"
lines match scratch/p4map3/check.txt), and an absolute `--file` also gives rc=0. The report's substantive claim
(section 3, REPORT-p4-split-map-3.md:73-75) is true; only its recorded command line is wrong - it should read without
`--file`, or with the absolute path.

### 3. LOW - false claim that docs/dev/ does not exist in this worktree

REPORT-p4-split-map-3.md:47-48 says the first map was taken via
`git show saguaro/q1-p4-split-map:docs/dev/P4-SPLIT-MAP.md` because "docs/dev/ does not exist in this worktree; the
map lives only on that unmerged branch". Both halves are false: docs/dev/P4-SPLIT-MAP.md is tracked in HEAD
(`git ls-files docs/dev/` lists it; last touched by 3109b13c1, an ancestor of HEAD) and is byte-identical to the
scratch copy (`diff -q docs/dev/P4-SPLIT-MAP.md scratch/p4map3/P4-SPLIT-MAP.md` clean). The directory's mtime
(Dec 19 08:03, checkout time) predates the report commit (09:28), so it was there while the report was written.
No data harm - the copies are identical - but the Files section's justification is wrong.

### 4. NIT - off-by-one in the R41/R42 re-anchoring note

REPORT-p4-split-map-3.md:71 says "disk_checks_of's admit lambda runs to 13394, spill_from (R42's anchor) starts at
13395". Actual: the preceding lambda's closing `};` is at engines/qfn/src/program/generate.cpp:13395 and
`auto spill_from = ...` is at :13396 (the tool reports `R42 spill_from [lam] def@13396`). One line off in both
halves; the report itself flags this cut as approximate (REPORT-p4-split-map-3.md:70-71), and unit 14's spec
(REPORT-p4-split-map-3.md:356-357) repeats the 13394/13395 numbers.

### 5. NIT - the six-unit total "~1,466 lines" disagrees with unit 14's own size

REPORT-p4-split-map-3.md:438 sums the six at "~1,466" lines, which uses the table's R41 row count (215, the cut at
13377); unit 14's spec (REPORT-p4-split-map-3.md:356) says ~232 with the boundary explained (13394), and with 232
the six sum to 1,483. The two numbers are reconcilable (the table row explicitly carries map-2's cut) but the report
never says so; a reader adding the six section-7 sizes gets 1,483, not 1,466.

### 6. NIT - duplicated header row in the section-5 table

REPORT-p4-split-map-3.md:194-197 repeats the `| branch | tip | unmerged | merge | top regions touched (lines) |`
header and its separator twice in a row. Cosmetic.

### 7. NIT - the scanned-ref count does not reproduce today

REPORT-p4-split-map-3.md:184 says "Every q1- ref (local + remote, 1,399) was scanned". The scan's own pipeline
(`git for-each-ref --format='%(refname:short)' refs/heads refs/remotes | grep "q1-"`, per
scratch/p4map3/scan_branches.sh) counts 1,420 today. Refs are a moving target in this repo and the report itself
records drift during the pass (int-14i's tip, REPORT-p4-split-map-3.md:282), so 21 refs appearing or being pruned
between the scan and now is the likely explanation; I could not verify 1,399 against any saved artifact. The
substantive counts all verify: 58 refs with unmerged generate.cpp commits (unmerged_gen.txt), 45 unique tips
(sim_results.txt), 13/17/15 CONFLICT/CLEAN-nochange/CLEAN-with-spans, and the section-5 table matches sim_results
row-for-row.

### 8. INFO - unit-13's branch moved on after the report (expected; status still accurate)

The report records unit 13 at tip c49076de7 (REPORT-p4-split-map-3.md:4-5). The branch has since advanced four
commits to 43938d8cc (the tenth review's REVIEW-RESULT; c49076de7 remains an ancestor). The report's "in review"
status for unit 13 is still true and its tip-drift paragraph (REPORT-p4-split-map-3.md:280-283) claims unchanged
tips only for units 8-12 - which I verified exactly: 9f3ca0bd4 / 67d6ad059 / 529851491 / cffc57256 / 0056e718e are
the current tips of saguaro/q1-p4-unit-8/9/10/11/12. Noted so the manager re-reads unit 13's state at dispatch, not
as a fault of this report.

## Verification notes (what I re-ran and re-checked, all CPU-only, all inside the worktree)

- The diff: one commit, one file (REPORT-p4-split-map-3.md, +525). Working tree clean; scratch/ ignored, uncommitted.
- Base facts: rel-140b9 = ba4dc3f9b (branch tip); generate.cpp 32,311 lines; at 618d88c56b 31,271 (+1,040); the
  base->HEAD diff is 221 hunks with exactly 1,615 context lines (scratch/p4map3/base_to_head.diff) - all exact.
- Line anchors spot-checked against the file: `int main` @2916, the serve loop's `for (;;) {` @25892, file end @32311,
  cy_yield_line @21654 (R67's start), sync_stages @23244 (R71's start) with zero `<<<` in 23244-23646 (the report's
  claim, verified), StagePools @1846 inside R16, yarn_fit @19423 (R59's start), br_env_ms @23647 (R72's start),
  br_gate @23654, fl_take @23661, SAGUARO_KV_ROT @13217 inside R41, the include slot at generate.cpp:42-46 with the
  chunk_plan.hpp include @46.
- Tool/CMake/ledger seats: the strata link line at engines/qfn/CMakeLists.txt:1415; the add_library block from :2218;
  the Metal host-source list at engines/qfn/metal/CMakeLists.txt:148-153 with host_telemetry.cpp @151; the
  tools/test_repeatable_switches.py line numbers in C5 are exact (CHUNK@51, DECODE_DRAIN_MS@52, DECODE_MAX_MS@53,
  DECODE_SHARE@54, DECODE_WINDOWS@55, SLOT_ADMIT_MULTI@84, KV_ROT@342, TEST_YARN_REFUSE@714); the MOVED dict's ten
  target files all exist (draft_glue.cpp, registry.hpp, group_policy.cpp x2, host_telemetry.cpp x2, checkpoint.hpp,
  control_vectors.cpp, chunk_plan.cpp).
- Unit commits: df6248e79f (unit 8), 73cf6b502 (unit 10), d55d9edda (unit 12) are ancestors of HEAD; a98d8f161
  (unit 9) touches generate.cpp +44/-200 exactly as recorded; unit 13's branch touches generate.cpp +53/-638 exactly
  and carries engines/qfn/src/exec/split_search.cpp; 3889e3cf4 merges unit 9 into int-14i; 3fb394dc5 (the Metal
  obs/batch_stall.cpp seat) exists; the four int-14h merges (dbf72797a, 1a204b52f, 7f23fb757, 418566fa5) are all
  ancestors.
- Checks re-run: `tools/gen_region_map.py --check` rc=0 (plain invocation - see finding 2); CPU build rc=0 with
  CUDA/HIP OFF in scratch/build-cpu/CMakeCache.txt, 154 built targets, zero warnings/errors in the log. The plan
  names no test modules, so none were run; nothing GPU was touched (no CUDA/HIP binaries, no engine, no nvidia-smi).
- Report hygiene: no absolute paths and no secrets anywhere in REPORT-p4-split-map-3.md (grep for /data, /tmp, /opt/,
  /home is clean); every scratch/p4map3/ artifact the report cites exists; the section structure mirrors
  ref/REPORT-p4-split-map-2.md with the plan-required extra section.
- Verdict rationale: every plan item is done in f36ed89ac (table above); no required item was left or parked by the
  coder; no test was weakened or turned from answered to refused (the plan names none); the diff is documentation
  only, so the code-side checks are vacuously satisfied. The findings are accuracy nits on the survey text - finding
  1 matters for whoever implements unit 16 and should be dispositioned at dispatch, but it is inherited from the
  first map's cut, faithfully carried, and does not unmake any deliverable the plan required.

GPU tests left to the manager: none added by this review - the change under review is a report. The report's own
section 10 list (unit 19's G0 on CUDA/HIP, units 9/13's standing card gates, the sm_75 build check, the 13 CONFLICT
branches' merge decisions) stands as written.