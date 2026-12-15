# REPORT-p40-batch-anomalies

Run: `PLAN-p40-batch-anomalies.md` (role: coder, STUDY first), base `aaf9e5805a` (int-1310d), 2026-12-15.
Subject: the two oddities from issue #4 comment 1215 (`ref/issue-4-comment-1215.md`) on the 2x P40 split —
Qwen4-35B-A3B Q8_0, layer split 22, `--parallel 8`, `--spec 6 --spec-min-p 0.7 --mtp-max-t 3 --lookup-chain 5`, 1.3.9.
Constraints kept: no GPU, no engine, no `nvidia-smi`; worktree-only, relative paths; no sub-agents; no questions
asked; temp material under `scratch/` (gitignored); named-path commit, no attribution lines.

**Bottom line.** Anomaly 1 is not a bug in the `SAGUARO_MMQ_DIRECT` path and not a nondeterministic reduction in
it — on sm_61 that path has no order-dependent mechanism at all; the run-to-run difference is the system's known
timing-dependent non-repeatability (expert-cache hit/miss split → summation order → near-tie flips), which `=1`
exposes by shrinking the expert cache before it is sized. Anomaly 2's four candidate causes are ruled out or are
deliberate; the one mechanism that can end a slot with a successful-looking short answer is the elastic-slot budget
end (`generate.cpp:18268`, finish `length`), which is documented deliberate, load-bearing for the server's cache
reuse, and — on this box — only reachable if the P40 pair reports VMM support, which this tree cannot confirm.
Nothing was changed in the tree; the report carries the log lines that settle both questions and what the reporter
should send. Tests run: `serve.test_qfn_vram_finish` + `serve.test_batch_admit_fallback`, 18 OK.

---

## 1. Anomaly 1 — `SAGUARO_MMQ_DIRECT=1`: the greedy new-code answer differs and is not repeatable

The reporter (`ref/issue-4-comment-1215.md:26-34`): with `=1` the greedy answer was 974 / 1420 tokens against the
default's 1500, and not the same run to run (2 texts in 3 runs); the default and `DENSE_F32=0` gave one identical
text in all 6 runs. The plan asks: a bug, or a known nondeterministic reduction?

### What the code shows

1. **No order-dependent mechanism exists in the MMQ path on sm_61.** Every Pascal MMQ configuration carries
   `stream_k = false` (upstream `ggml-cuda/mmq.cuh` at the tree's pinned `3cf03257f`, extracted to
   `scratch/ref-ggml/mmq.cuh`): no stream-K grid, no fixup kernel, no atomics on this architecture. And even where
   stream-K does run (newer cards), `mul_mat_q_stream_k_fixup` (`scratch/ref-ggml/mmq.cuh:1242`) is an ordered
   accumulation by the owning block, not `atomicAdd` — upstream's reduction is deterministic by construction.
2. **The direct/tab launch mirrors upstream exactly.** Same configuration choice, same `J` rule (from
   `args.ncols_opt`), same grid as `launch_mul_mat_q` (`mmq_args` at `mmq.cuh:1378`; the tree's
   `engines/qfn/src/prefill/moe_mmq_tab.cuh` mirrors the pin). Same inputs, same kernel, same order.
3. **For this model the direct path is fully in bounds.** Qwen4's shapes are H 2048 / FF 512
   (`engines/qfn/src/kernels/cuda/iq_kernels.cu:796`), so `mmq::overread_bytes` is 0 for both products
   (gate/up and down) — the guard/tail zeroing the direct path exists for is never needed
   (`engines/qfn/src/prefill/prefill.cpp:1486`: `overread_bytes(...) != 0 || ... > mmq::kSlotGuard` refuses a layer
   otherwise). The direct path reads exactly the bytes a gather would copy: bit-identical to gather, verified by
   construction and by the i4 work (`scratch/ref-ggml/REPORT-i4-mmq-direct-verify.md`: bit-identity plus the guard
   negative control; the 1.3.4 sweep identity gate 5/5).
4. **`=1` acts on the prompt read only.** The direct gating is in the prefill path
   (`prefill.cpp:1474-1494`, `:5819`, `:5864-5873`); the draft-verify window never takes MMQ. And verification is
   exact at any window width — "Verification is exact for any window size: the greedy tokens are identical"
   (`engines/qfn/src/program/generate.cpp:18948`; the same claim at `:7242`, `:16214`, `:16220`, `:28385`,
   `:30687`) — so neither the drafter nor the window width can move a committed token.
