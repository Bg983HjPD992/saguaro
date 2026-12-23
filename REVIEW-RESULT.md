# REVIEW-RESULT - nc-gdp-replay-rollback (the GDP verify rollback by replay, not per-row D2D snapshots)

VERDICT: MERGE-WITH-NITS

Diff reviewed: `git diff 712723e10470ea2191d01a6996e1b2277de982cc..HEAD` - the merge of saguaro/q1-nc-speed-mmvq
(94d59fe3d, its half byte-identical to the tip reviewed MERGE-WITH-NITS at ddc76062e: `git diff
ddc76062e..HEAD` touches none of mm.cu / mm_il_table.hpp / moe_gpu.cu / the mm tests), then piece 1 (3e0625594:
the replay arm), piece 2 (b71756bd8: the bit-identity unit test) and the report (0fc10f2e6). Against
PLAN-nc-gdp-replay-rollback.md and REPORT-nc-gdp-replay-rollback.md.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md is not present in this worktree; the change touches no
rule this review could cite)

## What was re-run first-hand (CPU + build only, no GPU work)

- **CPU build** (scratch/build-cpu, Release, `MAYA_BUILD_TESTS=ON`, `MAYA_NATIVE_EXPERTS=OFF`) at HEAD: rc 0.
- **nemochonk_gdp_replay_test** (the plan's unit test): rc 0 - 368 checks, 0 failed; the two identity seeds
  (0xC0FFEE, 0x5EED) each 40 calls / 20 rollbacks / 6 full rejects, 0 differing - matching the report exactly
  (scratch/review-gdp_replay_test.out). Re-run under the report's ASan build (scratch/build-asan,
  `-fsanitize=address`): rc 0, 368/368 (scratch/review-gdp_replay_test_asan.out).
- **nemochonk_model_test**: rc 0 - 989/989 twice, the default arm (replay on) and with
  `NEMOCHONK_GDP_ROLLBACK=snapshot`; the two runs' outputs byte-identical apart from the summary line
  (scratch/review-model_test_replay.out vs scratch/review-model_test_snapshot.out) - the report's claim re-verified.
- **nemochonk_gdp_test** rc 0 (28/28), **nemochonk_model_state_fake_test** rc 0 (65/65).
- **CUDA 13.1 sm_75 build**: every NemoChonk target and test (36 targets incl. the new
  `nemochonk_gdp_replay_test` and `nemochonk_mm_gemv_parity_device_test`, plus the five libraries) up to date at
  HEAD, rc 0, no warnings (scratch/review-build-cuda-nc.log). The full-tree build's one failure is the
  pre-existing one the mmvq review proved: `maya_engine`'s `src/core/glm_model.cu` -> `glm_fast_state.hpp:15`
  includes `ggml.h`, which this worktree's `third_party/ggml` does not vendor; the file's last change 0bcf1d9a3
  predates the branch and the branch does not touch it. The device test binary is built, never run (the card's
  rule). The one warning in the family's build - dsa.cu:158 `-Wmaybe-uninitialized` - is pre-existing: dsa.cu's
  last change is 152a2a13c and the branch does not touch the file (diff 0 lines).
- **HIP syntax check**: `python3 tools/hip_syntax_check.py --rocm /data/llm/toolchains/rocm-7.1-syntax --ggml
  /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16` rc 0 - "models/ 35 of 35 ... HIP compiles clean
  for gfx1201" (scratch/review-hip-check.log), matching the report.
- **Env gates**: `tools/check_env_ban.py` rc 0 (3139 reads, all in the allowlist - the new
  `NEMOCHONK_GDP_ROLLBACK` read sits outside the SAGUARO_* ban, the family's idiom as `NEMOCHONK_PAIR_SPLIT`'s
  is); `tools/gen_env_switch_table.py --check` rc 0.
- The sm_61 (P40) build is not compilable here (CUDA 13 dropped sm_6x, docs/SETUP.md) - owed to the manager's
  CUDA 12.x host, as the report says.

