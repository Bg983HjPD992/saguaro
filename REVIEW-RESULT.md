# REVIEW-RESULT.md - review-hand-1217: the manager's hand commits of the night (read-only, docs-level)

Base: int-140b2. This worktree's HEAD is 2cb9dc67ec = v1.4.0-beta.3. Per PLAN-review-hand-1217.md: review
int-140b2's hand commits 13374702d1 and 2cb9dc67ec^..2cb9dc67ec - note the tq.cuh CONFIGURE_DEPENDS removal
the plan describes is 2cb9dc67ec's parent 71c3973032 (2cb9dc67ec itself touches CHANGELOG + VERSION only);
both are reviewed, since the beta.3 changelog claim describes 71c3973032's change - and then saguaro/q1-int-1311b
merge 211fe52d47's CHANGELOG conflict resolution. Report only; no fixes committed.

## Verdict

**MERGE-WITH-NITS** (provisional until step 2 lands; step 1's findings are nits - the code commits are correct,
three beta.2 changelog bullets overstate what is live at beta.2, and the notes should be reworded before they
go to GitHub Releases, which the CHANGELOG header says carries them).

## Step 1 - int-140b2 hand commits (13374702d1, 71c3973032, 2cb9dc67ec)

### What the commits contain (verified)

- **13374702d1** "Saguaro 1.4.0-beta.2 (prerelease)": VERSION 1.4.0-beta.1 -> 1.4.0-beta.2; CHANGELOG +18/-7 -
  the beta.2 section (intro + 6 bullets) added under the existing beta.2 heading, and the
  "Fixed: `--update` now migrates a build folder configured with another generator to Ninja" bullet removed
  from the beta.1 section. Nothing else (stat: CHANGELOG.md + VERSION).
- **71c3973032**: engines/qfn/cmake/strata_ggml_tq_overlay.cmake - the single line
  `set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${_tq}/tq.cuh")` removed. Nothing else.
- **2cb9dc67ec** "Saguaro 1.4.0-beta.3 (prerelease)": VERSION -> 1.4.0-beta.3; CHANGELOG +8 - the beta.3
  section (one bullet) added above the beta.2 section. Nothing else.
- Tags line up: v1.4.0-beta.1 = 23db32e5d8, v1.4.0-beta.2 = 13374702d1, v1.4.0-beta.3 = 2cb9dc67ec;
  beta.1 IS an ancestor of beta.2, so `git log v1.4.0-beta.1..v1.4.0-beta.2` (105 commits, 13 merges) is a
  meaningful "what merged" record.

### The plan's third question - the beta.1 section losing the Ninja bullet: CORRECT

- At the v1.4.0-beta.1 tag the beta.1 section carries four bullets and **no** Ninja bullet - the published
  beta.1 notes never claimed the feature.
- The feature is post-beta.1: its implementation 632eb5b2ae is **not** an ancestor of v1.4.0-beta.1
  (`git merge-base --is-ancestor`: no), and its merge 0932f7cb91 is inside v1.4.0-beta.1..v1.4.0-beta.2 -
  it first ships in beta.2.
- The bullet landed in the beta.1 section only because that was the only 1.4 section when the branch cut -
  867bb69249's own commit message says so and flags exactly this release action: "(The plan says 'the
  1.4.0-beta section'; the only one is 1.4.0-beta.1, which matches VERSION 1.4.0-beta.1 - the REPORT's Open
  questions notes a release may prefer a separate beta.2 section + VERSION bump, a release action not taken
  here.)" 13374702d1 took that action.
