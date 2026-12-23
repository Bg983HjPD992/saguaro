# REVIEW-RESULT.md - rc2-merge-review (local agent review)

VERDICT: MERGE-WITH-NITS

Read-only review of `git diff 3c6a9281e3..HEAD` (3 commits: 584cd7148a item 1's test, 69c0094e4b item 4's test,
06aea9cf74 the report) against PLAN-rc2-merge-review.md and REPORT-rc2-merge-review.md. The range is test + report
only - no production code, no generated file (serve/qfn_engine.py not in the diff), nothing to change behaviour
with the feature off or on. Every check the report claims was re-run first-hand here (CPU only, no card touched);
all reproduce. Two nits, neither blocking.

## Findings by severity

### Nits (non-blocking)

1. models/nemochonk/tests/gdp_replay_tp_test.cpp:228 - no trailing newline at EOF (the file's last byte is `}`,
   not `\n`). Cosmetic; the tree's other test files end with a newline.
2. REPORT-rc2-merge-review.md:21 and :50-52 - the report says `cut_cols` is "only attn_output.weight"; under a TP
   group `ffn_down.weight` also goes through `cut_cols` (models/nemochonk/model/nc_model.cpp:817), and the
   type-refusal throw sits at nc_model.cpp:482-484, cited as 487-490. The substance is unchanged and in fact
   stronger than stated: the refusal is by type at bind, a named stop, never a silent cut - the disclosed
   limitation's scope is a shade wider than the report's open question 1 says. No action owed; noted so the
   manager's TP'd-UD-IQ2_XXS decision reads the real span.

### Verified, no fault (the report's claims, re-run first-hand)

- The survey: `git log --merges --first-parent 892914cdc..HEAD` is 13 merges; the remerge diffs re-read here -
  the code-bearing resolutions are exactly the three the report names (5473eb6de0's nc_model.cpp with the
  `gs.h /= L.tp` rewind fix at nc_model.cpp:1057, a89d74b996's host_loop.{hpp,cpp} + a glm_model.cpp comment,
  e18f32ea34's saguaro.py do_update); the other ten touch only docs/reports or nothing. f75d523b2c (item 2's
  intersection) carries no remerge conflict at all, matching the report's "clean via row_bytes" reading.
- Item 1's fix and its siblings: `gs.h /= L.tp` (nc_model.cpp:1057) is uniform because nc_tp_plan refuses a cut
  that is not whole (`g.h % tp != 0`, nc_tp_comm.hpp:96); the scratch plan books the whole heads
  (nc_scratch.hpp:42); nc_state.cpp's parts/windows/save/restore/park are all on the member's
  `gdp_elems_m`/`conv_elems_m`/`gdp_slot_bytes_m` (nc_state.cpp:33-34, 87, 91, 146); `replay_on()`'s fit check
  cancels `s.h` on both sides (per-head, nc_model.cpp:2083-2090); `replay_o` is booked at the whole layer's hv
  (nc_model.cpp:2095-2099 - over-booked, safe). The new test's structure is sound: it asserts the replay arm
  engaged and TP2 booked, runs both arms over one placement with two rollbacks, and compares every call's logits
  and every part's bytes; the revert negative check (20 of 22 calls differ) is recorded in 584cd7148a's message -
  not re-run here (a review does not edit code), but the pass on HEAD reproduces: 74 checks 0 failed.
- Item 2's arithmetic: `split()` is Q8_0-only by design (nc_model.cpp:537-538, `return nullptr` for any other
  type); `cut_rows` takes whole rows via `moe::row_bytes`; the booking rounds member shares up
  (nc_place.hpp:849-851); the EP pool's `up_e`/`down_e` come from the layer's real expert types via `row_bytes`
  (nc_model.cpp:895-896) and the cap is share x the layer's expert bytes (nc_experts.cpp:188-190). The branch's
  own tests pin this arithmetic and all re-ran green on the merged tree (below).
- Item 3's counters: `pos_tested`/`pos_ok` per offered draft and `rounds`/`acc_pos` per offered round book side
  by side with no double count (host_loop.cpp:536-554); the row resets whole at admit (`r = Row{}` then both
  counters re-sized, host_loop.cpp:226-228); `finish()` prints int-speed-a's per-position line
  ("accepted by position d:ok/tested", host_loop.cpp:625-628), `fail()` keeps dflash2's `done_line`
  (host_loop.cpp:658); `dtok`'s stride is `max(1, max_draft)` with no write at max_draft 0 (host_loop.cpp:413,
  454-457). host_loop_test and glm_draft_loop_test re-ran OK.
