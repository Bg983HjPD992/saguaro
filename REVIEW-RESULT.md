# REVIEW-RESULT-rc2-switch-defaults

VERDICT: MERGE-WITH-NITS

Reviewed `git diff 8487ff353982da845e1e14a5e42df0c0449da889..HEAD` (commits 606b1f0ae1, b71aa4e449, 788aeebc0e,
5e1aaf3f95, f8a49c53d0) against PLAN-rc2-switch-defaults.md and REPORT-rc2-switch-defaults.md. Every check the
plan names was re-run by this review (CPU build, `ctest -L nemochonk` 37/37, `ctest -L glimmer` 33/33, the HIP
syntax check the brief's exact command rc 0, the CUDA compile of the touched files -j 6 rc 0 with the touched
sources force-recompiled - zero warnings, zero errors - built not run, no GPU touched), plus
`tools/gen_env_switch_table.py --check` rc 0. Logs under scratch/ (review-build-cpu.log,
review-ctest-nemochonk.out, review-ctest-glimmer.out, review-hip.out, review-build-cuda.log,
review-build-cuda-tests.log, review-build-cuda2.log if present).

## Findings by severity

### Low (nits - do not block the merge)

1. `models/nemochonk/tests/mm_gemv_parity_device_test.cpp:299` - `setenv("NEMOCHONK_MMVQ_IL", "1", 1)` uses the
   overwrite flag 1, so an externally set `NEMOCHONK_MMVQ_IL=0` is clobbered and the file's own comment
   (:16, "Run with NEMOCHONK_MMVQ_IL=0 the same binary takes the old dispatch as the reference ... the
   switch's on-card arm") is no longer reachable. The test's primary purpose (pinning the table path, rc2's
   new default-off state) is correct and exercised; only the documented off-arm convenience is broken.
   One-word fix when convenient: overwrite flag 0 (then an external `=0` still wins), or drop the sentence at
   :16-17. Not FIX-FIRST: no plan item, no assertion and no shipped path depends on it.
2. `include/maya/kernels/glm_mmvq.hpp:147-148` - the rewrapped route doc leaves a short orphan line
   ("(0 off CUDA - the HIP build has / no IL kernel, ...)"); cosmetic only.
3. CHANGELOG.md:134-137 - the plan's "one line" landed as one bullet over four wrapped lines; it is one entry
   replacing the brief's per-switch lines, which is the plan's intent. Noted, not a defect.

### Checked and clean

- Correctness of the four flips, each read against `git show v1.4.0-rc1:<file>` first (re-verified here):
  - `src/kernels/cuda/glimmer_linear.cu:291` `mmvq_switch` - rc1's glimmer_linear.cu carries no MMVQ route and
    no getenv at all (verified: `git show v1.4.0-rc1:src/kernels/cuda/glimmer_linear.cu` has neither); off
    unless `=1` now matches rc1's per-row-always behaviour. `=1` turns it on.
  - `models/nemochonk/kernels/mm_il_table.hpp:154` `il_on` - the header does not exist in the rc1 tree
    (verified: `fatal: path ... exists on disk, but not in 'v1.4.0-rc1'`); off unless `=1` keeps the old
    fixed-geometry dispatch (the rc1 path). Tables/env rows/tune hook all decline off the one gate.
  - `models/nemochonk/model/nc_model.hpp:70,85` + `nc_model.cpp:1209,2092` - rc1's nc_model.cpp/.hpp carry no
    `gdp_fused` / `gdp_replay` / GDP_ROLLBACK string at all (verified by grep of the rc1 blobs); options now
    default false (the rc1 plain chain / snapshot path). The gates are sound: fused is
    `(opt || env=1) && !env=0` (nc_model.cpp:1209), replay is `!opt && !env=replay -> false`, then the
    `=snapshot` veto and the unchanged geometry fit gate (nc_model.cpp:2092-2107). The env arms becoming
    turn-ons is forced by the plan's "'1' / the named value still turns it on" meeting the factory's
    `options_of` defaults (nc_model.cpp:2389 sets neither) - a veto-only env could never enable a path in
    serving; the report states this honestly (§1, open question 3).
- Feature-OFF behaviour unchanged: with nothing set every one of the four takes the rc1 path; the two GDP env
  vetoes (`=0`, `=snapshot`) still force the rc1 paths everywhere (switches.json's off side keeps its meaning);
  both arms are bit-identical by the existing gdp_fused_test / gdp_replay_test / route-test contracts, which
  pass. No lock, thread or stdout-interleaving surface in the diff (the switches are read-once statics, no
  locks acquired).
- Generated files: `serve/qfn_engine.py` and `engines/` have no diff (verified empty); the prescribed
  source+generator path was never needed. `serve/env_switches.py` still names `SAGUARO_GLM_MMVQ` (:677) and
  `config/env_reads_allow.txt:2129` stays valid; `tools/gen_env_switch_table.py --check` rc 0.
- `tools/card_tests/rc2_window/switches.json` untouched, both sides explicit (`=0`/`=snapshot` off, `=1`/
  `=replay` on) - the off side now equals the shipped default, the on side the measured path; the window's
  README (:32) still describes the arms correctly.
- Tests really exercise the change, nothing weakened: mm_il_table_test's new `unset` scenario adds checks
  (il_on off, gemv_rows declines on every keyed arch/rows, the tune hook cannot force past the switch,
  rows_for still answers); the old `default` scenario became `on` with `=1` (same checks as before);
  `envrow`/`envbad` now set `=1` explicitly, preserving their dispatcher-gate checks under the flipped
  default. The gdp_replay tests set the option explicitly; the ctest caught save_restore relying on the old
  default and 5e1aaf3f95 fixed it (368 checks, 1 failed -> fixed) - a caught-and-fixed failure, not a
  weakened assertion. The device test self-sets `=1` at main's first line before the read-once statics
  (correct placement; see nit 1 for the overwrite flag).
- Same-kind list (plan step 1's list item) verified: `SAGUARO_GLM_TP_FUSE` off, `=1` only
  (models/glimmer/glm_model.cpp:231); `NEMOCHONK_SYNC` a debug aid, off; `NEMOCHONK_MMVQ_IL_ROWS` /
  `NEMOCHONK_EP_SHARE` levers, defaults unchanged; `NEMOCHONK_MMQ` predates rc1 for Q8_0
  (`kMmqMinRows = 9`, `mmq_on` at models/nemochonk/model/nc_ops_gpu.cu:138,150), stated for Q8_0 / MXFP4 as
  the plan asks and left at its default - the report's Q8_0/MXFP4 analysis matches the code.
  `NEMOCHONK_EP` predates rc1; the report's nuance (on by default under a TP2 placement unless `=0`, off
  under the single-card default) is flagged as open question 1 for the manager - a scope call, not a missing
  item.
- No paths outside the repo and no secrets in the diff; the toolchain paths appear only as the harness's HIP
  arguments and the pinned ggml checkout the builds name, logs and build dirs all under scratch/.

## Plan conformance

| plan item | status | evidence |
|---|---|---|
| 1. Each switch's default becomes what v1.4.0-rc1 did; "1" / the named value still turns it on; STOP if an rc1 path is gone | done (606b1f0ae1) - all four flipped; all four rc1 reads re-verified by this review (no MMVQ in rc1's glimmer_linear.cu, no mm_il_table.hpp in rc1, no fused/replay in rc1's nc_model) - no STOP, nothing revived | REPORT §1; re-verified here via `git show v1.4.0-rc1:<file>` |
| 1 (list item). Others of the same kind since rc1 listed; TP_FUSE / EP off already; NEMOCHONK_MMQ's default stated for Q8_0 / MXFP4 | done (606b1f0ae1) - TP_FUSE / SYNC / _MMVQ_IL_ROWS / _EP_SHARE listed and verified; EP's TP2 nuance flagged (open question 1, a manager scope call); MMQ stated and left, analysis matches the code | REPORT §1; verified here (glm_model.cpp:231, nc_ops_gpu.cu:138,150) |
| 2. Tests: nothing set -> rc1 path; with the switch -> the new one; switches.json names both sides explicitly | done (b71aa4e449 + 5e1aaf3f95) - unset/on scenarios, explicit options in the gdp_replay tests, device test self-sets `=1`; switches.json untouched, both sides explicit; the one caught failure fixed, nothing weakened | REPORT §2-§3; ctest re-run here 37/37, 33/33 |
| 3. CHANGELOG rc2: the one line, replacing the brief's per-switch "how to turn it off" lines | done (788aeebc0e) - one bullet in "1.4.0-rc2 - fixed since rc1" (CHANGELOG.md:134); the per-switch lines never landed, nothing to remove | REPORT §2 |
| CPU build + nemochonk / glimmer ctests | done - re-run by this review: build rc 0, `ctest -L nemochonk` 37/37, `ctest -L glimmer` 33/33 | scratch/review-build-cpu.log, scratch/review-ctest-nemochonk.out, scratch/review-ctest-glimmer.out |
| HIP syntax check (plan: never put off) | done - re-run by this review with the brief's exact command: rc 0, every source clean for gfx1201 | scratch/review-hip.out |
| CUDA compile of the touched files (-j 6) | done - re-run by this review: every touched source force-recompiled in scratch/build-cuda (-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc, sm_75), rc 0, zero warnings, zero errors, built not run; the touched test sources compile too | scratch/review-build-cuda.log, scratch/review-build-cuda-tests.log |
| No GPU use | done - no GPU test binary, no engine, no nvidia-smi / rocm-smi load; the owed card work is listed in REPORT §4 for the manager | REPORT §4 |

No required item is missing or deferred; nothing was changed from "answered" to "refused/fails" (the one ctest
failure the flip caught was fixed in 5e1aaf3f95 and passes). The report's open questions 1-5 are manager
calls, not plan gaps. GPU work owed to the manager (from REPORT §4, confirmed still owed): the two device
tests (nemochonk_mm_gemv_parity_device_test, glm_mmvq_device_test - built in scratch/build-cuda, not run),
the nemochonk-device / glimmer-device labels, the rc2 card window, the P40 / RX 9070 XT table sweeps, the MMQ
A/B, and the sm_61 build on the CUDA 12.x host.

Rules checked: none touched (the diff flips four C++ env-switch defaults and their tests/docs/CHANGELOG; no
SPEC protocol, engine or release-gate rule is in scope - plans/arch-next/SPEC-saguaro.md is not in this
worktree).