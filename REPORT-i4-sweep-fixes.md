# REPORT-i4-sweep-fixes

`tools/card_tests/p40_sweep.sh`: the three things issue #4's tester reported from his 1.3.4 run (2x P40 layer
split, Qwen4 Q8_0, `--only SAGUARO_MMQ_DIRECT,SAGUARO_Q8_SM60,SAGUARO_MTP_Q8_SM60`, 5 pairs, no `--warm`, no
`--lock-clocks`; comment 7498378448).  All three are fixed; every check here is CPU-only - no GPU, no engine,
no `nvidia-smi`, no server.  `serve/qfn_engine.py` is untouched, so the generated-file rule is not engaged.

## What changed

### 1. `HOME: unbound variable` under `systemd-run` (commit 3e42bd540)

`set -u` plus `${XDG_CACHE_HOME:-$HOME/.cache}` on the line that built the default `--out` was a hard stop on
any box that starts the script with no `HOME` - `systemd-run`, a service unit.  The default is now worked out
*after* the arguments are read, by `default_out()`:

* `HOME` unset and `XDG_CACHE_HOME` unset -> fall back to the passwd entry's own home folder (`getent passwd`,
  then `/etc/passwd` by uid), and say so on one `NOTE:` line;
* `XDG_CACHE_HOME` set -> it alone is enough, `HOME` is never looked at;
* `--out DIR` given -> `HOME` is never needed at all;
* no `HOME`, no `XDG_CACHE_HOME`, and no passwd home -> one `STOP:` naming `--out DIR` / `XDG_CACHE_HOME`,
  exit 1.  It never guesses a path under `/`.

### 2. The disk gate's flat 20 GB a run (commit ede584150)

On a fresh install the config's session folder is empty, so `session_size_estimate()` returned nothing and the
gate fell back to 20 GB an arm: 40 arms x 20 GB = 800 GB against 383 GB free, and the sweep never started.
`session_size_of()` now READS one arm's size, in this order, and `WHY` always says which worked out:

1. the config's own session folder when it holds files - its biggest single file, one conversation's slot
   (unchanged, and still the best source when the folder has real conversations in it);
