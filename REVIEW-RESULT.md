# REVIEW-RESULT.md - int-p40-pr1923 (PR #19-#23 P40 card batch test branch)

**VERDICT: MERGE-WITH-NITS**

Independent review of `git diff 2b171077577723fbc28b433e56eef9bb8546aaaa..HEAD` (HEAD f0e6f7f4d9) against
PLAN-int-p40-pr1923.md and REPORT-int-p40-pr1923.md. Every claim re-verified first-hand against the tree and
git history; the report's seven checks re-run at HEAD (all CPU-only, logs under scratch/review/). No GPU of any
kind was run by this review (no CUDA/HIP test binary, no engine, no nvidia-smi); the manager's card lists are
REPORT §5 and stand. No code edited; REVIEW-RESULT.md is the only file written and committed (named path).

## 1. The merges (re-verified)

- The chain starts at the plan's base: `git rev-parse 0e37a28d1b^1` = 2b17107757 (int-1311b, v1.3.11-rc1).
- All five branch tips are ancestors of HEAD and each merge's second parent is the reported tip:
  pr19 a02b1cc188 via 0e37a28d1b, pr20 40aeb3d756 via 85360afa56, pr21 453da181ef via 4b5fd37650,
  pr22 6d585525ea via 787f9488f8, pr23 36422e2b20 via 25f874006c (merge-base --is-ancestor for each).
