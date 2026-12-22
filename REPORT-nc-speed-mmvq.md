# REPORT - nc-speed-mmvq: NemoChonk's decode GEMVs on per-arch rows-a-warp tables

PLAN-nc-speed-mmvq.md.  Branch `saguaro/q1-nc-speed-mmvq`, base `b1de39fc1` (saguaro/q1-int-nc-14).

- **50cd5b905** - piece 1: the tables and the off-card parity test (`models/nemochonk/kernels/mm_il_table.hpp`,
  `models/nemochonk/tests/mm_il_table_test.cpp`, the registration in `models/nemochonk/CMakeLists.txt`).
- **356ff9ce4** - piece 2: the dense Q8_0 GEMVs take the card's table (`kernels/mm.cu`'s `mm` and
  `mm_q8_multi`).
- **50d32fe0b** - piece 3: the experts' GEMVs take the card's table (`moe/moe_gpu.cu`'s `launch_gemv`, the
  MXFP4 IL variant's RPW named per card).
- **d0906c37d** - piece 3 fix: an expert-mode call declines the per-row kernel when a Q8_0 cell names more
  rows than one item has (the cell is the dense GEMV's activation rows; an expert's item has one).
- **6850f6b78** - piece 4: the on-card bit parity test (`tests/mm_gemv_parity_device_test.cpp`, label
  nemochonk-device, built not run) and its registration.
- **b85e46c12** - the piece-3 fix's comment citation corrected (`moe_gpu.cu:1043-1047`, `:1061-1065`;
  comment only).

CPU + build only, as the plan asks: no card time was spent; the card runs below are the manager's.  The
step/launch structure is untouched (nc-speed-graphs' job) - only the geometry a launch picks changed.

## 1. What the tables do

Today the family's decode GEMVs pick their rows-a-warp geometry from a fixed rule per row count
(`mm.cu`'s 1 / 4 / 8, `moe_gpu.cu`'s stage rule on the MXFP4 experts).  The plan's port (R3 of
ref/UPSTREAM-nemochonk.md; QFN IS THE REFERENCE) gives the tree's QFN-shaped call to the family's own
kernels: a **pure header**, `kernels/mm_il_table.hpp`, holding the per-arch tables, the lookup
(`rows_for` / `gemv_rows`), the per-card keys, the env overrides and the tune hook - while the launch side
asks it and declines to the old kernels when the table says 0.  The shape is QFN's call for call:

| QFN (the reference) | NemoChonk (this port) |
|---|---|
| `mmvq_il_table.hpp`'s tables / `kIlArch` / env rows / `rows_for` / switches (`engines/qfn/include/strata/kernels/mmvq_il_table.hpp:33`, `:74-79`, `:196-205`, `:206-236`, `:239-274`, `:281-297`) | `mm_il_table.hpp`'s `kGvRows_75/_61/_1201` / `kGvArch` / `env_rows` / `rows_for` / `il_on` (the one switch rides in `gemv_rows`) |
| `native_mmvq_il_rows_for` / `il_cc` / tune / `native_mmvq_il_supported` / `native_mmvq_il` (`engines/qfn/src/kernels/cuda/native_mmvq.cu:3447-3449`, `:3451-3468`, `:3470-3472`, `:3523-3528`, `:3530-3567`) | `il_cc()` in both `.cu` files (`mm.cu:46`, `moe_gpu.cu:940`) / `il_table::tune_slot` / `gemv_rows`'s decline-to-0 / the launchers' `r == 0` fall-through to the old dispatch |
| `arch_kernel_map_test.cpp`'s fork/exec env scenarios | `tests/mm_il_table_test.cpp`'s scenarios (default / off / envrow / envbad) |

**The rule every cell obeys** (docs/MMVQ_IL_TABLE.md:6-8): a cell changes how many rows share a warp and
nothing else - each output row's dot is the same products in the same order - so every cell is bitwise the
old dispatch's output whatever it says.  A table is only speed.  The piece-4 card test is the pin of that
rule on the kernels' own bits.

