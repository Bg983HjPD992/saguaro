# REPORT - X7B: the GLM batched rows, fix round (loses on 4x T4, never engaged on one 9070 XT)

Plan: `PLAN-x7b-glm-rows-fix.md`. Branch `saguaro/q1-x7b-glm-rows-fix`, base `92393830a` (the X7 review).
Commits: `a17fde6d8` X7B.1 (the grow window), `4ad866e1f` X7B.3 (the engaged / why-off lines), `b69d71813`
X7B.2 (the ring clock; it lands last - the run was interrupted once between the commits, the change set is
unchanged and `git diff 92393830a..HEAD` was checked against the pre-commit working tree: identical).
Nothing was run on a GPU; every command here was CPU-only. `docs/PERF-LEDGER.md` and
`logs/strata/FUTURE-IMPROVEMENTS.md` are still absent from this worktree (X7 open question 1 stands).

## 1. Why the rows path loses on the 4x T4 (the plan's question 1, hypothesis by hypothesis)

* **"Does it lose the per-conversation MTP drafting the live config uses?" - No.** The per-conversation
  drafts (`decode_spec` / `decode_spec_pipe`) run only when exactly one request is in flight
  (generate.cpp:4071-4073 / :4118 - the `only != nullptr` branches, which sit before the rows branch at
  :4267 in **both** legs). Solo legs confirm it: rows 17.9 vs off 17.4 - the spec path ran either way. At
  2+ chats neither leg drafts (off = `multi_issue`, on = the batched rows; windows only with
  `SAGUARO_GLM_MULTI_MTP`, which the rmtp leg added and lost *more*: quad 13.0). Nothing is lost versus
  the off leg - the A/B baseline drafts nothing either.
* **"The 1-position grows?" - Real, and fixed.** `ref/rows-engine-lines.txt`: "backed 1 more positions"
  every grow, 64 grows / 64 positions. Mechanism: on a budget-tight card `seq_grow` cannot fit its
  256-position step (glm_multi.cu `el_backed_ + more > el_budget_` -> `want = tokens`) and backs exactly
  what is asked - and the X7.2 rows asked exactly for their one position, so one VMM map ran every step
  for the whole conversation. Fixed by X7B.1 (the grow window, section 2). Host-side cost per grow is
  tens of microseconds against a ~100 ms step, so this alone does not price the T4 duo loss - **but under
  `--kv-streaming` each grow also copied `ctl[kKvCtlBacked]` to every DSA layer's map with a synchronous
  null-stream `cudaMemcpy`** (a device-wide sync between two pipelined steps, once a layer a step): the
  T4 leg was not streamed, the 9070 XT trial was. Fixed by X7B.2 (change-only clock, section 2).
* **"Host syncs per row?" - None found.** `rows_embed`, the split's hop copies and `multi_take` are all
  async/event-ordered; `kv_pin` is mutex bookkeeping that no-ops inside a granule; the per-step
  `wait_event` is the same shape the off path's `multi_take` has.
* **What the host code cannot explain - and the plan's "state the limit".** The loss pattern
  (solo even, duo **-55 %**, quad **-25 %**, quad+windows -48 %) has a scheduler half: the default greedy
  grouping puts every ready request into ONE group (`include/maya/core/split_groups.hpp` - its own header:
  "ONE group leaves every GPU but one idle at any moment"), so at 2 chats with `SAGUARO_GLM_SPLIT_ROWS=2`
  the step issues+drains as a unit and the split's cross-group pipelining is gone; at 4 chats two groups
  pipeline again and the loss shrinks. `SAGUARO_GLM_EVEN_GROUPS=1` (2 chats: two groups of one =
  pipelined; 4: two groups of two = pipelined and batched) was **not set** in the 12-03 A/B - the first
  knob to retry. Even so, quad lost ~25 % *with* pipeline depth 2: the multi-row kernels of a batched
  step on sm_75 (`mv_nt` at NT=2, the cooperative `hc_rows`, `kda_layers`, `rows_moe_grouped` /
  `moe_win_experts` - built and measured on Ada and newer; the upstream reference is 4x RTX 4000 Ada)
  look like the remaining cost, and that is not answerable from a CPU box. **Stated limit: the batched
  rows do not beat the pipelined per-conversation decode on the T4s; the feature goes to
  FUTURE-IMPROVEMENTS as "may win on other cards"** (file absent here - open question 1).

## 2. What changed

### X7B.1 (`a17fde6d8`) - the grow window (the plan's question 2: "back W positions at a time")

