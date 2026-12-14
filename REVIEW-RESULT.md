# REVIEW-RESULT-plan-verify-window-32

**Verdict: MERGE-WITH-NITS**

Reviewed `git diff bb4060d8ad9b2a6fd36d512b2cfeb6c4be53054b..HEAD` (one commit, 47da8e13e3) against PLAN-plan-verify-window-32.md and REPORT-plan-verify-window-32.md. The diff is documentation-only: REPORT-plan-verify-window-32.md, 321 lines, no code. The plan is DESIGN PLAN ONLY, NO CODE, and the deliverable matches: the report was committed alone, as the plan requires ("Commit only the REPORT"). No correctness surface exists to review; the findings below are citation accuracy and internal-consistency nits in the report's prose.

## Plan compliance

- **Scope (plan lines 3, 7-9):** the first excerpt item only (#2448 + #2509); the other bullets (#2246, #1608/#1611) are context and were correctly left out of the design.
- **Deviations, both disclosed in REPORT §0 (REPORT:7-9):** (a) the cited source report (`/data/llm/saguaro-q1-up-sweep-1213b/REPORT-up-sweep-1213b.md`) was not copied into the worktree, and (b) no upstream PR code was fetched (`gh api` / `git fetch`). Both steps the plan asks for are impossible under the run's own rule ("never read, list or write any path outside" the worktree); the deviation is recorded, the design is built from the tree's own code and docs, and the plan's enumeration is quoted verbatim so the manager can re-judge the interpretation. Acceptable.
- **"Commit only the REPORT":** satisfied — `git diff --stat` over the range shows exactly one added file; the working tree is clean.
- **One interpretive dependence the manager should know:** with the upstream issues unreadable, the report's conclusions rest on the plan's one-line enumerations. "#2509 ... full-draft batch rounds" is read as "the policy runs on batch rounds" (REPORT:116, :172-178), and "#2448 ... takes 32 rows" as "a 32-row window is reachable" (REPORT:139-155). Both readings are plausible and the underlying facts check out (below), but if the upstream issues meant something narrower (e.g. a policy variant armed only on all-slots-drafting rounds), the "no code change owed" bottom line (REPORT:313) would need revisiting. This is a record item, not a defect.

## Substantive claims — verified against the tree

Every load-bearing file:line in the report was re-read; all are accurate except the four cited below:

- `kVerifyMaxT = 8` — engines/qfn/include/strata/kernels/verify_kernels.hpp:22; `kVerifyWideMaxT = 64` — :29; `kVerifyGraphSlots = kVerifyWideMaxT + 1` — :33; `kResidentPlanEntries = 512` with the 64×8=512 / 640-refused comment — :35-39; `SAGUARO_BURST_WIDE` default-off, read once — :41-51. (REPORT:25-31 ✓)
- `clamp_sample`'s cold-capture exclusion — engines/qfn/src/spec/draft_policy.cpp:134-144: `cost_n_[bk_][t] == 0` returns the guess from other widths, else clamps to 2× known. Exactly as cited (REPORT:127-130).
- `set_robust` — engines/qfn/include/strata/spec/draft_policy.hpp:64; armed by the engine at generate.cpp:16174 and :30231 (`policy.set_robust(spec_cost)`, i.e. under SAGUARO_SPEC_COST — REPORT:133's paraphrase is fair).
- DraftPolicy in the batch path: `policy.choose(T, k, sfx_match)` at generate.cpp:28004-28005, :30419-30421, :30438-30441, :30447-30449; `policy.observe`/`observe_probs`/`observe_chain` at :28384-28389 and :30628-30630. (REPORT:112-114 ✓ — so #2509's "policy on batch rounds" half is indeed already done.)
- The bet's constants: `kBetStep = 8`, `kBetSlack = 0.25`, `kBetHold = 4`, `kBetFloor = kVerifyMaxT` — draft_policy.cpp:41-44; rise/halve/hold logic at :86-107; `cap = min(max_t_, t_bet_)` at :218. The report's width sequence 16..64 and "halve, floor 8, hold 4" (REPORT:52-56, :145-151, :162-166) match.
- Bet arming gated on both switches: `if (burst_edit && burst_bet) policy.set_bet(true);` at generate.cpp:16166 and :30213 (REPORT:51's substance ✓, wording stale — see N2).
- burst-b2 step 1's constants: `kMaxWindowEntries = 640` — engines/qfn/src/core/expert_source.cpp:5516-5517; `kMaxSplitMulti = 512` — engines/qfn/include/strata/kernels/cpu/pool.hpp:269; `kShape[]` ends at 26.0 — draft_policy.cpp:17-24. (REPORT:39-46 ✓)
- Commits cfdd9e5a1 and 35889996c exist and their messages match the report's summary of steps 1-2 (REPORT:38-58).
- The solo-loop-removal and `--batch 1` citations: generate.cpp:6880-6884, :7101-7117 ✓ (REPORT:107-109). The MTP-passes wiring citations: generate.cpp:7236-7253, :18879-18883, :19015-19017 ✓ (REPORT:92-103).
- The piece-8 finding's citations: `qsa_decode_attn.cu`'s per-row offsets at :163-168 ✓ (grid citation off by two lines — N1); the finding itself was already adjudicated sound by the burst-b2 review (08d1ae41d8) and REPORT:64 restates it correctly.

## Brief checklist

- **Correctness bugs:** none — no code in the diff.
- **Feature OFF byte-identical:** not engaged (no code). The report's claims about off-behaviour (REPORT:31, :58, :94) were spot-checked and are consistent with the tree (the switch-off branches at verify_kernels.hpp:45-51 and draft_policy.cpp:77).
- **Locks / threads / stdout interleaving:** not engaged.
- **Generated file:** `serve/qfn_engine.py`, `serve/` and `tools/` untouched — confirmed by `git diff --stat` (one file, the REPORT).
- **Tests:** the plan names no test module, so none was run (per the brief's "run ONLY the test modules the plan names"). Nothing code-wise needs exercising.
- **Paths outside the repo / secrets:** none in the diff. The `/data/llm/saguaro-q1-up-sweep-1213b` mention (REPORT:9) is the plan's own source citation quoted in prose, not a read. Disclosed metadata read: the shared `info/exclude`'s PLAN-*/REPORT-* lines via one grep over the repository's git common dir (the exclude does not name REVIEW-RESULT.md; this file is committed by the normal path) — the sibling reviews' disclosed practice.

## Findings by severity

### LOW

- **L1 — the lazy graph-capture citations point at the wrong code.** REPORT:121 and REPORT:227 cite "verify.cpp:3283-3295" for the capture-on-first-use of a window width; those lines in engines/qfn/src/core/verify.cpp are the GDN conv-commit replay, not capture. The actual mechanism is `Verifier::capture` at engines/qfn/src/core/verify.cpp:3057-3075 (`if (exec_t != nullptr) return true;` then begin-capture). The described behaviour is real and the conclusion (a first-use round's cost is dominated by the capture; `clamp_sample` excludes it) stands, but a reader following the citation lands in unrelated code.

### NITS

- **N1 — qsa_decode_attn.cu grid citation off by two lines.** REPORT:61 cites `:1034` for the `(n_chunks, n_head_kv, n_q)` grid; it is at engines/qfn/src/kernels/cuda/qsa_decode_attn.cu:1036. (The per-row offsets `:163-168` are correct.)
- **N2 — stale "solo loops" wording.** REPORT:51 says the engine arms the bet "in both solo loops only"; REPORT:107-109 of the same report correctly says the solo loops are gone (PLAN-solo-loop-removal). The actual arming sites are the serve loop (generate.cpp:16155-16166) and the one-shot loop (generate.cpp:30205-30213). Carried over from the burst-b2 report's phrasing.
- **N3 — verify.hpp citation for the exec_ arrays is off.** REPORT:226 cites "verify.hpp:678-679"; the `exec_`/`exec_nr_` arrays and the window-size index comment are at engines/qfn/include/strata/core/verify.hpp:711-715.
- **N4 — design-doc line counts off by one each.** REPORT:35-36: docs/design/burst-b.md is 425 lines (report says 426), docs/design/burst-b2.md is 147 (report says 148).
- **N5 — the measurement plan names a script not in this worktree.** REPORT:185, :290 reference "the manager's `scratch/burst-b2/run.sh` or equivalent"; `scratch/` is empty here (it is gitignored and was authored in the burst-b2 worktree). The report does call it "the manager's", and the burst-b2 report records its creation, but a reader of this worktree alone cannot find it — worth a pointer to REPORT-burst-b2.md §"card test" when the manager picks this up.

## GPU work left to the manager (none run here)

The report's own deliverable is a card-measurement plan (REPORT §3.3, §7); per the run rules no GPU binary, engine or load was touched. For the manager's list:

1. The bet's width distribution + speed A/B (`SAGUARO_BURST_EDIT=1 SAGUARO_BURST_BET=1` vs `=0`, `SAGUARO_SPEC_TRACE`) on T4 ×4, P40, RX 9070 XT, Metal, agent workloads — the report's gates at REPORT:191-194 / :296-299.
2. Confirm `SAGUARO_SPEC_COST` is on in the measurement runs (REPORT:309, open question 7) — without it `clamp_sample`'s cold-capture exclusion is inert and the first use of each width prices it out.
3. The burst-b2 review's standing card list (the four-arm A/B with L1's round-count caveat, `expert_multi_test` on AVX-512, `resident_plan_parity` on a card, sm_61+HIP compiles, T=64 VRAM vs batch_graph_bytes) still applies to the wide-window machinery this report builds on.

## Bottom line

The diff is a design-only report that correctly concludes no code change is owed for #2448 or #2509: the wide verify window (cap 64), the AIMD bet (32 legal), DraftPolicy on the batch path, and the cold-capture exclusion all exist in the tree and were independently verified here. One LOW (a wrong line citation for the capture-on-first-use mechanism) and five nits (two more stale citations, one stale "solo loops" phrase, two off-by-one doc counts / missing pointer). None blocks the merge; the report's conclusions do not depend on any of the mis-cited lines. MERGE-WITH-NITS.

Review ran read-only in-worktree: git reads, source reads only — no test modules were named by the plan, so none was run; no GPU, no engine, no sub-agents; no code edited; REVIEW-RESULT.md the only file written and committed; one disclosed metadata read (the shared info/exclude, above); relative paths only, no cd, no git stash, scratch untouched.