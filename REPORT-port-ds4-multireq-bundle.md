# REPORT-port-ds4-multireq-bundle - DeepSeek's lossless multi-request bundle, ported from Maya PR 1648

Branch `saguaro/q1-port-ds4-multireq-bundle`, base `39e2655b4f` (dev: 1.3.6-dev, on `saguaro/release/1.3.5`). The plan
(`PLAN-port-ds4-multireq-bundle.md`): port the applicable part of Project Maya PR 1648 (the DS4 lossless
multi-request bundle - upstream's figures 1.48-1.53x at 4-8 concurrent conversations with answers unchanged,
`REPORT-up-maya-1209.md` §2 item 2) into `src/ds4`, one commit per part, credit in NOTICE.md and the commit bodies,
behind `SAGUARO_*` switches default OFF, CPU tests and compile checks only, one CHANGELOG line under 1.3.6.

Nine commits, in order:

| commit | part | upstream | what |
|---|---|---|---|
| `e8e0938e25` | 1 | #1631 `6919b4f6f6` | the verify window and `--parallel` reach 32 rows and 32 conversations (`SAGUARO_DS4_WIN32`), 17 files |
| `b73a7279b1` | 2 | #1621 `aabc518ccb` | explicit `SAGUARO_DS4_BORROW=1` shrinks the borrowed prompt chunk instead of un-lending the device |
| `1a08868372` | 3 | #1622 `e9f9170311` | `SAGUARO_DS4_VRAM_MIN_A_LAYER=N`, a floor of VRAM experts per layer in the profile placement |
| `34a6a50cbe` | 4 | #1246a `af73bb0a22` | `SuffixDrafter::restart()`/`same()`: keep the suffix index when a request continues the saved history |
| `f33eb8706c` | 5 | #1246b `aa8bab83fd` | `SAGUARO_DS4_LK_REUSE` / `SAGUARO_DS4_LK_REUSE_CHECK`: the prompt lookup's index kept and extended across a slot's requests |
| `f198d8b265` | 6 | #1630 `c2b604ca8c` | `SAGUARO_DS4_TBO`: two micro-batches for a verify window on one GPU, 5 files, 611+/25- |
| `1b844f7b49` | 7 | #1646 `d7f1b5ab46` | `SAGUARO_DS4_MULTI_TBO`: a `--parallel` step's window split between the two TBO micro-batches |
| `cd90f15b0e` | 8 | #1643 `0092676850` | `SAGUARO_DS4_DSPARK_SAMPLE=1`: the `--parallel` rounds drafted from the sampler's own draw, 8 files, 595+/18- |
| `f0001ec562` | docs | - | NOTICE.md credit, CHANGELOG's 1.3.6 line, DIVERGENCE.md's DS4 item 17 (old item 17 renumbered 18) |

## 1. Selection - which of the 20 commits

The survey (`REPORT-up-maya-1209.md` §2 item 2, readable at `git show saguaro/q1-up-maya-1209:REPORT-up-maya-1209.md`)
triaged PR 1648's 20 commits and named as applicable: #1631, #1630/#1646, #1643, #1621, #1622, #1246, #1639
(CPU-lane quant parallel), #1623 (timing logs); N/A: the six helper-GPU PRs (#1339/#1632-#1636 - no lead+helper
shape in this tree), #1625 (Q8_0 TC GEMV, sm_80+), #1642 (AVX2 IQ1_S - no AVX2 on our hosts).

The PR's actual diff (`gh pr diff 1648 -R mw00/project-maya`, kept at `scratch/pr1648.diff` and as the eight
per-commit patches `scratch/pr1648/<hash>.patch`) carries exactly eight commits - the ones above minus #1639 and
#1623, which are not in the PR's diff (they belong to other closed PRs the survey's list folded in; #1642 likewise).
All eight were ported, in the order above (dependency order: #1246a before #1246b, #1630 before #1646, #1631's
`kWin` before the TBO parts that ride it).

