# REPORT-ds4-1214-xs2 - peasantsmith's 1214 dspark-xs2 drafter loads as-is: the mechanism named, the VRAM recomputed for IQ2_XXS, the card plan written (no loader change owed)

Plan: `./PLAN-ds4-1214-xs2.md` (untracked, the house way), with the manager's brief
`./ref/PLAN-UPDATE-1.md`. Base: `ds4-1214-drafter-fit` (`6849aa5014`, its DS4_DRAFT_VRAM clamp
fix). The candidate: `dspark/dspark-xs2.bin` + `.json` (4.25 GB, IQ2_XXS experts + Q8_0 dense,
Maya format, sha verified by the manager on mangonel), for the 4x T4 + EP 1214 install whose live
config is `./ref/cfg2-1214.json`.

Worked **CPU only and inside the worktree**: no GPU, no engine, no CUDA/HIP test binary, no
`nvidia-smi`; the mangonel files (`/opt/llm/models/...`) were never read - the plan's `ref/` copies
are the inputs. Every figure below is computed from `./ref/dspark-xs2.json`'s own byte counts or
read off the tree's own code, and the loader verdict is exercised with the tree's own functions
(`scratch/xs2_check.py`, section 5).

## The verdict in one paragraph

**The loader takes the .bin as-is - no loader change was owed, and none was made.** The file is in
the exact format the engine's DSpark path reads (dspark.json + dspark.bin, the `requant` output
shape of `tools/ds4/drafter_pack.py`), its geometry is 1214's own (hidden 5120, 3 blocks, 128
experts a block, markov [129280, 256] - 1214 is "the same deepseek41 architecture ... as 1017's",
`tools/ds4/download_gguf.json:777`), its expert layout is byte-for-byte what
`drafter_pack.order()` produces and the engine reads (roles w1/w3/w2, packed, 256-aligned -
verified by running the tree's `order()` over the file's names), and its missing `"config"` is
filled by `pack_gguf.dspark_fill` to exactly `DSPARK_V41_FLASH` - the 1017-proven geometry -
because the 1214 trunk is that model's (verified by running the tree's `dspark_fill`). The one
1214-specific snag is naming, not loading: the setup's 1214 path looks for the generic
`dspark.json` (`saguaro.py:8491`, `:9628`), so the xs2 is used by renaming
`dspark-xs2.{bin,json}` to `dspark.{bin,json}` in the model's `dspark/` (then
`ds4_1214_drafter_step` takes them as-is, no download, no conversion) or by building the pack with
`pack_gguf.py --drafter .../dspark-xs2.json` (the flag takes any path). Runtime keys:
`--dspark on` + `SAGUARO_DS4_DRAFT_VRAM` / `SAGUARO_DS4_DRAFT_COST` (the 1017 pair, 32 / 1, in
today's `SAGUARO_` spelling). VRAM at the plan's caps, exact: 0.748 GB (cap 0) / 1.186 GB (16) /
1.624 GB (32) of drafter VRAM - ~0.9 GB less than the MXFP4 Q8_0 drafter that OOM'd at cap 32 on
12-15 - with the rest of its 3.504 GB of experts on the CPU lane. The card plan: three arms
(none / xs2 cap 16 / xs2 cap 32) x 1/2/4 chats on one xs2-packed 1214 build, the exact configs in
section 3.

## 1. Does the loader take the .bin as-is (plan step 1)

### 1.1 The mechanism - which flag/key points the engine at it

`--dspark` is **on/off/none, not a path** (`src/ds4/ds4_main.cpp:5386-5391`: `o.dspark = v !=
"none"`, "none: not even loaded"; `off` keeps the blocks loaded idle with spec=false - the cal
report's MEDIUM-1). The drafter rides **inside the pack**:

* **Pack time**: `tools/ds4/pack_gguf.py --drafter <path>/dspark.json` (default
  `<model>/../dspark/dspark.json`, `pack_gguf.py:626`) reads the drafter's .json, adds its .bin as
  a pack file (`:646`), and appends every `mtp.*` tensor to `tensors.txt` with the .json's own
  dtype string (`:648-654`; `attn.wo_a.weight` split into `output_group_count` slices, `:649-652`).
  Missing `dspark_*` geometry keys are filled by `dspark_fill` (`:633-644`, `:235-254`) and written
  to `ds4.txt` (`:673-679`); a drafter whose geometry cannot be filled is left out with a warning
  (`:635-640`).
* **The 1214 wiring**: `set_up_ds4` puts 1214's drafter in the model folder's own `dspark/`
  (`saguaro.py:9621`) and names it explicitly for the pack (`dj = dspark / "dspark.json"`,
  `:9627-9628` - "the pack's default is the parent's dspark/, not the model's own").
  `ds4_1214_drafter_step` (`:8486-8505`) **uses `dspark.bin` + `dspark.json` as-is when they are
  there** (`:8491-8493`) and only otherwise downloads unsloth's dflash GGUF and converts it with
  `drafter_pack_gguf.py`.
* **Runtime**: `--dspark on` in the config's args, plus the env keys the engine reads through
  `saguaro_env` (`include/maya/platform/saguaro_env.hpp:10-12` - `SAGUARO_` prefix only, no bare
  fallback): `SAGUARO_DS4_DRAFT_VRAM` (`ds4_model.cu:8805-8848`, one value for all blocks or one
  a block, each 0..128), `SAGUARO_DS4_DRAFT_COST` (`ds4_main.cpp:5637-5642`), the optional
  `SAGUARO_DS4_DRAFT_GPU` / `SAGUARO_DS4_DRAFT_DEV` (`ds4_model.cu:8731-8793`, mutually exclusive
  `:8737-8739`) and `SAGUARO_DS4_MARKOV_Q8` (`ds4_model.cu:4680-4692`).

**The 1017 config's drafter keys** (`ref/AB-ds4-dspark-revisit-1017.md:73-78`): the pack swap
(`--pack`/`tokenizer` -> `pack-maya-dspark-xs2`) and `MAYA_DS4_DRAFT_VRAM=32` +
`MAYA_DS4_DRAFT_COST=1`. Two carry-overs to today: the `MAYA_` spelling is dead - only
`SAGUARO_DS4_DRAFT_VRAM` / `SAGUARO_DS4_DRAFT_COST` are read (the cal report's NIT-2, fixed at
`8a6c71ddde`; the live `ref/cfg2-1214.json` already uses the `SAGUARO_` spelling) - and 1017's
separate-pack layout (`pack-maya-dspark-xs2`) is not the 1214 way: here the drafter repacks the
same `maya-ds4` in place through `--drafter`.

### 1.2 The .json's shapes/types vs 1214's trunk

All from `./ref/dspark-xs2.json` (1224 tensors: 1152 IQ2_XXS experts, 25 Q8_0, 20 BF16, 27 F32):

| what | the xs2 file | 1214's trunk / the engine's expectation | verdict |
|---|---|---|---|
| hidden | 5120 (`attn_norm`/`ffn_norm`/`main_norm` [5120], `gate.weight` [128,5120], `wq_a` [1280,5120], `wkv` [512,5120], shared `w1/w3` [2304,5120]) | 5120 - `V41_FLASH_TRUNK` (`pack_gguf.py:225`); "1214's trunk is that model's (5120 / 40 / 384)" (`drafter_pack_gguf.py:130`) | match |
| blocks | 3 (`mtp.0..2`) | `n_mtp = ratios.size() - nl` with `dspark_target_layer_ids` [37,38,39] (`ds4_model.cu:614-620`, `DSPARK_V41_FLASH` `pack_gguf.py:222-224`) | match |
| routed experts | 128 a block (0..127, w1+w2+w3) | `dspark_n_routed_experts` 128 (`pack_gguf.py:224`); `drafter_experts()` reads 128 from the file (ran, section 5) | match |
| vocab / markov | `markov_head.embed.weight` + `.head.weight` BF16 [129280, 256]; `confidence_head.proj.weight` [1, 5376] = 5120 + rank 256 | vocab 129280 (> the noise token 128799 the fill gate requires, `pack_gguf.py:247`); rank 256; the [1,5376] shape is the engine's (`ds4_model.cu:8493` per `drafter_pack_gguf.py:32-34`) | match |
| expert types | IQ2_XXS (ggml 16, 256/66 B) | in the pack's `TYPES` (`pack_gguf.py:42`) and `drafter_pack.QTYPES` (`drafter_pack.py:79`); the trunk itself is UD-IQ2_XXS, so the engine's reader and the sm_75 expert kernels already run this type on this model (`ds4_sm75_mma.hpp`, `tests/ds4_sm75_mma_test.cpp`) | match |
| dense types | Q8_0 projections/shared experts/main_proj, BF16 norms, F32 gate bias / hc_* / attn_sink | the pack reads all four (`pack_gguf.py:42`'s table); the markov + confidence heads are BF16, which the engine's TP-head check wants (`drafter_pack_gguf.py:12-14`, citing `ds4_packinfo.cpp:293`) | match |
| expert layout | roles in w1, w3, w2 order; each role's 128 experts packed back-to-back (expert e at first offset + e x 3,041,280 B), zero gaps, every offset 256-aligned | exactly `drafter_pack.order()`'s layout - "the engine reads expert e of a role at the first one's offset + e x its size" (`drafter_pack.py:85-99`); ran `order()` over the file's names: the expert sequence is identical (section 5) | match |
| `wo_a` | one Q8_0 [8192, 4096] | the pack's drafter path splits it into `output_group_count` slices (`pack_gguf.py:649-652`) - the same path the converted dflash drafter takes | match |
| geometry (`"config"`) | **absent** | `dspark_fill` supplies it: the trunk's `deepseek41.dspark.*` keys where the GGUF carries them, else `DSPARK_V41_FLASH` - ran the tree's `dspark_fill` on the file: a bare 1214 trunk is filled to exactly `DSPARK_V41_FLASH` ("DeepSeek-V4.1-Flash's own values"), a full trunk needs no fill, a non-V4.1 trunk is refused (section 5) | filled, 1017-proven values |

### 1.3 The comparison with 1017's xs2

There is nothing in this file that differs from 1017's xs2 in any loader-relevant way:

* 1214 is "DeepSeek's 2026-12 checkpoint, the successor of DeepSeek-V4.1-Flash-1017 ... **the same
  deepseek41 architecture and the same UD-IQ2_XXS layout as 1017's**" (`download_gguf.json:777`) -
  so the trunk geometry the loader gates on (5120 / 40 / 384, vocab > 128799) is the same, and the
  drafter geometry that fills in (`DSPARK_V41_FLASH`: block 5, noise 128799, markov rank 256, 128
  experts top 3, target layers 37-39) is the same numbers either way (`drafter_pack_gguf.py:128-131`).
* The file is the same format class 1017 ran: the requant output shape (`"from": "dspark.bin",
  "experts": "IQ2_XXS", "dense": "Q8_0"` - `drafter_pack.py:180-182`), which is what
  `pack-maya-dspark-xs2` carried on 1017 (`ref/AB-ds4-dspark-revisit-1017.md:16,20`).
* Disclosure: the 1017 xs2's own `.json` is not in this tree, so this is an
  architecture-equivalence + format comparison, not a byte diff; the 1214 file's sha256 is pinned
  by the manager (the plan's header), and the first real load is on the manager's list (section 6).

One place the xs2 is *cleaner* than the converted dflash: the markov `embed`/`head` pair is named
the engine's way in the file itself, so the dflash conversion's inferred `markov_w1`->`embed` /
`markov_w2`->`head` order (the cal report's open question 1) does not arise.

### 1.4 Why no loader fix (the plan's conditional)

The plan says fix the loader if anything differs from 1017's xs2. Nothing differs (1.2, 1.3), and
every seam the file touches was run against the tree's own code (section 5): `dspark_fill` fills
the geometry, `drafter_experts` reads 128, `order()` reproduces the file's expert layout exactly,
and every dtype is in the pack's type table. The engine's tensors.txt reader stores the dtype
string as it comes (`ds4_model.cu:470-482`), and IQ2_XXS is a type this engine already runs for
this very trunk. **No code change was made or owed.**

The only 1214-specific snag is the *name*, and it is a pointing matter, not a loader difference:
the setup's 1214 path looks for the generic `dspark.json` (`saguaro.py:8491`, `:9628`), so to use
the xs2 either (a) `cp dspark-xs2.bin dspark.bin && cp dspark-xs2.json dspark.json` in the model's
`dspark/` - `ds4_1214_drafter_step` then takes them as-is, no download, no conversion - or (b)
build the pack with `pack_gguf.py --drafter /opt/llm/models/DeepSeek-V4.1-Flash-1214-UD-IQ2_XXS/dspark/dspark-xs2.json`
(the flag reads `<name>.json` + `<name>.bin`, `pack_gguf.py:626-629`). A setup change to prefer a
differently-named drafter is possible but not owed: the plan's fix clause did not fire, and the
house pattern (the cal and AB reports) carries drafter choices as configs, not code. If the xs2
becomes the *shipped* 1214 drafter, the manifest follow-up is a `download_gguf.json` entry (today
1214's `drafter` entry is still the dflash GGUF, `download_gguf.json:777`'s block) - out of scope
here, named as open question 6.

## 2. The drafter's VRAM under EP on 4x T4 (plan step 2)

### 2.1 The method

The method is the cal report's section 3 (`REPORT-ds4-dspark-1214-cal.md`, recovered from this
repo's git history at `6902973c0a` into `scratch/cal-report.md` - the base branch's own REPORT is
in neither the worktree nor its history, verified; the plan's "the report's §2 method" is carried
by that section and the base's step-1 commit message): the drafter's **dense part is in VRAM
whenever the drafter loads**; its **routed experts are capped per block** by `SAGUARO_DS4_DRAFT_VRAM`
(the block's hottest first, `ds4_model.cu:8795-8848`), the rest on the CPU lane; the cap is
clamped to the member's room by `draft_vram_keep(cap, room, unit) = min(cap, floor(room/unit))`
(`src/ds4/ds4_draft_placement.hpp:52-58`, the base's step 1); the drafter's experts are placed
**first**, out of their own member's room, all blocks on the lead unless `DRAFT_GPU`/`DRAFT_DEV`
spread them (`ds4_model.cu:8989-9017`, `:8724-8793`).

Two corrections to the plan's premise, both toward exactness:

* **"~2.4x smaller" is 2.06x exactly**: MXFP4 is 17 B per 32 values (4.25 bpw), IQ2_XXS 66 B per
  256 (2.0625 bpw) - per expert (w1+w2+w3) 18,800,640 B -> 9,123,840 B (18.80 MB -> 9.124 MB).
  Everything below uses the file's own byte counts, not the ratio.
* The cap is **per block** (`vram_cap`, `ds4_model.cu:8796-8797`), so 3 blocks keep
  3 x min(cap, 128) experts; one value sets all three, or `n0,n1,n2` sets them a block.

### 2.2 The recomputed figures (exact bytes from `ref/dspark-xs2.json`)

| part | bytes | where it lives |
|---|---|---|
| markov head, two factors (BF16 [129280,256] x 2) | 132.38 MB | VRAM whenever the drafter loads (`MARKOV_Q8=1` halves it, `ds4_model.cu:4680-4692`) |
| seed `main_proj` (Q8_0 [5120,15360]) | 83.56 MB | VRAM |
| the rest of the dense (Q8_0 attn + shared experts 516.3 MB, BF16 norms/conf 4.0 MB, F32 11.8 MB) | 0.53 GB | VRAM |
| **dense total** | **748,168,584 B = 0.748 GB** | VRAM whenever loaded |
| routed experts (IQ2_XXS, 3 blocks x 128 x {w1,w2,w3}, 9.124 MB an expert, 1.168 GB a block) | 3,503,554,560 B = 3.504 GB | VRAM keeps at most the cap of each block's 128; the rest on the CPU lane |
| **file total** | **4,251,723,144 B = 4.252 GB** | (the manifest's 4.25 GB) |

### 2.3 The caps

| `SAGUARO_DS4_DRAFT_VRAM` | drafter VRAM (experts + dense) | experts on the CPU lane | the Q8_0/MXFP4 drafter at the same cap (cal §3) |
|---|---|---|---|
| 0 | **0.748 GB** (0 + 0.748) | 3.504 GB | ~0.7 GB (dense only) - 1017 ran cap 0: +28% code, 1.74 kept |
| 16 | **1.186 GB** (0.438 + 0.748) | 3.066 GB | ~1.6 GB (0.902 + 0.7) |
| 32 | **1.624 GB** (0.876 + 0.748) | 2.628 GB | ~2.5 GB (1.805 + 0.7) - **the 12-15 OOM's cap** |
| 128 (all) | 4.252 GB | 0 | ~7.9 GB - 1017's all-VRAM row: n4 -10% |

At cap 32 the xs2 holds **~0.88 GB less on the lead than the MXFP4 drafter did** - the headroom
that stays with the trunk's EP pools.

### 2.4 Why 32 OOM'd with the Q8_0, and the largest safe cap for the xs2

The 12-15 read (the base's step-1 commit message): `DRAFT_VRAM=32` + `DRAFT_COST=1` with the
MXFP4/Q8_0 drafter -> `cudaMalloc 1810 MiB failed` on CUDA0 under EP, the phase unknown and the
room's own number nowhere read. The base's fix named both ends: the load's per-block DSpark line
now appends **" - the room's bound, not the cap"** when the room bounded the block, and a failed EP
pool allocation now says **"DS4_EP: the partner's expert pool: "**. The mechanism the numbers show:
the drafter's experts are placed first, all three blocks out of the lead's room
(`ds4_model.cu:8989-9017`) - ~1.8 GB of experts + ~0.7 GB of dense for the MXFP4 at cap 32 on a
15 GB card - and the partner pool's 1810 MiB then had no room left. `draft_vram_keep` clamps the
drafter's own ask to the room *at placement time*; it does not reserve for the EP pool that comes
after, which is why the failure landed in `ep_reserve`.

**The largest safe cap is the box's number, not this tree's** - the free VRAM after the trunk's
dense + KV + the EP pools is the install's placement (cal §3 said the same for the MXFP4). What
the engine now prints settles it per load: the per-block line with the room-bound suffix, each
request's "drafter experts: X picks, Y of them on the CPU lane" (`ds4_main.cpp:2584`), and the
per-device `drafter=` bytes panel. This run's bound for the manager: cap 32 asks 1.624 GB, cap 16
asks 1.186 GB; if the lead's room after the trunk cannot hold the drafter **and** the partner
pool's ~1.81 GB, the room clamp will say so at the load (and `DRAFT_GPU`, below, is the shape that
removes the pressure).

### 2.5 The DRAFT_GPU spread

`SAGUARO_DS4_DRAFT_GPU=0,1,2` (one selected-device id per block, the ids the startup prints;
`ds4_model.cu:8731-8748`, `ds4_draft_placement.hpp:14-45`) puts block i on the named card, **each
block's VRAM experts out of its own member's room** - "every drafter byte on the lead leaves as
many idle on the others" (`ds4_model.cu:8726-8727`). `SAGUARO_DS4_DRAFT_DEV=m0,m1,..` does the
same by TP-group member index (`:8750-8793`); the two cannot be set together (`:8737-8739`); a
helper GPU holding blocks needs `DS4_HELPER_SHARED` and is told to use DRAFT_GPU (`:5173`). At cap
32 spread over three cards: ~0.29 GB of experts per block-card plus that block's share of the
dense, against ~1.6 GB on the single lead - this is the direct answer to the 12-15 OOM if the box
wants cap 32 without touching the lead's pools. The cost, said by the code itself: a block on
another member sends its rows through pinned host memory, as a layer split's groups hand theirs
(`:8728-8729`) - VRAM traded for a host hop on the drafter's reads.

### 2.6 Expected net, from 1017's acceptance

1017 ran this same file class (`ref/AB-ds4-dspark-revisit-1017.md`): xs2 cap 32 + `DRAFT_COST=1`,
3 loads - solo code **+39%**, solo prose **+10%**, 4-chat aggregate **-2.4%** [27.19-28.12 vs
28.25 no-draft], 1.53-1.62 kept a round at 85-87% of verified; cap 0 still drafted (+28% code,
1.74 kept); all-VRAM lost the most at 4 chats (-10%). The verdict there: **solo yes, 4 chats no;
don't ship yet** - aggregate first, and the token-equality premise unproven (:49-57).

For 1214 the prior is the same acceptance shape (same drafter, same geometry), but two things move:

* The trunk side prices differently: 1214's UD-IQ2_XXS (~166 GB) already keeps most trunk experts
  on the CPU lane with the EP hot pools on the cards, so what the drafter holds on the lead comes
  straight out of the pools' room - and the xs2 at cap 32 holds ~0.88 GB less than the MXFP4 that
  OOM'd (2.3). The per-request CPU-lane line is the direct measure of what the trunk loses.
* The 12-15 box read is the live context: cap 32 + COST=1 is exactly the pair that OOM'd with the
  bigger drafter, so the 4x T4 arms below run the caps with the engine's own lines watched, and
  `DRAFT_GPU=0,1,2` is the fallback shape at cap 32.

The 1017 ship gate carries over unchanged: the 2/4-chat arms are where 1214 answers the aggregate
question, and the off-vs-on answer agreement is the quality witness (reported, never gated -
`dspark1214_arms.py`'s discipline, cal §4).

## 3. The card plan (plan step 3)

### 3.1 The arms

| arm | `--dspark` | `SAGUARO_DS4_DRAFT_VRAM` | `SAGUARO_DS4_DRAFT_COST` | what it answers |
|---|---|---|---|---|
| **none** | `none` | - | - | the baseline: the drafter not even loaded (`ds4_main.cpp:5389`), all room to the trunk |
| **xs2 cap 16 (A)** | `on` | `16` | `1` | the conservative cap: 1.186 GB on the lead, 3.066 GB of experts on the CPU lane |
| **xs2 cap 32 (B)** | `on` | `32` | `1` | the 1017 precedent: 1.624 GB - the cap that OOM'd with the MXFP4, ~0.88 GB lighter here |
| (cap 0, optional) | `on` | `0` | `1` | the reference 1017 ran: dense-only 0.748 GB, everything drafts from the CPU lane |
| (Q8_0 fit arm, optional) | `on` | <= 16 | `1` | the parent's MXFP4/Q8_0 file at a cap its ~1.6 GB (cap 16) can fit - kept only as a fallback: same acceptance as the xs2 on 1017 at half the VRAM, and it is the file that OOM'd at 32 on 12-15 |

`DRAFT_COST=1` is the 1017 precedent throughout (AB report; the cal report's arm default); without
it the engine's own window rule applies. Optional on any arm: `SAGUARO_DS4_MARKOV_Q8=1` (halves
the 132.4 MB markov to ~66 MB; drafts may change, verified answers do not -
`ds4_model.cu:4680-4692`), and `SAGUARO_DS4_DRAFT_GPU=0,1,2` on cap 32 if the lead's room-bound
line fires (2.5).

### 3.2 The prerequisite - one xs2-packed build for all arms

All arms run on **one** pack, the 1214 `maya-ds4` rebuilt with the xs2 inside it:

1. In `/opt/llm/models/DeepSeek-V4.1-Flash-1214-UD-IQ2_XXS/dspark/`: the xs2 under the generic
   names - `cp dspark-xs2.bin dspark.bin && cp dspark-xs2.json dspark.json` (the sha-pinned
   originals stay) - or keep the names and pack with `--drafter .../dspark-xs2.json` directly.
2. Rebuild the pack (`pack_gguf.py --drafter .../dspark/dspark.json`, which the setup's pack step
   does - `saguaro.py:9631`; `--dspark none` lands in the config because the pack now has `t mtp.`
   lines, `saguaro.py:9448`). The geometry prints as filled-from-DeepSeek-V4.1-Flash's-own-values
   (1.2) unless the trunk GGUF carries its own `dspark.*` keys (open question 5).
3. Note the AB report's caveat: the session identity includes the pack's `ds4.txt`/`tensors.txt`
   sizes, so **saved conversations drop on the repack** - the arms run fresh conversations.

No engine rebuild is owed for any of this: the xs2 changes no source (section 1.4); the standing
sm_75 build precondition is the cal report's, unchanged.

### 3.3 The exact configs

Base: `./ref/cfg2-1214.json` (the live 1214 config: `--tp 2`, 262144 context, EP
`0:1,2:3`, `--parallel 4`, the full tuning env). Per-arm changes - everything else stays:

| arm | `args` change | `env` change | `log` |
|---|---|---|---|
| none | `--dspark none` (as the live config has it); `--parallel P` | none | `server-none.log` |
| xs2 cap 16 | `--dspark` -> `on`; `--parallel P` | `+ SAGUARO_DS4_DRAFT_VRAM=16`, `+ SAGUARO_DS4_DRAFT_COST=1` | `server-xs2-cap16.log` |
| xs2 cap 32 | `--dspark` -> `on`; `--parallel P` | `+ SAGUARO_DS4_DRAFT_VRAM=32`, `+ SAGUARO_DS4_DRAFT_COST=1` | `server-xs2-cap32.log` |

The full config for the B arm (cap 32, at the live `--parallel 4`; generated from
`ref/cfg2-1214.json` by `scratch/gen_cfgs.py`, the others are this minus/plus the table's cells):

```json
{
 "exe": "/opt/llm/saguaro-beta/build/saguaro-ds4",
 "args": [
  "--pack", "/opt/llm/models/DeepSeek-V4.1-Flash-1214-UD-IQ2_XXS/maya-ds4",
  "--max-context", "262144",
  "--tp", "2",
  "--vision", "off",
  "--reserve-mib", "512",
  "--expert-profile", "/opt/llm/saguaro-beta/var/models/DeepSeek-V4.1-Flash-1214-UD-IQ2_XXS/expert-profile.bin",
  "--dspark", "on",
  "--parallel", "4",
  "--prefill-chunk", "8192"
 ],
 "cwd": "/opt/llm/saguaro-beta",
 "tokenizer": "/opt/llm/models/DeepSeek-V4.1-Flash-1214-UD-IQ2_XXS/maya-ds4/tokenizer",
 "model_name": "deepseek-v4.1-flash-1214",
 "gpu": [0, 1, 2, 3],
 "sampling": {"temperature": 1.0, "top_p": 1.0},
 "reasoning_effort": "high",
 "lib_dirs": ["/usr/local/cuda-13.1/lib64", "/usr/local/cuda-13.1/targets/x86_64-linux/lib"],
 "port": 8092,
 "env": {
  "SAGUARO_DS4_EP": "1",
  "SAGUARO_DS4_EP_PAIRS": "0:1,2:3",
  "SAGUARO_DS4_SLOT_DIR": "/data/llm/bench/ds4-1214-mangonel/slots",
  "SAGUARO_DS4_SETTLE_MS": "0",
  "CUDA_DEVICE_ORDER": "PCI_BUS_ID",
  "SAGUARO_DS4_SLOT_KEEP": "1",
  "SAGUARO_DS4_SLOT_GB": "64",
  "SAGUARO_DS4_RING_MB": "400",
  "SAGUARO_DS4_COPY_INTERLEAVE": "1",
  "SAGUARO_DS4_ATTN_GH": "2",
  "SAGUARO_DS4_ROUTE_FUSE": "2",
  "SAGUARO_DS4_HC_FUSE": "2",
  "SAGUARO_DS4_HEAD_COLS": "16",
  "SAGUARO_DS4_DECODE_TRIM": "7",
  "SAGUARO_DS4_HC_MIX_SPLIT": "2",
  "SAGUARO_DS4_ROUTER_BF16": "1",
  "SAGUARO_DS4_FLOW_DIRECT": "1",
  "SAGUARO_DS4_YOCO_FLOW": "1",
  "SAGUARO_DS4_COMBINE_ROWS": "1",
  "SAGUARO_DS4_ATTN_V7_T4": "1",
  "SAGUARO_DS4_COPY_DIRECT": "1",
  "SAGUARO_DS4_COPY_THP": "0",
  "SAGUARO_DS4_RESTORE_POINTS": "16",
  "SAGUARO_DS4_REWIND": "1",
  "SAGUARO_DS4_BORROW": "1",
  "SAGUARO_DS4_FAT_LENT": "1",
  "SAGUARO_DS4_READ_HELP": "0:2,1:3",
  "SAGUARO_DS4_READ_HELP_SHARE": "0.5",
  "SAGUARO_DS4_LEND_SHADOW": "1",
  "SAGUARO_DS4_PIN_OVERLAP": "1",
  "SAGUARO_DS4_PIN_THREADS": "16",
  "SAGUARO_DS4_INDEX_TC_SM75": "1",
  "SAGUARO_DS4_ROUTER_T": "16",
  "SAGUARO_DS4_ROUTER_RW": "2",
  "SAGUARO_DS4_ELASTIC_CONV": "1",
  "SAGUARO_DS4_PICK_MAX": "128",
  "SAGUARO_DS4_READER": "1",
  "SAGUARO_DS4_PREFETCH": "1",
  "SAGUARO_DS4_NUMA_STAGE": "1",
  "SAGUARO_DS4_DRAFT_VRAM": "32",
  "SAGUARO_DS4_DRAFT_COST": "1"
 },
 "log": "/data/llm/bench/ds4-1214-mangonel/server-xs2-cap32.log",
 "installer": {
  "family": "deepseek",
  "models_dir": "/opt/llm/saguaro-data/models",
  "quant": "DeepSeek-V4.1-Flash-1214",
  "ds4_quant": "gguf-iq2_xxs",
  "model_dir": "/opt/llm/models/DeepSeek-V4.1-Flash-1214-UD-IQ2_XXS",
  "written": "2026-12-15 03:41",
  "speed_calibration": {"date": "2026-12-15 03:41", "version": "1.3.10-beta.2", "skipped": "chosen", "kept": "none"}
 },
 "host": "127.0.0.1"
}
```

### 3.4 The 1/2/4 chats

`--parallel P` with P in 1 / 2 / 4 - the only per-chat-count change; the `gpu` list, the EP env
and everything else stay. Nine runs (3 arms x P), **one server start per run** (`--dspark` and
`--parallel` are read at start - the cal report §4's arm discipline): the none arm at each P is the
pair's baseline, and the engine's log per run carries the acceptance (the DP/kept splits), the tok/s
and the drafter's VRAM/CPU-lane figures. The cal branch's runner
`tools/card_tests/dspark1214_arms.py` (git `f364a3a096`, log-parsing fixed at `b3012f4bf0`; not on
this branch) drives exactly this schedule with `--draft-env` putting the drafter keys on both arms
of a pair - the manager can cherry-pick that branch or run the nine configs by hand. What each run
answers: P=1 the solo gain (1017's prior +39% code / +10% prose); P=2 and P=4 the aggregate question
(1017's prior -2.4% at 4) and the acceptance under concurrency (the cal report's open question 5);
every ON run the room-bound and CPU-lane lines of section 2.4. The read: ship only if the
aggregate holds and the answers agree - 1017's gate, unchanged.

## 4. What changed, and the files

**No product code changed.** The plan's fix clause did not fire (section 1.4): the loader takes the
xs2 as-is, so steps 1-3 produced no code commits - the run's deliverable is this report, the only
file written. (Had a difference been found, the fix would have been the loader's and the house
pattern would commit it per step.)

| file | state |
|---|---|
| `REPORT-ds4-1214-xs2.md` | written, committed (this file, force-added past the shared `info/exclude` that names `REPORT-*.md`, the house way) |
| `scratch/xs2_check.py` | the validation script (section 5) - gitignored, uncommitted |
| `scratch/gen_cfgs.py`, `scratch/configs/{none,xs2-cap16,xs2-cap32,xs2-cap32-gpu012}.json` | the card-plan configs, generated from `ref/cfg2-1214.json` - gitignored, uncommitted (the B arm is reproduced in full in 3.3) |
| `scratch/cal-report.md` | `REPORT-ds4-dspark-1214-cal.md` recovered from git `6902973c0a` for the §3 method citation - gitignored, uncommitted |
| engine source, `saguaro.py`, `serve/`, tests | untouched |

## 5. Tests run and their results

The plan names no test modules, and no code changed, so **no repo test module was owed or run**
(the named-module discipline held vacuously; no build either - no source changed, and the base's
step-1 build record covers the engine as it stands). What was run, CPU only, one at a time,
`TMPDIR=scratch`, system `python3`:

* `python3 scratch/xs2_check.py` - the tree's own functions against the real
  `ref/dspark-xs2.json` (`pack_gguf.drafter_experts` / `dspark_fill`, `drafter_pack.order`), all
  as expected:
  * `drafter_experts` = **128**;
  * `dspark_fill` with a bare 1214 trunk (5120/40/384, no `dspark.*` keys) fills **exactly
    `DSPARK_V41_FLASH`**, src "DeepSeek-V4.1-Flash's own values"; with a full trunk, `{}`/None
    (nothing to fill); with a non-V4.1 trunk, **refused** (None + all six keys missing - the
    fallback is gated on the trunk being that model's, `pack_gguf.py:247-248`);
  * `drafter_pack.order()` over the file's names reproduces the file's expert sequence exactly
    (roles w1/w3/w2, experts packed, zero non-contiguous, zero inter-role gaps - rechecked
    against the json's offsets);
  * the VRAM table of 2.3 (0.748 / 1.186 / 1.624 / 4.252 GB) from the file's byte counts.
* `python3 scratch/gen_cfgs.py` - the four card-plan configs generated from `ref/cfg2-1214.json`;
  the deltas printed and checked against 3.3's table.

Not run, and why: no GPU of any kind (no CUDA/HIP binary, no engine, no `nvidia-smi` - the cards
serve other work); the full `pack_gguf.py` build end-to-end needs the 1214 trunk GGUF, which is on
mangonel and off-limits to this run (the pure functions it calls on the drafter side are what
section 1 exercises; the real build is manager item 1).

## 6. GPU tests left to the manager

1. **The repack** (3.2): the xs2 under the generic names (or `--drafter` at `dspark-xs2.json`),
   the `maya-ds4` rebuild, and the pack's start lines - the geometry's fill source, the `t mtp.`
   count, and the first load's per-block DSpark lines.
2. **The room numbers** (2.4): the load's per-block line - with the base's " - the room's bound,
   not the cap" suffix wherever the room bounded a block - each request's CPU-lane line, and the
   per-device `drafter=` bytes, against section 2.3's bounds; the largest safe cap per card falls
   out of these.
3. **The nine arms** (3.4): none / xs2 cap 16 / xs2 cap 32 at 1/2/4 chats, one server start per
   run, the configs of 3.3; the acceptance (DSpark kept/offered), the solo and aggregate tok/s,
   and the off-vs-on answer agreement (reported, never gated - 1017's token-equality gate is still
   unproven, `ref/AB-ds4-dspark-revisit-1017.md:49-57`).
4. **The cap-32 spread arm** (2.5): `SAGUARO_DS4_DRAFT_GPU=0,1,2` at cap 32 if the lead's
   room-bound line fires - the shape that answers the 12-15 OOM directly.
5. **The optional A/Bs**: `SAGUARO_DS4_MARKOV_Q8=1` (the 66 MB markov), cap 0 as the reference.
6. The standing sm_75 build precondition (the cal report's item 6; this branch changes no engine
   source, so the base's build stands).

## 7. Open questions

1. **The box's free VRAM after trunk + EP** - the largest safe cap per card (2.4). Only the load's
   lines answer; section 2.3 bounds the drafter's side exactly.
2. **Whether cap 32 OOMs on 1214 as it did on 12-15** with the MXFP4: the xs2 asks ~0.88 GB less
   on the lead, unmeasured on this trunk's placement; the room-bound line and the
   `DRAFT_GPU=0,1,2` arm are the answers.
3. **1214's acceptance at 1/2/4 chats** - unmeasured; 1017's figures (1.53-1.74 kept, 81-87%) are
   the prior, and the aggregate question (4 chats -2.4% there) is the ship gate.
4. **The xs2's markov embed/head order**: the file names them the engine's way (no w1/w2 mapping,
   1.3), so the cal report's open question 1 does not arise - but the first real drafting run is
   the confirmation (acceptance near 0 with the arms loaded would be the scramble's signature).
5. **Whether the trunk GGUF carries `deepseek41.dspark.*` keys** (the cal report's open question
   3): moot for the geometry either way - the fill gives the same numbers (verified both ways,
   section 5) - but it decides which source the pack's line prints.
6. **The manifest**: `download_gguf.json`'s 1214 `drafter` entry is still the dflash GGUF; if the
   xs2 becomes the shipped drafter, a manifest entry (and a setup preference) is the follow-up -
   a setup change, out of scope here (1.4).
7. **The plan's "~2.4x"**: the exact expert-size ratio is 2.06x (2.1); anything downstream that
   quoted 2.4x should use the file's byte counts.

## 8. Disclosed

* No GPU of any kind: no CUDA/HIP test binary, no engine run, no `nvidia-smi` (the cards serve
  other work); nothing outside the worktree read, listed or written - the mangonel paths appear
  only as the configs' own strings (from `ref/cfg2-1214.json`) and the plan's header.
* The base branch's own REPORT (`ds4-1214-drafter-fit`) is in neither the worktree nor any ref's
  history (verified); the plan's "the report's §2 method" is carried by the cal report's section 3,
  recovered from git `6902973c0a` into `scratch/cal-report.md`, and the base's step-1 commit
  message. The 1017 xs2's `.json` is not in the tree; 1.3's comparison is architecture
  equivalence + format, not a byte diff.
* Relative paths only (the one sanctioned absolute is in the configs' own strings); no `cd`, no
  `git stash`, no `pkill -f`/`pgrep -f`; scratch files under `scratch/` only; the plan names no
  test modules so none were run; no sub-agents; no questions asked.
* This report is force-added past the shared `info/exclude` that names `REPORT-*.md`, the house
  way; `PLAN-ds4-1214-xs2.md` and `ref/` stay untracked; named-path commit, no attribution lines.