# REPORT-port-poly-batchmtp-prefix

Task: `PLAN-port-poly-batchmtp-prefix.md` — PolyStrata PRs **570** + **545**
(REPORT-up-poly-1207 top-10 item 8, "batch-mtp sizing audit + shared-prefix KV").
Base: `saguaro/dev` @ `ec20e9978` (VERSION 1.3.5-dev). Role: coder. Date: 2026-12-08.

## 0. Verdict — NO CODE CHANGED (the item is two audits and one idea; none of the three lands)

Item 8 is **not** marked "evaluate" or "conditional" in the source report, so its applicability was
answered first (as the plan requires) and the audit was carried out in full.  The audit's result is
that **there is nothing to port**: PR 570's buffer-sizing bug classes have no counterpart in this
tree, PR 545's automatic shared-prefix LRU is the survey's own **IDEA** row (the use case is already
covered here), and PR 545's `_system_turn_end` multi-system-turn fix + atomic batch `warm_start` have
**no landing site** (this tree's `serve/` has neither the machinery nor the engine INFO keys they key
on).  Per the house precedent the "port EXACTLY what the upstream PR does" rule does not license
porting dead code (cf. REPORT-port-basalt-glm-kv-int8's ALREADY-HAVE and REPORT-port-basalt-drafter-
graphs's NO CODE CHANGED), so this report is the deliverable.  Nothing was built into an engine, no
switch was added, no NOTICE credit was owed (no PolyStrata code crossed over), and the version stays
1.3.5-dev (a zero-change task; the plan's 1.3.6 target is for when a change lands).

The cited source report (`/data/llm/saguaro-q1-up-poly-1207/REPORT-up-poly-1207.md`) and the upstream
clone (`/data/llm/ref/`) are both **off-limits** under the run brief, so the inputs were reconstructed
inside the worktree (the deviation is recorded in §6): the report was recovered from this repo's git
history (`git show 24c790e68:REPORT-up-poly-1207.md`), and the two PRs were read from GitHub with
`gh` (public PR reads only) into `scratch/port-poly-batchmtp-prefix/`.

## 1. What item 8 asks, and the survey's own classification

Source report §2 item 8 ("batch-mtp sizing audit + shared-prefix KV — PRs 570, 545") gives:

- **(a)** "audit our `--batch-mtp` / `SAGUARO_BATCH_MTP` / `SAGUARO_PIPED_MTP`
  (`engines/qfn/src/program/generate.cpp:837,3372`) against their buffer-sizing bug classes
  (`at_rows`/`step_h_`/`moe_card` scratch when `card_rows > buf_rows`);"
- **(b)** "their automatic shared-prefix KV LRU + atomic `warm_start` under batch, and the
  `_system_turn_end` **multi-system-turn** fix (Qwen4 tool markup). We already have `--batch-mtp`,
  piped MTP, and pinned-prefix conversations + frontend prefix reuse."

The survey's classified table (§3.2) is the operative guide to what is a port and what is not:

| PR | survey class | note |
| --- | --- | --- |
| 570 `feat/qwen4-batch-mtp` | **P8 + AH** | "we have `--batch-mtp`/`SAGUARO_PIPED_MTP`; **audit** their `at_rows`/`step_h_`/`moe_card` sizing bug classes" |
| 545 `feat/batch-shared-prefix` | **P8 + I** | "**audit** `_system_turn_end` multi-system-turn (Qwen4); **I**: automatic shared-prefix LRU; we have pinned-prefix + frontend reuse" |

Legend (§3): **AH** = ALREADY-HAVE, **I** = IDEA ("borrow the approach even if not portable as-is"),
**P** = PORT.  So the survey frames item 8 as **two audits** (570's sizing bug classes, 545's
`_system_turn_end`) plus **one idea** (545's auto-prefix LRU, marked I because we already have
pinned-prefix + frontend reuse).  The audits were performed (§2, §3); the idea is dispositioned (§4).

## 2. Audit (a): PR 570's buffer-sizing bug classes — NOT PRESENT in this tree

PR 570 (`feat/qwen4-batch-mtp`, upstream `engine/src/poly/engine.cpp` + `qwen4.cpp`) fixes four
sizing/stride bug classes in *their* engine, plus enables batch-mtp on their Qwen4 (which had
`draft_h_from_residual() == true`, so `steps_guesses()` refused it).  Each was checked against this
tree's `--batch-mtp` path (`engines/qfn/src/program/generate.cpp`, `engines/qfn/src/core/verify.cpp`,
`engines/qfn/src/core/mtp.cpp`, `engines/qfn/include/strata/core/batch_rows.hpp`).

Their bug classes and this tree's counterparts:

1. **`at_rows` undersized for the 2-rows-per-slot window.**  Theirs: `at_rows = max(window,
   batch+1)` while a batch-mtp `step()` writes `2*(batch+1)` rows; fixed to
   `max(window, (batch_mtp?2:1)*(batch+1))`.  **Ours:** the batch window's row arrays are all
   `kVerifyMaxT`-sized (`generate.cpp:16311-16315`: `rows/tok/outb/pos/first/active[kVerifyMaxT]`),
   and the window loop counts two rows a slot explicitly —
   `for (... && S + (batch_mtp ? 2 : 1) <= strata::kernels::kVerifyMaxT; ++offset)`
   (`generate.cpp:16338`), writing the slot's proposal row after its token row
   (`generate.cpp:16347-16356`).  `S <= kVerifyMaxT` always.  No undersized position staging.

2. **`step_h_` undersized (`(batch+1)` vs `2*(batch+1)` rows).**  **Ours:** the verifier's per-row
   buffers are sized by the window capacity `max_t` it is initialised with —
   `const uint64_t T = (uint64_t) max_t` (`verify.cpp:873`), every mapped staging buffer
   `mapped(T * ...)` (`verify.cpp:883-903`), the residual rows `R_ = b.take<float>(T * HC * N)`
   (`verify.cpp:1026`).  Under `--batch-mtp` the verifier is initialised with the full window:
   `batch_mtp ? strata::kernels::kVerifyMaxT : std::max(o.spec, std::min(o.batch, kVerifyMaxT))`
   (`generate.cpp:11231` for the main verifier, `:11141-11142` for every layer-split stage).  And
   `stage_batch` refuses any window past that capacity: `batch_rows_error(...)` returns
   "batch rows out of range" when `S > max_t` (`batch_rows.hpp:18`, called at `verify.cpp:4337-4340`).
   So a 2-rows-per-slot window can never overrun the row buffers.

3. **`moe_card` scratch (`g_`/`h_`/`q8_`) undersized when `card_rows() > buf_rows_`.**  Theirs:
   `shared_scratch()` sized `g_`/`h_`/`q8_` by the prompt buffer's rows while `moe_card()` wrote
   `card_rows()` rows.  **Ours:** there is **no `moe_card` / card-MoE scratch** in this tree —
   `grep -rn "moe_card\|card_moe\|expert_card" engines/qfn/src engines/qfn/include` returns nothing.
   This tree's expert path is pool/cache based (`expert_cache.cpp`, `expert_source.cpp`,
   `kernels/cpu/ExpertPool`), not a card-routed MoE scratch buffer, so the bug class has no
   counterpart to fix.

