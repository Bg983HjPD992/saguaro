# REVIEW-RESULT audit-135 - MERGE-WITH-NITS

The range ec20e9978..HEAD (267 commits, 118 files, +11146/-476) reviewed against PLAN-audit-135.md and
REPORT-audit-135.md, read-only per REVIEW-BRIEF.md; this file is the one write (it replaces the int-135e
review's content, which stands in history at de15649af - the file is tracked, so a plain named-path add
updates it, the 846034be8 precedent; its exclude pattern sits at info/exclude line 42, confirmed via
`git check-ignore --no-index`, the file itself never read - the shared gitdir lives outside this
worktree). The integration portion (ec20e9978..de15649af, 264 commits) was reviewed in two prior passes
(135d: ef4f9d10a FIX-FIRST then 6b22f4d10 MERGE-WITH-NITS; int-135e: de15649af MERGE-WITH-NITS - all in
history) and is re-checked here only for the brief's cross-cutting items and the report's claims about it.
The unreviewed delta is de15649af..HEAD - 3 commits: 5172c5b1f (the stall-gate int cast, the tip of
saguaro/q1-int-135e), 3ef10e6cd (the SETTINGS.md fix), d67773733 (the report) - checked in depth below,
with the report's five items and its topology table re-verified claim by claim. One carried nit (N1, the
pending branch's clang-cl de-duplication - untouched by this delta); the rest INFO. Nothing blocks.

## The delta, checked with file:line

