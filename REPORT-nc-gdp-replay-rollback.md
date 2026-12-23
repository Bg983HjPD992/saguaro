# REPORT - nc-gdp-replay-rollback: the GDP verify rollback by replay, not per-row D2D snapshots (N2)

PLAN-nc-gdp-replay-rollback.md.  Branch `saguaro/q1-nc-gdp-replay-rollback`, base `712723e10`
(saguaro/q1-int-14u = v1.4.0-beta.16), with `saguaro/q1-nc-speed-mmvq` merged first per the plan's base step
(the branch passed review at `ddc76062e`, MERGE-WITH-NITS).

- **94d59fe3d** - the merge of saguaro/q1-nc-speed-mmvq (the plan's base step; clean, no conflicts).
- **3e0625594** - piece 1: the replay arm - the window's scan inputs staged, the state replayed, the old path
  behind the switch (`model/nc_model.cpp`, `model/nc_model.hpp`, `model/nc_state.hpp`).
- **b71756bd8** - piece 2: the bit-identity unit test (`tests/gdp_replay_test.cpp`,
  `nemochonk_gdp_replay_test`, and its registration).
- **(this report)** - committed with `git add -f` past the shared exclude, as the house record does;
  PLAN-nc-gdp-replay-rollback.md left untracked as found.

CPU + build only, as the plan asks: no card time was spent, no GPU test run; the card runs below are the
manager's.  No kernel file changed - the replay arm adds no GPU code (that is the point of the pick below).

## 1. What changed, and why replay

**The pick: replay, not in-kernel snapshots.**  The plan names the two upstream shapes and the rule: the
fused-GDP job (`saguaro/q1-nc-speed-gdp-fused`, in flight) owns in-kernel snapshots if it lands first.  It has
not - its branch sits on the same `ddc76062e` base and is not merged here - so the replay shape is this
branch's, for three reasons:

1. **The rule's own terms.**  ik_llama's in-kernel `saved` buffer (`ref/upstream/ik_llama.cpp/ggml/src/
   ggml-cuda/delta-product.cu`) needs a fused multi-position kernel - the state in registers across the
   positions, snapshots written from inside - which is exactly what nc-speed-gdp-fused's pieces 1-2 build
   (its piece-1 report already carries "NR2 draft-rollback through the in-kernel slots").  Writing that here
   would duplicate and collide with the in-flight job.
2. **Replay adds no kernel code.**  The rewind runs the family's existing `gdp_step` (kernels/gdp.cu /
   gdp_cpu.cpp, one source) over staged inputs - the same kernel, the same per-column inputs, the same order
   as the pass ran them.  The bit-identity is structural, not a new claim about new arithmetic: the step body
   is per-column (gdp_body.inc's `gdp_step_col`, one thread per (row, head, j) column, no barrier, no
   cross-row touch - the property gdp_test already pins as "grouped == per-row ... bitwise"), so replaying one
   row alone with the pass's own inputs lands on the pass's own state bit for bit.  Nothing new to validate on
   a card beyond what the kernels already carry.