2. else `session_size_model()`: the config's context x the model's K/V per token.  The K/V rows are read from
   the model's own GGUF with `tools/gguf_reader.py` - the full-attention layers' `attn_k` / `attn_v` rows of
   one token at the GGUF's own element size (`--native` for QFN/Qwen4, `--model` / `--gguf` as fallbacks),
   over the bigger of the config's `--max-context` / `--ctx` and the sweep's own biggest `CONTEXTS=` entry,
   x2 for the token ids, the metadata and a second conversation.  A fused `attn_qkv` (Flash-Next's spelling)
   carries Q as well, so the line says that figure is an over-estimate;
3. else the flat 20 GB, and `WHY` says `ASSUMED 20 GB a run` and why nothing could be read.

The gate prints `disk: one arm's session folder is N bytes (<how>); T arms = M bytes` before it checks the
filesystem, so the operator can judge the number instead of taking it on faith.

On the reporter's shape (Qwen4-35B-A3B: 10 full-attention layers, 2 KV heads x 256 head dim, Q8_0) that is
~10.9 KB of K/V a token - within 3% of the catalog figure `tools/qwen4_fit.py` computes (1056 B x 10 layers) -
so 30K context sizes an arm at a few hundred MB, not 20 GB.

### 3. The state sample that caught idle clocks (commits 2b8a60fa2, 4691ae597)

The tester's table dropped 2 of 5 pairs as drift and marked three switches SIGN-SPLIT on dec@30K, and his note
says samples caught a card at its idle clocks (`sm=544 mem=405`) between runs.  A sample of a card that is not
working says nothing about the state the run's figures belong to.

* `measure()` now takes one MORE sample right after the warm-up request - the card once the model is loaded
  and has answered - and records it as `gpu_state.warm`;
* `p40_gpu_state.HOT_SAMPLES` is `("warm", "during")`: the pairing signature reads the two samples taken while
  the engine is loaded and has just answered.  The end-of-run sample is still recorded and printed but no
  longer pairs - it follows the run's last, shortest work and is the one most likely to catch the idle clocks;
  the card-at-rest `before` sample stays as context and never pairs either;
* the report's per-run state line prints all four (`before | warm | during | after`), the lock hint's
  maximum-clock scan reads `warm` first, and the plan's `card state:` paragraph says which samples pair.

A drift drop now means the card really moved between two loaded samples.  Older `runs.jsonl` lines (no
`warm`) read exactly as before: their hot samples are still `during` and `after`, and a line with no hot
sample at all still falls back to `before`.

`tools/card_tests/p40_repeatability.py` is untouched: it does not use `run_sig()` / `HOT_SAMPLES`, and it
already samples after `wait_ready()`.

## Files

| file | what |
| --- | --- |
| `tools/card_tests/p40_sweep.sh` | the three fixes; the header's night-1/night-2 paragraphs gain an issue-#4 paragraph, the `--out` and disk-gate notes are rewritten, the plan's `card state:` line names the pairing samples |
| `tools/card_tests/p40_gpu_state.py` | `HOT_SAMPLES`, its comment, and `run_sig()`'s docstring |
| `tools/test_p40_sweep_disk.py` | `sweep()` grows a `drop=` (environment variables to remove); `harness()` runs with `cwd=ROOT` (the model estimate imports `tools/gguf_reader.py` by that relative path); two new classes, 11 new tests |
| `tools/test_p40_sweep_split.py` | `split_card_state()` builds the four-sample shape; the drift test moves to the loaded samples; three new tests |

Commits (named paths, no attribution lines): `3e42bd540`, `ede584150`, `2b8a60fa2`, `4691ae597`.

## Tests run, and their results

CPU only, one module at a time, `/opt/llm/saguaro/.venv/bin/python` from the repo root:

| module | base | now | result |
| --- | ---: | ---: | --- |
| `tools/test_p40_sweep_disk.py` | 13 | 24 | **24 OK** (4.1 s) |
| `tools/test_p40_sweep_split.py` | 13 | 16 | **16 OK** (1.2 s) |
| `tools/test_p40_sweep_report.py` | 5 | 5 | **5 OK** (0.5 s) - unchanged, re-run to prove the old shapes still read |

What the new tests pin:

* **HOME** - a missing `HOME` still runs with an explicit `--out`; a missing `HOME` falls back to the passwd
  entry (an absolute `out:` under it, with the `NOTE:`); `XDG_CACHE_HOME` alone is enough and prints no
  `NOTE:`; with `getent` AND `/etc/passwd` both unreadable (a fake `getent`, and an `awk` stand-in that fails
  only the `-F:` passwd lookup so the script's other `awk` uses keep working) `default_out` returns 1 and
  names `--out DIR` - and never says "unbound variable".
* **disk gate** - a synthetic GGUF (10 layers x `attn_k`/`attn_v` at [512, 2048] F32) sizes an arm at
  `ctx x 40960 x 2` with an empty session folder; the config's own `--max-context` wins over a smaller
  `CONTEXTS=`; a fused `attn_qkv` is flagged as an over-estimate; the config's own session folder still wins
  when it holds files; no model and no session files falls back to exactly 20 GB with `ASSUMED 20 GB a run`
  in `WHY`; the gate's print and the `session_size_of` call are in the script.
* **state sampling** - `HOT_SAMPLES == ("warm", "during")`; an idle end-of-run sample no longer makes a run
  DRIFT (and its `544` never reaches the signature); a record with no loaded sample falls back to `before`;
  `measure()` takes `card_warm` after the warm-up request and records it, and the report prints all four.

Also checked by hand: `bash -n` clean; every edited heredoc's Python compiles (`measure`, `report`,
`busy_check`, `write_cfg`, `session_size_estimate`, `session_size_model`); the three `default_out` paths and
the three `session_size_of` paths driven directly; `--dry-run` on a fake config prints the new `card state:`
paragraph.  Scratch files were kept under `scratch/` and removed.

## GPU tests left to the manager

Nothing here touched a card.  For the 2x P40 box (issue #4's config):

1. **The disk gate on the real model.**  Run the sweep with the fresh-install config and read the new
   `disk:` line: it must size an arm from the model's K/V (a few hundred MB at 30K), not 20 GB, and the sweep
   must start.  This is the one check that proves the GGUF's `attn_k` / `attn_v` spelling matches the real
   Qwen4 Q8_0 file - the test uses the synthetic models' spelling.
2. **The `warm` sample is at load clocks.**  In `runs.jsonl`, compare each run's `gpu_state.warm` against its
   `during`: both should carry the card's load clocks.  If `warm` still catches idle clocks on a P40, the
   artefact has moved rather than gone (see open question 1).
3. **The drift drops and SIGN-SPLITs fall.**  Re-run the three switches from the 1.3.4 table
   (`SAGUARO_MMQ_DIRECT`, `SAGUARO_MTP_Q8_SM60`, `SAGUARO_Q8_SM60`, 5 pairs) and compare the `state` column
   and the SIGN-SPLIT list against the table in the issue comment.
4. **A `systemd-run` start.**  Start the sweep under `systemd-run` (no `HOME`) and confirm it gets past the
   old line-179 stop and resolves the default `--out` from the passwd entry.
5. **The identity gate is untouched** by any of this, but a re-run is the chance to confirm the 5/5 greedy
   identity still holds on the tuned-drafting config the tester mentioned.

## Open questions

1. **The `warm` sample follows a 16-token warm-up request.**  On a box where 16 tokens do not ramp the card's
   clocks, `warm` could still catch idle clocks - and then `warm` vs `during` would DRIFT, the same artefact
   moved rather than removed.  The card run (GPU test 2) is what settles it.  If it happens, the fix is to
   take the sample after the first *measured* request instead, or to lengthen the warm-up; both change what a
   run does, so neither is taken here on speculation.
2. **The K/V estimate uses the GGUF's own element size, not the engine's KV cache dtype.**  The engine's
   `--kv int8` / `q8_0` cache is its own choice; the GGUF's `attn_k` dtype is a proxy.  On the reporter's
   shape the proxy lands within 3% of `tools/qwen4_fit.py`'s catalog figure, which is why it is believed -
   but it has not been checked against a real model file, and a model whose GGUF dtype differs from its cache
   dtype would be sized off.
3. **A fused `attn_qkv` is counted whole, Q included**, so Flash-Next's estimate is an over-estimate.  The
   line says so; correcting it would need the head layout, which the GGUF does not carry.
4. **The x2 margin** (token ids, metadata, a second conversation) is a judgement call, not a measurement.
   The 12-02 incident's ~1.5 GB folders are the only real figure on hand and they are not from this shape.
5. **Whether the idle samples were really the cause.**  Night 2 proved this box has a host-side speed state
   the card's clocks never show; the tester's SIGN-SPLITs on dec@30K may be that, not the sampling.  The
   re-run (GPU test 3) will say which.
6. **`p40_repeatability.py`** still records `before` / `during` / `after` and never pairs on state, so it is
   unaffected - but if it ever grows a pairing rule it will need the same warm sample.

## Notes on the run rules

* The plan's "never commit REPORT/PLAN files" yields to this run's brief ("write ./REPORT-i4-sweep-fixes.md
  ... and commit it"); the precedence the sibling reports record.  The report is force-added past the shared
  `info/exclude` that names `REPORT-*.md` - the house way.  The PLAN is left uncommitted.
* No GPU run, no CUDA/HIP test binary, no engine, no `nvidia-smi` load; the card-facing checks are listed
  above for the manager.  Nothing outside the worktree was read, listed or written; scratch stayed under
  `scratch/`.  No sub-agents.  Named-path commits, no `Co-Authored-By` / `Claude-Session` / `Assisted-by`
  lines.