**The card key** is the compute capability `major * 10 + minor` on CUDA (the T4's 75, the P40's 61), the
`gfx1201` family name on HIP (`moe_gpu.cu:953-957`); every other card - and the fake's / a cardless query's
0 - takes the old fixed dispatch (QFN gives unmeasured sm_80+ cards its shared table; the family has none
yet, and the old dispatch is the safe side).

**The cells** (one row per quant type, by rows class x the five n_out classes - QFN's
`mmvq_il_table.hpp:241`):

- **Q8_0 (type 8)** - the activation rows a warp, one of 1 / 4 / 8 (`mm.cu`'s `kGvRows` family); a cell must
  cover the call's rows (`gemv_rows` holds that guard - `mm_il_table.hpp`'s `rows_valid`), else the old
  dispatch runs.  Rows classes: 1 row / 2-4 / 5-8 (past 8 the tiled kernel takes the rows - no table reads
  them, `mm.cu:449`).
- **MXFP4 (type 39)** - the output rows a warp: 2 / 4 the family's rows kernel's RPW
  (`moe_gpu.cu`'s `gemv_mx_rows_kernel`, QFN's MMVQ shape, documented bit-identical to the per-row kernel at
  `moe_gpu.cu:1069-1073` - the MXFP4 IL variant the plan says to cover, which the family already carries and
  the table now names per card), 1 the per-row kernel, 0 the old stage dispatch (`launch_stage`'s in-keyed
  rule).  The rows kernel's alignment gate (`w_row % 4`, `moe_gpu.cu:1178`) stays: an unaligned matrix falls
  through to the per-row kernel, exactly as the stage kernel's own fall-through does.  Every published shape
  passes the gate (the up's 408-byte and the down's 2176-byte rows).
- **The experts' mode** runs one activation row an item, so their cells live in the rows class 0; a Q8_0
  cell of 4 / 8 is the dense GEMV's activation rows and an expert-mode call declines it to the old dispatch
  (the piece-3 fix - `gemv_kernel`'s R > 1 would read the activation rows past the item's and write the
  slots past them, `moe_gpu.cu:1043-1047`, `:1061-1065`).

**What ships**: every card's table carries the T4's measured shapes pinned (c85644154: the experts' GEMV up
76 -> 131, down 91 -> 148 GB/s; the dense 1 / 4 / 8 are the old dispatch's own per-row-count choice,
11a816e43) - so no card's bits move at the default.  The P40's (sm_61) and the 9070 XT's (gfx1201) tables
are design defaults off-card until the manager's on-card sweep reads them (QFN ships `kIlRows_61`'s Q8_0 row
the same way, `mmvq_il_table.hpp:74-79` - "Not card-measured yet ... this row is speed alone").

## 2. The one switch and the levers

