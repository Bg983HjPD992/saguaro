# REPORT: mac-mu-fixes-review - the independent review of the Mac's MU-1/MU-2/metrics fixes

Task: carry out PLAN-mac-mu-fixes-review.md step by step (read-only review; write REVIEW-RESULT.md).
Result: REVIEW-RESULT.md committed (1356898e4). Verdict: **MERGE-WITH-NITS**.

## What changed

No code changed - the review is read-only by the plan's rule ("Write REVIEW-RESULT.md only"). The one
file this task adds is REVIEW-RESULT.md (committed) plus this report. Everything else went under
scratch/ (build trees and captured outputs; untracked, ignored).

Files reviewed (17 commits, d9b0d8a21..99626f4f6): runtime/mem (ledger.hpp, pressure.hpp,
mac_pressure.hpp, unified_drain.hpp, mem_worker.hpp, platform/mac/mac_memory.hpp new, mac_pressure.cpp,
platform_use.cpp, the four tests), runtime/platform/src/lock.cpp, engines/qfn host sources (generate.cpp,
conversation_memory.cpp, expert_source.cpp, host_telemetry.cpp, load_plan.hpp, load_plan_test.cpp),
engines/qfn/metal (window.cpp, stream.cpp/.h, kv_grow.hpp new, mtl_ledger.hpp, mtl_rt.mm/.h, stubs.cpp,
gpu/runtime.cpp, the two tests, CMakeLists), src/ik2/metal/CMakeLists.txt, the top CMakeLists.txt.

## What the review found (detail in REVIEW-RESULT.md)

1. Shared code: no Linux behaviour change - every changed Linux arm is untouched, the macOS readers moved
   to one header-only layer that stubs off macOS, the Mac pressure beat needs an injected sampler (none on
   Linux), UnifiedGiveDrain is Metal-only. The Ledger records lock fix (map change + Ledger move under one
   tracked_mu hold; settle probes outside, applies under, identity re-check) is correct, deadlock-free
   (one lock order) and pinned by a race test. MU-5's dedup is complete (no duplicate readers left).
2. Coalesced-give rule: run_batch implements "largest of repeated asks (same seen), sum of distinct
   needs" exactly; edge cases (CLEAR positions, insist OR-ing, seen==0) reviewed and tested.
3. Per-region self-check + host_untagged: correct and pinned; tag classes disjoint (no double-count);
   reporter-thread-only statics.
4. Tests: each fix has a pinning test; all run here and pass (below). The macOS-only halves cannot run
   here - the Mac's live evidence covers them (final-build numbers in REPORT-mac-mu-fixes.md section 6;
   ref/REPORT-mufix-live.md is the older round-2 run).
5. Merge risk: `git merge-tree saguaro/q1-int-14n 99626f4f6` is CLEAN - no conflicting files. Two files
   changed on both sides (pressure.hpp, generate.cpp) - disjoint regions; the merged tree was
   materialised and built: all shared tests pass, the merged generate.cpp and lock.cpp compile through
   the CUDA 13.1 qfn configuration. One merge-time action: drop the branch's two root REPORT-*.md files
   (int-14n's tools/test_repo_tidy.py flags them; int-14m's convention).

## Tests run and their results (this machine, CPU only)

Branch tree (scratch/build-cpu, cmake -DMAYA_BUILD_TESTS=ON, Release):
- unified_drain_test: 120 checks OK
- mac_pressure_test: 57 checks passed
- mtl_ledger_test: 58 checks OK
- kv_grow_test: 21 checks OK
- mem_worker_test: 88 checks passed
- pressure_test: 109 checks passed
- mem_ledger_test: 150 checks OK
- mem_reconcile_test: 81 checks OK
- load_plan_test (hand-built, not in the top build): 31 checks OK
- tools/hip_syntax_check.py --rocm .../rocm-7.1-syntax --ggml .../llama.cpp-3cf03257 --arch gfx1201 -j 16:
  src/ 101 of 101, engines/qfn 82 of 82 clean (the branch adds no .cu, so this is its whole GPU surface)

Merged tree (int-14n x branch; scratch/merged-src + scratch/merged-build):
- pressure_test 117, unified_drain_test 120, mtl_ledger_test 58, mac_pressure_test 57,
  mem_worker_test 88, kv_grow_test 21, mem_reconcile_test 81, broker_test 55 - all pass
- saguaro_platform_lock builds; one warning: mtl_ledger_test.cpp:294 g_free_mid unused (pre-existing)

Merged generate.cpp / lock.cpp: compiled as objects through the real qfn CUDA 13.1 configuration
(scratch/qfn-cuda): rc 0; the only warning (generate.cpp:18710 -Waddress) is pre-existing and untouched
by this branch.

## Open questions

1. The manager's post-merge runs (below) on the merged tree.
2. The Mac's live scenario scripts live outside this repo - a merged-tree live rerun is the manager's.
3. Nits N1-N7 in REVIEW-RESULT.md are for whoever picks the branch up next (none blocking).

## GPU / Metal tests left to the manager (never run here)

- The full qfn CUDA build (saguaro-qfn) and the card tests on the merged tree.
- The Mac's Metal build + host_sampler_test + slot_logit_bias_test on the merged tree.
- The Mac's live acceptance: p3-scenarios-mufix.sh mu1-reconcile and arena-regrow (and the speed sanity)
  on the merged tree.
- Any engine run against a card (this review built and ran CPU-only throughout; no GPU was touched).