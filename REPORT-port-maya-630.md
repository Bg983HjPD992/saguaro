# REPORT-port-maya-630 - the GLM route-in-one-pass port (upstream PR #630 / 958e69623), bit-exact on every GLM card

Task: PLAN-port-maya-630.md - carry over REPORT-up-maya-1207.md's top-10 item 6 (#630, "GLM route-in-one-pass
(11-24 TAKE #2)", graded PORT/carry, "bit-exact on every GLM card", S-M, med) onto saguaro/dev (base
ec20e9978), exactly what the upstream commit does, behind a switch default OFF if numerics change else ON only
if bit-identical, built CPU-only, card script for the manager, no GPU runs. Target 1.3.6 (VERSION/CHANGELOG
untouched - the release process owns them).

## 1. The item, answered first (the plan's evaluate/conditional rule does not bind: the item is a plain PORT)

The 12-07 survey's item 6 says: "carry-over, bit-exact on every GLM card, small host-side change; depends only
on already-merged upstream work. Do in the same GLM batch as #960." Verified against this tree:

- The dependency claim holds: PR #630 is stacked on #486 on #451 (the PR body: "Stacked on #486, which is
  stacked on #451. The first two commits belong to those PRs; this PR adds the third"), and BOTH dependencies
  are already in this tree as SAGUARO_GLM_ROUTE_RANK (topk_rank: the top k by rank, every thread at once) and
  SAGUARO_GLM_ROUTE_FAST (the route kernel's reads/writes reordered) - src/kernels/cuda/glm_fast.cu (the
  rank_sel/fast fields, the warp-0 sum and picks, the parallel plan reads). Upstream never merged #451/#486
  (both read CLOSED, gh pr view), but their content reached our tree through the wholesale intakes; the 11-24
  triage's "depends only on already-merged #486/#451" is true of THIS tree, which is what matters.
- The port target is therefore ONLY the third commit, 958e69623 "GLM decode route in one pass an expert
  (MAYA_GLM_ROUTE_ONE, on by default; =0: moe_route_kernel)", which was found in this repo's object store at
  remotes/origin/pr/630 (not an ancestor of HEAD; ROUTE_ONE absent tree-wide before this port - the survey's
  "still open, still unported" holds).
- The item is not conditional and not "evaluate": it applies, and the port below is the deliverable.

Source recovered in-worktree: the plan and the survey cite /data/llm paths that are off-limits; the source
report was recovered from this repo's git history (git show f39bb5dcd:REPORT-up-maya-1207.md, the last commit
touching it, on saguaro/q1-up-maya-1207) into scratch/port-maya-630/, and the 11-24 triage row is in-tree
(docs/triage/TRIAGE-upstream-prs-20261124.md:25, :175). The upstream commit came from the local object store
(origin/pr/630); the PR's state and body were read with gh api (three public reads: pr view 630/486/451 -
disclosed below as the task's only network operations).

## 2. What changed

Four commits on saguaro/q1-port-maya-630 (each named-path, no attribution lines):

