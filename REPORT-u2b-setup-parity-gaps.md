# REPORT - u2b: closing the gaps between the stock setup and mangonel's live configs

Branch `saguaro/q1-u2b-setup-parity-gaps`, base `b2b2f7157` (CHANGELOG: U2, T3). Three commits of product change
plus this report:

- `8cdaa086d` - step 1: the QFN split's recommended context is the YaRN reach (1M) wherever the elastic K/V makes
  it free; else the split's 262144.
- `4bd32e7e4` - step 2: GLM Maya-L asks for the 1M its engine's elastic caches make free at the load.
- `a1a4f2def` - step 3: the Inkling 2 Mini config is keyed on the card selection too (`-gpu01` / `-gpu23`).

No GPU was used; nothing outside the worktree was read, written or listed (the live configs at
`/opt/llm/saguaro/configs/` are therefore still not diffed - Open question 1). The U2 report the plan points at
(`REPORT-u2-setup-parity-mangonel.md`) is not in the working tree - the repo-root convention dropped it
(`51d7bff9a`) - so it was recovered from git history (`git show 51d7bff9a^:REPORT-u2-setup-parity-mangonel.md`)
and kept at the worktree root as `./U2-REPORT.md`, untracked, as the plan directs. Its generated configs under
`scratch/u2-generated/` did not survive; the report's own per-model summary is what this run worked from.

Owner rules applied throughout: every engine gets 1M context with elastic memory (a context not in use costs
nothing); the stock setup must be able to write mangonel's production configs (no hand configs).

## 1. Step 1 - Qwen3.8-Flash-Next: the split's default is the live 1048576 where the K/V is free

**Why the gap existed.** `qfn_fit.plan()` laid splits out at a hard `SPLIT_CONTEXT = 262144`; the live 4 x T4
box was raised by hand to 1048576 (U2 section 1). The engine's per-conversation elastic YaRN makes a context the
conversation does not fill cost no cards - the pinned K/V is RAM, ~12.7 KB a token (`KV_BYTES`, the engine's own
measured figure) - so the recommendation is a RAM question, which is what the plan said to check.

**What changed** (`tools/qfn_fit.py`):

- `split_recommended_context(ram_gb, quant, tier)`: the split gets `CONTEXT_MAX` (1048576) wherever
  `(tier or 0) + kv_pinned_gib(1048576, SPLIT_PARALLEL) <= ram_gb - RAM_SYSTEM_GIB` - qfn_context_cost's own
  boundary, the pinned K/V of a full context at the layout's default answers at once (`SPLIT_PARALLEL = 2`,
  24.75 GiB at 1M) fitting in the RAM the expert tier and the system leave - else the split's 262144; RAM unread
  (0) keeps 262144 too. One card keeps its measured 65536 (prompts up to 60K tokens there, `DEFAULT_CONTEXT`).
- `plan()` hoists the `--resident-budget-gib` figure above the context (the check and the config share one tier)
  and asks the new rule for the split's; the slow scale-down (32K, `--kv-resident 4096`, drafting off) is
  unchanged, and `turned_off` now names what the RAM would have served ("a 32K context instead of 1M").
- `ctx_label()` - the plan's lines say the context in saguaro.py's words ("1M" / "256K"); the old
  `ctx // 1024` printed "1024K" at the reach.

**What the rule gives on the real shapes** (all verified by running `plan()`):

