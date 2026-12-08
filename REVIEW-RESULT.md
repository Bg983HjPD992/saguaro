# REVIEW-RESULT-port-strata-mixed-pack-t4

Verdict: MERGE-WITH-NITS

`git diff ec20e9978..HEAD` is a single commit (091a7941f) adding only
`REPORT-port-strata-mixed-pack-t4.md` (+209 lines); no engine/serve/docs/test file
changed, the tree is byte-identical to base apart from the report
(`git diff --name-only` = the report alone, working tree clean). The coder's verdict —
"NO CODE CHANGED. The cited item does not apply as a port of the cited commit(s)/PR" —
is substantively correct and rests on two solid pillars; one supporting argument has a
gap that does not change the verdict. Two non-blocking items below.

## Findings

### M1 (MEDIUM) — "PR #8661's diff is not readable under the run rules" misreads the rules; the house-way network read was not attempted

REPORT-port-strata-mixed-pack-t4.md:98-108 (echoed in the verdict line :11 and open
question 1 :160) argues PR #8661's diff "is not readable under the run rules" because
its head commit is not in the object store, the plan's cited clone locations are
unavailable, and "the run rules forbid reading or writing outside the worktree, so the
PR cannot be fetched."

The object-store and remote checks are correct and were re-verified here: no commit
message in the store references `#8661`/`pull/8661` (the 21 `8661` hits in
`scratch/all_commits.txt` are all SHA substrings, not messages — `find_commits.py`
searches messages, and an independent message scan of the 32 commit objects newer than
the coder's enumeration found none referencing #8661), and `git remote -v` shows
fork/origin/saguaro, none of them Niko1221/Strata. But the conclusion conflates a
filesystem-path read with a network read. The house way for a public PR's diff is
`gh pr view/diff -R Niko1221/Strata <PR>` — a disclosed network read that the survey
itself used (scratch/REPORT-up-strata-1207.md:11-12: "every commit/PR below was read
from that fetch or from `gh pr view/diff -R Niko1221/Strata`. No path outside the
worktree was read.") and that the sibling dflash2-hip task used for PR #8605 (commit
1f07793fcb: "the PR diff fetched with gh pr view/diff -R Niko1221/Strata 8605, a
disclosed network read of a public PR, the house way the survey and the basalt review
used"). The run rules forbid reading/writing filesystem paths outside the worktree; a
`gh` fetch is not a path read. The coder did not attempt
`gh pr view/diff -R Niko1221/Strata 8661`.

This does not change the verdict: the port is blocked by pillar 1 (the missing K-quant
CUDA fused base, verified below) regardless, and PR #8661's sm_75 K-quant downs
presuppose that same base. But reading the PR's diff would have let the report document
its actual contents with diff evidence instead of prose, and would have closed open
question 1. Recommend the manager run `gh pr view/diff -R Niko1221/Strata 8661` (or
have the coder do so) and fold the result into the report, or record why the house-way
read was declined.

### N1 (NIT) — wrong line citation for the survey's structural note

REPORT-port-strata-mixed-pack-t4.md:28 cites "the report's own structural note (line 5)"
of REPORT-up-strata-1207.md. The structural note is at
scratch/REPORT-up-strata-1207.md:33-42 (section "### The one structural fact that
shapes every call below", the quoted q4lite / different-codebase text at :35-40); line 5
is "listed for the manager at the end). Plan: PLAN-up-strata-1207.md." The substance of
the claim is correct; only the line number is wrong.

## What is correct (re-verified independently at HEAD)

- Pillar 1 — f0193c5da is an increment on the q4lite K-quant fused base our tree lacks.
  Verified: `engines/qfn/src/prefill/moe_fused_iq.cu` has zero `kKqDownGeo`/`kqd`/`kqd4`
  hits; the CUDA `dev_info` sets up only the IQ formats + Q2_0/IQ4_NL (:1312,
  :1317-1319); `gu_covered`/`d_covered` carry Q4_K/Q5_K/Q5_1/Q8_0 only under
  `#if defined(__HIPCC__)` + `kq_on()` (:1340-1357); `native_supported` refuses every
  non-Q2_0 pair on t75 (:1433); the CUDA launch dispatch launches only IQ + Q2_0/IQ4_NL
  (:1538-1548) while the K-quant dispatch is HIP-only (:1455-1531, cases at
  :1510-1511/:1523-1524). f0193c5da's own diff (14 lines in
  engine/src/prefill/moe_fused_iq.cu) references kKqDownGeo/d.kqd/d.kqd4 and excludes
  t75 — all absent here. The base commits cc169b5ea/b1808a0f4/0f5334576 are in the
  object store, dated 2026-12-04. `prefill.cpp:299-315` `fused_ring` names the
  UD-IQ4_XS Q8_0-down case the report cites.
- Pillar 3 — the feature is numerics-changing and its golden/KL gates are GPU runs
  (survey item 4: "Numerics-changing (opt-in)"), which this session may not make.
  Correct.
- Provenance — the cited report was recovered from this repo's git history
  (`git show 14085eb51:REPORT-up-strata-1207.md`), byte-identical to
  scratch/REPORT-up-strata-1207.md (diff clean); no out-of-worktree path was read.
  `tools/qfn/kl.py` exists. Strata is MIT (survey §7 item 5, :482).
- Hygiene — named-path commit, no Co-Authored-By/Claude-Session/Assisted-by trailers,
  the PLAN file is uncommitted, scratch/ is gitignored (`git check-ignore` confirms),
  no GPU/engine/nvidia-smi, no build.

## Vacuous checks (no code in the diff)

Correctness bugs, feature-OFF byte-identity, locks/threads/stdout interleaving, and the
generated-file rule (serve/qfn_engine.py) are all vacuous and pass — the tree is
byte-identical to base except the report. The plan names no test module, so none ran;
none is owed with no change.

## GPU tests for the manager

None owed — no code changed, no switch to grade, no card script (the per-class
exactness+speed rule presupposes a ported change). If the report's §4 new-feature build
(the K-quant CUDA fused base) is ever scheduled, its §5 list applies: T4 sm_75 primary
(the mixed packs' prompt tok/s fused-vs-off + the 36-probe golden top-1/KL gate),
RX 9070 XT gfx1201 build-only, P40 sm_61 build-only, Mac Metal N/A.