Adaptations common to all eight (this tree has no p2p / multi-GPU fast path): upstream's p2p branches, `rh_lead`,
`part_link`, `acc_dump`, `away()` and `LOOKUP_TRUST` do not exist here and drop; the TBO gates add this tree's
`!ep_on` / `!g.ernie` conditions; upstream's `ds4_env` reads with its `MAYA_*` fallback, this tree's
`saguaro_env` / `maya::platform::env_switch_value` without; upstream's 16-row TBO ceiling is this tree's `kWin`, 32.

## 2. The switches, and whether output bits change

Every switch is `SAGUARO_DS4_*`, off by default (docs/SETTINGS.md rows at :699, :728, :815, :1015, :1055-1056,
:1058, :1060-1062, :1523). **With all off - the shipped default - nothing in this tree moves: the answers are the
same bits as before the port.** Per switch, when set:

- `SAGUARO_DS4_WIN32=1` (part 1): the verify window and `--parallel` reach 32 rows / 32 conversations (runtime caps
  `verify_max` 16 -> 32, `--parallel` 1..8 -> 1..32, serve's ds4 menu likewise; the dashboard's stepper stays at 8 -
  noted, not changed). Memory-only: the window's buffers are sized for 32 rows either way, a few tens of MB more
  pinned host memory and per-GPU scratch; a row's bits do not depend on its window's size. New
  `src/ds4/ds4_limits.hpp` (`kWin`=32, `kPicks`=8, `win32_on()`).
- `SAGUARO_DS4_BORROW=1` (part 2): where the prompt path lends the experts' room and that room is under twice the
  chunk's buffers, the device stays lent and the chunk shrinks to what the lent slots hold (or prompts run in
  windows where the tail holds none) instead of un-lending. Without it, or `=0`, behaviour unchanged. `SAGUARO_DS4_BORROW`
  was undocumented in SETTINGS.md before this port - the `--prefill-chunk` line (:1523) now names it.
- `SAGUARO_DS4_VRAM_MIN_A_LAYER=N` (part 3): every layer keeps at least N VRAM experts (its most-routed) before the
  profile's queue places the rest; a floor the room cannot hold is lowered until it can, and the log says the value
  used. Changes which experts sit in VRAM, so decode speed moves with it (SETTINGS :1015); the routing math is the
  same experts in the same order - bit-identity on a card is in the manager's list below. Upstream's `!away()` floor
  condition drops (no `away()` here); every layer of the group counts.
- `SAGUARO_DS4_LK_REUSE=1` (part 5, on part 4's `restart()`/`same()`): a slot's `SuffixDrafter` index is kept and
  extended when a request's history starts with the lane's entire saved one; an edit or a shorter history rebuilds.
  A kept index is the one a rebuild would build (`restart()`'s prefix check), so the proposals are the same - and
  `SAGUARO_DS4_LK_REUSE_CHECK=1` verifies that on every request (index + 64 proposals) and aborts on mismatch.
  Upstream's per-sequence ablation guard drops: this tree has abliteration loaded at start (`ds4_ablate.hpp`) but no
  per-sequence `abl_on`/`set_ablate`/`ablating()`.
- `SAGUARO_DS4_TBO=1` (part 6): a DSpark verify window of `SAGUARO_DS4_TBO_MIN_T` (5) to 32 rows runs as two
  micro-batches on two streams of the one GPU. One GPU, MXFP4 GGUF experts, one conversation, the asynchronous
  path; not with `HC_FUSE`, `EP`, ERNIE, `PROF`, the lane's window streaming, the dumps or sync decode. Reorders
  execution, not math; the mailbox ring holds 128 requests either way. Token-identity A/B is the manager's.
- `SAGUARO_DS4_MULTI_TBO=1` (part 7, needs `TBO` and `MULTI_ATTN`): lifts TBO's one-conversation condition for a
  `--parallel` step - the step's rows split between the two micro-batches at a conversation boundary (halves as
  even as the lengths allow, larger first on a tie; `MaSplit`/`ma_split` in `src/ds4/ds4_multi_attn.hpp`, CPU-tested).
- `SAGUARO_DS4_DSPARK_SAMPLE=1` (part 8): a sampled request's drafts are drawn from the drafter's distribution q
  through the request's own sampling chain instead of the drafter's argmax, and the verify keeps each draft with
  probability min(1, p/q), drawing from max(0, p-q) at the first it does not keep - every token still distributed as
  the model's own draw (the CPU chi-square test below is the gate; upstream: one conversation temperature 1, 72% ->
  82% kept, ~2% faster decode). It covers `--parallel` rounds: each sampled conversation draws through its own seed
  and counter (`Model::DraftChain`), a greedy or penalised conversation drafts the argmax as before. Upstream's
  wording kept in SETTINGS (:1058): "The `--parallel` case is not measured yet." The record (`DraftQRec`,
  `src/ds4/ds4_draft_q.hpp`) keeps a draft's q only through the same chain, position and ids, once
  (`verify_multi`'s `own` takes from it; the single-conversation path's `drafts_q`/`dq_*` record is untouched).

