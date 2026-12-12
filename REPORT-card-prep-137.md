# REPORT-card-prep-137 — the 1.3.7 card batch prepared so card time goes to measuring (Ken 12-11)

Run: unattended, CPU-only, inside the worktree `saguaro/q1-card-prep-137` (base `saguaro/q1-rel-136`, v1.3.6).
Plan `PLAN-card-prep-137.md` (the plan stays uncommitted; this REPORT is committed per the run brief, which
overrides the plan's "uncommitted" line — the house way per the port reports' own §6.1 notes). No GPU of any
kind was touched: no CUDA/HIP test binary, no engine, no `nvidia-smi` (not even a query), no server started.
Every port branch was read read-only (`git show saguaro/q1-<task>:...`); no other branch was edited. Nothing
outside the worktree was read, listed or written.

## 0. What changed (three commits, named paths, no attribution lines)

| commit | part |
| --- | --- |
| `7d551ae159` | step 1: `scratch/card-137/SWITCH-TABLE.md` — the switch table (below) |
| `e54e444304` | step 2: the script set in `scratch/card-137/` (12 files, +2132 lines) |
| (this commit) | step 3: this REPORT |

No engine, serve, tools or docs file changed — the run is table + tooling only. `serve/qfn_engine.py` untouched
(the generated-file rule is not engaged: nothing under `engines/` or `serve/` was edited).

## 1. The switch table (step 1)

The full table is `scratch/card-137/SWITCH-TABLE.md` (committed); the machine-readable arms are
`scratch/card-137/arms.json`. Summary — the off switch of every batch port, its default, and the hosts/backends
it acts on (mangonel = 4x T4 sm_75 CUDA, mortar = RX 9070 XT gfx1201 HIP, paul = P40 sm_61 CUDA 12.x only,
mac = Metal). "1.3.6" = the read is in this branch's base; "branch" = only on the pending port branch.

