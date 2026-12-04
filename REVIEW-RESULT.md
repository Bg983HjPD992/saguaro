# REVIEW-RESULT - X7B: the GLM batched rows, fix round (grow window, ring clock, engaged/why-off lines)

**MERGE-WITH-NITS**

Reviewed `git diff 92393830a..HEAD` (commits `a17fde6d8` X7B.1, `4ad866e1f` X7B.3, `b69d71813` X7B.2 - landed
out of number order, disclosed in the report header - plus the report commit) against
`PLAN-x7b-glm-rows-fix.md` / `REPORT-x7b-glm-rows-fix.md`. No code edited; nothing committed but this file.
Nothing was run on a GPU here: the CPU test modules ran one at a time, and the three touched CUDA TUs plus
generate.cpp were **compiled, not run** (see Verified, last bullet - the toolkit the report says is missing
is on this box).

## Findings

### MEDIUM

1. **X7B.2 is the one change that is live with every rows switch off and is not rows-scoped at all.**
   `kv_ctl_ring` (src/core/glm_multi.cu:913-923) now skips the per-map `cudaMemcpy` when the backed slot count
   did not move - and `kv_ctl_ring` serves the *single-token* streamed path too (every `seq_grow` calls it,
   glm_multi.cu:886). The null-stream copies it skips were device-wide syncs, so a default `--kv-streaming`
   elastic run changes GPU work interleaving with the rows feature fully off. The values cannot change (only
   the cell's writer is `kv_ctl_ring`; the reset kernel keeps the cell - src/kernels/cuda/kv_stream.cu:185;
   a fresh `KvStream` starts `ctl_ring = -1` forcing the first say - src/core/glm_fast_state.hpp:1073; the
   non-streamed layout returns at `slots < 0` before the skip, glm_multi.cu:908). But the report's card matrix
   never tests this: the off-identical leg (§5.2) is the *default* config (no `--kv-streaming`) and the
   streamed pair (§5.4) compares against the X7B.1-only build, not against 92393830a. **Add to the manager
   list: OFF + `--kv-streaming` token-for-token against the 92393830a baseline.**

### LOW

2. **A failed ctl-copy is remembered as written.** src/core/glm_multi.cu:919-923 records `K->ctl_ring = v`
   without checking the `cudaMemcpy` results. Before the skip every grow re-said the value, so a lost copy
   self-healed on the next grow; now a later same-count call skips it. Synchronous H2D of 4 bytes fails only
   when the driver already died (the engine fails everywhere else) - noted, not blocking.
3. **`ctl_ring` is a plain `int32_t` written from a locked and an unlocked path.** `seq_grow` / `seq_release`
   write it under `el_mu_` (glm_multi.cu:852+886, 1013+1022); `kv_stream_reset_maps` re-says **without** the
   lock (src/core/glm_model.cu:1167), and `SAGUARO_GLM_MTPW_CREWS` puts part grows on worker threads
   (src/core/glm_mtp_rows.cu:485-498). The report's open question 4 covers the shape and I agree it is benign
   for the *new* variable: a skip can only fire on a value another writer's completed write already gave the
   cell, and a stale read costs at most one redundant write of the true value. The unlocked `reset_maps`
   racing `seq_release`'s lower say (a stale-higher cell written late) predates this diff and is not widened
   by it - but it is adjacent, and the same list should make `ctl_ring` atomic with the stat counters when
   anything ever reads them.