- No conflict markers in any tracked file at HEAD (git grep, rc 1).
- The pr22 merge's one conflict (serve/env_switches.py) is resolved as reported: `tools/gen_env_switch_table.py
  --check` exits 0 at HEAD, so the merged table is exactly what the scan of the merged tree gives - every PR's
  entry kept by construction.
- The pr22/pr23 branches' REPORT/REVIEW-RESULT files are resolved as removed in those merges (the pr22 branch
  tip carried REPORT-pr22-review.md + REVIEW-RESULT.md, the pr23 tip REPORT-pr23-review.md; neither is in the
  merges' trees), the same house-state resolution the pr19-pr21 merges took (their --first-parent name-status
  shows the D lines). HEAD's tree carries only this run's REPORT-int-p40-pr1923.md.
- MERGE-STATUS.md and .merge-rc are untracked script artifacts, stale as REPORT §6.2 says (pr22 recorded
  CONFLICT, pr22/pr23 "not merged"); untouched, disclosed.

## 2. Plan conformance (binding per the brief; the plan is prose - each requirement listed)

1. Base int-1311b (v1.3.11-rc1) - **done** (0e37a28d1b's first parent is 2b17107757; commit 0e37a28d1b..f0e6f7f4d9).
2. Merge the five reviewed PR ports (pr19 SAGUARO_HC_P40/QKV_PACKED, pr20 ATTN/SCORES/TOPK_P40, pr21
   ROUTER_P40/SHGATE, pr22 QSA_BESIDE, pr23 GDN_P40) - **done** (the five merge commits above; all ten switch
   names present in the tree, each with the gate the plan's ports carry).
3. Conflicts in the shared lists (serve/env_switches.py - regenerate with tools/gen_env_switch_table.py,
   docs/SETTINGS.md, tools/test_repeatable_switches.py, CHANGELOG): keep every PR's entry - **done**. The one
   conflict (pr22, env_switches.py) was resolved by regeneration per the plan (--check rc 0 at HEAD); the other
   three shared files auto-merged carrying both sides: all ten names in serve/env_switches.py (+10, generated),
   all ten rows in docs/SETTINGS.md (+10), all ten pins in tools/test_repeatable_switches.py (+10, additive).
   CHANGELOG: verified per branch that none of the five tips touches CHANGELOG.md against its own merge base
   (five empty diffs) and base..HEAD touches it not at all - no entry was owed and none was lost, as REPORT §1
   says.
4. "Checks as usual" - **done**: the report's usual CPU set, all re-run at HEAD by this review, one at a time,
   all rc 0 - tools.test_repeatable_switches (5 OK), tools.test_settings_doc (5 OK),
   tools.test_engine_env_names (8 OK), serve.test_legacy_env_warn (13 OK), tools/check_hip_compat.py (rc 0; the
   SyntaxWarning is the checker's own _eval_if on an __has_include expression, pre-existing, file untouched),
   tools/check_pre75.py (rc 0, 192 Pascal-tier sources), tools/gen_env_switch_table.py --check (rc 0). Logs
   scratch/review/. No build was run (no nvcc in this worktree, as reported); the builds are the manager's.
5. A test branch for the manager's card run, not a release - **observed** (no VERSION/CHANGELOG/release change).
6. REPORT-int-p40-pr1923.md with the merged SHA and, per switch, its default on sm_61 and on sm_75 from the
   code - **done** (REPORT §1's SHAs all verified as ancestors/tips above; §3's table spot-checked line by line
   against the tree - the cited gates match: fused_gr.cu hc_p40_pack `major != 6` -> nullptr and the =0 off,
   native_dense.cpp:535-558/625-646, generate.cpp:8807/9404 the two cache valves, attn_p40.cuh:181-190 (G==8 +
   maj==6), scores_p40.cuh:88-97, topk_p40.cuh:288-296, native_router.cu:378-420 (router_plan_p40's pre-checks,
   =8 warps, DRY), verify.cpp:1309-1314 (rp40_ alloc) and :2415-2433 (the fused-path gate, NE==256/K==8/
   N==2048/n<=8), verify.cpp:2166-2170 + native_mmvq.cu:2413-2418 + q8_sm60.cuh:86-100 (QSA_BESIDE),
   gdn_p40.cuh:103-111 + verify_kernels.cu:1278-1286 (!xq && n_tok <= GP_MAXT=8 && maj==6)). The file is
   committed, not "untracked" as the plan's note says - the run instruction requires committing it, the
   deviation is disclosed (REPORT §6.1) and follows the int-1311b/int-p5a precedent; the item's content
   requirement is met, so it is not missing or deferred (not FIX-FIRST per the brief).

No required item is missing or deferred. No test changed from answered to refused: the diff's only test change
is tools/test_repeatable_switches.py's ten additive pins; no assertion weakened anywhere.

## 3. Correctness / feature-OFF (the brief's checks)

- Feature OFF is byte-identical, gate by gate (all read from the tree): SAGUARO_HC_P40=0 -> hc_p40_pack returns
  nullptr (fused_gr.cu:2355), the registry stays empty, launch_hc_p40 returns false at reg.empty() and the
  original Q8 read runs; SAGUARO_QKV_PACKED=0 -> the pack block is skipped entirely (native_dense.cpp:626);
  SAGUARO_ATTN_P40/SCORES_P40/TOPK_P40/GDN_P40/ROUTER_P40 off or a non-Pascal card -> their *_on()/scores_p40/
  topk_p40_on/gdn_p40_on/router_p40_on gates return false/0 and every launch site falls through to the original
  kernel (qsa_decode_attn.cu:1106-1113's else-chain, qsa_select.cu:2210-2216 and :3238-3242,
  verify_kernels.cu:1278-1287, verify.cpp:2435-2437's `if (p40_entry) {} else if ...` and :2514-2515's plan
  skip - with p40_entry false the chain is exactly the base's); SAGUARO_P40_SHGATE=0 -> wg nullptr, the gate
  keeps its own launch (verify.cpp:2420-2423); SAGUARO_QSA_BESIDE=0 -> native_q8_sm60_beside(0), beside_bps()
  0, blocks_per_sm() returns the original value (q8_sm60.cuh:98-99); the expert-cache valves do not fire when
  second_copy_bytes() == 0 (generate.cpp:8807, 9404) and neither fires with an explicit --expert-cache (the
  single-GPU valve sits inside `if (o.expert_cache < 0)`, generate.cpp:8687). The valve's re-size recomputes
  `slots` exactly as the base does ((free_b - reserve)/blob then cap_auto_cache_slots) from a refreshed
  cudaMemGetInfo (generate.cpp:8816-8819); the layer-split valve re-fills with room + the freed bytes
  (generate.cpp:9410), fill_sized clearing and re-sizing from the same profile.
- The two code moves are faithful: resident_plan_kernel's body -> resident_plan_body.cuh (normalized diff
  identical but for whitespace in `MAXE / 32`; the new kernel is a one-line call, verify_kernels.cu:1404);
  route_multi -> route_row device function (native_router.cu:183-260, same body under `tk < n_tok`, same
  __launch_bounds__, pr21's bitwise proof stands). pr22's GDN-gate widening (verify.cpp:1834-1836: the gates
  and gate projection now take the side branch in batch windows too, `side_mixer` instead of `!batch_rec_ &&`
  gated locals) is the reviewed pr22 behaviour change - scheduling only, the comment's "no slot's state" holds -
  disclosed in REPORT §6.3 ("the plan's premise corrected for the GDN gates"); the attention-section locals
  (verify.cpp:2021-2022) shadow the outer ones and keep non-batch windows exactly as before (batch_rec_ false
  -> the same expressions).
- Locks/threads/stdout: no host lock or thread added (the new atomics are all device-side, in the kernels;
  hc_p40_registry/q8_packed_registry are written only at load / release time before the serve threads run, read
  after); every new print is a single stderr line at load/startup (the two pack lines, the two valve lines) -
  no stdout interleaving surface. The beside setter is thread_local (q8_sm60.cuh:87) and correct here: q_chain
  launches on the record_window thread that set it (verify.cpp:2167-2169), and the reset runs on both the true
  and false q_ok paths.
- Generated file: serve/qfn_engine.py has a zero-line diff against the base; the only path under serve/ changed
  is the generated serve/env_switches.py, regenerated by its generator (--check passes) - the never-hand-edit
  rule was not engaged, as REPORT §6.5 says (tools/saguaro/extract_qfn_engine.py is absent from this tree, as
  reported).
- Tests that exercise the change: the CPU tests pin the shared lists (ten names/pins/rows) and the env-table
  currency - they really exercise what the merge changed at the Python/list level. The kernels themselves have
  no in-tree CPU test (impossible); their verification is the manager's card lists (REPORT §5), which include
  the bitwise OFF-vs-ON greedy runs per PR - none weakened, none answered-by-inspection-only at merge level.
- No paths outside the repo and no secrets in the diff (scanned; the only absolute path is the venv python the
  report names). No new env var outside the ten the plan lists.

## 4. Findings by severity

FIX-FIRST: none. Blocking: none.

Nits (all inherited from the five reviewed PR branches and disclosed in REPORT §6.3; none introduced or
worsened by the merges, none blocking):

- N1: the `#include "topk_p40.cuh"` at qsa_select.cu:3136 is the one P40 include NOT wrapped in
  `#if !defined(__HIPCC__)` (compare attn_p40.cuh qsa_decode_attn.cu:774-776, scores_p40.cuh
  qsa_select.cu:2173-2175, gdn_p40.cuh verify_kernels.cu:442-444, hc_p40.cuh fused_gr.cu:2257-2259,
  router_p40.cuh native_router.cu:264-266). strata_kernels compiles these sources for HIP too, so the header
  must be - and is - HIP-clean (only atomicAdd/__popc/__ffs/__shfl family, no raw __dp4a or PTX; cudaGetDevice/
  cudaDeviceGetAttribute via the compat mappings; check_hip_compat passes), and the runtime gate is guarded.
  Cosmetic inconsistency; the manager's AMD build is the proof either way.