## 3. Verification (CPU tests + compile checks only - no GPU runs, per the plan)

Re-run on the final tree (`f0001ec562`), after the last code commit:

- `src/spec/suffix_drafter_test.cpp` - built `g++ -std=c++20 -O2 -Wall -Wextra -Werror`, **passed** ("suffix_drafter
  unit tests: OK"): part 4's restart block over both table regimes plus the existing blocks. Its `--bench` on this
  box (part 4's commit): reset + append of a context grown by a turn against `restart()` - 30K+300 tokens
  1.45 ms -> 0.035 ms, 150K 22.06 -> 0.160, 350K 58.07 -> 0.311, the kept index equal to the rebuilt one in every
  case.
- `tests/ds4_multi_attn_plan_test.cpp` - built `g++ -std=c++20 -O2 -Wall -Wextra -Werror`, **passed**
  ("ds4_multi_attn_plan_test: ok"): part 1's four 32-row cases and part 7's `ma_split` cases.
- `tests/ds4_dspark_sample_test.cpp` (new, part 8) - built `g++ -std=c++20 -O2 -Wall -Wextra -Werror`, **passed**
  ("ds4_dspark_sample_test: ok"): one row's output distributed as p exactly and by Monte Carlo for 15 cases (q at
  the request's temperature, at 0.7x/1.3x via `SAGUARO_DS4_DSPARK_QTEMP`, p cut by top_p, p == q, disjoint lists,
  one-token and 64-token lists, q a point at the draft, a draft q does not hold; worst cell 0.49 of its tolerance),
  a round of 3 drafts + the token after them chi-square over 4 sampling chains (e.g. T 1, top_p 1, q at T 1:
  chi-square 86.7 over 95 cells, limit 176.3), and the `DraftQRec` record test.
- `serve/test_models.py` - **69/69 OK** (`/opt/llm/saguaro/.venv/bin/python`): part 1's `--parallel` bound gating.
- Compile checks, all clean (`scratch/logs/final_checks.log`): `g++ -std=c++20 -fsyntax-only -Wall -Wextra` on
  `src/ds4/ds4_main.cpp` (the whole TU, the hpp's other includer); nvcc 13.1 `-arch=sm_75` on `src/ds4/ds4_model.cu`
  (`-DMAYA_VERSION='"0.1.27"'` - the build's define; without it the TU does not parse), `src/ds4/ds4_gguf.cu`,
  `src/kernels/cuda/exl3.cu` and `src/kernels/cuda/glm_fast.cu` (the two last with their pre-existing unused-function
  warnings only). Part 6 also checked `ds4_kernels.cu` and `ds4_peer_calibrate.cu` (`-DDS4_CUDA_PEER_AR=1` - the
  define its build uses; without it `ds4_peer_cuda_compat.cuh` leaves `hipStream_t` unmapped and the TU reports 48
  false errors - a trap for anyone re-checking it).

## 4. Disclosures

- **sm_61 and the HIP syntax check of the plan are not possible in this environment**: CUDA 13.1 only (sm_61 is gone
  from CUDA 13's arch list) and no ROCm. sm_75 done above; both carried for the manager.
- **CHANGELOG.md carries two `### Saguaro 1.3.6 (unreleased)` headings** (the second empty) - a pre-existing
  artifact; the new line went under the first, the duplicate left as found.
- The second `draft_multi` caller - the spec/benchmark "multi check" harness at `src/ds4/ds4_main.cpp:4651` - stays
  on the defaulted `nullptr` (argmax): upstream's PR wires only `serve()`, and the harness is not a serving path.
- Upstream's `sample_drafts` env hunk (a `ds4_env("DS4_DSPARK_SAMPLE")` fallback) is not ported: this tree already
  reads `SAGUARO_DS4_DSPARK_SAMPLE` directly (`src/ds4/ds4_model.cu:1685`). This is the whole of part 8's 1-line
  difference from upstream's diffstat (595+/18- here, 596+/19- upstream).
- Part 3's SETTINGS row drops upstream's `MAYA_DS4_RECENT_FIT` clause (this tree has no RECENT_FIT row or feature).
- Part 1 leaves the dashboard's `--parallel` stepper (`serve/web/models.js`) at 8: the UI change was not in the
  plan's scope; the engine accepts 1-32 with the switch.
- Unrelated background nvcc jobs from an earlier survey run were on this box during the compiles (not killed - the
  plan forbids pkill/pgrep); they only slowed the checks.
- The eight patches, the pre-patch upstream reference (`scratch/pr1648/upstream_ds4_model.cu`) and the commit
  messages (`scratch/commit_msg_*.txt`) are under `scratch/` (gitignored, untracked).

## 5. Left for the manager (GPU)

1. The full build + ctest on a card box; the GPU tests the parts name: `ds4_gguf_test`, `ds4_multi_attn_test`,
   `ds4_router_rows_test`, `ds4_pool_test`, `ds4_draft_placement_test` (the last two cover untouched headers -
   regression only).
2. **TBO on/off token-identity A/B** (`SAGUARO_DS4_TBO=1` vs off, greedy, one conversation): the tokens must be
   identical - TBO reorders execution, not math. Same for `SAGUARO_DS4_MULTI_TBO=1` on a `--parallel` step.
3. **`SAGUARO_DS4_LK_REUSE=1` with `SAGUARO_DS4_LK_REUSE_CHECK=1`** on a serve run with several requests per slot
   (continuations and edits): the engine's own per-request verifier; plus the speed A/B.
4. **`SAGUARO_DS4_DSPARK_SAMPLE=1` on/off A/B**: `--sampler-test N` (SETTINGS :1741) with the switch on and off,
   then a `--parallel` sampled run - upstream's "not measured yet" case; the drawn drafts must keep every token
   distributed as the model's own draw.
5. `SAGUARO_DS4_WIN32=1`: a 32-conversation `--parallel` run and a 17-32-row window run; the memory growth is
   expected (a few tens of MB).
6. `SAGUARO_DS4_VRAM_MIN_A_LAYER=N` and `SAGUARO_DS4_BORROW=1` on a tight-VRAM card: placement/speed A/B, and a
   spot check that the answers are unchanged.
7. sm_61 (P40) and HIP (RX 9070 XT) builds of the touched TUs, and the HIP syntax check the plan named.

Docs: NOTICE.md's credit paragraph (Project Maya PR 1648, James Zhao and the Project Maya contributors, MIT License
kept in LICENSE), the CHANGELOG's one line under Saguaro 1.3.6, and `docs/DIVERGENCE.md`'s DS4 item 17 all ride in
`f0001ec562`; `serve/qfn_engine.py` untouched; no attribution lines in any commit.
