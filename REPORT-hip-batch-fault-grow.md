# REPORT-hip-batch-fault-grow

1.3.11 run for the 226K batch-window fix's follow-up (plan: `PLAN-hip-batch-fault-grow.md`; base:
`5a6ade5747` + the review `5db2616294`; evidence: `ref/REPORT-hip-batch-fault-226k.md`,
`ref/mortar-fault-1322.log`, `ref/mortar-config.json`). No GPU was run here: GPU code was syntax-checked only,
the CPU-only test the plan names was run, and every card check is listed for the manager at the end.

Ken's rule (binding): a conversation within `--max-context` is never refused; the engine makes room. The base
commit made the window REFUSE by name when a row sat past a trailing array; this run makes the engine GROW the
trailing arrays first and WAIT for the room to be made, keeping the bound only as the last guard.

## Step 1 - grow before the check, wait for the give-way (commit `681fe400c4`)

`Verifier::stage_batch` (`engines/qfn/src/core/verify.cpp`) now grows every array that trails the ring for the
window's rows BEFORE the backed-cells bound check, in one place, and waits when the growth runs short:

- **`Verifier::rows_grow_backed`** (`engines/qfn/src/core/verify.cpp:3603`, replacing `host_grow_rows`): for
  each row's session, in `session_slot_fit`'s order - the RoPE rows (`qsa_rope_grow`, plus the YaRN table via
  `qsa_rope_yarn_fit` when the slot's conversation is at YaRN), the block-score scratch (`qsa_scores_grow`), the
  device follow pool per state (`qsa_follow_grow`: page table + pooled keys) and the pinned host copy
  (`qsa_host_grow`, keeping P125z2 Part 2's gate/`qsa_host_write_covers` check), then the drafter's copy
  (`host_follow`: follow + host). `end_cell = pos[t] + max_t + 1` - the row plus the widest window it can be
  kept from, the same target `host_grow_rows` used for the host half. Each grow runs the give-way the ring's
  growth uses INSIDE itself: the expert cache giving way for VRAM (`vram_relief` via `follow_room` /
  `vmm_grow_room_pooled` in `qsa_follow_grow_at`, `qsa_rope_grow`, `qsa_scores_grow`) and the RAM tier for the
  pin (`host_relief` inside `qsa_host_grow`). The K/V ring is deliberately NOT grown here - the batch loop grows
  it before the window is staged (`slot_grow_or_end`), and the bound stays the last guard for it (open question 2).
- **`Verifier::rows_grow_wait`** (`engines/qfn/src/core/verify.cpp:3672`): a grow that ran the give-way short
  does not refuse the window. The give-way's evictions, idle trims and loan relayouts land on OTHER threads (the
  read's, the adaptive tier's, the settle's), so the grow is retried - 250 ms steps, 30 s budget
  (`kRowsGrowWaitStepMs` / `kRowsGrowWaitBudgetMs`), each wait and the landing NAMED in the log - until the
  memory arrives. A grow that failed for no memory reason (neither `qsa_dev_pin_failed()` nor
  `qsa_host_pin_failed()`) is not waited on: it fails as before. The budget running out is the one honest end -
  as the slot grow's "no VRAM is left ... the expert cache gave all it can" - and the err says "out of memory"
  so the caller's `vram_short` path (`engines/qfn/src/program/generate.cpp:3182`) ends the slot by name and the
  engine goes on.
- **`stage_batch`** (`engines/qfn/src/core/verify.cpp:4858`): `rows_grow_wait` runs before the bound is
  computed; the old `host_grow_rows` call below the bound is gone (its host half is inside `rows_grow_backed`
  now; P125z2 Part 1's `host_epoch_stale()`/`drop_host_graphs()` stays - the grow can re-register a host copy).

## Step 2 - why an array trailed the ring at 226K (commit `18c0173645`, wiring `32485afbfd`)

**What the log shows** (`ref/mortar-fault-1322.log:1440-1487`): slot 1 (a 224,667-token conversation) was
trimmed to 224,671 cells while idle at 13:21:47 ("keeps its 224667 tokens, trimmed to 224671 cells ... its K/V
residency starts over" - `elastic_idle`, `engines/qfn/src/program/generate.cpp:17941`), admitted beside the
decoding slots at 13:21:50 (225,930 prompt tokens, 224,667 reused - fitted to the 233,472-cell target), decoded
to 226,270 while a new 60K prompt read staged 196,608 cells on a 376-slot expert-cache loan (13:21:55), the
serving thread stalled 9,150 ms in "slot grow or end", and the window at 226,270..226,272 - inside the ring
(233,472) - died on the sticky launch failure. The pre-fix build carried no named bound, so the log cannot say
WHICH array trailed; what the tree shows is the class of state that let it happen:

**The named asymmetry - three "already backed" checks decided by a number SMALLER than the window's bound.**
The window's bound is `session_backed_cells` (`engines/qfn/src/core/session.cpp:216`: the fewest cells the host
copy, the device follow pool AND the RoPE rows are mapped for at once). Three checks that gate the fit - and
therefore the window - decided from `slot_cells` + `session_host_backed_cells` instead, which leaves the RoPE
rows OUT:

- `session_slot_fit`'s grow-time early return (`engines/qfn/src/core/session.cpp:300-303` before this run):
  returned "already backed" when the ring and the host/follow min covered `cells` - without growing the RoPE
  rows when they trailed.
- `slot_fit`'s skip (`engines/qfn/src/program/generate.cpp:17410-17412` before): the same pair, so the fit was
  skipped entirely.
- `slot_grow_or_end`'s backed check (`engines/qfn/src/program/generate.cpp:18156-18161` before) - THE check that
  gates the window: declared the slot backed (no fit, no wait) on the same pair.

So a slot could be declared backed - fit skipped, window launched - while a RoPE row trailed the ring; the
window then rotated positions through an unmapped rope row. (The follow pool and host copy were covered by
`session_host_backed_cells`, so the rope rows were the array the checks could not see; the log's own numbers -
ring 233,472, row 226,270 - are exactly a row inside the ring.)

**The fix - one fit for all of them.** All three checks now require `session_backed_cells` (the scheduler's two
call `slot_backed_for`, `engines/qfn/include/strata/core/batch_rows.hpp`, the predicate the CPU test pins):
`session.cpp:307`, `generate.cpp:17418`, `generate.cpp:18170`. A lag in ANY array fails the skip, and the fit
that follows (`session_slot_fit` / `session_host_fit`) regrows whatever trails TOGETHER - rope, ring, scores,
follow, host in one call - and step 1 regrows it again at the launch site regardless. A healthy slot is
byte-identical: `session_slot_fit` grows every array to the same cells before raising `slot_cells`
(`session.cpp:324-341`), so `session_backed_cells >= slot_cells` and the skip fires as before.

**The subset movers** (grow or shrink a SUBSET of the arrays - noted, left as designed, covered at the launch
site by step 1): `session_vram_fit` (`engines/qfn/src/core/session.cpp:389`: ring + rope only - the solo
path's fit), `session_slot_rest` (`engines/qfn/src/core/session.cpp:420`: the ring back to 1 while the host
copy and follow pool stay - a resting slot, by design: "its host copy stays, so nothing is copied"),
`session_host_trim` (`engines/qfn/src/core/session.cpp:368`: host + scores only - the solo session's RAM
give-back, "the VRAM ring's residency map may name any of its slots"). None of them pulls a slot session's
follow/rope/host below an ACTIVE decoding slot's ring on the serving thread; the one that ran beside the 226K
window was the prompt read's thread (the loan), and the checks above now catch its consequence before the
window, and step 1 regrows at the window.

## Step 3 - the bound stays the last guard (in commit `681fe400c4`)

`batch_row_bound` / `first_row_past_backed` are unchanged (`engines/qfn/include/strata/core/batch_rows.hpp`);
the named refusal line stays (`stage_batch`, `engines/qfn/src/core/verify.cpp:4864-4872`). What changed is its
PLACE and its FATE: growth (with the wait) now runs before it, so it fires only when the growth itself could
not get the memory - the last guard, not the normal path - and its err now carries "out of memory", routing the
caller's `vram_short` path to the slot-ending refusal (BDONE/BRA by name, engine goes on) instead of the
ERR-and-exit a raw refusal gave (the log's `ERR verify: batch launch: ...` + exit -11 shape). The window is
retried after growth in the only sense the loop offers: the growth happens before every staging, and the group's
window is staged again on the next round once the slot fits.

## Step 4 - the tests (commit `32485afbfd`)

`engines/qfn/tests/core/batch_rows_test.cpp` (the module the plan names; the existing bound test kept
verbatim) gains, on the pure header logic:

- **grow-before-check order** (`rows_grow_end`): the 226K row at 226,270 with the follow pool pulled back to
  196,608 is refused before the grow; grown to `rows_grow_end(226270, 8)` = 226,279 and bounded by the ring
  (233,472), the SAME rows pass; a grow that got no memory leaves the bound to refuse (the last guard).
- **shrink-together** (`slot_backed_for`): a healthy slot is backed; a trailing follow pool, a trailing RoPE row
  or a trailing ring each make the slot NOT backed (the fit runs) even when the other arrays cover; a session
  backed whole is never behind except through its session's fewest number; the last backed cell is readable and
  one past is not; and any ONE array shrinking below the row un-backs the slot.

**Tests run (CPU only, one at a time):**

- `batch_rows_test` standalone (`g++ -std=c++20 -Wall -Wextra -Iinclude`, from `engines/qfn`) -> rc 0, zero
  warnings; run -> `batch_rows_test: ok`, exit 0.
- via the CPU cmake build (`cmake -S engines/qfn -B scratch/hip-batch-fault-grow/cmake-cpu -G Ninja
  -DSAGUARO_ENABLE_CUDA=OFF -DSAGUARO_ENABLE_HIP=OFF -DSAGUARO_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release`,
  configure rc 0; `--target batch_rows_test` rc 0): `ctest -R "^batch_rows_test$"` -> **Test #71 Passed**,
  100% (1/1).
- `g++ -fsyntax-only -std=c++20 -Iinclude -I/usr/local/cuda/include` (generate.cpp also
  `-DSTRATA_VERSION='"0.0.0-syntax"'`, the build's own define): `verify.cpp` rc 0, `session.cpp` rc 0,
  `generate.cpp` rc 0. As in the 226K run, `verify.cpp`/`generate.cpp` are outside the CPU build, so the real
  CUDA/HIP compile is the manager's.

No GPU binary was built or run. `serve/` was not touched, so `serve/qfn_engine.py` needs no regeneration.

## Files changed

- `engines/qfn/include/strata/core/verify.hpp` - `host_grow_rows` -> `rows_grow_backed` + `rows_grow_wait`
  (commit `681fe400c4`).
- `engines/qfn/src/core/verify.cpp` - the grow-before-check + the wait in `stage_batch`; the bound's refusal
  routed through `vram_short` (commit `681fe400c4`).
- `engines/qfn/src/core/session.cpp` - `session_slot_fit`'s early return decides by `session_backed_cells`
  (commit `18c0173645`).
- `engines/qfn/src/program/generate.cpp` - `slot_fit`'s skip and `slot_grow_or_end`'s backed check decide by
  `session_backed_cells`, via `slot_backed_for` (commits `18c0173645`, `32485afbfd`).
- `engines/qfn/include/strata/core/batch_rows.hpp` - `rows_grow_end`, `slot_backed_for` (commit `32485afbfd`).
- `engines/qfn/tests/core/batch_rows_test.cpp` - the grow-before-check and shrink-together pins
  (commit `32485afbfd`).
- `CHANGELOG.md` - the 1.3.11 bullet (commit `5bd8e882e0`).
- `REPORT-hip-batch-fault-grow.md` - this report (next commit).

## GPU tests left to the manager (none run here)

1. A real HIP/ROCm-7.1 compile of `verify.cpp`, `session.cpp`, `generate.cpp` and the engine (only
   `g++ -fsyntax-only` against the CUDA headers was possible off-card), and a CUDA compile for parity.
2. The 226K card repro on mortar's gfx1201 (the 226K report's step-4 protocol: a private copy on :8091, a long
   slot decoded past 226K beside a ~60K prompt read, interleaved). **With this run's fix the expected shapes
   are:** clean decode (the arrays stay in sync - the grow is a no-op and the guard never fires), or a NAMED
   wait line (`saguaro verify: ... waiting for the card's give-way ...`) followed by the window launching once
   the room lands, or - only if the give-way truly runs dry for 30 s - the named slot-ending refusal with the
   engine going on. A launch failure, a signal 11 or an ERR-and-exit is the fix not covering the case.
3. The no-false-refusal / no-stall check: a single long conversation decoding past 226K unchanged - the grow
   must be a no-op when the arrays are in sync, and no wait line may appear (a wait line on a healthy decode
   would mean the skip regressed).
4. The existing GPU parity/regression set - `verify_parity`, `verify_batch_parity`, `kv_stream_parity`,
   `kv_window_parity`, `qsa_scores_parity` / `qsa_scores_gfx1100_parity`, `rope_parity` - the fix only grows
   backing that was already promised and tightens a skip, so these should be byte-identical.
5. Optional, to localise the desync for good: one pass with `SAGUARO_DEBUG_SLOT_GUARD=1` (the 226K report's
   candidate 5) - with the named grow/wait lines now in the log, a crossing or a trailing-array moment will say
   which array trailed and when.

## Open questions

1. **The wait's budget and terminal.** 30 s (`kRowsGrowWaitBudgetMs`, `engines/qfn/src/core/verify.cpp`) on the
   serving thread, then the slot ends by name (the `vram_short` path) - the same terminal the slot grow gives
   when the expert cache has given all it can. If the manager would rather wait longer, or end differently, the
   constants and the terminal are both in `rows_grow_wait`. A 30 s wait WILL show as a stall line
   (`saguaro batch: stall ...`); that is the window waiting for the room, by design.
2. **The ring is not grown at the launch site.** `rows_grow_backed` grows the arrays that TRAIL the ring; the
   ring itself stays the batch loop's job (`slot_grow_or_end` + `slot_fit`, with the budget/give/fresh-room/rest
   machinery that lives in generate.cpp's lambdas). A window staged with the ring itself behind (a path that
   skips `slot_grow_or_end`) is refused by name via the guard rather than regrown there - the guard's err says
   "out of memory" and the slot ends by name. If the card data ever shows that shape, growing the ring at the
   launch site means lifting the give machinery into the verifier - a larger change, deliberately not made here.
3. **Which array trailed at 226K is inferred, not proven.** The pre-fix build carried no named bound, so the
   log shows the consequence (a row inside the ring dying on a launch) but not the array. The tree's asymmetry
   is the three checks' missing rope term (fixed) plus the subset movers (by design, covered at the launch
   site); the manager's pass 2/5 log lines (the named grow/wait lines, the give-guard) will name the array and
   the moment if it happens again.
4. **`bwindow_note` still prints `slot_cells` beside the narrowed bound** in the refusal line (the 226K review's
   nit N1) - left untouched; it is a failure-path line and the bound's own number is in the err text.
5. **The 1.3.11 heading collision** (the p40 run's open question 1) stands: CHANGELOG's `### Saguaro 1.3.11
   (unreleased)` carries both this bullet and the P40 threshold bullet; VERSION is `1.3.11-dev`; the release
   owner's commit owns the final number.

## Rules checked

- **No GPU run.** No CUDA/HIP test binary, no engine, no `nvidia-smi` load. GPU code was syntax-checked
  (`g++ -fsyntax-only` against `/usr/local/cuda/include` - the toolchain's own headers, not data) and the CPU
  build configured/built; the only binary run was the CPU-only `batch_rows_test`.
- **Worktree boundary held.** Every read/write is a relative path inside the worktree; temp files and command
  output are under `scratch/hip-batch-fault-grow/`. No `/tmp`, no `/opt/llm`, no other `/data/llm` data folder
  was read, listed or written. One command that used a `../scratch` relative hop was refused by the tool
  policy and redone without it (the binary was rebuilt/moved inside the worktree; the stray
  `engines/qfn/scratch` directory was removed); nothing outside the worktree was touched.
- **Relative paths only; no `cd ..`; no `git stash`; no `pkill -f`/`pgrep -f`.** The compiles ran with the
  shell's working directory at `engines/qfn` (a worktree subdirectory, no escape), as in the 226K run.
- **Test modules.** Only the test the plan names (`batch_rows_test`) was run, one at a time (standalone, then
  via ctest).
- **`serve/qfn_engine.py` not hand-edited.** `serve/` was not touched at all; no `server.py` change, so
  `tools/saguaro/extract_qfn_engine.py` was not needed and the extracted file is untouched.
- **Commits.** One commit per numbered step (`681fe400c4`, `18c0173645`, `32485afbfd`) plus the CHANGELOG
  (`5bd8e882e0`); named paths only, never `git add -A`. No `Co-Authored-By`, `Claude-Session` or
  `Assisted-by` lines. This report is force-added past the shared `info/exclude` (`REPORT-*.md`) the house way.
- **Unattended.** No question was asked; every plan step was carried through to the committed report.