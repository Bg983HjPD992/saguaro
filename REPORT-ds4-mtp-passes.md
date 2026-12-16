# REPORT-ds4-mtp-passes — QFN's batched MTP draft passes ported to DS4's DSpark (SAGUARO_DS4_MTP_PASSES, default off)

Per PLAN-ds4-mtp-passes.md (rank #6 of ./ref/REPORT-ds4-qfn-ideas.md). Worked off-card: no GPU, no engine run, no
CUDA/HIP test binary, no nvidia-smi; the one build was a CPU cmake configure + the new test target, the engine
change verified by host compile (no .cu file touched). The plan's named test (the pass-grouping CPU test) run one
at a time; the card A/B (1214 xs2 cap 32, 1/2/4 chats, off/on) is the manager's (§6, §7).

## 1. What the plan asked, and what the DS4 code read found

The plan: QFN drafts every decoding slot's window in shared passes instead of one drafter call per slot
(+0.2 % on 9070 XT); DS4 1214 now drafts with xs2 (12-15 card: +59 % at 1 chat, +26 % at 2, -5 % at 4 chats on
4x T4); the 2-4 chat loss is where batched passes should help — "the drafter rounds per slot are launch-bound".
Port QFN's pass design behind SAGUARO_DS4_MTP_PASSES (default off), verified tokens exact (verification
unchanged), a CPU test of the pass grouping, the startup line when active.

