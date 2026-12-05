# REPORT - i3-setup-all-gpus (issue #4)

Base: saguaro/dev @ 43e74dacf (release/1.3.0). Branch: saguaro/q1-i3-setup-all-gpus.
Commit: 5a506a100 "setup: Qwen4's GPUs are picked by Qwen4's own fit, not QFN's (issue #4) ..." (+ this report's commit).

## What the plan asked (PLAN-i3-setup-all-gpus.md, issue #4)

On 1.2.13 `./saguaro.sh --setup --yes` on the tester's 2x Tesla P40 box (no P2P) picked GPU 0 only for Qwen4,
while `--gpus 0,1` gave the split. The plan: make `--yes` take every suitable GPU the model's fit uses best (the
same choice the interactive default shows), for every family, and say which. Tests with fake 2-GPU and 4-GPU PCs.
Owner rules: no legacy switches; QFN is the reference; no GPU runs; commit per step; tests green
(tools/test_setup_*.py, the serve tests touched - none here); no attribution lines.

## The root cause

`choose_gpus` (saguaro.py) routed both `qfn` and `qwen4` to `choose_qfn_gpus`, which asks `QF.best_gpus`
(tools/qfn_fit.py:406): one card of 20 GB or more alone - "no split over the bus" (tools/qfn_fit.py:418). The
Tesla P40 is 24 GB, so the reporter's pair resolved to GPU 0 only, and `--yes` (and the interactive default)
kept it. Qwen4's own fit says the opposite: `Q4F.best_cards` / `Q4F.moe_cards` (tools/qwen4_fit.py) take every
card of a matching box, up to `QF.MAX_GROUP` (4) - measured on 4x Tesla T4 with clocks locked, UD-Q4_K_XL:
1 card 33.3 / 54.6 tok/s solo / two chats, 2 cards 46.1 / 81.0, 4 cards 47.8 / 83.7 (more cards never lost);
mixed cards run the fewest that hold the experts (the config writer narrows and says which).

## What changed

saguaro.py (the only production file; serve/qfn_engine.py and every engine untouched):

- `choose_gpus`'s dispatch split (saguaro.py:1987): `qfn` still goes to `choose_qfn_gpus` (the reference,
  untouched), a new `qwen4` branch goes to `choose_qwen4_gpus` (saguaro.py:2074).
- `choose_qwen4_gpus(a, usable)`: `best = Q4F.best_cards(usable, QF.MAX_GROUP)` (card_rank: VRAM, then compute
  capability, then bandwidth; ties keep the PC's order). Asked when the PC has more than one usable card, with
  the choices [best, best[:1]] - the whole set first, "(recommended)", the default 0; the best card alone is the
  other choice. `--yes` / `--check` take the default, so the answer without a question is exactly what a default
  keypress shows. One usable card: no question. Named `--gpu` / `--gpus` still win, past the picker (the
  pre-existing `QF.MAX_GROUP` refusal for qfn/qwen4 applies).
- "Say which": `check_pc`'s standing line (saguaro.py:2216) now tells the truth for Qwen4 -
  `using GPU 0 (Tesla P40, 24 GB) + GPU 1 (Tesla P40, 24 GB): the model's layers are split across the 2`.
- No behaviour change for any other family - the audit below pins that: the generic picker (GLM, DeepSeek,
  MiniMax, Hy4, Ling) already took every suitable card, best first; QFN keeps its own fit; Inkling 2 Mini keeps
  `ik2_fit.layout`'s (one where the largest holds every expert, else two); MiniMax and Hy4 still refuse the
  Pascal box (their 7.0 gate). docs/MODELS.md:413 already described what the code now does ("The setup puts it
  on every card of a box of matching cards"), so no doc edit was owed.

Tests:

- tools/test_setup_all_gpus.py (new): the plan's fake PCs - 2x Tesla P40 (Pascal 6.1, 24 GB, the issue's box)
  and 4x Tesla T4 (sm_75, 15 GB, the measured kind). For every family: the `--yes` pick == the interactive
  default == the fit's best (the audit table pins each: GLM/DeepSeek/Ling/Qwen4 [0, 1] and [0, 1, 2, 3]; QFN
  [0] and [0, 1, 2, 3]; Inkling [0] and [0, 1]; MiniMax/Hy4 refused on the Pascal box, all four on the T4s),
  and where the picker asks, option 1 is the fit's best, "(recommended)", the default. `check_pc` end to end
  (fake cards, the PC tools mocked, no GPU): on the issue's box Qwen4's config cards are [0, 1] and the
  "using GPU 0 ... + GPU 1 ..." line is said; GLM on the T4 box names all four the same way.
- tools/test_setup_qwen4.py: new `Qwen4Gpus` class - 7 picker tests (2x P40 splits; 4x T4 all together; six
  cards cap at `QF.MAX_GROUP`; mixed cards every suitable one best-first; one card asks nothing; `--yes` takes
  the recommended default and the other choice is unmarked; named `--gpu`/`--gpus` still win, past the reach
  refused) - and `Setup.test_two_p40s_picker_feeds_the_split`, the chain the issue is about: picker -> config
  writer, `"gpu": [0, 1]`, `--split-gpus 2`, "Qwen4-35B-A3B on 2 GPUs".
