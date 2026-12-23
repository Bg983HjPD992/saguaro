# REPORT-rc2-merge-review

REVIEW ONLY, per PLAN-rc2-merge-review.md: the hand-resolved merges in saguaro/q1-rc2 since 892914cdc. No code
changed in the merges; tests were added where a doubt needed pinning. Base: 3c6a9281e3 (the tip at the start of
the review); this review's commits: 584cd7148a (item 1's test), 69c0094e4b (item 4's test), this report.

## The survey: every merge's remerge diff

`git log --merges --first-parent 892914cdc..HEAD` - 13 merges; `git show --remerge-diff <merge>` read for each
(scratch/remerge-survery.txt). Code-bearing conflict resolutions: three merges - 5473eb6de0 (nc-speed-ep,
nc_model.cpp), a89d74b996 (gl-dflash2-e2e, host_loop.{hpp,cpp} + a glm_model.cpp comment), e18f32ea34
(update-env-migrate, saguaro.py's do_update). The other ten touched only reports/docs (deletions) or nothing:
dc9d4cf977, 442342cb74, 7364026075, 218c0b7e4b, ede673f4c7, 3c6a9281e3, af50cb8f59, f75d523b2c, 7dad275398,
b5fc6f6276 - verified no code line in any of their remerge diffs.

## The four intersections the plan names

| merge | checked | finding | test |
|---|---|---|---|
| 5473eb6de0 nc-speed-ep x int-speed-a | the rewind in begin() and every int-speed-a line's sibling: fused prep/step, replay staging, out-norm, mat-vec, replay_o, the window's save/restore/park, nc_state.cpp, nc_place.hpp, nc_ep.hpp | no fault. The merge's fix is right: `gs.h /= L.tp` (nc_model.cpp:1057) matches every member's `heads_local` because nc_tp_plan refuses a cut that is not whole (nc_tp_comm.hpp:96); the staged-input strides and the gdp_step shape agree with the writer (gdp_layer's member `ge/ce/slot`, nc_model.cpp:1139, 1245-1257); replay_o is booked at the WHOLE layer's hv and written at the member's (nc_model.cpp:2095 - over-booked, safe); the scratch plan books the whole heads (nc_scratch.hpp:42); nc_state.cpp's parts/windows/save/restore/park are all on `gdp_elems_m`/`conv_elems_m`/`gdp_slot_bytes_m`; `replay_on()`'s fit check cancels `s.h` on both sides (per-head, nc_model.cpp:2088); the MTP block stays whole on rank 0 | new `nemochonk_gdp_replay_tp_test` (gpu::fake, tp-stages TP2): the replay arm and the snapshot arm over one placement, every call's logits and parts bit for bit - 74 checks 0 failed. Negative check: the fix reverted, 20 of 22 calls differ; restored, 0 differ |
| f75d523b2c nc-gl-quant-types x nc-speed-ep | `split()` (the pair-split lambda), `cut_rows`/`cut_cols` (the TP cuts), the booking (nc_place.hpp's tensor_bytes / stage_need), the expert-parallel pools (nc_experts.cpp's up_e/down_e/cap) | no fault. `split()` is Q8_0-only by design - any other type returns nullptr and the block runs whole on the card's own rows (nc_model.cpp:537-538), so no block-size arithmetic there; `cut_rows` takes rows whole (blocks live inside a row) via `moe::row_bytes`, correct for Q3_K (110 B/256) and IQ4_XS (136 B/256) - ggml's own sizes, cross-checked by the branch's moe_parity_test (sizeof) and moe_ggml_test (ggml_row_size); `cut_cols` (only attn_output.weight) refuses a type without a host gather BY NAME (nc_model.cpp:487-490) - an IQ4_XS attn_output under TP stops at bind, disclosed limitation, not silent; the booking prices every tensor through `tensor_bytes`/`row_bytes` (type-correct) and rounds member shares UP (nc_place.hpp:849-851); the EP pool's `up_e`/`down_e` come from the layer's real expert types via `row_bytes` (nc_model.cpp:895-896) and the cap is share x the layer's expert bytes (nc_experts.cpp:188-190) | none needed: the intersection is the row_bytes arithmetic the branch's own tests pin. Run on the merged tree: nemochonk_moe_parity_test 11608 checks 0 failed, nemochonk_moe_ggml_test 1173 checks 0 failed, nemochonk_nc_ep_test 16 checks 0 failed |
| a89d74b996 gl-dflash2-e2e x int-speed-a | host_loop.{hpp,cpp}: both draft counters, the row's reset at reuse, the done / failure lines | no fault. Both counters book side by side and agree (host_loop.cpp:536-554: pos_tested/pos_ok per offered draft; rounds/acc_pos per offered round - one counts tested/ok per position, the other rounds accepting >= i+1; no double count); the row resets whole at admit (`r = Row{}`, host_loop.cpp:226, then pos_ok/pos_tested re-sized to max_draft - no stale telemetry across slot reuse); the merged `finish()` prints int-speed-a's line, which carries the same per-position figures ("accepted by position d:ok/tested") and is what tools/card_tests/draft_measure.py parses - dflash2's `done_line` call there was dropped by the resolution, its information subsumed, no consumer of its stderr shape exists (the tests check the engine-wide LoopStats, host_main.cpp's ended line carries them too); `fail()` keeps dflash2's done_line exactly as the dflash2 side had it; `dtok`'s stride matches `max(1, max_draft)` when drafts can be offered and no write happens at max_draft 0 (host_loop.cpp:413, 456) | host_loop_test OK (the done line with the per-position figures), glm_draft_loop_test OK 99 checks (the acceptance per position booked, drafted == plain) |
| e18f32ea34 (+ ede673f4c7, b5fc6f6276, the mac-settings-honest lane) settings merges | saguaro.py's do_update step order, tools/settings_schema.py | no fault. The order is the safe one: the refusal check runs before anything is built or changed and before the env move (saguaro.py:5180-5196 - a refused config stops the update, the checkout goes back, NOTHING is migrated), then the rename table is derived once (saguaro.py:5198-5206), then the per-config migrations with the env move before the live-config pass (the comment's reason holds: the live pass's unknown-key report would otherwise carry them twice). A config that needs two of them at once (a refused settings block + a renamed env switch) gets no partial migration - the manager fixes the block, re-runs, the move lands then. The e18f32ea34 conflict resolution kept both sides (refusal block + the table derivation); tools/settings_schema.py had no conflict in the range (the kl-settings-file lane merged clean at b5fc6f6276) | new `test_a_refused_config_is_not_migrated_before_the_manager_fixes_it` in tools/test_update_cli.py: rc 1, the config byte-identical (no move, no .bak, no move line), the refusal named. tools.test_update_cli 73 OK, tools.test_migrate_renamed_env 24 OK |

## Checks run (CPU only, no card touched)

- Build: fresh CPU configure + `cmake --build -j 8` of the targets needed (scratch/build; logs
  scratch/cmake-configure.out, scratch/build-*.out), all rc 0.
- nemochonk_gdp_replay_test 368 checks 0 failed (the pre-existing single-card identity, re-run).
- nemochonk_model_place_fake_test 809 checks 0 failed (the merge's own headline, re-run; its tp-stages run
  exercises the replay arm's rollback under TP, greedy-identical).
- nemochonk_gdp_replay_tp_test 74 checks 0 failed (new; the negative check above).
- nemochonk_moe_parity_test 11608 / nemochonk_moe_ggml_test 1173 / nemochonk_nc_ep_test 16 - 0 failed.
- host_loop_test OK; glm_draft_loop_test OK (99 checks; needed the glimmer fixtures generated first).
- tools.test_migrate_renamed_env 24 OK; tools.test_update_cli 73 OK (the .venv python - the system python
  lacks jinja2 for the mock-server test, an environment gap, not a repo fault).
- The HIP syntax check, the harness's exact command: rc 0, "646/646 ... HIP compiles clean for gfx1201"
  (scratch/hip-syntax-check.out). Never deferred.

## GPU work owed to the manager (none run here)

- The Q3_K / IQ4_XS GPU paths (moe_gpu.cu's +126 lines from nc-gl-quant-types) and the device-side EP pool
  under the new types - the card build + the parity/device tests.
- The card-side re-runs of the branches' own GPU items (the EP pair-combine A/B, the TP2 A/B at the cache
  sized, the dflash2 card measurements) - each branch's report lists them; the merge changed no kernel.
- The full suite on the box and the push.

## Open questions (the manager's calls, none blocking)

1. UD-IQ2_XXS's IQ4_XS dense tensors under a TP group: `cut_cols` refuses attn_output.weight by name at
   bind (nc_model.cpp:487-490) - correct behaviour today (a named stop, no silent cut), but a host gather
   for the K-quants/IQ4_XS column cut is the known gap if a TP'd UD-IQ2_XXS run is ever wanted.
2. The fail()/finish() line asymmetry: finish() prints int-speed-a's draft-measure line, fail() prints
   dflash2's done_line - each exactly as its own branch had it, each consumer served (draft_measure.py
   parses finish()'s). One format for both would be a nicety, not a fix.
3. `row_bytes` documents "n a multiple of the format's block" and truncates otherwise; every published
   Q3_K/IQ4_XS shape honours it (latent 768, ffn 4096 - multiples of 256). A guard at load would turn a
   future malformed file into a named stop instead of a silent mis-size - a branch-side nicety, not a
   merge fault.

## Rules

No GPU/engine/nvidia-smi run; the toolchain paths appear only as the harness's HIP arguments. No path outside
the worktree read/listed/written (the .venv python ran the two Python test modules, as the brief names it).
scratch/ for every log and the build dir. Relative paths only; no cd, no git stash, no pkill -f/pgrep -f; no
sub-agents; no questions asked; tests run one at a time; no Co-Authored-By / Claude-Session / Assisted-by
lines; named-path `git add` per commit (never -A); serve/qfn_engine.py untouched; nothing pushed.