5. **The plan itself is run-invariant.** `mmq_plan()` is a function-local static taken once from the layer formats
   and the visible GPUs (`prefill.cpp:1431`, `:1496` "taken once here, not per chunk") — no run-to-run variance in
   the verdict.
6. **`=1`'s one persistent effect is a resource effect.** `engines/qfn/src/prefill/mmq_kq_loader.cpp:1-4`: the K-quant
   kernel libraries are opened "before [the engine] sizes the expert cache"; `:70-72`: with `SAGUARO_MMQ_DIRECT=1`
   the pointer-table instances are "started on every GPU now (before the expert cache is sized, like saguaro_kq's) …
   `=2` (the gathering reference) opens it too, so both arms size the same cache and only the arithmetic path
   differs." Measured on the 2x P40 split (i4): 1228/1194 expert slots with the tab lib open vs 1234/1200 without —
   a smaller cache. The default and `DENSE_F32=0` never open it; `=1` does. That is the only persistent difference
   between the reporter's two arms, and the arithmetic difference between them is provably none (points 2-3).

### The mechanism

A smaller expert cache puts the decode-side expert hit/miss split near its boundary: with 6 fewer slots per card,
which experts are cache hits versus computed through the other path (CPU, or the sm_61 grouped-vs-per-entry reorder —
card KL 0.0515, the unmerged `sm61-grp-kl-gap` branch) moves with run-to-run state (free VRAM at start, lazy-refill
and eviction timing). Each such move changes a summation order in the last bits; greedy near-ties flip, and a flipped
token moves the EOS position — 974 vs 1420 vs 1500 tokens, 2 texts in 3 runs. The default's larger cache sits above
the boundary (the working set fits whichever way timing falls), so its hit/miss split — and its text — is stable:
6/6 identical, as measured. This is the same class as the 12-05 finding recorded in
`scratch/ref-ggml/REPORT-rp1-repeatability-p40.md` (window-width-dependent near-tie flips, ~1-4 tokens of 200):
greedy decoding on this system is not bit-reproducible run to run **whenever the compute path is perturbed**; the
default's repeatability is the boundary case, not a guarantee the system makes.

The reporter's own guess — "the drafter meeting a different summation order rather than MMQ_DIRECT itself"
(`ref/issue-4-comment-1215.md:34`) — is directionally right about where the order changes, but not the drafter:
verification is exact (point 4), so the drafter cannot change a token. The cache split can.

### Verdict

**Neither a bug in the `MMQ_DIRECT` path nor a nondeterministic reduction in it.** The path is deterministic and
bit-identical to gather for this model (no stream-K/atomics/split-K on sm_61; in-bounds by construction; verified
5/5 on the 1.3.4 sweep). The non-repeatability is the system's known timing-dependent sensitivity — expert-cache
hit/miss split → summation order → near-tie flips — which `=1` exposes by opening the pointer-table library before
the expert cache is sized (`mmq_kq_loader.cpp:70-72`). Against the `MMQ_DIRECT` code: no bug. Against "greedy should
be repeatable on one binary": the system does not meet that bar under perturbation, and `=1` is the perturbation.

### What would settle it on a card (manager)

The cache-fair A/B the loader comment points at: `SAGUARO_MMQ_DIRECT=2` (same cache size as `=1`, gather arithmetic)
vs `=1` vs default, several fresh-server reps each. Predictions if this verdict holds: default repeatable; `=1` and
`=2` both variable, and `=1`'s texts drawn from the same set as `=2`'s (identical cache, identical arithmetic) —
which would clear the arithmetic and confirm the cache/timing mechanism. Also worth recording per run: the expert
cache size the engine sized (the start log) against free VRAM at start.

---

## 2. Anomaly 2 — 8 at once: two of eight answers stopped early (91 and 72 of 256, one rep)

