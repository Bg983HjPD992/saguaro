# REPORT-int-14o-review.md - the int-14o review run: what was checked, how, and what it found

Run brief: PLAN-int-14o-review.md (review the int-14o integration before it becomes beta.12's base,
read-only) + the task message (unattended; the HIP syntax check runnable and never deferred; GPU work
left to the manager; worktree only; scratch/ for temps; commit each step; REPORT-int-14o-review.md at
the end). This is the run report; the review's deliverable is REVIEW-RESULT.md (verdict MERGE), written
beside it per the plan's own wording - the two files' relationship is disclosed in both (the plan's
"Write REVIEW-RESULT.md only" governs the review's deliverables - no code, no other files; the run brief
requires this report and names it in the shared info/exclude for this run, line 2103).

## What changed

Nothing in the tree's code, config, tests or docs: the run was read-only by the plan's nature. The only
files written and committed are the two papers:

- REVIEW-RESULT.md - the review's verdict MERGE, the conflict-call verification, the lost-changes
  verification, the task-papers check, the re-run checks, three observations for the manager, the Plan
  conformance table and the rules-checked line (tools/review_lint.py OK, rc 0).
- REPORT-int-14o-review.md - this file.

Both committed with git add -f past the shared info/exclude (REVIEW-RESULT.md at line 1841,
REPORT-int-14o-review.md at line 2103 - the house pattern for the review/integration papers). No
BLOCKED.md: nothing blocked - every required step runnable here was run.

## What the review verified (all first-hand; detail in REVIEW-RESULT.md)

1. The branch's shape: base 5d6c5fccc (the int-14n tip, one commit - the test-race fix - ahead of the
   remote's int-14n b782e8616, the report's opening verified), six true --no-ff merges in the plan's
   order, each parent the plan-named branch tip, no attribution trailers on any commit 5d6c5fccc..HEAD.