| port | switch (off) | default | where | hosts / backends |
| --- | --- | --- | --- | --- |
| port-df2-qwen4 | `SAGUARO_DF2_QWEN4=0` (A/B knob `SAGUARO_DF2_ATTN_MODE` unset) | off | 1.3.6 `engines/qfn/src/program/generate.cpp:3837`, `engines/qfn/src/core/dflash2.cpp:526` | CUDA T4 + P40 (sm_61 on CUDA 12.x), HIP gfx1201; Metal refuses regardless (`SAGUARO_HAVE_DFLASH2`); solo DFlash2 path only (serve refuses it — the 2-chat case is an inertness regression) |
| port-df2-suffix | `SAGUARO_DF2_FASTDRAFT=0` | off | branch `engines/qfn/src/core/dflash2.cpp:370` + `generate.cpp:29898` | as above, and it needs `SAGUARO_DF2_QWEN4=1` (the band is inactive on Flash-Next by construction) |
| port-gfx12-defaults | `SAGUARO_GFX12_DEFAULTS=0` | unset = on, gfx12 only | branch `engines/qfn/src/core/arch_defaults.cpp:23` (table) + `generate.cpp:7012` (9169 block); 1.3.6 `arch_defaults.cpp:21`, `native_dense.cpp:76`, `generate.cpp:3920` carry the base table + chunk with the same key | **mortar only** (HIP; the table is consulted by the HIP build alone). `--draft-conf 0` does NOT survive the 9169 default — the env switch is the true off |
| port-qsa-gather | **none — none owed** (test-only: the `kv_window_parity` fp16 arm; no engine code) | — | — | the card test is the ctest pair (`kv_window_parity` eight rows, `kv_stream_parity`), not an A/B |
| burst-edit | `SAGUARO_BURST_EDIT=0`, `SAGUARO_BURST_WIDE=0`, `SAGUARO_BURST_BET=0` | off | 1.3.6 `generate.cpp:15959`/`:30076`, `verify_kernels.hpp:46`, `generate.cpp:15965`/`:30081` | CUDA + HIP serve/solo; **Metal NOT applicable** |
| port-conv-reuse | **NO off switch** (no new `SAGUARO_*` name over 1.3.6 — verified by the name-set diff of `serve/qfn_engine.py` + `serve/server.py`) | — | — | server-side, any host; int-137a adds the switch; the card test is the returning-turn case |
| port-basalt-speed-1211 | #7 + #8: **none** (bit-identical by construction, CPU-proven). #9: `SAGUARO_PA_Q4_PREFETCH=0` | #9: unset = on by default on Turing | branch `engines/qfn/src/kernels/cuda/qsa_prompt_attn.cu:2622` | #9: T4 sm_75 only (mode 4 = `--kv q4_0`; Turing needs `SAGUARO_PROMPT_ATTN_Q4_TC=1`); #7/#8: every card that runs the kernels — their A/B is build-vs-build |
| port-maya-1211 | `SAGUARO_DS4_CPU_FLOW=0`, `SAGUARO_DS4_CPU_FLOW_CHECK` unset, `SAGUARO_DS4_LANE_LPT=0`, `SAGUARO_LOOP_GUARD_MEMO=0`; GLM sleep-backoff + Ling one-pass top-k: **no switch** (output-neutral) | flow on, check off, LPT on, memo off | 1.3.6 `src/ds4/ds4_model.cu:13977`/`:13978` (flow + check, merged); branch `ds4_model.cu:13645`/`:13797`/`:13974` (LPT), `serve/loop_guard.py:338` (memo); `ds4_main.cpp:5483` + `ds4_model.cu:10338` (LANE_CAL, in 1.3.6), `ds4_model.cu:13611` (ACT_COPY, in 1.3.6) | DS4 items: the `saguaro-ds4` engine (mangonel 4x T4 + mortar 9070 XT split, GGUF RAM-expert packs); memo: server-side, any host |
| port-t75-fused-prompt | `SAGUARO_PF_FUSED_SM75=0`, `SAGUARO_PF_FUSED_W8=0`, `SAGUARO_PF_FUSED_SM75_DN` unset (= on with SM75=1) | off / off / on | 1.3.6 `engines/qfn/src/prefill/moe_fused.cu:651`, `moe_fused_iq.cu:1323`, `prefill.cpp:1514` (base SM75, merged); branch `moe_fused_iq.cu:1665` (W8), `:1479` (DN) | **T4 sm_75 only** |
| port-batch-mtp-metal | **NO off switch** (no new `getenv` over the merge-base — verified) | — | — | **mac (Metal) only**; a binding fix — "feature-OFF" is the config without `--mtp`; int-137a adds a switch if an arm is wanted; the A/B alternative is build-vs-build |
| solo-loop-removal | **NO off switch** (no new `SAGUARO_*` name over the merge-base — verified; the one-mode rewrite is unconditional) | — | — | all backends; int-137a adds a switch if an arm is wanted; the A/B is build-vs-build (`soak_solo_loop.py`) |
| SAGUARO_CKPT_LIVE_REUSE | `SAGUARO_CKPT_LIVE_REUSE=0` | **off** (in 1.3.6) | 1.3.6 `engines/qfn/src/core/session_dir.cpp:142` (+ `session_log.hpp:31`, `session_log.cpp:653`; `serve/env_switches.py:66`) | engine-side session save: any engine host with turn saves on (backend-agnostic C++) |

**Ports with NO off switch (int-137a adds them; no other branch was edited):** port-conv-reuse,
port-batch-mtp-metal, solo-loop-removal, basalt-speed #7/#8, maya-1211's GLM sleep-backoff and Ling one-pass
top-k. port-qsa-gather needs none (no feature added). The batch covers the no-switch ports build-vs-build (the
same case set against the branch build and the 1.3.6 baseline) — `card_ab.py` takes the build per run.

**Merge status** (checked per branch: `git merge-base --is-ancestor` + the switch reads in HEAD): df2-qwen4's
content, the three burst switches, the base `SAGUARO_PF_FUSED_SM75`, the DS4 CPU-flow/LANE_CAL/ACT_COPY items,
`SAGUARO_GLM_THINK_RESERVE`, `SAGUARO_LOOP_GUARD_COLLAPSE_MAX` and the base gfx12 table + chunk are **already
in 1.3.6**; df2-suffix, gfx12's 9165 rows + 9169 block, basalt-speed, the rest of maya-1211 (LANE_LPT, memo,
GLM backoff, Ling top-k), t75's W8 + 9285 downs, conv-reuse, batch-mtp-metal and solo-loop-removal are
**pending**. The arms name switches, not branches, so the registry survives however the manager merges them.