- Item 4's order: the refusal check runs before anything is built or changed and before the env move
  (saguaro.py:5180-5196 - refusal -> checkout back -> rc 1), then the rename table is derived once
  (saguaro.py:5198-5206), then the per-config migrations with the env move before the live-config pass; a config
  needing two of them at once gets no partial migration. The new test pins exactly that shape (rc 1, config
  byte-identical, no .bak, no "-> settings." line, the refusal named) and passes.
- No locks/threads/stdout hazard introduced (the diff is one single-threaded C++ test and one single-threaded
  Python test that patches say/ok/warn into lists); no paths outside the repo in the diff (the C++ test reads
  only the build's fixture dir via `fixture()`, the Python test only its tempfile install); no secrets; the new
  CMake target copies model_place_fake_test's pattern exactly and sits inside the CPU-only
  `if(NOT (MAYA_ENABLE_CUDA OR MAYA_ENABLE_HIP))` guard (models/nemochonk/CMakeLists.txt:346-373).

## Checks run here (CPU only, no card touched)

- The HIP syntax check, the harness's exact command: rc 0, "646/646 ... HIP compiles clean for gfx1201"
  (scratch/review-hip-syntax-check.out). Never deferred. No CUDA build owed: the plan names no CUDA target and
  the diff touches no CUDA/HIP source; the plan's build item ("only the targets you need, -j 8") was verified -
  scratch/build is up to date at HEAD (`ninja -n`: no work to do) and the needed targets were run from it.
- nemochonk_gdp_replay_tp_test 74 checks 0 failed (the new test; 22 calls, 2 rollbacks, 0 differing).
- nemochonk_gdp_replay_test 368 checks 0 failed; nemochonk_model_place_fake_test 809 checks 0 failed.
- nemochonk_moe_parity_test 11608 / nemochonk_moe_ggml_test 1173 / nemochonk_nc_ep_test 16 - 0 failed.
- host_loop_test OK (the done line carries the per-position figures); glm_draft_loop_test OK 99 checks.
- tools.test_update_cli 73 OK and the new test alone OK; tools.test_migrate_renamed_env 24 OK (the .venv python,
  as the report notes - the system python lacks jinja2 for the mock-server test, an environment gap).
- tools/review_lint.py on this file: OK.

## GPU work owed to the manager (none run here, correctly)

The report's list stands and is confirmed as the manager's: the Q3_K / IQ4_XS GPU paths and the device-side EP
pool under the new types (card build + parity/device tests), the card-side re-runs of the branches' GPU items
(the EP pair-combine A/B, the TP2 A/B at the cache sized, the dflash2 card measurements), the full suite on the
box, and the push. Nothing in this diff needs a card to review.

## Plan conformance

| PLAN item | status |
|---|---|
| Survey: `git show --remerge-diff` read for every merge on the first-parent line since 892914cdc | done (06aea9cf74; 13 merges, the three code-bearing ones re-verified here) |
| 1. nc-speed-ep x int-speed-a in nc_model.cpp: every int-speed-a line on the member's sizes; the rewind's siblings in nc_state.cpp, nc_place.hpp, nc_ep.hpp | done (584cd7148a: the new TP test + the report's sibling walk, each cited line re-checked here) |
| 2. nc-gl-quant-types x nc-speed-ep: split()'s block sizes, the booking, the EP pools | done (report; no remerge conflict at f75d523b2c, the row_bytes arithmetic re-read and the branch's own tests re-run green here) |
| 3. gl-dflash2-e2e x int-speed-a in host_loop.{hpp,cpp}: both draft counters, per-row reuse, the done/failure lines | done (report; host_loop_test + glm_draft_loop_test re-run OK here) |
| 4. Settings merges in saguaro.py's do_update + tools/settings_schema.py: the step order, a config needing two at once | done (69c0094e4b: the new test; the order re-read at saguaro.py:5180-5206) |
| A small card-free test per doubt, run | done for items 1 and 4 (584cd7148a, 69c0094e4b, both re-run green here); items 2 and 3 carry no doubt needing one (no conflict; pinned by the branch's own tests) - the report says so |
| Build only the targets needed, -j 8 | done (scratch/build; verified up to date at HEAD here) |
| REPORT in the merge / checked / finding / test shape; nothing fixed silently | done (06aea9cf74; the range's only code is the two tests - no fault was found, so none was fixed) |

Nothing the plan requires was left undone by the coder; no test was changed from answered to refused and no
assertion weakened (the two test additions are new cases, both passing). The push is the manager's job; the
local branch carries every commit.

Rules checked: none touched (plans/arch-next/SPEC-saguaro.md absent from this worktree; the diff is tests +
report, no wire or behaviour rule changes).