4. **`steps_guesses()` / Qwen4 draft-h stride (`n_embd_` vs `draft_h_floats()` = `hc_dim_`).**
   Theirs: `step()`/`keep_step()`/`draft_many()` copied `n_embd_`-wide rows while Qwen4's draft h is
   `hc_dim_ = hc*n_embd`; fixed to a `dh = draft_h_floats()` stride, and `supports_batch_mtp()` was
   added so their Qwen4 (residual-h) could opt into batch-mtp at all.  **Ours:** the MTP row stride
   is the full hyper-connection width everywhere — `HCN = g_->hc * g_->n_embd` (`mtp.cpp:1443`,
   `:1496`, `:1609`, `:2218`), the drafter's rows `Rin_`/`R_` are `T * HC * N` (`mtp.cpp:538`), and
   the pipeline-windows drafter row buffer is `kVerifyMaxT * (g.hc * g.n_embd)` (`generate.cpp:11202`,
   `:11210`).  There is no `n_embd_`-vs-`hc_dim_` stride mismatch.  And batch-mtp is **not** gated
   behind a residual-h refusal here: the gate (`generate.cpp:6298-6325`) asks only `--batch >= 2`,
   `--mtp`, `--spec >= 2`, not a same-GPU layer split, and `--serve` — so our Qwen4 (the flagship)
   runs `--batch-mtp` today.  PR 570's `supports_batch_mtp()` / `Qwen4::draft_rows_of` are therefore
   **ALREADY-HAVE** in substance (the feature exists; the hook names are theirs alone).

