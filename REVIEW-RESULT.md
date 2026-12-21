VERDICT: MERGE-WITH-NITS

# REVIEW-RESULT.md - p7-ds4-port-1 (DS4 unit 1 onto the 1.4 runtime) - local agent review

Read-only review of `git diff 44f97cb4954dfb861b45b3327f7fd1c4ab5464ca..HEAD` (8 commits: `8de15477e` the ARCH 3
interface, `9c64bf5ee` the Ledger boundary, `5730ed988` the engine's memory through the route, `45a8810b9` the
family behind models/ds4 + the two CPU tests, `73226e1a4` the allowlist entry, `043bcded7` + `bdd5c7527` the two
disclosed pre-existing fixes, `3dc81957e` the report; 16 files +1940/-13) against PLAN-p7-ds4-port-1.md and
REPORT-p7-ds4-port-1.md, with the plan's own reading list carried out (ref/REPORT-p7-prep-ds4.md, DESIGN-p7-ds4.md
sections 1-2, ref/ARCH-saguaro.md 3/5/18). Every load-bearing claim re-verified at the source and every plan-named
check re-run first-hand, CPU-only, nothing taken on the report's word. No GPU test binary, no engine, no
nvidia-smi run (the cards serve other work); the GPU list is below.

## What the diff does (verified)

- `include/saguaro/model/model.hpp` (new, 274 lines): the ARCH 3 Model interface. Checked against
  ref/ARCH-saguaro.md:266-320 - Caps / StatePart / ModelSpec / Model (bind/prefill/decode/drafter/tower) /
  SeqView / Step / StepOut / register_family all present; the substitutions are named at each seat and match what
  the tree has: `mem::PlanResult` for ARCH's `mem::Plan` (runtime/mem/include/saguaro/mem/planner.hpp:171),
  `exec::Plan` as-is (runtime/exec/include/saguaro/exec/plan.hpp:52), `sample::LogitsWindow` reused as the one
  window (runtime/sample/include/saguaro/sample/types.hpp:79), `spec::ModelDrafter` / `vision::Tower`
  forward-named (units 2-3's seats). Pure header, host-only. `models/qfn` verified absent from this tree (no
  directory; `git log --all -- models/qfn` empty) - the plan's "as models/qfn has it" reference is unfulfillable
  here; the from-ARCH-3 construction with every substitution named is the conforming reading (O3).
- `src/ds4/ds4_mem_route.hpp` (new, 196 lines): the process Ledger over a refusing `ObserverBackend`, the
  thread-local ambient `Scope` (innermost wins), `track_alloc`/`untrack` (the un-record before the raw free - QFN's
  F2 shape; untracked pointers pass through), `tracked_count`. Pure host C++. Checked against the Ledger's own
  contract: runtime/mem/include/saguaro/mem/ledger.hpp:6-8 ("the notes run on whatever engine thread allocates" -
  the route's thread model matches), ledger.hpp:213/229 (`note_alloc`/`note_free` signatures match the route's
  calls), types.hpp (`Owner::experts`/`kv`, `Where`, `Tag`, `kNoNode`/`kNoDevice`/`kNoConv`). The Ledger and the
  backend are leaked-by-design statics (a routed free can run at process exit) - matches QFN's route pattern.