3. **It is the cited upstream's shape.**  ExLlamaV3 `ref/upstream/exllamav3/exllamav3/modules/
   gated_delta_net.py:49-83` ("The recurrent state has no per-token snapshots: the pass advanced the scratch
   row from the untouched base row, so the state after the accepted prefix is rebuilt by replaying the scan
   over the staged inputs of that pass"; the conv ring is copied back, `:59-60`), llama.cpp's replay path
   (`ref/upstream/llama.cpp/ggml/src/ggml-cuda/gated_delta_net.cu:14-15,118`, `gdn_replay_args`), FLA's
   `fused_recurrent_replayssm.py`.  This arm keeps ExLlamaV3's split exactly: the conv ring stays per-position
   (copied back on the rewind), the recurrent state is replayed.

**The mechanism** (piece 1).  The verify window (`gdp_window.<b>` parts, `max_window + 1` slots of state +
conv) keeps its widths in both modes - no layout, spec, `state_balance` or runtime change; the snapshot arm is
byte-for-byte today's code path.  In the replay arm (`NcOptions::gdp_replay`, default on):

- `gdp_layer` (nc_model.cpp) stages each position's scan inputs - `[q | k | v | decay | beta]`, `gdp_step`'s
  own inputs bit for bit, 16,992 floats a position at Nano - into the window slots' state halves, which are
  dead in this arm: one strided `copy2d` a tensor a row (5 launches a row a layer, `height = w`).  The
  per-position conv copies and the slot-0 base state + conv still run (ExLlamaV3's conv ring).
- The per-position state snapshots' D2D copies (the `win + (j+1)*slot` writes at nc_model.cpp's step loop)
  do not run: that is the traffic the plan prices.
- `begin()`'s in-window restore replays: the boundary's conv from the window's own per-position copy, the
  state from slot 0 plus `j` `gdp_step` launches (`rows = 1`) over the staged positions.  The readout `gdp_step`
  writes is discarded - a rewind keeps no `o`, and the kernel writes it unconditionally - into one small seat
  a card (`replay_o`, host memory in the CPU build).
- `nc_meta` gains the window's mode (`rollback`, retiring `pad[0]`; 64 bytes held): a window read under the
  other mode is refused by name - a snapshot's state would misread as staged inputs, and staged inputs as a
  snapshot.  A pre-N2 build's meta reads as mode 0 (snapshot), so an old conversation's window is refused by
  a replay build rather than misread; the conversation continues by re-prefill or under the snapshot arm.
- The switch's arms: `NcOptions::gdp_replay = false` (per model) and `NEMOCHONK_GDP_ROLLBACK=snapshot` (the
  env arm, read once per process - the family's idiom, `NEMOCHONK_GDP_FUSED` / `pair_split_on`'s shape).  A
  geometry whose state slot cannot hold the staged inputs (`stage > d*h*v`) keeps the snapshot path - the
  geometry decides, so describe() and bind() agree without talking.  `gdp_replay_active()` is the public read
  (the test's assertion that the arm engaged, the manager's A/B read).
- Untouched: the chunked prefill (it declines windows by construction), `mtp_h`'s window and `draft()`, the
  attention parts, `mtp_entries`, the save/restore byte move (the staged inputs ride in the window part).

**The traffic** (Nano: d=128 h=24 v=64 r=3 conv=4, 32 GDP layers, state 786,432 B + conv 202,752 B a layer -
the conversation's 31.7 MB, ref/gguf-headers-nemochonk.md:47).  Per verify step, one row, width 4 (depth 3):

| | window copies a verify step | window bytes a verify step |
|---|---|---|
| snapshot arm | 10 a layer = 320 | 4.95 MB a layer = **158 MB** |
| replay arm | 11 a layer = 352 (5 of them the staging, 266 KB a layer) | 2.07 MB a layer = **66 MB** |

The replay arm trades 32 more small copies a step for 92 MB fewer bytes a step (~2.4x less D2D traffic); the
rollback pays `j` extra `gdp_step` launches a layer (j = the accepted boundary, 0..w-1) where the snapshot arm
pays one more copy.  The plan's "~2 GB per verify step at depth 3" is the worst-case bound over rows and
depths; the figures above are the R=1, w=4 arithmetic the A/B measures.  Whether the byte win or the copy
count binds is the card's answer - that is the A/B's whole point, and it is owed below.

## 2. The files

- `models/nemochonk/model/nc_model.cpp` - `replay_on()` / `replay_o()`; `gdp_layer`'s staging and the skipped
  state snapshots; `begin()`'s mode check and the replay rewind; `pass()`'s mode record.
- `models/nemochonk/model/nc_model.hpp` - `NcOptions::gdp_replay` (default on), `replay_on()` / `replay_o()`,
  the public `gdp_replay_active()`, the `gdp_o_` seats.
- `models/nemochonk/model/nc_state.hpp` - `Meta::rollback` (pad[0] retired, 64 bytes held), the `GdpSlot::win`
  and `gdp_window` comments naming the two modes' records.
- `models/nemochonk/tests/gdp_replay_test.cpp` (new) - the plan's unit test, four parts: the kernel's premise
  on random inputs (one LCG, no fixtures: a row replayed alone over the staged layout == the batched pass's
  state and readout bitwise, over the family's geometry 128/24/64/3, a small one 8/2/4/3 and r=2 16/3/5/2);
  the Model's, over the tiny-f32 golden - two NcModels (replay / snapshot) fed one scripted flow per seed
  (0xC0FFEE, 0x5EED): prefill both conversations, a two-conversation step with both rows rolling back in the
  one call, a boundary sweep (widths 2-4 each rolled back to every boundary, 0 = every draft rejected), an
  LCG-scheduled verify/rollback phase, token-by-token decodes to the end - every call's logits and every state
  part's bytes (the windows' own and nc_meta's mode field excepted, by design) compared bitwise; the save /
  restore round trip under the replay arm (a window in flight at the save, the rollback into the restored
  window equal to the uninterrupted conversation); the mode refusal both ways plus each model's own-window
  control.
- `models/nemochonk/CMakeLists.txt` - `nemochonk_gdp_replay_test` (label nemochonk, fixtures like
  nemochonk_model_test).

## 3. Checks run (CPU + build only)

- **Baseline before the change** (the merged base): CPU build rc 0; nemochonk_gdp_test 28/28,
  nemochonk_model_test 989/989, nemochonk_model_state_fake_test 65/65.
- **CPU build** (`scratch/build-cpu`, Release, `MAYA_BUILD_TESTS=ON`, `MAYA_NATIVE_EXPERTS=OFF`): rc 0.
- **nemochonk_gdp_replay_test rc 0 - 368 checks, 0 failed** (`scratch/gdp_replay_test.out`): the two identity
  seeds each ran 40 calls with 20 rollbacks (6 full rejects), 0 differing between the arms; the kernel
  premise, the save/restore and the refusals green.  Also clean under ASan (`scratch/build-asan`,
  `-fsanitize=address`, 368/368) - the test's first run caught a stack-use-after-scope in the test's own
  prefill helper (a LogitsWindow declared inside its if-block, `ctx.logits` outliving it); fixed, the model
  code was never at fault.
- **nemochonk_model_test rc 0 - 989/989, twice**: the default arm (replay on) and with
  `NEMOCHONK_GDP_ROLLBACK=snapshot` - the two runs' outputs byte-identical apart from the summary
  (`scratch/model_test_replay.out`, `scratch/model_test_snapshot.out`); the window/rollback/draft scenarios
  the test carries all pass under the replay arm.
- **nemochonk_gdp_test rc 0 - 28/28** (`scratch/gdp_test.out`), **nemochonk_model_state_fake_test rc 0 -
  65/65** (`scratch/model_state_fake_test.out`): the kernels and the state layout unregressed.
- **CUDA 13.1 sm_75 build** (`scratch/build-cuda`, `-DCMAKE_CUDA_ARCHITECTURES=75`,
  `-DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc`, `MAYA_NATIVE_EXPERTS=OFF` - this worktree carries no
  `third_party/llama.cpp`): every NemoChonk target and test rc 0 (98/98 steps, `scratch/build-cuda.log`),
  including the new test's binary - built, never run (the card's rule).  The one warning is pre-existing and
  not the branch's: dsa.cu:158's -Wmaybe-uninitialized (the file is untouched here; its last change 152a2a13c
  predates the branch).
- **HIP syntax check** (the plan's gate, run first-hand): `tools/hip_syntax_check.py --rocm
  /data/llm/toolchains/rocm-7.1-syntax --ggml /data/llm/toolchains/llama.cpp-3cf03257 --arch gfx1201 -j 16`
  rc 0 - every source clean for gfx1201, `models/` 35 of 35 (`scratch/hip-check.log`).
- **Env gates**: `tools/check_env_ban.py` rc 0 (the NEMOCHONK_* reads sit outside the SAGUARO_* ban),
  `tools/gen_env_switch_table.py --check` rc 0.
- **sm_61 (the P40) is not compilable here**: CUDA 13 dropped sm_6x (docs/SETUP.md); the manager's CUDA 12.x
  host covers it (the family's P40 list).

## 4. The card work owed to the manager

1. **The plan's A/B** - decode tok/s with MTP on, and the verify step time, per card (the T4, the 9070 XT,
   the P40 through the CUDA 12.x host build), both arms: the default (replay) and
   `NEMOCHONK_GDP_ROLLBACK=snapshot`.  The traffic arithmetic (§1) predicts ~92 MB less D2D a verify step at
   R=1, w=4 (more with rows and depth); the card decides what the replay's `j` re-scan launches a layer on
   partial rollbacks cost against it.  `gdp_replay_active()` names the arm a run took.
2. **The nemochonk suite under a GPU build** per the family's card convention, with `nemochonk_gdp_replay_test`
   among them (its model half runs the same flows over device memory; the binary is built here, not run).
3. **The merge with nc-speed-gdp-fused** (§5's first question) - the manager's call once both pieces land.

## 5. Open questions

1. **nc-speed-gdp-fused's window path meets this one in the same loop.**  That branch's fused step replaces
   the per-position conv and state copies in `gdp_layer`'s window (state rides in registers across the
   positions), and its piece 1 carries NR2's draft-rollback through in-kernel slots - an alternative to this
   arm's replay record.  Neither branch knows of the other; merging both means reconciling the window's
   section of `gdp_layer` and choosing which rollback record the fused window keeps (the in-kernel slots
   subsume the staged inputs if that job lands as the default).  Tracked here as coordination, per the plan's
   own note.
2. **The conv-ring replay variant.**  This arm keeps ExLlamaV3's conv ring (per-position copies, copied back).
   Staging the raw qkv rows too (C floats a position - the state half has room: 33,888 of 196,608 floats at
   Nano) and replaying `gdp_conv_step` on the rewind would cut the verify step to ~49 MB and 256 copies, at
   the price of `j` extra conv launches a layer on every partial rollback.  Left as the follow-up if the A/B
   shows the verify D2D is the binding cost; the shipped shape is the cited upstream's.
3. **Copy count vs bytes.**  The replay arm runs 352 window copies a verify step where the snapshot arm runs
   320 (5 staging copies a layer replace 4 state snapshots, minus the shared slot 0 and conv ring).  On a card
   where small D2D launch overhead dominates, the byte win (158 -> 66 MB) nets less than the arithmetic
   suggests; the A/B measures it.  Fusing the staging into fewer launches is possible only by moving the
   scratch (the five inputs live in five slots) - left alone to keep the diff model-side.
4. **Pre-N2 conversations.**  A window saved by a pre-N2 build reads as snapshot mode (meta's pad[0] = 0); a
   replay build refuses an in-window call on it by name rather than misread the slots.  The conversation
   continues by re-prefill or under `NEMOCHONK_GDP_ROLLBACK=snapshot`.  A replay-mode window read by a pre-N2
   build would misread silently - that build has no mode field to check; the fix is to not mix builds over one
   conversation's saved bytes.
5. **The test's env dependence.**  `nemochonk_gdp_replay_test` asserts the replay arm engaged and fails with
   a named message under `NEMOCHONK_GDP_ROLLBACK=snapshot` (the env arm is read once per process, so one run
   cannot compare both arms - the comparison is in-process through `NcOptions`, the env arm is verified by the
   two model_test runs above).  Run it without the env, as ctest does.