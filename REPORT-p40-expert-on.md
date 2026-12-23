# REPORT-p40-expert-on - D-063: p40_expert defaults ON on sm_61 (GitHub #34)

Base: saguaro/q1-int-14v (f1664b305, LOCAL). Branch: saguaro/q1-p40-expert-on. Plan: PLAN-p40-expert-on.md,
carried step by step; one commit per step (five code/doc steps) plus this report. No GPU, no engine run, no
nvidia-smi: everything below is CPU-only, inside this worktree; the GPU/card work is listed for the manager in
section 6. serve/qfn_engine.py untouched (no serve/ path in the diff).

## 1. What changed and why

**The default.** `p40_expert` - the grouped expert kernel's Qwen4 Q5_K / Q6_K gate / up and Q6_K down on the
fewer-waits register kernels - is on by default again. 1.4 defaulted it off for token identity
(PLAN-sm61-q5k-q6k-experts); off costs a Tesla P40 14-22 % of decode (issue #34 / D-063), so 1.3.x's P40 decode
speed comes back with it.

**The per-arch question the plan poses.** config/settings.toml's schema has no per-arch default mechanism -
tools/settings_schema.py carries one flat `default` per key (71 `default =` entries, all flat) - so per the
plan's own clause the default is flat `true`, and the switch is inert off sm_61 by the kernels' own guards.
The guard lines, proven here (the plan's "prove it with the guard lines"):

- `p40_expert_launch` (engines/qfn/src/kernels/cuda/expert_p40.cuh:283) returns false unless `p40_expert_on()`
  (:285) and is called from exactly one site: sm61_expert_grp.cuh:186.
- That site sits inside `sm61_grp_launch`, which first requires (sm61_expert_grp.cuh:180-183):
  `sm61_expert_grp_on()` - SAGUARO_SM61_EXPERT_GRP=1, the sm_61 row of runtime/tuning/qfn.toml:151, which
  nv_defaults.cpp's sm_61 table (`sm61 = mj == 6 && mn == 1`, nv_defaults.cpp:59) sets only on a 6.1 card;
  the Qwen4 shape (n_embd 2048, n_ff 512, no tail, :182); `sm61_grp_cc_ok()` - `sm61_grp_dev_class() >= 2`
  (:158-159); and 16-byte-aligned `down_off` (:183).
- At the call itself, `sm61_grp_dev_class() != 3` (sm61_expert_grp.cuh:186): with the cc_ok gate above, the
  only class left is 2 - compute capability 6.1 exactly (`sm61_grp_dev_class`, :139-156: cc 6.1 -> 2; cc 7.5
  -> 3 only with the opt-in SAGUARO_SM61_EXPERT_GRP_SM75; HIP -> 1, :141, so HIP never reaches it).
- The whole file is compiled only for the Qwen4 geo: the include site is `#if SAGUARO_KGEO_QWEN4`
  (iq_kernels.cu:5027-5029) and both `sm61_grp_launch` calls sit under the same guard (iq_kernels.cu:5035, 5129).

So on every card but a Tesla P40-class sm_61 the setting changes nothing; on sm_61 the register kernels take
the three covered combos with the pre-1.4 grouped kernel's values (the reporter's summation order, bitwise the
old `sm61_grp_kernel`, NOT row_dot's tree).

**Files, per step (each committed on its own):**

1. `0ee291cb1` - config/settings.toml: `[settings.p40_expert] default = true`, the doc string rewritten
   (true the default - issue #34 / D-063, inert off sm_61 by the guards; false - row_dot's bits).
2. `83e4c35bb` - the engine's runtime default follows the schema:
   engines/qfn/include/strata/core/kernel_settings.hpp's `KernelSwitches::p40_expert` true (settings_file.hpp
   parses a config's "settings" block OVER these, so with the store left false a config naming no key would
   still run the register kernels off - the plan's default would not reach the engine); plus the three stale
   "off by default / opt-in since 1.4" comments (expert_p40.cuh's header, sm61_expert_grp.cuh's launch note,
   sm61_expert_grp_parity.cpp's Q4_K arm note). Comments and one default value; no code path changes.
3. `b7eee4320` - the setup writes the setting on a P40 host: saguaro.py's new `keep_p40_expert` beside
   `keep_no_peer`, called from BOTH config writers - `write_config_qfn` (over `pc["gpus"]`) and
   `write_config_qwen4` (over the chosen cards) - each gated on `QF.pascal_only(...)`: a P40 host's config
   names `"settings": {"p40_expert": true}` (the switch's answer is the config's own rather than a later
   schema's); a config before that naming the key keeps its answer (the user's explicit false survives a setup
   again); a non-Pascal host's config carries no key. Tests: tools/test_setup_qfn.py's new `P40ExpertSetting`
   (3 tests) and tools/test_setup_qwen4.py's
   `Setup.test_the_p40_box_config_carries_p40_expert_true` (the issue #4 two-P40 box; the T4 default card's
   config carries no key).
4. `41756a4f5` - the pins: tools/test_settings_schema.py's `EXPECTED_DEFAULTS` p40_expert true;
   tools/test_resolved_settings.py's `GOLDEN_STORE` SAGUARO_P40_EXPERT "true" (the comment tells the arc: 1.4
   defaulted it off, D-063 / issue #34 turned it on again - the pin is 1.3.13's true once more) and the module
   docstring's "one deliberate 1.4 change" sentence updated.
5. `e7b0c0960` - the docs: CHANGELOG gains the plan's **"Fixed since rc1"** section with its bullet ("P40
   decode back to 1.3.x speed: `p40_expert` is on by default (issue #34)"), the 1.4.0 P40 bullet's "defaults to
   off now" sentence follows, and the Known differences P40 sentence now says the register-kernel calls answer
   with 1.3.x's bits by default again (`p40_expert = false` restores row_dot's bits); docs/RELEASE-1.4.0.md's
   Known differences P40 parenthetical follows the same way; docs/SETTINGS.md's hand-written
   `SAGUARO_P40_EXPERT` row rewritten and the generated settings table regenerated from config/settings.toml
   (tools/gen_settings_doc.py, `--check` rc 0, 105 keys / 73 top level, the p40_expert row now `true`).

## 2. Deviations and judgment calls (disclosed)

- **The plan's setup site does not exist.** The plan says "The setup (saguaro.py: where it writes
  sm61_dense_mmq for a P40) writes p40_expert = true on P40 hosts too." No such write exists in this tree:
  `sm61_dense_mmq` appears in no Python outside the schema tests and docs (grep of the tree), `git log --all
  -S "sm61_dense_mmq" -- saguaro.py families/` finds no commit that ever wrote it there, and the setup's P40
  path writes env keys through families.qfn.layout_env (PASCAL_ENV) - an env write is not available anyway
  (the 1.4 ban killed the literal SAGUARO_P40_EXPERT read; test_resolved_settings pins the old names dead).
  The plan's intent - the setup writes p40_expert = true on P40 hosts - is carried by the new `keep_p40_expert`
  in both config writers, where the setup knows the host is Pascal. Both writers, because the plan says "P40
  hosts" (host-level) and both families run on P40; the write is inert where the Qwen4-geo kernels never run
  (the Flash-Next engine copy compiles no p40_expert path - the guards above). The manager may want it in
  write_config_qwen4 only; moving it is a one-line change.
- **The C++ store default (step 2) goes one step beyond the plan's letter** (the plan names
  config/settings.toml only), but without it the engine's runtime default stays false and the plan's default
  would not reach any engine - settings_file.hpp parses configs over kernel_settings.hpp's store, not over
  settings.toml. The settings_file_test's default section pins no p40_expert value (verified before editing),
  so no C++ test needed a change.
- **"Fixed since rc1" is a new section.** No rc has been cut (the CHANGELOG's 1.4.0 heading still carries the
  `TODO(rc cut)` comment; the newest fixed-section is "Fixed since beta.16"), so the plan's section name gets
  its own heading above "Upgrading from 1.3.x", as the plan words it. The manager adds the rc date at the cut,
  as the heading's TODO says.
- **docs/UPGRADING-1.4.md is unchanged.** The plan asks to update "docs/RELEASE-1.4.0.md / UPGRADING-1.4.md
  wording that says 'false by default'" - neither file carries that phrase (the "false by default since 1.4"
  wording lives in docs/SETTINGS.md's rows, which are updated; RELEASE-1.4.0.md's P40 parenthetical is updated;
  UPGRADING-1.4.md's only p40_expert mention is the rename table row `SAGUARO_P40_EXPERT` -> `p40_expert`,
  which says nothing about a default). Nothing to change there; disclosed rather than invented.
- **The top-level CI cpu-ctest job is not runnable here.** .github/workflows/tests.yml's cpu-ctest configures
  the TOP-LEVEL project with `-DMAYA_GGML_DIR=third_party/llama.cpp` (a llama.cpp checkout CI itself fetches at
  3cf03257); this worktree has no third_party/llama.cpp (only beellama.cpp, exllamav3, the third_party/ggml
  header set and wheels), an empty MAYA_GGML_DIR makes CMake fetch over the network, and reading
  /data/llm/toolchains for it would cross the worktree rule beyond the brief's named HIP arguments. The
  engines/qfn CPU build + ctest below stands in: it builds and runs the very engine the diff touches
  (kernel_settings.hpp lives there), and the CI's own note says engines/qfn's CPU suite "builds and runs
  GPU-free". The top-level CPU registrations cover the Maya engines, which the diff does not touch.

## 3. Checks run here (CPU only, one at a time) and their results

- **tools.test_resolved_settings** (the plan's "settings resolver test for the default"): Ran 6, OK. The
  resolver compiles the tree's own lookup code and reads config/settings.toml, so SAGUARO_P40_EXPERT now
  resolves "true" from the store on sm_61/sm_75/gfx1201 alike - the pin's value is the schema's.
- **tools.test_settings_schema**: Ran 45, OK (EXPECTED_DEFAULTS follows settings.toml).
- **tools.test_setup_qfn** (the plan's "setup test for a P40 host", whole module): Ran 228, OK (skipped=4 -
  the module's own jinja2/model skips). Includes the new P40ExpertSetting's 3.
- **tools.test_setup_qwen4** (whole module): Ran 124, OK (skipped=7). Includes the new
  test_the_p40_box_config_carries_p40_expert_true.
- **tools suite** (`unittest discover -s tools`, the house venv python): Ran 4440, failures=4 errors=1
  (skipped=86) - the +4 over the base's 4436 are this branch's new tests. Every failure/error is the base's
  known set, none touching the diff:
  - test_rename_upstream.RealTree.test_check_passes_over_the_worktree and
    ...test_internal_tool_check_passes_over_the_worktree - the known base pair;
  - test_repo_tidy.RepoTidy.test_no_task_files_tracked - red solely on the three tracked task papers
    (FIX-REPORT.md, REPORT-int-14v.md, REVIEW-RESULT.md), the standard state the base's report records;
  - test_setup_dash.Start.test_a_start_runs_the_engine_on_the_screen - the pre-existing host-state Start
    error (the base fix pass's diagnosis confirmed again here: it fails alone, the traceback runs through
    saguaro.py's card_hold_refusal into setup.py's say against a SimpleNamespace mock, and the diff has zero
    paths on the traceback's files beyond that untouched code);
  - test_setup_dash.IdleScreen.test_ready_and_quiet_slows_the_timers_and_lays_out_rarely - the load flake
    (wall-clock assertion): passes alone at this tip (re-verified here, 4.5 s OK), as it did at the base.
  Note: the first suite run went out with the system python3, which lacks jinja2 - 4383 tests, 7 failures +
  54 errors, every extra one a `ModuleNotFoundError: No module named 'jinja2'` (serve.server's import chain)
  or a consequence of it; the suite was then re-run with the house venv
  (/opt/llm/saguaro/.venv/bin/python, the brief's named interpreter) and the set above is that run's
  (scratch/tools_suite.out vs scratch/tools_suite_venv.out).
- **HIP syntax check** (the brief's, never deferred): `python3 tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  rc 0 - "app 2 of 2, engines/qfn 264 of 264, ggml 56 of 56, models/ 35 of 35, runtime/ 14 of 14, scratch 6
  of 6, src/ 192 of 192, tests/ 75 of 75, tools/ 2 of 2 HIP compiles clean for gfx1201" (646/646; the log in
  scratch/hip_syntax_check.out).
- **CPU build** (the plan's): engines/qfn standalone, `cmake -S engines/qfn -B scratch/build-qfn-cpu -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DSAGUARO_BUILD_TESTS=ON` (no CUDA, no HIP - configure rc 0),
  `cmake --build ... -j 32` rc 0, 381/381 targets, zero warnings/errors in the log
  (scratch/qfn_cpu_build.out); `CUDA_VISIBLE_DEVICES= ctest --test-dir scratch/build-qfn-cpu` : 153/154
  passed (1165.8 s). The one failure, platform_numa_test, is the host's: this box has 2 NUMA nodes and the
  test's mapping-bound expectation is the single-node one - the class CI's gpuless-ci.md records ("assume a
  single-node topology and fail on a multi-node host"); the diff has zero paths under engines/qfn/src/platform/.
- **The two host gates the diff's own files name**, built and run directly as well (both also ride the ctest
  above): settings_file_test (`g++ -std=c++17 -Wall -Wextra`, rc 0, run rc 0 - the settings parse including
  p40_expert's known-key, type and range refusals) and sm61_grp_exact_test (`g++ -ffp-contract=off
  -fno-strict-aliasing`, rc 0, run PASS rc 0 - the grouped kernel bitwise against row_dot's tree plus the fp64
  oracle, every type).

No CUDA build (the plan names none; the brief's CUDA note applies only where a CUDA check is owed - none is).
No GPU test, no engine, no nvidia-smi run. Relative paths only; scratch/ for every log and build folder; no
cd, no git stash, no pkill -f/pgrep -f; no sub-agents; no questions asked; no attribution lines; no
git add -A; nothing pushed (the manager's).

## 4. Commit list

| commit | step |
|---|---|
| 0ee291cb1 | 1 - config/settings.toml: default true + doc |
| 83e4c35bb | 2 - kernel_settings.hpp store default true + the three stale comments |
| b7eee4320 | 3 - saguaro.py keep_p40_expert in both writers + the two test modules' new tests |
| 41756a4f5 | 4 - the schema and resolver pins |
| e7b0c0960 | 5 - CHANGELOG (Fixed since rc1), docs/SETTINGS.md (row + regenerated table), docs/RELEASE-1.4.0.md |
| (this)   | - REPORT-p40-expert-on.md (force-added past the shared exclude, the house pattern) |

## 5. What a reviewer should check first

- The guard chain of section 1 - it is the whole safety argument for a flat `true`: the switch can only ever
  fire on compute capability 6.1 with SAGUARO_SM61_EXPERT_GRP=1 (the sm_61 table's own row) and the Qwen4
  2048/512 shape.
- keep_p40_expert's three-way rule (config names it -> keep; Pascal host -> true; else nothing) and its two
  call sites - the deviation of section 2's first bullet is a judgment call the manager can narrow.
- The CHANGELOG's Known differences P40 sentence: with the setting on by default, the Q5_K / Q6_K gate/up and
  Q6_K down calls answer with 1.3.x's bits again, while the Q4_K / Q8_0 calls keep 1.4's row_dot tree - the
  residual greedy difference on P40 is the other types plus the memory runtime's residency pacing, and the
  bullet says so.

## 6. GPU / card work left to the manager (nothing of it run here)

1. **The issue #34 measurement itself**: on the 2x Tesla P40 box, Qwen4-35B-A3B (UD-Q4_K_XL and UD-Q6_K)
   decode with the new default - the engine says `saguaro p40-expert:` on first use - and the decode is back
   to 1.3.x's speed (off = -14..-22 % per the issue).
2. **Greedy confirmation on P40**: the G2 KL / checkable-question set and the greedy prompts against 1.3.13 -
   the Q5_K / Q6_K gate/up and Q6_K down calls should answer with 1.3.x's bits again (the register kernels are
   bitwise the old sm61_grp_kernel); the Q4_K / Q8_0 types keep 1.4's row_dot tree, so the residual difference
   is expected and the Known differences bullet is the record.
3. **Inertness on the other cards**: a T4 (sm_75) and a gfx1201 run - no `saguaro p40-expert:` line, answers
   bitwise unchanged from the base (the guards above say it cannot fire; a card run confirms).
4. **The full CUDA engine build** on the card boxes (the CPU build is done here; the GPU build - sm_61 included
   - is the manager's), then a P40 host's `--setup` re-run: the written config carries
   `"settings": {"p40_expert": true}`, and a config carrying an explicit `false` keeps it (keep_p40_expert's
   first rule).
5. **The full ctest on a single-node box** if the manager wants platform_numa_test green (section 3: it fails
   here for the host's 2-node topology, zero diff relevance).

## 7. Open questions

- Q1: the plan's setup site does not exist (section 2) - is writing it in BOTH config writers (as done) what
  the manager wants, or qwen4-only?
- Q2: the "Fixed since rc1" heading is new (no rc cut yet); the manager may retitle or fold it at the rc.
- Q3: docs/UPGRADING-1.4.md carries no default wording to update (section 2) - confirmed nothing owed there?
- Q4: platform_numa_test's multi-node failure (section 3) is environmental and predates this branch; it is
  listed with CI's gpuless-ci.md note - does the manager want it filed as a follow-up?
- Q5: the top-level cpu-ctest job needs third_party/llama.cpp, absent here (section 2) - the engines/qfn CPU
  build + ctest stands in; is that accepted for this plan?