**DS4's DSpark round loop (the read the plan asks for).** The drafter is DeepSeek's DSpark block drafter
(`--dspark on`): each conversation drafts a block of `T = dspark_block_size = 5` rows (tools/ds4/pack_gguf.py's
`DSPARK_V41_FLASH`: block 5, noise 128799, markov rank 256) through `Model::draft()` (one conversation) or
`Model::draft_multi()` (n conversations' blocks in one pass, ds4_model.cu:20928-21148). The window is
`kWin = 16` rows (ds4_kernels.cuh:22) and `Model::verify_max()` returns it (ds4_model.cu:29568). The multi-
conversation draft gate is `Model::can_draft_multi` (ds4_model.cu:20934-20945): the n blocks fit one pass while
`n * T <= kWin` rows and `n * (T + 1) <= kWin + 2` token-ring ints (plus the per-conversation checks: a distinct
valid seq with its block's room in its context). With T = 5: **three conversations a pass** (15 rows, 18 ints),
four never (20 rows, 24 ints).

The serve loop's multi branch (ds4_main.cpp, the `need.size() > 1` arm) drafts a round thus (ds4_main.cpp:3575
before the change): **nd == 1** — the conversation drafts alone with `Model::draft()`; **nd > 1 fitting one pass**
— one `Model::draft_multi()`; **nd > 1 not fitting** — **no drafts at all** ("more drafters than one pass holds -
four with DSpark's block: a drafter pass each cost more than their drafts won, so a token of each"). That last
verdict is measured, not assumed: commit 1434096fa2 (2026-10-28) — "With four requests (DSpark's block of 5
rows: 20 > 16) each drafted in a pass of its own, and the four passes cost more than their drafts won: Maya-XS on
3 V100 x0.92 and on one V100 x0.89 of v1.1.35's plain token of each."

**Where the switch bites, per chat count** (the card plan's shape): at **1 chat** nd == 1 — the per-slot path,
the switch never engages (control). At **2-3 chats** the conversations fit one pass — `one_pass` runs
`draft_multi`, the switch never engages (control). At **4 chats** nd == 4 > 3 — today the round drafts nothing;
the switch gathers the four into **two balanced passes of two** (10 rows each), one `draft_multi` per pass, so
every drafting conversation's round drafts in a batched pass. The plan's "-5 % at 4 chats" is the round the
switch turns from zero drafts into two batched passes; the plan's "+26 % at 2 chats" round is already batched
(one pass) in this tree, so the switch leaves it untouched — the 2-chat lever, if any, is elsewhere (open
question 4). Note for the manager's record: the 12-15 figures were taken on the tree as it stands (the
no-drafts-at-four verdict is from October), so the -5 % there is the drafter's VRAM footprint at four chats
without the drafting benefit, not per-slot launches — this port is what makes four-chat drafting possible again,
in batched form (§8 question 1).

## 2. What changed, per step (the commits)

**Step 1 — `3774047150`: `src/ds4/ds4_mtp_passes.hpp` (new, 94 lines).** The port's host-side rules, pure (no
GPU, no environment read — the switch, the block's rows and the round's numbers are the caller's), mirroring
QFN's `ref/mtp_pass.hpp` rule for rule (§3):

- `mtp_passes_env(value)` — SAGUARO_DS4_MTP_PASSES=1 on, any other value or unset off (QFN's switch reading).
- `kMtpPassWin = 16` — the window's rows, the copy `ds4_win_shared.hpp` keeps the same way (`kWinSharedMaxTok`);
  a stale copy degrades safely (a pass the model then refuses drops to the plain token, it never mis-drafts).
- `MtpPassNo` + `mtp_pass_no(nd, per_pass)` — QFN's `mtp_pass_no`'s shape: `kMtpPassTooFew` (one conversation
  drafts alone on its own graphs — QFN's lone slot), `kMtpPassNoRoom` (a pass that cannot hold two blocks).
- `mtp_pass_group_size(T, win)` — `can_draft_multi`'s window rule at its largest: the most n with
  `n * T <= win` and `n * (T + 1) <= win + 2`; 0 when one block alone does not fit. (T = 5 → 3.)
- `MtpPassPlan` + `mtp_pass_plan(T, nd, win)` — the grouping: passes only where the shape rule says yes and
  `nd > per_pass` (the conversations do not already fit one pass — the model's own gate decides those); the
  passes are the **balanced contiguous split** into `ceil(nd / per_pass)` groups — the fewest passes carrying
  every drafting conversation (QFN's "one graph per draft step over all the participants' rows" at the window's
  bound; four conversations → {2, 2}, five → {3, 2}, seven → {3, 2, 2}, ten → {3, 3, 2, 2}). A size of one is
  never a pass (reachable only at per_pass == 2, an odd round of three or more): the wiring drops that
  conversation to the round's plain token rather than launch a drafter pass for one — 1434096fa2's measured
  verdict honoured, so the switch never introduces a per-slot launch.

**Step 2 — `30efb17b7a`: `tests/ds4_mtp_passes_test.cpp` (new, 191 lines) + `CMakeLists.txt`.** The plan's CPU
test of the pass grouping, registered beside `ds4_sfx_skip_test` under `MAYA_BUILD_TESTS` (header-only, no
library to link). It pins: the switch's reading; the per-pass size against `can_draft_multi`'s window rule (every
n up to it fits, the next does not — for every block shape T = 1..kWin and at a wider window); the shape rule;
the plan's shapes (the 4-chat round's two passes of two, five's three-and-two, seven's three-two-two, ten's
three-three-two-two, the rounds that fit one pass ungrouped, the 8-row block's two-and-one whose one drops);
the grouping's coverage and contiguity (every drafting conversation in exactly one pass, passes in the round's
order); and the invariants over every shape (sizes sum to the conversations, within the per-pass size, balanced,
the fewest passes; per_pass >= 3 never yields a pass of one).

**Step 3 — `796fe4004d`: `src/ds4/ds4_main.cpp` (the wiring, +52/-2).**

- The include (ds4_main.cpp:45) and the switch read (ds4_main.cpp:521) beside SAGUARO_DS4_SFX_SKIP's, the same
  static-init shape the sibling takes.
- The multi branch (ds4_main.cpp:3579-3610): when `nd > 1 && !one_pass && mtp_passes`, the plan is computed and
  its passes run — each pass pre-checked by the model's own `can_draft_multi` (a member the model refuses, e.g.
  a conversation near its context's end, drops that pass's conversations to the round's plain token, as the whole
  round's drafts drop today); each surviving pass runs `Model::draft_multi` over its contiguous slice of the
  round's drafting list (dsv/dys/dix), landing each conversation's drafts and confidences where the one-pass path
  lands them; a pass's own `draft_multi` failure ends the round as today's does (`cancel_all`). The switch off
  keeps the branch term for term (the plan default-constructs, the old `tried = 0` fallback runs — the two deleted
  lines are the replaced `if` header). The nd == 1 per-slot path, the one-pass path, the DS4_DRAFT_COST planning
  (dropped conversations count as one row each, the existing machinery), the stats and `--spec-eval`'s
  calibration split (its per-slot/one-pass comparison is its measurement) are untouched.
- The startup line (ds4_main.cpp:5678-5685): with the drafter loaded, one stderr line naming the switch and what
  it does; without one, a nothing-to-group line (the DS4_DRAFT_COST line's shape).

**Step 4 — `1770aa6d62`: `serve/env_switches.py` regenerated + the CHANGELOG bullet.** The generator
(`tools/gen_env_switch_table.py`) picks up the `saguaro_env("DS4_MTP_PASSES")` read — one name added,
SAGUARO_DS4_MTP_PASSES; `--check` rc 0. The CHANGELOG's 1.3.10 bullet: the opt-in, the mechanism, the exactness
story, the card A/B named as the manager's, default off.

No other file touched. `serve/qfn_engine.py` untouched (the rule moot — no engines/qfn change). No new lock, no
new thread: the branch runs on the serve loop's own round, single-threaded as the path it replaces.

## 3. QFN's code (the reference) — quoted, and how the port maps it

QFN is the reference (engines/qfn, Strata MIT — credited repo-wide in NOTICE.md); the plan's reference copy is
`ref/mtp_pass.hpp` / `ref/mtp_pass.cpp` (byte-identical to the engine's `engines/qfn/include/strata/core/
mtp_pass.hpp` / `engines/qfn/src/core/mtp_pass.cpp`).

**The design, QFN's own words** (ref/mtp_pass.hpp:6-16):

```cpp
// The per-slot path (MtpDrafter::draft_launch, generate.cpp's pm_verdict) gives every drafting slot its own
// round graph and one step graph per further draft, each a full-layer forward over that slot's rows: a round
// of S slots reads the draft layer's weights S times per draft step (the shape basalt's #2022 describes -
// "a 16-slot round spent most of its draft phase re-reading the same weights 16 times").  A pass round keeps
// every slot's window catch-up (its front's K/V appends) on the slot's own drafter, then runs the layer's
// REST for all slots' rows in one graph per draft step: the first draft from one pass over the seeded rows
// (each slot's accepted row's intermediates), each further draft from one pass over the rows the previous
// pass picked.  The kernels are the multi-row forms the window's T rows already run through (...) each row
// bitwise what the one-row call gives it - so the drafts, the probabilities and the K/V cells written are the
// per-slot path's.
```

**The rules** (ref/mtp_pass.hpp:33-36, 42-48, 73-80, 89-91):

```cpp
inline int mtp_pass_slot_steps(int max_t, int max_drafts, int64_t max_cells, int64_t cell) {
    const int64_t n = std::min<int64_t>(std::min<int64_t>(max_t - 1, max_drafts), max_cells - cell);
    return (int) std::max<int64_t>(0, n);
}
...
inline int mtp_pass_drafts(const int* bounds, int n, int n_drafts) {
    if (n < 2) return -1;
    const int d = std::min(bounds[0], n_drafts);
    for (int i = 1; i < n; ++i)
        if (std::min(bounds[i], n_drafts) != d) return -1;
    return d >= 1 ? d : -1;
}
...
enum MtpPassNo { kMtpPassYes = 0, kMtpPassTooFew, kMtpPassTooMany, kMtpPassMode };

inline int mtp_pass_no(int participants, int max_rows, int drafts) {
    if (participants < 2) return kMtpPassTooFew;
    if (participants > max_rows) return kMtpPassTooMany;
    if (drafts < 1) return kMtpPassBounds;
    return kMtpPassYes;
}
...
inline bool mtp_pass_gather(bool passes_on, bool runner_ok, bool runner_live) {
    return passes_on && runner_ok && !runner_live;
}
```

**The runner's round** (ref/mtp_pass.cpp:90-121, `round_drafts`): the count rule (mtp_pass_no), every
participant against the first (the same card, K/V format, attention window, none in a mode the passes do not
carry), the participants' chain bounds under the launch's cap, and `mtp_pass_drafts` — "A round whose slots' own
chain bounds differ ... is sent slot by slot instead (round_drafts), so its drafts stay the per-slot path's
exactly" (ref/mtp_pass.cpp:13-15). The round itself (ref/mtp_pass.cpp:123-226): every participant's window
catch-up on its own drafter (`draft_front`), then one graph per draft step over all the participants' rows
(`pass_seed`, `stage_records`, `launch_pass_at`), the graphs cached by the participants' order and bounded with
least-recently-used eviction, replayed under every participant's host gate.

**The engine's wiring** (engines/qfn/src/program/generate.cpp): the switch read (:7240-7243, `std::atoi(v) != 0`
— QFN reads any non-zero on; DS4's port takes its sibling SAGUARO_DS4_SFX_SKIP's `== 1` reading instead, the
tighter of the two), the setup with the slot drafters (:12472-12500, the fallback "the batch rounds' MTP drafts
run slot by slot instead" when setup fails — a default-off speed switch never stops a start), the gather gate at
the round's members (:18935, `mtp_pass_gather(mtp_passes_on, mtp_pass_ok, mtp_pass_runner.live())`), and the
startup line (:12497-12499).

**The mapping** (QFN's MTP chain shape → DS4's block shape):

| QFN (ref/mtp_pass.hpp/.cpp, generate.cpp) | DS4 port (ds4_mtp_passes.hpp, ds4_main.cpp) | why |
|---|---|---|
| a pass = one graph per draft step over all participants' rows (S rows, <= kAttnRowsMax) | a pass = one `Model::draft_multi` over the pass's conversations' blocks (n * T rows <= kWin) | DS4's block is T rows per conversation per round, not one chain row; the window's rows are the bound |
| `mtp_pass_no`: TooFew (< 2 participants), TooMany (> max_rows), Bounds (nothing to draft) | `mtp_pass_no`: TooFew (nd < 2 — one conversation drafts alone on its own graphs), NoRoom (per_pass < 2 — a pass that cannot hold two blocks) | DS4 has no TooMany-at-the-window case that grouping cannot fix — that case is what the switch exists for; NoRoom replaces it where no pass can ever hold two blocks |
| the row count against the attention's per-launch rows (max_rows) | `mtp_pass_group_size` = `can_draft_multi`'s window rule at its largest | the model's own gate stays the authority; the header mirrors it (the test pins the mirror for every T) |
| `mtp_pass_drafts`: bounds differ → the round goes slot by slot, drafts stay the per-slot path's | the balanced split carries every drafting conversation in a pass; a pass of one is never launched (its conversation drops to the plain token) | DS4's blocks are uniform (T rows each) — there is no per-conversation draft-count bound to differ; the per-slot launch is what 1434096fa2 measured as a loss, so the port never introduces one |
| `mtp_pass_gather`: switch on + runner set up + no round in flight | the wiring's gate: switch on + nd > 1 + the plan's passes (the model's per-conversation refusals stay `can_draft_multi`'s, per pass) | DS4's serve loop has no async runner (rounds are sequential) and no separate runner to set up — `draft_multi` is always available |
| the per-slot path keeps its drafts bitwise (the multi-row kernels are "each row bitwise what the one-row call gives it") | `draft_multi`'s own contract: "one conversation drafts exactly as before" (ds4_model.cu:20932-20933) | the port reuses the tree's batched drafter as the pass runner; no kernel is touched |
| the runner's setup failure → slot by slot, the start goes on (generate.cpp:12492-12495) | a pass the model refuses → its conversations drop to the plain token, the round goes on; a pass's own failure → `cancel_all`, as today | the same principle: a default-off speed switch never stops a start nor turns a bad member into a failed round |

What the port does **not** carry, and why: QFN's graph cache / host-gated replay / pass events (DS4's
`draft_multi` is an eager launch path, no captured graphs — the tree's own shape); QFN's per-slot mode refusals
(coupled sampling, the chain rule, the forcing graphs, the route-resident bias — DS4's multi drafting is
argmax-only by contract, "the drafter's argmax either way", ds4_main.cpp:3576); QFN's `mtp_pass_slot_steps` /
`mtp_pass_cell` / `mtp_pass_step_record` / `mtp_pass_pos_row` (the chain-step arithmetic — DS4's block has no
chain steps; the room cut happens host-side after the pass, the existing machinery's).

## 4. Exactness

- **Verification unchanged**: `verify_multi` / `verify` / `step_multi_spec` untouched — every token the engine
  commits is still the model's own draw judged at the verify window ("verify() keeps a draft the drafter did not
  draw with probability p(d) ... every token is still the model's own draw", ds4_main.cpp:425-426).
- **The drafts are the per-slot path's exactly**: a grouped pass runs `Model::draft_multi`, whose contract is
  "draft()'s drafts and confidences for each conversation ... one conversation drafts exactly as before"
  (ds4_model.hpp:383-386, ds4_model.cu:20932-20933). No kernel, no rounding, no launch order inside a pass
  changes.
- **Switch off: byte-identical.** The branch's off path is term for term today's (the plan default-constructs,
  the old fallback runs); the only delta is the side-effect-free plan read. The startup line prints only when
  the switch is on.
- **Switch on where it does not engage** (1-3 chats, nd <= per_pass, or a round fitting one pass): the same code
  paths run — the greedy answers are identical on vs off (the card plan's control arms check this).
- **Switch on where it engages** (4 chats): on vs off the committed tokens can differ — the switch gives
  conversations drafts the switch-off round did not draw (zero drafts today), and the verify keeps what it keeps.
  That coverage change is the feature, not an exactness break; the A/B measures it (§6). This is the same class
  as QFN's: the switch "moves speed only" within a round's shape, and the round's shape it changes (a four-chat
  round from no drafts to two batched passes) is exactly what the cards are asked to judge.

## 5. Tests run (CPU only, one at a time) and their results

The plan names one test module — the pass-grouping CPU test (`ds4_mtp_passes_test`). Run three ways, one at a
time:

1. Standalone: `g++ -std=c++20 -Wall -Wextra -O1 -o scratch/ds4_mtp_passes_test tests/ds4_mtp_passes_test.cpp`
   → rc 0, zero warnings; `./scratch/ds4_mtp_passes_test` → "ds4_mtp_passes_test: all passed", rc 0.
2. Through the build system: `cmake -S . -B scratch/build-cpu -DMAYA_BUILD_TESTS=ON -DMAYA_ENABLE_CUDA=OFF
   -DCMAKE_BUILD_TYPE=Release` → rc 0; `cmake --build scratch/build-cpu --target ds4_mtp_passes_test` → rc 0.
3. `ctest --test-dir scratch/build-cpu -R "^ds4_mtp_passes_test$" --output-on-failure` → **Test #73 Passed**,
   100 % tests passed out of 1.

Supporting checks (tools, not test modules):

- `g++ -fsyntax-only -std=c++20 -Wall -Wextra -Iinclude -Ithird_party/ggml -I/usr/local/cuda-13.1/include
  src/ds4/ds4_main.cpp` → rc 0, **zero diagnostics** (the file the build compiles with the host C++ compiler —
  maya-ds4's .cpp sources carry no target-level compile definitions; the only change to the engine is this file
  and the new header).
- `/opt/llm/saguaro/.venv/bin/python tools/gen_env_switch_table.py` → 1893 switches written, the one name added
  is SAGUARO_DS4_MTP_PASSES; `--check` → rc 0.
- **The full engine build was not run**: maya-ds4 needs MAYA_NATIVE_EXPERTS=ON's pinned llama.cpp
  (3cf03257f) fetched over the network (GIT_SHALLOW FALSE — a full clone), and no .cu/.cuh file is touched by
  this branch; the changed .cpp is verified as the sibling .cpp-only changes were (the mtp-passes-multicard
  branch's g++ -fsyntax-only precedent). The manager's first card arm includes the build (the standing sm_75
  precondition).

No GPU of any kind: no CUDA/HIP test binary, no engine run, no nvidia-smi. No other test module run (the plan
names one).

## 6. The card plan (the manager's): 1214 xs2 cap 32, 1/2/4 chats, off/on

Base: the 1214 xs2 install on the 4x T4 EP box (mangonel), arm B of the ds4-1214-xs2 report's plan
(`SAGUARO_DS4_DRAFT_VRAM=32`, `SAGUARO_DS4_DRAFT_COST=1`, `--dspark on`, the EP env and the full tuning set —
the config block quoted there, generated from the live 1214 config). The engine: this branch's maya-ds4 built
with the standing sm_75 precondition (nvcc, `--verbose`'s build id names the branch).

**Six runs, one server start per run** (`--parallel` and the drafter keys are read at start):

| run | `--parallel` | `SAGUARO_DS4_MTP_PASSES` | what it is |
|---|---|---|---|
| 1 | 1 | 0 / 1 | the solo control: nd == 1, the per-slot path — the switch never engages; greedy answers byte-identical on vs off |
| 2 | 2 | 0 / 1 | the one-pass control: two conversations fit one pass (10 rows) — the switch never engages; byte-identical |
| 3 | 4 | 0 | the measured arm's baseline: four drafting conversations fit no pass — the round drafts nothing today |
| 4 | 4 | 1 | the measured arm: two passes of two — every drafting conversation's round drafts |

Reads per run, from the engine's own log (the ds4-1214-xs2 report's §3.4 discipline):

- **the startup line** — run 4's start carries "SAGUARO_DS4_MTP_PASSES: a --parallel round with more drafting
  conversations than one DSpark drafter pass holds drafts them in grouped passes"; runs 1-2's starts carry it
  too (the switch is on) but engage nothing — the control's proof the line and the engagement are separate.
- **the draft stats at DONE** — the per-request "drafts N of M kept (DSpark ...)" split (ds4_main.cpp:2589):
  run 3's DSpark drafts are 0 by construction; run 4's are > 0 wherever four conversations decode together
  (the witness the passes ran — rounds with fewer than four drafting conversations are unchanged on both arms).
- **decode tok/s and acceptance** — the aggregate question: run 4 vs run 3 at P = 4 (the -5 % the plan's
  12-15 read carries is the figure to beat), runs 1-2 identical on both arms (the controls).
- **the greedy answers** — byte-compare run 1 and run 2's on vs off (the controls' exactness); run 4's answers
  may differ from run 3's (the coverage change is the feature — no byte-equality expectation there, the
  verification-exactness is structural, §4).

Optional arms if the measured one lands: P = 3 (a control — three fit one pass, the switch idle), P = 5-8 (the
{3, 2} / {3, 3, 2, 2} / {3, 3, 3, 2} pass shapes), and the cap cross (cap 16 vs 32) if the lead's room-bound
line fires at four chats' drafting. The ship gate stays QFN's: default off until the cards measure it.

## 7. GPU tests owed to the manager (none run here)

1. The build: this branch's maya-ds4 (nvcc sm_75, MAYA_NATIVE_EXPERTS=ON, the pinned llama.cpp fetched) — the
   standing precondition; the six runs of §6 ride it.
2. §6's six runs (1/2/4 chats × off/on, one start per run) with the reads above.
3. The controls' byte-equality (P = 1, 2 on vs off) — the switch's "never engages where it should not" claim on
   the real engine.
4. A smoke of the refused-member path if convenient: a four-chat run where one conversation sits near its
   context's end (its pass drops to plain tokens, the other pass drafts, the round goes on) — the wiring's
   can_draft_multi pre-check.
5. QFN's own pending four-arm A/B (SAGUARO_SFX_SKIP × SAGUARO_MTP_DRAFT_PASSES, the CHANGELOG's) is untouched
   by this branch and still owed separately.

## 8. Open questions

1. **The 12-15 -5 %'s attribution.** The plan reads it as per-slot drafter rounds being launch-bound; the tree
   since 2026-10-28 (1434096fa2) drafts nothing at four chats, so on the current build the figure is the
   drafter's VRAM footprint without the drafting benefit. The P = 4 arm answers which reading the machine
   supports: if run 4 beats run 3, the batched passes recover the loss; if not, the drafter's footprint is the
   whole story and the switch stays off.
2. **The pass-of-one drop vs a per-slot leftover.** Four conversations with three a pass could also be {3, 1}
   with the one drafting per-slot (QFN's lone slot drafts alone on its own graphs). The port drops it instead —
   1434096fa2 measured per-slot drafter passes at four conversations as a loss (x0.92 / x0.89 on V100), and the
   balanced {2, 2} carries every conversation without a per-slot launch. If the manager wants the {3, 1}+per-slot
   variant measured, it is a one-rule change in `mtp_pass_plan` (greedy split + a per-slot leftover leg in the
   wiring); the test pins whichever rule ships.
3. **The kMtpPassWin copy.** The header carries the window's rows as its own constant (the ds4_win_shared.hpp
   precedent). If kWin ever moves, a stale copy mis-groups (safe: the model's gate refuses the oversized pass,
   it drops to plain tokens) — a static_assert against kWin is owed if the header ever gains a CUDA-free view of
   it; today the test pins the arithmetic, not the constant's identity.
4. **The 2-chat lever.** The plan's +26 % at 2 chats round is already one batched pass in this tree; the switch
   does not engage there. Whatever shrinks the 1→2 chat gap (the drafter's per-round cost at two conversations,
   the verify window's share at P = 2 — share 8 rows, the block's 5 drafts fit) is a different lever; noted so
   the manager does not read the P = 2 arm as the switch's failure.
5. **The static-init read.** `mtp_passes` is read at static-init, the shape SAGUARO_DS4_SFX_SKIP takes (the
   int-1310 review's nit: a future arch-tables member of that name would not reach the gate). The arch tables
   are empty today; if DS4_MTP_PASSES ever joins one, the read moves into main() with the line.
6. **The four-chat acceptance under the share cap.** At P = 4 the verify window's share is 4 rows per
   conversation (verify_max 16 / 4), so each drafted block's 5 drafts cut to 3 at the round's cut — the
   acceptance readout (run 4 vs 3) carries whether two passes of two draft profitably under that cap; a wider
   verify window at P = 4 (the kVerifyWideMaxT class, if DS4 ever carries one) is a separate question.

## 9. Run notes

- **What changed**: five commits on `saguaro/q1-ds4-mtp-passes` (steps 1-4 above + this report): the new header
  (94 lines), the new test (191 lines) + its CMake registration (5 lines), the wiring + startup line (+52/-2 in
  ds4_main.cpp), the regenerated env_switches.py (1 name) + the CHANGELOG bullet (12 lines), and this report
  (force-added past the shared info/exclude that names REPORT-*.md, the house way). +355/-2 over the five files
  before the report.
- **Files**: `src/ds4/ds4_mtp_passes.hpp` (new), `tests/ds4_mtp_passes_test.cpp` (new), `CMakeLists.txt`,
  `src/ds4/ds4_main.cpp`, `serve/env_switches.py` (generated), `CHANGELOG.md`, `REPORT-ds4-mtp-passes.md`.
  Read for the port: `src/ds4/{ds4_main,ds4_model}.cu*`, `src/ds4/ds4_kernels.cuh`, `src/ds4/ds4_win_shared.hpp`,
  `src/ds4/ds4_sfx_skip.hpp`, `tests/ds4_sfx_skip_test.cpp`, `tools/ds4/pack_gguf.py`, `tools/gen_env_switch_table.py`,
  `tools/test_repeatable_switches.py` (scans engines/qfn only — a DS4 switch needs no classification there),
  `ref/mtp_pass.hpp`, `ref/mtp_pass.cpp`, `ref/REPORT-ds4-qfn-ideas.md`, `engines/qfn/src/program/generate.cpp`,
  `engines/qfn/include/strata/core/mtp_pass.hpp`, the ds4-1214-xs2 branch's report (git history) for the card
  plan's base config, and the CHANGELOG's 1.3.10 section.
- **Tests run**: the plan's one module, three ways (§5), rc 0 each; the two tool checks (§5). No other test
  module run. No GPU, no engine, no nvidia-smi; the card plan and the GPU list are §6-§7.
- **Constraints honoured**: stayed inside the worktree (one disclosed read: the worktree's own git common dir's
  info/exclude, via one grep — the sibling reviews' disclosed practice); relative paths only; no `cd`, no
  `git stash`, no sub-agents, no `git add -A` (named paths only); no questions asked; scratch/ (the test binary,
  the build tree, the logs) gitignored and uncommitted; PLAN-ds4-mtp-passes.md and ref/ stay untracked; no
  attribution lines; serve/qfn_engine.py untouched.