2. The provenance (the report's open question 1): resolved. A live git ls-remote saguaro (1281 heads)
   carries all six branches under the plan's names at exactly the merged tips, and q1-int-14o itself at
   44f97cb49 - the push the report left to the manager has happened. The port branch's materialization
   verified in its details (the worktree folder named after the branch at a6f495dc4, the merge-base
   1c0a75fca, the port's code already in the base via 7f12a5bb2, merge 1's tree byte-identical to the
   base's). plans/q1/CARD-BATCHES.md confirmed absent from the tree and every ref.
3. The conflict calls, via git merge-tree --write-tree's automatic three-way tree diffed against each
   merge's real tree: the six deviations are exactly the documented ones - merge 1's REVIEW-RESULT.md
   modify/delete (resolved deleted), merge 2's same shape, merge 5's single serve/qfn_engine.py content
   conflict (HEAD's xtalk-hardened `elif f[3:4] == ["vram"] and mine:` branch vs the branch's removal;
   the branch side taken), merges 3/4/6 clean. The xtalk ownership fix is kept in full (verified line by
   line: the mine computation, the nonfinite branch's inner `if mine:`, the per-BPLACE fresh queue,
   _owns_slot, the queue-aware readers, collect_tail). D-041's basis verified against the tree's three
   citations; the merged engine's finish words verified cancel/nonfinite/stop/length only (the slot_end
   lambda and every call site; the grep post-condition re-run - no vram/ram finish word remains); the
   four hold sites and the wiring pin present.
4. No lost change: every file each branch changed against its merge-base classified and verified - 26
   branch-only files byte-identical to the branch versions, 5 both-sides files (7 instances) carrying
   both sides at the source (pool-tests' TIMEOUT 1800, p3-exit's backend_cuda.cpp target line,
   refusals' generate.cpp hold sites against HEAD's priority-reads, env-reads' legacy_env_settings and
   dirty_cap_mb hunks, the allowlist's -6/+1 pair shape), papers dropped by rule.
5. The task papers: only REPORT-int-14o.md is tracked at 44f97cb49; the six branches' papers absent
   from every merge result.
6. The checks it claims, re-run CPU-only one at a time under nice (logs under scratch/review-int-14o/):
   - HIP syntax check (the brief's exact command): rc 0, "src/ 101 of 101, engines/qfn 82 of 82 HIP
     compiles clean for gfx1201" - the report's figures exactly.
   - CUDA sm_75 engine build (the report's own configure + the plan's nvcc 13.1.115, MAYA_BUILD_TESTS=ON,
     -j 16 nice): rc 0, 249-node graph, qfn/saguaro-qfn linked at 117,741,008 bytes - the report's figure
     to the byte - 0 errors, exactly the report's 10 host warnings (verify.cpp:1478/:1485/:4229,
     layer.cpp x5, conversation_file.cpp x2), all outside every merged hunk (verify.cpp's only
     base-to-HEAD hunk is the env-reads one at :2208, the report's own citation). The binary was built
     and never run.
   - check_env_ban: rc 0, "3126 reads, all in the allowlist (2275 pairs)" - exact.
   - The five gen_* --check: all rc 0; the R27 main anchor at generate.cpp:2776 as the report cites.
   - check_non_linux (with the plan-named toolchain as --ggml-dir): rc 0, "33 of 33 source(s) checked",
     the two documented SKIPs (pool.cpp, generate.cpp), "642 declared / 564 called / all defined in
     every backend" - exact.
   - env_switches.py's 1892 names verified at the source; settings.toml's six keys; spec.lock's MEM-14
     pin at :61.
7. Not re-run, and why: the full test-target build, the CPU ctest, the serve suite and the tools suite
   are test-module runs the plan names none of (the brief: run only the plan-named test modules); their
   structural underpinnings are verified instead (the timeout value in the merged CMakeLists, the test
   sources byte-identical to the reviewed branches, the merged driver file, the tree configuring and
   building clean). Their recorded results stand as the integration run's own evidence.

## Tests run and their results

No test module was run (the plan names none; the brief's rule). The checks above are syntax/build/lint
tools, run one at a time, CPU-only, under nice: hip_syntax_check rc 0, the CUDA configure rc 0 and the
saguaro-qfn build rc 0, check_env_ban rc 0, gen_env_switch_table / gen_kernel_registry / gen_region_map /
gen_settings_doc / gen_tuning_table --check rc 0, check_non_linux rc 0, tools/review_lint.py rc 0. Every
figure matches REPORT-int-14o.md's records exactly. No GPU was touched: no CUDA/HIP test binary run, no
engine run (saguaro-qfn built, never executed), no nvidia-smi, no NVML load.

## GPU / card work left to the manager

None run here; the integration report's list stands unchanged (the 149 GPU-linked ctest entries, the
engine binary's first run, the port branch's owed list, p3-refusals-row6's card checks, env-reads' card
list, p3-exit's L3 items, pool-tests' VBMI-gated section, the card_checks and the release hardware
round). The manager's GPU checks for beta.12's base are exactly those.

## Open questions for the manager

1. The report's open question 1 (branch provenance) is resolved - all six branches and q1-int-14o are on
   the saguaro remote at exactly the merged tips (REVIEW-RESULT.md, observation O3); the merge commit
   messages' "not on the saguaro remote" lines are the historical record of the merges' moment. No
   re-pointing needed.
2. Observation O1: a fresh CUDA build also emits the nvcc device diagnostics (#128-D etc.) in files no
   merge touched (byte-identical base-to-HEAD); the integration report's "10 warnings" counted the host
   compiler's. No action owed beyond the manager's awareness when reading build logs.
3. Observation O2: the report's "every commit message prefixed" parenthetical is exact for the three
   coder commits; the review commit carries the branch's name in its "REVIEW-RESULT.md - ..." opener.
   No action owed.
4. The report's other open questions (2-6) stand as recorded: each a manager call or a carried branch
   finding, none a defect of the integration's merge work.
5. The review's own papers' tracking: REVIEW-RESULT.md and this report are committed with add -f past
   the shared exclude, the house pattern; the rc-final untracking (the report's open question 5's
   question, now two papers wide) stays the manager's call.

## Run discipline

CPU only throughout: no GPU test binary run, no engine run, no nvidia-smi, no NVML load. The worktree
only, plus the two plan-named toolchain paths passed as arguments to the plan-named tools (the CUDA
build's ggml dir, the HIP check's --rocm/--ggml, check_non_linux's --ggml-dir); scratch/review-int-14o/
for every log and scratch/build-review for the build tree; named-path commits, no git add -A; no
attribution lines; no sub-agents; no questions asked; no cd, no git stash, no pkill -f/pgrep -f;
relative paths only except the plan-named toolchain arguments.