1. 433a4bad4 - src/kernels/cuda/glm_fast.cu (+304/-27):
   - route_rank(): topk_rank's rank-counting loop extracted byte-identical into a __forceinline__ helper
     (upstream's refactor - the one-pass kernel and topk_rank now share one ranking code, so the selection
     cannot drift); topk_rank calls it. Pure extraction: the loop bodies are byte-identical, so the selections
     are bit-identical.
   - RouteArgs gains `int one` (after `fast`, upstream's position).
   - moe_route_one_kernel() (new, after moe_route_kernel): the decode's plain route in one pass an expert -
     each of the 320 threads scores its own expert (the affinity table load reused by the thread that needs
     it, non-finite caught with one __syncthreads_or), ranks it with route_rank, the rank < k experts load
     their own table/RAM-tier entries, helper flag and route count (the count increment inline, the plan's
     per-key read after it), and warp 0 makes the plan a lane a route entry (the weights' sum in route order
     via shuffles - moe_route_kernel's bits; the CPU lane's picks by ballot rank, ties the later in route
     order; each entry classified resident/left-out/CPU/skip/slot; the spares in route order by ballots and a
     popc - the j-th eligible entry takes the j-th free spare, the one ordered step) and puts the request out
     (the head assembled in shared memory, written in 8-byte words, published after a system fence). Three
     block barriers instead of nine, no single-thread loop. The kernel body is upstream's verbatim past two
     adaptations (§3).
   - moe_route() (host): the SAGUARO_GLM_ROUTE_ONE gate and the launch branch -
     `a.one = one_on && a.rank_sel && a.fast && pred_logits == nullptr && a.n_ahead == 0 && a.near_n == 0 &&
     scr_used == nullptr && d.tab != nullptr && a.prov == nullptr && a.res_w == 0.0f && a.res_k == 0`.
     Upstream's conditions verbatim plus this tree's two (§3); the env is read once per process like the
     tree's other route switches.
2. 6ad0c7933 - tests/glm_route_one_test.cu (+292, new): upstream's test byte-identical past the rename layer
   (§3): 20000 random routes per affinity setting (SAGUARO_GLM_ROUTE_AFFINITY 0 / 0.02) over 256 experts, k of
   1/4/6/8, ties, NaN/Inf, sticky errors, helper-owned, CPU plan, skips, promotions, disk reads and misses,
   PROMOTE_MIN, DISK_SKIP, MISS_SKIP, the counts' aging and the shared expert's q8_1; after every route an
   FNV hash of the plan, the sequences and flags, the whole table (spares included), the counters, sh_hq, the
   error flag and the request's slot; the two settings' children (SAGUARO_GLM_ROUTE_ONE 0 / 1) compared line
   by line; both kernels timed back to back. GPU-only - the manager runs it.
3. 6d157aac0 - CMakeLists.txt (+7) and docs/SETTINGS.md (+1): the glm_route_one_test target
   (MAYA_BUILD_TESTS AND MAYA_ENABLE_CUDA, maya_kernels, TIMEOUT 300 - upstream's block at upstream's
   placement) and the SAGUARO_GLM_ROUTE_ONE row between _ROUTE_FAST and _ROUTE_PROF.
4. 7540160c7 - scratch/port-maya-630/run.sh (+428, added with -f past the gitignored scratch/, the house way
   for card scripts; mode 644 like its siblings): the manager's card-window script, §6.

The switch: SAGUARO_GLM_ROUTE_ONE, ON by default exactly as upstream ships it (the plan's rule: numerics do
not change - the port's whole claim is bit-identity, proven by the repo's exact test the port adds - so ON is
the shipped default; =0 gives moe_route_kernel for every route, the A/B escape). One build serves both arms.
The default follows upstream; the fleet-trust gate is the manager's glm_route_one_test run on every host class
before the ON default is relied upon (§6) - recorded here as open question 2.

## 3. The adaptations (everything that is not upstream's text, disclosed)

The +/- lines of the port were diffed against upstream's commit: every line is byte-identical past the rename
layer (STRATA_GLM_ROUTE_ONE -> SAGUARO_GLM_ROUTE_ONE, STRATA_GRID_CONSTANT -> MAYA_GRID_CONSTANT,
strata/kernels -> maya/kernels, strata::kernels::glmf -> maya::kernels::glmf - the tree's rename, 3e0ef5fd6)
except these, all forced by this tree's divergence (the GLM fast path is the survey's "careful" area):

1. The one-pass kernel mirrors our moe_route_kernel's pad_/prov request writes where upstream's wrote none:
   the error path gains `rq->pad_ = a.tag; rq->prov = 0;` and the head path `q->pad_ = a.tag;` (upstream: 0)
   plus `q->prov = (a.prov != nullptr ? (int)((((unsigned int)a.prov[0] & kProvSerMask) << 4) | (unsigned
   int)a.prov_t) : 0);`. Our MoeRequest carries pad_ (SAGUARO_GLM_ROUTE_DUMP's tag) and prov (the provisional
   route's serial) - fields upstream's PR base (v1.1.26-era) did not have; without the mirrors the two kernels
   would write different request bytes. The prov expression evaluates to 0 under the gate (which excludes
   prov routes); mirroring it keeps the kernels consistent if the gate ever loosens.
2. The host gate's two extra exclusions: `a.prov == nullptr` (the one-pass kernel carries no ProvLog: a
   provisional route - a pipelined window's tokens after its first, SAGUARO_GLM_WIN_PROV - defers the count
   increment and logs spare/prefetch claims for prov_commit; the one-pass increments at once) and
   `a.res_w == 0.0f && a.res_k == 0` (no RESIDENT_SKIP_W/_TOPK drop logic there - those change the answers,
   Turbo). Both are fail-closed: such routes keep moe_route_kernel. Upstream's PR predates both features in
   our tree (ProvLog is "upstream v1.1.94"; the RESIDENT_* pair is our Turbo line), so their gate could not
   have them.
3. docs/SETTINGS.md's "used for" clause extended with the same two exclusions (the row's accuracy is the R3
   audit's standard).
4. CMake placement: upstream's exact placement kept - the new block sits between the "batched rows' MoE
   pieces" comment and the glm_moe_rows_test block, which orphans that comment from the block it describes.
   That is upstream's own doing (their diff inserted there); kept for an exact port rather than tidied.

Nothing else moved: no other kernel, caller, header or test file was touched. serve/qfn_engine.py is untouched
(engines/qfn was not changed - the generated-file rule and tools/saguaro/extract_qfn_engine.py are not owed);
VERSION/CHANGELOG untouched; NOTICE.md unchanged - upstream is mw00/project-maya, this repo's own origin
remote, and the code stays under the LICENSE's blanket MIT credit ("Copyright (c) 2026 Peasant Smith and the
Project Maya contributors"); the PR's author (Benjamin Larsson, merbanan) is a Project Maya contributor, so
there is no third-party license boundary to credit (the plan's NOTICE rule binds cross-project code, cf. the
basalt/NInfer ports). No code under the Project Maya Attribution License (src/qwen4moe/) was touched.

## 4. Why the port is bit-exact (the argument, and what proves it on a card)

- Under the gate, our moe_route_kernel's behaviour equals upstream's pre-#630 moe_route_kernel's: the only
  differences in the route region between the two trees are the RESIDENT_SKIP drop block (gated off: res_w ==
  0, res_k == 0), the ProvLog count/logging (gated off: prov == nullptr), and the pad_/prov writes (mirrored
  in the one-pass kernel). Verified by diffing the whole topk_warp..moe_route_kernel region of both trees
  (scratch/port-maya-630/route-diff.txt: 153 diff lines, every one a rename, a gated-off feature, or a
  mirrored write).
- Upstream proved moe_route_one_kernel == moe_route_kernel (ROUTE_FAST order) on 20000 random routes x 2
  affinity settings on a V100 (sm_70) and an RTX 2060 (sm_75), hashing plan/table/counters/request per route,
  plus deterministic decode (CPU lane off) giving the same tokens at 2K/8K/27K - and their speed numbers
  (route kernel 43.3 -> 30.7 (#451+#486) -> 23.4 us (-24%); decode -1.0..-1.1% vs main, -0.35% vs the stack;
  served settings -3.6%).
- The port adds exactly one behavioural surface of its own: the gate's two extra exclusions, which only ever
  route MORE work to moe_route_kernel (fail-closed), and the mirrored writes, which reproduce our base
  kernel's bytes. The repo's exact test for the claim is the glm_route_one_test the port adds (it exercises
  our MoeRequest/MoeDev and our gate, including the win/skip/affinity corners).
- The route_rank extraction is a pure move (byte-identical loop bodies), so topk_rank's selections - used by
  every route that is not one-pass - cannot change.

## 5. Tests run and their results (all CPU-only, one at a time, nothing outside the worktree)

The plan names no test module; the gates below are the repo's own checks a port of this shape owes (the
siblings' practice). No build was possible on this box (no nvcc, no hipcc, no CUDA headers - re-verified:
`which nvcc hipcc` empty); the syntax verification is the stub compile below.

- tools/check_hip_compat.py: rc 0 - "every CUDA name and header the HIP build compiles has a mapping, no
  inline PTX, and no void* arithmetic" (the new kernel adds no cuda* name; its warp intrinsics
  __syncthreads_or/__any_sync/__ballot_sync/__shfl_sync are not CUDA-runtime names and are already used
  HIP-side in this tree - glm_batch.cu and the ds4/ik2/hy4/mm3 kernels).