The one apparent loose end — `ver_same.init` (the same-GPU layer-split verifier,
`generate.cpp:11122`) lacks the `batch_mtp ? kVerifyMaxT` branch the other init sites carry — is
**unreachable under batch-mtp**: the gate refuses a same-GPU split outright
(`split_same ? "it needs each stage of a layer split on its own GPU"`, `generate.cpp:6307-6308`), so
`batch_mtp` is always false when `ver_same` is the verifier.  Not a bug.

**Conclusion (a):** PR 570's `at_rows` / `step_h_` / `moe_card` sizing bug classes do not exist in
this tree.  Nothing to port, nothing to fix.

### The repo's own CPU tests for the audited layout logic (run, all pass)

The audited logic is pure header-only logic the repo ships CPU tests for.  Built into a NEW dir under
`nice -n 19` (`g++ -std=c++20 -O2 -Wall -Wextra -Iengines/qfn/include`, zero warnings), run one at a
time:

| test | target | result |
| --- | --- | --- |
| `tests/core/batch_rows_test.cpp` | `batch_rows_test` — `batch_rows_error` (S <= max_t, contiguity, hand-off capacity) + `first_row_past_backed` | `batch_rows_test: ok` (rc 0) |
| `src/program/batch_groups_test.cpp` | `batch_groups_test` — group resolution, `piped_mtp_layout`, `piped_mtp_handoff_rows`, keep/regroup | `batch_groups_test: all passed` (rc 0) |
| `src/program/fast_lane_test.cpp` | `fast_lane_test` — SAGUARO_FAST_LANE's rows in the group windows | `fast_lane_test: all passed` (rc 0) |

These pin exactly the invariants the audit rests on: `batch_rows.hpp:18`'s `S > max_t` refusal, the
piped window's `max_rows <= 8 = kVerifyMaxT` clamp and its `[8]` arrays
(`batch_groups.hpp:121-122`, `:103-105`), and the hand-off rows (`piped_mtp_handoff_rows >= max_t`,
`batch_groups.hpp:97-99`, bounded at `batch_rows.hpp:18`).

## 3. Audit (b): PR 545's `_system_turn_end` fix + atomic batch `warm_start` — NO LANDING SITE

PR 545 (`feat/batch-shared-prefix`) adds, on the serve side (`terminal/serve/server.py`), a
`_system_turn_end(ids)` that finds where a prompt's leading system/tools turns end, a
`prefix_key`/`PREFIX_AT_KEY` that sends `prefix_at=POS` on `GEN`/`BGEN` when the engine advertises
`prefix_at=1` + `shared_prefix_mib > 0` in INFO, and an atomic batch `warm_start` (`pin_start` under
`ctl`, `prefill_only` + `PIN_CUR`).  Its `_system_turn_end` fix is a real correctness item **for
their** server: before it, a non-inkling prompt returned `opens[1]` (the second turn opening), which
is wrong when Qwen4's tool markup leads with **several** system turns (a "Reasoning effort" system
turn plus further system/developer turns) — the boundary landed mid-system-turn instead of at the
first non-system turn.

**This tree has none of that machinery, so there is nothing for the fix to attach to:**

- `grep -rn "_system_turn_end\|warm_start\|start_warm\|pin_start\|prefix_at\|WARM_MIN\|warm_ids"
  serve/` returns nothing.  This `serve/` has no warm-start, no pinned-start, no system-turn-boundary
  inference.
- The engine's INFO line carries no `shared_prefix_mib=` / `prefix_at=` / `pinned_tokens=` keys
  (`generate.cpp:14139-14146`), so PR 545's serve-side gate (which keys on `prefix_at=1` +
  `shared_prefix_mib > 0`) could never fire against this engine even if the server code were ported.
- `serve/replicas.py` and `serve/server_parts/` (which PR 545 also touches) **do not exist** here
  (`ls serve/replicas.py serve/server_parts` → no such file); this `serve/` is flat.