- **`NEMOCHONK_MMVQ_IL=0`** - the plan's one switch: the old fixed-geometry kernels everywhere; the tables,
  the env rows and the tune hook all decline (QFN's per-card switches' shape, `mmvq_il_table.hpp:281-297`;
  the family's own `NEMOCHONK_GV_STAGE` / `NEMOCHONK_MMQ` idiom).  Unset or any other value: the table path.
  Read once per process (`il_on()`); the off-card test's `off` scenario pins it.
- **`NEMOCHONK_MMVQ_IL_ROWS="type:rc:r0,r1,r2,r3,r4;..."`** - overrides one row (rc = the rows class 0-2)
  of every card's table: the manager's off-card retuning and the tests' lever, the same no-rebuild override
  QFN ships (`mmvq_il_table.hpp:206-236`).  Values must be 0 / 1 / 2 / 4 / 8; malformed entries are ignored
  with a note (the test's `envbad` scenario).
- **`il_table::il_tune(type, rows)`** - the tune hook (QFN's `native_mmvq_il_tune`,
  `native_mmvq.cu:3470-3472`): force rows a warp for one type, every GEMV of that type takes it (0: the
  table).  Tests and benchmarks drive every geometry through it in one process - the piece-4 card test does.
- **`NEMOCHONK_GV_STAGE`** keeps its meaning, narrowed: it governs the decline path (a cell of 0) only - a
  table cell that names rows wins over it (`moe_gpu.cu:1139-1141`).

The env gates ran green: `tools/check_env_ban.py` rc 0 (3138 reads, all in the allowlist) and
`tools/gen_env_switch_table.py --check` rc 0.  The ban's allowlist is `SAGUARO_*`-scoped and the
NemoChonk family's switches (`NEMOCHONK_GV_STAGE` / `NEMOCHONK_MMQ` / `NEMOCHONK_SYNC` ...) carry no
entries in `serve/env_switches.py` or `config/env_reads_allow.txt` - the new switch rides the family's own
idiom, not the SAGUARO registration.

## 3. The files

- `models/nemochonk/kernels/mm_il_table.hpp` (new, 198 lines) - the tables, the lookup, the keys, the env
  overrides, the tune hook, `rows_valid`'s guard and `gemv_rows`'s one rule; pure (no CUDA), so the
  launchers and the off-card test share the pinned decision.
- `models/nemochonk/kernels/mm.cu` - `mm`'s GEMV branch (`:449-468`) and `mm_q8_multi` (`:529-539`) ask
  `gemv_rows` (the group's cell at the widest segment's n_out); 0 falls through to the old per-row-count
  choice.  `il_cc()` at `:46`.
- `models/nemochonk/moe/moe_gpu.cu` - `launch_gemv` (`:1163-1201`) asks `gemv_rows` (the experts' lookup's
  row count is 1): the MXFP4 rows kernel at 2 / 4 behind the alignment gate, the per-row kernel at 1, an
  expert-mode call declines a Q8_0 cell above 1, 0 falls through to `launch_stage` then the old R-by-T
  choice.  `il_cc()` at `:940`.
- `models/nemochonk/tests/mm_il_table_test.cpp` (new, 249 lines) - the off-card half: every card's map
  printed, the invariants pinned (the defaults equal the old dispatch's choice, the guard, the switch, the
  env rows, the fake / cardless 0 declines), fork/exec scenarios like QFN's `arch_kernel_map_test`.
- `models/nemochonk/tests/mm_gemv_parity_device_test.cpp` (new, 311 lines) - the card's half: every
  geometry the tables and the tune hook can name runs bit for bit the card's default run's output.  The
  dense walk: in 3072 x out 512 / 3072 / 4096 / 12288 (the n_out classes 0-3's representatives) x rows
  1 / 3 / 6 / 8 at tunes 0 / 1 / 4 / 8, `mm` and `mm_q8_multi`'s segments against the singles'.  The
  experts' walk: moe's own plan over a synthetic tiny layer (dim / latent / ffn 128 so the rows pass the
  alignment gate, T * k = 8 under the decode GEMV path's 64 items), MXFP4 at tunes 0 / 1 / 2 / 4 / 8 and
  Q8_0 at 0 / 1 / 4 / 8, every downloaded seam (logits / probs / sel / ids / weights / latent / acc /
  routed / shared / y) compared bitwise against the tune-0 reference.  Synthetic weights / activations from
  one LCG - no fixtures, no real file; deterministic, so a failure reproduces.
- `models/nemochonk/CMakeLists.txt` - `nemochonk_mm_il_table_test` (label nemochonk, every build) and
  `nemochonk_mm_gemv_parity_device_test` (the CUDA / HIP branch only, label nemochonk-device, next to the
  EP merge's card check; a CPU-only build never registers it).

## 4. Checks run (CPU + build only)

- **CPU build** (`scratch/build-cpu`, Release, `MAYA_BUILD_TESTS=ON`, `MAYA_NATIVE_EXPERTS=OFF`): rc 0.
  **`nemochonk_mm_il_table_test` rc 0** - scenarios default (51 checks), off (39), envrow (7), envbad (3);
  `scratch/mm_il_table_test.out`.  Re-run after the piece-4 registration (rc 0).
- **CUDA build** (`scratch/build-cuda`, CUDA 13.1's nvcc, `CMAKE_CUDA_ARCHITECTURES=75`,
  `MAYA_NATIVE_EXPERTS=OFF` - this worktree carries no `third_party/llama.cpp`): every NemoChonk target
  and test rc 0, zero warnings from the family's files, including the new
  `nemochonk_mm_gemv_parity_device_test` binary (built, never run - the card's rule).
- **HIP syntax check** (the plan's gate, run first-hand): `tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  rc 0 - every source of the HIP build clean for gfx1201 (`scratch/hip-check.log`; `models/` 34 of 34, so
  both changed `.cu` files and the new test's headers included).
- **Env gates**: `tools/check_env_ban.py` rc 0, `tools/gen_env_switch_table.py --check` rc 0.
- **Full-tree CUDA build**: the one failure is pre-existing and unrelated - `maya_engine`'s
  `src/core/glm_model.cu` includes `ggml.h`, which this worktree does not vendor (`third_party/ggml` tracks
  `ggml-common.h` only; the file's last change `962d164cd` predates the branch); the manager's full checkout
  carries `third_party/llama.cpp`.  Every NemoChonk target is clean in that same run.
- **sm_61 (the P40) is not compilable here**: CUDA 13 dropped sm_6x (docs/SETUP.md); the manager's CUDA
  12.x host covers it (the family's P40 list).

## 5. The card work owed to the manager

1. **`nemochonk_mm_gemv_parity_device_test`** on each card (the T4, the 9070 XT; the P40 through the CUDA
   12.x host build), twice: default, and with `NEMOCHONK_MMVQ_IL=0` (the switch's arm - the old dispatch as
   the reference, every tune declining to it).  With the family's usual card set (`nemochonk_ep_merge_device_test`,
   `nemochonk_dsa_topk_launch_test`, and the nemochonk-labelled suite under a GPU build).
2. **The per-card table sweeps**: the P40's and the 9070 XT's tables are design defaults (the T4's cells)
   until read off the card - QFN's retune procedure is `docs/MMVQ_IL_TABLE.md:54-59`; the 9070 XT first (its
   644 GB/s moves the balance, ref/UPSTREAM-nemochonk.md:255-256).  The levers: `NEMOCHONK_MMVQ_IL_ROWS`
   (no rebuild) for the sweep, `il_tune` for in-process benches; the winning cells go into the card's table
   in `mm_il_table.hpp` the way `kGvRows_75`'s are pinned.
3. **The +5-10 % decode estimate** (the plan's header; the baselines: the dense Q8_0 ~210 GB/s, the MXFP4
   experts ~130 GB/s of the T4's 320, ref/NEXT-nc-speed.md): the A/B is the switch - default vs
   `NEMOCHONK_MMVQ_IL=0` on the same decode walk.  At the shipped defaults no card's bits move, so the A/B
   is pure speed until a sweep writes measured cells.

## 6. Open questions

- **The head's 262144 (n_out class 4)** is not exercised on-card by the device test (an 855 MB matrix); the
  CPU test pins its cell (identical per type here), and a sweep can read class 4 if the head's GEMV ever
  joins the table's walk.
- **The Q4_K / Q5_K / Q6_K experts** (the UD-Q4_K_XL file's types) carry no table key yet - only Q8_0 and
  MXFP4 do - so they take the old dispatch.  If the manager wants them in the table, their R sets join
  `rows_valid` and a row joins each card's table.
- **The MXFP4 unaligned fall-through** (a matrix whose rows are not 4-byte aligned takes the per-row kernel)
  is defensive: every published shape passes the gate.  No card run needed for it.
- **The tune hook's reach**: `il_tune` is process-wide per type, as QFN's is - a bench that wants per-shape
  tuning drives it per call, which the device test shows.  A per-shape override (the env rows' rc / class
  axes already cover the off-card case) is not needed for the plan.

This report is tracked with `git add -f` past the shared exclude (the exclude carries the entry; whether to
untrack is the manager's call), as the house record does.  PLAN-nc-speed-mmvq.md left untracked as found.