- N2: the `static int per_dev[64]` device caches in the inline gates (attn_p40.cuh:183, scores_p40.cuh:91,
  topk_p40.cuh:290, gdn_p40.cuh:105) are benign-race writes of the same value from concurrent threads; the
  tree's pre-existing pattern (sm61_expert_grp.cuh:212) - noted, not new.
- N3: native_q8_sm60_beside's reset (verify.cpp:2169) is not exception-safe - disclosed in the pr22 review
  (grid-only consequence, output same); q_chain returns bool and does not throw, so the reset runs on every
  reachable path.
- N4: REPORT committed where the plan's note says "untracked" - the run instruction's commit requirement, the
  disclosed deviation (REPORT §6.1) with the int-1311b/int-p5a precedent; see §2 item 6.
- N5: MERGE-STATUS.md/.merge-rc stale (untracked script artifacts) - disclosed (REPORT §6.2), correctly left.
- Inherited and standing as REPORT §6.3 lists them: pr19 F1-F6 (contraction couplings, SM61_Q8IL=1 combo,
  hc_p40_mid null guard, no in-tree parity test for the exact kernels, the second copies' bytes out of the
  global accounting), pr22 (side2_ cell naming, the beside reset), pr23 (the "two barriers a token" comment vs
  four __syncthreads, sm_60/P100 untested on a card, register pressure on sm_61's budget, any non-'0' value
  reads as on - all confirmed in the code as described).

## 5. GPU work left to the manager (this review ran none)

REPORT §5's consolidated lists stand unchanged (pr19-pr23 per-PR card checks, the combined-batch run on one
P40 all-ten-defaults vs all-off, and the T4 inertness confirmation). This review adds nothing to them; the
builds (sm_61/sm_75, and the AMD build N1 bears on) are the manager's.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md and tools/review_lint.py absent from the worktree).