The reporter (`ref/issue-4-comment-1215.md:38`): 1/2/4/8 conversations, ~2K-token prompts new every rep, 256 tokens
each, thinking off; in the second rep two of the eight answers stopped early at 91 and 72 tokens. 1.3.4 gave
53.2-53.4 tok/s at 8 at once on the same kind of test. The plan's candidates: EOS from a draft, a give-way, a stop
on memory, a length miscount.

### The complete space of how a batch slot's answer ends

Every ending goes through `slot_end` (`engines/qfn/src/program/generate.cpp:18200-18230`), which prints the slot's
`BDONE <slot> <produced> <fin> …` and the completion line (`bdone_say`, `:16520-16527`, stderr, only when
`produced > 0`). The call sites, exhaustively:

| site | fin | meaning |
|---|---|---|
| `:18918` / `:18825` | `stop` | the target's own pick was an EOS id (`:18914`, `:18822`) |
| `:18918` / `:18825` | `length` | `produced >= max_new`, or `sl.p + 2 > max_context` (`:18915-18916`, `:18823`) |
| `:18918` | `cancel` | `sl.stop` — a BSTOP reached the slot mid-window |
| `:18901`, `:18763` | `nonfinite` | #879: a row of the slot's window held non-finite logits (keep=false) |
| `:18514`, `:19190` | `vram` | the card gave no VRAM for the window/context |
| `:18268` | `ram` / `vram` / `length` | the elastic grow failed: RAM pin / VRAM pin / **slot budget** (keep=true) |

So a successful-looking short answer can only carry `stop` or `length`. (The `length` from `:18915`'s first branch
needs `produced == max_new`; the second needs the position near `max_context`.)

### The four candidates, examined

**EOS from a draft — ruled out.** The token emitted for a slot is always the target's own output
(`y = outb[i + j]`, `generate.cpp:18906`; the EOS/fin check reads `y`, `:18914-18916`), never a raw draft. A draft
row is kept only when the target's pick at the previous row confirms it and the previous pick was not EOS
(`window_plan::accepted`, `engines/qfn/include/strata/program/window_plan.hpp:168-175`:
`pick[k-1] == tok[k] && !eos[k-1] && produced + k + 1 <= max_new && p + k + 2 <= max_context`; row 0 — the target's
own pick — is the only unconditional row). An EOS draft therefore never commits: it is kept only if the target
picked it too (a legitimate stop) or never. And verification is exact at any window width
(`generate.cpp:18948` et al), so with drafting on or off the greedy tokens are identical. A draft cannot inject an
EOS.

**A give-way — ruled out.** BYIELD interrupts *prompt reads* only; the part read waits in the slot and the read goes
on (`generate.cpp:16420-16422`; the server books it, `serve/qfn_engine.py:2489-2491`). An answer cut server-side
(fair slice / step-aside) re-queues and resumes with the correct remainder — `cur, left = list(ids) + produced,
max_new - len(produced)` (`serve/server.py:7838`) — so a cut answer still reaches `max_new`. And the test shape
exercises neither: eight same-priority conversations start together with ~2K prompts each, so there is no "much
shorter" waiting prompt for BYIELD (`generate.cpp` give-way rule) and no higher-priority waiter or queue for
step-aside (`server.py:7674-7688`).

**A stop on memory (nonfinite / vram / ram) — ruled out as short *answers*.** These end the request as a server-side
error, not a truncated success: `BDONE nonfinite`/`vram` raise through `raise_bad_finish`
(`serve/qfn_engine.py:2681-2683`, `:384-391`); mid-answer non-finite ends as `finish="error"` + `EngineFault`
(`server.py:8496-8515`, #827 — deliberately not "length"); `vram`/`ram` end as `EngineOutOfVram`/`EngineOutOfRam`
(503-class). The retry-once path re-runs only a **non-finite that happened before the first token**
(`server.py:8126-8152`; `NONFINITE = "non-finite"` at `:987` — the vram/ram messages do not contain it, so they are
never retried). A client would see a failed request, and the reporter's own tally (50.0 vs 56.1 tok/s total; the
answers described as stopping, not failing) matches short successful answers. These ends would also be loud in the
log (`non-finite logits (#879) …` at `generate.cpp:18898-18900` / a 503 on the server) — see below.

