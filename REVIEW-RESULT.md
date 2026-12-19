# REVIEW-RESULT - port-park-stage0-device-14 (local agent review)

VERDICT: MERGE

Read-only review of the port against PLAN-port-park-stage0-device-14.md and
REPORT-port-park-stage0-device-14.md. The brief's range 7dba61084..HEAD also carries the int-14j
integration (already reviewed at 7dba61084 itself); the port's own delta is 683ae63b7..HEAD - five
commits, four files: generate.cpp +160/-35, the new source test (332 lines), CMakeLists.txt +7, the
report. Nothing taken on the report's word: every hunk compared against the source branch
(saguaro/q1-park-stage0-device, be456daa8..fc1ccc5cc) and every re-runnable check re-run here.

## Correctness

The port is faithful hunk-for-hunk to the source branch's four engine steps, with the four disclosed
1.4 adaptations each verified at the source:

- stage0_dev helper (generate.cpp:13233) and park_body's OnDevice scope (generate.cpp:13852): the
  scope encloses the bytes estimate, the capture estimate, the adopted capture, the later stages' loop
  (each stage selecting its own card inside it, :13991-13993) and the save with its sync. OnDevice is
  RAII and a no-op when the device is already current or negative (include/strata/core/on_device.hpp:12-17),
  so nesting and the host-only admission between estimate and capture are safe; cudaSetDevice is
  thread-local, so the wrapped read callbacks (spill_from :13329, turn_capture :13596, save :26433) are
  safe on whichever thread the writer pulls from.
- The audited paths (df1fccaa2): spill_from/turn_capture capture stage 0's sources under dev0 and wrap
  the stage-0 read callbacks; the SAVE/RESTORE session-file commands (:26421, :26594), the unpark
  restores (:27595, :27668), the three checkpoint mounts (:14122, :27917, :30320) and takeover_save's
  k == 0 arm (:20955) all run stage 0's calls under primary_device. Each matches the source hunk; the
  1.3 std::printf lines are the 1.4 protocol_printf lines here (:27602, :27674), as disclosed.
- main_vram_fit's k == 0 arm (generate.cpp:17907): stage 0's session there is the MAIN one
  (u = k == 0 ? ss : stages[k-1]->ss, :17904), and a layer split refuses a non-zero primary
  (:3908), so primary_device is the eslot_dev(0) card (eslot_dev(0) == 0, :17102) - the change is a
  no-op unless the caller sits on the short card, which is exactly the #28 crash path.
- solo_ring_rest: confirmed absent from 1.4 (grep: no hits) - the dropped hunk has no target, as the
  source report's 1.4 note says.
