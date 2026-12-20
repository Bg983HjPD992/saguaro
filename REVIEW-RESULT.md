FIX-FIRST

# REVIEW-RESULT.md - the int-14k integration (review of git diff 28355857e..HEAD against PLAN-int-14k.md / REPORT-int-14k.md)

Read-only review of `git diff 28355857e62976f730b1fbaf7f67e1ee9ae9b886..HEAD` (0517248b3; 26 files, +4725/-677;
first-parent: the five plan merges + the CHANGELOG line + the allowlist regeneration fix + the report, plus the
setup-inherited gate-plan-precheck merge 6830757d9) against PLAN-int-14k.md and REPORT-int-14k.md. The verdict is
FIX-FIRST on one ground - F1 below - the brief's binding plan-conformance rule. The technical content is clean: no
correctness finding, no nit, every plan-named check re-run first-hand CPU-only (the CUDA sm_75 builds build-only,
the HIP check clang -fsyntax-only, nothing GPU-run), and F1's fix is a manager action, so ./BLOCKED.md names it
(git add -f) per the task's FIX-FIRST-ground rule.

## F1 - the review gate is unverifiable for spec-pipe-default-check (manager action; ./BLOCKED.md)

The plan's merge list carries "each passed review (plans/q1/CARD-BATCHES.md)". Four of the five branches' review
records are verified in git history first-hand:

- p3-grow-path: f92329d0b is the branch tip AND its round-4 REVIEW-RESULT.md - MERGE-WITH-NITS (git log
  f92329d0b -1 re-read);
- p3-delete-engine-refusals: a0dfd1828's PLAN carries the manager's scope call, "-> review passed (manager)"
  (PLAN-p3-delete-engine-refusals.md:18-22 re-read), closing the 27-round reviews' F1;
- p4-unit-13: the branch tip 659cb2f03 records the manager's mangonel HIP run closing the reviews' sole FIX-FIRST
  ground B1 (91/91 clean) - and this review's HIP check re-verifies it on the merged tree (99/99);
- nc-n0-6: 0e0d27555 REVIEW-RESULT.md - MERGE-WITH-NITS (two documentation-only nits; N1's warning-text nit was
  fixed by the merge resolution - models/nemochonk/CMakeLists.txt's python3-absent warning names
  nemochonk_mqa_test, diff re-read).