1. **5172c5b1f - stall gate (tools/card_tests/stall_gate_run.py:69).** The bug is real and the fix is
   right. Pre-fix, `need_chars * scale` is a float (`scale = target_tokens / n`, :68; `need_chars =
   target_tokens * 4`, :63), `float // int` stays float, and `_FILLER * float` raises - I reproduced the
   pre-fix line's TypeError ("can't multiply sequence by non-int of type 'float'") and swept the fixed
   line against the intended truncation over 20,000 random (target, n) pairs: 0 mismatches, the slice
   length exactly `int(need_chars * scale)` every time (scratch/review-stallgate-check.txt). The identity
   `int(x) // L == int(x // L)` holds for every reachable input (x >= 0; the branch is guarded by
   `n > 0`, :67, and target_tokens > 0), so the repeat count is what the line meant. The changed line
   sits inside the second-sizing-pass branch (:67-72, taken only when the first measurement is off by
   >10%), so the common path is byte-identical, and the first pass (:64) is integer arithmetic,
   untouched. Card-harness only - no engine or server file, no switch, no new output line or lock; the
   commit's "voided the run's big-prompt step" matches the crash site. This commit post-dates the
   int-135e review (its parent is de15649af, 10:40 vs 10:21) - it is new-since-last-review code,
   reviewed here; it is the saguaro/q1-int-135e tip (verified), so the report's base choice stands. The
   live big-prompt step rides the next stall-gate card run (the manager's list, below).
2. **3ef10e6cd - docs/SETTINGS.md +4/-0.** Every element verified. Placement: SAGUARO_SLOT_TAKEOVER at
   docs/SETTINGS.md:2273 (after SLOT_ADMIT_CHUNK :2272), SAGUARO_BURST_EDIT at :2282 (after SOLO_IN_PLACE
   :2281), SAGUARO_KV_ELASTIC_VRAM at :2292 and SAGUARO_KV_RESIDENT_ELASTIC at :2293 (after
   KV_VRAM_ELASTIC :2291) - the report's claimed lines exactly; each row the table's 3-cell format, no
   existing row touched (numstat 4/0). Defaults and descriptions against source, all exact: BUDGET 1 /
   QUEUE 4 (slot_takeover.hpp:21-25 budget_from_env_text, :32-41 queue_cap_from_env_text, "past the cap
   the serial copy runs" :35-36); KV_ELASTIC_VRAM off ("unset, empty or 0: off - the resident window
   stays --kv-resident", kv_elastic_vram.hpp:43-46), STEP 8192 (:52-61), LOG_S 5 with 0-every-change
   (:144-147), "off until the card A/B" (:26); KV_RESIDENT_ELASTIC off with the one-line fallback
   (generate.cpp:6258-6284 - the --kv-resident / serve-mode / VMM reasons verbatim), STEP 8192 / MAX 0
   (kv_resident_elastic.hpp:15-16, :37, :42-54), "byte for byte" quoted from docs/design/kv-vram-elastic.md:94;
   BURST_EDIT 0-off (generate.cpp:15004/:28922 - only `=1` arms it), +16 within 512
   (suffix_drafter.hpp:51-52, kRelockBonus/kRelockWindow), the streak semantics (draft_policy.hpp:81-90,
   kBurstStreak=2) and the verify-exact/reorders-only claims (draft_policy.hpp:86-87,
   suffix_drafter.hpp:49-51), unit-tested off-card (draft_policy_test.cpp:9). The test counts are exact:
   55 `check(` call sites in kv_resident_elastic_test.cpp and 34 in tests/program/kv_elastic_vram_test.cpp
   (56/35 occurrences minus each definition); both registered (engines/qfn/CMakeLists.txt:231-233,
   :519-521). The rows cannot break tools/test_settings_doc.py - I read the test: its checks are one-way
   (serve//saguaro.py reads -> documented, :134-147; ENGINE_CHECKED -> documented, :159-161; TEST_ONLY
   still read, :149-157; no reverse "every row is read" check), so four additive rows for engine-side
   switches fail nothing; the report's AST replication (scratch/audit135/settings_doc_check.py) is
   faithful (same regexes, the lists parsed from the AST, the module not executed). The Qwen4 section
   does reference this table (docs/SETTINGS.md:2588 heading, :2594 "every row ... applies as it is") -
   exact. The 21-token enumeration I reproduced independently (git grep over the code files at HEAD vs
   v1.3.4): exactly the report's 21 (scratch/review-new-tokens.txt), the 10 "already documented" all
   present, SAGUARO_WIN_SYNTAX correctly excluded - read only by tools/test_win_syntax_check.py:120,126
   and tools/win_syntax_check.py:27, the live check skipping without it (:120 skipUnless). The judgment
   call (the report's open question 2) is sound: the four families are user-facing opt-ins the CHANGELOG
   names (CHANGELOG.md:30/:31/:32/:45) whose documented siblings sit in the same table, the rows track
   the CHANGELOG's own wording, and the commit is additive and self-contained.
3. **d67773733 - the report file itself.** No code; its claims are re-checked below.

## The report's claims, re-checked

- **Topology (the report's disclosure section).** All five refs resolve exactly as tabulated:
  saguaro/q1-int-135 = ec20e9978, 135b = 0cf19f656, 135c = 89f6d6ffc, 135d = d047c29e0, 135e =
  5172c5b1f. 135d is NOT an ancestor of 135e, but stall_gate_run.py lands at blob 9425c946d at both tips
  and at 076175bcb (pre-fix) at de15649af - "subsumes 135d's only unique change" verified. ec20e9978
  pre-integration verified: the four named switches absent (git grep at the root) and the 1.3.5 CHANGELOG
  section carries only the Windows line (git show ec20e9978:CHANGELOG.md). The audit branch's chain is
  linear de15649af -> 5172c5b1f -> 3ef10e6cd -> d67773733, and ec20e9978 stays reachable via
  saguaro/q1-int-135. The force-add disclosure is exact: the exclude pattern for REPORT-audit-135.md sits
  at info/exclude line 865 (`git check-ignore --no-index` - the report's "line 865" correct; REVIEW-RESULT.md
  at :42, REVIEW-BRIEF.md at :41, PLAN-audit-135.md at :864, opencode.json at :30, scratch/ at
  .gitignore:22). Hygiene: single author (Ken Sanislo) across all 267 commits, zero attribution trailers
  in any commit body, and each of the three audit-era commits a named-path single-file commit matching
  its message.
- **Item 1 (conflict markers) - CLEAN, re-verified.** My own scan at HEAD: 0 hits for ^<<<<<<<,
  ^>>>>>>>, ^||||||| or a standalone ^={7}$ line anywhere tracked; the ======= hits are C++ comment
  dividers (spot: layer.hpp:110); ref/ is tracked exactly as listed (glm.py, ling.py, load.py,
  upstream-llama.cpp/README.md). (The report's gitignored-files enumeration is incomplete - N6.)
- **Item 2 (CMake duplicates) - verified.** 17 CMake files (count matches); the three cited duplicate
  sites are all pre-existing at v1.3.4: qsa_select_bench (v1.3.4 :706/:717 -> HEAD :737/:748, the HIP
  vs CUDA branches), pool_affinity_test (:2536/:2540 -> :2583/:2587, if(WIN32) vs elseif Linux),
  maya_mmq (:2372/:2423 -> :2385/:2436 with elseif(MAYA_PREFILL_MMQ) at :2413); the external-project
  note CMakeLists.txt:2548-2551 is verbatim ("its targets share names with this project's, so it builds
  as an external project").
- **Item 4 (CHANGELOG completeness) - the mapping is complete; the count is off by the root (N2).** The
  merge subjects at v1.3.4..HEAD yield 41 branch names including the range's own root merge "Merge
  Saguaro 1.3.4 back into dev" (the report's scratch/audit135/merge_branches.txt lists it truncated as
  "Saguaro"); the integration branches are 40 and every one is mapped: 26 carry a CHANGELOG line (the
  report's citations spot-verified - :24, :26, :27, :30, :31, :32, :37, :40, :41, :42, :43, :44, :45, :46
  all present and matching the mapped branch) and 14 carry none, each with a reason matching the merge
  subject's own words (burst-replay / card-prompt-reserve "carries no product change", ci-gpuless-1 /
  win2-ci CI, gate-prod-stop / harness-flock harness, gguf-reader-clash test-only, lowmem-docs-check /
  speeds-mac-mtp / win-docs-135 docs-only, win2-tools / win2-crosscheck-all / win2-drafter-audit
  tooling, win2-hy4 Windows-tier-internal - the tier is unreleased, so no user ever sees the broken
  state). No missing CHANGELOG item.
- **Item 5 (default changes) - verified.** SAGUARO_ELASTIC_IDLE_FAST_S is called out in all three places
  (CHANGELOG.md:24 "defaults to 0 again", docs/SETTINGS.md:2289 "Off by default since 1.3.5", the
  engine's own comment per the 135d review); --ple-io (CHANGELOG.md:37, docs/SETTINGS.md:2475 "auto
  (since 1.3.5; direct before)") and Qwen4's --spec-min-p (CHANGELOG.md:44, with the migration
  migrate_qwen4_spec_min_p at saguaro.py:14167, called :4006/:6559) likewise.
- **Item 3's one prose slip (N4):** "the CHANGELOG names the four parents and three of the companions
  with their defaults" - the CHANGELOG gives defaults for two companions only (SAGUARO_SLOT_TAKEOVER_BUDGET
  1 and _QUEUE 4, CHANGELOG.md:45); :31 names _STEP without a default. The added rows themselves carry
  every default correctly (all verified against source above), so the fix is unaffected.

## The brief's checks

- **Correctness bugs:** none in the delta (the stall-gate fix by reproduction + sweep, the doc rows
  against source). The integration portion stands as the two prior passes left it.
- **Feature OFF / byte-identical paths:** the delta adds no runtime behaviour change - 3ef10e6cd and
  d67773733 are docs-only, and 5172c5b1f changes one line inside a branch that previously always raised
  (the non-second-pass path byte-identical; no switch, no engine or server file - the de15649af..HEAD
  diff is exactly the three files). The range's switch defaults were re-verified site by site in the
  135d/int-135e reviews (cited there with file:line) and are untouched by the delta (no file under
  engines/ or serve/ changed since de15649af).
- **Locks / threads / stdout:** nothing new in the delta (no C++, no server code; the harness change adds
  no output line and no lock). The integration's lock/thread structure (the takeover worker's single
  in_mu acquire, the ending block worker-free, PleTable::mu recursive, the ckpt-usage counters
  serve-thread-only - all cited in the 135d review) is untouched here.
- **Generated file:** serve/qfn_engine.py untouched in the delta; the range's 49+/9- are direct source
  edits of the 135d tree, reviewed there (the int-135e pass verified them). The rule is moot in this
  tree as both prior passes found - the file's own header (serve/qfn_engine.py:3) reads "This file is
  the source: edit it directly", tools/saguaro/extract_qfn_engine.py does not exist (the directory holds
  the rename/migrate tools), engines/qfn/serve does not exist - so the engine/server+extractor workflow
  has no counterpart here, and nothing in the range violates the rule.
- **Tests that exercise the change:** PLAN-audit-135.md names no test module, so none was run - the
  coder ran none (disclosed) and I ran none either. The delta is docs + card harness: the settings-doc
  logic is verified by reading the real test (one-way coverage - the additive rows break nothing), and
  the stall-gate fix by the reproduction/sweep above; its live exercise rides the next stall-gate card
  run. The two new pure headers' unit modules (kv_resident_elastic_test, kv_elastic_vram_test) need a
  tests-on build and ride the manager's list, as the integration's C++ modules do.
- **No outside-repo paths, no secrets:** the de15649af..HEAD diff scanned - no absolute path (/tmp,
  /data, /home, /opt, /proc, /root, C:\) and no secret-like string in any of the three files; the
  report's prose cites in-repo paths only. The range scan stands as the 135d/int-135e reviews left it
  (the card harness's host-protocol files, the isdir-guarded dmtp legacy folder, the fake
  hf_secret_value fixture).

## Findings by severity

- **N1 (LOW, carried from the int-135e review, untouched by this delta, not owed before merge):** the
  closing clang-cl block (engines/qfn/CMakeLists.txt:2779-2797) re-appends the four flags the P6 block
  (:1877-1882) already names for expert.cpp/q2_avx2.cpp; clang accepts the duplicates and the net flag
  set is right, and the pending q1-win-setup-clangcl's N2 (0f2d299b3) pins the de-duplicated shape - keep
  it when that branch merges. Verified untouched by this delta (engines/qfn/CMakeLists.txt is not in
  de15649af..HEAD).
- **N2 (INFO, report prose):** item 4's "41 distinct merged branch names" counts the range's root merge
  ("Merge Saguaro 1.3.4 back into dev", listed as "Saguaro" in scratch/audit135/merge_branches.txt); the
  integration branches are 40 and the mapping is complete (26 with lines + 14 without).
- **N3 (INFO, disclosure gap):** test_repo_tidy is red at HEAD - its regex (tools/test_repo_tidy.py:13)
  matches the three tracked task files (REPORT-audit-135.md, REPORT-int-135e.md, REVIEW-RESULT.md;
  nothing under scratch/ is tracked, PLAN-audit-135.md/REVIEW-BRIEF.md/opencode.json are untracked). The
  disclosed house state - the next merge drops them (93a436141's pattern), as the int-135e review
  predicted - but REPORT-audit-135.md's open question 5 discloses the force-add without this
  consequence. No action owed.
- **N4 (INFO, report prose):** item 3's "three of the companions with their defaults" - the CHANGELOG
  gives defaults for two companions only (SAGUARO_SLOT_TAKEOVER_BUDGET 1 and _QUEUE 4, CHANGELOG.md:45);
  the fix itself is fully accurate (every default verified against source above).
- **N5 (INFO, follow-up, not owed):** the four new families are documented but not in
  tools/test_settings_doc.py's ENGINE_CHECKED (:92-104), so nothing guards their rows - the coverage
  checks are one-way and a future row drop would pass silently. Adding the four parents is a one-line
  test change for a future task; out of this audit's "fix only docs/CHANGELOG gaps" scope.
- **N6 (INFO, report prose):** item 1's "The only gitignored files are PLAN-audit-135.md and
  opencode.json" omits scratch/ (.gitignore:22 - the report treats it separately as the analysis
  artefacts) and REVIEW-BRIEF.md (info/exclude:41 - this review phase's brief, not an integration
  artefact). The intent holds: no integration artefact hides behind an ignore.

## GPU / Windows tests left to the manager (nothing here ran a GPU)

1. The stall-gate harness's big-prompt step on the next stall-gate card run (tools/card_tests/
   stall_gate.sh) - 5172c5b1f's fix is verified by reproduction and inspection only; the live pass is
   the card's.