**A length miscount — ruled out.** The engine's arithmetic is exact: `accepted()` caps the kept rows so `produced`
reaches exactly `max_new` and not one more (`window_plan.hpp:172`), and the fin fires at `produced >= max_new`
(`generate.cpp:18915`); the fast-lane path checks the same (`:18823`). The server's room clip
(`min(max_new - n, room)`, `room = max_context - CTX_SLACK - len(prompt)`, `server.py:8165-8166`, `CTX_SLACK = 8`
at `:294`) is constant across reps for same-length prompts — it cannot single out two answers in one rep — and with
the reporter's context (their long-context test ran 280,596 tokens) it cannot clip 256 at a ~2K prompt. The
`sl.p + 2 > max_context` branch is unreachable at ~2.3K of a large context.

### The mechanism that fits: the elastic-slot budget end

The only remaining path that ends a slot with a successful-looking short answer is the **budget end** in
`slot_grow_or_end` (`generate.cpp:18236-18270`). Before every window the group checks each slot's growth need
(`:19392-19398`: `need = sl.p + cells_ahead(...)`); when `slot_fit` returns 1 — no fit, and no way to make one:
give off or the expert cache at its floor, `:17526` — and neither the host nor the device pin failed, the slot ends
at `:18268`:

```cpp
slot_end(b, ram ? "ram" : vram ? "vram" : "length", true);
```

with the stderr line `saguaro batch: elastic slot N ends at P tokens: the slot budget has no room to grow
(SAGUARO_ELASTIC_SLOTS_MIB)` (`:18264-18267`). Keep is true — the slot's state is whole and stays a cache.

Why it fits the observation:

- **The production config reaches this code.** `tools/qfn_fit.py:142` (`GENERIC_ENV`) sets
  `SAGUARO_ELASTIC_SLOTS=1` and `SAGUARO_ELASTIC_SLOTS_GIVE=1`; `elastic_slots_mode()` maps the value `1` to elastic
  mode 2 on CUDA (`generate.cpp:288-300`), and the VRAM half of the elastic slots draws on the per-card budget
  (`:6680-6681`).
- **It is timing-dependent.** Which slots are still growing when the shared per-card budget runs dry decides who
  ends — six of eight can finish while two hit the dry budget in one rep and not the next. That matches "two of
  eight, in one rep" better than any config-constant cause (the room clip, for one, is rep-constant).
- **The client signal is self-contradictory, and it is a known bug's shape.** `finish_reason="length"` with
  `completion_tokens` 91/72 of 256 reads as "hit the token limit" while the answer was cut for memory. This is
  exactly the shape `serve/test_batch_admit_fallback.py:8` names — "The 1.3.4 bug's shape - a budget refusal ending
  the request with its one token and finish length" — which was fixed for the **admission** path (a BADM budget
  refusal now fails honestly as `EngineOutOfVram`/`EngineOutOfRam` or waits and retries the slot; the decode-growth
  path was not part of that fix).

### Why it is not fixed in this run

Deliberately, for three reasons:

1. **It is documented deliberate.** `generate.cpp:18193-18194`: "a decoding slot whose next window would need
   memory the budget does not have ends there (`length`); its state is whole (no window of it is in flight), so it
   stays a cache." The `keep=true` is the point, and the P124e round-6 comment (`:18262-18263`) shows the
   `vram`/`length` split was a considered decision, not an oversight.
2. **The finish token is load-bearing server-side.** `slot_held` is kept on `length`
   (`serve/qfn_engine.py:2680`) so the next turn of the conversation reuses the slot's cache, but cleared on
   `vram`/`nonfinite` (`:2681-2683`, "the engine dropped the slot's state"). Sending `vram` here would break the
   very keep-and-reuse the `keep=true` preserves — and turn the partial answer into a 503. The honest fix is a
   protocol change (a dedicated reuse-preserving finish, or server-side detection of `length` with
   `produced < max_new`), which is the manager's design call, not a safe unattended one-line change.