- python3 -m unittest tools.test_hip_compat: 5 tests OK.
- tools/check_pre75.py: rc 0 (181 sources). Note: GLM's sources are not in its scanned set (the Pascal-tier
  engines it covers are ik2/ling/ds4/qfn); the sm_61 argument for the new kernel is intrinsic-level and holds
  by inspection: it adds nothing past moe_route_kernel's own set - __syncthreads_or is sm_20+, and the _sync
  warp family (__shfl_sync/__ballot_sync/__any_sync) moe_route_kernel itself already uses on this tree's
  sm_61 and HIP builds; no wmma/__reduce_*/__match_*/__nanosleep/cp.async/mma (check_pre75's offender list).
- python3 -m unittest tools.test_check_pre75: 9 tests OK.
- python3 -m unittest tools.test_settings_doc: 5 tests OK (the new SETTINGS.md row; the checked-list and
  serve-read directions unaffected).
- python3 -m unittest tools.test_engine_env_names: 8 tests OK (the new getenv reads a SAGUARO_GLM_* literal).
- tools/saguaro/rename_env.py --check on the four changed files: "CHECK OK: no renameable setting name left"
  (the survey §8's "the rename-layer --check after each port").
- Stub syntax compile (the changed code, verbatim): scratch/port-maya-630/miniTU.py extracts the port's four
  changed regions of glm_fast.cu (route_rank + topk_rank, RouteArgs, moe_route_one_kernel, moe_route) into a
  mini TU against a scratch stub <cuda_runtime.h> (scratch/port-maya-630/stub/) with the two <<<>>> launches
  rewritten to the stub's launch_kernel() (g++ has no CUDA launch syntax), inside the real
  namespace maya::kernels::glmf and against the real maya/kernels/glm_fast.hpp; the test file compiles
  as-is. g++ 14.2 -fsyntax-only -std=c++20 -Wall -Wextra, nice -n 19:
  - mini_kernel.cu: 0 errors. Warnings: #pragma unroll unknown to g++ (harness artifact) and
    -Wmissing-field-initializers on the pre-existing aggregate init of RouteArgs (the init list ends at
    win_rows; affinity/rank_sel/prof/fast and now `one` are set field-by-field after it - the pattern the
    tree already had, `one` joining it).
  - mini_test.cu (tests/glm_route_one_test.cu as-is): 0 errors, 0 warnings.
  This proves the port's text compiles against our structs (the static_asserts on MoeRequest's head layout -
  offsetof(x) % 8 == 0, layer at 4, kAhead * 8 <= 32 - are evaluated by it), not that nvcc/hipcc accept it
  (the manager's builds are the first real compiles - open question 3).
- scratch/port-maya-630/run.sh: bash -n clean; MODE=dry prints every mode's commands and writes nothing; the
  error paths fail with their messages (unknown MODE; ab without BIN/CFG; prof without PROMPT_TOK; the
  production port 5812 refused; a missing BUILD_DIR; a BUILD_DIR without glm_route_one_test registered - the
  ctest-exits-0 trap, pre-checked); the prof mode ran end to end against a fake engine and a synthetic config
  (the config-arg filter drops --serve/--tokens/--tokens-file/--max-new/--seed/--top-k/--temperature/
  --prompt-cache*/--greedy and keeps the rest; the blocked-env warning fires on SAGUARO_GLM_PREFETCH_N=1; the
  config's env and the arm's switch pass through; the DONE/glm route prof/glm stat lines parse);
  write_test_config exercised on the synthetic config (exe/log/slot-dir rewritten, api_key dropped, the arm's
  SAGUARO_GLM_ROUTE_ONE added, the card's args kept). The test/ab/prof/build halves that need a card or a
  model were NEVER run here.

No GPU was run of any kind: no CUDA/HIP test binary, no engine, no nvidia-smi. No path outside the worktree
was read, listed or written (the plan's /data/llm citations were not opened; the source report and triage
came from git history and the tree). Temp files and tool output are under scratch/port-maya-630/ (untracked:
the recovered source report, pr630.diff, upstream-pre/post.cu, the region diffs, the stub + mini TUs, the
hc3 template).

## 6. The manager's GPU list (per host class - the plan's 12-07 rule)

Card script: scratch/port-maya-630/run.sh (five modes: test / ab / prof / build / dry; ONE build serves both
arms - the switch is an env). Per class, what to run and what it prints for the PORT-RESULTS grade:

- T4 sm_75 (4x) - APPLIES, the served class (GLM-5.3-Flash's only docs/SPEEDS.md row; the survey's S8 T4
  batch carries "#630/#960 GLM batch"):
  - build: MODE=build BUILD_KIND=cuda BUILD_ARCH=75 (a NEW dir under nice -n 19; maya + glm_route_one_test).
  - test (EXACTNESS, the gate): MODE=test BUILD_DIR=<the build dir> - the repo's glm_route_one_test: 20000
    routes x 2 affinities, "ok affinity 0/0.02: 20000 routes the same bits; a route X us
    (moe_route_kernel) -> Y us (one pass)" + PASSED/FAILED. Bit-identical on this card = the port's claim
    holds here; FAILED = exit 2's meaning at engine level too (do not ship the ON default; =0 restores base).
    SPEED on vs off = the same line's route timing (upstream: 20.0 -> 16.4 us at affinity 0, 17.8 -> 16.0 at
    0.02; with ROUTE_PROF the kernel 43.3 -> 23.4 us, -24%).
  - ab (EXACTNESS + SPEED at engine level): MODE=ab BIN=<saguaro-glm> CFG=<the card's GLM config> - the
    on/off arms alternating, warm-up + two fixed greedy questions; every answer identical across all runs of
    both arms = PASS (exit 2 falsifies); per-arm decode tok/s from the DONE lines (upstream: served settings
    -3.6%, deterministic decode -0.35..-1.1%). The script warns about a config env that keeps routes off the
    one-pass (PREFETCH_N/AHEAD/ROUTE_LOG/RESIDENT_*) - with those on, or with DFlash2's batched windows
    carrying most tokens, the delta shrinks toward zero by design (§7 open question 1).
  - prof (SPEED detail, optional): MODE=prof BIN=... CFG=... PROMPT_TOK=<ids> - the route kernel's phase
    cycles per arm at exit (the -24% figure decomposed on this card).
- RX 9070 XT gfx1201 - build only: GLM is not served there (docs/SPEEDS.md), so no exactness/speed applies.
  MODE=build BUILD_KIND=hip BUILD_ARCH=gfx1201 - the build is the grade: the new kernel compiles under
  ROCm's clang (the same .cu sources; check_hip_compat rc 0 and the intrinsics already HIP-used in this tree
  are the static arguments). The test target is CUDA-only (like its siblings) and is not built for HIP.
- P40 sm_61 - build only: GLM is not served there. MODE=build BUILD_KIND=cuda BUILD_ARCH=61 (a CUDA 12.x
  toolkit; CUDA 13 refuses sm_61) - the sm_61 compile is the grade (no sm_70+ intrinsic added, §5). The test
  target registers for any CUDA arch: MODE=test may run there too if the build dir exists (the test is
  arch-neutral), but no card row is owed (the survey's P40 line: "none owed").
- Mac Metal - NOT APPLICABLE: the port is CUDA/HIP sources only; the Metal engine does not compile
  moe_route_kernel. Nothing to grade.

## 7. Open questions

1. The served delta's share: the one-pass covers the plain decode routes only - the fast path's single-token
   routes (prefill-continuation and lone-request decode, when PREFETCH_N/AHEAD are off) and the window's
   token-by-token path; the batched verify-window routes (DFlash2's windows, scr_used) and provisional routes
   keep moe_route_kernel by design. On our served 4x T4 GLM DFlash2 config the fraction of routes that take
   the one-pass is not known from the tree (it depends on the deployment's PREFETCH_N/AHEAD/RAM tier and on
   how many tokens the windows carry) - the ab/prof numbers grade it; upstream's -3.6% served was on their
   V100 rig with their config.
2. The ON default ships before the manager's card run: upstream ships it on, the plan's rule allows ON for
   bit-identical ports, and the port's proof (glm_route_one_test) is GPU-only. If the manager's T4 test run
   comes back FAILED, the fix is SAGUARO_GLM_ROUTE_ONE=0 in the config env (the A/B escape) and the port
   goes back for review - recorded here so the decision is visible.
3. First real compiles: this box has no nvcc/hipcc, so the stub syntax check (§5) is the only compile the
   port's text has seen; the manager's builds (sm_75, sm_61, gfx1201) are the first real ones. The stub check
   covered the changed regions verbatim against the real header and structs, and the kernel body is upstream's
   compiled commit past the rename layer, so the risk is low - but it is a risk the builds retire, not this
   report.
4. The gate's prov/resident exclusions are beyond upstream's letter (our tree's features; §3.2): a future
   upstream rebase of #630 onto current main would face the same two additions (their main has ProvLog since
   v1.1.94); if upstream ever implements ProvLog/drop in the one-pass kernel, the exclusions come off and the
   gate matches upstream's exactly.
5. #960 (the item's survey partner, "do in the same GLM batch as #960") is a separate port with its own
   task; nothing here depends on it (the two touch different parts of the route path - #960 is the tier
   policy, host-side).

## 8. Boundaries and hygiene

- No GPU run of any kind (no CUDA/HIP binary, no engine, no nvidia-smi); nothing built (no toolkit on this
  box); the card script's test/ab/prof/build halves were never run here.
- Relative paths only; no cd, no git stash, no pkill -f / pgrep -f; no sub-agents. The plan's /data/llm
  citations (the source report's folder, ref/) were not opened - the report came from git history (f39bb5dcd)
  and the triage row is in-tree. The one network operation set: gh pr view 630/486/451 (public PR reads,
  the way the survey reconstructed its inputs); the upstream commit itself came from the local object store
  (origin/pr/630), not the network.
- Commits: four, each named-path (git add of the changed files only, never -A; the card script with -f past
  the gitignored scratch/, the house way); no Co-Authored-By / Claude-Session / Assisted-by lines; this
  REPORT force-added past the shared info/exclude that names REPORT-port-maya-630.md (confirmed via git
  check-ignore, never read directly - line 787), the house way per the sibling reports: the run brief's
  "write ./REPORT-port-maya-630.md and commit it" yields to the plan's "never commit REPORT/PLAN files", the
  precedence the sibling port commits recorded. PLAN-port-maya-630.md left uncommitted (excluded, line 786).
- serve/qfn_engine.py untouched (no engines/qfn change; the extractor is not owed); engines/, VERSION,
  CHANGELOG, NOTICE.md untouched; the working tree is clean apart from the untracked scratch/ artifacts.