The fifth - spec-pipe-default-check (f15178198) - has NO review record: the branch's three commits (794196217,
1ef5b6d70, f15178198) carry none, its tree has no REVIEW-RESULT.md / FIX-REPORT.md (git ls-tree re-run), and the
registry the plan names, plans/q1/CARD-BATCHES.md, has never existed in the worktree or in git history (git log
--all -- plans/q1/CARD-BATCHES.md: 0 commits). The known-absent finding is corroborated in-tree: INT-136-LIST.md:9-12
records the same for its run ("the file lives at plans/q1/CARD-BATCHES.md, outside the repo, with no git copy").
The coder could not verify the gate for this branch and deferred the question to the manager
(REPORT-int-14k.md:196-197's open question: "the review (if owed) and the A/B verdict are the manager's") - a
required item missing or deferred is FIX-FIRST whatever the reason given (the brief's binding rule), and the fix -
queueing the branch's review, or recording the acceptance of the plan-named merge in place of the missing registry -
is a manager action the coder and this reviewer cannot take. ./BLOCKED.md names it.

The merge's substance is fully verified, so nothing in F1 is a code question: the flip commit 1ef5b6d70 is
reverted - spec_pipe's default is false in config/settings.toml:742 and engines/qfn/include/strata/core/kernel_settings.hpp:26,
and every file the flip touched (settings.toml, kernel_settings.hpp, docs/SETTINGS.md,
tools/test_settings_schema.py, tools/card_tests/spec_pipe_exact.py, CHANGELOG.md) is byte-identical to base (git
diff 28355857e..HEAD over them: empty); bench/spec-pipe-ab/run.sh + spec_pipe_ab.py are byte-identical to the
step-2 commits (git diff 794196217 HEAD over them: empty - the flip's two-line header tweak reverted with the
commit); REPORT-spec-pipe-default-check.md kept per the plan's "only the enable-conditions report and the A/B
script"; the merge adds only those three files over its first parent (git show 1e152b8fb --stat: 3 files, +930).
bash -n run.sh + py_compile spec_pipe_ab.py re-run rc 0. What lands is inert: no build target, no runtime path,
no default change.

Unblock: the manager either queues the spec-pipe-default-check branch's review (three commits; the surface is this
section) or records the acceptance of the plan-named merge - the plan names it with its exact scope and every
constraint is verified satisfied - in place of the missing registry. Either closes F1; the integration then merges
as it stands, no coder work.

## Plan conformance

| # | PLAN-int-14k.md item | state | evidence |
|---|---|---|---|
| 1 | Base: int-14j (after it) | done | review base 28355857e; the worktree sits on it, tree clean |
| 2 | Merge p3-grow-path (the Broker) | done | already in base: f92329d0b is an ancestor of 28355857e (git merge-base --is-ancestor re-run); the report's "verified an ancestor" (REPORT-int-14k.md:16-17) confirmed |
| 3 | Merge p3-delete-engine-refusals (row 5 only, manager scope call) | done | aa31ba313; row 5 only: slot_grow_or_end's tail (generate.cpp:18843-18855) carries no ram/vram classification, no refusal wording, the neutral "waits at %lld tokens" line inside the bwait_mem gate, the BWAIT once-per-wait gate and return 2 intact; the scope call recorded in the branch PLAN (a0dfd1828) |
| 4 | Merge p4-unit-13 | done | d8d7a1556; the R30 move: split_search.{hpp,cpp} byte-identical to the branch tip (git diff 659cb2f03 HEAD over them: empty), the include at generate.cpp:53, the 33-field state + run_split_search entry at :6080-6116, the 11 qualified call sites, the qfn + metal CMakeLists source additions, gen_region_map's R30 row (tools/gen_region_map.py:260), the env allowlist's 9 split_search.cpp pairs (check_env_ban rc 0 re-run: 3128 reads, 2275 pairs) |
| 5 | Merge nc-n0-6 | done | 80be0a09c; the seven mqa files byte-identical to the branch tip 18a797392 (diff empty); the CMakeLists union on HEAD's structure (mqa.cpp every build, mqa.cu + mqa_launch.cu in NEMOCHONK_KERNELS_GPU_SRC so the HIP LANGUAGE list carries them); the nemochonk CUDA build rc 0, 0 warnings, nemochonk_mqa_test + nemochonk_mqa_device_test built and linked (build-only) |
| 6 | Merge spec-pipe-default-check (flip stays OFF; only the report + the A/B script; flip commit dropped/reverted) | done | 1e152b8fb; the flip reverted, every flipped file byte-identical to base (evidence under F1) |
| 7 | Each passed review (plans/q1/CARD-BATCHES.md) | MISSING for spec-pipe-default-check | F1: no review record on the branch; the registry never in git history; the other four verified (f92329d0b / a0dfd1828 / 659cb2f03 / 0e0d27555) |
| 8 | Resolve conflicts keeping both sides' intent | done | all five documented resolutions re-read: generate.cpp's row-5 hunk keeps N4's once-per-wait gate + HEAD's vision/memory BWAIT form + the branch's refusal removal; the nemochonk CMakeLists union; the pin's three adaptations (GROW_END anchor, per-site BWAIT lines, fixture's vision_hold - the tail check is stronger, not weaker); the spec-pipe CHANGELOG kept HEAD's side (the flip's "Changed since beta.9" section never lands); the env allowlist regenerated from the merged tree |
| 9 | CHANGELOG under the 1.4.0 beta section | done | 424956d5b; the line sits under "Fixed/changed since beta.9" (CHANGELOG.md:19) inside "### Saguaro 1.4.0-beta (prerelease)" (:14) |
| 10 | Verify: qfn ctest | done | re-run first-hand: 181 tests - 175 passed, 4 skipped (expert_multi_test, native_hadamard_test, tq_cpu_parity, tq_cpu_parity_avx2), 2 failed = the known host-NUMA pair one for one (pool_tasks_test Timeout 180.20s, pool_cores_test Failed on the topology assertion); recorded_facts_test (#42, the inherited merge's) passed; log scratch/rev/ctest-qfn-review.log |
| 11 | Verify: serve suite | done | re-run first-hand: 2460 tests, OK (skipped=24), rc 0 - the report's two load flakes (test_load_crash.RealCrash, test_starting.RealStart) did not reproduce, corroborating its timing-race diagnosis |
| 12 | Verify: tools suite (the same 3 known base failures only) | done | re-run first-hand: 3833 tests, skipped=51, 3 failures = exactly the known 3 (test_rename_upstream RealTree x2, test_repo_tidy) |
| 13 | Verify: CUDA sm_75 build of the changed engine targets (-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc) | done | re-run first-hand, build-only, nothing run: strata (saguaro-qfn) in scratch/build-cuda75-qfn rc 0 (cache verified nvcc 13.1 + arch 75 + tests OFF; split_search.cpp.o + generate.cpp built, linked; the one generate.cpp warning is the pre-existing -Waddress YaRN line, present in base at :19520); top-level nemochonk in scratch/build-cuda75 rc 0, 0 warnings, all test executables linked |
| 14 | Verify: the HIP syntax check | done | re-run first-hand: tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16 (TMPDIR under scratch) - 99 of 99 clean, rc 0 (-fsyntax-only, no GPU) |
| 15 | REPORT-int-14k.md (git add -f) | done | 0517248b3, tracked |
| 16 | No VERSION change | done | git diff over VERSION: empty; 1.4.0-beta.10 stands |
| 17 | Named paths, plain messages, no attribution, no push | done | the 8 first-parent commits: 0 attribution-trailer lines (scan re-run); the branch has no upstream (no push); plain "int-14k: ..." messages; the cumulative 26-file name-status carries only expected paths |

## Correctness (no findings)

- Row 5 (generate.cpp:18843-18855): the deleted ram0/vram0 locals fed only the removed stderr format (no
  orphaned reference - the pin's fixture compiles the tail and runs it); the BWAIT protocol line keeps HEAD's
  vision/memory form under the bwait_mem once-per-wait gate; return 2 and the caller's hold unchanged; the early
  hold site (generate.cpp:18807-18814) untouched. No lock/thread/stdout/protocol change (the hunk removes a stderr
  fprintf; the protocol line is unchanged); the region carries no mutex/lock_guard/atomic (grep re-run).
- The split-search move: a pure move of host-side search code - split_search.cpp carries 0 stdout writes, 0 <<<
  launches, no locks/threads (grep re-run); the feature gate (multi_gpu && split_auto) unchanged, so feature-OFF
  paths are byte-identical; the CUDA sm_75 build + the branch's eleven reviews + this review's re-runs cover it.
- Feature OFF unchanged: spec_pipe's default false in both mirrors (zero diff vs base); the --facts/--dump-facts
  flags are opt-in and --plan-only (the inherited merge); the moved search runs only under the unchanged gate.
- Generated files: serve/, engines/qfn/serve/, wire/, tuning/ carry 0-line diffs - serve/qfn_engine.py untouched,
  no generator owed (the brief's generated-file rule trivially satisfied).
- Tests: the only test change is the ADDED pin (tools/test_delete_engine_refusals.py, 12/12 re-run rc 0 - the
  source pins and the host fixture's compile-and-run both green); its adaptations strengthen the checks (per-site
  BWAIT counts over the branch's single region-wide one); no test changed answered->refused, no assertion
  weakened; the pin's anchors re-verified unique (test_the_anchors_are_unique passes).
- No secrets, no out-of-repo paths in committed content beyond the house PRODUCTION pattern (/opt/llm/saguaro in
  bench/spec-pipe-ab/spec_pipe_ab.py:43 and tools/gate_plan_precheck.py:43 - the same constant release_gate.py:164
  carries pre-existing; ssh host aliases mangonel/mortar/paul/mac) - the established pattern for the gate/bench
  tooling, not a new exposure.

## Info (no action)

- I1: stdout lint: 21 failures, rc 1 (re-run, log scratch/rev/stdout-lint-review.log). 20 of the 21 files are
  untouched by the diff (byte-identical to base). generate.cpp's 7 hits: 6 identical to base; the one new-vs-base
  hit (:3460, the --dump-facts JSON fputs) comes from the setup-inherited gate-plan-precheck merge 6830757d9 - in
  the review's diff range but not in the plan's merge list (the report discloses it as inherited base,
  REPORT-int-14k.md:11-15). The coder's five merges add no new lint failure; the report's "all pre-existing" is
  accurate for the coder's work.
- I2: the inherited gate-plan-precheck merge (6830757d9) is not in the plan's merge list; its recorded_facts_test
  passes (#42) and its owed card check (the facts-parity run) is on the report's manager list
  (REPORT-int-14k.md:190). Consistent.
- I3: test_repo_tidy's known failure list grows with each tracked REPORT-*/REVIEW-* file (the report's open
  question, REPORT-int-14k.md:198-200): confirmed pre-existing (the failure stands at base too); this review's
  REVIEW-RESULT.md + BLOCKED.md join the list; the manager's git-rm option stands.
- I4: the GPU work the report carries for the manager (REPORT-int-14k.md:179-194) is verified reasonable and
  complete against the branches' own review records (p4-unit-13's G1/G3/G4, nc-n0-6's card parity + the real hipcc
  build - its review 0e0d27555's owed list, grow-path's M2 + the multi-GPU observation, gate-plan-precheck's
  facts-parity, the spec-pipe A/B + the flip decision, p3-delete-engine-refusals-2). None run here: no GPU test
  binary, no engine, no nvidia-smi (the CUDA builds are build-only; the HIP check is -fsyntax-only).
- I5: the Mac/Metal build is not compiled here (as every integration; the metal CMakeLists' split_search.cpp
  addition is build-config only) - carried by the report (:194).
- I6: run.sh ends without a trailing newline (identical to the step-2 commit 794196217's text - the byte-identity
  above proves it; bash -n clean); cosmetic, no action.

Rules checked: CTX-1 and MEM-8 as the merged row-5 change and its pin cite them (engines/qfn/src/program/generate.cpp:18849's
CTX-1 tag; tools/test_delete_engine_refusals.py:3-9's "a memory shortfall is a wait or a pause, nothing else" +
the no-env-budget hold check) - the SPEC file itself (plans/arch-next/SPEC-saguaro.md, ref/SPEC-saguaro.md) is
absent from this worktree (no plans/ dir, no ref/ dir, both verified this pass), so the rule ids are taken from
the change's own citations, not re-read against the spec text; the other four merges touch no spec rule's
behaviour (a pure move of host-side search code, a new nemochonk kernel library not yet wired into any runtime
path, a reverted default flip with byte-identical defaults, a bench script + report).

## Process

REVIEW-RESULT.md + BLOCKED.md the only files written and committed (named-path adds, git add -f, never git add
-A); no code edited; no GPU program / engine / nvidia-smi run - the CUDA builds are build-only and the HIP check
is clang -fsyntax-only; the plan-named toolchain paths (/data/llm/toolchains/rocm-7.1-syntax,
/data/llm/toolchains/llama.cpp-3cf03257, /usr/local/cuda-13.1/bin/nvcc) appear only in the build/syntax-check
commands the plan and the task name; relative paths only elsewhere; worktree-contained; no cd, no cd .., no git
stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no Co-Authored-By / Claude-Session / Assisted-by
lines; logs under scratch/rev/ (ctest-qfn-review.log, serve-suite-review.log, stdout-lint-review.log,
tools-suite-review.log, base_generate.cpp).