3. **Reachability on this box is unconfirmed.** The VRAM half of the elastic slots requires VMM:
   `qsa_set_vram_elastic_main(vram_main && vmm_available(primary_device))` (`generate.cpp:6680-6681`), and
   `vmm_available` is the driver's `CU_DEVICE_ATTRIBUTE_VIRTUAL_MEMORY_MANAGEMENT_SUPPORTED`
   (`engines/qfn/src/core/vmm.cpp:101-105`). Whether a Tesla P40 reports it cannot be checked from this tree
   without a card. If it does not, the slots' VRAM is carved whole, `slot_fit` returns 0 for them ("nothing elastic
   about this slot: nothing to back", `:17495`), this path never fires on the 2x P40 — and the two short answers
   were legitimate EOS (`stop`). The engine's start-up line already answers this: `vmm_reason()`'s one line says
   ENGAGED or fell back with the reason (`engines/qfn/include/strata/core/vmm.hpp:34-38`, P124e round 5).

The recommended direction, for the manager once the log confirms the cause: give the decode-growth budget end an
honest, reuse-preserving signal — either a dedicated finish token the server maps to "keep `slot_held`, report the
truncation cause", or a server-side check (BDONE `length` with `produced` < the request's `max_new`) that keeps the
partial answer and the cache but stops reporting a false token limit. Changing the token to `vram` alone is **not**
the fix (it clears `slot_held` and 503s the request, breaking the documented keep-and-reuse).

### What the log would show

- **Engine (stderr), per finished answer:** `saguaro batch: slot N's answer done (<fin>): M generated in X ms
  (Y tok/s), drafts accepted A of O` (`bdone_say`, `generate.cpp:16520-16527`; written only when M > 0). The `<fin>`
  word settles the question: `stop` = EOS, `length` = token limit **or** the budget end.
- **Engine (stderr), budget end:** `saguaro batch: elastic slot N ends at P tokens: the slot budget has no room to
  grow (SAGUARO_ELASTIC_SLOTS_MIB)` (`:18264-18267`). Its presence beside the two short answers confirms the
  budget path; a genuine token-limit `length` has no such line.
- **Engine (stderr), memory error:** `saguaro batch: non-finite logits (#879) in slot N at position P: it ends
  (BDONE nonfinite) …` (`:18898-18900`) — would pair with a server 500/503, not a short answer.
- **Engine start-up:** the VMM/elastic line — ENGAGED, or fell back with `vmm_reason()`'s words
  (`vmm.hpp:34-38`) — settles whether the budget path was live on that box at all.
- **Server:** a mid-answer memory end prints `the engine's numbers went non-finite after N tokens …` and fails the
  request (`server.py:8496-8515`); a 503-class end prints the engine's refusal. Neither appears for a `stop`/`length`
  end.
- **The API responses:** `finish_reason` and `usage.completion_tokens` per answer. `finish_reason="length"` with
  `completion_tokens` 91/72 < `max_tokens` 256 confirms the mislabeled end; `"stop"` confirms EOS.

### What the reporter should send

1. The engine log for the affected rep: the two short slots' `answer done (<fin>)` lines, and any
   `elastic slot … ends` / `non-finite logits (#879)` lines around them (the `<fin>` word and the presence or
   absence of the elastic-slot line settle the cause).
2. The engine's start-up lines — specifically the VMM/elastic ENGAGED-or-fell-back line for both cards.
3. The server log for the same window.
4. The two short answers' API responses: `finish_reason` and `usage.completion_tokens` (and `max_tokens` as sent).
5. Optionally: `SAGUARO_ELASTIC_SLOTS_MIB` / `SAGUARO_ELASTIC_SLOTS` / `SAGUARO_ELASTIC_SLOTS_GIVE` as the running
   config carried them (the fit's `GENERIC_ENV` defaults are 1024 MiB per card, on, on).

With 1-4 in hand the cause is decidable without a new run: `stop` → legitimate EOS (no bug); `length` + the
elastic-slot line → the budget end (fix per the direction above); `length` without it → a position/accounting
question worth a second look (none is known in the tree).

---

## 3. Changes, files, tests

**Changes: none.** The study found no safely-fixable bug: anomaly 1's path is provably clean on sm_61 (and the
verdict is the deliverable the plan asks for), and anomaly 2's one bug-shaped mechanism is documented deliberate,
load-bearing for cache reuse, unconfirmed on this hardware, and not CPU-testable as it stands (the finish selection
is engine-inline over device state; a proper fix is a protocol change). Editing it unilaterally would risk the
documented keep-and-reuse behaviour for an unconfirmed cause.