* `mtp_rows_grow_back(tokens, grow, max_ctx)` (include/maya/core/mtp_rows.hpp:95-106): the first position
  a rows grow should back through - `tokens` (the step's back-until rule) plus the window, capped at the
  context; `grow <= 0` asks exactly what the step writes (the X7.2 shape). Table checks + the bounds
  property (never under-prices the step, never passes the context, never shrinks with the window) in
  `tests/core/mtp_rows_test.cpp`.
* `SAGUARO_GLM_ROWS_ELASTIC_GROW` (glm_rows.cu:87-99, default 16, 0..4096; SETTINGS.md:133) - read only
  beside `SAGUARO_GLM_ROWS_ELASTIC`, so the off path is untouched.
* `seq_grow_rows` (glm_multi.cu:927-970) asks `mtp_rows_grow_back(...)` and takes the wide ask **only**
  where `seq_can_grow` - the same `el_need_bytes` budget math as `seq_grow`'s own fallback - says the
  budget pays for it *now*, with a retry at the exact ask if the window loses a budget race mid-call: a
  step the exact ask could back is never refused by the window. On a card with headroom `seq_grow` still
  steps 256 ahead as before; on a budget-tight card one grow now maps a window instead of one position.
  This is the plan's "the expected windows of up to 2W-2" for the plain rows leg too. The INFO-line
  comment now says what the counters are (per part - the X7 review's LOW nit 1).

### X7B.2 (`b69d71813`) - the streamed ring's clock, said only when it moved (no switch)

`kv_ctl_ring` is the only writer of `ctl[kKvCtlBacked]` (the reset kernel deliberately leaves the cell -
src/kernels/cuda/kv_stream.cu:181-185), so remembering what these maps were last given says whether the
copy can bring anything: `KvStream::ctl_ring` (src/core/glm_fast_state.hpp:1068-1073, `-1` before the
first word, forcing a fresh stream's first say) and the skip in glm_multi.cu:908-925. Values are
unchanged - the same count is written whenever it moves, and a same-count skip leaves exactly what was
written. Without it, every grow of the ring regions copied 4 bytes to every DSA layer's map over the null
stream, and the X7.2 exact-ask grew on every batched step: exactly the streamed stall this round chases.
The non-streamed case already returned before any copy (`slots < 0`), so T4 legs see no change from this.

### X7B.3 (`4ad866e1f`) - lines that settle whether the path ran (the plan's question 3)

* `rows_bind` prints once per process "glm rows: CUDA<d> the batched rows path engaged: N conversations
  in the first batched step" (glm_rows.cu:229-235). Every rows path binds through `rows_bind` - plain
  `multi_rows`, split `multi_issue_rows`, and the windows via `rows_bind_win` - so the line proves
  engagement whichever runs. Host-only, one relaxed atomic.
* generate.cpp:2736-2752 (serve, fast path, no windows): when the batched decode *cannot* engage, one
  start line says why - one sequence state (`--parallel 2..8` / `SAGUARO_GLM_SEQS` is what lets the
  running requests step together), or a split running with `SAGUARO_GLM_SPLIT_ROWS=0` (the row arenas on
  every part are the rows' only prerequisite besides the fast path).
* One CHANGELOG bullet for the round (1.2.9 draft, after the X7 bullet).

**Why off stays unchanged:** with `SAGUARO_GLM_ROWS_ELASTIC` unset `seq_grow_rows` is never called (the
X7.2 guard), the grow-window setting is never read, the ring-clock skip only skips writes of a value that
is already there, and the two INFO lines are stderr-only (the why-off line is gated on serve + fast path).

## 3. Why the rows "never engaged" on the 9070 XT (the plan's question 3)

Read every gate: nothing keys the rows on `--kv-streaming`, on a GPU vendor, or on anything else the
9070 setup changes. On one GPU with `--parallel 2..8` the scheduler's rows branch (generate.cpp:4267)
sits before the per-conversation branch and engages on its own for every step with 2+ requests pending;
`rows_ok()` fails only if the row arenas are missing, and a failed `rows_alloc` fails the load outright.
So "no rows line at all" reduces to two cases, and both are now answered by a line instead of by
guesswork: either the config ran with `SAGUARO_GLM_SEQS=1` (no `--parallel`) - then `multi` is false, the
scheduler never batched at all, and the new why-off line names exactly that; or the rows *did* run and
said nothing, because until X7B.3 no rows line printed unconditionally (the elastic line needs a grow -
a 32 GB card with budget headroom grows rarely or never - the hc line needs `SAGUARO_GLM_ROWS_BATCH`, the
attention line only prints with `SAGUARO_GLM_ROWS_ATTN` at the load). There is nothing to "make engage":
the path engages where the gates open; what was missing was the log that says which case you are in.

## 4. Tests run here (all CPU, one at a time, no GPU touched)

| check | result |
|---|---|
| `tests/core/mtp_rows_test.cpp` rebuilt from the committed sources (`g++ -std=c++20 -Iinclude`), run | **all passed** (the six new grow-window table rows + the bounds property included) |
| `/opt/llm/saguaro/.venv/bin/python tools/test_settings_doc.py` (after the SETTINGS row) | **OK**, 5 tests |
| `tools/check_hip_compat.py` | **pass** (its `SyntaxWarning` line is the pre-existing `__has_include` eval noted in the X7 review) |
| `tools/check_pre75.py` | **pass**, 167 sources |

Not reproducible here (no CUDA toolkit, per the X7 review): the `nvcc -c -arch=sm_75` TU compiles and
`g++ -fsyntax-only generate.cpp`. The new code's types were checked against the headers instead
(`seq_max_ctx` returns `int64_t`, glm_model.hpp:1018-1020; `split_next_` is a member the generate side
already touches, e.g. `model.last_tok_`; `seq_can_grow` is the existing const member). `scratch/` holds
only the ignored test binary and patch scratch (git-ignored, nothing committed from it). The full cmake
build and every nvcc compile stay on the manager's list.

## 5. GPU tests this work needs (left to the manager - nothing here ran a card)

1. Full cmake build (CUDA + AMD): the three touched GLM TUs were not even TU-compiled here - treat the
   source as uncompiled until this runs.
2. **OFF-bit-identical**: `SAGUARO_GLM_ROWS_ELASTIC` unset, default config, greedy prompts - token-for-
   token against the 92393830a baseline (all rows-path additions ride the switch or are stderr-only).
3. **Grow-window proof** (X7B.1): the 12-03 budget-tight rows leg (small `SAGUARO_GLM_ELASTIC_KV_GB`):
   the `glm rows elastic:` line must now report ~16 positions per grow (not 1) and the grows counter must
   climb ~16x slower; `SAGUARO_GLM_ROWS_ELASTIC_GROW=0` must reproduce the old 1-position pattern.
4. **Streamed pair** (X7B.2): `--kv-streaming` x elastic x rows, same leg: answers equal to the X7B.1-
   only build (the skip changes write counts, not values), clean resolves, and - on a tight budget - the
   duo timing versus the 12-03 numbers (the per-grow null-stream sync is what this buys back).
5. **9070 XT**: rerun the Maya-S-v2 `--kv-streaming` config exactly as 12-03 - read the why-off line (the
   expected answer: `--parallel` was not set), or the new engaged line. Then rerun with `--parallel 4` +
   the rows switch set: does RDNA3 take the batched step at all (hc line with `SAGUARO_GLM_ROWS_BATCH=1`).
6. **T4 retry** (the plan's headline): the 12-03 matrix again **with `SAGUARO_GLM_EVEN_GROUPS=1`** (the
   duo case is the tell - pipelining returns only if the groups split) x `SAGUARO_GLM_ROWS_ELASTIC=1`
   GROW 16-vs-0. If the rows still lose with both knobs right, the FUTURE-IMPROVEMENTS line is final for
   the T4s (open question 1) and the kernel repricing (profiling `mv_nt` NT=2 / `hc_rows` / the grouped
   MoE on sm_75) is the only road left - a card-side project, not a host fix.
7. X7's card list stands unchanged on top: the off-arm fault repro, `--kv-streaming` x windows x
   `SAGUARO_GLM_MULTI_MTP_DRAFT_ROWS` 1/0, shadow cache beside rows, `SAGUARO_GLM_MTPW_CREWS=1`, the HIP
   VMM run, the P40 smoke, and the greedy-equality pair for the ON arms.
8. INFO-noise check: both new lines said exactly once, in any config.

## 6. Open questions

1. `PERF-LEDGER.md` / `FUTURE-IMPROVEMENTS.md` are absent from this worktree (carried from X7): the
   "batched rows: loses on 4x T4 and (until the 9070 lines are read) never proven engaged on RDNA3 - may
   win on other cards" row belongs wherever those files live.
2. Should the rows/window legs default `EVEN_GROUPS` on? The duo pathology is inherent to the greedy
   rule and the rows are opt-in anyway - but grouping also drives the *window* legs and the multi bench,
   so it stayed an env knob for the manager's A/B (one retry away, section 5.6).
3. `SAGUARO_GLM_ROWS_ELASTIC` default-on when the rows are on: the X7.2 question stands, unchanged.
4. `KvStream::ctl_ring` is a plain `int32_t`, the same disclosed shape as the non-atomic stat counters:
   every writer runs on the host (seq_grow under `el_mu_`, reset/release on the scheduler thread); under
   `SAGUARO_GLM_MTPW_CREWS` a part's grows happen on that part's one worker. Worst-case benign: one extra
   4-byte write of the correct value. Make it atomic with the counters if anything ever reads either.
5. The rmtp leg (quad 13.0) says windows price worse than plain rows on the T4s; `SAGUARO_GLM_MTPW_CREWS=1`
   (parallel per-part enqueues) was never tried on that card - cheap switch for the retry list.