- The move is verbatim: the removed 7-line block (from 13374702d1^'s beta.1 section) and the added 7-line
  block (in 13374702d1's beta.2 section) are byte-identical (diffed from the two file states).
- After the move the beta.1 section at beta.2 is **byte-identical** to the beta.1 section at the tag (diffed):
  the published beta.1 notes are not rewritten, and the feature is claimed only in the release that ships it.
  Correct - yes, because it merged after beta.1.
- (Consistent neighbor: the beta.2 section's long-ctx bullet - added under a beta.2 heading by 3e075510c8 on
  the longctx branch, merged 7e19d88439 - also stays under beta.2; that fix merged after beta.1 too.)

### What is true of the merged code (the plan's first question, claim by claim)

- **The Mac in the gate set** - TRUE: tools/gate/run.py at beta.2 carries the mac host entry with
  `"quant": "UD-IQ3_XXS"` (:110), `"max_context": 524288  # 512K per conversation` (:113),
  `"guarantee": "2 x 512K"` (:115) and the module docstring "production config shape 2 x 512K at parallel 2"
  (:31); the entry runs the QFN Metal engine (engines/qfn/metal) on the Mac; the test pins the quant
  (tools/gate/test_gate_run.py:518). Merged as 91b81f5f67 (q1-p2-mac-gate).
- **One CMake build for every engine** - TRUE: the top build builds every engine - maya (CMakeLists.txt:988),
  maya-ds4 (:1005), maya-mm3 (:1241), maya-hy4 (:1261), saguaro-ik2 (:1541), saguaro-ling (:1748) - and
  engines/qfn joins it with add_subdirectory (:2878, :2899): "QFN stops being an ExternalProject - engines/qfn
  joins the top build with add_subdirectory, one cmake process and one shared cache" (465a52d875, inside
  beta.1..beta.2, so the claim first holds at beta.2).
- **Route allocations go through the ledger** - TRUE for QFN: engines/qfn/include/strata/core/mem_route.hpp
  "every QFN allocation routes through the Ledger here"; the routed_* wrappers are "the ONLY place engines/qfn
  calls the raw runtime allocation names" and tools/lint/raw_alloc.py fails on a raw allocation anywhere else
  in engines/. (The ledger header's own precision: the engine "records through the route ... but does not
  allocate THROUGH the Ledger yet" - observe-only booking, which the bullet's "booked"/"go through" phrasing
  matches.)
- **The beta.3 bullet** - TRUE of 71c3973032 (details below).
- **The beta.2 intro** ("1.4's memory accounting foundation, with no intended change in how a model answers.
  A test release for the gates on every host, not a release candidate.") is consistent with the merged state:
  the ledger is observe-only, the planner/tables unwired (see the nits), the rest is tooling and gates.

### The beta.3 bullet - true of the merged code

- The fix removes exactly the line the bullet describes: the explicit CMAKE_CONFIGURE_DEPENDS on
  `${_tq}/tq.cuh`, one line below `configure_file("${_tq}/tq.cuh" "${OUT}/tq.cuh" COPYONLY)`
  (strata_ggml_tq_overlay.cmake:168 at beta.3).
- "listed tq.cuh as a configure input **a second time** (configure_file already does)" - verified: CMake's
  configure_file tracks its input - "If the input file is modified the build system will re-run CMake to
  re-configure the file and generate the build system again" (`cmake --help-command configure_file`, cmake
  3.31.6, read from the installed cmake's documentation; nothing configured or built) - so the explicit entry
  BLD-1 added was the second listing, and removing it keeps tq.cuh watched (no staleness regression of the
  kind 28b22268a7 raised for configure_file copies).
- "the trellis prompt-kernel overlay" - the file's own header: "MMQ prompt kernels for the Gyro trellis types
  (TQ2_T, TQK6, TQK7)"; tq is the trellis-quant library (engines/qfn/third_party/ggml-tq; docs/QUANT-PLAN.md
  "ExLlamaV3's trellis/QTIP-style format"). The naming is the repo's own.
- "the 1.4.0-beta.2 update on every CUDA host" - consistent with the history: the duplicate listing was added
  by BLD-1 (28b22268a7, "the configure-time copies that compile into the engine watch every input they read:
  ... and tq.cuh"), which predates beta.1 - but the failure needs the shared build dir, and p1-one-cmake
  (465a52d875, qfn joins the top build) is inside beta.1..beta.2, so beta.2 is the first release whose update
  reconfigures a folder holding Qwen4's engine beside the NVIDIA engines. "in a build folder that holds
  Qwen4's engine as well" matches.
- "Checked with a fresh configure of the stock setup's options: it fails without the fix and builds with it" -
  the manager's verification, on record in 71c3973032's message (the quoted ninja error matches); not re-run
  here under the plan's no-build rule.

### Nits - three beta.2 bullets overstate what is live at beta.2 (report-only; the manager rewords)

**N1 - the Memory ledger bullet.** "every engine allocation is booked to an owner (weights, experts, K/V,
scratch, reserves) in one ledger, reconciled against what the driver reports; route allocations go through it,
the Metrics page reads it."
- "every engine allocation" is QFN-only at beta.2: the raw_alloc lint's scope is "engines/ - the plan's lint
  fails on a raw allocation in engines/qfn, and the allowlist is for the other engines at their P7 ports"
  (tools/lint/raw_alloc.py docstring); engines/ contains only qfn; src/ (the Maya-family engines) carries no
  saguaro/mem include or routed allocation (git grep empty); raw_alloc_allow.txt has "(no active entries)"
  because the other engines are not yet under engines/ at all. Suggested reword: "every Qwen4 engine
  allocation".
- "reserves" is not an owner tag: the ledger's owners are weights, kv, experts, vision, scratch, blas_ws,
  graph_pool, comm, driver, pinned_staging, other (runtime/mem/include/saguaro/mem/ledger.hpp:38-40,
  owner_name()).
- "reconciled against what the driver reports" - the reconcile component is merged (runtime/mem/include/
  saguaro/mem/reconcile.hpp + runtime/mem/tests/reconcile_test.cpp) but **nothing calls it at beta.2**: its
  own header says "in P2 this is observe-only: nothing in the engines calls the Ledger yet (P2 item 4), so
  nothing calls this"; the one "reconcile" hit in engines/qfn/src (generate.cpp:6190) is the English word;
  tools/gate/ mentions reconcile only in the Mac GM row's text (run.py:161, :176) and no gate module computes
  it.
- "the Metrics page reads it" - the server side exists (serve/mem_ledger.py; serve/server.py:6664 the "mem"
  section, :6796-6800 the saguaro_mem_bytes{device,owner} rows, :12354 say_load_table) but **the engine never
  emits the report at beta.2**: no "INFO mem"/"mem=" exists anywhere in engines/ (git grep), the route exposes
  table() (mem_route.hpp:110) and nothing formats it; the engine-side emitter was deferred to P2 item 4 - the
  metrics-owner review (95eb9b5453) called that "the one judgement call for the manager" - and route-allocs
  (9d223782dc) merged without it (`git log v1.4.0-beta.2 -S "INFO mem"` finds only the serve-side commits).
  The report is dormant: section(None) -> None, prom_rows -> [], /metrics byte-identical without it (verified
  in 8136ddd990's own re-run). Suggested reword: name the dormancy ("the engine's report rides the next
  ledger step; the /metrics and load-line side is in place").

**N2 - the Planner bullet.** "at load the planner works out what the configured context and parallel count
need on each card and in host RAM, and reports it; it reports and warns only, it does not refuse a load."
- At beta.2 the planner is a library and a dev CLI, not a load-time component: planner.hpp's own header - "A
  library and nothing else ... Nothing is refused here and nothing is allocated: the verdict is a number, the
  caller decides (P3 makes an invalid config stop the load; today's `--plan` only prints it)". The mem-plan CLI
  (runtime/mem/src/plan_main.cpp) stays under the MAYA_BUILD_TESTS guard (4e5f076ffc), so a stock install has
  no planner to run; nothing in serve/ or the engines calls saguaro::mem::Planner at beta.2 (server.py has
  zero planner references; the only saguaro/mem users outside runtime/mem are mem_route.hpp (the ledger side),
  serve/mem_ledger.py, tests/mem_planner_test.cpp and rename_rules.py); the gate does not run it. The
  planner-report branch's four-config verdicts (c211dfe93a) were produced by running the CLI on fixtures -
  the bullet presents that tool's output as load-time behaviour.
- "it does not refuse a load" - TRUE (planner.hpp "Nothing is refused here"; the planner-report review: the
  Mac's over-allocation was "flagged not refused"). Suggested reword: drop "at load ... and reports it; it
  reports and warns only" for what beta.2 has ("works out what the configured context and parallel count need
  on each card and in host RAM and reports the verdict - the dev tool today; P3 wires it into the load, where
  it reports and warns only and never refuses").

**N3 - the Settings and tuning files bullet.** "settings and per-card tuning come from generated TOML tables
instead of hand-kept code lists."
- settings: config/settings.toml is a **hand-kept** schema, not generated (committed as-is by 65e3b30908; its
  header marks only env_reads_allow.txt as "generated by tools/check_env_ban.py --write"), and **nothing loads
  settings at runtime at beta.2** - the validator is tools-only (tools/settings_schema.py; git grep for
  settings_schema/settings.toml/env_reads_allow across serve/, engines/, src/, saguaro.py, setup.py and
  tools/gate/ is empty) and the branch's own review flagged it (23d452128a N1: "item 2's 'used by setup and
  server' is importable-not-wired (enforcement is P3 item 1)").
- tuning: the table **is** generated (tools/gen_tuning_table.py -> include/saguaro/config/tuning_table_
  generated.hpp) but it is a **C++ header, not a TOML table**; its rows are per-arch capability classes
  (CFG-5's 25 classes) and carry "NO tuning values - values arrive by calibration (CFG-6)" (70faf13921); and
  **nothing reads it yet** - "Nothing reads the header yet (the plan's own words: 'No behaviour change: the
  engines don't read it yet'); P3 wires it" (the generator's docstring), pinned inert until P3 on purpose
  (5aa15d7e0d: "nothing in src/, engines/, serve/, tools/, include/ names the header but the generator, this
  test and the header itself"). "per-card" also overstates the rows: they are per-arch/per-family policy and
  capability data, not per-card tuning values.
- "instead of hand-kept code lists" is directionally right about intent (the generator folds scattered
  constants - e.g. DS4's SAGUARO_DS4_ELASTIC_HOLD_S - into one generated source), but the swap-over is not
  done at beta.2.

### Also checked (step 1)

- VERSION bumps correct (beta.2 -> 1.4.0-beta.2, beta.3 -> 1.4.0-beta.3) and each hand commit touches nothing
  beyond CHANGELOG + VERSION (71c3973032: the one overlay file).
- Section order in the CHANGELOG: beta.3 above beta.2 above beta.1 above 1.3.10 - the file's newest-first
  convention holds.
- Coverage note (not asked, for the record): the beta.1..beta.2 range's post-merge hand commits (7234767350
  repo tidy, 15beb43378 api doc, fc20a2984c rename layer, 60c76d1045 test deletion, ce46a154b3 test
  robustness) and the int-14b integration fixes are not claimed in the beta.2 section - a changelog need not
  list every commit, and none of their changes contradicts a claim made.

## Step 2 - saguaro/q1-int-1311b merge 211fe52d47 (CHANGELOG conflict resolution)

PENDING - the next commit completes this section and the final verdict.

## GPU tests owed to the manager

None from this review: no code changed and nothing was built or run on a card (the plan's no-GPU/no-build
rule). The beta.3 fix's own verification ("a fresh configure of the stock setup's options: it fails without
the fix and builds with it") is the manager's, on record in 71c3973032; the merged tree's CUDA/HIP build items
remain owed as REPORT-int-140b2.md lists them - not re-run here.

## Rules checked

- Read-only review: no code, no generated file, no test touched; REVIEW-RESULT.md the only file written
  (force-added past the shared info/exclude that names it, line 42, the house way); no fixes committed (the
  plan's rule).
- No GPU, no engine, no nvidia-smi, no build; CPU-only commands; cmake used for its documented help text only
  (`cmake --help-command configure_file`, `cmake --version`), nothing configured or generated.
- Worktree containment: relative paths only; no path outside the worktree read, listed or written.
- The plan names no test modules; none run. scratch/ holds the extracted CHANGELOG states used for the
  byte-identity diffs.
- Named-path commit, no git add -A; no git stash; no sub-agents; no attribution lines.