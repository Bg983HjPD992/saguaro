# SWITCH-TABLE - card-prep-137 step 1: the off switch of every 1.3.7 card-batch port

One build carries every switch below (the manager's merged 1.3.7 candidate); an arm is one engine start with the
switch set explicitly (=1 on / =0 off, never unset - the p40_sweep lesson). "Where" names the file:line of the
switch's read: `1.3.6` when the read is in this branch's base (v1.3.6, HEAD), `branch` when it is only on the
pending port branch (the line moves on merge; the name does not). Hosts: **mangonel** = 4x T4 sm_75 (CUDA),
**mortar** = RX 9070 XT gfx1201 (HIP), **paul** = P40 sm_61 (CUDA 12.x only - CUDA 13 dropped sm_61),
**mac** = Apple Silicon (Metal).

Ports with NO off switch are named at the end (int-137a adds them; no other branch was edited).

## 1. port-df2-qwen4 - the Qwen4 DFlash2 block drafter (content already merged into 1.3.6)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_DF2_QWEN4` | lifts the Qwen4 `--draft dflash2` refusal; loads the RadixArk pack under the generalised drafter | unset or `=0` | **0 (off)** | 1.3.6 `engines/qfn/src/program/generate.cpp:3837` (branch `saguaro/q1-port-df2-qwen4` :3781) | CUDA T4 + P40 (sm_61 needs CUDA 12.x), HIP gfx1201. Metal refuses whatever the switch says (`SAGUARO_HAVE_DFLASH2` guard). Solo DFlash2 path only - `--batch`/serve refuse DFlash2, so the 2-chat case is an inertness regression |
| `SAGUARO_DF2_ATTN_MODE` | A/B knob, not an on/off: the block-attention mask | unset (keys on `geo::kQwen4`: Qwen4 causal, Flash-Next non-causal) | unset = follow the pack | 1.3.6 `engines/qfn/src/core/dflash2.cpp:526` (same on the branch) | same as above; `=causal` / `=noncausal` for the mask A/B |

The branch also carries the 9169 gfx12 window block (row 3's key) and 9240 (the drafter loads on
`SAGUARO_PRIMARY_DEVICE`, not device 0 - a multi-GPU start item, not a switch).

## 2. port-df2-suffix - the suffix copy-ahead skip + the dynamic 131K vocab band (pending)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_DF2_FASTDRAFT` | both mechanisms: the greedy-only copy-ahead skip + the dynamic vocab band (Qwen4's 248,320-row head, no static vocab file) | unset or `=0` | **off** | branch `saguaro/q1-port-df2-suffix`: `engines/qfn/src/core/dflash2.cpp:370` (the band) + `engines/qfn/src/program/generate.cpp:29898` (the skip) | same as row 1, and it needs row 1's switch on (`SAGUARO_DF2_QWEN4=1` + `--draft dflash2`): with the Qwen4 DFlash2 drafter not running there is nothing to skip or band. The band is inactive on Flash-Next by construction (its vocabulary is not 248,320) |

## 3. port-gfx12-defaults - the 9165 table rows + the 9169 window defaults (pending; the base gfx12 table is in 1.3.6)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_GFX12_DEFAULTS` | the WHOLE gfx12 arch-defaults table (the branch grows it from 5 to 10 rows: + `SAGUARO_Q8_PACKED`, `SAGUARO_CKPT_POOL`, `SAGUARO_SLOT_CKPT_MOVE`, `SAGUARO_SLOT_COPY_DIRECT`, `SAGUARO_SLOT_COPY_BATCHSYNC`) AND the 9169 DFlash2 window block (cap 4, conf 0.10) | `=0` | unset = **on, gfx12 only** | table: branch `engines/qfn/src/core/arch_defaults.cpp:23` (1.3.6 :21 carries the base 5-row table with the same key); 9169 block: branch `engines/qfn/src/program/generate.cpp:7012` (not in 1.3.6). 1.3.6 also reads the same key at `engines/qfn/src/core/native_dense.cpp:76` and `engines/qfn/src/program/generate.cpp:3920` (the gfx12 prefill-chunk default) | **mortar only** (HIP gfx1201/gfx1200; the table is consulted by the HIP build alone). Caveat (branch report §6.2): `--draft-conf 0` does NOT survive the 9169 default - an explicit 0 is pruned at 0.10 anyway; `SAGUARO_GFX12_DEFAULTS=0` is the true off switch |

## 4. port-qsa-gather - ALREADY-HAVE audit + the kv_window_parity fp16 arm (pending; test-only)

**No switch - and none owed.** The port adds no engine code (the on-card QSA gather has been engines/qfn's
`--kv-resident` design since engine 0.1.5); its one change is the parity test's fp16 arm
(`engines/qfn/src/kernels/kv_window_parity.cpp`), which no engine binary reads. The card test is the ctest pair
(`kv_window_parity` - now EIGHT rows, fp16 among them - and `kv_stream_parity`), not an A/B. For context, the
optional `--kv-resident` measurement knob that already exists: `SAGUARO_KV_MAIN_OFF` (1.3.6
`engines/qfn/src/core/layer.cpp:1557`, keeps the main layers fully resident - a measurement A/B, not this port's).

## 5. burst-edit - the burst switches (already in 1.3.6; the branch adds the design doc + the A/B tool)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_BURST_EDIT` | burst-a: the streak trigger + the suffix drafter's forward-cursor re-lock | unset or `=0` | **off** | 1.3.6 `engines/qfn/src/program/generate.cpp:15959` (serve loop) and `:30076` (solo loop) | CUDA + HIP, serve and solo loops. **Metal NOT applicable** (the burst switches arm in the CUDA/HIP loops; Metal keeps its own drafter) |
| `SAGUARO_BURST_WIDE` | burst-b1: the solo verify window widened to 64 | unset or `=0` | **off** | 1.3.6 `engines/qfn/include/strata/kernels/verify_kernels.hpp:46` | solo-only (CUDA/HIP) |
| `SAGUARO_BURST_BET` | burst-b2: the AIMD bet over the lookup window's width | unset or `=0` | **off** | 1.3.6 `engines/qfn/src/program/generate.cpp:15965` (serve) and `:30081` (solo) | CUDA/HIP |

The branch's own tool `tools/card_tests/burst_edit_ab.py` runs the four-arm A/B (off / a / w / aw) with the
EXACTNESS / FIRED / ANSWERED gates; `scratch/card-137/card_ab.py` re-runs the same arms inside the common case
set. All three claim greedy token equality (the switches change only which window verifies).

## 6. port-conv-reuse - the re-rendered reply is not re-read (pending)

**NO off switch** (int-137a adds it). Verified: the branch adds no new `SAGUARO_*` name over 1.3.6 in
`serve/qfn_engine.py` + `serve/server.py` (the two files' name sets are identical); `TurnReuse` is always on.
Server-side Python, so it acts on every host that runs the Qwen4 server (all backends). Its card test is the
**returning-turn** case (a two-turn chat with the reply carried back re-rendered): the server window must print
the splice line, `reused_tokens` must show the prompt-but-last-token reuse, and the negative cases (edited
system prompt, restart between turns) must fall back.

## 7. port-basalt-speed-1211 - three bit-identical kernel speed-ups (pending)

| item | switch | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| #7 the router's pick (sort once, two integer reductions) | **none** - bit-identical by construction, CPU-proven (`router_pick_parity`) | - | always on | `engines/qfn/src/kernels/cuda/native_router.cu` (branch) | every card that runs the router kernels (CUDA + HIP). Build-vs-build A/B (branch vs 1.3.6) is the measurement |
| #8 the prompt attention's transposed scores slab | **none** - layout-only, bit-identical by construction | - | always on | `engines/qfn/src/kernels/cuda/qsa_prompt_attn.cu` `prompt_attn_kernel` (branch) | the v1 kernel's cards: CUDA (T4, P40) + the HIP build of the same file. Build-vs-build A/B |
| #9 the q4_0 gather's uint4 windows through the register pipeline | `SAGUARO_PA_Q4_PREFETCH` | `=0` forces off anywhere | unset = **on by default on Turing** (the sm75-series rule, as mode 1's `SAGUARO_PA_V1_PREFETCH`); `=1` forces on | branch `engines/qfn/src/kernels/cuda/qsa_prompt_attn.cu:2622` | **paul/mangonel's T4 (sm_75)** only in practice: mode 4 is the `--kv q4_0` prompt attention, Turing's mode 4 also needs the existing `SAGUARO_PROMPT_ATTN_Q4_TC=1` opt-in (1.3.6 `qsa_prompt_attn.cu:2586`); `SAGUARO_PROMPT_ATTN_Q4=0` still drops to the old kernel; `SAGUARO_SM75_PERF=0` turns it off with the series. P40: mode 4 is unreachable (the dispatcher's Volta gate) |

## 8. port-maya-1211 - the 12-11 Maya wave (pending; the DS4 flow + calibration + reserve items are already in 1.3.6)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_DS4_CPU_FLOW` | the DS4 GGUF CPU-lane flow (EXL3-shaped steps instead of two barrier batches) | `=0` restores the two-batch shape | unset = **on** | 1.3.6 `src/ds4/ds4_model.cu:13977` (branch :13567 - merged) | the DS4 engine (`saguaro-ds4`), GGUF packs with RAM experts: mangonel 4x T4 + mortar 9070 XT split (IQ2_XS/IQ1_M class) |
| `SAGUARO_DS4_CPU_FLOW_CHECK` | re-runs each iq/both call's steps and memcmps the flow's outputs (twice the time; a line every 256 calls or on any difference) | unset | **off** | 1.3.6 `src/ds4/ds4_model.cu:13978` (branch :13739/:13894) | same as above |
| `SAGUARO_DS4_LANE_LPT` | the flow's ticket order: longest-jobs-first (+ the mixed-batch look-ahead order) | `=0` the entry order as it was | unset = **on** | branch `src/ds4/ds4_model.cu:13645` / `:13797` / `:13974` (read via `saguaro_env("DS4_LANE_LPT")`, the rename layer; NOT in 1.3.6) | same as above |
| `SAGUARO_DS4_LANE_CAL` | the lane-calibration verdicts; `--ppl` / `--profile-run` now default it to `none` (an explicit setting still wins) | an explicit value wins; the fix's default is the off for those modes | per-run default (`none` for ppl/profile-run) | 1.3.6 has it (branch `src/ds4/ds4_main.cpp:5483`, `src/ds4/ds4_model.cu:10338`) | the DS4 engine |
| `SAGUARO_DS4_ACT_COPY` | the mx path's per-job activation copy (2-socket Xeon: 0.67 -> 0.25 ms a call) | `=0` reads in place | unset = **on** | 1.3.6 has it (branch `src/ds4/ds4_model.cu:13611`) | the DS4 engine, mx (GGUF fp) packs |
| `SAGUARO_LOOP_GUARD_MEMO` | the loop-guard's per-conversation memos (the whole-conversation scans become string-keyed lookups; same decisions) | unset or `=0` | **off** | branch `serve/loop_guard.py:338` (NOT in 1.3.6) | server-side: any host running the Qwen4 server (all backends) |
| `SAGUARO_LOOP_GUARD_COLLAPSE_MAX` | the collapse limit's character cap (numeric) | - (a tuning knob) | `COLLAPSE_MAX_CHARS` | 1.3.6 has it (branch `serve/loop_guard.py:695`) | server-side |
| `SAGUARO_GLM_THINK_RESERVE` | the thinking-budget reserve floor the answer-room reserve works above | - (a tuning knob; the reserve itself is the fix) | `1024` | 1.3.6 has it (branch `serve/server.py:7601` / `:7819`) | server-side (Qwen4 answer-room reserve: `max_tokens` meeting the budget still gets content) |
| GLM sleep-backoff event waits | the draft-round host waiting (spin 8 then sleep 50 us) | **no switch** - unconditional, output-neutral (host waiting only, as upstream's) | - | branch `src/core/glm_fast_state.hpp` `wait_event` + `src/core/glm_window.cu` `win_pipe_pick` | the GLM engine (CUDA; HIP where compiled) |
| Ling one-pass top-k | the sampled decode's target dist (one heap pass instead of the 40/T list) | **no switch** - greedy (`T <= 0`), `top_k` off and `top_k >= V` keep the old path verbatim | - | branch `src/ling/ling_main.cu` `build_target_dist` | the Ling engine (mortar 9070 XT / T4); sampled decode only |

## 9. port-t75-fused-prompt - the fused Turing prompt experts + W8 (base in 1.3.6; W8 + the 9285 downs pending)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_PF_FUSED_SM75` | the fused prompt experts on Turing (the base port; 1.3.6 has it) | unset or `=0` | **off** | 1.3.6 `engines/qfn/src/prefill/moe_fused.cu:651`, `engines/qfn/src/prefill/moe_fused_iq.cu:1323`, and the start-up print's gate at `engines/qfn/src/prefill/prefill.cpp:1514` (branch `moe_fused_iq.cu:1527`) | **T4 sm_75 only** (Turing) |
| `SAGUARO_PF_FUSED_W8` | the W8 shared-codebook form of the fused int8 kernels (the race fix F-1 rides it) | unset or `=0` | **off** | branch `engines/qfn/src/prefill/moe_fused_iq.cu:1665` (NOT in 1.3.6) | T4 sm_75 only |
| `SAGUARO_PF_FUSED_SM75_DN` | the 9285 Q4_K downs behind the fused prompt experts | `=0` rolls them back to MMQ/FP16 | unset = **on** (with `SAGUARO_PF_FUSED_SM75=1`) | branch `engines/qfn/src/prefill/moe_fused_iq.cu:1479` (NOT in 1.3.6) | T4 sm_75 only |

Bit-identity claims: the W8 form is claimed bit-exact (the card test diffs the `prefill_fused_iq_test` output-bits
hashes `SAGUARO_PF_FUSED_W8=0` vs `=1`, ctest variant `prefill_fused_iq_test_sm75_w8`); the 9285 pair's Q4_K down
reading the IQ4_XS gate/up's H sums is the one path whose bytes move (F-3's fix confines it to that pair).

## 10. port-batch-mtp-metal - the Metal batch MTP K/V binding fix (pending)

**NO off switch** (int-137a adds one if an arm is wanted; no other branch was edited). Verified: the branch adds
no new `getenv`/`environ` read over its merge-base. The fix binds each drafter's K/V to the slot holding its
session (`mtp_kv_register` takes the owning session); "feature-OFF" in the branch's words means no MTP drafter
(the config without `--mtp`), not a switch. **mac (Metal) only.** The card test is the two-chat A/B (tokens equal
drafting-off, greedy) plus the batch (>=2 slots) acceptance test - the A/B alternative is build-vs-build
(branch vs 1.3.6).

## 11. solo-loop-removal - the one-mode rewrite (pending)

**NO off switch** (int-137a adds one if an arm is wanted). Verified: the branch adds no new `SAGUARO_*` name over
its merge-base; the rewrite is unconditional - the solo pipelined loop is gone, every request runs through the
batch machinery (one slot = one-mode). **All backends.** The A/B is build-vs-build (branch vs 1.3.6): the soak
(`scratch/card-137/soak_solo_loop.py`) runs the same case set against both builds, bar = nowhere slower than
1.3.6, plus the `--batch 1` start proof (INFO `batch_slots=1`, `slot_drafts=1`, no server warning) and finding-1's
gate (a config where not one slot session fits exits 2 with the "--serve needs --batch" message, not READY with
zero slots).

## 12. SAGUARO_CKPT_LIVE_REUSE - the checkpoint live reuse (in 1.3.6, off)

| switch | what it selects | off | default | where | hosts / backends |
| --- | --- | --- | --- | --- | --- |
| `SAGUARO_CKPT_LIVE_REUSE` | a checkpoint state array whose bytes are identical to the chunks the file already holds is reused from the live state instead of re-written (with the turn-save delay it is the `delay120reuse` policy) | unset or `=0` (`atoi != 0` enables) | **off** | 1.3.6 `engines/qfn/src/core/session_dir.cpp:142` (see also `engines/qfn/include/strata/core/session_log.hpp:31`, `engines/qfn/src/core/session_log.cpp:653`); the generated switch table lists it at `serve/env_switches.py:66` | engine-side session save: any engine host with turn saves on (backend-agnostic C++ - CUDA, HIP, Metal). The card A/B is the 12-conversation x 3-turn save run (`scratch/card-137/ckpt_reuse_ab.py`, policies `delay120` vs `delay120reuse`) |

## Ports with NO off switch (int-137a adds them)

| port | why there is none | what the card batch does instead |
| --- | --- | --- |
| port-qsa-gather | no feature added (test-only; nothing to turn off) | the ctest pair (`kv_window_parity`, `kv_stream_parity`), no A/B |
| port-conv-reuse | no new key; `TurnReuse` always on (server-side) | the returning-turn case on the candidate install; the negative cases pin the fallbacks; a build-vs-1.3.6 comparison if the manager wants the delta |
| port-basalt-speed-1211 (#7, #8) | bit-identical by construction, CPU-proven | build-vs-build A/B (the same case set against both builds); #9 has its switch (row 7) |
| port-maya-1211 (GLM backoff, Ling top-k) | output-neutral by construction (host waiting; the old path kept for greedy/no-top_k) | same-token A/B against the pre-port build where a pre-port build exists; otherwise the spot checks the branch report names |
| port-batch-mtp-metal | a bug fix with no pre-fix "off" that is still correct | the two-chat A/B + the batch acceptance test on the Mac; build-vs-build if an arm is wanted |
| solo-loop-removal | the removal is unconditional | build-vs-build soak (`soak_solo_loop.py`), bar = nowhere slower than 1.3.6 |