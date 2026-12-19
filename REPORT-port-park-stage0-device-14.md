# REPORT - port-park-stage0-device-14 (issue #28, the 1.4 line)

Branch saguaro/q1-port-park-stage0-device-14, base saguaro/q1-int-14j (683ae63b7); final 3990bfdcb + this report.
Plan PLAN-port-park-stage0-device-14.md. Ported from saguaro/q1-park-stage0-device (the #28 stage-0 device fix on
the 1.3 line; its REPORT-park-stage0-device.md names the 1.4 places). CPU only - no GPU, no engine, no nvidia-smi;
the two toolchain commands the brief sanctions (the HIP syntax check, the CUDA sm_75 compiler) are the only paths
outside the worktree, plus the sanctioned venv python.

## What changed

The #28 crash: park_body saved stage 0's part of a conversation with whatever card was current. On the crashing
path main_vram_fit (1.3's solo_vram_fit) selects the card that ran short (OnDevice on_k(eslot_dev(k))), then
vram_reclaim -> persist_slot -> park_body. With k == 1, card 0's K/V was copied with CUDA1 current:
"conversation snapshot copy: invalid argument". The fix names the card stage 0's session lives on (stage0_dev) and
runs every stage-0 snapshot/restore/checkpoint call under it. Four commits, one per source-branch step:

- b3f025854 (step 1, of be456daa8): the stage0_dev helper (generate.cpp:13233) - primary_device for the main
  session, 0 for a --batch slot (the slot carves on card 0, as eslot_dev(0) says) - and an OnDevice on0
  (generate.cpp:13852) around park_body's stage-0 section (the bytes estimate, the retained-K/V capture estimate,
  the adopted capture's K/V count, the capture and the save with its sync). The later stages' loop selects each
  stage's own device inside the scope; the host-only RAM admission between the estimate and the capture no device
  touches.
- df1fccaa2 (step 2, of 9fe57bfe4): the audited paths that touch stage 0 - spill_from (dev0, generate.cpp:13317)
  and turn_capture (dev0, :13584) capture the stage-0 sources under stage0_dev's card and wrap the stage-0 read
  callbacks; the SAVE/RESTORE session-file commands run the stage-0 sources/restore under primary_device; the
  unpark restores (the incoming parked conversation, the borrowed prefix) run stage 0's
  conversation_snapshot_restore/_prefix under primary_device; the three checkpoint mounts (live_from_checks, the
  resume mount, the cut-read landing) run stage 0's checkpoint_restore under primary_device; takeover_save's
  per-stage OnDevice takes primary_device for k == 0 (generate.cpp:20955).
- 50a1b7efe (step 3, of 2007a17e9 + fc1ccc5cc's test half): the source test
  engines/qfn/src/program/park_stage0_device_test.cpp (332 lines) and its CMake registration
  (engines/qfn/CMakeLists.txt:2385-2389). The final test - the one whose under() walks the brace depth character
  by character from the declaration to the call (fc1ccc5cc's enclosure fix). Registered beside conv_cache_test in
  the SAGUARO_BUILD_TESTS/SAGUARO_BUILD_CONVERSATION_TESTS block (1.3 registered it beside vram_live_exit_test,
  which 1.4 does not carry).
- 3990bfdcb (step 4, of fc1ccc5cc's generate.cpp half): main_vram_fit's k == 0 selects primary_device
  (generate.cpp:17907) - 1.4's seat of 1.3's solo_vram_fit change; stage 0's session there is the MAIN one
  (u = k == 0 ? ss : ...), identical while the primary is 0, which a layer split enforces (SAGUARO_PRIMARY_DEVICE
  != 0 with a layer split is refused at :3907).

## 1.4 adaptations (where the code moved)

- Caller name: the ported comments name main_vram_fit, not 1.3's solo_vram_fit (1.4 has no solo_vram_fit;
  main_vram_fit is its seat and the report's 1.4 caller note names it: main_vram_fit -> vram_reclaim ->
  persist_slot).
- solo_ring_rest: 1.3's hunk has no 1.4 target - 1.4 has no solo session (p3-delete-solo-session). Dropped, as
  the source report's 1.4 note says ("the solo_ring_rest hunk has no target in 1.4").
- takeover_save comment: 1.3 said "the handover saves the solo sessions"; reworded for 1.4 (no solo sessions).
- The incoming-park restore: hand-ported, as the source report's 1.4 note says - 1.4's protocol_printf lines kept
  (1.3 used std::printf there).
- The source test's EOF newline appended (the house pattern the snapshot-copy-p2p round-5 nit fix d5c2b2853 set);
  the 1.3 file's only delta is that byte. 45 checks, same as 1.3.
- 1.4's own admission-path seats (generate.cpp's k == 0 ? adm_main_dev : stages[k-1]->dev at the slot admission
  paths) are the branch's own convention and are left as they are - not part of the 1.3 commits.

## Files

- engines/qfn/src/program/generate.cpp (steps 1, 2, 4): +160/-35.
- engines/qfn/src/program/park_stage0_device_test.cpp (step 3, new): 332 lines.
- engines/qfn/CMakeLists.txt (step 3): +7 (the test target + seat).

## Checks run and results (the plan's five, CPU only, one at a time)

1. The new source test - park_stage0_device_test: 45 checks OK run directly (g++ -std=c++20 -Wall -Wextra, clean)
   and via its ctest seat (#103, Passed 0.19 s). It discriminates, re-run here: against the base (int-14j's
   generate.cpp) it fails at the helper check ("the stage0_dev helper exists"); with the helper but no park_body
   scope it fails at park_body's first stage-0 call site (conversation_snapshot_bytes). The device is not
   mockable (the snapshot copies call the CUDA runtime, generate.cpp is one main), so it is a source test, in the
   @rule style.
2. qfn ctest (engines/qfn standalone, scratch/build-qfn, -DSAGUARO_BUILD_TESTS=ON
   -DSAGUARO_BUILD_CONVERSATION_TESTS=ON, -DSAGUARO_GGML_DIR=/data/llm/toolchains/llama.cpp-3cf03257; the
   worktree's gitignored third_party/llama.cpp is absent, so the build took ggml from the brief's toolchain
   checkout at the pinned 3cf03257). Build 468/468 targets, no errors. ctest: 181 tests - 175 passed, 4 skipped
   (the known AVX-512 set: expert_multi_test, native_hadamard_test, tq_cpu_parity, tq_cpu_parity_avx2 - this host
   has no AVX-512), 2 failed = the known host-NUMA pair one for one (pool_tasks_test Timeout, pool_cores_test
   Failed - the host has 2 NUMA nodes and the tests assume a single-node topology; the pool tests are not in this
   diff). The +1 over int-14i's 180 is the new park_stage0_device_test, which passed in-suite.
3. Serve suite (/opt/llm/saguaro/.venv/bin/python -m unittest discover -s serve -t .): Ran 2460 tests, OK
   (skipped=24), zero FAIL/ERROR, rc 0 (1089 s). This diff touches no serve/ file (git diff --name-only over
   serve/ is empty), so 2460 is the int-14j baseline unchanged by the port. (int-14i reported 2458 at the int-14i
   tip; the int-14j merges added serve tests.) The telemetry ResourceWarning lines are pre-existing noise.
4. CUDA sm_75 build of generate.cpp (scratch/build-cuda-sm75, -DSAGUARO_ENABLE_CUDA=ON
   -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc -DCMAKE_CUDA_ARCHITECTURES=75, configure rc 0): built the
   strata target's generate.cpp object - CMakeFiles/strata.dir/src/program/generate.cpp.o - rc 0. One warning,
   pre-existing: -Waddress at generate.cpp:19571 (why == "no VRAM for its YaRN RoPE rows"), byte-identical to the
   base's :19520 (my +51 added lines shifted it) and outside every diff hunk - the known generate.cpp -Waddress
   the int-14i review carried. Build only; the binary was not run.
5. The HIP syntax check (the brief's command, never deferred): python3 tools/hip_syntax_check.py --rocm
   /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16 -
   "97 of 97 HIP compiles clean for gfx1201", rc 0. (1.3's run was 91/91; 1.4 carries 6 more from the nemochonk
   kernels.) The tool's default scope is the top-level src/ + models/ .cu files - this diff touches none of them
   (it is in engines/qfn), so this is the tree's HIP regression guard. It is not a GPU test (-fsyntax-only, no
   binary, no device).
   Additionally, as the source report did (its HIP line: "ROCm clang -fsyntax-only on generate.cpp gave 0
   errors"), generate.cpp - the file this diff changes, which the tool's scope does not cover - was run through
   ROCm clang -fsyntax-only under the HIP configuration (SAGUARO_USE_HIP=1, SAGUARO_HIP_ARCHS="gfx1201",
   SAGUARO_WMMA_GFX12=1, the hip_compat shim, the rocm tree's headers): rc 0, zero errors. The engines/qfn HIP
   build itself (the proper compile of generate.cpp under HIP) needs a full ROCm - find_package(hip CONFIG
   REQUIRED) + hipblas - and the rocm-7.1-syntax tree is syntax-only (include/llvm/share, no lib/cmake/hip), so
   the cmake HIP build is not runnable here and is left to the manager, as in every prior report.

## Base note (for the manager)

The worktree branch was cut from saguaro/q1-int-14i (reflog: "Created from saguaro/q1-int-14i"); the plan names
"Base: int-14j". int-14j's tip (683ae63b7) has int-14i's tip (7dba61084) as an ancestor, so the branch was
fast-forwarded to int-14j (git merge --ff-only, clean and lossless) before porting, per the plan's named base.
Flagged so the manager can confirm the intended base was int-14j and not int-14i.

## GPU / on-card owed to the manager (none run here)

- The #28 GPU repro: a two-card layer split with the second card the one short of VRAM (the tester's P40 setup,
  or two T4s with CUDA1 short) - park_body's stage-0 save under the short card's OnDevice, which the fix now runs
  on stage 0's card. The fix is a device-selection change; the crash repro needs real cards. The enriched
  failure line and the snapshot-copy-p2p repro variants (ref/issue-28-p40-repro.md, absent from this worktree)
  are the manager's.
- The conversation GPU-lane tests with a device: conversation_copy_fail_quiet_test, conversation_snapshot_test,
  conversation_copy_streams_test (the snapshot-copy-p2p set; they skip device-less by design).
- The engines/qfn HIP build (full ROCm) and the CUDA sm_75 full strata link + the test (this run built
  generate.cpp's object under CUDA sm_75, rc 0; the full link is the manager's).
- On-card execution of the park/save/restore/turn-save paths (the source test pins the device-selection
  structure; the device behaviour is on-card).

## Open questions

1. CHANGELOG: 1.3's step 4 added a CHANGELOG 1.3.12 line. It is not ported here: the plan's port scope names
   "the stage-0 snapshot calls under stage 0's card in park_body and every audited path, and the source test" -
   the CHANGELOG is not in that enumeration - and the 1.4 line carries its CHANGELOG at release bumps (ba4dc3f9b's
   pattern: the int-14a..j merges touch neither CHANGELOG.md nor VERSION). The manager may want the #28 line added
   at the next beta bump.
2. ref/issue-28-p40-repro.md (referenced by the ported comments and the source report) is absent from this
   worktree and from this repo's history (the 1.3 session's local repro file). The comments keep the reference as
   provenance.
3. 1.4-specific stage-0 seats outside the 1.3 audit and the ported source test: slot_restore
   (generate.cpp's k == 0 target is the main ss under a literal-0 device - the 1.3 audit's "stage-0 literal-0
   convention" for the state/debug paths) and the slot admission paths (k == 0 ? adm_main_dev : ... - 1.4's own
   convention, left as they are). The separate branch saguaro/q1-batch-primary-device (b91203f3e, not in int-14j)
   addresses exactly this - the 1.3 audit's Open line: --batch with SAGUARO_PRIMARY_DEVICE != 0 creates stage 0's
   slots on card 0 - by moving eslot_dev itself. It is outside this plan's scope; flagged so the manager can
   sequence it (this port's stage0_dev returns 0 for slot conversations, matching int-14j's eslot_dev(0) == 0; if
   batch-primary-device lands, stage0_dev's slot arm should follow eslot_dev).

## House rules

CPU only - no GPU, no engine, no nvidia-smi, no CUDA/HIP test binary run (the CUDA/HIP work here is build and
-fsyntax-only only). Relative paths only, except the brief-sanctioned toolchain paths (the HIP check's --rocm /
--ggml under /data/llm/toolchains, the CUDA -DCMAKE_CUDA_COMPILER under /usr/local/cuda-13.1) and the sanctioned
venv python; those are the only paths outside the worktree, all explicitly sanctioned by the brief or the
task's own exception. No cd / cd .., no git stash, no pkill -f / pgrep -f. scratch/ for the builds and logs
(build-qfn, build-cuda-sm75, the logs). Commit after each numbered step, named paths (git add the changed files,
never git add -A); this report via git add -f past the shared .git/info/exclude entry that names it (the house
pattern). No Co-Authored-By / Claude-Session / Assisted-by lines. No sub-agents. No questions asked.