- `src/ds4/ds4_model.cu` (+57/-13): `dalloc` records device bytes (3269), `hmap` records pinned bytes (3409),
  `halloc` records (3604), `hfree` un-records (3378), `~Impl`'s `d.allocs` loop un-records (3206), the rollback
  loop un-records (6518), `place_experts` opens `Owner::experts` (8885), `el_fill` opens `Owner::kv` (12137). The
  `hmap`/`halloc` restructures are semantically identical to the base (clause-by-clause: same ns_alloc-then-
  cudaHostAlloc order, same err words, same memset span `n * sizeof(T) + 64`; the ns_alloc path's record carries
  the page-rounded bytes ns_alloc actually mapped, matching `ns_maps`' entry). `dalloc`'s failure paths return
  before any record (3249/3263); the zero-init failure's `cudaFree` (3260) precedes the record. Every other
  `cudaFree`/`cudaFreeHost` site in the file (1661, 3554, 6576, 9696-9700, 10721, 10899-90, 12565/74, 13296,
  16035-16685, 16928, 17142, 17332, 21798/21806, 23888/23929) frees a direct-site (never-tracked) buffer - the
  pass-through is correct (spot-verified: `back` at 16036 is a direct `cudaMallocHost`, `st_p` at 23888 a direct
  `cudaHostAlloc`, `progress` at 21798/21806 a direct `hipHostMalloc`). The one exception is finding N1.
- `models/ds4/`: the family. `ds4_spec.hpp` - the KV arithmetic re-derived from the engine's
  `kv_row_bytes` (ds4_kernels.cuh:33) and verified equal for both formats (`kKvFp4`: d/2 + d/16, `kKvFp4p`:
  d/2 + d/32, padded to 16) over the test's d set; the ratio<=0 no-compressed-source rule verified against
  Geo::from's ERNIE MLA arm (ds4_model.cu:634-637 sets `ratios[il] = 0`); the ds4.txt parser verified
  clause-equal to `Pack::load`'s (ds4_model.cu:435-449 - first space splits, no-space lines skipped, same err
  words); `answer_reserve` read from the generated table (include/saguaro/config/tuning_table_generated.hpp:59,
  ds4 = 32768, matching tuning/ds4.toml:27 per D-001), never retyped. `ds4_runtime.{hpp,cpp}` - the Model over
  today's engine: `bind()` maps ModelConfig onto Options and calls `load()`; `prefill()`/`decode()` call
  `feed()`/`step_multi()` unchanged; the engine API signatures verified against ds4_model.hpp:174/181/317/318/358
  and the Options fields against ds4_model.hpp:27-80. `register.cpp` - `register_family("ds4", ...)` at binary
  start; nothing in the engine path calls the registry (grep-verified: no `find_family`/`register_family` caller
  outside models/ds4 and the spec test's fake). CMakeLists + the two CPU tests (real assertions - see below).
- `CMakeLists.txt`: maya-ds4's include seats + `target_sources(models/ds4/ds4_runtime.cpp register.cpp)` inside
  the `MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP` guard; `add_subdirectory(models/ds4)` after glimmer. `.gitignore`: the
  `!/models/ds4/` negation (the nemochonk pattern).
- `tools/lint/raw_alloc_allow.txt`: the `src/ds4/` entry naming its phase (units 2-3 route the direct sites; the
  entry leaves at the row's end). The lint's scan covers engines/ only today, so the entry is declarative -
  disclosed, the manager's call (report's open question 3).
- `tools/hip_syntax_check.py` (+3): the `src/ds4/` include-set case, placed after the `ds4_iq`/`ds4_lt`
  three-target case (order verified - the specific case still wins), mirroring maya-ds4's seats; the branch's
  extra -I paths are harmless for the helper-GPU file (ds4_ernie_rx.cu, not in maya-ds4) which previously fell to
  the bare fallback.
- `tests/ds4_index_score_tc.cu` (1 line): the Case struct's `edge` member restored verbatim from upstream
  (7f1b17da2's `struct Case { int n, T; bool cand, edge = false; }` verified at that commit). The file's 8 cases
  are the base's own (e964f1ab9) and keep `edge=false` by aggregate default; the diff changes no assertion. The
  sibling branch saguaro/q1-hip-full-build-check (`c29eadb7a`, not an ancestor of this HEAD) made the same fix
  independently - the manager reconciles at merge (O4).

## Feature OFF / behaviour / locks / threads / stdout

- **Feature OFF**: the new path is registered but nothing calls it (grep-verified); `ds4_main.cpp` untouched; the
  route wiring is observe-only (record/un-record; no admission, no control-flow change); the `hmap`/`halloc`
  restructures are semantically identical; the one new failure mode (N1) sits on an opt-in env path. The old path
  is the default, as the plan requires.
- **Locks**: no nested acquire of a non-reentrant lock. `track_alloc` holds `tracked_mu` then calls
  `ledger().note_alloc` (the Ledger's own `mu_`) - the only `tracked_mu` -> ledger-mu ordering in the tree;
  `untrack` releases `tracked_mu` before `note_free`; `hfree` completes `untrack` before `ns_mu`; the Ledger never
  calls back into the route (no inversion). The route's map mutex + the Ledger's internal locking match
  ledger.hpp's design (the notes are made for engine threads).
- **Threads**: `Scope`'s stack is `thread_local` (a conversation's own thread tags its own bytes; a routed alloc
  on an unscoped thread tags `Owner::other` - disclosed, observe-only). The registrar runs at static init. No new
  threads.
- **stdout**: the diff adds no stdout writes to the engine path (the route prints nothing; the registrar prints
  nothing); the line-interleaving surface is unchanged.

## Generated files / outside paths / secrets

- `serve/qfn_engine.py` untouched (`git diff --name-only` carries no `serve/` or `engines/` path); no generated
  file in the diff; the five `gen_* --check` rc 0 (re-run below).
- No path outside the repo in the new code (grep for absolute paths in the new files: none; the parser's error
  message names `tools/ds4/pack.py` relatively). No secrets.

## Findings (by severity)

**N1 (low - correctness, in the new code; not verdict-changing):** `src/ds4/ds4_model.cu:3574` - `p2p_place()`
frees the moved AR buffer with a raw `cudaFreeHost(old)` and no `mem_route::untrack(old)`. `old` is a tracked
pointer: `gmap()` (ds4_model.cu:3451-3484) allocates every AR row through `hmap()`, which records at 3409. Effect,
on the `SAGUARO_DS4_AR_P2P=1` opt-in CUDA path only (HIP forces `reach = false` at 3461, so `p2p_todo` stays
empty there): the moved host-pinned bytes stay counted on the Ledger forever (a permanent `host_pinned`
over-count under the ambient owner) and a stale entry sits in the route's `tracked()` map until address reuse,
where the route's own overwrite note applies and `note_alloc` double-counts the new alloc over the old. Impact is
observe-only - unit 1 reads no admission decision off the Ledger, the feature is OFF by default, and units 2-3
rework every direct site and retire the entry - so this is a nit, not a blocker; but it is a real break of the
port's own F2 discipline ("un-record BEFORE the raw free", ds4_mem_route.hpp:10-12) at the one free site the
unit-1 wiring did not cover. One line closes it now (`mem_route::untrack(old);` before 3574); unit 2's exit (the
entry leaves at the row's end) must carry it either way. The report's claim ("hfree and the two central teardown
loops un-record") is accurate about what it wired - this site is a third free of a tracked pointer, neither hfree
nor one of the two loops.

**O1 (observation - not a finding against the port):** my serial CPU ctest run failed `ple_reader_selftest`
(ctest #410; engines/qfn/src/ngram/ple_reader_test.cpp:522/589/621/633 - the injected-delay and keep-alive timing
checks), and two standalone re-runs failed different assertion sets of the same test: the known load flake the
baseline recorded twice (REPORT-int-14o.md:115-117 "flaked once under -j 4 ... passes alone", :198-200 "port
review O2, now twice recorded"). The diff touches no `engines/` file (verified); not a port regression. The other
two failures are the known environmental pair int-14o recorded: `mm3_lane_test` (SIGILL - the unconditional
-mavx2 on this AVX1-only box) and `ggml_tq_overlay` (the CMake 3.31.6 script-mode CONFIGURE_DEPENDS error).
`tq_cpu_parity_avx2` Skipped (AVX2-gated, expected here). The coder's run passed `ple_reader_selftest` (372/374);
mine 371/374 - both consistent with a flaky test on a loaded box.

**O2:** the allowlist entry and the report say "48 direct cudaMalloc/cudaHostAlloc sites"; ds4_model.cu carries
47 call lines (50 occurrences) - an approximation, fine for a phase record.

**O3:** `models/qfn` absent from the tree (verified: no directory, no git history) - the plan's "as models/qfn
has it" is unfulfillable; the from-ARCH-3 construction with every substitution named at its seat is the
conforming reading, disclosed.

**O4:** the parallel branch saguaro/q1-hip-full-build-check (`c29eadb7a`) made the same
`tests/ds4_index_score_tc.cu` Case fix; neither branch restores upstream's two pushed edge cases - a coverage call
for the manager (the coder flagged it; the test needs a card either way).

**O5:** `models/glimmer` is tracked but pattern-ignored (pre-existing; .gitignore's `/models/*` has no glimmer
negation - force-added at 637fb7113). The coder re-included `models/ds4` the nemochonk way; the glimmer cleanup
is not this port's.

## Checks re-run first-hand (all CPU-only; no GPU test binary, no engine, no nvidia-smi)

- **CUDA sm_75 build**: the plan's configure line (nvcc 13.1, `-DCMAKE_CUDA_ARCHITECTURES=75`,
  `MAYA_ENABLE_CUDA=ON`, `MAYA_BUILD_TESTS=ON`, `SAGUARO_QFN=ON`) in scratch/build-p7ds4; ninja rc 0
  (scratch/review/build.log).
- **The port's two tests**: `ds4_spec_test` (ctest #235) Passed; `ds4_mem_route_test` Passed (serial, TMPDIR
  under scratch/, `CUDA_VISIBLE_DEVICES=`). Both exercise the change for real (the declaration's arithmetic +
  fixture ds4.txt + the registry; the route's record/un-record pairing against the actual Ledger).
- **Full CPU ctest** - my own ldd classification (scratch/classify_cpu_tests.py re-run: 523 registered = 374 CPU
  + 149 GPU, the list identical to the coder's) run serially, the cards hidden: 371/374 passed; the 3 failures
  the known environmental/flaky set (O1), none involving a file the diff touches; both new tests green inside the
  run (scratch/review/ctest-cpu.log). No test weakened or skipped.
- **HIP syntax check** - the plan's exact command: rc 0, "src/ 101 of 101, engines/qfn 82 of 82 HIP compiles
  clean for gfx1201", 0 FAIL (scratch/review/hip.log).
- **check_non_linux** `--ggml-dir`: rc 0, "33 of 33 source(s) checked" + the backend definitions 642 declared /
  564 called / all defined in every backend (scratch/review/non_linux.log).
- **check_env_ban**: rc 0, "3126 reads, all in the allowlist (2275 pairs)" - unit 1 adds no env reads
  (scratch/review/env_ban.log).
- **The five gen_\* --check**: all rc 0 (scratch/review/gen_*.log).
- **tools/lint/raw_alloc.py** rc 0; **tools/test_raw_alloc_lint.py** 8/8 OK (scratch/review/raw_alloc*.log).

## GPU / card work left to the manager (none run here, per the run rule)

- The 149 GPU-linked ctest entries (scratch/gpu-tests.txt - my classification reproduces the coder's list
  identically).
- `ds4_index_score_tc` on a card (compiles for the first time with this port's fix; `DS4_INDEX_TC=1`;
  `DS4_INDEX_TC_SM75=2` for every case on compute capability 7.5).
- The clean stamped build re-measure of both DS4 PERF-3 rows before the first A/B (PERF-8; the prep's Q6 - owed
  before unit 2's G3).
- The row's gates per unit: GS (stamp/clean); G2 (KL - DS4 E1 placement-variant, <= 1.5x the base-vs-base floor,
  SPEC:151); G3 (the DS4 1214 + xs2 row - decode 1/2/4 per chat, 8K/32K reads, TTFT under load; clock-locked,
  interleaved, 2 loads per arm); GM (VER-4: 200K + max_context + restores + two long + the impossible config +
  the per-release 1M saved file - CTX-4 pending P7); decode during a 32K read (the row's own gate, ARCH
  18:1145-1149); G4 where behaviour moves.
- The engine itself has never been run in this port (the family is registered but never called; the old path is
  the default; today's kernels byte for byte).

## Plan conformance

| # | Plan item (PLAN-p7-ds4-port-1.md) | Status |
|---|---|---|
| 1 | The DS4 Model behind models/ds4 (the ARCH 3 Model interface, "as models/qfn has it") | done (`8de15477e` the interface at include/saguaro/model/model.hpp; `45a8810b9` the family). models/qfn verified absent from the tree - built from ARCH 3's text, every substitution named at its seat (O3) |
| 2 | bind + state parts declared + register | done (`45a8810b9`: ds4_runtime.cpp's bind() over today's engine's load(); ds4_spec.hpp's state parts kv / index_keys / rings / the drafter's with it per DRAFT-3; register.cpp's register_family("ds4", ...)) |
| 3 | The engine's own memory through the runtime's Ledger (no raw cudaMalloc outside the allowlist entry it keeps for now) | done (`5730ed988`: dalloc/halloc/hmap record, hfree + the two central teardown loops un-record before the raw free, the owner scopes; `73226e1a4`: the src/ds4/ allowlist entry; the direct sites stay raw until units 2-3 per the plan and the entry). One un-record not covered at the AR P2P move site - finding N1, low, opt-in path, unit 2's rework closes it |
| 4 | Today's DS4 decode/prefill kernels called unchanged | done (`45a8810b9`: prefill()/decode() call feed()/step_multi(); the diff changes no kernel source) |
| 5 | Behind the existing engine path: the old path stays the default until units 2-3 and the card gates | done (registered but never called - grep-verified; ds4_main.cpp untouched; the card gates listed for the manager above) |
| 6 | The unit split for units 2-3 written in the REPORT | done (`3dc81957e`: the report's "The unit split for units 2-3" section - unit 2 = the design's U1 remainder + U2, unit 3 = U3 + U4 + E1 with E2 to P9 per the prep's Q2, the manager's call) |
| 7 | Checks: CUDA sm_75 + CPU ctest, HIP syntax check, check_non_linux, env_ban + gen_* | done by the coder (step 7) and re-run first-hand by this review - all rc 0; the CPU ctest's 3 failures the known environmental/flaky set, none the port's (O1) |
| 8 | Commits per piece on the local branch (the manager pushes) | done (8 commits, each a named-path git add, never git add -A; no attribution trailers; the branch is local - the push is the manager's per the brief) |

Rules checked: MEM-1, MEM-2, MEM-3, DRAFT-3, CTX-3a, VER-6 (plans/arch-next/SPEC-saguaro.md absent from this
worktree - no plans/ dir; the rule ids verified against the tree's own seats:
runtime/mem/include/saguaro/mem/ledger.hpp:2 names MEM-1/2/3/11 and :6-8 the notes-on-engine-threads contract the
route follows, types.hpp's Owner rows, include/saguaro/model/model.hpp:79/157 names DRAFT-3,
tools/review_lint.py names VER-6/6a/6b).

## Run rules (this review)

REVIEW-RESULT.md the only file written and committed (named-path `git add -f` past the shared exclude, the house
pattern); no code, plan, test, fixture, generated file or ref/ file edited; no GPU test binary, no engine, no
nvidia-smi; the plan's two named toolchain arguments passed to the tools the plan names, and the test binaries'
own temp files kept under scratch/ via TMPDIR. One containment slip, disclosed: an early list-comparison command
carried an errant `> /tmp/a` redirect (masked by `|| true`, so its effect is unconfirmed) - it may have created a
stray file at /tmp/a holding nothing but this repo's own ctest test names; nothing was read from outside the
worktree and no worktree data left it. Relative paths otherwise; no cd / cd .., no git stash, no pkill -f /
pgrep -f; scratch/review/ for this review's logs; no sub-agents; no questions asked; no Co-Authored-By /
Claude-Session / Assisted-by lines; no git add -A; no push. tools/review_lint.py OK.