| PC | tier | split's context |
| --- | --- | --- |
| 4x T4, 252 GB (the live box: the page cache holds every quant's experts) | none | **1048576** |
| 4x T4, 128 GB, UD-Q4_K_XL (123.7 GB of files + 20 spare fit the cache) | none | **1048576** |
| 4x T4, 128 GB, Q8_0 (175.3 GB: the 108 GiB tier pins beside it) | 108 | 262144 |
| 4x T4, 96 GB (any quant: the 76 GiB tier pins beside it) | 76 | 262144 |
| RAM unread | - | 262144 |
| any split, slow cards (32K scale-down) | - | 32768, said |

A fresh `--setup --model qwen3.8-flash-next` on the live box's shape now writes the live config's own
`--max-context 1048576` - `LiveT4Parity` compares it against the embedded live args again (it was an intended
difference before; the class note now says so), and the pinned 4x T4 256 GB test compares `--max-context` too.

**Considered and not taken:** a "largest that fits" ladder (Qwen4's `default_context` shape: 1M, then 512K, then
256K). The plan asked for 1M where free with the split's 262144 as the floor, and the narrow band where 512K's
K/V (12.4 GiB at 2) fits but 1M's does not keeps the pre-u2b answer; the menu offers 512K either way and the cost
line prices it. Open question 4 asks the owner whether the ladder should be the rule.

## 2. Step 2 - GLM Maya-L: 32768 was data, not a limit

**Why the gap existed.** `recommended_context` (saguaro.py:2392) reads `MODELS[quant]["context"]`, gated on
`min_ram_gb` / `min_vram_gb`; only Maya-XS-IQ1_S carried one (131072, for its 64 GB / 24 GB specs), so Maya-L -
and every other Maya quant - fell to `DEFAULT_CONTEXT = 32768`. The GLM menu already reached 1048576; the
recommendation just never asked for it.

**The engine supports it elastically** - the evidence the plan asked for before giving the live 1M:

- CHANGELOG 1.2.5: "The 1M context costs nothing until it is used" - `SAGUARO_GLM_ELASTIC` unset means on: the
  pinned latent cache starts empty and grows a granule at a time as a conversation reaches past it, a 20K read at
  1M ran 0.99x the 32K time with 0 MiB pinned at the load; 1.2.7 extended the elastic path to AMD's ROCm VMM and
  the setup stopped writing `SAGUARO_GLM_ELASTIC=0` into AMD configs.
- `docs/BENCHMARKS.md:23`: Maya-L IQ3_S at 1M context, MTP, on the 4 x Tesla T4 16 GB / 251 GB box's own shape -
  17.3 tokens/s decode (16.4-17.8), 145 / 364 tokens/s prefill. The live config's model, measured.
- The house rule the `CONTEXTS` comment already states: positions the chat does not use cost no VRAM.

**What changed:** `MODELS["Maya-L"]` gains `"context": 1048576`, ungated. Ungated on purpose: a context not in
use costs nothing at the load, so there is no PC that should be talked out of the recommendation - the RAM only
enters when a conversation fills (the latent cache is ~12 KB of RAM a context token, ~12.6 GB at a full 1M, per
the `KV_STREAMING` comment), and the menu's smaller sizes avoid that; a PC that wants less picks less. The Mac
keeps its measured 131072 (`recommended_context`'s metal branch, `GLM_METAL_CONTEXTS`). `docs/MODELS.md`'s
context-menu paragraph says the new default and what it costs.

**What limits it** (the plan's "say what limits it if not" - it does support it, so the limits are the honest
ones): a full 1M conversation pins ~12.6 GB of RAM (only once filled); VRAM is the resident window plus the
elastic base (250 MiB a card, pooled - `src/core/glm_model.cu`); past the trained reach the answer is
extrapolation, which the engine says plainly; the Mac is measured to 128K.

**Not changed:** the other Maya quants (S, S24, M, M-Derisked, XS) keep their defaults - XS its gated 131072, the
rest 32768. The elastic path is per-engine, not per-quant, so they could ask for the reach too; the plan scoped
this step to Maya-L, the live quant. Open question 3.

## 3. Step 3 - Inkling-2-Mini: one config per card selection

**Why the gap existed.** `ik2_config_path` keyed a config on the GGUF file alone, so `--gpus 0,1` and `--gpus 2,3`
of the same file wrote the SAME `saguaro-inkling-2-mini.json` - the second pair's setup overwrote the first's
layout, env and key. Mangonel's live box works around it with hand-named `saguaro-inkling-2-mini-gpu01.json` /
`-gpu23.json` (U2 section 1 and open question 3), which the owner's rule forbids.

**What changed** (`saguaro.py`):

- `ik2_config_path(gguf, cards=None)`: with cards, the name carries them -
  `saguaro-inkling-2-mini-gpu<the indices, sorted and joined>.json` (`-gpu01` / `-gpu23` / `-gpu2`), a file of
  your own `...-<its name>-gpu<the indices>.json`. The suffix order is the live box's own hand naming, so its
  files are found as they are and a setup updates them in place.
- Finding order: the suffixed file's own where one is there; else a base-named config whose `"gpu"` is exactly
  these cards is adopted in place (the one file a setup before u2b wrote for the pair that ran last keeps its env,
  host and key, and no stray `-gpuXX` file appears beside it); else the suffixed path is what a setup writes.
  `cards=None` keeps the base name - the Strata test's call and any other caller that has no cards in hand.
- `write_config_ik2` hands it `pc`'s card indices. The Mac's `-metal` config (its own `locate`), the listing and
  rename machinery (`config_names`, `serve/models.py`, `serve/model_api.py`) are untouched - the new names are
  ordinary configs of the family, and the Models page shows one Inkling entry per pair.

**Tests** (`tools/test_setup_ik2.py`, 70 OK): the one-card and AMD-quant names carry the suffix;
`test_the_config_follows_the_cards` is now the per-selection shape (the pair's config beside the one card's, the
one card's env untouched, a hand `--chunk` and the api_key kept within a selection);
`test_two_pairs_keep_two_configs` pins the live box's shape - `-gpu01` and `-gpu23` beside each other, the
base-named config adopted by the pair whose cards it holds (its key with it), the other pair's file found as it
is. `docs/SETUP.md` and `docs/INKLING2-MINI.md` say the new name.

## 4. Step 4 - every other delta the U2 report found, classified

The report's own conclusion was that no setup writer needed a change and the gaps were data and access; with
steps 1-3 that held true - the three setup-fixable data gaps it named (the GLM context recommendation, the
two-config Inkling naming, and the QFN split's context) are exactly what steps 1-3 fixed. The rest:

| delta (U2 report) | classification | action |
| --- | --- | --- |
| QFN `--max-context` 262144 vs live 1048576 | setup recommendation, not a limit | **fixed, step 1** |
| GLM Maya-L `--max-context` 32768 | setup data (`MODELS` key missing) | **fixed, step 2** |
| Inkling: both pairs one config file | setup naming | **fixed, step 3** |
| QFN `--vram-reserve-mib` 512 vs live 700 | intended: the display rule (no display on a compute-only T4); the live box holds its pre-1.2.1-A setup-time 700, which a setup again keeps | none (open question 6) |
| QFN: no `--resident-budget-gib` | intended: 252 GB - the page cache holds the experts; the live config has none either | none |
| QFN env: `SAGUARO_BATCH_READS_OVERTAKE`, `SAGUARO_PARK_STAGING_MIB` not written | intended: read nowhere in engine or server (dead keys) | none |
| QFN env: `SAGUARO_GDN_KEYHEAD=1` vs the ref's "<removed>" | intended difference: the documented sm_75 opt-in, pinned by `LiveT4Parity` | none |
| QFN Q8_0's per-quant rows (BF16_TC_SKIP, SELECT_SM75, load-register/spill, prompt-cache, pipe) | intended: ported FROM the live Q8_0 ref in U6 | live diff owed (access, Q1) |
| QFN paths / port / log / installer block | intended: this machine's | none |
| GLM: no `env` at all on CUDA | intended by design: the class-env design is QFN's, measured from the two live QFN refs | live diff owed (access, Q1) |
| DeepSeek: no GSQ-RCO IQ2_XS in `DS4_QUANTS` | data gap: the repo carries no pins for a DS4 GSQ-RCO repo (only the QFN GSQ-RCO pins, `tools/qfn/download.json`, a different model's files; `tools/test_smoke_profiles.py`'s SIX names confirm the deploy runs "DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XS"). sha256s cannot be invented | open question 2 |
| DeepSeek `--tp 2`, `--vision off`, `--reserve-mib 512` | intended: the `min(2, gpus)` rule, the tower's card rule, the display rule | none |
| MiniMax `--dspark off` | intended by design: until this PC's calibration | none |
| Inkling sample's hand extras (`CUDA_DEVICE_ORDER`, `SAGUARO_IK2_STATS`, `SAGUARO_IK2_SLOT_DIR`) and the sample's older `--drafting` | hand tuning beside a committed sample; the setup writes none of them by design | none |
| U2 open question 4 (the ledger's state-file location) | owner decision carried over: U2 chose `<install>/var/state/token-savings.json`; the plan's example ("<Saguaro-data>/state/") would be a one-line change if it meant the shared data folder | open question 5 |

No further setup-fixable delta remained: the two that were fixable without the manager's data (the GLM context,
the Inkling naming) and the one that was the plan's own subject (the QFN context) are steps 1-3.

## 5. The stock commands for mangonel, after u2b

The models are already on disk, so the setup finds them (no download); `--yes` skips the questions:

```sh
./saguaro.sh --setup --model qwen3.8-flash-next                      # now writes --max-context 1048576, the live box's own
./saguaro.sh --setup --model Qwen3.8-Flash-Next-Q8_0                 # same rule (128 GB of RAM would keep it at 262144)
./saguaro.sh --setup --model glm-maya-l                              # now writes --max-context 1048576
./saguaro.sh --setup --model DeepSeek-V4.1-Flash-1017 --ds4-quant gguf-iq2_xxs
                                                                     # still the closest OFFERED quant to the live GSQ-RCO IQ2_XS (Q2)
./saguaro.sh --setup --model MiniMax-M3.1-Flash-Maya-S               # unchanged: 262144 recommended
./saguaro.sh --setup --model Inkling-2-Mini-UD-Q4_K_XL --gpus 0,1    # -> saguaro-inkling-2-mini-gpu01.json
./saguaro.sh --setup --model Inkling-2-Mini-UD-Q4_K_XL --gpus 2,3    # -> saguaro-inkling-2-mini-gpu23.json (its own file)
```

On the live box the two Inkling commands find the hand-named files where they are and update them in place; a
machine whose setup wrote the one base-named config has it adopted by the pair whose cards it holds.

## 6. Tests and results (one module at a time, TMPDIR=scratch/tmp, no GPU)

The plan's bar - every `tools/test_setup_*.py`, 18 modules:

- OK: `all_gpus` 4, `amd` 37, `buildlog` 6, `data_folder` 14, `download` 5, `ds4` 84, `hy4` 35, `ik2` 70,
  `intel` 14, `memlock` 9, `mm3` 31, `qfn` 178 (+1 skip - the `ref/live-ud-q4.json` check, `ref/` not in the
  repo), `qwen4` 94, `server_settings` 11, `vswhere` 10, `tui` 25.
- `dash` 45: the plan's allowed set - the 3 `GraphModes` braille goldens and the `Start` test (the latter flaps
  between runs: four full runs of the module passed it twice, failed it once and errored it once; the same set
  the U2 report and `REPORT-u5b-saguaro-data-rebase.md` document).
- `ling` 37: 1 pre-existing intermittent failure - `Steps.test_model_step_checks_the_sha256`: `sha256_checked`
  caches in `.maya-verified.json` keyed on size + mtime and this box is ZFS with coarse mtime ticks, so two
  same-size writes in one tick read as verified. Not in the plan's allowed list, but not from this change either:
  the u2b diff touches no sha256, model-step or ling path, the U2 report A/B'd the same test at base
  (rate-identical, 10/20 vs 13/20), and here it fails 5 runs in 6 - intermittent, as documented.

Modules outside the bar that the change touches, run as due diligence:

- `tools.test_qfn_fit` 53 OK (step 1's rule: the new `SplitContext1M`, the live-split and policy-matrix rows,
  the slow-zone line), `tools.test_maya_models` 58 OK, `serve.test_think_budget` 11 OK (step 2's
  `GlmMayaLContext`), `serve.test_models` 66 OK and `serve.test_new_engines_ui` 46 OK (step 3's names through
  the listing machinery), `tools.test_setup_all_gpus` + `tools.test_setup_memlock` 13 OK (step 1's constants).

No GPU runs, by constraint - see section 7 for what the manager owes.

## 7. GPU tests owed (none were run here)

- One start + a short prompt + a stop per written config on the T4 box, each against its real engine:
  - QFN UD-Q4_K_XL and Q8_0 at the new 1M default (the engine's YaRN 4x path at 1M is what the live box ran, but
    a fresh config's start is the run);
  - GLM Maya-L at 1M (`docs/BENCHMARKS.md:23` is the measurement; a fresh `saguaro-l.json` start confirms the
    written config - and with `SAGUARO_GLM_ELASTIC` unset, the 0 MiB-pinned-at-load INFO line);
  - Inkling `-gpu01` and `-gpu23` (the two-pair shape, both starts on the one box);
  - the adoption path on a machine whose setup wrote the base-named Inkling config (its next start reads the
    adopted file).
- The ledger migration rehearsal from U2 section 5 still stands (unchanged by u2b).

## 8. Open questions (the manager's and the owner's calls)

1. **The live diff still needs access** (U2 Q1/Q3): `/opt/llm/saguaro/configs/*` is outside the worktree, and no
   live copy of Q8_0, GLM Maya-L, DeepSeek, MiniMax or Inkling is in the repo. Diff each live config against a
   fresh setup's output (the U2 generator's shape, or `--no-start` setups on a copy of the box's shape) and
   confirm the setup side is what production should run. UD-Q4 is verified in-repo; u2b removed its one tuning
   delta (`--max-context`).
2. **DeepSeek's GSQ-RCO IQ2_XS pins** (U2 Q2): the setup's table cannot produce the exact live file without its
   pins (repo, revision, sizes, sha256s) as a manifest entry (U8-style), and the repo carries none for a DS4
   GSQ-RCO repo - the hashes cannot be invented. Until then: `gguf-iq2_xxs` (the closest offered quant, generated
   above) or a hand import (`--gguf-dir` / the import-model path).
3. **The other Maya quants' context** (new, step 2): the elastic path is per-engine, so Maya-S / S24 / M /
   M-Derisked could ask for the 1M reach too (the RAM-when-filled figure is the same ~12.6 GB whatever the
   quant). The plan scoped step 2 to Maya-L, the live quant; say the word and the other keys are one line each.
4. **The QFN 512K band** (new, step 1): where 1M's pinned K/V does not fit but 512K's does, the split recommends
   256K (the pre-u2b floor); Qwen4's "largest that fits" would say 512K. The menu offers 512K either way and the
   cost line prices it. If the owner wants the ladder, `split_recommended_context` is the one place.
5. **The ledger's state-file location** (U2 Q4, carried): `<install>/var/state/token-savings.json` as chosen;
   the plan's example ("<Saguaro-data>/state/") would be a one-line change (`STATE_DIR` / `state_path`) if it
   meant the shared, movable data folder.
6. **`--vram-reserve-mib` on the live box**: a fresh setup writes the display rule's 512; the live config holds
   its setup-time 700 (pre-1.2.1-A), which a setup again keeps. If mangonel should run 512, swapping the live
   config for the fresh one does it; if 700 is wanted, it stays a hand value.

## 9. Notes

- No CHANGELOG entry: the plan does not ask for one and U2's went in as its own commit (`b2b2f7157`); a u2b line
  belongs to the release's changelog pass.
- `./U2-REPORT.md` (recovered from git history, section above) stays at the worktree root untracked, per the
  plan; the repo-root convention drops agent report files from commits (`51d7bff9a`).
- This report is force-added past the ambient exclude (`REPORT-u2b-setup-parity-gaps.md` is listed in
  `.git/info/exclude`), per the run instructions and the house convention.
- Commits carry no attribution lines; `git add` named the changed files only.