2. The integration's standing list (the 135d/int-135e reviews) unchanged: the Windows VM build over the
   merged tree + windows.yml, win_syntax_check live over the merged tree, q1-win-setup-clangcl's list
   once it passes review (with the N2 de-duplicated clang-cl block landing with it), the 135d
   consolidated card list including H1's card-run re-verification before the SAGUARO_SLOT_TAKEOVER
   default flip, the C++ unit modules under a tests-on build (expert_parity / native_hadamard_test /
   prefill_mmq_tab_test - and kv_resident_elastic_test / kv_elastic_vram_test now join them, exercising
   the two new pure headers at run time), and running the scratch/build-int-135e-qfn binary (built at
   the int-135e tip, never run).
3. This audit adds nothing GPU-specific: the docs fix exercises no code, and the harness fix rides
   item 1.

## Process notes

Read-only review: the only write is this file (scratch/review-tokens-*.txt, scratch/review-new-tokens.txt,
scratch/review-merge-subjects.txt and scratch/review-stallgate-check.txt are my verification artefacts,
under scratch/ and gitignored there). No test module run - PLAN-audit-135.md names none - verification
was git/grep, reading the real tests (test_settings_doc.py, test_repo_tidy.py), and one scratch
arithmetic sweep. No GPU of any kind: no CUDA/HIP test binary, no engine build or run, no nvidia-smi.
No path outside the worktree read, listed or written - the shared gitdir is outside this worktree
(git rev-parse --git-dir), so the shared info/exclude was queried only through `git check-ignore`
(including --no-index for the tracked files), never read; the report's own scratch artefacts under
scratch/audit135/ were read inside the worktree. Named-path commit of this file only, no attribution
lines.