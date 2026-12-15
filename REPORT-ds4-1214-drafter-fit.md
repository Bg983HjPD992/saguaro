# ds4-1214-drafter-fit - the 1214 DSpark drafter's fit on 4x T4 + EP: what DRAFT_VRAM counts, why 32 OOM'd, the config that fits, and the four arms that price it

Plan: `./PLAN-ds4-1214-drafter-fit.md` (untracked, the house way). Base: `int-1310d` (`aaf9e5805a`); this branch adds
the code fix (`6849aa5014`) and this report on top. The `ds4-dspark-1214-cal` tools it references live on
`saguaro/q1-ds4-dspark-1214-cal` (13 commits ahead, unmerged, "MERGE-WITH-NITS") - nothing here depends on them. The
card result this follows up is `ref/CARD-BATCHES-1215.md`'s last
DS4 entry (12-15 10:49-11:07 PST, mangonel 4x T4, DS4 1214 UD-IQ2_XXS, EP): the Q8_0 drafter accepts 78-80 % but
costs 6.27 GB VRAM, dropping experts in VRAM from ~709 to 300 of 4608, so decode is 2-10 % slower at 1/2/4 chats;
`SAGUARO_DS4_DRAFT_VRAM=32 + DRAFT_COST=1` (1017's GSQ values) OOM'd (`cudaMalloc 1810 MiB` on CUDA0, 1041 free).

Worked **CPU only and inside the worktree**: no GPU, no engine run, no CUDA/HIP test binary, no `nvidia-smi` load.
The one build ran `nvcc` to compile and link (no card touched); the unit test ran under `g++`. `TMPDIR=scratch` and
all temp files / the build tree / the llama.cpp checkout stay under `scratch/` (gitignored). Relative paths only, no
`cd`, no `git stash`, no `git add -A`, no sub-agents, no questions asked.

The four plan items are §1-§4; the config values and the four-arm card plan are §5; the code fix is §6; the tests are
§7; the GPU list owed to the manager is §8; the open questions are §9.

## 1. What DRAFT_VRAM counts, and why 32 OOM'd on 1214 (plan item 1)

**What it counts.** `SAGUARO_DS4_DRAFT_VRAM` (read only under the `SAGUARO_` prefix - `saguaro_env.hpp:10-12`, the
cal report's NIT-2) is **a count of VRAM experts per DSpark block, not bytes**: each block keeps up to that many of
its 128 routed experts in VRAM, the profile's hottest, the rest on the CPU lane (`ds4_model.cu` `draft_caps`
:8805-8849, `vram_cap` :8796, the cap path :9011-9017). One value for every block, or one a block (`96,48,32`);
`0 .. 128`. It does **not** bound the drafter's **dense** part - the markov head (132.6 MB), the seed `fc` (83.6 MB)
and the ~0.6 GB of Q8_0 projections - which is in VRAM whenever the drafter loads, on the drafter group's lead
(`ds4_model.cu:5056-5068` puts the blocks first on the first GPU; `:5148-5151` whole on the lead unless
`DS4_DRAFT_DEV`/`DS4_DRAFT_GPU` move them). The drafter's side, from the worktree's own anchors (the cal report §3):

| part | bytes | where |
|---|---|---|
| markov head, two factors (BF16 [129280,256] x 2) | 132.6 MB exact | VRAM whenever it loads (`MARKOV_Q8=1` -> ~66 MB) |
| seed `fc.weight` (Q8_0 [15360,5120]) | 83.6 MB exact | VRAM |
| the 25 Q8_0 projections' rest + F32 norms / conf | ~0.6 GB | VRAM |
| routed experts (MXFP4, 3 blocks x 128 x {w1,w2,w3}) | ~7.2 GB residual, ~18.9 MB an expert, ~2.4 GB a block | VRAM keeps at most `DRAFT_VRAM` of each block's 128, the rest CPU lane |

At 1017's precedent cap 32: ~1.8 GB of experts (3 x 32 x 18.9 MB) + ~0.7 GB dense = **~2.5 GB on the lead**, ~5.4 GB
of the drafter's experts on the CPU lane.

**Why 32 OOM'd on 1214 and not on 1017.** The honest answer is that the tree cannot say which allocation failed - the
12-15 log line quoted is the bare `cudaMalloc 1810 MiB ... failed` with the phase unnamed (which is what §6's third
change fixes for next time). Two readings fit the evidence, and the engine log on an idle card settles which:

- **(a) The card was already occupied.** "1041 MiB free" on a 15 GB T4 mid-load is far below what a fresh 1214 + EP
  plan leaves at any of its large allocation points; the same test window's `llama-swap` tried to reload Qwen4 and
  "failed cleanly at 245 MiB, cards full" (`ref/CARD-BATCHES-1215.md:442`). A capped drafter allocates strictly
  **less** than the uncapped one that loaded fine (~2.5 GB vs ~6.27 GB), and every take in the cap path is bounded by
  the member's room (`draft_vram_keep` = min(cap, floor(room/unit))), so `DRAFT_VRAM=32` cannot by itself overflow a
  card that the full drafter fit. Foreign occupancy is the simpler explanation.
- **(b) A placement interaction under EP.** Under EP each card's expert room is first halved for the partner's pool
  (`ep_reserve` :18384-18464, `share` 0.5 default), then the drafter's dense + capped experts come off the lead
  (CUDA0), then the trunk's plan - and the lend-tail (`place_experts` :9232, `k x step`, sized off the trunk's
  `min_slots`) and the per-layer main allocations (:9470) are sized off what is left. Capping the drafter leaves the
  trunk **more** room, which raises those downstream sizes on the card that is already the group's tightest. The
  uncapped run kept the drafter itself at ~6.27 GB and the trunk's plan small; the capped run moved ~4.5 GB from the
  drafter to the trunk's plan. 1017's GSQ pack ran the same ~8 GB drafter at cap 32 on its box's own slack
  (`dspark.bin` 7,967,616,768 B, cal report §3); 1214's UD-IQ2_XXS trunk (~166 GB, most experts already CPU lane)
  leaves less, so the same keys landed differently. The manager's own note - "Not for 1214" - matches.