**Files studied (key sites):** `engines/qfn/src/program/generate.cpp` (slot_end `:18200`, slot_grow_or_end
`:18236`, slot_fit `:17487`, slot_admit_fit `:18108`, pm_verdict `:18833`, fl_verdict `:18760`, bdone_say `:16520`,
the window growth check `:19392`, elastic mode `:288`, VMM gate `:6680`);
`engines/qfn/include/strata/program/window_plan.hpp` (`accepted` `:168`, plan `:120-164`);
`engines/qfn/src/prefill/prefill.cpp` (`mmq_plan` `:1431`, direct gating `:1474`, prompt-path direct `:5819`);
`engines/qfn/src/prefill/mmq_kq_loader.cpp` (`:1-4`, `:70-107`); `engines/qfn/src/core/vmm.cpp` (`:95-121`) and
`engines/qfn/include/strata/core/vmm.hpp`; `serve/qfn_engine.py` (BDONE handling `:2675-2685`, exceptions
`:344-391`); `serve/server.py` (attempts `:8126`, segments/room `:8153-8171`, cut/resume `:7838`, nonfinite end
`:8496`, finish correction `:8478`); `tools/qfn_fit.py:142`; `serve/test_batch_admit_fallback.py`,
`serve/test_qfn_vram_finish.py`; reference material under `scratch/ref-ggml/` (upstream `mmq.cuh` at the pinned
`3cf03257f`, the i4 and rp1 reports) — gitignored, stays out.

**Tests run (CPU, venv python):** `serve.test_qfn_vram_finish` + `serve.test_batch_admit_fallback` — **18 tests,
OK**. They pin the server-side handling this diagnosis rests on: `vram`/`ram`/`nonfinite` ends raise honest errors
(never a silent finish), ordinary finishes (`stop`/`length`/`cancel`) pass through, and an admission budget refusal
fails honestly or waits and retries — "never ending silently with its one token and finish length (the 1.3.4 bug's
shape)". No new tests: no code changed, and the decode-growth path has no CPU-testable surface without a refactor
this run does not owe.

**Note on the reporter's `p40_sweep.sh` patch** (`ref/issue-4-comment-1215.md:53-104`): sound as posted — it keys
on the slot's `answer done` line (written last per slot, `bdone_say`) and the latest `admitted` line before it, and
falls through to the `serve:` summary first, so single-request configs read as before. Nothing owed here.

## 4. Open questions

1. Does the 2x P40 pair report VMM support — was the elastic VRAM path ENGAGED at start-up? (Settles whether the
   budget path was live at all; the start-up line answers it.)
2. Were the two short answers `stop` (EOS) or `length` (budget end)? (The `answer done` line answers it.)
3. If `length` + the elastic-slot line: was `SAGUARO_ELASTIC_SLOTS_MIB` (default 1024 MiB/card) the binding cap,
   and how much did the expert cache give before its floor? (Card-side check.)
4. The finish-token design question (§2): a dedicated reuse-preserving finish, or server-side
   `produced < max_new` detection — the manager's call, with the card confirmation first.
5. Anomaly 1, for the record: does the `=2` cache-fair arm reproduce `=1`'s variability with identical texts
   (§1's predictions)? That would close the arithmetic question with a measurement to match the code's proof.

## 5. GPU tests left to the manager (none run here)

1. **Anomaly 2 repro with log capture:** the reporter's shape — 8 concurrent ~2K-prompt conversations, 256 tokens,
   thinking off, greedy — on the production config, several reps; capture per rep the `answer done (<fin>)` lines,
   any `elastic slot … ends` / `non-finite` lines, and the API `finish_reason`/`completion_tokens` per answer.
2. **The VMM question:** the start-up ENGAGED/fell-back line on the 2x P40 (and `vmm_reason()`'s words if it fell
   back).
3. **Budget A/B (only if the path is live):** raise `SAGUARO_ELASTIC_SLOTS_MIB` (or set `SAGUARO_ELASTIC_SLOTS=0`)
   and re-run the 8-conversation test — if the early stops vanish, the budget end is confirmed as the cause.
4. **Anomaly 1 cache-fair A/B:** `SAGUARO_MMQ_DIRECT` default vs `=1` vs `=2`, several fresh-server reps each,
   comparing the texts per §1's predictions (default repeatable; `=1`/`=2` variable from the same text set).