## Correctness review

- **Feature OFF is unchanged, byte for byte**: with `NcOptions::gdp_replay = false` or
  `NEMOCHONK_GDP_ROLLBACK=snapshot`, `replay_on()` (nc_model.cpp:1577-1588) returns false, and every changed site
  collapses to the old path: begin()'s in-window restore runs the same two d2d's on the same device
  (nc_model.cpp:718-722 vs the base's loop body), gdp_layer() skips the staging (nc_model.cpp:775, :851) and runs
  the per-position state snapshots (nc_model.cpp:884-887), and pass()'s new `m.rollback = 0` (nc_model.cpp:1556)
  writes the pad[0] byte that was always 0 before (nc_meta is host tier, zeroed at alloc - nc_state.cpp:157; the
  struct's `pad[7] = {}`). The model_test runs above are byte-identical between the arms, which is the A/B's own
  confirmation. A pre-N2 window (pad[0] = 0) reads as snapshot mode and the snapshot arm accepts it - the upgrade
  path for an old conversation under the old arm is untouched.
- **The replay's identity is structural and the test pins it where it counts**: `gdp_step`'s body takes q / k / v /
  decay / beta as `const` and writes only the state column and `o` (gdp_body.inc:50-78, both backends -
  gdp_cpu.cpp:60-91, gdp.cu:81-104), so the staged copies (taken at nc_model.cpp:851-867, after every input's
  prep - silu / l2 / beta-gate / decay-prep at :838-849 - and before the step loop, with nothing between mutating
  them) are bit for bit what the pass's own scan consumed. The step is per-column (one (row, head, j) column, no
  barrier, no cross-row touch), so replaying one row alone lands on the batched pass's state - the property
  gdp_test pins and the test's kernel_parity half re-pins over three geometries on random LCG inputs through the
  staged layout (gdp_replay_test.cpp:60-121). The chunked scan never runs on a window pass (`!window` at
  nc_model.cpp:872), so the window's scan is always the per-position `gdp_step` the replay reuses - the identity
  does not depend on `gdp_chunk`'s state.
- **The window bookkeeping is consistent**: slot 0 keeps the base state (written before the step, nc_model.cpp:815-
  820), the conv ring stays per-position in both arms (:832-835), the staged inputs of position p land in slot p+1
  (w0 = win + slot, dpitch = slot, :855-863) and begin()'s rewind reads slots 1..j for boundary j
  (`base + slot/4 + p*(slot/4)`, :733 - base is float*, slot/4 floats a slot), replaying j `gdp_step`s from slot
  0's state (:729-736). Units check in both functions (begin() in bytes via `gdp_slot_bytes()`, gdp_layer() in
  floats via `gdp_elems` - :685 vs :773). j = 0 (every draft rejected) replays nothing and restores slot 0 - the
  test's 6 full rejects per seed. Widths: w <= max_window (nc_model.cpp:1761) and the window holds max_window + 1
  slots (nc_state.cpp:67), so slots 1..w always exist.
- **The readout seat is sound**: `gdp_step` writes `o` unconditionally, the rewind keeps no readout, and
  `replay_o()` gives one hv-float seat per card, allocated under the right `OnDevice` (nc_model.cpp:731 inside the
  guard at :716, :1590-1596); host memory in the CPU build.
- **The mode record refuses the misread both ways**: pass() records the mode when it writes the window
  (nc_model.cpp:1553-1557), begin() refuses a window read under the other mode by name before touching any slot
  (:706-711); the refusal is tested both directions plus each model's own-window control (gdp_replay_test.cpp:454-
  509). A replay-mode window read by a pre-N2 build would misread silently (that build has no field to check) -
  the report says so (REPORT §5.4); the fix is operational (do not mix builds over one conversation), and the
  plan does not ask for more.
