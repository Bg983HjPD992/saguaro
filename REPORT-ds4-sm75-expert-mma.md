# REPORT-ds4-sm75-expert-mma.md - the INT8 tensor-core expert decode for DeepSeek's VRAM experts (SAGUARO_DS4_EXPERT_MMA): the kernel, the tests, and the card load owed to the manager

Plan: PLAN-ds4-sm75-expert-mma.md (base aaf9e5805a, int-1310d). Five commits carry the work: 5f0260338c (the shared
arithmetic header, step 1), f2d28f61bd (the CPU reference test, step 2), b271b1fd9d (the kernel and its wiring, step
3), 887ba5e648 (the GPU parity test and the down input-row fix it uncovered, step 4) and 059a85eb6c (the docs and the
switch table, steps 5-6); this report is force-added past the shared info/exclude that names REPORT-*.md, the house
way. 10 files, +1873 lines, the one deletion the edited line of test_settings_doc.py's list. No GPU, no engine, no
card time: every check here is off-card (CPU tests, a clean full nvcc 13.1 sm_75 build, the switch-table checks). No
sub-agents, no questions asked, relative paths only, no cd, no git stash, no git add -A, no pkill/pgrep -f; scratch
files and command output under scratch/sm75-mma/ and the build tree under scratch/build-sm75-mma/ (never committed).

## 1. What changed

### src/ds4/ds4_sm75_mma.hpp (new, 366 lines; 5f0260338c, the device-pass fix in b271b1fd9d)

The arithmetic the CUDA kernel and the CPU test share verbatim - one header, no CUDA names escaping the device
branches (b271b1fd9d's DS4_MMA_DEVICE_PASS: nvcc's host pass defines __CUDACC__ without __CUDA_ARCH__, and the header
includes <cuda_fp16.h> itself), so the CPU test includes it directly:

- `code_at(ty, blk, tab, v)` - the weight code of one value, for the six types (IQ2_XXS, IQ2_XS, IQ2_S, IQ3_XXS,
  Q2_K, IQ1_S), in ds4_iq.cu's decode()'s value-to-code orders (decode() itself is pinned against ggml's
  dequantize_row_* by tests/ds4_iq_host_test.cpp; the CPU test reproduces the header's floats EXACTLY against the
  same oracles, check 1 below).
