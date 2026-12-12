# card-137 - the 1.3.7 card batch's script set

PLAN-card-prep-137 step 2. Everything here runs on a card box (the manager's); nothing in this set was run
against a GPU from the prep worktree. One engine build carries the whole batch (`SAGUARO_TEST_EXE` or
`--build`): the arms are env, the builds are the box's candidate (a merged 1.3.7 branch) and - where a port has
no off switch (SWITCH-TABLE.md's last table) - the 1.3.6 baseline.

## The files

| file | what it is |
| --- | --- |
| `SWITCH-TABLE.md` | step 1: every port's off switch (file:line), default, hosts/backends; the no-switch ports named for int-137a |
| `arms.json` | the machine arm registry (the switch table's arms, per port: env sets, exactness claims, hosts) |
| `card_ab.py` | the A/B runner: interleaved arms with the order rotated, the six cases, the greedy-equality + answered gates, the speed table, the clock lock |
| `corpus.py` | the deterministic corpora: the read-prompt filler, the six edit entries (burst-edit's starter set, carried), the case prompts |
| `soak_solo_loop.py` | solo-loop-removal's soak: one-mode build vs the 1.3.6 build, the FIX-REPORT's case shape, the start proof, finding 1's gate |
| `ckpt_reuse_ab.py` | SAGUARO_CKPT_LIVE_REUSE's 12 x 3 save A/B (delay120 vs delay120reuse), card_run.py's shape |
| `agent_replay.py` | the agent-like replay, carried unchanged from git history 66fc16b780 (`scratch/save-tuning/`) |
| `mortar_ab.sh` | the mortar variant: port 8091, the short case set, the box's standing rules printed |
| `smoke_card_ab.py`, `smoke_ckpt_soak.py` | the CPU-only smokes of the pure halves (the prep run's verification; re-runnable anywhere) |
| `test-config.json`, `test-config-hy4.json` | the synthetic configs the dry runs and the preflight refusals were checked with |

## How to run (the manager)

Every start is a cardrun test copy: its own engine log, its own session/var folder under `--out`, no api_key -
never the live box's sessions (`tools/card_tests/cardrun.py`; a start that would write into the install is
refused before it begins). Ports: 8092+ for the common batch, 8091 for the mortar variant (the plan's).

**mangonel (4x T4, CUDA)** - the cards are shared with the live web UI: each arm under five minutes. Claim the
box the house way first (the manager's hold: `/tmp/mangonel.hold`, production unloaded through llama-swap -
docs/RELEASE-CHECKS.md's rule).

```
SAGUARO_TEST_EXE=<candidate build> /opt/llm/saguaro/.venv/bin/python scratch/card-137/card_ab.py \
    <config.json> --port 8092 --host mangonel --lock-clocks --ports df2-qwen4,df2-suffix,burst-edit,basalt-pa-q4,t75-fused,conv-reuse
```

- `--dry-run` prints the arms x cases x rough wall estimate and starts nothing - run it first.
- The per-port case lists are the ports' own (SWITCH-TABLE.md); `basalt-pa-q4` needs the config to run
  `--kv q4_0` (+ `SAGUARO_PROMPT_ATTN_Q4_TC=1` for Turing's mode 4); `df2-*` needs `--draft dflash2` +
  `--draft-model <the RadixArk pack>` + `--spec 6 --draft-cap 6` in the config.
- Items #7/#8 of port-basalt-speed-1211 and port-conv-reuse have NO off switch: run the same case set against
  the branch build and the 1.3.6 baseline build (two `--build`/`SAGUARO_TEST_EXE` runs, compare the tables).
- The burst-edit branch's own tool (`tools/card_tests/burst_edit_ab.py`, on that branch) remains available for
  its four-arm run with the FIRED gate; `card_ab.py` re-runs the same arms inside the common case set.

**mortar (RX 9070 XT, HIP)** - the gfx12 rows (the plan's mortar variant):

```
CFG=<config.json> SAGUARO_TEST_EXE=<HIP build> ./scratch/card-137/mortar_ab.sh --ports gfx12-defaults,df2-qwen4
```

Port 8091, the short case set (`--full` adds read100k). The box's standing rules are printed at start; the
mortar test protocol section of /data/llm/AGENTS.md was not readable from this worktree (the run rules keep
every path outside it off-limits) - the manager's claim steps run around the script.

**paul (P40, CUDA 12.x only - CUDA 13 dropped sm_61)**: the same `card_ab.py` shape with `--host paul`; the
sm_61 build refuses what the burst-b2 re-probe refused (the burst switches apply; `basalt-pa-q4`'s mode 4 is
unreachable on Pascal - the dispatcher's Volta gate - so skip that port there).

**mac (Metal)**: `conv-reuse`'s single arm (server-side) plus port-batch-mtp-metal's two-chat A/B (build vs
build - the port has no off switch; `card_ab.py --ports conv-reuse` and the batch acceptance test the branch's
FIX-REPORT names). The burst switches and DFlash2 do NOT apply on Metal.

**solo-loop-removal (no off switch - build vs build)**:

```
/opt/llm/saguaro/.venv/bin/python scratch/card-137/soak_solo_loop.py <config.json> \
    --candidate <one-mode build> --baseline <1.3.6 build> --port 8092 --reps 2 --check-fit-gate
```

The bar: nowhere slower than 1.3.6 beyond `--tol` (default 2%; `--tol 0` is the strict bar), per case, plus
the start proof (INFO `batch_slots=1`, `slot_drafts=1` with `--mtp`, no "runs one at a time" warning) and
finding 1's gate (the not-one-fits config exits 2, not READY). NOTE: the plan's `bench/onemode5-1210/run.py`
is not in this worktree or anywhere in this repo's git history (checked); the soak's shape is reconstructed
from the branch's FIX-REPORT card-test section (the file's header says so).

**SAGUARO_CKPT_LIVE_REUSE (in 1.3.6, off)**:

```
SAGUARO_TEST_EXE=<candidate build> /opt/llm/saguaro/.venv/bin/python scratch/card-137/ckpt_reuse_ab.py \
    --config <config.json> --port 8092 --reps 2
```

The 12-conversation x 3-turn save run (pauses 3-120 s, seed 7 - the save-tuning shape), policies `delay120`
vs `delay120reuse`, interleaved with the order rotated. The reuse's own figure: `ckpt_use` > 0 on the reuse
arm and the writes no higher than delay120's for the same traffic.

**The port-maya-1211 items the common case set does not cover** (the branch report's card tests): the DS4
CPU-lane flow (`saguaro-ds4` CLI: `SAGUARO_DS4_CPU_FLOW_CHECK=1` a short decode - `0 differed` every 256 calls;
then `SAGUARO_DS4_CPU_FLOW=0` vs default for bit-identity and `--bench` timing; `SAGUARO_DS4_LANE_LPT=0` vs
default), the loop-guard memo (`SAGUARO_LOOP_GUARD_MEMO=1` a long agent session - the guard's decisions in the
log the same; `card_ab.py --ports loop-guard-memo` carries the arms), the answer-room reserve (a Qwen4 request
at `max_tokens` = the thinking budget: non-empty content, `finish_reason: stop`), the GLM sleep-backoff (same
tokens as the pre-port build, no core pinned by the pick loop) and the Ling one-pass top-k (sampled answers
identical at the same seed, tok/s up). These are engine-CLI or single-request checks on the box, listed here so
they are not lost; the plan's case set is the server-side common one.

## The conventions this set follows (and the two docs that could not be copied)

- The plan names `/data/llm/docs/BENCHMARKING.md` ("copy it in, do not commit it") and the mortar test protocol
  in `/data/llm/AGENTS.md`. Both live OUTSIDE this worktree, and the run rules refuse every path outside it -
  neither was read. What the set uses instead is the in-tree record of the same conventions:
  `docs/BENCHMARKS.md` (the measurement shape: greedy medians, the several-at-once figures, "read figures from
  the machine's own records, not from prose"), `tools/card_tests/p40_sweep.sh` (interleaved on/off arms, the
  order rotated, the clock lock's shape - `sudo nvidia-smi -lgc/-lmc`, given back on exit, opt-in on a
  production box), `tools/card_tests/burst_edit_ab.py` (the arm/gate shape: explicit env per arm, one start per
  arm per rep, EXACTNESS/ANSWERED gates, speed reported not required), `tools/card_tests/cardrun.py` (the test
  copy), `docs/RELEASE-CHECKS.md` (the hosts and the box rules).
- Clocks: `--lock-clocks` is opt-in (a production box's cards serve other work); without it the figures carry
  the clock caveat (p40_sweep's night-1 lesson: two clock states on one card moved an unchanged binary's
  decode +-47%).
- Every figure the tables print is the engine's own (its serve lines, its session counts) or the server's own
  (`/tokenize`, `usage.cached_tokens`, the streamed TTFT) - never a client-side guess.

## What was verified here (CPU-only, no GPU, no engine, no server started)

- `py_compile` over the seven Python files; `bash -n` over the shell script; `corpus.py --selftest` (the
  determinism + shape checks); `card_ab.py --dry-run` and `soak_solo_loop.py --dry-run` over the synthetic
  configs beside them (`test-config.json`, `test-config-hy4.json` - the plans print, nothing starts, and the
  bad-shape paths exit 2: unknown port / case / arm, a non-QFN config refused by the preflight);
  `ckpt_reuse_ab.py`'s usage/error paths (rc 2);
- the two smokes (`smoke_card_ab.py`, `smoke_ckpt_soak.py` - the burst-edit precedent's inline smoke of the
  pure halves): the serve/batch line parsers over all four shapes the engine prints plus junk, `arg_value`'s
  last-occurrence rule, the grader's gates (identity PASS/FAIL, non-exact arms ungated, unfinished and empty
  answers FAIL, the speed table), the session-event counts, the folder/write-bytes figures, the start proof,
  the replay's determinism;
- the GPU/card runs are the manager's; the list is in REPORT-card-prep-137.md.