- The closest ancestor — the Strata server's `resolve_prefix`, deleted in `3b064de7d` ("QFN:
  serve/qfn_engine.py is the source; delete Strata's dead server") — was **client-marked**, not
  token-inferred: the client said where the prefix ends (`{"messages": K}` / `{"message": I,
  "chars": N}` / `{"tokens": N}`, `git show 3b064de7d^:engines/qfn/serve/server.py:6265-6285`).  The
  multi-system-turn bug class is an error in *inferring* the boundary from Qwen4's turn markup; with
  no inference here (the boundary is either client-marked or absent), the bug cannot arise.
- The engine's reuse is token-match based (the conversation cache's `best`/`borrows`/slot affinity,
  §4), never system-turn-boundary based — `grep -n "system_turn\|turn_end" generate.cpp` → nothing.

**Conclusion (b):** PR 545's `_system_turn_end` multi-system-turn fix and its atomic batch
`warm_start` have no counterpart in this tree.  Porting them would be dead code.  Nothing to port.

(The survey's own P8 card check for item 8 — "batch parity + `_system_turn_end` multi-system-turn
tool-markup case on 9070 XT" — therefore reduces to the **batch parity** half, which §5's card script
covers; the `_system_turn_end` case has nothing to run.)

## 4. The idea (b, continued): PR 545's automatic shared-prefix KV LRU — already covered here

PR 545's engine side (`engine/src/poly/conversations.hpp`) adds an `auto_prefixes_` LRU: the first
`at` tokens of a conversation are auto-captured as a Spill-backed shared prefix
(`pin_auto_prefix`), matched across slots/pinned/auto (`max_reach`, `resume`), and LRU-evicted within
`--shared-prefix-mib` / `auto_prefix_slots` / `auto_prefix_admit`.  The survey marks this **I** (idea)
precisely because "we have pinned-prefix + frontend reuse" — and this tree does:

- **`pin=N` — a pinned shared read-only prefix.**  Parsed per request (`generate.cpp:22016`),
  checkpointed at the boundary and never evicted (`:24174-24190`: "one more place the prompt is read
  to and checkpointed ... N queries keep one prefix"), and a sibling query that resumes exactly at the
  pin keeps it without re-parking (`pin_sibling`, `:22644-22648`).  This is the manual form of what
  PR 545 automates.
- **Cross-conversation checkpoint borrow.**  "A checkpoint inside ANOTHER parked conversation (a
  sibling subagent's system prompt and tools, say) is borrowed: its K/V up to there and the checkpoint
  come over, and that conversation stays parked for its own next turn" (`generate.cpp:22497-22502`) —
  exactly PR 545's concurrent-shared-prefix use case (two requests over one system prompt), already
  automatic for any checkpoint the cache holds.
- **Batch-slot affinity.**  A `BGEN` whose prompt shares a prefix with a slot's held conversation
  reuses it (`slot_tokens` / `sl.cvec` matching, `:22392-22403`).
- **Frontend prefix reuse.**  The tool list is rendered at the prompt's head in a stable first-seen
  order, so a client's registration-order swap cannot break the engine's prompt-prefix reuse
  (`serve/frontend.py:583-587`, `:670-674`) — the "frontend reuse" the survey cites.
- **Serve-side consumer of the pin.**  `serve/qfn_engine.py:1745-1752` sends `pin={pn}` from
  `sampling["strata_prefix"]` (resolved by the service to `{"tokens": N}`).

PR 545's `auto_prefixes_` is a different subsystem inside a differently-shaped `Conversations` class;
"porting it EXACTLY" would be a rewrite of this tree's `ConversationCache` (`conversation_cache.hpp`,
`conversation_memory.cpp`, the park/borrow/take machinery in `generate.cpp`), not a port of a hunk —
which the plan's rule does not license (and the survey already classed it I, not P).  The idea is
recorded here for a future task; no code was changed for it.

## 5. The manager's card script and the GPU tests left to the manager

`scratch/port-poly-batchmtp-prefix/run.sh` (committed with `-f` past the gitignored `scratch/`, the
house way) is the manager's card-window script.  It **confirms the audit on hardware** — it ports
nothing, so there is no new switch to grade; the A/B is the engine's own existing `SAGUARO_BATCH_MTP`
(default off, so OFF is base by construction) and the pinned-prefix path:

