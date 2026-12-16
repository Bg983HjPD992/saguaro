# REVIEW-RESULT - ds4-mtp-passes: MERGE-WITH-NITS

Reviewed `git diff 4c1ddb5c4ce038b1bcf9c7d1aa3ca52735c59102..HEAD` (the five commits 3774047150 / 30efb17b7a /
796fe4004d / 1770aa6d62 / 8cb939ea5c + the trailing-newline follow-up 2583596ddf; 7 files, +690/-2, of which the
report is +335 - the code is +355/-2 over the five files, the report's §9 figure checks out) against
PLAN-ds4-mtp-passes.md and REPORT-ds4-mtp-passes.md, read-only. No correctness bug found; the port is faithful to
QFN's design at DS4's block shape and to the plan (the rules behind SAGUARO_DS4_MTP_PASSES default off, verified
tokens exact, the CPU test of the pass grouping, the startup line, the QFN quotes, the card plan). Three NITs, all
latent-divergence or observability-only; none blocks the card batch. (This file replaces the previous task's
committed review of the same name, per the house pattern; the old one lives in git history at the base commit.)

## What was checked (and how)

- **The net diff read file by file**: the new header (src/ds4/ds4_mtp_passes.hpp, 94 lines), the new test
  (tests/ds4_mtp_passes_test.cpp, 191 lines) + its CMake registration (CMakeLists.txt:2260-2264, under
  MAYA_BUILD_TESTS beside ds4_sfx_skip_test, header-only no link - as claimed), the wiring + startup line
  (src/ds4/ds4_main.cpp:45, 514-520, 3579-3613, 5678-5685), the regenerated serve/env_switches.py (one name,
  sort-ordered) and the CHANGELOG 1.3.10 bullet (CHANGELOG.md:47-58).
- **The grouping rules against the model's own gate**: `mtp_pass_group_size` (ds4_mtp_passes.hpp:58-63) mirrors
  `can_draft_multi`'s window term (src/ds4/ds4_model.cu:20936: `n * T > kWin || n * (T + 1) > kWin + 2`) with
  kWin = 16 (src/ds4/ds4_kernels.cuh:22) and kMtpPassWin = 16 (ds4_mtp_passes.hpp:39); traced by hand at T = 5:
  the loop stops at n = 3 (15 rows <= 16, 18 ints <= 18), n = 4 fails both terms - matching the model's gate and
  the test's pin (tests/ds4_mtp_passes_test.cpp:37-64 checks the rule for every T = 1..kWin and a wider window,
  which is the right shape of mirror test for a CPU-only pin). The balanced split (ds4_mtp_passes.hpp:87-90):
  np = ceil(nd/per_pass), base = nd/np <= per_pass always, the remainder to the leading groups - every size in
  1..per_pass, a size of one reachable only at per_pass == 2 with an odd nd >= 3 (traced: T = 8, nd = 3 -> {2, 1},
  the test's case at tests/ds4_mtp_passes_test.cpp:107-109), and the wiring refuses to launch it
  (ds4_main.cpp:3588 `sz < 2 ||`).
- **The wiring's correctness** (ds4_main.cpp:3582-3613): the plan is computed only when `nd > 1 && !one_pass &&
  mtp_passes` (:3582-3584) - so the nd == 1 per-slot arm and the one-pass arm never reach it; each pass is
  pre-checked by the model's own `can_draft_multi` (:3588, signature ds4_model.hpp:387, impl ds4_model.cu:20934-
  20945 - its `n < 2` term makes the wiring's `sz < 2` guard redundant but harmless); `draft_multi`'s call
  (:3601) matches the Model wrapper (ds4_model.hpp:388-389, ds4_model.cu:29643-29646); drafts/confidences land
  via the round's own index map `dix` (:3605-3608), the same mapping the one-pass arm uses (:3618-3621); a pass's
  own failure sets `failed` and breaks into the existing `cancel_all` (:3601-3603, :3689) - the same semantics as
  the pre-existing per-conversation draft loop, which also abandoned earlier passes' work on a later failure
  (:3622-3626); a refused or size-one pass zeroes `tried` for its members (:3593), exactly the old whole-round
  drop (:3611-3613), so the DS4_DRAFT_COST loop below (:3638-3676) and the `any`/step_multi fallback (:3690-3696)
  see the states they saw before. The per-pass `can_draft_multi` re-check after earlier passes ran is sound:
  drafting commits nothing - `draft_multi` parks/unparks seq positions inside its own call (ds4_model.cu:20956-
  20958) and none of `can_draft_multi`'s inputs (sqs positions, `lend_broken`, `dump_d`, max_context) is a
  drafter write.
- **Feature-OFF byte-identity**: with `mtp_passes` false, `mp` is the default-constructed plan (ds4_main.cpp:
  3582-3584 - an empty vector, no allocation, no side effect), `mp.passes` is false, and control falls into the
  `else if (nd > 1 && !one_pass)` arm whose body is the old branch term for term (:3611-3613 - the diff shows the
  old `if` header demoted to `else if`, its two lines unchanged). The nd == 1 arm, the one-pass arm, the
  verification (verify_multi/step_multi untouched - not in the diff), the DS4_DRAFT_COST planning and --spec-eval
  are all untouched. The startup line prints only with the switch on (:5678). Confirmed by reading, and the only
  off-path delta anywhere is the local plan's construction/destruction.
- **Locks / threads / stdout**: no new lock and no nested acquire - the branch runs on the serve loop's own
  round, single-threaded as the path it replaces; the passes run sequentially in the round's order. No new thread.
  The two new startup lines (ds4_main.cpp:5678-5685) go to stderr, the sibling shape (:5675-5677), so the stdout
  stream is untouched; nothing in the branch writes stdout.
- **Generated files**: `serve/qfn_engine.py` - not in the diff (empty), no engines/qfn change, the generator rule
  moot. `serve/env_switches.py` - the scan of `saguaro_env("DS4_MTP_PASSES")` (ds4_main.cpp:520) picks up exactly
  one new name, sort-ordered in the frozenset; re-ran `tools/gen_env_switch_table.py --check` with the venv
  python on this tree: rc 0.
- **Tests that really exercise the change**: the plan names one module - re-run it one at a time on this tree,
  both ways: standalone `g++ -std=c++20 -Wall -Wextra -O1` rc 0, zero warnings, "ds4_mtp_passes_test: all passed";
  and through the build system - `cmake -S . -B scratch/build-cpu -DMAYA_BUILD_TESTS=ON -DMAYA_ENABLE_CUDA=OFF
  -DCMAKE_BUILD_TYPE=Release` rc 0, the `ds4_mtp_passes_test` target rc 0, `ctest -R "^ds4_mtp_passes_test$"`
  Test #73 Passed (1/1). The suite pins the port's rules: the switch reading (==1 on, everything else off), the
  per-pass size against the window rule for every block shape, the shape rule, the plan's shapes (the 4-chat
  round's {2, 2}, five's {3, 2}, seven's {3, 2, 2}, ten's {3, 3, 2, 2}, the ungrouped rounds, the {2, 1} drop),
  the grouping's coverage/contiguity, and the invariants over T = 1..20 x nd = 1..24. It exercises the header -
  the ds4_main.cpp wiring is CUDA-file code no CPU test reaches, covered by the build and the card plan, as the
  report splits it (REPORT §5).
- **The QFN reference**: the report's quotes match ref/mtp_pass.hpp (checked mtp_pass_slot_steps, mtp_pass_drafts,
  MtpPassNo/mtp_pass_no, mtp_pass_gather at ref/mtp_pass.hpp:33-36, 42-48, 73-80, 89-91), and the ref copies are
  byte-identical to the engine's (`diff -q` rc 0 for both mtp_pass.hpp and mtp_pass.cpp against
  engines/qfn/include/strata/core/ and engines/qfn/src/core/) - the report's §3 claim verified.
- **Paths / secrets**: no absolute path and no secret-like string in the code diff (grep over the src/tests/
  CMakeLists/CHANGELOG/serve hunks: zero matches; the report's /opt/llm/saguaro/.venv/bin/python and the CUDA
  include path are documentation of the coder's checks, not code). `git diff --check`: clean. No paths outside
  the repo anywhere in the diff. `git ls-files` carries only REPORT-ds4-mtp-passes.md, the previous task's
  REPORT-int-ds4-1310.md and this file - no PLAN-*/scratch/ tracked.
- **Housekeeping seen**: the worktree was clean before this review; the review's own artifacts (the test binary,
  scratch/build-cpu, the configure/build logs) sit under scratch/, untracked.

## Findings

### NITs (latent / observability-only; none blocks)

1. **`kMtpPassWin` is an unasserted copy of `kWin`, and the call site does not pass the model's own window** -
   ds4_mtp_passes.hpp:39 copies kWin = 16 (ds4_kernels.cuh:22) with no static_assert tying them (the
   ds4_win_shared.hpp precedent, disclosed at REPORT §8 Q3), and the wiring's only call
   `mtp_pass_plan(m.draft_block(), nd)` (ds4_main.cpp:3583) takes the header's default win instead of
   `m.verify_max()`, which returns kWin itself (ds4_model.cu:29568). If kWin ever moves, the plan mis-groups
   against the model's real gate: over-grouping degrades to whole-pass refusal -> plain tokens (safe, but the
   feature silently stops drafting with no log line saying so), under-grouping uses more passes than needed.
   Passing `m.verify_max()` at the call site removes the risk entirely at zero cost; worth the one-line change
   at the next touch.
2. **A refused pass drops its whole membership** - `can_draft_multi` failing for one member (e.g. one
   conversation near its context's end, ds4_model.cu:20939-20943) zeroes `tried` for the entire pass
   (ds4_main.cpp:3588-3595), including members that could have drafted. That is a deliberate deviation from QFN,
   which sends such rounds slot by slot (ref/mtp_pass.cpp:13-15's bounds-differ rule), justified by 1434096fa2's
   measured per-slot loss and disclosed at REPORT §7 item 4 / §8 Q2. Fine to merge as-is; if the P = 4 arm lands
   short of the plan's -5 % target, this is the first rule to revisit (a {3, 1}-style leftover leg is the
   report's own suggested one-rule change).
3. **The report's host-compile claim for ds4_main.cpp is not reproducible inside this review's constraints** -
   REPORT §5's `g++ -fsyntax-only ... /usr/local/cuda-13.1/include` reads outside the worktree, which this run
   may not do, so it is taken from the record, not re-verified. The type-level read is consistent (the include at
   ds4_main.cpp:45; `Model::draft_block/can_draft_multi/draft_multi` signatures at ds4_model.hpp:225, 387-389
   match the call sites' argument types; the ternary's two arms are both `MtpPassPlan`), but the real compile
   gate is the manager's build (REPORT §7 item 1), which this review lists first.

### INFOs

- **The switch reading is stricter than QFN's**: `mtp_passes_env` takes `== 1` (ds4_mtp_passes.hpp:34) where QFN
  takes any non-zero; intentional, matching the sibling `sfx_skip_env` (src/ds4/ds4_sfx_skip.hpp:26) and
  documented (REPORT §3). Worth knowing when reading card logs: `SAGUARO_DS4_MTP_PASSES=2` is OFF.
- **The static-init read** (ds4_main.cpp:520, beside SAGUARO_DS4_SFX_SKIP's at :511) follows the sibling shape
  and is disclosed (REPORT §8 Q5: a future arch-tables member of that name would not reach the gate); the tables
  are empty today, agreed.
- **The report's arithmetic checks out**: +355/-2 over the five code files (the diff's 54 changed lines in
  ds4_main.cpp are +52/-2, matching §2 step 3); the header is 94 lines and the test 191 (§2 steps 1-2); the
  ctest number matches this review's own run (#73).
- **The switch-on-but-not-engaging paths are provably the same code** (REPORT §4's claim): nd == 1 fails the
  plan's gate (`nd > 1`), a one-pass round fails it (`!one_pass`), and a round whose plan refuses
  (per_pass < 2, i.e. T > win or T < 1 - impossible today since the draft gate at ds4_main.cpp:3569 already
  requires draft_block() > 0 and T <= win for any drafting to happen) falls into the old arm. The greedy
  controls at P = 1/2 the manager's runs will confirm on card.
- **The startup line without a drafter** (ds4_main.cpp:5681-5684) prints a nothing-to-group line when the switch
  is on but no DSpark block is loaded - one harmless stderr line, the DS4_DRAFT_COST line's shape as claimed.

## GPU tests owed to the manager (none run here - no card was touched)

The report's §7 list is complete and correctly ordered; this review adds no load of its own:

1. The build: this branch's maya-ds4 (nvcc sm_75, MAYA_NATIVE_EXPERTS=ON, the pinned llama.cpp fetched) - the
   standing precondition, and the first real compile gate for ds4_main.cpp (NIT-3 above).
2. REPORT §6's six runs: P = 1/2/4 x off/on, one server start per run, on the 1214 xs2 cap 32 arm-B config;
   reads = the startup line, the DONE DSpark draft split (run 3's DSpark drafts 0 by construction, run 4's > 0
   wherever four conversations decode together), decode tok/s + acceptance vs the -5 % to beat, the controls'
   byte-equality.
3. The controls' byte-equality at P = 1 and P = 2, on vs off - the switch's "never engages where it should not"
   claim on the real engine.
4. The refused-member smoke (REPORT §7 item 4): a four-chat run with one conversation near its context's end -
   it exercises exactly the whole-pass drop at ds4_main.cpp:3588-3595 (NIT-2).
5. QFN's own pending four-arm A/B (SAGUARO_SFX_SKIP x SAGUARO_MTP_DRAFT_PASSES) is untouched by this branch and
   still owed separately.

## Verdict

**MERGE-WITH-NITS** - no correctness bug; the feature-OFF path is byte-identical (the only delta is a
side-effect-free default-constructed plan); locks/threads/stdout clean; the generated files current (qfn_engine.py
untouched, env_switches.py the generator's output, --check rc 0 re-run); the plan's one CPU test module re-run
one at a time on this tree, standalone and through ctest, all passed; the QFN quotes verified against the ref
copies; no paths outside the repo, no secrets. The three NITs are for the next touch of these files (NIT-1 is a
one-line call-site change worth taking), not a blocker for the card batch.

Review-run housekeeping: REVIEW-RESULT.md the only file written (replacing the previous task's committed review
of the same name) and committed (force-added past the shared info/exclude that names it, the house way); no code
edited; no GPU, no engine, no nvidia-smi; no sub-agents; no questions asked; relative paths only, no cd, no git
stash, no git add -A; this run's artifacts (the test binary, scratch/build-cpu, the configure/build logs) under
scratch/, untracked.