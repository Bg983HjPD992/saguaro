# REPORT - k3: SAGUARO_MMQ_DIRECT for Qwen4 (plan: PLAN-k3-qwen4-mmq-direct.md)

Branch `saguaro/q1-k3-qwen4-mmq-direct`, one change commit `df71324b8` + this report. Run unattended on a
CPU-only host: no GPU was touched (no engine, no CUDA/HIP test binary, no nvidia-smi). The plan's measurement
steps (mortar RX 9070 XT, Paul's P40) are GPU runs and are left to the manager - section 5 lists them with the
exact protocol, the log lines to check and the one-line follow-up the P40 result decides.

## 1. What the plan asked, and what this run did

| Plan step | Status |
|---|---|
| Read the WIP commit on `saguaro/qwen4-mmq-direct` | done (section 2.1) |
| Read `./ref/` if present | done - it holds `glm.py`, `ling.py`, `load.py`, `upstream-llama.cpp`: the GLM-5.3 / Ling-3.2 reference forward passes, the lazy GGUF loader and upstream reference sources. Nothing Qwen4- or MMQ-specific; no action taken |
| Read the engine's MMQ_DIRECT paths (cost of the table, exactness) | done (section 2.2-2.4) |
| Measure 2K / 8K / 32K reads on/off, decode unchanged, greedy same, on mortar (9070 XT) and paulish (P40) | GPU run - manager's (section 5.1, 5.2) |
| Make it the default where it wins (engine arch default, env `=0` opts out) | sm_75 (Turing) wired in `df71324b8`; sm_61 (P40) deliberately waits on the manager's measured A/B - the sm_61 table's own rule admits only switches measured on a P40 (section 3) |
| SETTINGS.md row | done (`df71324b8`) |
| Tests | `nv_defaults_test` + `tools/test_settings_doc.py`, both CPU-only, both green (section 4) |

## 2. What I read

### 2.1 The WIP commit

`8ef5d1cf9` on `saguaro/qwen4-mmq-direct` (one commit off `37973cf66`, "WIP: stopped mid-task (Opus block
limit)"): it added `{"SAGUARO_MMQ_DIRECT", "1"}` to `nv_default_env`'s sm_75 table and the matching
`nv_defaults_test` check. Its test file is byte-identical to the one in `df71324b8` (same blob); the code
comment here cites the evidence instead. The branch is superseded by this one (open question 5).

### 2.2 How MMQ_DIRECT works, and its exactness

- The prompt path's experts go through llama.cpp's MMQ (int8, `SAGUARO_PREFILL_MMQ`, on by default when
  built). Without MMQ_DIRECT each 16-expert group is gathered into group buffers (`gather_native_group`,
  `engines/qfn/src/prefill/prefill.cpp:5205`) and the MMQ runs on the gathered copy.
- `SAGUARO_MMQ_DIRECT=1` (`direct_mode()`, `engines/qfn/src/prefill/moe_mmq.cu:709`) makes the pointer-table
  MMQ read each resident expert in its cache slot: the group's `WeightTab` gives the launch each expert's own
  address (`engines/qfn/include/strata/prefill/moe_mmq.hpp:75-80,103-105`). The launch itself - tiles,
  stream-k split, fixup - is the same; only the per-expert base address changes, so every tile is summed in
  the same order: **bitwise the same as gathering**. `prefill_mmq_tab_test` checks the pointer table bit for
  bit against the gathered MMQ (sm_80+; exit 77 below, `engines/qfn/CMakeLists.txt:2144-2158`). `=2` is the
  guard layout with today's gather - the bitwise A/B reference (`fad995175`).
- Per layer, direct applies only when the pointer table covers both products, the gate/up over-read is zero,
  the down over-read fits the 256 B slot guard (`kSlotGuard`), and the blob is exactly `[gate | up | down]`
  (`prefill.cpp:1382-1403`; the start-up log names "N of M layers"). At run time a resident expert with
  guard room is read in place; streamed / ring / peer experts are still gathered compactly
  (`prefill.cpp:5187-5264`); `generate.cpp:25909` logs "prompt MMQ read X of the Y resident experts in their
  slots", and `SAGUARO_MMQ_DIRECT_LOG=1` adds per-stage totals (`prefill.cpp:6304-6313`).
- It sits **on top of** the MMQ path: for the K-quant experts (Qwen4's) that is `SAGUARO_MMQ_KQ=1`, which is
  answer-changing against the FP16 dequant path - but the setup already writes `SAGUARO_MMQ_KQ=1` into every
  Qwen4 and QFN config on every architecture (`saguaro.py:10093,10692`), so on Qwen4 MMQ is already the
  default prompt path and MMQ_DIRECT only removes its gather, bitwise. The live T4 box ran the whole stack
  (KQ+DIRECT+KTAIL+SWIGLU_Q8) as "Exact (KL 0, 0 flips)" with Q4 all reads +2.63 %
  (`docs/DIVERGENCE.md` item 3).

### 2.3 Cost of the table

- **Build option**: `SAGUARO_MMQ_TAB`, OFF by default (`engines/qfn/CMakeLists.txt:104-112`): the nine
  engine instances cost +15 MB of binary, 36-38 MiB of VRAM per GPU on sm_86 and ~70 % of the upstream MMQ
  instances' compile time (175 s of CPU for the nine at sm_86 alone); off, the build's device code is byte
  for byte the one without it. CUDA only - `tab_built()` is false under `__HIPCC__`
  (`moe_mmq.cu:644-650`).
- **The Qwen4 builds already carry it**: the top CMake's Qwen4 ExternalProject passes
  `-DSAGUARO_MMQ_TAB=ON -DSAGUARO_MMQ_TAB_TYPES= -DSAGUARO_MMQ_TAB_KQ_TYPES=q4_k;q5_k;q5_1;q6_k;q8_0`
  (`CMakeLists.txt:2452-2466`), and the manual build `tools/qfn/build.sh <dir> --geo qwen4` goes through the
  same recipe (`build.sh:3-6,14-16`; the q6_k type was added by `831867aaf` for Qwen4's Q6_K downs, layers
  16-39). The engine's own type list is emptied on purpose
  (`CMakeLists.txt:113-116`), so the tab VRAM comes only from `libstrata_kq_tab.so` - opened **only** with
  `SAGUARO_MMQ_KQ=1` and `SAGUARO_MMQ_DIRECT != 0` (`mmq_kq_abi.hpp:13-14`, `mmq_kq_loader.cpp:73-107`),
  "its kernels cost VRAM only then". The libraries land beside the engine (`<dir>/qfn-qwen4/`,
  `build.sh:16`).
- **Fingerprint gate**: the tab compiles only when the fetched llama.cpp tree's `mmq.cuh` scheduler matches
  the mirrored copy's known hash `36e4dc71...`; otherwise the feature turns itself off at configure time with
  a STATUS line (`CMakeLists.txt:1997-2024`) - check the manager's build log (open question 2).
- **Run-time costs**: 256 B guard after each sized expert slot (`generate.cpp:4153,7524-7532`; uniform slots
  keep no guard - the slot's slack covers the over-read), one `prep_group` launch per group zeroing the
  guards and tails (`moe_mmq.cu:726-745`), and the tab library's per-GPU start at load
  (`mmq_kq_loader.cpp:91-104`). Decode reads the blob at the slot head either way - the guard sits after it.

### 2.4 Architecture coverage - why 9070 XT cannot win

`tab_built()` excludes `__HIPCC__`, so on the RX 9070 XT (HIP, gfx1201) `direct_mode()` logs "SAGUARO_MMQ_DIRECT=1
is ignored: this build has no pointer-table MMQ (CUDA with SAGUARO_MMQ_TAB only)" and returns 0
(`moe_mmq.cu:714-717`); the HIP Qwen4 build carries no kq libraries at all (`CMakeLists.txt:2469`). There is no
AMD arch-default entry to make - the switch is a no-op on HIP by design, and the 9070 XT measurement is the
confirmation of exactly that (section 5.2).

### 2.5 Why the setup writes none for Qwen4 (and where it does)

`write_config_qwen4` (`saguaro.py:10692-10694`) merges `SAGUARO_MMQ_KQ=1` + `QF.layout_env(...)`;
`layout_env` adds `T4_ENV` - which carries `SAGUARO_MMQ_DIRECT=1` (`tools/qfn_fit.py:85-86`) - only where every
card is compute capability 7.5, and `PASCAL_ENV` (`qfn_fit.py:108`, no MMQ_DIRECT) on a 6.x box. So the live
Flash-Next/Qwen4 T4 configs run MMQ_DIRECT through their env (since 11-13), while the P40 and 9070 XT Qwen4
configs never get the key - the plan's premise, confirmed.

### 2.6 The Qwen4 side and issue #4's numbers

- Qwen4-35B-A3B: 40 layers, 256 experts top-8, n_embd 2048, moe_intermediate 512 (`tools/qwen4/models.json`).
  The 24 GB ladder rung is `ud-q4_k_xl` (the P40 box's rung); issue #4's box was measured on Qwen4 **Q8_0** with
  every expert in VRAM.
- Issue #4's gather cost: ~147-150 ms a chunk on the 2 x P40 rig - the repo's own pipeline-model fit
  (`c8b68e96c` on `saguaro/issue4-round2`: "b 147 ms = his gather timer, a 0.719 ms a token a card") predicts
  his other three reads within 3 %. That gather is what MMQ_DIRECT removes.
- Qwen4's K-quant family expert types - Q4_K / Q5_K gate/up, Q5_1 / Q6_K / Q8_0 down (`831867aaf`,
  `nv_defaults.cpp:50`) - are all in the Qwen4 build's `strata_kq_tab` list (`q4_k;q5_k;q5_1;q6_k;q8_0`), so
  every layer's expert type has a pointer-table instance; the runtime over-read guard still decides per layer
  (the start-up log names how many of the 40 read in place - the WIP's "40/40" is that log's shape, not yet
  verified on a P40).
- The IQ-family quants (ud-iq1_s .. ud-iq3_xxs, ud-q2_k_xl, ud-q3_k_xl, ud-iq4_*) are native-pack types: the
  Qwen4 build empties the engine's tab list, so they keep the gather even with MMQ_DIRECT=1 (open question 3).
- On sm_61 the MMQ tile for a type is a runtime query (`fits()`, `moe_mmq.cu:438-459`): if llama.cpp's MMQ has
  no tile for Q4_K/Q5_K/Q5_1/Q6_K/Q8_0 on cc 6.1 the engine logs "llama.cpp's MMQ has no tile for ... takes the
  non-MMQ path (#420)" and MMQ_DIRECT is then a no-op there (the layers never enter MMQ). A sibling branch
  (`9944a8562`, not in this branch) builds an sm_61-specific int8 dp4a tile path, `SAGUARO_MMQ_DP4A=1`, for
  exactly that gap - a separate task, noted here only.

## 3. What changed (`df71324b8`)

- `engines/qfn/src/core/nv_defaults.cpp`: `{"SAGUARO_MMQ_DIRECT", "1"}` joins the sm_75 table (gated by
  `SAGUARO_SM75_STACK=0`; a user-set value - including `0` - always wins, `apply_nv_defaults`). Why sm_75 and
  no other arch yet: the live 4x T4 box has run it through its config env since 11-13 (the key is still in
  `T4_ENV` today), it is bitwise the gathered MMQ, and the stack it sits on measured +2.63 % on Q4 reads there
  (`docs/DIVERGENCE.md` item 3). The sm_61 table is deliberately NOT touched: its comment admits a switch
  "only when it is faster there AND its greedy tokens equal the default's" on a measured P40
  (`nv_defaults.cpp:65-74`), and that measurement is the manager's GPU run (section 5.1). The one-line
  follow-up is written out there.
- `engines/qfn/src/core/nv_defaults_test.cpp`: the check the WIP added (byte-identical).
- `docs/SETTINGS.md`: the `SAGUARO_MMQ_DIRECT` row's default is now "off; on on a compute-7.5 card (K3; ...)"
  with the opt-out note; the `SAGUARO_SM75_STACK` row's member list names it.
- `docs/FEATURES.md`: the Turing entry's `SM75_STACK` member list + a K3 sentence.
- `docs/DIVERGENCE.md`: item 3's "off by default" now carries the sm_75 parenthetical (kept true).
- Untouched on purpose: `tools/qfn_fit.py` (the setup keeps writing `SAGUARO_MMQ_DIRECT=1` in T4_ENV -
  belt-and-braces beside the engine default, as its comment says; `test_setup_qfn` pins the generated config),
  `serve/qfn_engine.py` (no `engines/qfn/serve/server.py` change, no re-extract owed), the CMake options
  (the Qwen4 builds already pass `SAGUARO_MMQ_TAB=ON`).

The sm_75 default reaches T4 boxes only with an engine build containing this commit; live T4 behaviour is
unchanged either way (their configs already set the key).

## 4. Tests run (CPU-only, one at a time) and results

1. `nv_defaults_test` - built exactly as its CMake target names
   (`g++ -std=c++17 -Wall -Wextra -I engines/qfn/include engines/qfn/src/core/nv_defaults_test.cpp
   engines/qfn/src/core/nv_defaults.cpp -o scratch/nv_defaults_test`, g++ 14.2.0): **OK** - the new
   `SAGUARO_MMQ_DIRECT` check, `SAGUARO_SM75_STACK=0` emptying the table / `=1` changing nothing, and
   sm_60 / sm_61 / sm_70 / sm_86 untouched (sm_61 still empty).
2. `python3 tools/test_settings_doc.py`: **Ran 6 tests ... OK** (the edited rows stay documented; the checked
   engine-name list is stable).

Not run: no GPU test of any kind (no engine, no CUDA/HIP binaries - the cards serve other work); no setup
test modules (the plan names none and this change touches no setup path). The GPU list is section 5.

## 5. GPU tests left to the manager

Both boxes per the plan's rules: mortar - `ssh mortar` with
`SSH_AUTH_SOCK=/home/ken/.ssh/ssh_auth_sock`, stop production `sudo -n systemctl stop saguaro` and start it
after, a CLAIM line in its `/tmp/gpu-status` removed after; paulish - **GPU 1 ONLY, never GPU 0**, unload
production `curl -s -X POST http://127.0.0.1:8080/api/models/unload/qwen4-35b-a3b` before and reload after
with one request, stop at once if Paul's own requests arrive. Use `/opt/llm/saguaro-beta` or a build dir of
your own, port 8095; never modify `/opt/llm/saguaro`.

### 5.1 Paul's P40 (the deciding measurement)

- Build (if the box's Qwen4 engine is not already the tab build): `tools/qfn/build.sh <dir> --arch 61 --geo
  qwen4` with a CUDA **12.x** toolkit (CUDA 13 refuses Pascal; `build.sh:9-13`). Confirm the engine's CMake
  log carries `SAGUARO_MMQ_TAB on: pointer-table MMQ in strata_kq_tab for q4_k;q5_k;q5_1;q6_k;q8_0`
  (`engines/qfn/CMakeLists.txt:2115`) and that `libstrata_kq.so` + `libstrata_kq_tab.so` sit beside the
  engine (`build.sh:16`; open question 2).
- A/B: `SAGUARO_MMQ_DIRECT=1` vs `=0` (and `=2`, the guard-layout gather, as the bitwise A/B reference),
  `SAGUARO_PREFILL_TIMING=1`, reads at 2K / 8K / 32K tokens, interleaved on/off pairs with a noise arm
  (the house shape: `tools/card_tests/p40_sweep.sh`, 5 pairs a switch). Gates, as the plan names them:
  reads faster (the `gather` / `dequant` / `wait copy` marks shrink - issue #4's timer put the gather at
  ~147 ms a chunk on this rig), **decode unchanged**, **greedy tokens identical** (bitwise by construction -
  any difference means the gate failed, stop).
- Engine log lines that say the switch is live: `pointer-table K-quant prompt kernels from ...
  (SAGUARO_MMQ_DIRECT=1)`; `prompt MMQ reads resident experts in place (SAGUARO_MMQ_DIRECT=1): N of 40
  layers`; per read, `prompt MMQ read X of the Y resident experts in their slots (SAGUARO_MMQ_DIRECT)`;
  `+256 B guard per sized slot (SAGUARO_MMQ_DIRECT)`; `SAGUARO_MMQ_DIRECT_LOG=1` adds per-stage totals.
  `SAGUARO_MMQ_DIRECT=1 is ignored: this build has no pointer-table MMQ` means the build lacks the tab -
  rebuild, do not measure. `llama.cpp's MMQ has no tile for ... (cc 61 ...)` means MMQ itself does not run
  for that type on sm_61 and MMQ_DIRECT is then a no-op on the P40 - report it (then `SAGUARO_MMQ_DP4A`,
  `9944a8562` on the sibling branch, is the P40 lever; separate task).
- **If it wins** (reads faster, greedy identical): the follow-up is one line - add
  `{"SAGUARO_MMQ_DIRECT", "1"},` to the `mj == 6 && mn == 1` branch of `engines/qfn/src/core/nv_defaults.cpp`
  (gated by `SAGUARO_SM61_DEFAULTS=0`), extend `nv_defaults_test.cpp`'s sm_61 checks (the table stops being
  empty; the `=0` / `=1` checks follow), and the SETTINGS.md Pascal section + the MMQ_DIRECT row. That is the
  table's own admission rule satisfied.
- **If it loses or is a wash**: leave sm_61 as is; the report of the numbers is the deliverable.

### 5.2 Mortar RX 9070 XT (the no-op confirmation)

Expected: the engine logs `SAGUARO_MMQ_DIRECT=1 is ignored: this build has no pointer-table MMQ (CUDA with
SAGUARO_MMQ_TAB only)` and nothing else changes - the HIP build has no pointer table and no kq libraries
(section 2.4). Confirm with `SAGUARO_PREFILL_TIMING=1`: 2K / 8K / 32K reads on/off identical to the last
digit, decode unchanged, greedy identical. No default is possible or needed for AMD (`arch_defaults.cpp` has
no entry to add - the switch is ignored before any table consult).

### 5.3 Optional T4 spot check (not in the plan; cheap)

On the T4 box with a build containing `df71324b8`: with the config's env unchanged nothing moves (it already
sets `=1`); with the key dropped from the config the engine's sm_75 default now sets it - the start-up line
names `MMQ_DIRECT` among the switches, and a read still logs "N of M layers" with greedy tokens identical.

## 6. Open questions

1. The P40 A/B result decides the sm_61 table entry (section 5.1) - the plan's "default where it wins" for
   Pascal is deliberately not wired ahead of that measurement.
2. Does the manager's build tree's `mmq.cuh` match the mirrored scheduler's fingerprint (`36e4dc71...`)? If
   not, `SAGUARO_MMQ_TAB` turns itself off at configure time and every DIRECT run on that build is a no-op
   (the configure log says so).
3. The IQ-family Qwen4 quants (ud-iq1_s .. ud-iq3_xxs, ud-q2_k_xl, ud-q3_k_xl, ud-iq4_*) have no
   pointer-table instance in the Qwen4 build (the engine's `SAGUARO_MMQ_TAB_TYPES` list is emptied there), so
   they keep the gather even with MMQ_DIRECT=1. Worth refilling that list for builds meant for those quants?
   It costs ~37 MiB VRAM a GPU and the nine instances' compile time on every such build.
4. After a P40 win, should the setup also write `SAGUARO_MMQ_DIRECT=1` into the Pascal env (belt-and-braces
   like T4_ENV, `test_setup_qfn` pinning the generated config), or is the engine default enough?
5. `saguaro/qwen4-mmq-direct`'s WIP (`8ef5d1cf9`) is superseded by `df71324b8` (same test file, better-
   sourced comment): drop the branch or merge it.
6. A HIP pointer-table port would be needed before AMD could ever read K-quant experts in place
   (`moe_mmq_tab.cuh` is CUDA-only); out of scope here - the 9070 XT run only confirms the no-op.