- `check BIN CONFIG` — **EXACTNESS**: batch-mtp OFF vs ON (`SAGUARO_BATCH_MTP=1`), two concurrent
  `BGEN` requests over one shared prompt, greedy; the two arms' tokens must be identical (batch-mtp is
  verified speculative decoding: a rejected draft never reaches the output, so ON must equal OFF token
  for token — the audit's premise).  Exit 2 on any difference.  Surfaces the engine's own
  "--batch-mtp: N slot drafters" / "--batch-mtp is off: <why>" line per arm.
- `prefix BIN CONFIG` — **REUSE**: two sibling `GEN`s over one shared prefix (the first `pin=PREFIX`);
  the second must `RESUME` at `PREFIX` (the pinned prefix is reused — the use case PR 545 automates).
- `ab BIN CONFIG` — **SPEED**: the check's two arms, per-request decode tok/s (BDONE's ms) + wall time.
- `build` — `tools/build.py` into a NEW dir under `nice -n 19` (`BACKEND=cuda|hip`, `ARCH`).
- `dry check|prefix|ab BIN CONFIG` — prints every command, runs nothing.

**Host classes (the plan's 12-07 rule — which the change touches; the audit changes none, and the
feature it audits is the engine's existing `--batch-mtp`):**

- **T4 sm_75 (CUDA): APPLIES.**  `build BACKEND=cuda ARCH=75`; `check` + `prefix` + `ab` on one T4
  (`--gpus 0`).
- **RX 9070 XT gfx1201 (HIP): APPLIES** — the same sources compile for HIP; `build BACKEND=hip
  ARCH=gfx1201`; the survey's P8 card check names this card.
- **P40 sm_61 (CUDA): APPLIES** to a single-P40 QFN build (`BACKEND=cuda ARCH=61`; needs a CUDA 12.x
  toolkit — `tools/build.py` refuses CUDA 13 for Pascal with the reason).
- **Mac Metal: NOT APPLICABLE** — the engine's own gate: "the Mac build's batch slots draft nothing
  (one row a slot a window)" (`generate.cpp:6301-6304`), so `--batch-mtp` is off on Metal and there is
  nothing to grade.

**Per class, print:** EXACTNESS (check: ON == OFF greedy tokens, bit-identical) and SPEED (ab: tok/s ON
beside OFF), so the manager can grade POS/NEU/NEG into `plans/q1/PORT-RESULTS.md`.

**GPU tests left to the manager (never run here — no GPU, no engine, no `nvidia-smi`):**

1. The real CUDA build (`ARCH=75`, `ARCH=61`) and HIP build (`gfx1201`) of `saguaro-qfn`
   (`run.sh build`) — no `nvcc`/`hipcc` compile was run in this task (none is owed: no code changed).
2. `run.sh check` on each applicable class (the batch-parity exactness gate — the survey's P8 "batch
   parity").
3. `run.sh prefix` on each applicable class (the pinned-prefix reuse confirmation).
4. `run.sh ab` on each applicable class (the batch-mtp speed figure, for the plan's records).
5. The survey's P8 "`_system_turn_end` multi-system-turn tool-markup case on 9070 XT" is **NOT
   APPLICABLE** (§3): this tree has no `_system_turn_end` / warm-start to exercise.

The script was tested off-card only (no GPU): `bash -n` clean; `dry` for check/prefix/build; and the
real `check`/`prefix`/`ab`/engine-dies/error paths exercised end to end against a fake engine that
emulates the `INFO`/`READY`/`GEN`/`BGEN`/`T`/`BADM`/`BT`/`BDONE`/`RESUME`/`DONE` line protocol —
check PASS (exit 0) and FAIL (exit 2, first differing token reported), prefix PASS (exit 0) and FAIL
(exit 2), ab (tok/s + grading note), the engine-dies-early path (clean exit 1, no hang), and the
usage/validation errors (no prompt, both prompt forms, PREFIX too large, bad MAXNEW).  `ENVS`
pass-through and the per-arm `SAGUARO_BATCH_MTP` were verified to reach the engine; the engine's
stderr is routed to the log the script greps/tails (an unread pipe would both hide the `--batch-mtp`
verdict and, past its buffer, block the engine).

## 6. Boundary disclosures

- **No GPU, no engine, no `nvidia-smi`** anywhere in this task.  No CUDA/HIP binary was run; the only
  builds were the three host-only CPU test binaries (§2) and `bash -n`/dry runs of the card script.
- **Paths outside the worktree:** the plan's cited `/data/llm/saguaro-q1-up-poly-1207/REPORT-up-poly-1207.md`
  and `/data/llm/ref/` (and `/data/llm/ref/polystrata`) were **not** opened (off-limits).  The source
  report was recovered from this repo's git history (`git show 24c790e68:REPORT-up-poly-1207.md`) into
  `scratch/`, the way the survey and the n4/n3 ref seeds did; the two PRs were fetched with `gh pr
  view`/`gh pr diff -R simplexai-labs/PolyStrata` (github.com, ksanislo account, public PR reads only)
   into `scratch/` — the one network operation, disclosed.  No command was refused by the run rules.
   One toolchain-detection listing is disclosed for the record: `ls /usr/local/cuda*` /
   `ls /usr/local/cuda/bin` + `nvcc --version` (a system CUDA toolkit path, not a project data path —
   the plan's "build GPU code, run CPU-only tests" turns on whether a compiler is present; nothing was
   opened or built from it, and no GPU code was run).  The shared `info/exclude` was confirmed only via
   `git check-ignore` (which resolves this worktree's git dir), never read directly.
- **`serve/qfn_engine.py` untouched** (no code changed).  The run brief's "never edit
  serve/qfn_engine.py by hand; change engines/qfn/serve/server.py and run
  tools/saguaro/extract_qfn_engine.py" is **moot** here: `engines/qfn/serve/` and
  `tools/saguaro/extract_qfn_engine.py` do not exist in this tree — `3b064de7d` made
  `serve/qfn_engine.py` the source and deleted the generator (the generated-file rule is recorded as
  INFO in REPORT-port-basalt-glm-kv-int8's review, too).  Nothing was owed to an extractor.
- **`scratch/` is gitignored** (`.gitignore:22`); the evidence (`source-report.md`, `pr570.{diff,json}`,
  `pr545.{diff,json}`) and the card script `run.sh` stay under
  `scratch/port-poly-batchmtp-prefix/`.  `run.sh` and this REPORT are committed with `-f` past the
  shared `info/exclude` that names `REPORT-*.md` (the house way, per 4335a9de9 / 6dd3c282a /
  abe591cbb / 8233a8018).  The PLAN is left uncommitted, per the plan and the precedent.
- **Named-path commits** (`git add -f` of each file, never `git add -A`); **no** Co-Authored-By /
  Claude-Session / Assisted-by lines.  No sub-agents, no `git stash`, no `pkill -f`/`pgrep -f`.
- Relative paths only (the one exception, `/opt/llm/saguaro/.venv/bin/python`, is the run brief's
  allowed Python); no `cd`/`cd ..` in the committed work; temp files and command output under
  `scratch/`.

## 7. Open questions

1. **The auto-prefix idea's appetite.**  PR 545's `auto_prefixes_` LRU automates what this tree does
   with `pin=N` + borrow + slot affinity (§4).  If the manager wants the *automatic* capture (no
   client `strata_prefix` marking), that is a new subsystem against this tree's `ConversationCache`,
   not a port — its own task, with the survey's I classification as its warrant.  Not undertaken here.
2. **The dormant `strata_prefix` consumer.**  `serve/qfn_engine.py:1745-1752` sends `pin={pn}` from
   `sampling["strata_prefix"]`, but nothing in the current `serve/` resolves `strata_prefix` (the
   resolver died with the Strata server in `3b064de7d`).  So the engine's `pin=N` path is reachable
   only if a caller sets `strata_prefix` by hand.  Whether to re-expose a resolver (and with it any
   boundary inference — the `_system_turn_end` class) is a product question, not a port; flagged only.
3. **PR 570 / 545 are OPEN upstream** (both `state: OPEN` at fetch time).  If either merges rebased,
   the audit should be re-run against the merged diff (the same caveat the sibling ports record).
4. **The card script's `prefix` mode confirms sibling reuse, not the pin-survives-a-wipe nuance.**
   §5's `prefix` check proves the user-visible outcome (a sibling resumes at the pinned prefix); it
   does not isolate the engine's `pin_sibling` keep-alive across an *unrelated* query (that semantics
   is subtle and engine-internal).  If the manager wants the stronger claim, the check would need a
   third, unrelated `GEN` between the two siblings — deliberately not added, so the check cannot
   misfire on a working feature.