**Block size vs 1017** (the plan's hint): the drafter's geometry is the **same** for both (block 5, 128 experts top
3, markov rank 256, targets 37-39 - `pack_gguf.py:222-224`, the cal report §1), and both drafter files are ~8 GB. The
difference is the **trunk**: 1017's GSQ pack vs 1214's UD-IQ2_XXS. So cap 32 means the same ~1.8 GB of drafter experts
on both, but 1214's trunk + EP placement has less room to absorb it - the cap is not the variable that changed, the
box's headroom is.

## 2. The largest DRAFT_VRAM that leaves the expert pool within ~5 % of no-drafter, per card under EP (plan item 2)

"Expert pool" here is the trunk's **VRAM expert residency** - the card result's "experts in VRAM: 709 of 4608" - not
the EP partner pool (which `ep_reserve` sizes before the drafter is placed and `DRAFT_VRAM` does not touch).

The 12-15 numbers bound it. No drafter: ~709 in VRAM (1 chat); with the full drafter: 300 - **~409 evicted**, all of it
on the lead (CUDA0), the drafter's blocks being whole on it, so the lead's expert room shrank by the drafter's whole
~6.27 GB (experts and dense alike). That implies a trunk expert of ~6.27 GB / 409 = **~15 MB** (rough - both figures
are the card result's; the engine's own per-expert figure is `drafter_vram.py`'s and the load log's to give on the
box). 5 % of 709 = **~35 experts = ~0.5 GB**.

The drafter's **dense alone** (~0.7 GB, of which ~216 MB - markov + `fc` - is top-level and stays on the lead) is
already **~45 experts ~ 6.4 %** - over the 5 % budget before a single drafter expert is placed. So:

- **With the default placement (all three blocks on the lead), no DRAFT_VRAM value leaves the pool within 5 % of
  no-drafter.** `DRAFT_VRAM=0` (dense only, no drafter expert in VRAM) is the closest at ~6-7 %; every step of the cap
  adds ~32 x 18.9 MB = ~0.6 GB = ~35-40 experts = ~5 % more per 32.
- **The lever that fits is spreading the blocks, not the cap.** `SAGUARO_DS4_DRAFT_GPU=0,1,2` puts one block whole on
  each of CUDA0/1/2 (CUDA3 untouched), so no single card carries all three blocks' projections and experts. The lead
  still carries the top-level markov + `fc` (~216 MB ~ 14 experts ~ 2 %) plus one block's projections (~0.2 GB ~ 13
  experts) plus its capped experts. With `MARKOV_Q8=1` the markov halves (~66 MB). A cap of **16** then adds ~16 x
  18.9 MB = ~0.3 GB ~ 20 experts on the lead. That is the smallest per-card footprint the drafter can be run at while
  still drafting from VRAM experts - **~4-6 % on the lead, the other cards less** - which is at the edge of, not
  clearly inside, the 5 % bar.

