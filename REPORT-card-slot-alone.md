# REPORT-card-slot-alone

Task: `PLAN-card-slot-alone.md` - MEASURE ONLY (no code) on mortar's 9070 XT: Qwen4-35B-A3B UD-Q4_K_XL HIP with
production's config shape, the baseline the `slot-alone-speed` fix is judged against. Three measurements:
(a) solo-path decode tok/s at 30K/100K/200K, (b) the same conversation alone in a batch slot ("batch slot 0 writes
the rest"), (c) the copy-back cost when `SAGUARO_SLOT_KEEP=0` sends it back to solo, at 100K and 300K.

## What changed

Nothing in the repo. The plan is a measurement task and every step of it needs a GPU on mortar's 9070 XT, which this
run may not touch (the cards serve other work; no CUDA/HIP binary, no engine, no `nvidia-smi` load). So no code, no
config and no test module was changed or run. What this run produced is the research and the tooling the manager
needs to take the measurements:

- the three measurements pinned to the exact code paths and log markers they exercise (below);
- a measurement script, `scratch/card-slot-alone/measure.py`, that orchestrates the three arms against a running
  server and reads the figures from the stable per-turn records. It is **untested** - written with no GPU and no
  server to run against - and `scratch/` is gitignored, so it is not committed; it is a starting point for the
  manager, who should prefer the harness the plan names (`sm.py` / `common.py` / `r6.py` / `card.py` / `holder.py`)
  where it already does the job.

No path outside the worktree was read, listed or written (the production config at `/opt/llm/saguaro/...`, the
harness at `/data/llm/saguaro-rc-vram/scratch`, `/data/llm/docs/BENCHMARKING.md`, `/tmp/gpu-status` and the SSH agent
socket are all outside it and were not touched). The plan's `plans/q1/card-slot-alone/RESULT.md` (results, "not in
git") was not created: there are no results to put in it. The manager writes it when the arms run.

## Files

- `REPORT-card-slot-alone.md` - this report (the only committed file; force-added past the shared `REPORT-*.md`
  exclude, the house way).
- `scratch/card-slot-alone/measure.py` - the untested measurement script (not committed; `scratch/` is gitignored).

## Tests run and their results

None. The plan names no test module, and the brief forbids anything that uses a GPU, so no test module was run. The
only commands executed were syntax/smoke checks of the scratch script itself, not repo tests:

- `python3 -m py_compile scratch/card-slot-alone/measure.py` - compiles clean.
- `python3 scratch/card-slot-alone/measure.py --help` - argparse works.

## The three measurements, pinned to the code

All three run against one server started from a `~/scratch` copy of
`/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl-hip.json` (own port 8091+, own paths), the QFN engine
(`saguaro-qfn`, backend hip, one 9070 XT) with `--batch N` (N >= 2) and `--mtp`. The reference solo figure for
(a) is already on record: `docs/BENCHMARKS.md:47` - RX 9070 XT, Qwen4-35B-A3B UD-Q4_K_XL, 1M context, int8 K/V, MTP
(Lamina, 89% accepted), one GPU: **108.6 tok/s** (105.8-122.4), prefill 2273 / 4438 tok/s.

**(a) solo-path decode tok/s at 30K/100K/200K.** One request, alone, on an idle engine: the driver takes the solo
path - `GEN` on the main context with MTP drafts, "the fastest stream" (`serve/qfn_engine.py:2144-2152`, the solo
phase at `:2199`). Read `decode_tok_s` from the turn record (`GET /metrics/turns`), not the engine log's prose (its
wording moves between releases; `docs/BENCHMARKS.md:22`). The record carries no `decode_tok_s` field: it is
`engine_generated / (engine_write_ms / 1000)` (`serve/server.py:7967`, filled by `_turn_record` at
`serve/server.py:5464`; schema in `serve/turn_record.py:20`).

**(b) the same conversation alone in a batch slot - "batch slot 0 writes the rest".** A (long) starts alone and
decodes; a 2nd short request B arrives, which promotes A into a batch slot - `BGEN` with the prefix A already has
(`serve/qfn_engine.py:2263`, "promoted: it continues in a batch slot from here"); B is cancelled (its client
disconnects mid-stream, `serve/server.py:7911`, `finish="disconnect"`); A keeps decoding, alone but still in its
slot, because `SAGUARO_SLOT_KEEP=1` (the default) makes `_may_go_solo()` refuse to send it back
(`serve/qfn_engine.py:2124-2137`: it returns `False` while `SAGUARO_SLOT_KEEP != "0"`). The engine's summary line
for A carries "(the first token only: batch slot N writes the rest)" when the move happened after its first token
(`serve/qfn_engine.py:415-420`, the `moved` group). Read A's `decode_tok_s` from the turn record.