## 2. The script set (step 2) — how to run

`scratch/card-137/` (committed; the gitignored folder's named-path force-add, the house way cf. 66fc16b780):
`README.md` (the how-to, per host), `SWITCH-TABLE.md`, `arms.json`, `card_ab.py` (the A/B runner), `corpus.py`
(the deterministic corpora), `soak_solo_loop.py` (solo-loop-removal's soak), `ckpt_reuse_ab.py` +
`agent_replay.py` (the CKPT_LIVE_REUSE save A/B), `mortar_ab.sh` (the mortar variant), the two smokes and the
two synthetic configs. `README.md` carries the full per-host commands; the shape in one line each:

- **mangonel** (shared with the live web UI — each arm ≤ 5 min): `SAGUARO_TEST_EXE=<build> <venv python>
  scratch/card-137/card_ab.py <config.json> --port 8092 --host mangonel --lock-clocks --ports ...`. One build,
  one cardrun test copy per arm per rep (own engine log, own session/var folder under `--out`, no api_key —
  never the live sessions; a start that would write into the install is refused), the arm's env set explicitly,
  the arm order rotated per rep (A/B/A/B), the six cases (solo + two-chats decode, 30K + 100K reads sized by
  the server's own `/tokenize`, a returning turn streamed for TTFT, the edit/rewrite corpus), the gates
  (EXACTNESS for the arms the registry marks exact, ANSWERED; speed reported not required), the opt-in clock
  lock (`sudo nvidia-smi -lgc/-lmc` at the card's max, given back on exit), and a soft per-arm budget warning
  at 5 min. `--dry-run` prints the plan and starts nothing.
- **mortar** (the gfx12 rows): `CFG=<config> SAGUARO_TEST_EXE=<HIP build> ./scratch/card-137/mortar_ab.sh` —
  port 8091, the short case set (`--full` adds read100k), the box's standing rules printed at start.
- **paul**: the same `card_ab.py` with `--host paul` on the CUDA 12.x sm_61 build (the burst switches apply;
  `basalt-pa-q4`'s mode 4 is unreachable on Pascal — skip that port there).
- **mac**: `conv-reuse`'s single arm + port-batch-mtp-metal's two-chat A/B (build-vs-build); the burst
  switches and DFlash2 do not apply on Metal.
- **solo-loop-removal**: `soak_solo_loop.py <config> --candidate <build> --baseline <1.3.6 build> [--reps 2]
  [--check-fit-gate]` — the FIX-REPORT's case shape (lone chat, two chats, long prompt beside a decoding chat,
  32K context, idle VRAM give-back), the start proof (`batch_slots=1`, `slot_drafts=1` with `--mtp`, no "runs
  one at a time" warning), finding 1's gate, the bar nowhere slower than 1.3.6 beyond `--tol`.
- **CKPT_LIVE_REUSE**: `ckpt_reuse_ab.py --config <config> --port 8092 [--reps 2]` — the 12-conversation x
  3-turn save run (pauses 3-120 s, seed 7), policies `delay120` vs `delay120reuse`, interleaved with the
  policy order rotated; the figures are the tree's `/proc` write_bytes floor + the session folder's exact
  growth + the returning TTFTs + the landed/dropped/`ckpt_use` counts.

**The two docs the plan names could not be copied.** `/data/llm/docs/BENCHMARKING.md` and the mortar test
protocol in `/data/llm/AGENTS.md` are OUTSIDE this worktree, and the run rules refuse every path outside it —
neither was read, so neither is copied in. What the set uses instead is the in-tree record of the same
conventions, named in `README.md`: `docs/BENCHMARKS.md` (the measurement shape), `tools/card_tests/p40_sweep.sh`
(interleaved arms, rotation, the clock lock's shape), `tools/card_tests/burst_edit_ab.py` (the arm/gate shape),
`tools/card_tests/cardrun.py` (the test copy), `docs/RELEASE-CHECKS.md` (the hosts and the box rules). If the
manager wants the exact protocol text in the worktree, that copy is his (the paths are his to read).

**The soak's original could not be copied either.** `bench/onemode5-1210/run.py` is not in this worktree or
anywhere in this repo's git history (checked: `git log --all` over the path and the name). The soak's shape is
reconstructed from `saguaro/q1-solo-loop-removal`'s FIX-REPORT card-test section, which names the cases; the
file's header says so. If the manager holds the original, the case list is a diff away.

## 3. Expected wall time per host (rough — the dry run prints the same estimates)

From docs/BENCHMARKS.md's own figures (mangonel 4x T4: Qwen4 UD-Q4_K_XL decode 77-98 tok/s, prefill ~650-1000
tok/s; mortar 9070 XT: decode 108.6, prefill 2273-4438; paul P40: decode 70, prefill ~857-990; mac M2 Max:
decode 62, prefill ~619-635), plus a model load per engine start (the batch starts one server per arm per rep
— the switches are read at start). Per arm, all six cases:

| host | load | arm (6 cases) | arm (5 cases, no read100k) | notes |
| --- | --- | --- | --- | --- |
| mangonel (4x T4) | ~90 s | **~7.0 min** | **~4.5 min** | the 5-min rule for the shared boxes: run read100k in a dedicated window or drop it (`--cases`); the runner warns, never kills |
| mortar (9070 XT) | ~50 s | **~2.8 min** | **~2.1 min** (the variant's default set) | the fastest box; the gfx12 rows fit a shared window |
| paul (P40) | ~100 s | **~6.9 min** | **~4.8 min** | CUDA 12.x sm_61 build only; no `basalt-pa-q4` (mode 4 unreachable) |
| mac (M2 Max) | ~60 s | **~7.1 min** | **~4.3 min** | conv-reuse's single arm + the Metal A/Bs |

Per batch block (arms x the arm time, one rep):

| block | arms | mangonel | mortar | paul |
| --- | --- | --- | --- | --- |
| gfx12 rows (`gfx12-defaults` 3 + `df2-qwen4` 3) | 6 | — | ~17 min | — |
| df2 pair (`df2-qwen4` 3 + `df2-suffix` 2) | 5 | ~35 min | ~14 min | ~35 min |
| burst-edit (4 arms) | 4 | ~28 min | ~11 min | ~28 min |
| basalt #9 (2 arms, T4 only) | 2 | ~14 min | — | — |
| t75 fused (3 arms, T4 only) | 3 | ~21 min | — | — |
| conv-reuse + loop-guard-memo (1 + 2 arms) | 3 | ~21 min | ~8 min | ~21 min |
| solo-loop soak (2 builds x 2 reps + fit-gate) | — | ~25 min | ~15 min | ~25 min |
| CKPT_LIVE_REUSE A/B (2 policies x 2 reps) | — | ~30 min | ~20 min | ~30 min |

The replay-bound runs (soak, ckpt A/B) are pause-dominated, so their wall time is close on every box; the
case-bound runs scale with the card. Clock-locked, the figures are comparable across arms; unlocked, they carry
the clock caveat (p40_sweep's night-1 lesson: two clock states on one card moved an unchanged binary's decode
+-47%).

## 4. Tests run, and their results (all CPU-only; no GPU, no engine, no server started)

- `py_compile` over the seven Python files — clean.
- `bash -n scratch/card-137/mortar_ab.sh` — clean.
- `corpus.py --selftest` — OK (determinism across builds, the six edit entries' shape, the case prompts, the
  JSONL round-trip).
- `card_ab.py --dry-run` over `test-config.json` (synthetic, in the set): the host filter, the port narrowing,
  the arm registry's env sets and exactness flags all print correctly; `soak_solo_loop.py --dry-run` likewise.
- The bad-shape paths, all rc 2: unknown port, unknown case, unknown arm, `--host mac --ports gfx12-defaults`
  (no port of that host), `mortar_ab.sh` without CFG, `ckpt_reuse_ab.py` without a config and with an unknown
  policy. The preflight refusal, rc 1 with its words: a non-QFN config (`test-config-hy4.json`) is refused
  before any start; the no-build case is refused by the preflight too.
- `smoke_card_ab.py` — SMOKE OK: the serve/batch line parsers over all four shapes the engine prints (plain,
  cancelled, moved-to-a-slot, the batch slot's) plus junk; `arg_value`'s last-occurrence rule (the engine's
  sequential parse); the grader's gates (identity PASS, an exact arm's diff FAILs naming arm + case, non-exact
  arms ungated, an unfinished edit entry and an empty answer FAIL, the speed table renders).
- `smoke_ckpt_soak.py` — SMOKE OK: the session-event counts (the serve line + the folder's say line), the
  folder's exact bytes, the process tree's write-bytes floor, the start proof's three figures, the replay's
  determinism and aggregates.
- The plan names no test module for this step, so no unittest module was run (the run-only-plan-named rule);
  the smokes above are the burst-edit precedent's inline smoke of the pure halves.

## 5. GPU tests left to the manager (none run here — the cards serve other work)

**The batch itself** (the plan's card time): the `card_ab.py` runs per host above (mangonel's ports, mortar's
gfx12 rows via `mortar_ab.sh`, paul's burst/df2 arms, mac's conv-reuse + Metal A/Bs), `soak_solo_loop.py` per
box, `ckpt_reuse_ab.py` on mangonel + mortar. Each arm's EXACTNESS gate is the port's own claim; a diff is a
defect, not a tuning question.

**The per-port card tests the branch REPORTs owe** (listed so they are not lost; the pointers are the reports'
own sections):

- **port-df2-qwen4** (§8): the CUDA T4 (sm_75) + P40 (sm_61, CUDA 12.x) + HIP gfx1201 builds; the Qwen4
  DFlash2 run (`SAGUARO_DF2_QWEN4=1`, `--spec 6 --draft-cap 6`); the greedy-identity bar (DFlash2 arm = the
  draft-off arm = the MTP-only arm, token for token); the acceptance + tok/s A/B; the `SAGUARO_DF2_ATTN_MODE`
  A/B; the 9169 cap/conf A/B on the 9070 XT; 9240's multi-GPU start (`SAGUARO_PRIMARY_DEVICE` != 0); the
  Flash-Next regression (the OFF arm's bit-identity on-card); the VRAM pricing (`df2_vram_note`).
- **port-df2-suffix** (§7): the builds; the two new unit tests' first run (`ctest -R
  'suffix_copy_test|dflash2_vocab_band_test'`); the greedy identity (upstream: 512/512 bit-exact); the speed A/B
  (+11.7% spec decode upstream, to re-measure); the 2-chat inertness arm; the copy-ahead home workload (the
  edit/JSON/refactor prompts); the band's mid-vocab fallback; the Flash-Next regression; the VRAM (the band
  adds no head copy).
- **port-gfx12-defaults** (§4): the gfx1201 HIP build + the CUDA build's syntax check on a ROCm/CUDA host; the
  9169 cap/conf A/B (greedy tokens equal, +14.9..64.8% upstream to re-measure); the 9165 stack A/B (the
  start's "gfx12 (RDNA4): 10 exact speed switches" line); the Q8_PACKED subset bisect; the 9194 CHECK
  (`dflash2_gemm_bench` on gfx1201 — which variant is fastest per shape; the checksum-against-variant-1 comes
  first if a variant table is ever wanted); ten clean starts.
- **port-qsa-gather** (§7): `ctest -R kv_window_parity` (now EIGHT rows — the fp16 arm has never run anywhere;
  this is its first run) and `ctest -R kv_stream_parity`; the optional `--kv-resident` A/B
  (`SAGUARO_KV_MAIN_OFF=1`) is a measurement task, not a port obligation.
- **burst-edit** (§5): step 2's exactness bar (the split-read agreement via `--prefill-until` at a few depths
  with `SAGUARO_LOGPOS`, the end-to-end agreement + `tools/qfn/kl.py compare` per quant class, the burst
  identity 0-vs-1); step 3's card A/B (`burst_edit_ab.py` or this batch's burst arms) on mangonel's 4x T4,
  mortar's 9070 XT and paul's P40 (CUDA 12.x build only); NOT Mac. The predecessor items owed since burst-b1/b2
  (`resident_plan_parity`, `expert_multi_test` on an AVX-512 host, the T=64 VRAM against `batch_graph_bytes`).
- **port-conv-reuse** (its card-test section): the two-turn chat with the reply carried back re-rendered — the
  server window's splice line, `/metrics`' `reused_tokens` (the whole prompt but the reply's last token
  reused), the first token well under a second on a long chat; the negative cases (an edited system prompt, a
  restart between turns) fall back. This batch's `returning` case covers the shape.
- **port-basalt-speed-1211** (§6): the standard engine build + the parity harnesses; `ctest -R
  'router_pick_parity|q4_win_parity'` (CPU, anywhere); the router's bitwise gate (`router_top10_parity`,
  `native_multi_parity`, `turbo_skip_parity`, `route_resident_parity`, `route_window_parity`);
  `qsa_prompt_attn_parity` (its q4_0 fmt skips below sm_80 — on the T4 #9's gate is item 5); #9's T4 bitwise
  A/B (`SAGUARO_PA_Q4_PREFETCH=0/1` with `--kv q4_0` + `SAGUARO_PROMPT_ATTN_Q4_TC=1`, outputs bitwise equal,
  then the speed arm); the branch-vs-1.3.6 speed A/B (this batch's build-vs-build shape); HIP
  (`hip_prompt_attn_wmma 32768 2048 3` — the wmma kernel is untouched, it is the TU's regression check); the
  P40 smoke (mode 4 unreachable there).
- **port-maya-1211** (its card tests): the DS4 CPU-lane flow (`SAGUARO_DS4_CPU_FLOW_CHECK=1` a short decode —
  `0 differed` every 256 calls, any nonzero is a stop-ship bug; the `SAGUARO_DS4_CPU_FLOW=0` bit-identity A/B;
  the `--bench` speed A/B; `SAGUARO_DS4_LANE_LPT=0` vs default); the DS4 calibration (#1561/#1580: `--ppl`
  writes no verdicts, a decode start still gets its lane policy, the store-churn watchdog without a hang); the
  loop-guard memo (a long agent session: the guard's per-request time drops, the decisions the same); the
  answer-room reserve (32768/32768 → non-empty content, `finish_reason: stop`, `think_budget=25087`); the GLM
  sleep-backoff (same tokens as the pre-port build, no core pinned by the pick loop); the Ling one-pass top-k
  (sampled answers identical at the same seed, tok/s up).
- **port-t75-fused-prompt** (its GPU list): the W8 bit-identity (`prefill_fused_iq_test` with
  `SAGUARO_PF_FUSED_SM75=1` + `TILE=128`, `SAGUARO_PF_FUSED_W8=0` vs `=1`, the output-bits hashes matching and
  the one-shot W8 line appearing with `=1`; per family with `--only=` — the K-quant pairs first); the
  parity/error budget (`prefill_fused_iq_test_sm75_dn`/`_sm75_kq`); the F-3 regression (the four IQ4_XS pairs
  unchanged); the card A/B (fused on/off on the live pack, the start-up print gated per F-4, the 9285 downs'
  rollback with `SAGUARO_PF_FUSED_SM75_DN=0`); the W8 speed on the T4; the HIP syntax check where a compiler
  exists.
- **port-batch-mtp-metal** (its GPU list): the Mac build; the two-chat A/B (tokens equal drafting-off, greedy);
  the batch (≥2 slots) acceptance test — two or more conversations drafting at once, each slot's drafts reading
  and writing their own MTP K/V and `mtp_row0` rows (it fails if every slot still shares slot 0's).
- **solo-loop-removal** (its list): finding 1's gate (the not-one-fits config exits 2 — this batch's
  `--check-fit-gate`); the one-mode soak vs 1.3.6-rc5 (this batch's `soak_solo_loop.py`; watch the long-prompt
  numbers — if they are slower, the CPU prefill share at `--batch 1` is real); the Mac row (the `"parallel": 4`
  → 3-slot clamp); test 7 (the no-room fallback: wait/retry with another request running, honest `ram`/`vram`
  failure with nothing running, the direct path reclaims); the CI suite.
- **SAGUARO_CKPT_LIVE_REUSE**: this batch's `ckpt_reuse_ab.py` (the reuse's own figure: `ckpt_use` > 0 on the
  reuse arm, the writes no higher than delay120's for the same traffic).

## 6. Open questions (for the manager / int-137a)

1. **The two protocol docs could not be copied** (`/data/llm/docs/BENCHMARKING.md`, the mortar section of
   `/data/llm/AGENTS.md` — outside the worktree, the run rules refuse them). The in-tree equivalents are named
   in `README.md` §conventions; if the batch is to follow the external protocol's letter, the manager copies
   them in (his paths to read) and diffs the set.
2. **The soak's original** (`bench/onemode5-1210/run.py`) is not in the worktree or its history; the shape is
   the FIX-REPORT's. If the original exists, the case list is a diff away (the soak's verdict bar is the
   FIX-REPORT's: nowhere slower than rc5).
3. **int-137a's switches**: conv-reuse, batch-mtp-metal, solo-loop-removal (and, if an arm is wanted, basalt
   #7/#8 and maya's GLM backoff / Ling top-k) have no off switch today; until int-137a lands, their arms are
   build-vs-build. The switch table's last table is the list.
4. **The 1.3.7 candidate's shape**: the batch names switches, not branches, so it survives the merge order; but
   the arms that exist depend on which branches land (the merge-status list in §1). If a pending branch does
   not land, its port's arms simply do not run — the registry degrades by port, not by run.
5. **mangonel's 5-minute rule vs read100k**: an arm with the 100K read is ~7 min by estimate on the T4s. The
   runner warns, never kills; the manager either drops read100k from the shared window (`--cases`) or runs it
   in a dedicated one. The 100K read is the ports' long-context case (the df2/gfx12 reports' post-long-prompt
   figures live there), so it is kept in the set, not cut.
6. **mortar's clock lock is best-effort**: `rocm-smi --setperflevel high` has no in-tree precedent (the tree
   only ever reads rocm-smi); the script says what it did. If the box's driver wants `--setsclk/--setmclk`,
   the manager's one-liner replaces it in `mortar_ab.sh`.
7. **The conv-reuse reply guard**: the returning case assumes the client carries the engine's own reply back
   (the port's design note: a client that put a different answer at that place would have its edit overwritten
   by the engine's own tokens). The case measures the splice; a re-rendered-by-a-different-model reply is the
   fallback path, which the port's own tests pin.
8. **The gfx12 9169 block prunes an explicit `--draft-conf 0`** (the branch report §6.2: the block cannot tell
   unset from an explicit 0). The A/B uses the env switch (`SAGUARO_GFX12_DEFAULTS=0`), which is the true off;
   the explicit-0 escape is a one-line fix in both carrier branches if the manager wants it.

## 7. Run-rule compliance

No GPU runs (no CUDA/HIP test binary, no engine, no `nvidia-smi` — not even a query; there is no GPU on this
host). Nothing outside the worktree read, listed or written (relative paths only; the one absolute path in the
verification commands is the sanctioned `/opt/llm/saguaro/.venv/bin/python`). Temp files and command output
under `scratch/` (the gitignored folder; the reference report copies the run read the branches' REPORTs into
stay there, uncommitted — they are recoverable from the branches' git). Named-path commits (never `-A`), one
per numbered step, no Co-Authored-By / Claude-Session / Assisted-by lines. The PLAN stays uncommitted (the
shared `info/exclude` names it, queried through `git check-ignore` only); this REPORT is force-added past the
same exclude (line 1103) per the run brief, the house way. `serve/qfn_engine.py` untouched; no other branch
edited; no sub-agents; no question asked — every step decided and carried through.