**The bounded conclusion:** the 5 % target is at or beyond the edge of what any 1214 drafter configuration reaches on
4x T4 under EP, because the drafter's dense - especially the top-level markov + `fc` that cannot be spread - is
comparable to the whole 5 % budget (~0.5 GB). That is the arithmetic behind the card result's "drafter stays off for
1214 on 4x T4". The best fit to **measure** (not a proven win) is `DRAFT_GPU=0,1,2 + DRAFT_VRAM=16 + DRAFT_COST=1 +
MARKOV_Q8=1` (§5, arm 4); the engine's load cap line (now saying when the room bounded a block, §6), each request's
CPU-lane line (`ds4_main.cpp:2584`) and the `/metrics` `drafter=` bytes are the on-box measure of the real per-card
numbers.

## 3. Whether a smaller drafter quant or drafter layers on the CPU lane fits better (plan item 3)

**A smaller expert quant does not exist for this drafter.** The routed experts are already **MXFP4** (ggml type 39,
4.25 bits/value - `pack_gguf.py:37`, `ds4_gguf.cuh:27,39`); Q4_K (~4.5-5 bpw) and IQ4 (~4.5 bpw) are **larger**, not
smaller, and the converter (`drafter_pack_gguf.py`) copies the MXFP4 bytes as they are with no requantisation (:11-14).
The only quant lever left is the **dense** part, and it is small against the experts' ~7.2 GB:

- `SAGUARO_DS4_MARKOV_Q8=1` halves the markov head (132.6 -> ~66 MB; `ds4_model.cu:4680-4693`, opt-in, the drafts may
  move, the verified answers do not - SETTINGS.md's row). Worth carrying in the fit arm.
- The ~0.6 GB of Q8_0 projections could be requantised to Q4_K in the converter (~-0.3 GB) - a converter change, not
  built, and ~0.3 GB is ~20 experts, below the noise of the dense's floor.

**Drafter layers on the CPU lane** is exactly what `DRAFT_VRAM` already does to the **experts** (the rest of each
block's 128 stay CPU lane, read from the pack file on demand). Putting the **whole block** (its attention, shared
expert, norms) on the CPU lane is not a supported shape and would not help: each draft step's block forward is a GEMV
over those tensors, and on the CPU lane every drafted token pays a CPU matvec x 3 blocks - far slower than the ~78 %
acceptance is worth. `DRAFT_VRAM=0` (dense in VRAM, all experts CPU lane) is the CPU-lane extreme the engine does
support, and §2 shows it is still ~6-7 % of the pool on the lead.

**Verdict:** the quant lever is minor (the experts are already the smallest format; the dense floor dominates); the
**placement** levers - `DRAFT_GPU` to spread the blocks and `DRAFT_VRAM` to cap the experts - are the fit. That is what
§5's arm 4 carries.

## 4. The expected net from acceptance 78 % x draft length vs the expert-pool loss (plan item 4)

Modelled from the engine's own 12-15 numbers (`ref/CARD-BATCHES-1215.md:436-442`):

| chats | no drafter (tok/s) | drafter on, Q8_0 6.27 GB (tok/s) | net | acceptance |
|---|---|---|---|---|
| 1 | 13.6 | 13.3 | **-2.2 %** | 69/89 = 78 % |
| 2 | 9.7 | 9.2 | **-5.2 %** | 180/226 = 80 % |
| 4 | 6.1 | 5.5 | **-9.8 %** | 137/175 = 78 % |

The drafter's geometry: block size 5 (`dspark_block_size`, the drafts a round verifies), so a round offers up to 5
drafts and, at 78 % acceptance, keeps ~1 + 0.78 x 5 = **~4.9 tokens per verify round** if the drafts stuck end to end.
That is a large theoretical gain - and the measurement shows **none of it realised**: the full drafter is 2-10 %
**slower**. The reason is the other side of the ledger: the drafter's 6.27 GB evicts ~409 of the 709 VRAM experts
(a 58 % pool loss), so the trunk's decode leans far harder on the CPU lane (PCIe reads of ~15 MB experts), and the
drafter's own per-round cost (three blocks' draft forward + the 5-row verify + the markov step) is charged on top. The
pool loss and the drafter's compute together ate the whole acceptance gain, and the loss **grows with concurrency**
(-2.2 % solo -> -9.8 % at 4 chats) as the KV pressure compounds the eviction.

**Break-even, framed:** drafting pays when `(accepted tokens per round) x (trunk time per token)` exceeds
`(drafter round time) + (extra CPU-lane expert reads the pool loss causes)`. The 12-15 full-drafter arm sits well
below break-even (58 % pool loss). The fit arm's bet (§5, arm 4): hold the pool loss to ~4-6 % per card (spread +
cap 16 + markov Q8) so the CPU-lane penalty stays small, while keeping the 78 % acceptance at 5 drafts - then the
acceptance gain is no longer cancelled, and the arm lands **between** the no-drafter baseline and the full-drafter arm.
Whether it lands **above** the baseline is the open question the four arms price; the tree cannot answer it (it needs
the card), and §2's arithmetic says the pool loss will not be zero. One caveat the arms must watch: a capped drafter
drafts more slowly per round (its CPU-lane experts are read during drafting), so the acceptance may hold while the
round time grows - `DRAFT_COST=1` sizes the window by the measured cost of its rows (`ds4_main.cpp:5637-5642`,
SETTINGS.md:1110), which is the knob for that, and the arm records the CPU-lane picks line per request.

## 5. The config values and the four-arm card plan

**Config values** (the drafter's keys, all opt-in; the stock config runs `--dspark none` until the speed calibration
finds drafting pays - `saguaro.py:9448`):

| key | arm 3 (1017 precedent) | arm 4 (the fit) | why |
|---|---|---|---|
| `--dspark` | `on` | `on` | the drafter loads (the stock `none` does not) |
| `SAGUARO_DS4_DRAFT_VRAM` | `32` | `16` | experts per block in VRAM; 16 is the smallest cap that still drafts from VRAM experts at the fit's per-card footprint (§2) |
| `SAGUARO_DS4_DRAFT_GPU` | (unset - all on the lead) | `0,1,2` | one block whole per card, so no card carries all three (§2, §3) |
| `SAGUARO_DS4_DRAFT_COST` | `1` | `1` | the window by the measured cost of its rows (1017's precedent) |
| `SAGUARO_DS4_MARKOV_Q8` | (unset) | `1` | halves the markov head (132.6 -> ~66 MB), the lead's fixed cost (§3) |

`SAGUARO_DS4_DRAFT_GPU` is arm 4's spread knob because it names **devices** directly (`ds4_model.cu:8731-8748`,
`:5157-5163`) and spreads the blocks regardless of the box's grouping. `SAGUARO_DS4_DRAFT_DEV` names a **member of the
drafter's group** (`:8750-8792`), so whether it can spread depends on how many members that group has under the box's
grouping - the load's `DS4_DRAFT_GPU block N on CUDA...` / group lines show it on the box. The two cannot be set
together (`:8737-8739`). (EP pools a layer only when it is whole on one device - `ep_layer`'s `nm == 1`, `:18382` - so
an EP box places its trunk layers that way; §8.4 confirms `DRAFT_GPU` is accepted beside `EP=1`.)

**The four arms** (each = one server start at `--parallel N`, N concurrent single-turn greedy chats, the figures out
of the engine's own log; the cal branch's `tools/card_tests/dspark1214_arms.py` drives 1/2/4 x off/on and can carry
`--draft-env`, or these run by hand on the 1214 config):

1. **none** - `--dspark none`, the stock baseline. The ~709-expert reference; no drafter VRAM.
2. **on, full** - `--dspark on`, no `DRAFT_VRAM`. The 12-15 measurement (reproduce it): ~6.27 GB, ~300 experts, -2 to
   -10 %. The reference for what the cap is meant to improve.
3. **on, cap 32 (1017 precedent, rerun)** - `--dspark on` + `DRAFT_VRAM=32` + `DRAFT_COST=1`, **on an idle card** (the
   12-15 OOM's most likely cause was occupancy, §1(a)). Expect either a load (then the pool + tok/s are the numbers)
   or - if it OOMs again - the now-named phase (§6's EP prefix) and the load cap line saying whether the room bounded
   the cap. This arm decides whether 1017's keys are usable on 1214 at all.
4. **on, the fit** - `--dspark on` + `DRAFT_GPU=0,1,2` + `DRAFT_VRAM=16` + `DRAFT_COST=1` + `MARKOV_Q8=1`. The
   §2/§3/§4 fit: spread, small cap, halved markov. The arm that prices whether the drafter can pay on 4x T4.

Per arm, record: tok/s at 1/2/4 chats; acceptance (DSpark accepted/offered, the engine's kept/request lines); experts
in VRAM (the load's group line + the per-request hits); the drafter's CPU-lane picks (`ds4_main.cpp:2584`); the
`drafter=` VRAM bytes (`/metrics` `gpu_map`); and the new "the room's bound, not the cap" line (§6). **Verdict is the
manager's read**: an arm pays if its tok/s is at or above arm 1 at the same chat count with the pool loss acceptable;
§4's model says arm 4 is the only candidate that can.

## 6. The code fix (files changed)

One commit, `6849aa5014`, the plan's "small code fix (OOM -> clear error or auto-clamp)", no behaviour change on the
success path:

| file | change |
|---|---|
| `src/ds4/ds4_draft_placement.hpp` | `draft_vram_keep(cap, room, unit)` - the cap path's clamp (min of the cap and floor(room/unit)), a named CPU-tested pure function; never negative, zero/NaN unit or no room -> 0, a huge room -> the cap (no int overflow, which the old inline `(int)std::floor` could hit) |
| `src/ds4/ds4_model.cu` | `place_experts`' cap path calls `draft_vram_keep` (identical for the valid room/unit/cap it sees); the load's per-block DSpark line appends **" - the room's bound, not the cap"** when `vram_cap(l) > l.n_slots` - §1's question (did the room allow cap 32?) answered at the load instead of inferred from a later `cudaMalloc`; `ep_reserve`'s failed pool allocation keeps the `cudaMalloc` message and gains the **"DS4_EP: the partner's expert pool: "** prefix (the `P.cap==0` case keeps "no expert room") - the 12-15 OOM was a bare "cudaMalloc ... MiB failed" with the phase unknown |

No env name changed; `serve/qfn_engine.py` and `serve/env_switches.py` untouched; no generated file regenerated.

## 7. Tests run and their results (CPU only, one at a time)

| run | result |
|---|---|
| `g++ -std=c++20 -Wall -Wextra -O1 tests/ds4_draft_placement_test.cpp` + run | **both check lines pass, rc 0** - the 11 new `draft_vram_keep` checks (cap fits, room clamps at 31.5 units, huge room, cap 0 / negative, no room, negative room, zero / NaN unit, a hair short of one expert, 1e18 room -> cap no overflow) + the prior `draft_gpu_indices` checks |
| engine build, `scratch/build-fit` (nvcc 13.1, `-DCMAKE_CUDA_ARCHITECTURES=75`, `MAYA_NATIVE_EXPERTS=ON`, `MAYA_GGML_DIR=scratch/llama.cpp` at the pinned `3cf03257f`) | **maya-ds4's 13 TUs compiled, `saguaro-ds4` linked, rc 0, zero errors**; the warning lines the pre-existing baseline (`glmf_launch_hook`, `mma_bf16` unused). Compile only - nothing ran, no GPU touched. The background build first ran while the fix was still being finalised, so the **committed tree was recompiled afterwards** (`touch` + rebuild: `ds4_model.cu` recompiled, re-linked, rc 0, zero errors) - the build above reflects the committed source, not an intermediate state |

`tools/test_engine_env_names.py` and `tools/test_settings_doc.py` were checked, not run: neither pins the log line or
the EP error string, and no env name changed, so neither is owed a re-run (the plan names no test module; the fix's own
unit test is the one run).

## 8. Left to the manager (the GPU list)

Everything below needs the real file / pack / cards; none was run or needed here:

1. **The exact drafter side on the box**: `python tools/ds4/drafter_vram.py --dspark <model>/dspark/dspark.json
   --vram-cap 16` (cal branch) - replaces §2's ~18.9 MB / ~15 MB residual estimates with the real per-expert bytes and
   the cap arithmetic on the real `dspark.json`.
2. **Arm 3 on an idle card** (§5): does `DRAFT_VRAM=32 + DRAFT_COST=1` load on 1214 under EP once the card is not
   occupied? If it OOMs, the EP prefix (§6) names the phase and the load cap line says whether the room bounded the
   cap - the two readings of §1 are then decided.
3. **The four arms** (§5) on the 4x T4 box with the 1214 config, the figures per arm above; arm 4 is the fit's price.
4. **`DRAFT_GPU` under EP**: confirm the engine accepts `SAGUARO_DS4_DRAFT_GPU=0,1,2` with `SAGUARO_DS4_EP=1` (the
   tree shows no guard against it - `ep_reserve` refuses `DS4_HELPER` / `DS4_TP_GGUF_UNEVEN` (:18396), not `DRAFT_GPU` - but a
   load is the proof); if it refuses, arm 4 falls back to `DRAFT_DEV` within the drafter's group or to the cap alone.
5. **The first real drafter run** also settles the cal branch's open question 1 (the markov `w1`/`w2` <-> embed/head
   order): acceptance near 0 with the ON arms loaded would mean the pair is scrambled.
6. The standing precondition: the first CUDA sm_75 build of whatever the box runs (this branch's build record, §7, is
   the compile check; the card run is the load).

## 9. Open questions

1. **Which allocation OOM'd on 12-15** - occupancy (§1a) or a placement interaction (§1b). The tree cannot say; arm 2
   on an idle card + the now-named EP phase (§6) decides. Until then §1's two readings stand.
2. **The 1214 trunk's exact geometry** - the card result's "4608" experts and the ~15 MB an expert are the engine's
   own figures and an eviction-arithmetic derivation; the MoE-layer count and the per-expert bytes are `drafter_vram.py`
   and the load log's to confirm on the box (§8.1). §2's ~5 % arithmetic is bounded by it.
3. **Whether the fit arm (§5.4) lands above the no-drafter baseline** - §4's model says it is the only candidate, and
   §2 says the pool loss will not be zero (~4-6 % on the lead); the four arms price it. The tree cannot answer it.
4. **Where the top-level markov + `fc` (~216 MB) live under `DRAFT_GPU`** - on the lead, or with their block. §2's
   per-card figures assume the lead; the load log's per-device `drafter=` bytes are the measure.
5. **Whether a capped drafter's slower per-round drafting (§4's caveat) eats the acceptance gain** - the arms'
   CPU-lane picks line and `DRAFT_COST`'s measured costs are the measure.
6. **This branch's base** - the plan names `int-1310d + saguaro/q1-ds4-dspark-1214-cal`; this worktree is on
   `int-1310d` (`aaf9e5805a`) and the cal branch's tools (`drafter_vram.py`, `dspark1214_arms.py`) are **not** merged
   here (the cal branch is 13 commits ahead, unmerged, "MERGE-WITH-NITS"). §5/§8 reference those tools as they will be
   after the cal branch merges; nothing in this branch's commit depends on them.

## Disclosed

* The plan's four items are §1-§4; the config values and the four-arm plan are §5; the plan names no test module, so
  the run ran the fix's own unit test (§7), CPU only.
* No GPU, no engine run, no CUDA/HIP test binary, no `nvidia-smi` load: the build compiled and linked with `nvcc`
  (no card touched), the unit test ran under `g++`. The real 1214 dflash file, the real pack and the cards are the
  manager's, so every card-side figure is bounded from the worktree's own anchors here and turned into a manager item
  (§8).
* `scratch/` holds the llama.cpp checkout, the build tree, the configure/build logs and the cal report copy pulled
  from git history - gitignored, uncommitted. `PLAN-ds4-1214-drafter-fit.md` and `ref/` stay untracked; this REPORT is
  force-added past the shared `info/exclude` that names `REPORT-*.md`, the house way.
* The code fix changes no behaviour on the success path (the clamp is the same min the engine already applied; the two
  new strings appear only on the room-bound / allocation-failure paths); no env name changed; `serve/` and the
  generated files untouched.