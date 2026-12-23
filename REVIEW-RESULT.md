# REVIEW-RESULT - p40-expert-on (D-063: p40_expert defaults ON on sm_61, GitHub #34) - at the coder's tip

MERGE-WITH-NITS

Read-only review of `git diff f1664b3052a622859c60614e78d95be9a6a7d80f..HEAD` (7ea02ee81 - the coder's branch
tip: the five code/doc steps plus REPORT-p40-expert-on.md) against PLAN-p40-expert-on.md and
REPORT-p40-expert-on.md. Every load-bearing claim was re-verified first-hand here. The diff is clean and fully
conforms to the plan: the default flips to true (config/settings.toml and the engine's C++ store), the setup
writes it into a P40 host's config, the pins and docs follow, the guard chain that keeps the flat true inert
off sm_61 is verified line by line, the feature-OFF path is byte-identical, and the tests genuinely exercise
the change. One trivial documentation nit (a CHANGELOG cross-reference points the wrong way) and several
disclosed judgment calls that need no action. Nothing here is a manager action, a missing tool or file, or a
scope decision, so no BLOCKED.md is owed.

## Findings

### FIX-FIRST

None. Every numbered plan item is done (table below); no required item was skipped or deferred by the coder;
no test was changed from answered to refused and no assertion weakened - the diff's test changes are pure
additions (the resolver/schema pins and the two new setup tests), and the existing tests that are red in the
suite are the base's known failures or load flakes, none a diff regression (triaged below).

### Nits

- **N1 - CHANGELOG.md:89, a cross-reference points the wrong way.** The 1.4.0 P40 bullet says "see 'Fixed
  since rc1' **above**", but the only "Fixed since rc1" heading is CHANGELOG.md:149 - **below** the reference.
  The 1.4.0 block runs :14-:216 and :149 is its sole bold "Fixed since" heading; the bullet at :86-89 sits in
  the main 1.4.0 list above the section, so a reader sent "above" looks the wrong way. "above" should be
  "below". Trivial, non-blocking, a one-word doc fix; the section itself carries the plan's bullet correctly
  (CHANGELOG.md:149-158). (CHANGELOG.md:186's "P40 bullet above" is correct - that bullet is at :86.)

### INFO (no action asked)

- **I1 - The plan's setup site does not exist; the intent is carried another way (disclosed, REPORT section
  2).** The plan points at "saguaro.py: where it writes sm61_dense_mmq for a P40". No such write exists:
  `sm61_dense_mmq` appears in no Python outside the schema tests (tools/test_settings_schema.py:55-56,133-134,
  tools/test_cfg7_completeness.py:469-470) and `git log --all -S "sm61_dense_mmq" -- saguaro.py families/`
  finds no commit that ever wrote it there. The coder carries the plan's intent - the setup writes
  p40_expert = true on a P40 host - with the new `keep_p40_expert` (saguaro.py:12386-12397), called from both
  config writers (write_config_qfn :12629 over pc["gpus"], write_config_qwen4 :13478 over the chosen cards),
  each gated on `QF.pascal_only` (families/qfn.py:427-429, every card cc 6.x). Verified: the three-way rule (a
  config naming the key keeps its answer; a Pascal host gets true; a non-Pascal host carries no key) and the
  tests cover all three arms.
- **I2 - The write in write_config_qfn is inert but harmless (disclosed, REPORT Q1).** p40_expert only affects
  the Qwen4-geo kernels: expert_p40.cuh is included solely under `#if SAGUARO_KGEO_QWEN4`
  (engines/qfn/src/kernels/cuda/iq_kernels.cu:5027-5029), so the Flash-Next/qfn engine compiles no p40_expert
  path and never reads the stored switch. Writing the key there is harmless (the value is stored, read by
  nothing) and forward-looking; the coder flagged both-writers-vs-qwen4-only as the manager's call (REPORT Q1).
  Not a defect.
- **I3 - The C++ store default goes one step beyond the plan's letter, but is required (disclosed).** The plan
  names config/settings.toml; the coder also flipped the engine's runtime default
  (engines/qfn/include/strata/core/kernel_settings.hpp:44, false -> true). Verified necessary:
  engines/qfn/include/strata/core/settings_file.hpp parses a config's "settings" block OVER kernel_settings.hpp's
  store, not over settings.toml, so with the store left false a config naming no key would still run the
  register kernels off. Verified settings_file.hpp knows the key (:92, :328, :339) and
  engines/qfn/tests/core/settings_file_test.cpp pins no default (it sets p40_expert:false explicitly at :145 and
  asserts the parse at :170, so the store default does not move it).
- **I4 - docs/UPGRADING-1.4.md carries no default wording (disclosed, verified).** The plan asks to update
  "RELEASE-1.4.0.md / UPGRADING-1.4.md wording that says 'false by default'". RELEASE-1.4.0.md's P40
  parenthetical is updated (docs/RELEASE-1.4.0.md:78-80); UPGRADING-1.4.md's only p40_expert mention is the
  rename row (:164), which says nothing about a default, and a grep for "false by default / defaults to off /
  default since 1.4 / opt-in since 1.4" across docs/, CHANGELOG.md and config/settings.toml finds no stale
  wording left (the only hits are the new "true by default" text explaining 1.4's history). Nothing owed there.
- **I5 - The guard chain that makes the flat `true` safe (the plan's "prove it with the guard lines") - verified
  line by line.** p40_expert_launch (engines/qfn/src/kernels/cuda/expert_p40.cuh:283) returns false unless
  p40_expert_on() (:285) and is called from exactly one site, sm61_expert_grp.cuh:187, inside sm61_grp_launch.
  That first requires sm61_expert_grp_on() (SAGUARO_SM61_EXPERT_GRP=1 - the sm_61 row of
  runtime/tuning/qfn.toml:151, which nv_defaults.cpp's `sm61 = mj == 6 && mn == 1`
  (engines/qfn/src/core/nv_defaults.cpp:59) sets only on a 6.1 card), the Qwen4 2048/512 shape
  (sm61_expert_grp.cuh:182), sm61_grp_cc_ok() (dev_class >= 2, :158-159) and a 16-byte-aligned down_off (:183);
  at the call, sm61_grp_dev_class() != 3 (:187), and with the cc_ok gate the only class left is 2 = compute
  capability 6.1 exactly (sm61_grp_dev_class :139-156: cc 6.1 -> 2; cc 7.5 -> 3 only with the opt-in
  SAGUARO_SM61_EXPERT_GRP_SM75; HIP -> 1 at :141, so HIP never reaches it). The include site is
  `#if SAGUARO_KGEO_QWEN4` (iq_kernels.cu:5027-5029) and both sm61_grp_launch calls sit under the same guard
  (iq_kernels.cu:5035, 5129). So the switch can fire only on compute capability 6.1 with
  SAGUARO_SM61_EXPERT_GRP=1 and the Qwen4 2048/512 shape - inert on every other card.
- **I6 - The feature-OFF path is byte-identical.** With p40_expert=false (explicit) or on any non-sm_61 card
  (where I5's guards make it inert), p40_expert_launch returns false and sm61_grp_kernel takes the Q5_K / Q6_K
  gate/up and Q6_K down calls with row_dot's bits - the pre-diff default path. The diff's kernel_settings.hpp
  change flips only the DEFAULT; the explicit-false path and the guards are untouched, and the .cuh/.cpp changes
  are comments only.
- **I7 - The top-level CI cpu-ctest job needs third_party/llama.cpp, absent here (disclosed).** The plan names
  "CPU build", not the top-level cpu-ctest; the engines/qfn standalone CPU build + ctest (run here, and by the
  coder) builds the very engine the diff touches (kernel_settings.hpp) and is the plan's "CPU build". The
  top-level cpu-ctest covers the Maya engines, which the diff does not touch.
- **I8 - tools/test_repo_tidy is red at this tip on the tracked task papers** (FIX-REPORT.md,
  REPORT-int-14v.md, REPORT-p40-expert-on.md, REVIEW-RESULT.md) - the repo's standard task-branch state; they
  drop at the manager's merge. The report's base run recorded three; the coder's force-added
  REPORT-p40-expert-on.md makes four. Pre-existing class, not a diff defect.

## Checks run here (CPU only, one at a time)

| check | result |
|---|---|
| tools.test_resolved_settings (the plan's resolver default) | 6 OK - GOLDEN_STORE SAGUARO_P40_EXPERT "true" resolved from the store (tools/test_resolved_settings.py:91, :154-161), so the pin exercises the default |
| tools.test_settings_schema | 45 OK - EXPECTED_DEFAULTS p40_expert True against SS.defaults (tools/test_settings_schema.py:114, :225-226) |
| tools.test_setup_qfn (the plan's P40-host setup test) | 228 OK (skipped=1); the new P40ExpertSetting 3 OK (tools/test_setup_qfn.py:841-875) |
| tools.test_setup_qwen4 | 124 OK; the new test_the_p40_box_config_carries_p40_expert_true OK (tools/test_setup_qwen4.py:623-632) |
| tools suite (unittest discover -s tools) | Ran 4440, failures=6 errors=2 (skipped=86) - triaged below; no failure touches the diff (log scratch/review_tools_suite.out) |
| HIP syntax check (the brief's exact command, never deferred) | rc 0 - 646/646 clean for gfx1201: app 2/2, engines/qfn 264/264, ggml 56/56, models/ 35/35, runtime/ 14/14, scratch 6/6, src/ 192/192, tests/ 75/75, tools/ 2/2 - matches the report exactly (log scratch/review_hip.out) |
| CPU build (the plan's): engines/qfn standalone | configure rc 0; build 381/381 rc 0, zero warnings/errors (scratch/review_qfn_cpu_configure.out, scratch/review_qfn_cpu_build.out) |
| CPU ctest (CUDA_VISIBLE_DEVICES= empty) | 150 passed, 0 failed, 4 skipped of 154 (scratch/review_qfn_cpu_ctest.out) - the 4 skips are environmental (below); platform_numa_test PASSED here |
| tools/gen_settings_doc.py --check | rc 0 - docs/SETTINGS.md's generated table matches config/settings.toml |
| serve/qfn_engine.py | zero diff, no serve/ path in the diff (the generated file untouched) |
| CUDA build | not run: the plan names none ("Tools suite + CPU build"); the diff's CUDA-source changes are comments only (expert_p40.cuh, sm61_expert_grp.cuh) plus a bool default, so no CUDA check is owed; the full CUDA engine build is the manager's (REPORT section 6) |

### The tools suite's 6 failures + 2 errors, triaged

The report's run recorded failures=4 errors=1; this run's set is the report's known base failures plus four
load flakes, and nothing else:

- Known base failures (the report's set, each re-confirmed): test_rename_upstream.RealTree
  .test_check_passes_over_the_worktree and .test_internal_tool_check_passes_over_the_worktree (the pre-existing
  rename residue, touching none of the diff's files); test_repo_tidy.test_no_task_files_tracked (I8);
  test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen (the pre-existing host-state error - the
  traceback runs saguaro.py:7929 start -> card_hold_refusal -> setup.py:44 say against a SimpleNamespace mock,
  none of it in the diff).
- Four load flakes, re-run ALONE and passing: test_setup_tui.Screen x3 (test_the_screen_is_ready_when_the_
  server_answers_though_the_ready_line_was_missed - a textual '#card' tick race; test_ctrl_c_twice_stops_the_
  setup_and_the_running_command and test_maya_runs_on_the_screen_after_the_setup_and_ctrl_c_stops_it_as_
  without_it - SIGINT/thread timing) and test_p40_sweep_disk.SweepDiskTest.test_ctrl_c_trap_removes_every_
  session_folder (returncode 130 signal timing). tools.test_setup_tui re-run alone: 25 OK;
  tools.test_p40_sweep_disk alone: 13 OK. They are signal/thread/TUI-timing tests that flaked under this
  review's parallel HIP run plus other worktrees' builds; none touches the diff. (The report's IdleScreen
  flake passed in this run.)

### The CPU ctest's 4 skips and platform_numa_test, both environmental

- The 4 skips are CPU-feature / ggml-fork conditions, orthogonal to the diff (which has zero paths under
  engines/qfn/src/kernels/cpu/): expert_multi_test skips without AVX-512
  (engines/qfn/src/kernels/cpu/expert_multi_test.cpp:58-60), native_hadamard_test and tq_cpu_parity /
  tq_cpu_parity_avx2 skip when the ggml build lacks the trellis types
  (engines/qfn/src/kernels/cpu/native_hadamard_test.cpp:307, the agention fork).
- platform_numa_test PASSED here (0.19 s); the report's run failed it. Its environment-sensitive part is the
  bound-mapping check (engines/qfn/src/platform/numa_test.cpp:56-71: maps 64 MiB per node, asserts the pages
  land on the bound node), which depends on the kernel honoring NUMA bindings under the current host memory
  state - this box has 2 nodes (lscpu), so the test is state-dependent across runs. The diff has zero paths
  under engines/qfn/src/platform/, so it cannot affect this test either way. This run's ctest is therefore
  cleaner than the report's (0 failed, vs the report's 1 environmental failure).

## GPU tests left to the manager

None run here (no GPU, no engine, no nvidia-smi, no CUDA/HIP test binary - the HIP check is compile-only).
The report's section 6 list stands, in its order: the issue #34 decode measurement on the 2x P40 box; the P40
greedy confirmation against 1.3.13; the T4 (sm_75) and gfx1201 inertness runs; the full CUDA engine build and
a P40 host's --setup re-run (the written config carries `"settings": {"p40_expert": true}`, and a config
carrying an explicit false keeps it - keep_p40_expert's first rule); and a single-node ctest if
platform_numa_test's green is wanted.

## Plan conformance

| # | Plan item | Status |
|---|-----------|--------|
| 1 | config/settings.toml [settings.p40_expert] default true where the card is sm_61 (flat true - the schema has no per-arch default mechanism), inert off sm_61 proven with the guard lines | done - 0ee291cb1 (flat true; I5's guard chain verified line by line; the per-arch mechanism's absence verified - tools/settings_schema.py carries one flat default per key) |
| 2 | the setup (saguaro.py) writes p40_expert = true on P40 hosts too | done - b7eee4320 (keep_p40_expert in both writers, I1/I2; the plan's sm61_dense_mmq site does not exist in this tree - verified by grep and git log -S - so the intent is carried where the setup knows the host is Pascal) |
| 3 | docs/SETTINGS.md row + CHANGELOG "Fixed since rc1" bullet + docs/RELEASE-1.4.0.md / UPGRADING-1.4.md "false by default" wording | done - e7b0c0960 (SETTINGS.md row + regenerated table, gen_settings_doc --check rc 0; CHANGELOG Fixed-since-rc1 :149-158 + the 1.4.0 bullet + the Known differences sentence; RELEASE-1.4.0 parenthetical; UPGRADING-1.4.md carries no such wording - I4). Nit N1: the CHANGELOG.md:89 cross-reference points the wrong way |
| 4 | tests: the settings resolver test for the default; the setup test for a P40 host | done - 41756a4f5 (the resolver + schema pins) and b7eee4320 (the two setup tests); all re-run here, OK (checks table above) |
| 5 | Tools suite + CPU build | done - verified here: the tools suite (the base's known failures + load flakes, no diff failure), the engines/qfn CPU build 381/381 rc 0 + ctest 150 passed / 0 failed / 4 environmental skips |
| 6 | Commit; REPORT | done - the five step commits (0ee291cb1, 83e4c35bb, b7eee4320, 41756a4f5, e7b0c0960) + REPORT-p40-expert-on.md (7ea02ee81) |

Rules checked: PLAT-1 (spec.lock:140 - p40_expert's rule per config/settings.toml:848; the diff flips only the
setting's default value and the guard chain that keeps it inert off sm_61, the rule's behaviour is untouched);
plans/arch-next/SPEC-saguaro.md and ref/SPEC-saguaro.md absent from this worktree (verified), ids from
spec.lock per house precedent.

REVIEW-RESULT.md the only file written and committed (named-path add -f past the shared exclude that names it,
the house pattern); no code/plan/config/test/fixture/generated file edited (serve/qfn_engine.py untouched, no
serve/ path in the diff); no BLOCKED.md (no FIX-FIRST ground - every plan item is done, and nothing here is a
manager action, a missing tool or file, or a scope decision); no GPU/engine/nvidia-smi/CUDA/HIP test binary
(the HIP check is compile-only); the two /data/llm/toolchains paths appear only as the brief's HIP command's
tool arguments; no path outside the worktree read, listed or written; scratch/ for every log
(review_tools_suite.out, review_hip.out, review_qfn_cpu_configure.out, review_qfn_cpu_build.out,
review_qfn_cpu_ctest.out); relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no
questions asked; no Co-Authored-By/Claude-Session/Assisted-by lines; no git add -A; nothing pushed (the
manager's).