- **The geometry's fit gate is the right arithmetic**: `stage = h*(d*(1+r) + r*v + 1 + r)` is exactly
  q|k|v|decay|beta's float count (gdp_state_elems = d*h*v, gdp.hpp:38; Nano's 16,992 <= 196,608), and the gate
  (nc_model.cpp:1585-1587) is a pure function of (opt_, geo_, env), so describe()/bind()/pass()/begin() agree
  without talking - the report's claim holds.
- **Locks / threads / stdout**: no locks added, none nested. `replay_on()`'s env read is a function-local static
  (thread-safe init, read once per process - the family's idiom). `gdp_o_`'s lazy growth (nc_model.cpp:1590-1596)
  is unlocked but runs only from begin(), on the caller thread before pass() - the same contract the existing
  `argmax_d_` lazy init (nc_model.cpp:1837) and the pre-existing window copies live under; the moe lane's threads
  are joined inside pass() and touch none of it. No new stdout in the model; the test prints within one process.
- **Generated file**: serve/qfn_engine.py is not in the diff - untouched.
- **No paths outside the repo, no secrets**: the only new input is the `NEMOCHONK_GDP_ROLLBACK` env read; the test
  uses the build's own fixtures and LCG data.
- **No test weakened**: the diff only adds gdp_replay_test.cpp (and, in the merged mmvq half, the two mm tests -
  already reviewed); no existing test changed, no assertion weakened. The test's exclusion of the gdp_window part
  and Meta::rollback from the arms' comparison (gdp_replay_test.cpp:157-175) is by design - the window holds the
  mode's own record - and the identity that matters is proven through the flows: every verify+rollback cycle's
  logits and every non-window part's bytes compare bitwise between the arms, so a wrong slot, a wrong conv copy or
  a mis-staged input would diverge there.
- **The pick's coordination claim is true**: `saguaro/q1-nc-speed-gdp-fused` exists locally but is not an ancestor
  of this branch (merge-base with HEAD is ddc76062e), so the plan's rule ("in-kernel snapshots belong there if it
  lands first") puts the replay shape on this branch; the merge reconciliation is tracked as REPORT §5.1. The
  upstream citations behind the shape were checked at HEAD: ExLlamaV3 gated_delta_net.py:49-83 ("no per-token
  snapshots ... replaying the scan", the conv ring copied back) and llama.cpp gated_delta_net.cu:14-15, :118
  (`gdn_replay_args`, `if constexpr (replay)`) are present as cited; ik_llama's delta-product.cu `saved` buffer
  (:28, :82-83) is the in-kernel shape the plan assigns to the fused job.
- **The report's traffic arithmetic re-computes**: Nano state 786,432 B + conv 202,752 B a layer (d*h*v*4,
  (K-1)*C*4 with C = 16,896); snapshot arm 10 copies / 4,945,920 B a layer / 158 MB a step; replay arm 11 copies
  (2 + 4 conv + 5 staging) / 2,072,064 B / 66 MB; the 92 MB saving and the 320 -> 352 copy counts follow.

## Findings (nits only - nothing blocks)

1. **NIT - the report's third upstream citation is not in this worktree's ref/ checkout**: REPORT §1.3 (and the
   PLAN's own line) cites "FLA's fused_recurrent_replayssm.py"; the pinned
   ref/upstream/flash-linear-attention checkout carries fla/ops/gated_delta_rule/fused_recurrent.py and no replay
   variant (`find ref/upstream/flash-linear-attention -iname "*replay*"` is empty). The citation is the plan's
   own, and the shape's substance stands on the two citations that are present and were verified (ExLlamaV3,
   llama.cpp); nothing in the change depends on the FLA file. Comment/report text only.
2. **NIT - the new test fails loudly under the A/B's own env arm**: with `NEMOCHONK_GDP_ROLLBACK=snapshot`,
   `model_identity()`'s `CHECK(mr.gdp_replay_active(), ...)` (gdp_replay_test.cpp:347) fails while
   `mode_refusal()` merely SKIPs (:466-469), so the binary is red in the arm a manager might run the suite in.
   Documented (REPORT §5.5: run it without the env, as ctest does - ctest sets no env), and a loud failure is
   defensible for a test whose purpose is the cross-arm comparison, but a named whole-binary skip would spare the
   manager's A/B run a red test it already understands.

## Plan conformance

| # | PLAN item | Status |
|---|---|---|
| 1 | Base step: merge saguaro/q1-nc-speed-mmvq first (passed) | done (94d59fe3d; the mmvq half is byte-identical to its reviewed tip ddc76062e - `git diff ddc76062e..HEAD` touches none of its files) |
| 2 | Pick the rollback shape that fits our GDP kernels, say why; coordinate with nc-speed-gdp-fused (in-kernel snapshots belong there if it lands first) | done (REPORT §1: replay over in-kernel snapshots, three reasons; the fused branch verified not merged on this base - merge-base ddc76062e; reconciliation tracked as REPORT §5.1) |
| 3 | Keep the old path behind a switch for the A/B | done (`NcOptions::gdp_replay` nc_model.hpp:75, `NEMOCHONK_GDP_ROLLBACK=snapshot` nc_model.cpp:1577-1588, the geometry's fit gate nc_model.cpp:1585-1587; model_test byte-identical between the arms, re-run first-hand) |
| 4 | Bit-identical accepted state vs the snapshot path (unit test on random inputs) | done (b71756bd8, tests/gdp_replay_test.cpp - the kernel's premise on random LCG inputs over three geometries, the two arms over one golden's flow at two seeds, the save/restore round trip, the mode refusals; re-run 368/368 and ASan-clean) |
| 5 | CPU build + tests | done (re-run first-hand: CPU build rc 0; gdp_replay 368/368, model 989/989 both arms, gdp 28/28, model_state_fake 65/65; the CUDA 13.1 sm_75 build of every NemoChonk target rc 0 with the device test built not run, the HIP syntax check rc 0 models/ 35/35, both env gates rc 0) |
| 6 | Card A/B owed (decode tok/s with MTP on, verify step time) | listed for the manager (REPORT §4), correctly not run here - the GPU rule; see the list below |
| 7 | Commit per part; REPORT | done (3e0625594 piece 1, b71756bd8 piece 2, 0fc10f2e6 REPORT; no trailers) |

No item missing or deferred; no test changed from "answered" to "refused/fails"; no weakened assertion. Pushing is
the manager's job - the branch `saguaro/q1-nc-gdp-replay-rollback` carries all commits locally.

## GPU work owed to the manager (listed, not run here)

1. The plan's A/B, both arms - the default (replay) and `NEMOCHONK_GDP_ROLLBACK=snapshot`: decode tok/s with MTP
   on and the verify step time, per card (the T4, the 9070 XT, the P40 through the CUDA 12.x host build). The
   traffic arithmetic predicts ~92 MB less D2D a verify step at R=1, w=4; the card decides what the replay's j
   re-scan launches a layer on partial rollbacks cost against it. `gdp_replay_active()` (nc_model.hpp:132) names
   the arm a run took.
2. `nemochonk_gdp_replay_test` and `nemochonk_gdp_test` under a GPU build (the model half runs the same flows over
   device memory; the replay binary is built here under CUDA 13.1, never run), with the family's nemochonk-labelled
   suite per the card convention.
3. `nemochonk_mm_gemv_parity_device_test` and the other nemochonk-device tests - the merged mmvq half's owed card
   work, per its review.
4. The sm_61 (P40) CUDA build on the manager's CUDA 12.x host (CUDA 13 dropped sm_6x, docs/SETUP.md).
5. The merge with nc-speed-gdp-fused once both pieces land (REPORT §5.1: reconciling gdp_layer's window section
   and choosing which rollback record the fused window keeps) - the manager's call.