**(c) the copy-back cost when `SAGUARO_SLOT_KEEP=0` sends it back to solo, at 100K and 300K.** Same promotion, but
with `SAGUARO_SLOT_KEEP=0` `_may_go_solo()` can return `True` once A is alone again (`serve/qfn_engine.py:2133-2137`:
needs `slot_cache`, `SAGUARO_PARALLEL_SOLO` not `0`, `times < SOLO_AGAIN_MAX` (2), `left >= SOLO_AGAIN_MIN_LEFT`
(32)), so the driver `BSTOP`s the slot (`serve/qfn_engine.py:2497`) and the engine copies the whole conversation
back into the main context before decoding solo with drafts again (`serve/qfn_engine.py:2510-2527`, "back to the
solo path"). The cost is the gap between the driver sending `BSTOP` and solo decoding resuming. Measure it with the
server started under `SAGUARO_BATCH_TRACE=1` (the driver's `btrace` lines, `serve/qfn_engine.py:695-698`): the gap
between the `send> BSTOP <slot>` line and the `back to the solo path` line, both stamped by `serve/logctx.py`.

Switches and thresholds that matter (all read per request from the server's environment):
`SAGUARO_SLOT_KEEP` (on; `0` = solo means the main context again), `SAGUARO_SLOT_SOLO` (on, with `SLOT_KEEP` and
slot admit), `SAGUARO_PARALLEL_SOLO` (on; `0` = a slot that finds itself alone finishes in the slot) -
`docs/SETTINGS.md:2329-2332`. `SLOT_KEEP_MIN_TOKENS = 16384` (`serve/qfn_engine.py:2681`): a conversation must reach
that before its slot is kept, so every depth here (30K and up) qualifies.

## GPU tests left to the manager

Run on mortar's 9070 XT, per the plan's card rules (ssh with the plan's `SSH_AUTH_SOCK`, CLAIM its `/tmp/gpu-status`,
`sudo -n systemctl stop saguaro` only if active and start it again after, own port 8091+ and paths, never touch
`/opt/llm/saguaro` or Paul; each window <= 15 min with >= 5 min of production between; stop every server started).
Method per `/data/llm/docs/BENCHMARKING.md`: interleave the arms, rotate the order.

1. **(a)** Start the server from the `~/scratch` copy of the production config (default `SAGUARO_SLOT_KEEP`). For
   each of 30K / 100K / 200K prompt tokens: one request alone, greedy, ~256 tokens; read `decode_tok_s` from
   `GET /metrics/turns`. Compare against the 108.6 tok/s reference.
2. **(b)** Same server. A (long) decoding alone; a 2nd short request B; cancel B (disconnect mid-stream); A keeps
   decoding in its slot. Read A's `decode_tok_s`; confirm the engine's summary line says "batch slot N writes the
   rest". This is the slot-alone decode speed the `slot-alone-speed` fix is judged against.
3. **(c)** Restart the server with `SAGUARO_SLOT_KEEP=0` and `SAGUARO_BATCH_TRACE=1`. At 100K and 300K: promote A
   into a slot, cancel B, let A go back to solo; measure the `BSTOP`-to-solo-resume gap from the btrace lines (the
   copy-back cost - the "seconds of idle GPUs at 300K tokens" the `SLOT_KEEP` comment at
   `serve/qfn_engine.py:2129-2131` describes).

`scratch/card-slot-alone/measure.py` automates the orchestration (`--mode ab` for 1-2, `--mode c` for 3 with
`--serve-log`); it is untested, so review the request orchestration and the log parsing before trusting a figure.
Write the results to `plans/q1/card-slot-alone/RESULT.md` (not in git), per the plan.

## Open questions

1. **The script is untested.** The request orchestration (promote A by arriving B mid-decode, cancel B by
   disconnect) and the copy-back timing are read out of the source but never executed. The manager should confirm on
   the first run that B's arrival really promotes A (the "writes the rest" line) and that the btrace lines carry
   stamps - `btrace` writes to the server's stderr, and whether that stream is stamped depends on how this server
   wraps stderr (`serve/logctx.py` stamps stdout; the engine log gets millisecond stamps).
2. **(b)'s figure mixes the solo first token with the slot decode.** The turn record gives one `decode_tok_s` per
   request, so A's figure includes the solo first token before the promotion. For a ~256-token answer that is a
   small bias, but if the fix is judged on the pure slot decode speed the manager may want the engine's own per-leg
   figures instead.
3. **(c)'s "solo decoding" marker is a judgement call.** The plan says "time from BSTOP to solo decoding". The
   btrace gap `BSTOP` -> "back to the solo path" is the engine's stop + copy-back; the first solo *token* also pays
   the solo read (reusing the copied session) and the first draft. The manager should pick the marker that matches
   what the `slot-alone-speed` fix optimises.
4. **The `slot-alone-speed` plan is not in this tree.** `plans/q1/slot-alone-speed/PLAN.md` (the fix this baseline
   is judged against) is not present, so the exact comparison the baseline feeds is unknown; the measurements above
   follow `PLAN-card-slot-alone.md` as written.
5. **Prompt sizing.** `measure.py` approximates ~4 chars/token (as `tools/card_tests/mortar_pressure.sh` does); the
   actual `prompt_tokens` is read from the turn record, so the manager should confirm each arm landed near its
   target depth (30K/100K/200K, and 100K/300K for (c)).