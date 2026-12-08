# FIX-REPORT - port-basalt-robustness

Fixes for the findings in REVIEW-RESULT.md. One commit per fix; all commits are on
`saguaro/q1-port-basalt-robustness` on top of `fbe4a4386`.

## Finding 1 (MEDIUM): `SKIP_RETURN_CODE 77` dropped from `expert_cache_slot_guard_test`

**Fixed.** Restored the property at `engines/qfn/CMakeLists.txt:890`:

```cmake
set_tests_properties(expert_cache_slot_guard_test PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 60)
```

Commit `53709f7ff` ("tests: restore SKIP_RETURN_CODE 77 on expert_cache_slot_guard_test").

Verified by re-running the CMake configure (CPU-only, no GPU) into the existing
`scratch/build-robustness` dir: the generated `CTestTestfile.cmake` now carries
`SKIP_RETURN_CODE "77"` for `expert_cache_slot_guard_test`, and `expert_dispatch_test`
correctly has no skip code (it is CPU-only and must not skip). The test binary itself was
not run here (see "GPU tests left to the manager").

## Finding 2 (MEDIUM): `REPORT-port-basalt-robustness.md` was committed

**Fixed.** Untracked the file with `git rm --cached` (commit `53629a0bc`, "dev: untrack
REPORT-port-basalt-robustness.md"). The file remains in the worktree for the reviewer but is
no longer tracked, so the branch carries only the code and test changes.

Chose untracking over dropping commit `fbe4a4386` (the review's other option) to avoid
rewriting history; the review explicitly allows either ("Drop that commit (or untrack the
file)").

## Finding 3 (LOW/NIT): no trailing newline in `expert_dispatch_test.cpp`

**Fixed.** Added the final newline at `engines/qfn/tests/core/expert_dispatch_test.cpp:86`
(commit `769c8121a`, "tests: add the missing trailing newline to expert_dispatch_test.cpp").
Whitespace-only change; no rebuild needed.

## Finding 4 (LOW/NIT): misleading comment "window 2, same object with the failure cleared"

**Not changed.** The comment is inherited verbatim from upstream's test (c86a6d73), and the
review notes it is "not a port defect; noted only for accuracy". Editing it would break
fidelity to the upstream source the port is meant to mirror, for a comment-only inaccuracy.
Left as-is deliberately.

## Observation (not a finding): SIGILL on this host

No action taken. The ported test SIGILLs on this Ivy Bridge host (no AVX-512) because
`act_quant_q8_1` is compiled with `-mavx512*` and uses `_mm512_*` unconditionally. This is a
host limitation, already documented in the report and labeled by the card script
`scratch/port-basalt-robustness/run.sh`. Worth knowing for CI placement (run on an AVX-512
host).

## GPU tests left to the manager

- `expert_dispatch_test` - run on an AVX-512 host (Skylake-SP+, Zen 4/5) to confirm it passes.
  On this Ivy Bridge host it SIGILLs by design (host limitation, not a code defect).
- `expert_cache_slot_guard_test` - CUDA-gated; exits 77 to skip without a CUDA device. The
  manager can run it on a GPU host to confirm the restored `SKIP_RETURN_CODE 77` behaves as
  intended (skip, not fail, on GPU-less hosts).

No GPU code was run in this session: only a CMake configure (CPU-only) and file edits.