- The source test is byte-identical to the source branch's (fc1ccc5cc) except the trailing EOF newline
  (diff: one line, the newline), as disclosed. It discriminates, re-verified here: against the base
  (683ae63b7's generate.cpp) it fails at "the stage0_dev helper exists" (rc 1); against HEAD it passes
  45 checks. It pins the enclosure structure (brace-depth walk, comments/literals stripped), not device
  behaviour - the device is not mockable (generate.cpp is one main), disclosed, on-card owed.

No correctness bug found. Feature-OFF / unchanged behaviour: there is no flag; the change is
unconditional device selection, and OnDevice's already-current no-op plus primary_device == 0 under a
layer split make every non-crash path byte-identical in effect. No locks added, no threads added, no
new stdout lines (the wrapped returns keep the same fprintf/protocol_printf). No test changed from
answered to refused; the test file is a pure addition. serve/qfn_engine.py and engines/qfn/serve/ have
an empty diff (generated-file rule vacuous); no paths outside the repo in any code hunk (the only
absolute paths in the range are the report's brief-sanctioned toolchain mentions); no secrets.

## Plan conformance

| # | PLAN item | Status |
|---|-----------|--------|
| 1 | Port the stage-0 snapshot calls under stage 0's card in park_body (source step 1) | done - b3f025854; hunk-compared to be456daa8, helper + park_body scope verified at generate.cpp:13233, :13852 |
| 2 | Port every audited path that touches stage 0 (source step 2) | done - df1fccaa2 (spill_from, turn_capture, SAVE/RESTORE, unpark restores, checkpoint mounts, takeover_save) + 3990bfdcb (main_vram_fit k == 0, source step 4); each hunk verified |
| 3 | Port the source test (source steps 3 + fc1ccc5cc's test half) | done - 50a1b7efe: park_stage0_device_test.cpp + CMake registration inside the SAGUARO_BUILD_TESTS/SAGUARO_BUILD_CONVERSATION_TESTS guard (engines/qfn/CMakeLists.txt:2341, target :2385-2389); byte-identical to source except the EOF newline |
| 4 | Check: qfn ctest | done - coder's run (scratch/ctest-qfn.log: 181 tests, 175 passed, 4 skipped AVX-512, 2 failed = the known NUMA pair pool_tasks_test Timeout / pool_cores_test); re-run here: identical pair failed, park_stage0_device_test #103 Passed. One extra failure in my re-run, async_log_test, is a load flake, not the port (see F1) |
| 5 | Check: serve suite | done - re-run here: Ran 2460 tests, OK (skipped=24), 0 FAIL/ERROR, rc 0 - the report's figures exactly (scratch/review/serve-suite.log); the diff touches no serve/ file |
| 6 | Check: the new source test | done - re-run here: 45 checks OK, g++ -std=c++20 -Wall -Wextra clean; discriminates against the base (FAIL at the helper check) |
| 7 | Check: CUDA sm_75 build of generate.cpp | done - the coder's run, logs verified (scratch/cmake-cuda-configure.log rc 0; scratch/build-cuda-gen.log: generate.cpp.o built, the one warning the pre-existing -Waddress at generate.cpp:19571, base's :19520 confirmed in 683ae63b7's file). Not re-runnable in this review: the toolkit path is outside the worktree, which this review's path rule forbids; the full strata link is the manager's anyway |
| 8 | Check: the HIP syntax check | done - the coder's run, log verified (scratch/hip-syntax-check.log: 97 of 97 clean for gfx1201), plus generate.cpp itself through ROCm clang -fsyntax-only (rc 0 per the report). Not re-runnable here for the same path rule; the full-ROCm engines/qfn HIP build is the manager's |
| 9 | REPORT-port-park-stage0-device-14.md (git add -f) | done - e3a7a3c74; every load-bearing claim re-verified (test bytes, ctest/serve figures, the -Waddress shift, the base note) |
| 10 | Named paths, plain messages, no attribution | done - all five commits: single-purpose file sets (verified per commit), author Ken Sanislo, empty trailers, no Co-Authored-By/Claude-Session/Assisted-by lines |

The plan's "Base: int-14j": the branch was cut from int-14i (reflog: "Created from
saguaro/q1-int-14i" at 7dba61084) and fast-forwarded to int-14j's tip 683ae63b7 before porting
(reflog @{5}: "Fast-forward"); 683ae63b7 is HEAD's ancestor and the port's delta is clean over it.
The report flags this for the manager's confirmation - no action needed from the review: the plan
names int-14j and the branch sits on it.

No required item missing or deferred. The CHANGELOG line (source step 4's CHANGELOG half) is not
ported: the plan's port scope enumerates "the stage-0 snapshot calls under stage 0's card in park_body
and every audited path, and the source test" - the CHANGELOG is not in the enumeration, the report
discloses it as open question 1 for the manager, and 1.4 carries its CHANGELOG at release bumps. Not
a conformance miss; the manager's call.

## Findings by severity

No blocking or correctness findings. Informational, for the manager:

- F1 (environment, not the port): my full ctest re-run had one failure beyond the known NUMA pair -
  async_log_test "a stalled log reader costs the engine no waiting step" (engines/qfn/tests/core/
  async_log_test.cpp:215, a wall-clock `ms < 5000` check). It passed in isolation immediately after
  (3.27 s), the test is not in the diff's file set and the diff cannot reach it, and my run's total
  time doubled (346 s vs the report's 185 s) - a load-induced flake on a timing check. The report's
  2-failed figure stands for the coder's run.
- F2 (disclosed, manager's): ref/issue-28-p40-repro.md is referenced by the ported comments
  (generate.cpp:13848) and is absent from this worktree and its history - the report's open question 2;
  the comments keep it as provenance, as the source branch does.
- F3 (disclosed, manager's): the slot-admission paths' k == 0 ? adm_main_dev : ... convention and
  slot_restore's literal-0 target are 1.4's own seats outside the 1.3 audit; the separate
  saguaro/q1-batch-primary-device branch (b91203f3e, not in int-14j) addresses them by moving
  eslot_dev - if it lands, stage0_dev's slot arm (returning 0) should follow eslot_dev. The report's
  open question 3; sequencing is the manager's.
- GPU/on-card owed to the manager (none run here, per the report's list): the #28 two-card GPU repro
  (the short-card-on-CUDA1 layer split), the conversation GPU-lane tests (conversation_copy_fail_quiet_test,
  conversation_snapshot_test, conversation_copy_streams_test - device-less by design), the engines/qfn
  HIP build (full ROCm; the rocm-7.1-syntax tree is syntax-only), the CUDA sm_75 full strata link +
  test, and on-card execution of the park/save/restore/turn-save paths.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from
this worktree, as in every prior review here; the port adds no runtime/engine/spec surface - it is
device selection inside generate.cpp - verified directly: OnDevice semantics at
engines/qfn/include/strata/core/on_device.hpp:10-20, eslot_dev(0) == 0 at generate.cpp:17102, the
layer-split primary refusal at generate.cpp:3904-3908).

## This review's conduct

REVIEW-RESULT.md the only file written and committed (named-path add); no code edited, nothing else
committed. Tests re-run one at a time, CPU only: park_stage0_device_test (direct g++ build, 45 checks
OK; base variant fails as it must), qfn ctest via the coder's up-to-date build dir
(scratch/build-qfn, binaries newer than the sources), the serve suite (venv python, the sanctioned
interpreter). No GPU, no engine, no nvidia-smi, no CUDA/HIP binary run. No path outside the worktree
read, listed or written (the CUDA/HIP re-runs are declined on this review's own path rule and
verified on the coder's logs instead); relative paths only; scratch/review/ for this review's build,
the base generate.cpp copy and the logs. No cd, no git stash, no pkill -f/pgrep -f, no sub-agents, no
questions asked. No Co-Authored-By / Claude-Session / Assisted-by lines. tools/review_lint.py: OK.