- `frag_iq2xxs` / `frag_iq2xs` / `frag_iq2s` / `frag_iq3xxs` / `frag_q2k` / `frag_iq1s` and `frag(ty, blk, tab, ib,
  u0)` - the m8n8k16 fragment words the kernel feeds one lane (the four codes of values u0..u0+3 as one .b32), each
  replicating decode()'s extraction for those four values. The 66 / 74 / 82 / 98 / 50 B strides are not 4-byte
  aligned, so every weight word is a byte-built `ld2` / `ld4` - host and device read the same bytes without an
  alignment assumption (Q2_K's 84 B blocks are 4-aligned, its `ld4`s sit at block-internal multiples of 4).
- `sum4` - a lane's four codes summed (its share of the entry's activation sum; the quad's `__shfl_xor_sync` 1 then 2
  completes it - Q2_K's min term only).
- `Sc` + `scales(ty, blk, ib, s)` - the per-type scale expressions verbatim (IQ2_XXS's per-sub-block db, IQ2_XS/S's
  sc nibbles, IQ3_XXS's aux, Q2_K's d/s0/s1/m0/m1, IQ1_S's dl and delta), and `step(ty, s, lo, hi, sl, sh)` - the
  float step over the two exact int32 k halves and the activation sums, with `fmul_no_fma` / `fadd_no_fma` /
  `fsub_no_fma` (the `__f*_rn` forms on the device).
- `block_bytes` / `tab_words` / `has_min`, and the header comment's EXACTNESS section - the plan's "say exactly which
  roundings differ": the integer side is exact and order-free everywhere, the FLOAT side regroups against the canonical
  row dot (sub_dot's per-chunk expression + the lane-strided call loop + lanes_sum's butterfly that every staged
  kernel reproduces bit for bit): per-lane sequential 32-value chunks vs lane-strided calls + butterfly. The
  SAGUARO_MMQ_DP4A class: OPT-IN, never a bitwise claim.

### src/ds4/ds4_iq.cu (+315 lines; b271b1fd9d, the fix and hooks in 887ba5e648)

- `mma8_s8` - the `mma.sync.aligned.m8n8k16.row.col.s32.s8.s8.s32` (Qwen4's, the same PTX ISA instruction), guarded
  to `__CUDA_ARCH__ >= 750`: a sub-750 build traps rather than runs silent (the host gate must never launch it
  otherwise).
- `mma_kernel<T, GU>` - the kernel: a block owns 64 output rows of one group's gate/up (kMmaGuRows) or 128 of its
  down (kMmaDnRows), a warp 8 h-rows - the two n8 tiles the gate's (t8 0) and the up's (t8 1), so the clamped SwiGLU
  is lane-local (`act_out<0>`, h written as it stands) - or 16 down rows (two n8 tiles). Waves of 16 entries (kMmaWave,
  two m8 tiles), the group's entries in waves, rows past the wave's end cloning the last entry's row, their stores
  masked by `e_abs >= m1`. The codebook loads once a block, as the dp4a kernels'. Every 32-value chunk is two m8n8k16
  steps (k 0-15, 16-31) into exact int32 accumulators, Q2_K's min term's activation sums via `sum4` + the quad's
  `__shfl_xor_sync` 1/2, and the float step is the header's, folded into the lane's row sum in ascending chunk order
  (the CPU test's `mma_row`'s order: `fadd_no_fma(row, fmul_no_fma(dx, v))`).
- NO activation staging (unlike Qwen4's kernel, which staged a wave's q8_1 rows in shared memory): the A fragments
  (the entries' activation codes) and the B fragments (the row's weight codes) are read from the global rows per
  chunk - a wave's activations at n_embd 5120 would not fit the static shared memory beside the codebook. The A rows
  are the entry's token's x for gate/up (a window's entries e = t * 8 + i share token t's row, the plan path's single
  row 0) and the entry's OWN h row for down (hq / hd are per entry, as the staged kernels' es) - 887ba5e648's fix,
  §6 item 1. The reads' cost is §6 item 3's card question.
- The skip guards: one line in `gate_up_kernel` / `down_kernel` (`if (a.mma_min > 0 && m1 - m0 >= a.mma_min)
  continue;`, persistent variants included) - groups below the threshold keep the staged dp4a kernels' bits EXACTLY
  (the same kernels, the same order, the same call), and one `gate_up()` / `down()` call serves the whole group mix:
  `Args::mma_min` set, the mma kernel and the dp4a kernels both launched, each taking its groups.
- The host gate (`mma_on` / `mma_min` / `mma_type` / `mma_device` / `mma_note` / `mma_fits`, CUDA only - HIP never
  takes the branch): `SAGUARO_DS4_EXPERT_MMA` (Qwen4's env_on semantics: set and not "0"-leading),
  `SAGUARO_DS4_EXPERT_MMA_MIN` (default 8, as Qwen4's; clamped >= 1), the type set {IQ2_XXS 16, IQ2_XS 17, IQ2_S 22,
  IQ3_XXS 18, Q2_K 10, IQ1_S 19}, a compute capability 7.5+ card per device (as tc_ok's), the clamped SwiGLU's one
  pass only (act kActSwiglu, tu 0 or tg), the geometry divisibility (n_ff % 64 for gate/up, n_embd % 128 for down).
  The first fire prints ONE stderr line - the card, the threshold, the gate/up or down, the type, the geometry, the
  graph-capture state (the plan's "log a line when it runs"; mma_note's, Qwen4's sm75_mma_note's pattern).
- The dispatch: `gate_up()` / `down()` take the mma branch when `mma_fits` passes, launch `launch_mma<T, GU>` and
  then the dp4a kernels with `mma_min` set, and return - the same call site the engine's win_experts / moe paths
  already used.
- The test hooks (887ba5e648): `g_mma_set` / `g_mma_taken` and `set_sm75_mma` / `sm75_mma_taken` (ds4_iq.cuh) - the
  q6k_mmv_taken pattern: the tests and the bench set the switch in-process, the counter proves the mma path took a
  launch (taken() > 0 after a call is the one line's proof, as q6k_mmv_taken's).

### src/ds4/ds4_iq.cuh (+10 lines)

`Args::mma_min` (documented: > 0 - the sm75 mma path took the groups of at least this many entries; the token / window
kernels skip those groups, so one call serves the whole group mix), and the two hook declarations.

### tests/ds4_sm75_mma_test.cpp (new, 408 lines; f2d28f61bd; ctest ds4_sm75_mma_test)

The CPU-pinned half (header-only plus the pinned ggml's C-linkage dequantize_row_* symbols from libggml-base.a, the
grids/structs from the identical third_party/ggml header via GGML_COMMON_IMPL_SYCL; -ffp-contract=off so the host's
roundings are exactly the device's __f*_rn's): four checks over 12000 random blocks and 480 full rows x 2 widths
(n_embd 5120, n_ff 2304 - the DS4 shapes), all six types:

1. STRUCTURE - `code_at` x the scale expressions reproduce ggml's dequantize_row_* floats EXACTLY (memcmp): ggml is
   the dequantizer the model's blocks were written with, so agreeing with it block for block IS agreeing with the GGUF
   (512000 values each, 0 differ).
2. FRAGMENTS - the m8n8k16 fragment words the kernel feeds equal the four `code_at` values packed little-endian, every
   sub-block, every k position (128000 each, 0 differ) - the mma's int32 is then the same integer the element-wise
   dots compute: exact, order-free.
3. EXACTNESS - the header's float step's `(float)` conversions are exact under the bounds asserted over random data
   (worst |s0 * lo + s1 * hi|, |lo|, |hi|, |sl|, |sh| < 2^24, 9280 each, 0 differ).
4. TOLERANCE - the mma path's row sum (the kernel's partition with the header's step verbatim, per-lane sequential
   accumulation) against the canonical walk (sub_dot's per-chunk expression, the lane-strided call loop + lanes_sum's
   xor butterfly every staged kernel reproduces bit for bit) and both against a double reference of the same real sum:
   1e-3 T between the walks, 3e-4 T to the reference, T the row's sum of |dequantized weight| x |dequantized
   activation| (480 rows x 2 widths, 0 exceed). A mis-scaled or mis-grouped term is O(T/8) - three orders above the
   bound; the measured worst |mma - canon| / T is 8.55e-08.

### tests/ds4_iq_mma_test.cu (new, 475 lines; 887ba5e648; built by name, NOT run here)

The card's half: a decode window's 4 groups of 20 / 8 / 4 / 1 entries (33; the window's e = t * 8 + i, entry e's
input row e >> 3, 5 q8 x rows), the groups of >= 8 entries on the mma path, the smaller on dp4a, one gate_up / down
call serving the mix - the six types at (n_embd, n_ff) (512, 256), IQ2_XXS also at (5120, 2304). The mma path off
then on in-process (set_sm75_mma): h0 / part0 from dp4a, h0 quantized per 32 (q8_quant_block's rules) into the down's
hq / hd on both arms. Four checks: the launches counted (sm75_mma_taken +2 per on pair, 0 per off pair); the small
groups' h / part bits kept EXACTLY (the dp4a kernels undisturbed by the mma's presence); and the big groups' gate / up
and down sums against a double reference of the same real sums (value_of's dequantized weights - pinned against ggml's
dequantize_row_* by the CPU test - times the dequantized q8 activations; gate / up through the limit-0 SwiGLU's
reference, down direct) within bounds the header's non-bitwise float step allows: 1e-2 T_g T_u + 1e-6 (|S_h| + 1) for
h (the error through the SwiGLU), 1e-3 T + 1e-9 for part. Skips clean (rc 0, one line) without a device or below
compute capability 7.5; SAGUARO_DS4_EXPERT_MMA_MIN pinned to 8 (the group mix assumes it). CMake: EXCLUDE_FROM_ALL
like ds4_q6k_mmv_bench, MAYA_DS4_IQ_ONLY (the full grids, pdl inline - no stub), the gpu runtime target.

### docs/SETTINGS.md, serve/env_switches.py, tools/test_settings_doc.py (059a85eb6c)

- SETTINGS.md: a new section between the IQ1_S / IQ1_M / IQ2_S persistent-kernels table and IQ4_NL - DeepSeek decode
  with EP and 2-4 chats plus a DSpark window routes that many rows an expert a step, the shape Qwen4's
  SAGUARO_SM75_EXPERT_MMA took - with the `SAGUARO_DS4_EXPERT_MMA` row: off (until the card test); what it runs, the
  not-bitwise float step, the MIN threshold, the one-shot stderr line as the card test's proof, the two pins
  (ds4_sm75_mma_test / ds4_iq_mma_test), HIP / RDNA never.
- test_settings_doc.py: both names join ENGINE_CHECKED (MIN inline in the row, as Qwen4's SAGUARO_SM75_Q8G_ROWS does).
- env_switches.py: regenerated (1897 switches) - both names join it through the literal getenvs in src/ds4/ds4_iq.cu
  (unlike Qwen4's env_on-read main switch, the scan sees both here). test_repeatable_switches needs no entry - it
  reads engines/qfn/src alone, where neither name sits.

## 2. The design, against the plan

- The plan's first ask - which of the types the Qwen4 tiles already decode: NONE. Qwen4's sm75 path decoded Q4_K /
  Q5_K / Q6_K / Q8_0; DeepSeek's six (IQ2_XXS, IQ2_XS, IQ2_S, IQ3_XXS, Q2_K, IQ1_S - a UD-IQ2_XXS pack's routed
  experts) are all new code here: ds4_sm75_mma.hpp's code_at / frag_* / scales / step replicate ds4_iq.cu's decode()
  bit for bit, pinned against ggml's dequantize_row_* by the CPU test's structure check.
- The plan's "GSQ: its types": GSQ-RCO's IQ3_S and Coder's IQ1_M are Qwen3.8-Flash-Next quants running on the qfn
  engine (engines/qfn), not on DeepSeek's VRAM expert path (src/ds4) - the port keeps the six committed types; Qwen4's
  own report's scoping is the precedent.
- The premise (manager's, as Qwen4's): DS4 decode with EP and 2-4 chats plus a DSpark window routes that many rows an
  expert a step - a window's expert group of >= 8 entries has the shape Qwen4's took. Same threshold (default 8), same
  m8n8k16 s8.s8.s32 tile - on a T4, ~130 INT8 TOPS against the dp4a kernels' ~32 (ref/REPORT-sm75-expert-mma.md's
  figures, the same silicon).
- 1-7 entry groups keep the staged dp4a kernels' bits EXACTLY (the skip guard; the same kernels, the same order, the
  same call) - the m8n8k16 tile wastes 7 of its 8 rows at 1-2 rows, so the tile is spent only where it wins. 8+ entry
  groups (same call, same launch) run the tensor core; the gate refuses everything else (the other types, the other
  activations, sub-7.5 cards, HIP).
- The plan's "integer products exact, only the float scale order differs": exact and order-free on the integer side
  (the CPU test's exactness check bounds every product under 2^24), the float side regroups per the header's
  EXACTNESS - the SAGUARO_MMQ_DP4A class, opt-in, judged by the tests' bounds, never a bitwise claim.
- The plan's "log a line when it runs": mma_note's one stderr line on the first fire (the card, the threshold, the
  role, the type, the geometry, the capture state) - the card test's proof it ran, as q6k_mmv's INFO counter and
  Qwen4's note's.
- Expected gain (the plan's ask): decode is memory-bound at every row count (ref/DESIGN-per-arch-kernels.md's family
  note); what the tensor core buys is compute headroom in the 8-16 entry windows - 2-4 chats x DSpark's routed rows -
  and joules at the 70 W cap. Whether it is faster on the card is the manager's measurement (§4), not this tree's
  claim. The no-staging reads (§1) are the one thing Qwen4's kernel did not carry over: its wave's activations sat in
  shared memory; here every chunk re-reads them from global (L2-bound at these sizes, but the card says).
- The switch is opt-in and off by default; the answers shift slightly when it fires (the float step regroups). It is
  NOT in any per-arch table; a card load decides that separately, if ever. Set before graph capture (the config's env
  is; the setter is not - captured graphs keep the kernels they captured); the note line reports the capture state.

## 3. Tests run off-card, and their results

- `ds4_sm75_mma_test` (the ctest's own build AND standalone, g++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra,
  warning-clean): **OK** - 12000 random blocks x 6 kinds (structure + fragments), 480 full rows x 2 widths
  (exactness + tolerance): **0 differ everywhere**, worst |mma - canon| / T = **8.55e-08** (bound 1e-3 T); both walks
  within 3e-4 T of the double reference.
- `ds4_iq_host_test`: **ALL OK (0 failed)** - decode() still pinned against ggml after the kernel's changes.
- The clean full build (the plan's compile step): scratch/build-sm75-mma wiped and reconfigured from scratch
  (nvcc 13.1.115, /usr/local/cuda-13.1/bin/nvcc, CMAKE_CUDA_ARCHITECTURES=75, MAYA_ENABLE_CUDA /
  MAYA_NATIVE_EXPERTS / MAYA_BUILD_TESTS=ON, MAYA_GGML_DIR the pinned 3cf03257f checkout), `ninja`: **631/631, rc 0**
  - saguaro-ds4, saguaro-mm3, saguaro-ik2, saguaro-hy4, saguaro-glm, saguaro-ling and the test binaries all build and
  link. 176 warning lines, every one pre-existing (ds4_kernels.cu, mm3, hy4, exl3, ik2, weights.cpp, ...), **zero in
  the branch's files** (ds4_iq.cu / .cuh / ds4_sm75_mma.hpp / both tests).
- `ds4_iq_mma_test`: **builds and links** (nvcc 13.1, sm_75, in the clean tree); NOT run here - the no-GPU rule. It
  is §4 item 2's.
- tools/check_pre75.py: **rc 0** (185 sources - the mma PTX's `>= 750` branch clears the Pascal read).
- tools/test_settings_doc.py: **5 OK**. tools/test_repeatable_switches.py: **5 OK**.
  serve/test_legacy_env_warn.py: **13 OK** (the venv's python - /opt/llm/saguaro/.venv/bin/python; the system one has
  no jinja2). tools/gen_env_switch_table.py --check: **rc 0** (1897 switches).
- NOT run here, by the no-GPU rule: every GPU binary (ds4_iq_mma_test, ds4_gguf_test, the engine itself). They are
  §4's and §5's list.

## 4. The manager's card load on mangonel (the plan's: 2 and 4 chats, drafting on, switch off/on)

The box: 4x T4 (ref/TOPOLOGY.md) - respect the card roles (CUDA0 stays vacated for the engine; the helper's card
keeps its role). Build with the production cmake line (nvcc 13.1, sm_75, MAYA_BUILD_TESTS=ON) first - §5 item 1 - then,
in order:

1. `ctest -R "ds4_sm75_mma_test|ds4_iq_host_test"` (CPU; runs anywhere, but on the box once).
2. `ninja ds4_iq_mma_test` (built by name), then run it on a T4: expect seven "ok" lines (the six types at (512, 256),
   IQ2_XXS also at (5120, 2304)) - taken +2, the small groups' bits kept, the big groups' sums within the bounds - and
   - the proof it ran - the one-shot stderr line `saguaro ds4 sm75-mma: CUDA%d expert decode: INT8 tensor cores (mma
   m8n8k16, SAGUARO_DS4_EXPERT_MMA) for groups of >= 8 entries ...`. Below compute capability 7.5 it skips itself
   (rc 0, one line).
3. The `ds4_gguf_test` suite with the switch on (`SAGUARO_DS4_EXPERT_MMA=1`): the window / prompt / moe kernels'
   other checks - confirm zero impact outside the six types' big groups (the switch is per call; everything else is
   untouched). With the switch OFF the tree must behave exactly as before: the branch returns false at mma_fits' first
   check and the dispatch is untouched.
4. The engine A/B, the plan's grid. Two arms of the UD-IQ2_XXS DS4 config, identical but for
   `SAGUARO_DS4_EXPERT_MMA: "1"` in the on-arm's config env (applied at start, before graph capture): 2 chats with
   drafting on; 4 chats with drafting on. Per arm: decode tok/s, host watts (the 70 W cap; joules/token decides long
   reads), and the on-arm's stderr line as the witness the branch fired. The expected gain is §2's: compute headroom
   in the 8-16 entry windows and joules at the cap - whether it is faster on the card is this measurement, not this
   tree's claim.
5. The threshold caveat (Qwen4's open question 4's twin): if the real windows' per-expert groups stay below 8 entries
   the switch is inert - check the on-arm's stderr line first; if the windows never reach the threshold, re-gate at
   `SAGUARO_DS4_EXPERT_MMA_MIN=4` (the kernel tiles any MIN >= 1; the line's threshold says so). Below ~8 rows the
   m8n8k16 tile wastes rows, so the threshold is the tuning knob, not a correctness one.
6. The rounding class: the plan does not ask for KL arms here (Qwen4's did, over its frozen set); the answers shift
   within the SAGUARO_MMQ_DP4A class and ds4_iq_mma_test's bounds pin it. If the manager wants the KL pass, the DS4
   analogue over a frozen set is the tool - the on-arm's h differs slightly from the off-arm's, so a downstream
   requantize's codes can flip between arms (Qwen4's open question 1's shape); the test does not carry that (both its
   down arms share one quantized h), the engine run would.

## 5. The GPU tests owed beyond the card load

1. The full nvcc 13.1 sm_75 build is done here (clean, 631/631) - but the engine has never RUN here (no-GPU rule):
   the manager's first engine run is the witness.
2. `ds4_iq_mma_test` on a T4 (§4 item 2) - written, compiled, not run. Its down checks are the ones that would have
   caught 887ba5e648's bug on the card; the fix is in before the first run.
3. The `ds4_gguf_test` suite with the switch on (§4 item 3), and the default suite with it off - both directions.
4. The persistent-grid mix on an 8.x card: DS4_IQ_PERSIST defaults on for compute capability 8.0 and up (IQ1_S /
   IQ1_M / IQ2_S), so a T4 (7.5) runs the full grids only; on an 8.x card the mma path would run beside the
   persistent dp4a kernels (the skip guards are in the shared kernel body, persistent variants included - compiled,
   never run). The branch is gated cc >= 7.5 and takes 8.x cards when the switch is on; nothing here ran one.
5. Graph capture: a captured window keeps the kernels it captured - the config's env sets the switch before capture
   (fine); the note line reports the first fire's capture state, so a captured run says so.

## 6. Open questions

1. The down input-row bug (found while writing the parity test, fixed in 887ba5e648 before any run): mma_kernel
   staged every entry's A row as e >> 3 (the window's token row) or 0 (the plan path) for BOTH roles - right for
   gate/up, wrong for down, whose hq / hd are per entry (Args' contract; down_kernel indexes them by es). The plan
   path was wrong for every group past the first - latent behind the min_rows skip at the default 8, live at
   SAGUARO_DS4_EXPERT_MMA_MIN=1. The card run's down checks confirm the fix; a pairing or scale bug is O(1) relative,
   not 1e-3, so the bounds would have said so either way.
2. Whether groups reach 8+ entries in practice under DS4 decode with EP + 2-4 chats + DSpark (the plan's premise,
   Qwen4's question 4's twin): the on-arm's stderr line and the windows' group sizes answer it; if the real windows
   stay below 8 the switch is inert until MIN is lowered - and below ~8 rows the tile wastes rows, so the threshold is
   the tuning knob, not a correctness one.
3. The no-staging reads' cost: the A fragments (the entries' activation codes) and the B fragments are read from the
   global rows per chunk - a wave's activations at n_embd 5120 would not fit the static shared memory beside the
   codebook (48 KB; the codebook alone takes 8 KiB for IQ1_S). The L2 / DRAM traffic is the card measurement's
   question; if the reads bind, staging the wave's A fragments in dynamic shared memory (the Qwen4 kernel's shape,
   sized to the card) is the follow-up.
4. The bounds are CPU-derived (the measured 8.55e-08 / T, four orders under the 1e-3 T bound): the first card run says
   whether ds4_iq_mma_test's 1e-2 T_g T_u / 1e-3 T hold on the card. If one fails, investigate before loosening - a
   pairing or scale bug is O(1) relative, not 1e-3.
5. CHANGELOG: integration's job with measured numbers (the house rule); this report carries none yet - the card load
   supplies them.