- tools/test_setup_qfn.py: `QfnGpus.test_two_p40s_keep_qfn_s_own_fit` - QFN keeps `best_gpus`'s
  one-big-card-alone answer on the issue's box and asks nothing (the reference untouched; the pin that keeps
  Qwen4 from borrowing the rule back).

## Files

- saguaro.py (modified)
- tools/test_setup_all_gpus.py (new)
- tools/test_setup_qwen4.py (modified)
- tools/test_setup_qfn.py (modified)
- REPORT-i3-setup-all-gpus.md (this file)

## Tests run (CPU-only, one module at a time, venv python)

- tools.test_setup_all_gpus: 4 OK (new).
- tools.test_setup_qwen4: 105 OK (the base's 97 + the 8 above).
- tools.test_setup_qfn: 170 OK, 1 skipped (the base's 169 + 1; the skip pre-existing).
- The plan's gate tools/test_setup_*.py, each module separately:
  - test_setup_amd: 37 OK | test_setup_buildlog: 6 OK | test_setup_download: 2 OK | test_setup_ds4: 83 OK
  - test_setup_hy4: 35 OK | test_setup_ik2: 69 OK | test_setup_intel: 14 OK | test_setup_ling: 37 OK
  - test_setup_memlock: 9 OK | test_setup_mm3: 31 OK | test_setup_server_settings: 6 OK | test_setup_tui: 25 OK
  - test_setup_vswhere: 10 OK
  - test_setup_dash: 45 run, 4 FAILED - PRE-EXISTING, not from this change: the same 4 (3 braille-spark glyph
    tests, 1 dashboard-tab text test) fail identically on the base commit 43e74dacf (checked in a scratch
    worktree of the base, removed afterwards). Root cause per REPORT-i8-kld-qwen4-arm: 9a3630eb9's area=True
    fill against the goldens pinned at 8efd51bf5. Nothing in test_setup_dash touches choose_gpus (zero
    references; the failures are glyph rendering and card text).
- One process, the gate's modules together (discover -s tools -p "test_setup_*.py"): 688 tests, the same 4
  pre-existing dash failures, 1 skip - no cross-module interference from the new module.
- tools.test_maya_pascal (adjacent: the generic picker and the Pascal refusals): 4 OK.
- No serve tests were touched, so none were run (serve/qfn_engine.py unchanged).

## GPU tests left to the manager (none run here)

- The reporter's box (2x Tesla P40, no P2P, unprivileged LXC): `./saguaro.sh --setup --yes --model Qwen4` -
  step 1 should print `using GPU 0 (Tesla P40, 24 GB) + GPU 1 (Tesla P40, 24 GB): the model's layers are split
  across the 2`, and the config should carry `"gpu": [0, 1]` with `--split-gpus 2`; then serve and measure
  against 1.2.13's GPU-0-alone behaviour and 1.3.0's explicit `--gpus 0,1`.
- The same box without `--yes`: the "Which GPUs?" menu's option 1 both P40s, "(recommended)", the default.
- A 4x T4 box, if one is to hand: `--setup --yes --model Qwen4` names all four; and the QFN regression on the
  P40 pair: `--setup --yes --model Qwen3.8-Flash-Next` keeps GPU 0 alone, no question.
- A mixed-card box, if one is to hand (e.g. P40 + RTX 3060): the picker names every suitable card best-first;
  the config writer narrows to the fewest that hold the experts (`Q4F.moe_cards`) and says which.

## Open questions

- `--check`'s model->family map (saguaro.py:13243, `{HY4: "hy4", IK2: "ik2", QFN: "qfn"}.get(a.model, "glm")`)
  has no Qwen4 entry (MiniMax and Ling are missing too): those `--check` runs price the PC with GLM's criteria
  (min CC 6.0 not 6.1; the generic picker's up-to-16 not the split's up-to-4). On the reporter's box the two
  agree (both P40s), but on a mixed 5+ card box `--check` could name cards the Qwen4 setup will not take. Out
  of issue #4's scope (that is `--setup`); worth its own issue.
- The HIP backend's `check_hip_pc` picks the one AMD card with the most VRAM and never asks - while GLM/Hy4/
  MiniMax/DeepSeek split on AMD via `--gpus`. Issue #4 is the NVIDIA picker; flagged for the manager
  (tools/test_setup_amd.py is the sibling gate).
- The 4 pre-existing test_setup_dash failures (base-side, proven above): re-pin the goldens
  (SAGUARO_SNAPSHOT=1) or fix the fill inconsistency - someone else's call, left untouched here.
- CHANGELOG.md untouched (the plan did not ask): the 1.3.1 release notes should carry this fix.