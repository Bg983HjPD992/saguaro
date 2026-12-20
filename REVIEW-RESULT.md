VERDICT: MERGE

# REVIEW-RESULT.md - int-14o review (read-only): the integration before beta.12's base

Read-only review of the saguaro/q1-int-14o integration (branch tip 44f97cb49, base 5d6c5fccc the int-14n
tip) against PLAN-int-14o-review.md and REPORT-int-14o.md, every load-bearing claim re-verified first-hand
at the tree, by git's own three-way merge (git merge-tree --write-tree) against each merge commit's real
tree, and by re-running the plan's checks CPU-only; nothing taken on the report's word. No correctness
bug, no lost change, no wrong conflict call: the verdict is MERGE. Three observations for the manager
below (the report's warning count's scope, one loose provenance parenthetical, the provenance open
question resolved by the remote's current state) - none a defect of the merged tree, none a ground.

## What was reviewed

The branch: six --no-ff merges over base 5d6c5fccc (the int-14n tip; exactly one commit - the test-race
fix 5d6c5fccc - ahead of the remote's int-14n b782e8616, the report's opening verified), each a true merge
(second parent not an ancestor of the first, checked per merge), each parent the plan-named branch tip:
505c4fba2 (a6f495dc4 port-cuda-batch-penalties-14), 628a70b41 (4141e5751 pool-tests-under-load),
243432f19 (86d405108 p4-split-map-4), caa02f407 (f2abc7e48 p3-exit-l1-tests), 1ac88d8c9 (48a9fd807
p3-refusals-row6), 263eedac8 (b95d573cb env-reads-1313-settings); then the report (83d7233df), the
push-BLOCKED pair (9af4529dc/b8c1b09f3) and its drop (44f97cb49). plans/q1/CARD-BATCHES.md confirmed
absent (no plans/ dir, no ref in the whole object store - git log --all -- plans/q1/CARD-BATCHES.md empty),
as the report says; the passed-review verdicts were taken from each branch's own committed evidence, as
the report says.

Provenance, the report's open question 1: resolved by the remote's current state. A live
git ls-remote --heads saguaro (1281 heads now, against the report's 286 at its run) carries all six
branches under the plan's names at exactly the merged tips - a6f495dc4, 4141e5751, 86d405108, f2abc7e48,
48a9fd807, b95d573cb - and saguaro/q1-int-14o itself at 44f97cb49: the push the report left to the
manager has happened, and the branch the merges were made from is on the remote. The report's account of
its run (five of six local-only at merge time) was true then and is not contradicted now; the merge
commit messages' "not on the saguaro remote" lines are the historical record of that moment. The port
branch's materialization verified in its details: worktree /data/llm/saguaro-q1-port-cuda-batch-penalties-14
named after the plan's branch (git worktree list) sits at a6f495dc4 on saguaro/q1-batch-logit-bias; the
four commits dcc8182b8 / 12b22d827 / 1c0a75fca / a6f495dc4 carry the branch's name (the review commit's
message opens "REVIEW-RESULT.md - port-cuda-batch-penalties-14 local agent review" - the name present,
the report's "every commit message prefixed" exact for the three coder commits); the merge-base with the
base is 1c0a75fca as the report says; dcc8182b8 and 12b22d827 are ancestors of the base (the port's code
came in via 7f12a5bb2's int-14l merge, 7f12a5bb2 an ancestor of 5d6c5fccc); and merge 1's tree is
byte-identical to the base's tree (both 30ee9bd06) - the step records the plan's first merge and nothing
else, as the report says.

## The conflict calls (the plan's "say each call" - both verified first-hand)

The method: for each of the six merges, git merge-tree --write-tree's automatic three-way tree diffed
against the merge commit's real tree. The differences are exactly the documented ones and nothing else:

1. Merge 1 (505c4fba2): the automatic merge reports one conflict -
   "CONFLICT (modify/delete): REVIEW-RESULT.md deleted in 5d6c5fccc and modified in a6f495dc4" - and the
   real tree resolves it deleted (the only diff between the automatic and real trees is that file, 68
   lines). The report's call 2 is accurate: HEAD had dropped the root task papers (int-14m), the branch
   carried its review's copy, the plan's paper rule decided deleted.
2. Merge 2 (628a70b41): the same modify/delete shape on REVIEW-RESULT.md, resolved deleted (the report's
   "same shape resolved without comment in merges 2-6" - merge 2's drop is in fact named in its merge
   message; merges 3, 4 and 6 had no conflict at all - their papers were clean adds dropped per the rule -
   and merge 6 also drops the branch's BLOCKED.md). engines/qfn/CMakeLists.txt auto-merged clean there.
3. Merge 5 (1ac88d8c9) - the report's call 1, the only code conflict of the six: the automatic merge
   reports "CONFLICT (content): Merge conflict in serve/qfn_engine.py" and auto-merges generate.cpp
   clean. The conflict region is exactly as the report describes: HEAD's `elif f[3:4] == ["vram"] and
   mine:` branch (xtalk 739ef0234's hardening of the line) against the branch's outright removal with its
   explanatory comment; the real tree takes the branch side. The xtalk ownership fix is kept in full -
   verified line by line in the merged file: `mine = self._owns_slot(slot, sq)` computed at the BDONE,
   the nonfinite branch's inner `if mine:` (auto-merged, outside the conflict region), and the whole xtalk
   apparatus (the per-BPLACE fresh queue, _owns_slot, the queue-aware _bdone_after_eos /
   _release_slot_when_done / _leave_slot / _admission_wait, collect_tail) present in the merge result -
   the branch-to-merge diff of serve/qfn_engine.py carries only xtalk-side additions (125 insertions,
   every deletion a line xtalk itself replaced). The branch's tail-capture hunk
   (`in (["nonfinite"], ["vram"])` -> `== ["nonfinite"]`) merged clean, as the report says.
4. Merges 3, 4, 6: no conflict of any kind (merge-tree reports none; the real trees differ from the
   automatic ones only by the dropped papers).

The call's basis, D-041: the tree's own citations verified - CMakeLists.txt:2656 "over-allocation
reported, never refused (D-041)", engines/qfn/CMakeLists.txt:624-626 (a failed pin continues shared,
loudly - there is no force_config), docs/RELEASE-CHECKS.md:84 (force_config withdrawn, Ken 12-17 p3-force
UPDATE 1). The resolution is consistent with it: the merged engine holds and retries for memory (BWAIT
heartbeats) and never ends a slot for it, and the driver no longer reads a memory word to end a request -
over-allocation warns and goes on. The merged engine's facts verified at the source: the slot_end lambda
(generate.cpp:18397) emits the BDONE (:18435) with a fin word, and every call site passes only "cancel"
(:18474, :18739, :19033), "nonfinite" (:19023, :19193) or a fin variable that can only be "stop" /
"length" / "cancel" (:19081, :19207 - the report's :19076/:19203 and :19018/:19188 shifted by the later
env-reads merge, the content identical); the grep post-condition re-run - no `slot_end(b, "vram"`, no
`slot_end(b, "ram"`, no BDONE line carrying a ram/vram word anywhere in engines/qfn's non-test sources;
the remaining "vram"/"ram" strings are the ple_io mode, the checkpoint source labels, the fast-lane
read_end's D-053 mapping (fast_lane_test.cpp:138-139 pins it: "no RAM goes on elsewhere") and the
monitoring figures - not finish words. The four hold sites of e783e6715 are in the tree (hold_slots_vram
:19495, its call :19912, the staging gate's comment :19824; kHold at pause_path.hpp:112; the BWAIT
emissions; the wiring pin tools/test_grow_or_wait.py carried exactly - branch-only change, byte-identical
branch-to-HEAD). The driver's two dead-branch removals (2fbbbdf29) are the merged file's own content
(verified above). Both intents survive the call, as the report says: D-041's warn-and-go-on is the
engine's merged behaviour, and xtalk's ownership fix stands where a word can still arrive.

## No merged branch's change was lost (the plan's "diff each merged branch's own changes against the result")

Method: for each merge, every file the branch changed against the merge-base, classified - branch-only
change (the merge result must be byte-identical to the branch's version), both-sides change (the merge
must carry both sides), paper (dropped by rule). Results, all six merges:

- Branch-only changes carried exactly (git diff branch-tip merge-result empty, per file): pool_cores_test.cpp,
  pool_tasks_test.cpp (pool-tests); CMakeLists.txt's unified_drain_test target line, unified_drain_test.cpp,
  spec.lock (p3-exit - the MEM-14 pin at spec.lock:61 present); test_grow_or_wait.py (refusals);
  config/settings.toml, docs/SETTINGS-1.4.md, docs/SETTINGS.md, docs/USING.md, kernel_settings.hpp,
  session_dir.hpp, settings_file.hpp, gemm.hpp, mmq_dense_skip.hpp, session_dir.cpp, verify.cpp,
  write_pacer_test.cpp, gdn_p40.cuh, verify_kernels.cu, gemm.cu, settings_file_test.cpp,
  p40_gdn_step_test.cu, serve/env_switches.py, tools/test_cfg7_completeness.py,
  tools/test_repeatable_switches.py, tools/test_settings_schema.py (env-reads).
- Both-sides changes carry both sides (each verified at the source): engines/qfn/CMakeLists.txt
  (pool-tests' TIMEOUT 180 -> 1800 with its full comment block, at the merged tree's :2935-2944; the
  env-reads merge carries it too); the top CMakeLists.txt (p3-exit's backend_cuda.cpp added to
  unified_drain_test, at :2786-2787); generate.cpp (refusals: the branch-to-merge diff is exactly the
  HEAD-side priority-reads additions - adm_find_short's prio parameter, adm_find_cut, the yield word -
  every branch hold site present; env-reads: the branch's two hunks present - legacy_env_settings at
  :3427, dirty_cap_bytes from settings.switches.dirty_cap_mb at :20204 - the branch-to-merge diff's
  deletions all HEAD-side: the old vram-end code the refusals merge removed, which the env-reads branch
  predates); config/env_reads_allow.txt (the branch's -6 pairs plus HEAD's +1 - the p40_repeatability
  pair, present at the merged tree; 2275 pairs + 5 comment lines = the file's 2280 lines, matching the
  report's check 5); serve/qfn_engine.py (above).
- Papers dropped by rule (above): the six branches' REPORT-*.md, REVIEW-RESULT.md (x5) and the
  env-reads BLOCKED.md.

## The task papers are not committed

At 44f97cb49 the only tracked task paper is REPORT-int-14o.md itself (git ls-files over the
REPORT-/PLAN-/REVIEW-RESULT/BLOCKED patterns; no plans/ dir tracked). The report's open question 5 stands
as the manager's call (test_repo_tidy would name REPORT-int-14o.md; the tools suite ran before that
commit, so its recorded failure set is the plan's).

## The checks it claims (re-run first-hand, CPU-only, one at a time, nice; logs under scratch/review-int-14o/)

1. HIP syntax check - the brief's exact command (tools/hip_syntax_check.py --rocm rocm-7.1-syntax
   --ggml llama.cpp-3cf03257 --arch gfx1201 -j 16, the two toolchain paths passed as the plan-named
   tool's arguments): rc 0, "src/ 101 of 101, engines/qfn 82 of 82 HIP compiles clean for gfx1201" - the
   report's figures exactly. Never deferred, as the brief requires.
2. CUDA sm_75 engine build - the report's own configure line (cmake -G Ninja -S . -B scratch/build-review
   -DCMAKE_BUILD_TYPE=Release -DMAYA_ENABLE_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=75 -DMAYA_NATIVE_EXPERTS=ON
   -DMAYA_BUILD_TESTS=ON -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCUDAToolkit_ROOT=cuda-13.1
   -DMAYA_GGML_DIR / -DSAGUARO_QFN_GGML_DIR=the plan-named toolchain) then
   cmake --build --target saguaro-qfn -j 16 under nice: configure rc 0, build rc 0, 249-node graph,
   qfn/saguaro-qfn linked at 117,741,008 bytes - the report's figure to the byte - 0 errors, and exactly
   the report's 10 host warnings: verify.cpp:1478/:1485/:4229 (side_proj/sidem/f unused), layer.cpp x5
   (:623/:4315/:4244/:4607/:4757), conversation_file.cpp x2 (:1537/:1687). All outside every merged hunk,
   as claimed: verify.cpp's only base-to-HEAD change is the env-reads hunk at :2208 (the report's own
   citation), layer.cpp and conversation_file.cpp are byte-identical base-to-HEAD. generate.cpp recompiled
   (:247/249) with zero warnings. The binary was built and never run (no GPU work here). Observation O1:
   the build also emits nvcc device diagnostics (#128-D x213, #177-D x31, #611-D x4, #20199-D x3, #550-D
   x2, #20058-D x2, #63-D x1) in native_mmvq.cu / native_bf16.cu / iq_kernels.cu / moe_fused_iq.cu /
   qsa_decode_attn.cu / fused_gr.cu / dflash2.cu / expert_source.hpp / native_qsa_score.cu - every one of
   those files byte-identical base-to-HEAD, so pre-existing and outside every merged hunk exactly as the
   report's substance says; the report's "10 warnings" counted the host compiler's.
3. check_env_ban - rc 0: "env ban: 3126 reads, all in the allowlist (2275 pairs)" - the report's check 5
   exactly.
4. The five gen_* --check - all rc 0: gen_env_switch_table, gen_kernel_registry, gen_region_map,
   gen_settings_doc, gen_tuning_table. The R27 main anchor verified at generate.cpp:2776 (the report's
   citation; gen_region_map.py:73 names the anchor "int main(int argc").
5. check_non_linux - rc 0 with the plan-named toolchain passed as --ggml-dir (the SKIP message names the
   flag; without it two extra ggml-dependent sources skip): "33 of 33 source(s) checked", the two
   documented SKIPs (pool.cpp - the box's Mac-approximation world; generate.cpp - the settings_file.hpp ->
   strata_fmt/sf_json.h include chain, both lines present at the base), "642 entry point(s) declared ...
   564 called ... all defined in every backend (CUDA, HIP, Metal)" - the report's check 4 exactly.
6. env_switches.py's count verified at the source: exactly 1892 distinct quoted SAGUARO_ names (the
   report's figure), the branch's six-name removal present, file identical branch-to-HEAD; gen_env_switch_table
   --check rc 0 confirms the table's sync.

Not re-run here, and why: the full test-target build (the report's 1206-target graph / 490 test binaries),
the CPU ctest 370/372, the serve suite (2527 OK, skipped=24) and the tools suite (3962) are test-module
runs the plan names none of (the brief's rule: run only the plan-named test modules, one at a time), and
the two suites' known-failure sets (ggml_tq_overlay's CMake script-mode error, mm3_lane_test's
unconditional -mavx2 on this AVX1-only box, the test_rename_upstream RealTree pair, the three
house-recorded load flakes) are recorded facts of the integration's own run, not claims this review could
reach without re-running them. Their structural underpinnings are verified instead: the pool_tasks_test
TIMEOUT 1800 is in the merged CMakeLists, the pool/p3-exit test sources are byte-identical to their
reviewed branches, the merged serve/qfn_engine.py is the xtalk-plus-refusals file verified above, and the
merged tree configures and builds clean (checks 1-2 above). The GPU-linked ctest entries, the engine
binary's first run and every card check stay owed to the manager - the report's list stands, none run here.

## Observations for the manager (none a ground)

O1 the report's CUDA-build warning count (above): the 10 host warnings are exact; a fresh build also
shows the nvcc device diagnostics, all in files no merge touched (byte-identical base-to-HEAD, verified) -
the report's "all pre-existing code outside every merged hunk" holds for both sets, the count simply
covers the host compiler.
O2 the report's port-branch parenthetical "every commit message prefixed 'port-cuda-batch-penalties-14:'"
is exact for the three coder commits; the review commit's message opens "REVIEW-RESULT.md -
port-cuda-batch-penalties-14 local agent review" (the name carried, not as a prefix). The provenance
evidence the report leans on - the worktree folder named after the branch, the local ref, the
MERGE-WITH-NITS review at the tip, the merge-base and the already-in-base code - is verified sound, and
the remote now carries the branch under the plan's name at the merged tip, which settles the question.
O3 the report's open question 1 (provenance) is resolved by the remote's current state (above): all six
branches and q1-int-14o itself are on the saguaro remote at exactly the merged tips. The merge commit
messages' "not on the saguaro remote" lines are the historical record of the merges' moment and need no
retraction; the manager's re-pointing option (the report's open question 1) is not needed.

The report's other open questions (2 mm3_lane_test's -mavx2 gating, 3 ple_reader_selftest's keep-alive
flake, 4 the carried branch nits - refusals-row6 N1/N3, pool-tests N3, p3-exit's PERF-7a gap, the port
review's F3/N2 - 5 the tracked REPORT-int-14o.md, 6 the env-reads branch's stale BLOCKED note) are
unchanged by this review: each is a manager call or a carried branch finding, none a defect of the
integration's merge work, and each is honestly recorded in the report.

## Plan conformance

| Plan item | State | Evidence |
|---|---|---|
| Read REPORT-int-14o.md | done | every load-bearing claim traced to the tree or re-run (above) |
| Check every conflict call (p3-refusals-row6 vs D-041 wording, the BDONE/held-read drop, xtalk's ownership fix kept) | done | merge-tree per merge: the six conflicts are exactly the two documented shapes; the qfn_engine.py resolution takes the branch side with xtalk's fix intact; D-041's tree citations verified; the merged engine's finish words cancel/nonfinite/stop/length only |
| No merged branch's change lost (diff each branch's own changes against the result) | done | all six merges, per file: the 26 branch-only files byte-identical to the branch versions; the 5 both-sides files (7 merge instances) carry both sides at the source; papers dropped by rule |
| The task papers are not committed | done | only REPORT-int-14o.md tracked at 44f97cb49; no plans/ dir; the six branches' papers absent from every merge result |
| The checks it claims | done | HIP 101/101 + 82/82 rc 0; CUDA engine build rc 0, 117,741,008 bytes, the 10 warnings exact; check_env_ban 3126/2275 rc 0; five gen_* rc 0; check_non_linux 33/33 + 642/564 rc 0 - every figure the report records; the test-module suites the plan names none of, not run here (the brief's rule), their structural underpinnings verified |
| Write REVIEW-RESULT.md only; verdict MERGE / MERGE-WITH-NITS / FIX-FIRST | done | this file is the review's deliverable; the run brief additionally requires REPORT-int-14o-review.md (the run report, named in the shared info/exclude for this run) - written and committed beside it, disclosed in it; verdict MERGE |

## Rules checked

D-041 (the conflict call's basis: the tree's citations at CMakeLists.txt:2656,
engines/qfn/CMakeLists.txt:624-626 and docs/RELEASE-CHECKS.md:84 verified; the resolution consistent with
it). D-053 (the memory classes are the last resort only - a finish word is not that site: the surface
verified - no vram/ram finish word in the merged engine, the fast-lane read_end's mapping pinned by
fast_lane_test.cpp:138-139). plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md are absent from this
worktree (no plans/ dir, no ref/ dir), so no other SPEC rule id is in scope; the review is read-only and
edited no code. tools/review_lint.py OK.

## Run discipline

CPU only throughout: no GPU test binary run, no engine run (saguaro-qfn built, never executed), no
nvidia-smi, no NVML load. The worktree only, plus the two plan-named toolchain paths passed as arguments
to the plan-named tools (the CUDA build's --llama-dir/ggml dir, the HIP check's --rocm/--ggml,
check_non_linux's --ggml-dir); scratch/review-int-14o/ for every log and the build tree
(scratch/build-review); named-path commits, no git add -A; no attribution lines; no sub-agents; no
questions asked; no cd, no git stash, no pkill -f/pgrep -f; relative paths only except the plan-named
toolchain arguments; the review's own logs and build output untracked under scratch/.