4. **The third why-off message is effectively dead code.** generate.cpp:2751 ("the rows' activation arenas
   are not set up") can only print when `!rows_ok()` on a single GPU - but `rows_alloc` failure fails the load
   (src/core/glm_multi.cu:1267), and `rows_ok` (include/maya/core/glm_model.hpp:1037) then always holds on a
   fast serve. Harmless belt-and-braces.
5. **The report's "uncompiled source" caveat is out of date - in the good direction.** "No CUDA toolkit here"
   is wrong on this box (`/usr/local/cuda-13.1/bin/nvcc`): all three touched TUs pass
   `nvcc -c -std=c++20 -arch=sm_75 -Iinclude -Isrc/core -Iref/upstream-llama.cpp` (outputs under `scratch/`),
   `GLM_VMM_HERE` active, and `g++ -fsyntax-only -std=c++20 -DMAYA_VERSION=...` generate.cpp is clean. The
   full cmake build and every card run stay the manager's (report §5.1 stands), but the three changed TUs are
   no longer "uncompiled".

### NITS / observations

6. `seq_grow_rows` gates the wide ask through `seq_can_grow`, which walks **every** split part (glm_multi.cu:
   970-989) while `seq_grow` backs only this part: a budget-tight part therefore also denies the window to the
   healthy ones. Conservative, coherent (a rows step moves every part's position together), just worth knowing
   when reading the §5.3 grow-window proof on a split.
7. The `engaged` line prints with the rows on regardless of `SAGUARO_GLM_ROWS_ELASTIC` (glm_rows.cu:233-236 -
   a process-wide function-local static, one line even with the crews on), and the why-off line prints on
   every GLM serve + fast path where the batched decode cannot engage, default configs included
   (generate.cpp:2741-2752). Both are stderr-only and once; the plan's question 3 asked exactly for this, so
   OFF-unchanged holds for tokens and the engine stdout protocol - it is the INFO-noise test (§5.8) that
   should watch them.
8. The plan's "then it goes to FUTURE-IMPROVEMENTS" is half done: `docs/PERF-LEDGER.md` and
   `logs/strata/FUTURE-IMPROVEMENTS.md` do not exist in this worktree (confirmed), the stated limit is carried
   by the CHANGELOG bullet and the report, and the placement is left to the manager - honestly flagged
   (report §6.1), not silently skipped.
9. `rows_elastic_setting()` / `rows_elastic_grow()` re-read the environment per grow (glm_rows.cu:87-100);
   matches the file's existing `split_rows_setting` style, negligible cost.

## Verified sound (each checked in source)

* **The grow rule.** `mtp_rows_grow_back` (include/maya/core/mtp_rows.hpp:101-105): never under-prices the
  step (`min(tokens, max_ctx)` floor), never passes the context, monotone in the window, `grow <= 0` = the
  X7.2 exact ask. The new tests (tests/core/mtp_rows_test.cpp:139-158) really exercise the rule - table rows
  plus a bounds/monotonicity sweep - and pass: the module rebuilt from the committed sources
  (`g++ -std=c++20 -Iinclude`) printed `all passed`.
* **The wide ask never refuses a step the exact ask could back** (src/core/glm_multi.cu:949-958): the window
  is taken only where `seq_can_grow` - the same `el_need_bytes` byte math as `seq_grow`'s own
  `el_backed_ + more > el_budget_` fallback (glm_multi.cu:859-865 vs 981-985) - says the budget pays *now*,
  and the exact-ask retry after `err.clear()` covers the race (a `seq_activate` between check and grow, a
  losing granule). Partial granule backing between the two attempts stays accounted in `r.backed` /
  `el_backed_` (the back loop, glm_multi.cu:868-884), so the retry cannot double-map or leak. The clamp uses
  `seq_max_ctx`, the same value `el_create` stamps into `Elastic::max_ctx` (glm_multi.cu:747 vs
  include/maya/core/glm_model.hpp:1018-1020), so `seq_grow`'s context check cannot fire on the window.
* **Rows-off stays unchanged**: `seq_grow_rows` is called from exactly three sites, all gated on
  `rows_elastic_setting()` (src/core/glm_rows.cu:287, src/core/glm_mtp_rows.cu:302, 1040), and
  `rows_elastic_grow()` is read nowhere else. The ring skip cannot fire without ring regions (`slots < 0`
  early return precedes it).
* **X7B.2's value invariant**: within one `KvStream`'s life `ctl[kKvCtlBacked]` has exactly one writer
  (`grep` over the tree: only glm_multi.cu:922 writes it); `kv_stream_reset` skips the cell
  (src/kernels/cuda/kv_stream.cu:185, the `i0 != kKvCtlBacked` guard); `map` / `ctl` / `n_slots` are fixed at
  `kv_stream_make` (src/core/glm_model.cu:1031-1050) and a fresh arena zeroes to 0 = whole ring while the new
  member starts at -1, forcing the first say; `seq_release` re-says the lower count under the lock
  (glm_multi.cu:1022). Same value written whenever it moves; a skip leaves exactly what was written.
* **X7B.3's coverage**: every rows path binds through `rows_bind` - plain `multi_rows` (glm_rows.cu:968),
  split `multi_issue_rows` (glm_rows.cu:1031), windows via `rows_bind_win` (glm_mtp_rows.cu:280) - so the
  engaged line is total; and the why-off condition (generate.cpp:2741-2752) mirrors the scheduler's real
  gates: `rows_ok()` at generate.cpp:4267, `split_rows > 0 && split_rows_ok()` at :4296, windows exempt via
  :4188/:4228 (`mtp_rows` at :2728), `split_next_` reachable (public, glm_model.hpp:471).
* **Plan's question 1 holds up**: the per-conversation drafts run only for a lone request -
  `only = gens.size() == 1 ? ...` gates both `decode_spec` branches (generate.cpp:4071-4073, 4118), which sit
  before the rows branch (:4267) - so the rows lose no drafting versus the off leg; and the grouping story is
  the header's own sentence (include/maya/core/split_groups.hpp:4, "ONE group leaves every GPU but one idle")
  with `SAGUARO_GLM_EVEN_GROUPS` defaulting off (generate.cpp:2948). The stated limit ("does not beat
  pipelined decode on the T4s") is what the plan allowed as the answer.
* **Locks / threads / lines**: no nested `el_mu_` acquire anywhere in the diff (`seq_backed` and
  `seq_can_grow` take no lock - the latter's lockless read is pre-existing and race-covered by the retry);
  the `engaged` static is one per process, exchanged atomically; every new line is a single `fprintf` to
  stderr with `\n`, no interleaving.
* **House rules**: `serve/qfn_engine.py` and the whole `serve/` tree untouched, no generator inputs changed,
  no generated-file drift; the 10 changed files are the four step commits + CHANGELOG + SETTINGS (the new row
  documented, `test_settings_doc` OK); no absolute paths or secrets in the diff (the only match is the venv
  python path quoted in the report); worktree clean, no stray paths touched.
* **CPU runs (one at a time, reproducing the report)**: `scratch/mtp_rows_test` - all passed;
  `tools/test_settings_doc.py` - OK (5); `tools/check_hip_compat.py` - pass (pre-existing `__has_include`
  SyntaxWarning); `tools/check_pre75.py` - pass, 167 sources.

## GPU list for the manager

Report §5 stands in full (1 full cmake build, 2 off-identical, 3 grow-window 16-vs-1, 4 streamed pair,
5 the 9070 why-off read, 6 the T4 retry with `SAGUARO_GLM_EVEN_GROUPS=1` x GROW 16-vs-0, 7 X7's standing list,
8 INFO-noise-once), **plus finding 1: an off-arm `--kv-streaming` x elastic greedy equality against
92393830a**, and - if any leg enables the crews - a watch on the `ctl_ring` race shape (finding 3).
